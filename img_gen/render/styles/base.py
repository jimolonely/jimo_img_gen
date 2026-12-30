"""风格基类：一套调色板 + 若干可覆写的绘制钩子。"""

from __future__ import annotations

import random
from dataclasses import dataclass

from ..canvas import Canvas, hex_to_rgb, mix, with_alpha


@dataclass
class Style:
    key: str
    label: str
    # 页面
    bg_top: str
    bg_bottom: str
    ink: str
    muted: str
    accent: str
    accent2: str
    # 画面区域
    art_top: str = ""
    art_bottom: str = ""
    skin: str = "#F0D5BC"
    water: str = ""               # 水面颜色，留空则按调色板推导
    family: str = "sans"          # sans | serif
    fill_enabled: bool = True     # False = 纯线稿
    line_width: int = 3
    # 气泡
    bubble_fill: str = "#FFFFFF"
    bubble_ink: str = "#111111"
    bubble_alpha: int = 236
    bubble_radius: int = 18
    # 画框
    frame_width: int = 4
    frame_color: str = ""
    glow: bool = False

    def __post_init__(self) -> None:
        self.art_top = self.art_top or self.bg_top
        self.art_bottom = self.art_bottom or self.bg_bottom
        self.frame_color = self.frame_color or self.ink

    # ---------- 颜色工具 ----------
    def solid(self, role: str = "ink") -> str:
        return {
            "ink": self.ink,
            "muted": self.muted,
            "accent": self.accent,
            "accent2": self.accent2,
            "bg": self.bg_top,
        }.get(role, role)

    def area(self, role: str = "muted", tint: float = 0.0) -> str | None:
        """可填充的颜色；线稿风格返回 None，只画描边。"""
        if not self.fill_enabled:
            return None
        color = self.solid(role)
        return mix(color, self.ink, tint) if tint else color

    def ink_alpha(self, alpha: int) -> tuple[int, int, int, int]:
        return with_alpha(self.ink, alpha)

    def water_fill(self) -> str | None:
        if not self.fill_enabled:
            return None
        return self.water or mix(self.bg_bottom, self.ink, 0.22)

    def cloud_fill(self) -> str | None:
        if not self.fill_enabled:
            return None
        return mix(self.art_bottom, self.ink, 0.10)

    def hair_fill(self) -> str:
        """头发的深色，与肤色拉开对比（深色背景风格也不能用白色）。"""
        return mix(self.skin, "#141414", 0.86)

    def accent_alpha(self, alpha: int) -> tuple[int, int, int, int]:
        return with_alpha(self.accent, alpha)

    # ---------- 钩子 ----------
    def page_background(self, canvas: Canvas, rng: random.Random) -> None:
        canvas.vertical_gradient(self.bg_top, self.bg_bottom)

    def art_background(self, canvas: Canvas, rng: random.Random, scene) -> None:
        canvas.vertical_gradient(self.art_top, self.art_bottom)

    def art_overlay(self, canvas: Canvas, rng: random.Random, scene) -> None:
        """前景叠加层（速度线、网格等）。"""

    def page_overlay(self, canvas: Canvas, rng: random.Random, art=None) -> None:
        """整页叠加层（暗角、扫描线等）。art 为画面区域矩形。"""

    def frame(self, canvas: Canvas, box: tuple[float, float, float, float]) -> None:
        canvas.rect(box, fill=None, outline=self.frame_color, width=self.frame_width)

    def heading(self, canvas: Canvas, text: str, xy: tuple[float, float], size: int) -> None:
        canvas.text(xy, text, canvas.font(self.family, size), fill=self.accent)

    def page_number(self, canvas: Canvas, text: str, xy: tuple[float, float], size: int) -> None:
        canvas.text(xy, text, canvas.font(self.family, size), fill=self.muted)

    def title(self, canvas: Canvas, text: str, xy: tuple[float, float], size: int) -> None:
        canvas.text(xy, text, canvas.font(self.family, size), fill=self.ink)

    def narration(self, canvas: Canvas, text: str, box: tuple[float, float, float, float],
                  size: int) -> float:
        font = canvas.font(self.family, size)
        return canvas.paragraph(text, box, font, fill=self.muted, line_gap=1.7)

    def draw_bubble(self, canvas: Canvas, box: tuple[float, float, float, float],
                    tail: list[tuple[float, float]] | None, lines: list[str],
                    speaker: str, line_gap: float, font_size: int) -> None:
        radius = self.bubble_radius
        if tail:
            canvas.polygon(tail, fill=self.bubble_fill, outline=None)
        canvas.rect(box, fill=with_alpha(self.bubble_fill, self.bubble_alpha),
                    outline=self.bubble_ink, width=max(2, self.line_width), radius=radius)
        if tail:
            # 重绘连接处，盖住气泡边缘的接缝
            canvas.polygon(tail, fill=self.bubble_fill, outline=None)
            canvas.rect(box, fill=None, outline=self.bubble_ink,
                        width=max(2, self.line_width), radius=radius)
        font = canvas.font(self.family, font_size)
        pad = font_size * 0.62
        y = box[1] + pad * 0.7
        if speaker:
            tag_font = canvas.font(self.family, max(14, int(font_size * 0.72)))
            canvas.text((box[0] + pad, y), speaker, tag_font, fill=self.accent)
            y += tag_font.size * 1.5
        for line in lines:
            canvas.text((box[0] + pad, y), line, font, fill=self.bubble_ink)
            y += font_size * line_gap

    # ---------- 装饰工具（供具体风格调用） ----------
    def speed_lines(self, canvas: Canvas, center: tuple[float, float], count: int,
                    color: str, alpha: int = 90, width: int = 3,
                    inner: float = 0.35, outer: float = 1.25) -> None:
        import math
        cx, cy = center
        max_r = math.hypot(canvas.w, canvas.h)
        for i in range(count):
            angle = (i / count) * math.tau + canvas.rng.uniform(-0.02, 0.02)
            r0 = max_r * inner * canvas.rng.uniform(0.75, 1.05)
            r1 = max_r * outer * canvas.rng.uniform(0.8, 1.0)
            p0 = (cx + math.cos(angle) * r0, cy + math.sin(angle) * r0)
            p1 = (cx + math.cos(angle) * r1, cy + math.sin(angle) * r1)
            canvas.line([p0, p1], fill=with_alpha(color, alpha), width=width)

    def halftone(self, canvas: Canvas, box: tuple[float, float, float, float],
                 color: str, step: int = 14, radius: float = 2.0, alpha: int = 60) -> None:
        x0, y0, x1, y1 = box
        y = y0
        while y < y1:
            x = x0
            while x < x1:
                canvas.alpha_shape_ellipse([x - radius, y - radius, x + radius, y + radius],
                                           color, alpha)
                x += step
            y += step

    def ink_of(self, role: str = "ink", lighten: float = 0.0) -> str:
        color = self.solid(role)
        return mix(color, "#FFFFFF", lighten) if lighten else color

    def vignette(self, canvas: Canvas, color: str = "#000000", strength: int = 90,
                 spread: float = 0.15) -> None:
        from PIL import Image, ImageDraw, ImageFilter, ImageOps

        w, h = canvas.img.size
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).ellipse([-w * spread, -h * spread * 0.7,
                                      w * (1 + spread), h * (1 + spread * 0.7)], fill=255)
        mask = mask.filter(ImageFilter.GaussianBlur(w * 0.10))
        mask = ImageOps.invert(mask).point(lambda v: int(v * strength / 255))
        layer = Image.new("RGBA", (w, h), with_alpha(color, 255))
        layer.putalpha(mask)
        canvas.img.paste(layer, (0, 0), layer)
        canvas.draw = ImageDraw.Draw(canvas.img, "RGBA")

    def scanlines(self, canvas: Canvas, color: str = "#000000", alpha: int = 16,
                  step: int = 4, box=None) -> None:
        x0, y0, x1, y1 = box or (0, 0, canvas.w, canvas.h)
        for y in range(int(y0), int(y1), step):
            canvas.line([(x0, y), (x1, y)], fill=with_alpha(color, alpha), width=1)

    @staticmethod
    def contrast_text(bg: str) -> str:
        r, g, b = hex_to_rgb(bg)
        return "#111111" if (0.299 * r + 0.587 * g + 0.114 * b) > 150 else "#F5F5F5"
