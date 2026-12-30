"""端到端管线：文本 -> 分镜 -> Python 绘制 -> 图片文件 + 预览页。

对外提供三件事：
- generate()            批量：一段故事 -> N 页
- generate_from_texts() 批量：多段文本（如视频分镜）-> 每段一页
- generate_one()        单张：一段文本 -> 一张图
"""

from __future__ import annotations

import html
import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import Settings
from .llm import TextModel, build_model
from .planner import PlanRequest, plan_storyboard
from .render.canvas import FontBook
from .render.page import PageRenderer
from .render.styles import STYLE_LABELS, get_style
from .schema import Storyboard

# page  = 完整漫画页（页眉 + 画面 + 气泡 + 页脚标题/旁白）
# panel = 纯画面（满幅，无文字排版），给视频分镜等二次使用
MODES = ("page", "panel")

MIN_SIDE, MAX_SIDE = 320, 4096


@dataclass
class GenerationResult:
    storyboard: Storyboard
    style: str
    out_dir: Path
    plan_path: Path
    images: list[Path] = field(default_factory=list)
    preview_path: Path | None = None
    mode: str = "page"
    size: tuple[int, int] = (1080, 1440)


def generate(story: str, settings: Settings, style: str = "clean_light", pages: int = 6,
             out_dir: str | Path | None = None, provider: str | None = None,
             model: TextModel | None = None, extra: str = "",
             mode: str = "page", size: tuple[int, int] | None = None) -> GenerationResult:
    """批量：把一段（可连贯的）故事拆成 pages 页并绘制。"""
    style_obj = get_style(style)
    target = Path(out_dir) if out_dir else settings.out_dir
    target.mkdir(parents=True, exist_ok=True)

    model = model or build_model(settings, provider)
    request = PlanRequest(story=story, page_count=pages, style=style_obj.key, extra=extra)
    board, plan_json = plan_storyboard(model, request)

    plan_path = target / "plan.json"
    plan_path.write_text(plan_json, encoding="utf-8")
    (target / "story.txt").write_text(story, encoding="utf-8")

    result = render_board(board, settings, style_obj.key, target, mode=mode, size=size)
    result.plan_path = plan_path
    return result


def generate_from_texts(texts: list[str], settings: Settings, style: str = "clean_light",
                        out_dir: str | Path | None = None, provider: str | None = None,
                        model: TextModel | None = None, extra: str = "", title: str = "",
                        context: str = "", mode: str = "page",
                        size: tuple[int, int] | None = None) -> GenerationResult:
    """批量：按给定顺序逐段生成分镜，一段一页（页数与段落数严格一致）。"""
    texts = [t.strip() for t in texts if t and t.strip()]
    if not texts:
        raise ValueError("texts 为空：至少给一段文本")
    style_obj = get_style(style)
    target = Path(out_dir) if out_dir else settings.out_dir
    target.mkdir(parents=True, exist_ok=True)

    model = model or build_model(settings, provider)
    request = PlanRequest(story=context or "\n".join(texts), page_count=len(texts),
                          style=style_obj.key, extra=extra, texts=texts, title=title)
    board, plan_json = plan_storyboard(model, request)

    plan_path = target / "plan.json"
    plan_path.write_text(plan_json, encoding="utf-8")
    (target / "story.txt").write_text("\n".join(texts), encoding="utf-8")

    result = render_board(board, settings, style_obj.key, target, mode=mode, size=size)
    result.plan_path = plan_path
    return result


def generate_one(text: str, settings: Settings, style: str = "clean_light",
                 out_dir: str | Path | None = None, provider: str | None = None,
                 model: TextModel | None = None, extra: str = "", mode: str = "page",
                 size: tuple[int, int] | None = None) -> GenerationResult:
    """单张：一段文本 -> 一张图（内部同样走「分镜 -> 绘制」，只是页数为 1）。"""
    text = (text or "").strip()
    if not text:
        raise ValueError("text 为空")
    return generate_from_texts([text], settings, style=style, out_dir=out_dir, provider=provider,
                               model=model, extra=extra or "只表现这一段内容，构图要完整。",
                               mode=mode, size=size)


def render_board(board: Storyboard, settings: Settings, style: str,
                 out_dir: str | Path, mode: str = "page",
                 size: tuple[int, int] | None = None) -> GenerationResult:
    if mode not in MODES:
        raise ValueError(f"未知渲染模式 {mode}，可选：{', '.join(MODES)}")
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    page_size = _check_size(size or settings.page_size)
    style_obj = get_style(style)
    fonts = FontBook(settings.sans_font, settings.serif_font)
    renderer = PageRenderer(style_obj, fonts, page_size)

    images: list[Path] = []
    for panel in board.panels:
        if mode == "panel":
            image = renderer.render_panel(board, panel)
        else:
            image = renderer.render(board, panel, len(board.panels))
        path = target / f"page_{panel.index:02d}.png"
        image.save(path)
        images.append(path)

    preview = _write_preview(target, board, style_obj.key, images, mode)
    return GenerationResult(storyboard=board, style=style_obj.key, out_dir=target,
                            plan_path=target / "plan.json", images=images,
                            preview_path=preview, mode=mode, size=page_size)


def load_plan(path: str | Path) -> Storyboard:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Storyboard.from_dict(data)


def parse_size(value: str | tuple[int, int] | list[int] | None,
               default: tuple[int, int] = (1080, 1440)) -> tuple[int, int]:
    """接受 "1080x1920" / (1080, 1920) / None。"""
    if not value:
        return default
    if isinstance(value, str):
        raw = value.lower().replace("×", "x").replace("*", "x").strip()
        if "x" not in raw:
            raise ValueError(f"尺寸格式应为 1080x1440，收到 {value!r}")
        w, h = raw.split("x", 1)
        size = (int(w), int(h))
    else:
        size = (int(value[0]), int(value[1]))
    return _check_size(size)


def _check_size(size: tuple[int, int]) -> tuple[int, int]:
    w, h = size
    if not (MIN_SIDE <= w <= MAX_SIDE and MIN_SIDE <= h <= MAX_SIDE):
        raise ValueError(f"尺寸超出范围：{w}x{h}（边长需在 {MIN_SIDE}~{MAX_SIDE}）")
    return w, h


def _write_preview(out_dir: Path, board: Storyboard, style: str, images: list[Path],
                   mode: str = "page") -> Path:
    cards = []
    for panel, image in zip(board.panels, images):
        dialogue = "".join(
            f"<p class='d'><span>{html.escape(line.speaker)}</span>{html.escape(line.text)}</p>"
            for line in panel.dialogue
        )
        cards.append(f"""
      <figure>
        <img src="{image.name}" alt="{html.escape(panel.title)}">
        <figcaption>
          <h3>{html.escape(panel.heading or f'第 {panel.index} 页')}</h3>
          <p class='n'>{html.escape(panel.narration)}</p>
          {dialogue}
          <p class='tags'>{html.escape(' / '.join(panel.scene.elements))}</p>
        </figcaption>
      </figure>""")

    cast = "、".join(f"{c.name}（{c.hair}/{c.accessory}）" for c in board.cast)
    mode_text = "完整漫画页" if mode == "page" else "纯画面（无排版文字）"
    doc = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{html.escape(board.title)} · {html.escape(STYLE_LABELS.get(style, style))}</title>
<style>
  :root {{ color-scheme: light; }}
  body {{ margin: 0; padding: 40px 32px 64px; background: #16171b; color: #e8e8ea;
         font-family: "Noto Sans CJK SC", system-ui, sans-serif; }}
  header {{ max-width: 1180px; margin: 0 auto 32px; }}
  h1 {{ font-size: 30px; margin: 0 0 8px; letter-spacing: 2px; }}
  .meta {{ color: #9aa0ad; font-size: 14px; line-height: 1.8; }}
  .grid {{ max-width: 1180px; margin: 0 auto; display: grid;
           grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 28px; }}
  figure {{ margin: 0; background: #1e2027; border-radius: 10px; overflow: hidden;
            border: 1px solid #2c2f38; }}
  figure img {{ width: 100%; display: block; }}
  figcaption {{ padding: 16px 18px 20px; }}
  figcaption h3 {{ margin: 0 0 8px; font-size: 15px; color: #f0c987; font-weight: 600; }}
  .n {{ margin: 0 0 10px; font-size: 13px; line-height: 1.75; color: #b9bfca; }}
  .d {{ margin: 4px 0; font-size: 13px; color: #dfe4ec; }}
  .d span {{ color: #7fd1ff; margin-right: 8px; }}
  .tags {{ margin: 10px 0 0; font-size: 12px; color: #6f7684; }}
</style>
</head>
<body>
  <header>
    <h1>{html.escape(board.title)}</h1>
    <div class="meta">
      {html.escape(board.subtitle)}<br>
      风格：{html.escape(STYLE_LABELS.get(style, style))} · 共 {len(images)} 页 · {mode_text}<br>
      角色：{html.escape(cast) if cast else "无"}
    </div>
  </header>
  <div class="grid">{''.join(cards)}
  </div>
</body>
</html>
"""
    path = out_dir / "index.html"
    path.write_text(doc, encoding="utf-8")
    return path
