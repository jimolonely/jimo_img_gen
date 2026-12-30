"""画布：在 Pillow 之上提供排版、渐变、发光、曲线等绘制能力。"""

from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

LINE_START_FORBIDDEN = "，。、！？；：）】」』’”%,.!?;:)]}"


def hex_to_rgb(color: str) -> tuple[int, int, int]:
    color = (color or "").strip().lstrip("#")
    if len(color) == 3:
        color = "".join(ch * 2 for ch in color)
    if len(color) != 6:
        return (0, 0, 0)
    try:
        return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (0, 0, 0)


def mix(c1: str, c2: str, t: float) -> str:
    a, b = hex_to_rgb(c1), hex_to_rgb(c2)
    t = max(0.0, min(1.0, t))
    return "#" + "".join(f"{round(a[i] + (b[i] - a[i]) * t):02X}" for i in range(3))


def with_alpha(color: str, alpha: int) -> tuple[int, int, int, int]:
    r, g, b = hex_to_rgb(color)
    return (r, g, b, max(0, min(255, alpha)))


def bezier(points: list[tuple[float, float]], steps: int = 32) -> list[tuple[float, float]]:
    """任意阶贝塞尔曲线采样。"""
    n = len(points) - 1
    if n < 1:
        return list(points)
    out = []
    for i in range(steps + 1):
        t = i / steps
        x = y = 0.0
        for k, (px, py) in enumerate(points):
            coeff = math.comb(n, k) * (t ** k) * ((1 - t) ** (n - k))
            x += px * coeff
            y += py * coeff
        out.append((x, y))
    return out


def wave_points(x0: float, x1: float, y: float, amp: float, cycles: float, steps: int = 60,
                phase: float = 0.0) -> list[tuple[float, float]]:
    pts = []
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        pts.append((x, y + math.sin(t * cycles * math.tau + phase) * amp))
    return pts


class FontBook:
    def __init__(self, sans: str, serif: str) -> None:
        self.paths = {"sans": sans, "serif": serif}
        self._cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def get(self, family: str, size: int) -> ImageFont.FreeTypeFont:
        path = self.paths.get(family) or self.paths["sans"]
        key = (path, max(8, int(size)))
        if key not in self._cache:
            self._cache[key] = ImageFont.truetype(path, key[1])
        return self._cache[key]

    @staticmethod
    def family_path(family: str) -> str:
        return family


class Canvas:
    """一个可绘制的图层，封装常用图形与文字排版。

    底图统一用 RGB，绘图上下文用 "RGBA" 混合模式，这样半透明颜色是叠加而不是覆盖；
    需要透明度的复杂图形先画在单独的 RGBA 图层上，再用 paste 贴回。
    """

    def __init__(self, image: Image.Image, rng: random.Random | None = None) -> None:
        self.img = image if image.mode == "RGB" else image.convert("RGB")
        self.draw = ImageDraw.Draw(self.img, "RGBA")
        self.rng = rng or random.Random(0)
        self.fonts: FontBook | None = None

    def paste(self, layer: Image.Image) -> None:
        """把 RGBA 图层按 alpha 贴回画布。"""
        if layer.size != self.img.size:
            layer = layer.crop((0, 0, self.img.width, self.img.height))
        self.img.paste(layer, (0, 0), layer)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    # ---------- 基础属性 ----------
    @property
    def size(self) -> tuple[int, int]:
        return self.img.size

    @property
    def w(self) -> int:
        return self.img.size[0]

    @property
    def h(self) -> int:
        return self.img.size[1]

    # ---------- 渐变与质感 ----------
    def vertical_gradient(self, top: str, bottom: str, box: tuple[float, float, float, float] | None = None) -> None:
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        height = max(1, int(y1 - y0))
        for i in range(height):
            color = mix(top, bottom, i / max(1, height - 1))
            self.draw.line([(x0, y0 + i), (x1, y0 + i)], fill=color)

    def radial_glow(self, center: tuple[float, float], radius: float, color: str,
                    alpha: int = 120, blur: int = 40) -> None:
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        cx, cy = center
        steps = 12
        for i in range(steps, 0, -1):
            r = radius * i / steps
            a = int(alpha * (1 - i / (steps + 1)) ** 1.6)
            d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=with_alpha(color, a))
        layer = layer.filter(ImageFilter.GaussianBlur(blur))
        self.paste(layer)

    def grain(self, strength: float = 0.10) -> None:
        noise = Image.effect_noise(self.img.size, 28).convert("RGB")
        textured = ImageChops.multiply(self.img, noise)
        self.img = Image.blend(self.img, textured, strength)
        self.draw = ImageDraw.Draw(self.img, "RGBA")

    def blur_region(self, radius: int = 0) -> None:  # 占位，供风格扩展
        if radius > 0:
            self.img = self.img.filter(ImageFilter.GaussianBlur(radius))
            self.draw = ImageDraw.Draw(self.img, "RGBA")

    # ---------- 图形 ----------
    def polygon(self, points: list[tuple[float, float]], fill=None, outline=None,
                width: int = 0) -> None:
        pts = [(float(x), float(y)) for x, y in points]
        if len(pts) < 3:
            return
        self.draw.polygon(pts, fill=fill)
        if outline and width > 0:
            self.draw.line(pts + [pts[0]], fill=outline, width=width, joint="curve")

    def line(self, points: list[tuple[float, float]], fill, width: int = 2) -> None:
        pts = [(float(x), float(y)) for x, y in points]
        if len(pts) < 2:
            return
        self.draw.line(pts, fill=fill, width=width, joint="curve")

    def circle(self, center: tuple[float, float], r: float, fill=None, outline=None, width: int = 2) -> None:
        cx, cy = center
        self.draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=fill, outline=outline, width=width)

    def ellipse(self, box: tuple[float, float, float, float], fill=None, outline=None, width: int = 2) -> None:
        self.draw.ellipse(box, fill=fill, outline=outline, width=width)

    def rect(self, box: tuple[float, float, float, float], fill=None, outline=None,
             width: int = 2, radius: int = 0) -> None:
        x0, y0, x1, y1 = box
        if x1 < x0:
            x0, x1 = x1, x0
        if y1 < y0:
            y0, y1 = y1, y0
        if radius > 0:
            self.draw.rounded_rectangle([x0, y0, x1, y1], radius=radius, fill=fill,
                                        outline=outline, width=width)
        else:
            self.draw.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=width)

    def alpha_shape_polygon(self, points, color: str, alpha: int) -> None:
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon([(float(x), float(y)) for x, y in points],
                                      fill=with_alpha(color, alpha))
        self.paste(layer)

    def alpha_shape_ellipse(self, box, color: str, alpha: int) -> None:
        layer = Image.new("RGBA", self.img.size, (0, 0, 0, 0))
        ImageDraw.Draw(layer).ellipse(box, fill=with_alpha(color, alpha))
        self.paste(layer)

    # ---------- 文字 ----------
    def font(self, family: str, size: int) -> ImageFont.FreeTypeFont:
        if self.fonts is None:
            raise RuntimeError("Canvas 未绑定字体：请先设置 canvas.fonts")
        return self.fonts.get(family, size)

    @staticmethod
    def wrap(text: str, font: ImageFont.FreeTypeFont, max_width: float,
             max_lines: int | None = None) -> list[str]:
        lines: list[str] = []
        for para in (text or "").split("\n"):
            para = para.strip()
            if not para:
                continue
            current = ""
            for token in _tokenize(para):
                trial = current + token
                if font.getlength(trial) <= max_width or not current:
                    current = trial
                else:
                    lines.append(current.rstrip())
                    current = token.lstrip()
            if current.strip():
                lines.append(current.rstrip())
        # 避免标点出现在行首
        merged: list[str] = []
        for line in lines:
            if merged and line and line[0] in LINE_START_FORBIDDEN:
                merged[-1] = merged[-1] + line[0]
                rest = line[1:]
                if rest:
                    merged.append(rest)
            else:
                merged.append(line)
        if max_lines and len(merged) > max_lines:
            merged = merged[:max_lines]
            last = merged[-1]
            while last and font.getlength(last + "…") > max_width:
                last = last[:-1]
            merged[-1] = last + "…"
        return merged

    def text(self, xy: tuple[float, float], content: str, font: ImageFont.FreeTypeFont,
             fill, anchor: str = "la", stroke_width: int = 0, stroke_fill=None,
             spacing: int = 0, align: str = "left") -> None:
        if not content:
            return
        self.draw.multiline_text((float(xy[0]), float(xy[1])), content, font=font, fill=fill,
                                 anchor=anchor, stroke_width=stroke_width,
                                 stroke_fill=stroke_fill, spacing=spacing, align=align)

    def text_width(self, content: str, font: ImageFont.FreeTypeFont) -> float:
        return font.getlength(content)

    def text_height(self, font: ImageFont.FreeTypeFont) -> float:
        return font.size * 1.32

    def paragraph(self, text: str, box: tuple[float, float, float, float],
                  font: ImageFont.FreeTypeFont, fill, line_gap: float = 1.55,
                  max_lines: int | None = None, align: str = "left") -> float:
        """在 box 内排版段落，返回实际占用高度。"""
        x0, y0, x1, _ = box
        lines = self.wrap(text, font, max(10, x1 - x0), max_lines)
        lh = font.size * line_gap
        for i, line in enumerate(lines):
            if align == "center":
                self.draw.text(((x0 + x1) / 2, y0 + i * lh), line, font=font, fill=fill, anchor="ma")
            else:
                self.draw.text((x0, y0 + i * lh), line, font=font, fill=fill, anchor="la")
        return lh * len(lines)


def _tokenize(text: str) -> list[str]:
    """中文按字断行，拉丁文按词断行。"""
    tokens: list[str] = []
    buf = ""
    for ch in text:
        if ch.isascii() and (ch.isalnum() or ch in "'-."):
            buf += ch
            continue
        if buf:
            tokens.append(buf)
            buf = ""
        if ch == " ":
            tokens.append(" ")
        else:
            tokens.append(ch)
    if buf:
        tokens.append(buf)
    # 合并 latin 词后紧跟的空格
    merged: list[str] = []
    for token in tokens:
        if merged and token == " " and merged[-1].isascii():
            merged[-1] = merged[-1] + token
        else:
            merged.append(token)
    return merged


def load_font_check(path: str) -> bool:
    return Path(path).is_file()
