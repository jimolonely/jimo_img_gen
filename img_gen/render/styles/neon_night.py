"""neon_night：赛博朋克夜景，深紫底 + 粉/青双色描边字。"""

from __future__ import annotations

import random

from PIL import Image, ImageDraw, ImageFilter

from ..canvas import Canvas, with_alpha
from .base import Style


class NeonNight(Style):
    def __init__(self) -> None:
        super().__init__(
            key="neon_night",
            label="赛博朋克夜景",
            bg_top="#1A0B33",
            bg_bottom="#0A0518",
            ink="#EDE9FF",
            muted="#9C8FD0",
            accent="#FF2D95",
            accent2="#00F0FF",
            art_top="#2A0F52",
            art_bottom="#0B0620",
            skin="#E7DFFF",
            water="#1B0A3E",
            family="sans",
            fill_enabled=True,
            line_width=3,
            bubble_fill="#12062A",
            bubble_ink="#00F0FF",
            bubble_alpha=236,
            bubble_radius=4,
            frame_width=3,
            frame_color="#FF2D95",
            glow=True,
        )

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        canvas.vertical_gradient(self.art_top, self.art_bottom)
        canvas.radial_glow((canvas.w * 0.5, canvas.h * 0.85), canvas.w * 0.55, self.accent,
                           alpha=80, blur=70)
        canvas.radial_glow((canvas.w * 0.7, canvas.h * 0.2), canvas.w * 0.4, self.accent2,
                           alpha=60, blur=60)
        # 远处楼体剪影
        x = -10
        while x < canvas.w:
            w = rng.uniform(0.05, 0.1) * canvas.w
            h = rng.uniform(0.18, 0.4) * canvas.h
            canvas.rect((x, canvas.h * 0.88 - h, x + w, canvas.h * 0.9),
                        fill=with_alpha("#0A0418", 220))
            x += w + rng.uniform(6, 14)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 霓虹灯管（只放在上半部的空白处，避免横穿人物脸部）
        for _ in range(3):
            y = rng.uniform(0.04, 0.22) * canvas.h
            x0 = rng.uniform(0, 0.55) * canvas.w
            x1 = x0 + rng.uniform(0.1, 0.24) * canvas.w
            color = self.accent if rng.random() < 0.5 else self.accent2
            canvas.line([(x0, y), (x1, y)], fill=with_alpha(color, 55), width=6)
            canvas.line([(x0, y), (x1, y)], fill=with_alpha(color, 200), width=2)
        # 光晕扫过
        canvas.radial_glow((canvas.w * rng.uniform(0.2, 0.8), canvas.h * 0.5),
                           canvas.w * 0.3, self.accent2, alpha=40, blur=60)
        self.scanlines_art(canvas)

    def scanlines_art(self, canvas: Canvas) -> None:
        for y in range(0, canvas.h, 8):
            canvas.line([(0, y), (canvas.w, y)], fill=with_alpha("#000000", 14), width=1)

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        # 粉色错位描边 + 青色主描边
        canvas.rect((x0 - 4, y0 - 4, x1 - 4, y1 - 4), outline=with_alpha(self.accent, 200), width=2)
        canvas.rect(box, outline=self.accent2, width=3)

    def title(self, canvas: Canvas, text: str, xy, size: int) -> None:
        font = canvas.font(self.family, size)
        # 发光底层
        layer = Image.new("RGBA", canvas.img.size, (0, 0, 0, 0))
        glow = Canvas(layer)
        glow.fonts = canvas.fonts
        glow.text(xy, text, font, fill=with_alpha(self.accent, 220), stroke_width=3,
                  stroke_fill=with_alpha(self.accent, 220))
        glow.text(xy, text, font, fill=with_alpha(self.accent2, 150), stroke_width=2,
                  stroke_fill=with_alpha(self.accent2, 150))
        canvas.paste(layer.filter(ImageFilter.GaussianBlur(16)))
        # 粉/青双色错位描边
        canvas.text((xy[0] - 4, xy[1] + 2), text, font, fill=self.accent, stroke_width=3,
                    stroke_fill=self.accent)
        canvas.text((xy[0] + 4, xy[1] - 2), text, font, fill=self.accent2, stroke_width=3,
                    stroke_fill=self.accent2)
        canvas.text(xy, text, font, fill="#FFFFFF")

    def heading(self, canvas: Canvas, text: str, xy, size: int) -> None:
        canvas.text(xy, text, canvas.font(self.family, size), fill="#FFFFFF", stroke_width=1,
                    stroke_fill=self.accent)

    def draw_bubble(self, canvas: Canvas, box, tail, lines, speaker: str,
                    line_gap: float, font_size: int) -> None:
        layer = Image.new("RGBA", canvas.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        d.rounded_rectangle(box, radius=4, outline=with_alpha(self.accent2, 255), width=3)
        if tail:
            d.polygon(tail, outline=with_alpha(self.accent2, 255), width=3)
        canvas.paste(layer.filter(ImageFilter.GaussianBlur(10)))

        if tail:
            canvas.polygon(tail, fill=with_alpha(self.bubble_fill, self.bubble_alpha),
                           outline=self.bubble_ink, width=2)
        canvas.rect(box, fill=with_alpha(self.bubble_fill, self.bubble_alpha),
                    outline=self.bubble_ink, width=3, radius=4)
        font = canvas.font(self.family, font_size)
        pad = font_size * 0.62
        y = box[1] + pad * 0.7
        if speaker:
            tag_font = canvas.font(self.family, max(14, int(font_size * 0.72)))
            canvas.text((box[0] + pad, y), speaker.upper() if speaker.isascii() else speaker,
                        tag_font, fill=self.accent)
            y += tag_font.size * 1.5
        for line in lines:
            canvas.text((box[0] + pad, y), line, font, fill=self.ink)
            y += font_size * line_gap

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.scanlines(canvas, "#000000", alpha=10, step=5, box=art)
        self.vignette(canvas, "#000000", strength=130, spread=0.08)
