"""anime_jp：日本动漫，高饱和色块 + 漫画式速度线。"""

from __future__ import annotations

import random

from ..canvas import Canvas, mix
from .base import Style


class AnimeJP(Style):
    def __init__(self) -> None:
        super().__init__(
            key="anime_jp",
            label="日本动漫",
            bg_top="#FFF6E4",
            bg_bottom="#FFE3BE",
            ink="#161B2E",
            muted="#5C6377",
            accent="#E8342A",
            accent2="#1E63D8",
            art_top="#5FC0F0",
            art_bottom="#D9F1FF",
            skin="#FFE4CE",
            water="#1B3FA8",
            family="sans",
            fill_enabled=True,
            line_width=4,
            bubble_fill="#FFFFFF",
            bubble_ink="#161B2E",
            bubble_alpha=250,
            bubble_radius=22,
            frame_width=5,
            frame_color="#161B2E",
        )

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        top, bottom = self.art_top, self.art_bottom
        if scene.time in {"night"}:
            top, bottom = "#23306B", "#4A3E86"
        elif scene.time == "dusk":
            top, bottom = "#F4745B", "#FFC978"
        elif scene.time == "dawn":
            top, bottom = "#8E7BC8", "#FFD9C2"
        canvas.vertical_gradient(top, bottom)
        # 云隙光
        if self.fill_enabled:
            for i in range(3):
                x = canvas.w * (0.15 + i * 0.3)
                canvas.alpha_shape_polygon([(x, 0), (x + canvas.w * 0.1, 0),
                                            (x + canvas.w * 0.3, canvas.h * 0.7),
                                            (x + canvas.w * 0.05, canvas.h * 0.7)],
                                           "#FFFFFF", 26)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 漫画速度线（集中在画面外圈，不干扰主体）
        focus = (canvas.w * rng.uniform(0.3, 0.62), canvas.h * 0.62)
        self.speed_lines(canvas, focus, 38, "#FFFFFF", alpha=80, width=3, inner=0.46, outer=1.1)
        self.speed_lines(canvas, focus, 14, self.ink, alpha=40, width=2, inner=0.55, outer=1.0)
        # 网点
        self.halftone(canvas, (0, canvas.h * 0.86, canvas.w, canvas.h),
                      self.ink, step=15, radius=2.4, alpha=42)

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        canvas.rect(box, fill=None, outline=self.ink, width=5)
        canvas.rect((x0 - 8, y0 - 8, x1 + 8, y1 + 8), outline=self.accent, width=3)

    def title(self, canvas: Canvas, text: str, xy, size: int) -> None:
        font = canvas.font(self.family, size)
        # 斜切色块底 + 白字黑边，动漫标题感
        w = font.getlength(text)
        y0 = xy[1]
        canvas.polygon([(xy[0] - size * 0.15, y0 + size * 0.50),
                        (xy[0] + w + size * 0.22, y0 + size * 0.30),
                        (xy[0] + w + size * 0.12, y0 + size * 0.98),
                        (xy[0] - size * 0.24, y0 + size * 1.12)], fill=self.accent)
        canvas.text((xy[0], y0), text, font, fill="#FFFFFF", stroke_width=3, stroke_fill=self.ink)

    def heading(self, canvas: Canvas, text: str, xy, size: int) -> None:
        font = canvas.font(self.family, size)
        w = font.getlength(text)
        canvas.rect((xy[0] - 10, xy[1] - 4, xy[0] + w + 10, xy[1] + size * 1.35),
                    fill=self.accent2, radius=4)
        canvas.text(xy, text, font, fill="#FFFFFF")

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.vignette(canvas, mix(self.ink, "#000000", 0.3), strength=60, spread=0.08)
