"""bw_lineart：黑底白线，几何线稿装饰。"""

from __future__ import annotations

import random

from ..canvas import Canvas, with_alpha
from .base import Style


class BWLineart(Style):
    def __init__(self) -> None:
        super().__init__(
            key="bw_lineart",
            label="黑白线框",
            bg_top="#0A0A0B",
            bg_bottom="#111113",
            ink="#F4F4F2",
            muted="#9C9C99",
            accent="#FFFFFF",
            accent2="#7C7C79",
            art_top="#0B0B0D",
            art_bottom="#161618",
            family="sans",
            fill_enabled=False,
            line_width=2,
            bubble_fill="#0B0B0D",
            bubble_ink="#F4F4F2",
            bubble_alpha=250,
            bubble_radius=0,
            frame_width=3,
        )

    def page_background(self, canvas: Canvas, rng: random.Random) -> None:
        canvas.vertical_gradient(self.bg_top, self.bg_bottom)
        canvas.grain(0.06)

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        canvas.vertical_gradient(self.art_top, self.art_bottom)
        # 斜向细网格，线稿底纹
        step = 46
        for x in range(-canvas.h, canvas.w + canvas.h, step):
            canvas.line([(x, 0), (x + canvas.h, canvas.h)], fill=with_alpha(self.ink, 17), width=1)

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        canvas.rect(box, outline=self.ink, width=3)
        canvas.rect((x0 + 8, y0 + 8, x1 - 8, y1 - 8), outline=with_alpha(self.ink, 90), width=1)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 几何线稿装饰：同心圆、十字准星、扇形弧
        cx, cy = canvas.w * rng.choice([0.16, 0.84]), canvas.h * rng.uniform(0.18, 0.3)
        for i in range(3):
            canvas.circle((cx, cy), 26 + i * 22, outline=with_alpha(self.ink, 140 - i * 34), width=2)
        for i in range(2):
            canvas.line([(cx - 70 - i * 10, cy), (cx + 70 + i * 10, cy)],
                        fill=with_alpha(self.ink, 70), width=1)
            canvas.line([(cx, cy - 70 - i * 10), (cx, cy + 70 + i * 10)],
                        fill=with_alpha(self.ink, 70), width=1)
        # 圆弧装饰
        ox, oy = canvas.w * rng.uniform(0.15, 0.85), canvas.h * 0.95
        for i in range(5):
            r = 90 + i * 46
            canvas.draw.arc([ox - r, oy - r, ox + r, oy + r], start=200, end=340,
                            fill=with_alpha(self.ink, 60), width=2)
        # 右下角点阵
        self.halftone(canvas, (canvas.w * 0.72, canvas.h * 0.06, canvas.w * 0.98, canvas.h * 0.2),
                      self.ink, step=16, radius=1.6, alpha=45)
        # 速度线
        self.speed_lines(canvas, (canvas.w * 0.5, canvas.h * 0.55), 26, self.ink, alpha=40,
                         width=1, inner=0.5, outer=1.05)

    def draw_bubble(self, canvas: Canvas, box, tail, lines, speaker: str,
                    line_gap: float, font_size: int) -> None:
        if tail:
            canvas.polygon(tail, fill=self.bubble_fill, outline=self.bubble_ink, width=2)
        canvas.rect(box, fill=self.bubble_fill, outline=self.bubble_ink, width=2)
        font = canvas.font(self.family, font_size)
        pad = font_size * 0.62
        y = box[1] + pad * 0.7
        if speaker:
            tag_font = canvas.font(self.family, max(14, int(font_size * 0.72)))
            canvas.text((box[0] + pad, y), f"[{speaker}]", tag_font, fill=self.accent)
            y += tag_font.size * 1.5
        for line in lines:
            canvas.text((box[0] + pad, y), line, font, fill=self.bubble_ink)
            y += font_size * line_gap

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.vignette(canvas, "#000000", strength=110, spread=0.12)
