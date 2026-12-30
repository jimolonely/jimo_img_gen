"""clean_light：浅色极简，白底 + 黑色大字。"""

from __future__ import annotations

import random

from ..canvas import Canvas, with_alpha
from .base import Style


class CleanLight(Style):
    def __init__(self) -> None:
        super().__init__(
            key="clean_light",
            label="浅色极简",
            bg_top="#FCFCFA",
            bg_bottom="#F1F0EB",
            ink="#141414",
            muted="#6F6F6A",
            accent="#141414",
            accent2="#B7B5AC",
            art_top="#F8F8F5",
            art_bottom="#ECEBE4",
            family="sans",
            fill_enabled=False,
            line_width=2,
            bubble_fill="#FFFFFF",
            bubble_ink="#141414",
            bubble_alpha=245,
            bubble_radius=6,
            frame_width=2,
        )

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        canvas.rect(box, outline=self.ink, width=2)
        tick = 22
        for (x, y, dx, dy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
            canvas.line([(x, y), (x + dx * tick, y)], fill=self.ink, width=3)
            canvas.line([(x, y), (x, y + dy * tick)], fill=self.ink, width=3)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 底部刻度线 + 一条细分割线，制造编辑感
        y = canvas.h - 26
        canvas.line([(28, y), (canvas.w - 28, y)], fill=with_alpha(self.ink, 70), width=1)
        for i in range(0, 11):
            x = 28 + (canvas.w - 56) * i / 10
            canvas.line([(x, y), (x, y + (10 if i % 5 == 0 else 5))],
                        fill=with_alpha(self.ink, 90), width=1)

    def title(self, canvas: Canvas, text: str, xy, size: int) -> None:
        canvas.text(xy, text, canvas.font(self.family, size), fill=self.ink)

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.vignette(canvas, "#000000", strength=26, spread=0.05)
