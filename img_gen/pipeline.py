"""端到端管线：故事文本 -> 分镜 -> Python 绘制 -> 图片文件 + 预览页。"""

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


@dataclass
class GenerationResult:
    storyboard: Storyboard
    style: str
    out_dir: Path
    plan_path: Path
    images: list[Path] = field(default_factory=list)
    preview_path: Path | None = None


def generate(story: str, settings: Settings, style: str = "clean_light", pages: int = 6,
             out_dir: str | Path | None = None, provider: str | None = None,
             model: TextModel | None = None, extra: str = "") -> GenerationResult:
    style_obj = get_style(style)
    target = Path(out_dir) if out_dir else settings.out_dir
    target.mkdir(parents=True, exist_ok=True)

    model = model or build_model(settings, provider)
    request = PlanRequest(story=story, page_count=pages, style=style_obj.key, extra=extra)
    board, plan_json = plan_storyboard(model, request)

    plan_path = target / "plan.json"
    plan_path.write_text(plan_json, encoding="utf-8")
    (target / "story.txt").write_text(story, encoding="utf-8")

    result = render_board(board, settings, style_obj.key, target)
    result.plan_path = plan_path
    return result


def render_board(board: Storyboard, settings: Settings, style: str,
                 out_dir: str | Path) -> GenerationResult:
    style_obj = get_style(style)
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    fonts = FontBook(settings.sans_font, settings.serif_font)
    renderer = PageRenderer(style_obj, fonts, settings.page_size)

    images: list[Path] = []
    for panel in board.panels:
        image = renderer.render(board, panel, len(board.panels))
        path = target / f"page_{panel.index:02d}.png"
        image.save(path)
        images.append(path)

    preview = _write_preview(target, board, style_obj.key, images)
    return GenerationResult(storyboard=board, style=style_obj.key, out_dir=target,
                            plan_path=target / "plan.json", images=images, preview_path=preview)


def load_plan(path: str | Path) -> Storyboard:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return Storyboard.from_dict(data)


def _write_preview(out_dir: Path, board: Storyboard, style: str, images: list[Path]) -> Path:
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
      风格：{html.escape(STYLE_LABELS.get(style, style))} · 共 {len(images)} 页<br>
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
