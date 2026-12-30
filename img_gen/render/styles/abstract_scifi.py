"""abstract_scifi：深色霓虹渐变 + 网格线。"""

from __future__ import annotations

import random

from ..canvas import Canvas, with_alpha
from .base import Style


class AbstractScifi(Style):
    def __init__(self) -> None:
        super().__init__(
            key="abstract_scifi",
            label="抽象科幻",
            bg_top="#05070F",
            bg_bottom="#0B1226",
            ink="#D8ECFF",
            muted="#7E95BC",
            accent="#00E5FF",
            accent2="#7A5CFF",
            art_top="#04060E",
            art_bottom="#0E1A3A",
            skin="#DCEBFF",
            water="#0B1B3A",
            family="sans",
            fill_enabled=True,
            line_width=2,
            bubble_fill="#08101F",
            bubble_ink="#00E5FF",
            bubble_alpha=232,
            bubble_radius=8,
            frame_width=2,
            frame_color="#00E5FF",
        )

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        canvas.vertical_gradient(self.art_top, self.art_bottom)
        canvas.radial_glow((canvas.w * 0.5, canvas.h * 0.42), canvas.w * 0.6, self.accent2,
                           alpha=90, blur=60)
        # 水平网格
        for i in range(1, 16):
            y = canvas.h * i / 16
            canvas.line([(0, y), (canvas.w, y)], fill=with_alpha(self.accent, 22), width=1)
        for i in range(1, 13):
            x = canvas.w * i / 12
            canvas.line([(x, 0), (x, canvas.h)], fill=with_alpha(self.accent, 16), width=1)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 透视网格，向灭点收束
        vp = (canvas.w * 0.5, canvas.h * 0.52)
        for i in range(-6, 7):
            canvas.line([vp, (canvas.w * 0.5 + i * canvas.w * 0.16, canvas.h)],
                        fill=with_alpha(self.accent, 40), width=1)
        for i in range(6):
            y = vp[1] + (canvas.h - vp[1]) * (i / 6) ** 2
            canvas.line([(0, y), (canvas.w, y)], fill=with_alpha(self.accent, 30), width=1)
        # 漂浮几何
        for _ in range(5):
            x, y = rng.uniform(0.05, 0.9) * canvas.w, rng.uniform(0.05, 0.85) * canvas.h
            s = rng.uniform(18, 46)
            canvas.rect((x, y, x + s, y + s), outline=with_alpha(self.accent2, 130), width=1)
        canvas.circle(vp, canvas.h * 0.03, fill=None, outline=with_alpha(self.accent, 200), width=2)
        canvas.radial_glow(vp, canvas.h * 0.16, self.accent, alpha=90, blur=40)

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        canvas.rect(box, outline=with_alpha(self.accent, 220), width=2)
        arm = 26
        for (x, y, dx, dy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
            canvas.line([(x, y), (x + dx * arm, y)], fill=self.accent2, width=4)
            canvas.line([(x, y), (x, y + dy * arm)], fill=self.accent2, width=4)

    def title(self, canvas: Canvas, text: str, xy, size: int) -> None:
        from PIL import Image, ImageDraw, ImageFilter

        font = canvas.font(self.family, size)
        layer = Image.new("RGBA", canvas.img.size, (0, 0, 0, 0))
        glow = Canvas(layer)
        glow.fonts = canvas.fonts
        glow.text(xy, text, font, fill=with_alpha(self.accent, 210))
        canvas.paste(layer.filter(ImageFilter.GaussianBlur(14)))
        canvas.text(xy, text, font, fill="#EAF6FF", stroke_width=1, stroke_fill=self.accent)

    def draw_bubble(self, canvas: Canvas, box, tail, lines, speaker: str,
                    line_gap: float, font_size: int) -> None:
        if tail:
            canvas.polygon(tail, fill=self.bubble_fill, outline=self.bubble_ink, width=2)
        canvas.rect(box, fill=with_alpha(self.bubble_fill, self.bubble_alpha),
                    outline=self.bubble_ink, width=2, radius=self.bubble_radius)
        font = canvas.font(self.family, font_size)
        pad = font_size * 0.62
        y = box[1] + pad * 0.7
        if speaker:
            tag_font = canvas.font(self.family, max(14, int(font_size * 0.72)))
            canvas.text((box[0] + pad, y), f"// {speaker}", tag_font, fill=self.accent2)
            y += tag_font.size * 1.5
        for line in lines:
            canvas.text((box[0] + pad, y), line, font, fill=self.ink)
            y += font_size * line_gap

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.scanlines(canvas, self.accent, alpha=8, step=5, box=art)
        self.vignette(canvas, "#000000", strength=120, spread=0.1)
