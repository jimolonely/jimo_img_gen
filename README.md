# jimo_img_gen · 用文本模型做分镜、用 Python 直接画图

不是「大模型直接文生图」。流程是：

```
故事文本  ──►  文本模型（默认 DeepSeek）──►  分镜 JSON  ──►  Python 绘制代码  ──►  一组漫画页 PNG
```

- 文本模型只负责"画什么、怎么分页、说什么话"，输出严格 JSON；
- 图片完全由 Pillow 的几何绘制生成（线条、色块、气泡、文字排版），可复现、可离线重绘、可逐层改写；
- 角色、配色、场景元素由分镜定义，因此多页之间风格统一、角色连贯。

## 快速开始

```bash
cd /data/home/peng.wang09/workspace/self/jimo_img_gen

# 1. 依赖（Python >= 3.11）
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt      # 只有 Pillow

# 2. 配置密钥（已放在 .env，不要提交到仓库）
cat .env
# DEEPSEEK_API_KEY=...
# DEEPSEEK_BASE_URL=https://api.deepseek.com
# DEEPSEEK_MODEL=deepseek-chat

# 3. 从示例故事生成 6 页漫画（默认 clean_light 风格）
.venv/bin/python -m img_gen gen --file examples/story.md --pages 6 --style clean_light -o out/demo

# 4. 打开预览页
#    out/demo/index.html
```

输出目录结构：

```
out/demo/
├── plan.json         # 文本模型返回并清洗后的分镜（可直接复用）
├── story.txt         # 本次使用的故事原文
├── page_01.png ...   # 每页一张 1080×1440 的图
└── index.html        # 总览预览（缩略图 + 旁白 + 台词）
```

## 命令行

```bash
# 从故事文件生成
python -m img_gen gen --file examples/story.md --pages 6 --style anime_jp -o out/demo

# 直接给一段文本（适合短故事）
python -m img_gen gen --story "雨夜里，邮差把最后一封信塞进了旧门缝……" --pages 4

# 只生成分镜，不出图
python -m img_gen gen --file examples/story.md --pages 6 --only-plan -o out/plan_only

# 用已有分镜换风格重绘（全部由 Python 绘制，不调用模型，秒级完成）
python -m img_gen draw --plan out/demo/plan.json --style warm_paper -o out/demo_paper

# 查看可用风格
python -m img_gen styles
```

常用参数：

| 参数 | 说明 |
| --- | --- |
| `--pages/-p` | 页数，默认 6 |
| `--style` | 见下表，默认 `clean_light` |
| `--out/-o` | 输出目录 |
| `--provider` | `deepseek`（默认）/ `openai_compatible` / `mock`（离线演示，不联网） |
| `--note` | 给分镜师的额外要求，例如 "每页只出现一个人物，不要出现文字招牌" |

## 六种风格

| key | 说明 |
| --- | --- |
| `clean_light` | 浅色极简：白底 + 黑色大字、细线条、大量留白 |
| `bw_lineart` | 黑白线框：黑底白线、几何线稿装饰（同心圆、网点、速度线） |
| `anime_jp` | 日本动漫：高饱和色块、漫画式速度线、白字黑边标题 |
| `abstract_scifi` | 抽象科幻：深色霓虹渐变、透视网格、发光标题 |
| `warm_paper` | 暖调纸质：米色纸纹、衬线字、双线画框与藤蔓角饰 |
| `neon_night` | 赛博朋克夜景：深紫底、粉/青双色描边字、霓虹气泡 |

同一份 `plan.json` 可以换任意风格重绘，角色与情节不变、画风整体切换。

## 分镜 JSON 约定

`plan.json` 由模型生成，经 `img_gen/schema.py` 清洗容错，关键字段：

```json
{
  "title": "灯塔守夜人",
  "cast": [
    {"id": "lin", "name": "林", "color": "#3A6EA5", "hair": "short",
     "accessory": "lantern", "note": "深蓝旧外套"}
  ],
  "pages": [
    {
      "heading": "第1页 · 最后一任",
      "title": "北岬灯塔",
      "narration": "北岬灯塔明年就要改成自动的……",
      "scene": {
        "location": "lighthouse on cliff", "time": "dusk", "weather": "clear",
        "elements": ["sky", "sea", "lighthouse", "stairs"],
        "cast": ["lin"], "composition": "wide"
      },
      "dialogue": [
        {"speaker": "lin", "text": "最后一夜，也得亮着。", "anchor": "bottom_left"}
      ]
    }
  ]
}
```

- `cast` 只定义一次，后续页面用 `id` 引用 → 角色颜色/发型/配饰跨页保持一致；
- `composition`：`wide` / `medium` / `closeup` / `silhouette` / `aerial`，决定人物站位与景别；
- `dialogue[].anchor`：气泡位置 `top_left` / `top_right` / `bottom_left` / `bottom_right` / `center`，重叠会自动错开；
- `scene.elements` 只能取自绘制库词汇表（见 `img_gen/planner.py` 的 `ELEMENT_VOCAB`），目前支持约 40 个元素：

```
sky stars moon sun clouds fog rain snow wind
hills mountain sea waves boat lighthouse forest tree grass flower bird
city street bridge train window room door lamp candle desk letter book clock
mirror stairs crystal orbit portal butterfly lantern
```

大物件（灯塔/门/窗/楼梯…）会按「先避开人物、再互相错开」的规则自动分配横向锚点，避免压住主角。

## 代码结构

```
img_gen/
├── config.py          # .env 读取、字体路径、页面尺寸
├── schema.py          # 分镜数据模型 + 容错清洗
├── planner.py         # 提示词（系统提示 + 元素词汇表）与分镜生成
├── pipeline.py        # 端到端管线：故事 → 分镜 → 图片 → HTML 预览
├── cli.py             # 命令行
├── __main__.py
├── llm/
│   ├── base.py        # TextModel 接口、OpenAI 兼容实现、JSON 提取
│   ├── mock.py        # 离线演示模型
│   └── __init__.py    # provider 注册表（deepseek / openai_compatible / mock）
└── render/
    ├── canvas.py      # 画布、渐变、发光、曲线、中英混排换行
    ├── elements.py    # 40 个场景元素画法（雨、雾、灯塔、城市、信……）
    ├── character.py   # 人物几何拼装 + 站位/景别
    ├── page.py        # 单页排版：页眉/画面/气泡/页脚
    └── styles/        # 6 种风格（调色板 + 可覆写绘制钩子）
```

排版固定为「页眉 → 画面区 → 页脚大标题 + 旁白」，气泡自动避让与错开，旁白自动换行并按页高收缩。

## 扩展

**换文本模型**：实现 `img_gen/llm/base.py` 里的 `TextModel.chat()`，在 `llm/__init__.py` 的 `_REGISTRY` 注册即可；
现成的 `OpenAICompatibleModel` 适合任何 Chat Completions 协议的服务（改 `.env` 里的 `LLM_PROVIDER` / `BASE_URL` / `MODEL` 即可）。

**加绘制元素**：在 `render/elements.py` 写一个 `paint_xxx(canvas, style, rng, scene)`，注册进 `REGISTRY`，
并把名字加进 `planner.ELEMENT_VOCAB`（同时决定它是远景还是前景）。

**加风格**：继承 `render/styles/base.py::Style`，填调色板并覆写需要的钩子
（`page_background` / `art_background` / `art_overlay` / `frame` / `title` / `draw_bubble` / `page_overlay`），
再注册到 `render/styles/__init__.py`。

**手动微调**：直接编辑 `plan.json` 后执行 `draw --plan`，只重跑绘制，不消耗模型额度。

## 已验证输出

同一段示例故事（`examples/story.md`，6 页）的端到端结果：

| 风格 | 输出目录 |
| --- | --- |
| clean_light | `out/lighthouse_clean_light/` |
| bw_lineart | `out/lighthouse_bw_lineart/` |
| anime_jp | `out/lighthouse_anime_jp/` |
| abstract_scifi | `out/lighthouse_abstract_scifi/` |
| warm_paper | `out/lighthouse_warm_paper/` |
| neon_night | `out/lighthouse_neon_night/` |

每个目录含 6 张 1080×1440 PNG、`plan.json`、`index.html`。

## 已知限制

- 画面是几何风格插画，不是写实绘图：复杂动作、手部细节、多人互动会被简化成剪影/色块；
- 元素类型有限，`scene.elements` 之外的词会退化成抽象装饰；元素过多时可能出现拥挤；
- 文字换行按字宽计算，极端长句会截断为省略号（气泡最多 4 行、旁白最多 3 行）；
- 依赖系统字体：`Noto Sans CJK` / `Noto Serif CJK`（`fonts-noto-cjk`），缺失时需改 `img_gen/config.py` 里的字体路径。
