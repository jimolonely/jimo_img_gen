"""warm_paper：米色纸质 + 衬线字。"""

from __future__ import annotations

import random

from ..canvas import Canvas, mix, with_alpha
from .base import Style


class WarmPaper(Style):
    def __init__(self) -> None:
        super().__init__(
            key="warm_paper",
            label="暖调纸质",
            bg_top="#F5EAD8",
            bg_bottom="#E9D7BA",
            ink="#4A3526",
            muted="#8A7157",
            accent="#B4552F",
            accent2="#4C6B4F",
            art_top="#F2E4CA",
            art_bottom="#E1CDAB",
            skin="#EFD8B8",
            water="#C0A57F",
            family="serif",
            fill_enabled=True,
            line_width=3,
            bubble_fill="#FBF3E2",
            bubble_ink="#4A3526",
            bubble_alpha=240,
            bubble_radius=10,
            frame_width=3,
        )

    def page_background(self, canvas: Canvas, rng: random.Random) -> None:
        canvas.vertical_gradient(self.bg_top, self.bg_bottom)
        canvas.grain(0.09)

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        top, bottom = self.art_top, self.art_bottom
        if scene.time == "night":
            top, bottom = "#D8C49F", "#C2A87F"
        elif scene.time in {"dusk", "dawn"}:
            top, bottom = "#F0D3A8", "#DDB98A"
        canvas.vertical_gradient(top, bottom)
        canvas.grain(0.07)
        # 纸张纤维
        for _ in range(28):
            x = rng.uniform(0, canvas.w)
            y = rng.uniform(0, canvas.h)
            canvas.line([(x, y), (x + rng.uniform(20, 70), y + rng.uniform(-3, 3))],
                        fill=with_alpha(self.ink, rng.randint(8, 20)), width=1)

    def frame(self, canvas: Canvas, box) -> None:
        x0, y0, x1, y1 = box
        canvas.rect(box, outline=self.ink, width=3)
        canvas.rect((x0 + 9, y0 + 9, x1 - 9, y1 - 9), outline=with_alpha(self.ink, 110), width=1)
        # 四角藤蔓
        for (x, y, dx, dy) in [(x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)]:
            canvas.line([(x + dx * 8, y + dy * 8), (x + dx * 40, y + dy * 8)],
                        fill=self.accent, width=3)
            canvas.line([(x + dx * 8, y + dy * 8), (x + dx * 8, y + dy * 40)],
                        fill=self.accent, width=3)
            canvas.circle((x + dx * 18, y + dy * 18), 3.5, fill=self.accent)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        # 柔和的曝光/暗角，像老照片
        self.vignette(canvas, mix(self.ink, "#3A2A18", 0.5), strength=60, spread=0.06)

    def title(self, canvas: Canvas, text: str, xy, size: int) -> None:
        canvas.text(xy, text, canvas.font("serif", size), fill=self.ink, spacing=2)

    def heading(self, canvas: Canvas, text: str, xy, size: int) -> None:
        canvas.text(xy, text, canvas.font("serif", size), fill=self.accent)

    def narration(self, canvas: Canvas, text: str, box, size: int) -> float:
        return canvas.paragraph(text, box, canvas.font("serif", size), fill=self.muted, line_gap=1.8)

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        self.vignette(canvas, "#5A4028", strength=70, spread=0.04)
