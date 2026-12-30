"""单页排版：页眉 / 画面区域 / 对白气泡 / 页脚标题与旁白。"""

from __future__ import annotations

import random
from dataclasses import dataclass

from PIL import Image

from ..schema import Panel, Storyboard
from .canvas import Canvas, FontBook, with_alpha
from .character import character_plan, place_characters
from .elements import BACK_ELEMENTS, paint_element
from .styles.base import Style


# 有明确体积感、需要分槽摆放的元素：(半个身位宽度, 纵向区域)
SLOT_META = {
    "lighthouse": (0.10, "ground"),
    "tree": (0.09, "ground"),
    "door": (0.16, "ground"),
    "window": (0.15, "upper"),
    "lamp": (0.05, "ground"),
    "clock": (0.09, "upper"),
    "mirror": (0.12, "upper"),
    "boat": (0.12, "mid"),
    "train": (0.28, "ground"),
    "lantern": (0.07, "upper"),
    "crystal": (0.24, "ground"),
    "letter": (0.18, "ground"),
    "book": (0.20, "ground"),
    "candle": (0.07, "ground"),
}

SLOT_CANDIDATES = [0.80, 0.20, 0.50, 0.68, 0.32, 0.86, 0.14]


def _hit(a0: float, a1: float, b0: float, b1: float, gap: float = 0.015) -> bool:
    return a0 < b1 + gap and b0 < a1 + gap


def _assign_anchors(elements: list[str], char_xs: list[float]) -> dict[str, float]:
    """给大物件分配横向锚点：先避开人物，再避免同类物件互相压住。"""
    anchors: dict[str, float] = {}
    focus_x = char_xs[0] if char_xs else 0.35
    ordered = sorted(SLOT_CANDIDATES, key=lambda x: -abs(x - focus_x))
    used: list[tuple[str, float, float]] = []
    obstacles = [(x - 0.085, x + 0.085) for x in char_xs]

    def blocked(band: str, x0: float, x1: float) -> bool:
        # 地平线附近的远景（船等）允许被人挡住，其余避开人物
        if band != "mid":
            for o0, o1 in obstacles:
                if _hit(x0, x1, o0, o1):
                    return True
        for b, a0, a1 in used:
            # 地平线附近（mid）与地面物件会互相压住
            if (b == band) or {b, band} == {"mid", "ground"}:
                if _hit(x0, x1, a0, a1):
                    return True
        return False

    for name in elements:
        if name not in SLOT_META or name in anchors:
            continue
        half, band = SLOT_META[name]
        chosen = None
        for x in ordered:
            if x - half < 0.02 or x + half > 0.99:
                continue
            if blocked(band, x - half, x + half):
                continue
            chosen = x
            break
        if chosen is None:
            chosen = min(ordered, key=lambda x: abs(x - 0.5))
        anchors[name] = chosen
        used.append((band, chosen - half, chosen + half))
    return anchors



@dataclass
class Layout:
    width: int
    height: int
    margin: int
    art: tuple[float, float, float, float]
    footer_h: float


def compute_layout(width: int, height: int) -> Layout:
    margin = round(width * 0.05)
    header = round(height * 0.062)
    footer = round(height * 0.225)
    art = (margin, header + round(height * 0.012), width - margin, height - footer)
    return Layout(width, height, margin, art, footer)


class PageRenderer:
    def __init__(self, style: Style, fonts: FontBook, size: tuple[int, int] = (1080, 1440)) -> None:
        self.style = style
        self.fonts = fonts
        self.size = size
        self.layout = compute_layout(*size)

    # ---------- 对外 ----------
    def render(self, board: Storyboard, panel: Panel, total: int) -> Image.Image:
        style = self.style
        lay = self.layout
        rng = random.Random(hash((panel.index, board.title)) & 0xFFFFFFFF)
        page = Image.new("RGB", self.size, "#FFFFFF")
        canvas = Canvas(page, rng)
        canvas.fonts = self.fonts

        style.page_background(canvas, rng)
        art_img = self._render_art(board, panel, rng)
        page.paste(art_img, (int(lay.art[0]), int(lay.art[1])))
        canvas = Canvas(page, rng)
        canvas.fonts = self.fonts

        style.frame(canvas, lay.art)
        self._draw_bubbles(canvas, board, panel, rng)
        self._draw_header(canvas, panel, total)
        self._draw_footer(canvas, panel)
        style.page_overlay(canvas, rng, lay.art)
        return page.convert("RGB")

    def render_panel(self, board: Storyboard, panel: Panel) -> Image.Image:
        """只画画面本身（不画页眉/页脚/标题/旁白/气泡），用于视频分镜配图。"""
        rng = random.Random(hash((panel.index, board.title, "panel")) & 0xFFFFFFFF)
        box = (0.0, 0.0, float(self.size[0]), float(self.size[1]))
        art = self._render_art(board, panel, rng, box=box)
        canvas = Canvas(art, rng)
        canvas.fonts = self.fonts
        self.style.page_overlay(canvas, rng, box)
        return art.convert("RGB")

    # ---------- 画面 ----------
    def _render_art(self, board: Storyboard, panel: Panel, rng: random.Random,
                    box: tuple[float, float, float, float] | None = None) -> Image.Image:
        x0, y0, x1, y1 = box or self.layout.art
        art = Image.new("RGB", (int(x1 - x0), int(y1 - y0)), "#FFFFFF")
        c = Canvas(art, rng)
        c.fonts = self.fonts
        scene = panel.scene
        self.style.art_background(c, rng, scene)

        elements = [e.lower().strip() for e in scene.elements if e]
        back = [e for e in elements if e in BACK_ELEMENTS]
        front = [e for e in elements if e not in BACK_ELEMENTS]
        if not elements:
            back = ["hills"]

        cast_map = board.character_map()
        cast = [cast_map[cid] for cid in scene.cast if cid in cast_map]
        plan = character_plan(scene.composition, len(cast), c.w, c.h)
        char_xs = [spot["x"] / c.w for spot in plan]
        scene.anchors = _assign_anchors(front, char_xs)

        for name in back:
            paint_element(name, c, self.style, rng, scene)
        for name in front:
            paint_element(name, c, self.style, rng, scene)

        place_characters(c, self.style, cast, scene.composition, plan)

        self.style.art_overlay(c, rng, scene)
        self._draw_art_caption(c, panel)
        return c.img

    def _draw_art_caption(self, canvas: Canvas, panel: Panel) -> None:
        """画面右下角的页内小字（地点/时间），增加漫画感。"""
        location = panel.scene.location.strip()
        # 英文关键词不适合当画面文字，只保留中文地点
        if any("\u4e00" <= ch <= "\u9fff" for ch in location) and len(location) <= 12:
            bits = [location]
        else:
            bits = []
        if panel.scene.time:
            bits.append({"night": "夜", "dawn": "黎明", "dusk": "黄昏", "day": "白天"}.get(
                panel.scene.time, panel.scene.time))
        if not bits:
            return
        font = canvas.font(self.style.family, max(14, int(self.size[0] * 0.017)))
        text = " / ".join(b for b in bits if b)
        canvas.text((canvas.w - 18, canvas.h - 16), text, font,
                    fill=with_alpha(self.style.ink, 150), anchor="rs",
                    stroke_width=3, stroke_fill=with_alpha(self.style.art_bottom, 190))

    # ---------- 对白 ----------
    def _draw_bubbles(self, canvas: Canvas, board: Storyboard, panel: Panel,
                      rng: random.Random) -> None:
        if not panel.dialogue:
            return
        lay = self.layout
        ax0, ay0, ax1, ay1 = lay.art
        art_w, art_h = ax1 - ax0, ay1 - ay0
        inset = art_w * 0.045
        font_size = int(self.size[0] * 0.0265)
        pad = font_size * 0.62
        max_w = art_w * 0.52
        used: list[tuple[float, float, float, float]] = []

        cast_map = board.character_map()

        for line in panel.dialogue:
            font = canvas.font(self.style.family, font_size)
            lines = canvas.wrap(line.text, font, max_w - 2 * pad, max_lines=4)
            if not lines:
                continue
            text_w = max(font.getlength(t) for t in lines)
            speaker = cast_map.get(line.speaker)
            bw = max(text_w + 2 * pad, font_size * 4.2)
            bh = len(lines) * font_size * 1.55 + 2 * pad + (font_size * 1.05 if speaker else 0)

            anchor = line.anchor
            if anchor in {"top_left", "top_right"}:
                y = ay0 + inset
            elif anchor in {"center", "top_center"}:
                y = ay0 + art_h * 0.24
            else:
                y = ay1 - inset - bh
            x = {"top_left": ax0 + inset, "bottom_left": ax0 + inset,
                 "top_right": ax1 - inset - bw, "bottom_right": ax1 - inset - bw,
                 "center": ax0 + (art_w - bw) / 2, "top_center": ax0 + (art_w - bw) / 2}.get(
                anchor, ax1 - inset - bw)

            # 与已有气泡错开
            for _ in range(6):
                box = (x, y, x + bw, y + bh)
                if any(_overlap(box, other) for other in used):
                    y += (bh + 14) if anchor.startswith(("top", "center")) else -(bh + 14)
                else:
                    break
            y = max(ay0 + 8, min(y, ay1 - bh - 8))
            box = (x, y, x + bw, y + bh)
            used.append(box)

            tail = self._tail(box, anchor, (ax0, ay0, ax1, ay1), rng)
            self.style.draw_bubble(canvas, box, tail, lines,
                                   speaker.name if speaker else "", 1.55, font_size)

    @staticmethod
    def _tail(box, anchor: str, art: tuple[float, float, float, float],
              rng: random.Random) -> list[tuple[float, float]]:
        x0, y0, x1, y1 = box
        ax0, ay0, ax1, ay1 = art
        down = anchor.startswith("top") or anchor == "center"
        mid = (x0 + x1) / 2
        spread = (x1 - x0) * 0.12
        wobble = rng.uniform(-18, 18)
        if down:
            base_y = y1 - 2
            apex_y = min(y1 + 0.18 * (ay1 - ay0), y1 + (y1 - y0) * 1.1)
            base = [(mid - spread, base_y), (mid + spread, base_y)]
            apex = (mid + wobble, apex_y)
        else:
            base_y = y0 + 2
            apex_y = max(y0 - 0.18 * (ay1 - ay0), y0 - (y1 - y0) * 1.1)
            base = [(mid - spread, base_y), (mid + spread, base_y)]
            apex = (mid + wobble, apex_y)
        return [base[0], apex, base[1]]

    # ---------- 页眉页脚 ----------
    def _draw_header(self, canvas: Canvas, panel: Panel, total: int) -> None:
        lay = self.layout
        size = int(self.size[0] * 0.0195)
        top = lay.margin * 0.42
        heading = panel.heading or f"第 {panel.index} 页"
        self.style.heading(canvas, heading, (lay.margin, top), size)
        pn = f"P{panel.index:02d} / {total:02d}"
        self.style.page_number(canvas, pn, (self.size[0] - lay.margin, top), size)

    def _draw_footer(self, canvas: Canvas, panel: Panel) -> None:
        lay = self.layout
        style = self.style
        x0, _, x1, ay1 = lay.art
        rule_y = ay1 + self.size[1] * 0.016
        canvas.line([(x0, rule_y), (x1, rule_y)], fill=with_alpha(style.ink, 60), width=2)
        canvas.rect([x0, rule_y - 4, x0 + self.size[0] * 0.012, rule_y + 4], fill=style.accent)

        title_size = int(self.size[0] * 0.072)
        title_font = canvas.font(style.family, title_size)
        title = panel.title or panel.heading
        while title_font.getlength(title) > (x1 - x0) and title_size > 24:
            title_size -= 2
            title_font = canvas.font(style.family, title_size)
        title_y = rule_y + self.size[1] * 0.018
        style.title(canvas, title, (x0, title_y), title_size)

        narration = panel.narration
        if narration:
            nsize = int(self.size[0] * 0.0262)
            nfont = canvas.font(style.family, nsize)
            max_lines = 3
            lines = canvas.wrap(narration, nfont, x1 - x0, max_lines)
            ny = title_y + title_size * 1.22
            lh = nsize * 1.72
            for i, text in enumerate(lines):
                canvas.text((x0, ny + i * lh), text, nfont, fill=style.muted)


def _overlap(a, b, gap: float = 10) -> bool:
    return not (a[2] + gap < b[0] or b[2] + gap < a[0] or a[3] + gap < b[1] or b[3] + gap < a[1])
