"""把故事文本变成结构化的分镜脚本（页计划）。"""

from __future__ import annotations

import json
from dataclasses import dataclass

from .llm import TextModel, extract_json
from .schema import Storyboard

# 渲染器认识的基础元素词汇（模型只能从这里挑，保证画面可绘制）
ELEMENT_VOCAB = [
    "sky", "stars", "moon", "sun", "clouds", "fog", "rain", "snow", "wind",
    "hills", "mountain", "sea", "waves", "boat", "lighthouse", "forest", "tree",
    "grass", "flower", "bird", "city", "street", "bridge", "train", "window",
    "room", "door", "lamp", "candle", "desk", "letter", "book", "clock",
    "mirror", "stairs", "crystal", "orbit", "portal", "butterfly", "lantern",
]

STYLE_DESCRIPTIONS = {
    "clean_light": "浅色极简：白底、黑色大字、细线条、大量留白",
    "bw_lineart": "黑白线框：黑底白线、几何线稿装饰、高对比",
    "anime_jp": "日本动漫：高饱和色块、漫画式速度线、白色描边",
    "abstract_scifi": "抽象科幻：深色霓虹渐变、网格线、发光几何",
    "warm_paper": "暖调纸质：米色纸纹、衬线字、柔和褐色线稿",
    "neon_night": "赛博朋克夜景：深紫背景、粉/青双色描边字、城市剪影",
}

SYSTEM_PROMPT = f"""你是一位资深漫画分镜师兼美术指导。你会把一段（可能连续的）故事文本拆解成若干页分镜，
交给一个程序用几何图形和文字绘制成插画。你只输出 JSON，不要解释。

输出 JSON 结构：
{{
  "title": "整组作品标题（≤10字）",
  "subtitle": "一句副标题（≤20字）",
  "cast": [
    {{"id": "英文小写短id", "name": "角色名", "color": "#RRGGBB 主色",
      "hair": "short|long|bun|ponytail|bald|hood|hat|messy",
      "accessory": "scarf|cloak|glasses|backpack|lantern|sword|umbrella|none",
      "note": "一句话外形备注"}}
  ],
  "pages": [
    {{
      "heading": "第N页 · 小标题（≤8字）",
      "title": "本页大字标题（2-6字，最有画面感的词）",
      "narration": "旁白，1-2 句，40-70 字，像漫画旁白一样有画面感",
      "scene": {{
        "location": "场景英文关键词",
        "time": "day|dusk|night|dawn",
        "weather": "clear|rain|snow|wind|fog|storm",
        "elements": ["从词汇表里挑 2-4 个元素，按背景到前景排序"],
        "cast": ["本页出现的角色 id，最多 2 个"],
        "composition": "wide|medium|closeup|silhouette|aerial"
      }},
      "dialogue": [
        {{"speaker": "角色id", "text": "台词，≤18字，口语化", "anchor": "top_left|top_right|bottom_left|bottom_right|center"}}
      ]
    }}
  ]
}}

可用绘制元素词汇表（elements 只能从这里选）：
{json.dumps(ELEMENT_VOCAB, ensure_ascii=False)}

硬性要求：
1. 页数严格等于用户要求的页数；每页推进一小步情节，情绪有起伏，不要重复同一画面。
2. 角色连贯：cast 只需定义一次，后续页面用 id 引用；同一角色的 color/hair/accessory 必须全篇一致。
3. 画面可绘制：只有抽象图形，不要写复杂动作或手部细节；靠元素组合和构图表达。
4. 每页 dialogue 最多 2 条，anchor 分散，避免全部挤在同一角。
5. 文字用故事本身的语言；不要出现 markdown、不要出现除 JSON 外的任何字符。
"""


@dataclass
class PlanRequest:
    story: str = ""
    page_count: int = 6
    style: str = "clean_light"
    language: str = "zh"
    extra: str = ""
    # 逐页文本：给了就按「每段文本 = 每页」出分镜（视频分镜、批量配图用）
    texts: list[str] | None = None
    title: str = ""


def build_user_prompt(request: PlanRequest) -> str:
    style_desc = STYLE_DESCRIPTIONS.get(request.style, request.style)
    common = f"""风格：{request.style}（{style_desc}）
文字语言：{request.language}
补充要求：{request.extra or "无"}
"""
    if request.texts:
        rows = "\n".join(
            f"第 {i + 1} 页 · 对应原文：{text.strip()}" for i, text in enumerate(request.texts)
        )
        title_hint = f"作品标题请用：{request.title}\n" if request.title else ""
        return f"""请为下面 {len(request.texts)} 段文本逐段生成分镜，页数必须严格等于 {len(request.texts)}，
且第 i 页只表现第 i 段原文的内容。

{common}{title_hint}
分段文本（按顺序，一段一页）：
{rows}

完整上下文（仅供理解人物与情境，不要新增页面、不要合并分段）：
---
{request.story.strip() or "（同上面的分段文本）"}
---
"""

    return f"""请为下面这段故事生成 {request.page_count} 页分镜。

{common}
故事文本：
---
{request.story.strip()}
---
"""


def plan_storyboard(model: TextModel, request: PlanRequest) -> tuple[Storyboard, str]:
    """调用文本模型，返回清洗后的分镜与本页使用的原始 JSON。"""
    if request.texts:
        request.page_count = len(request.texts)
    raw = model.chat(SYSTEM_PROMPT, build_user_prompt(request), json_mode=True)
    data = extract_json(raw)
    board = Storyboard.from_dict(data)
    if request.title:
        board.title = request.title
    if request.page_count > 0:
        board.panels = board.panels[: request.page_count]
    return board, json.dumps(board.to_dict(), ensure_ascii=False, indent=2)
