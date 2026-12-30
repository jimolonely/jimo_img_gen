"""元素绘制库：把分镜里的关键词翻译成具体的 Python 绘制指令。

每个 painter 的签名统一为 paint(canvas, style, rng, scene)，坐标系是「画面区域」的局部坐标。
"""

from __future__ import annotations

import math
import random

from PIL import Image, ImageDraw, ImageFilter

from .canvas import Canvas, bezier, mix, wave_points, with_alpha
from .styles.base import Style


def _lw(style: Style) -> int:
    return max(1, style.line_width)


def _soft_ellipse(canvas: Canvas, box, color: str, alpha: int = 90, blur: int = 28) -> None:
    layer = Image.new("RGBA", canvas.img.size, (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse(box, fill=with_alpha(color, alpha))
    layer = layer.filter(ImageFilter.GaussianBlur(blur))
    canvas.paste(layer)


def _blob(canvas: Canvas, ellipses: list[tuple[float, float, float, float]],
          fill, outline, width: int = 3) -> None:
    """把若干个圆合并成一个整体轮廓（云、树冠这类形状）。"""
    if not ellipses:
        return
    from PIL import ImageChops

    w, h = canvas.img.size
    mask = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(mask)
    for box in ellipses:
        d.ellipse(box, fill=255)
    if fill:
        rgba = fill if isinstance(fill, tuple) else with_alpha(fill, 255)
        layer = Image.new("RGBA", (w, h), rgba)
        layer.putalpha(mask)
        canvas.paste(layer)
    if outline:
        rgba = outline if isinstance(outline, tuple) else with_alpha(outline, 255)
        dilate = mask.filter(ImageFilter.MaxFilter(max(3, width * 2 + 1)))
        edge = ImageChops.subtract(dilate, mask)
        layer = Image.new("RGBA", (w, h), rgba)
        layer.putalpha(edge)
        canvas.paste(layer)



def _horizon(scene, canvas: Canvas) -> float:
    return canvas.h * 0.66


def _xa(scene, name: str, default: float) -> float:
    """取排版阶段分配的横向锚点（0-1），避免大物件和人物重叠。"""
    anchors = getattr(scene, "anchors", None) or {}
    return anchors.get(name, default)


# ---------------- 天空 ----------------
def paint_sky(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    """天空由背景渐变承担，这里补一条地平线。"""
    y = _horizon(scene, c)
    c.line([(0, y), (c.w, y)], fill=s.accent_alpha(120), width=_lw(s))


def paint_stars(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(rng.randint(55, 90)):
        x = rng.uniform(0, c.w)
        y = rng.uniform(0, c.h * 0.72)
        r = rng.uniform(0.8, 2.4)
        c.alpha_shape_ellipse([x - r, y - r, x + r, y + r], s.ink, rng.randint(120, 235))
    for _ in range(6):
        x, y = rng.uniform(c.w * 0.05, c.w * 0.95), rng.uniform(c.h * 0.05, c.h * 0.6)
        arm = rng.uniform(6, 13)
        c.line([(x - arm, y), (x + arm, y)], fill=s.accent_alpha(200), width=2)
        c.line([(x, y - arm), (x, y + arm)], fill=s.accent_alpha(200), width=2)


def paint_moon(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    cx, cy = c.w * rng.uniform(0.66, 0.8), c.h * rng.uniform(0.14, 0.24)
    r = c.h * 0.085
    if s.fill_enabled:
        c.radial_glow((cx, cy), r * 3.2, s.accent2, alpha=70, blur=30)
    c.circle((cx, cy), r, fill=mix(s.bg_top, "#FFFFFF", 0.65), outline=s.ink, width=_lw(s))
    for i in range(3):
        cx2 = cx + rng.uniform(-0.45, 0.45) * r
        cy2 = cy + rng.uniform(-0.45, 0.45) * r
        c.circle((cx2, cy2), r * rng.uniform(0.1, 0.2), outline=s.ink_alpha(140), width=2)


def paint_sun(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    cx, cy = c.w * 0.5, c.h * 0.24
    r = c.h * 0.1
    if s.fill_enabled:
        c.radial_glow((cx, cy), r * 4, s.accent, alpha=80, blur=40)
    c.circle((cx, cy), r, fill=s.area("accent", 0.15), outline=s.ink, width=_lw(s))
    for i in range(16):
        a = i / 16 * math.tau
        c.line([(cx + math.cos(a) * r * 1.3, cy + math.sin(a) * r * 1.3),
                (cx + math.cos(a) * r * 1.65, cy + math.sin(a) * r * 1.65)],
               fill=s.ink_alpha(170), width=2)


def paint_clouds(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(rng.randint(2, 3)):
        cx0 = rng.uniform(0.1, 0.65) * c.w
        cy0 = rng.uniform(0.12, 0.38) * c.h
        scale = rng.uniform(0.75, 1.25)
        ellipses = []
        for i, (dx, dy, rx, ry) in enumerate([(0, 0, 70, 34), (52, -16, 52, 40),
                                              (104, 2, 62, 30), (150, -6, 44, 26)]):
            ellipses.append((cx0 + dx * scale - rx * scale, cy0 + dy * scale - ry * scale,
                             cx0 + dx * scale + rx * scale, cy0 + dy * scale + ry * scale))
        _blob(c, ellipses, s.cloud_fill(), s.ink_alpha(190), _lw(s) + 1)


def paint_fog(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for i in range(5):
        y = c.h * (0.5 + i * 0.1) + rng.uniform(-20, 20)
        x0 = rng.uniform(-0.2, 0.2) * c.w
        _soft_ellipse(c, [x0, y - c.h * 0.05, c.w + 60, y + c.h * 0.05],
                      mix(s.bg_bottom, s.ink, 0.25), alpha=55 if s.fill_enabled else 25, blur=30)
    for i in range(3):
        y = c.h * (0.58 + i * 0.12)
        c.line(wave_points(0, c.w, y, 6, 3.0, phase=i), fill=s.ink_alpha(60), width=2)


def paint_rain(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(110):
        x = rng.uniform(-0.1, 1.05) * c.w
        y = rng.uniform(0, c.h)
        ln = rng.uniform(c.h * 0.02, c.h * 0.05)
        c.line([(x, y), (x - ln * 0.22, y + ln)], fill=s.ink_alpha(rng.randint(70, 150)), width=2)


def paint_snow(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(70):
        x, y = rng.uniform(0, c.w), rng.uniform(0, c.h)
        r = rng.uniform(1.2, 3.4)
        c.alpha_shape_ellipse([x - r, y - r, x + r, y + r], s.ink, rng.randint(140, 240))


def paint_wind(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(6):
        y = rng.uniform(0.12, 0.85) * c.h
        x0 = rng.uniform(-0.1, 0.25) * c.w
        x1 = x0 + rng.uniform(0.55, 0.95) * c.w
        pts = bezier([(x0, y), (x0 + (x1 - x0) * 0.3, y - c.h * 0.09),
                      (x0 + (x1 - x0) * 0.7, y + c.h * 0.07), (x1, y - c.h * 0.02)], 40)
        c.line(pts, fill=s.ink_alpha(rng.randint(60, 110)), width=3)
    for _ in range(5):
        x, y = rng.uniform(0.1, 0.9) * c.w, rng.uniform(0.2, 0.8) * c.h
        a = rng.uniform(0, math.tau)
        leaf = [(x, y), (x + 14 * math.cos(a), y + 14 * math.sin(a)),
                (x + 10 * math.cos(a + 2.2), y + 10 * math.sin(a + 2.2))]
        c.polygon(leaf, fill=s.area("accent"), outline=s.ink, width=1)


# ---------------- 地形 ----------------
def paint_hills(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base = c.h * 0.98
    for layer, (top, tint, alpha) in enumerate([(0.66, 0.35, 200), (0.76, 0.6, 255)]):
        pts = [(0, base)]
        pts += [(x, c.h * top + math.sin(x / c.w * math.pi * 1.6 + layer) * c.h * 0.045)
                for x in range(0, int(c.w) + 1, 12)]
        pts.append((c.w, base))
        c.polygon(pts, fill=s.area("muted", tint) if s.fill_enabled else None,
                  outline=s.ink, width=_lw(s))


def paint_mountain(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base = c.h * 0.98
    peaks = [(0.05, 0.72), (0.28, 0.4), (0.45, 0.58), (0.62, 0.3), (0.82, 0.55), (1.0, 0.72)]
    pts = [(0, base)] + [(x * c.w, y * c.h) for x, y in peaks] + [(c.w, base)]
    c.polygon(pts, fill=s.area("muted", 0.45), outline=s.ink, width=_lw(s))
    for x, y in [(0.28, 0.4), (0.62, 0.3)]:
        cx, cy = x * c.w, y * c.h
        cap = [(cx, cy), (cx + 34, cy + 52), (cx + 16, cy + 40), (cx, cy + 58),
               (cx - 18, cy + 36), (cx - 32, cy + 50)]
        c.polygon(cap, fill=s.area("bg", 0.1) if s.fill_enabled else None,
                  outline=s.ink_alpha(150), width=2)


def paint_sea(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = _horizon(scene, c)
    shore = c.h * 0.86
    c.rect([0, y, c.w, shore], fill=s.water_fill())
    c.line([(0, y), (c.w, y)], fill=s.ink, width=_lw(s) + 1)
    for i in range(6):
        yy = y + (shore - y) * (i + 1) / 7
        c.line(wave_points(0, c.w, yy, 4 + i, 5 + i * 0.4, phase=i * 0.7),
               fill=s.ink_alpha(110), width=2)
    if s.fill_enabled:
        # 月光/灯光在海面的反光
        for i in range(8):
            yy = y + (shore - y) * i / 8
            w = (c.w * 0.06) * (1 + i * 0.5)
            x = c.w * (0.72 if "night" in scene.time else 0.5)
            c.alpha_shape_ellipse([x - w / 2, yy - 3, x + w / 2, yy + 3], "#FFFFFF", 60)
    # 岸边泡沫线
    c.line(wave_points(0, c.w, shore, 7, 4.2, phase=1.1), fill=s.ink, width=_lw(s) + 1)
    for i in range(26):
        x = rng.uniform(0, c.w)
        c.line([(x, shore + rng.uniform(-14, 4)), (x + rng.uniform(-10, 10), shore + rng.uniform(2, 16))],
               fill=s.ink_alpha(rng.randint(40, 90)), width=1)


def paint_waves(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = c.h * 0.78
    for i in range(4):
        yy = y + i * c.h * 0.05
        pts = wave_points(-20, c.w + 20, yy, 12 + i * 3, 3.2, phase=i * 1.1)
        c.line(pts, fill=s.ink, width=_lw(s) + i)
        for k in range(0, len(pts), 9):
            fx, fy = pts[k]
            c.circle((fx, fy - 6), 2.4, fill=s.ink_alpha(180))


def paint_boat(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = _horizon(scene, c)
    x = c.w * _xa(scene, "boat", rng.uniform(0.55, 0.72))
    w = c.w * 0.16
    hull = [(x - w / 2, y - 6), (x + w / 2, y - 6), (x + w * 0.32, y + 22), (x - w * 0.32, y + 22)]
    c.polygon(hull, fill=s.area("ink", 0.0), outline=s.ink, width=_lw(s))
    c.line([(x, y - 6), (x, y - w * 1.15)], fill=s.ink, width=_lw(s))
    sail = [(x + 2, y - w * 0.98), (x + w * 0.42, y - 18), (x + 2, y - 18)]
    c.polygon(sail, fill=s.area("bg", 0.2), outline=s.ink, width=_lw(s))
    flag = [(x, y - w * 1.12), (x + 26, y - w * 1.06), (x, y - w * 0.98)]
    c.polygon(flag, fill=s.area("accent"), outline=s.ink, width=1)


def paint_lighthouse(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base_y = c.h * 0.94
    cx = c.w * _xa(scene, "lighthouse", 0.24)
    h = c.h * 0.5
    top_y = base_y - h
    half_b, half_t = c.w * 0.072, c.w * 0.038
    body = [(cx - half_b, base_y), (cx - half_t, top_y), (cx + half_t, top_y), (cx + half_b, base_y)]
    c.polygon(body, fill=s.area("bg", 0.05), outline=s.ink, width=_lw(s) + 1)
    # 条纹
    for i in range(1, 4):
        t = i / 4
        yy = top_y + h * t
        hw = half_t + (half_b - half_t) * t
        c.line([(cx - hw, yy), (cx + hw, yy)], fill=s.ink_alpha(150), width=3)
    # 灯室
    lamp_y = top_y - c.h * 0.055
    c.rect([cx - half_t * 1.25, lamp_y, cx + half_t * 1.25, top_y], fill=s.area("accent", 0.1),
           outline=s.ink, width=_lw(s))
    c.polygon([(cx - half_t * 1.55, lamp_y), (cx + half_t * 1.55, lamp_y), (cx, lamp_y - 26)],
              fill=s.area("bg", 0.1), outline=s.ink, width=_lw(s))
    if s.fill_enabled:
        beam = mix(s.accent, "#FFFFFF", 0.8)
        c.radial_glow((cx, (lamp_y + top_y) / 2), c.w * 0.16, s.accent, alpha=110, blur=26)
        # 两束灯光：从灯室向两侧张开
        c.alpha_shape_polygon([(cx, lamp_y + 4), (cx - c.w * 0.46, lamp_y - c.h * 0.10),
                               (cx - c.w * 0.46, lamp_y + c.h * 0.035)], beam, 70)
        c.alpha_shape_polygon([(cx, lamp_y + 4), (cx + c.w * 0.46, lamp_y - c.h * 0.10),
                               (cx + c.w * 0.46, lamp_y + c.h * 0.035)], beam, 70)


def paint_forest(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base = c.h * 0.96
    n = rng.randint(6, 9)
    for i in range(n):
        x = (i + 0.5) / n * c.w + rng.uniform(-14, 14)
        hh = c.h * rng.uniform(0.3, 0.52)
        w = hh * 0.42
        for k in range(3):
            ty = base - hh * (0.35 + k * 0.24)
            ww = w * (1 - k * 0.22)
            c.polygon([(x, ty - hh * 0.22), (x + ww / 2, ty + hh * 0.06),
                       (x - ww / 2, ty + hh * 0.06)],
                      fill=s.area("muted", 0.35 + k * 0.15), outline=s.ink, width=_lw(s))
        c.line([(x, base - hh * 0.14), (x, base)], fill=s.ink, width=_lw(s) + 2)


def paint_tree(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x = c.w * _xa(scene, "tree", rng.uniform(0.18, 0.3))
    base = c.h * 0.95
    trunk_h = c.h * 0.26
    c.line([(x, base), (x, base - trunk_h)], fill=s.ink, width=_lw(s) + 4)
    c.line([(x, base - trunk_h * 0.6), (x - 30, base - trunk_h * 0.9)], fill=s.ink, width=_lw(s))
    c.line([(x, base - trunk_h * 0.7), (x + 34, base - trunk_h)], fill=s.ink, width=_lw(s))
    for cx, cy, r in [(x, base - trunk_h * 1.05, c.h * 0.1), (x - 40, base - trunk_h * 0.95, c.h * 0.07),
                      (x + 42, base - trunk_h * 0.98, c.h * 0.075)]:
        c.circle((cx, cy), r, fill=s.area("muted", 0.3), outline=s.ink, width=_lw(s))


def paint_grass(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base = c.h * 0.97
    for _ in range(120):
        x = rng.uniform(0, c.w)
        ln = rng.uniform(c.h * 0.015, c.h * 0.045)
        lean = rng.uniform(-6, 6)
        c.line([(x, base), (x + lean, base - ln)], fill=s.ink_alpha(rng.randint(90, 200)), width=2)


def paint_flower(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(4):
        x = rng.uniform(0.1, 0.9) * c.w
        base = c.h * 0.96
        top = base - rng.uniform(0.12, 0.22) * c.h
        c.line([(x, base), (x, top)], fill=s.ink, width=_lw(s))
        r = rng.uniform(9, 14)
        for i in range(6):
            a = i / 6 * math.tau
            px, py = x + math.cos(a) * r * 0.85, top + math.sin(a) * r * 0.85
            c.ellipse([px - r * 0.5, py - r * 0.5, px + r * 0.5, py + r * 0.5],
                      fill=s.area("accent", 0.1), outline=s.ink, width=2)
        c.circle((x, top), r * 0.35, fill=s.area("accent2", 0.0), outline=s.ink, width=2)


def paint_bird(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(5):
        x, y = rng.uniform(0.1, 0.85) * c.w, rng.uniform(0.1, 0.45) * c.h
        size = rng.uniform(10, 20)
        c.line(bezier([(x - size, y), (x - size / 2, y - size * 0.55), (x, y)], 12),
               fill=s.ink, width=_lw(s))
        c.line(bezier([(x, y), (x + size / 2, y - size * 0.55), (x + size, y)], 12),
               fill=s.ink, width=_lw(s))


# ---------------- 城市 ----------------
def paint_city(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base = c.h * 0.96
    for layer in range(2):
        x = -20
        darkness = 0.75 - layer * 0.25
        while x < c.w:
            bw = rng.uniform(0.06, 0.13) * c.w
            bh = rng.uniform(0.2, 0.5) * c.h * (1 - layer * 0.15)
            top = base - bh
            fill = s.area("muted", darkness) if s.fill_enabled else None
            c.rect([x, top, x + bw, base], fill=fill, outline=s.ink, width=_lw(s))
            rows = int(bh // 34)
            cols = max(1, int(bw // 28))
            for r in range(rows):
                for k in range(cols):
                    if rng.random() < 0.45:
                        wx = x + 10 + k * 28
                        wy = top + 12 + r * 34
                        c.rect([wx, wy, wx + 12, wy + 16], fill=s.area("accent2", 0.15),
                               outline=s.ink_alpha(90), width=1)
            x += bw + rng.uniform(6, 22)
    c.line([(0, base), (c.w, base)], fill=s.ink, width=_lw(s) + 1)


def paint_street(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    horizon = c.h * 0.55
    c.polygon([(c.w * 0.32, horizon), (c.w * 0.68, horizon), (c.w, c.h), (0, c.h)],
              fill=s.area("muted", 0.55) if s.fill_enabled else None, outline=s.ink, width=_lw(s))
    for i in range(8):
        t = i / 8
        y = horizon + (c.h - horizon) * (t ** 1.6)
        half = c.w * (0.04 + t * 0.18)
        c.line([(c.w / 2 - half * 0.08, y), (c.w / 2 + half * 0.08, y)],
               fill=s.ink_alpha(160), width=max(2, int(2 + t * 8)))
    for side in (-1, 1):
        x = c.w / 2 + side * c.w * 0.3
        c.line([(c.w / 2 + side * c.w * 0.12, horizon), (x, c.h)], fill=s.ink, width=_lw(s))


def paint_bridge(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = c.h * 0.7
    c.line([(0, y), (c.w, y)], fill=s.ink, width=_lw(s) + 3)
    for i in range(2):
        arch_top = y - c.h * (0.16 - i * 0.03)
        pts = bezier([(c.w * (0.06 + i * 0.02), y), (c.w * 0.3, arch_top - 30),
                      (c.w * 0.55, arch_top - 30), (c.w * (0.8 + i * 0.02), y)], 40)
        c.line(pts, fill=s.ink, width=_lw(s) + 2)
        for k in range(0, len(pts), 6):
            x, py = pts[k]
            if py < y - 6:
                c.line([(x, py), (x, y)], fill=s.ink_alpha(120), width=2)


def paint_train(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = c.h * 0.9
    w, h = c.w * 0.5, c.h * 0.16
    x0 = c.w * _xa(scene, "train", 0.33) - w / 2
    c.rect([x0, y - h, x0 + w, y], fill=s.area("muted", 0.5), outline=s.ink, width=_lw(s) + 1)
    for i in range(4):
        wx = x0 + 18 + i * (w - 30) / 4
        c.rect([wx, y - h + 18, wx + (w - 40) / 5, y - h * 0.45],
               fill=s.area("accent2", 0.2), outline=s.ink, width=2)
    for i in range(3):
        c.circle((x0 + 30 + i * (w / 3), y + 8), 12, fill=None, outline=s.ink, width=_lw(s))
    for i in range(4):
        c.circle((x0 - 20 - i * 26, y - h - 10 - i * 14), 14 + i * 5, fill=None,
                 outline=s.ink_alpha(120 - i * 20), width=2)


def paint_window(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    w = c.w * 0.26
    h = c.h * 0.26
    x0 = c.w * _xa(scene, "window", 0.58) - w / 2
    y0 = c.h * 0.10
    if s.fill_enabled:
        c.alpha_shape_polygon([(x0, y0 + h), (x0 + w, y0 + h), (x0 + w * 1.5, c.h),
                               (x0 + w * 0.5, c.h)], s.ink, 30)
    c.rect([x0, y0, x0 + w, y0 + h], fill=s.area("accent2", 0.7), outline=s.ink, width=_lw(s) + 2)
    c.line([(x0 + w / 2, y0), (x0 + w / 2, y0 + h)], fill=s.ink, width=_lw(s))
    c.line([(x0, y0 + h / 2), (x0 + w, y0 + h / 2)], fill=s.ink, width=_lw(s))


def paint_room(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    floor = c.h * 0.74
    c.line([(0, floor), (c.w, floor)], fill=s.ink, width=_lw(s) + 2)
    c.line([(c.w * 0.06, 0), (c.w * 0.06, floor)], fill=s.ink_alpha(130), width=_lw(s))
    for i in range(6):
        y = floor + (c.h - floor) * (i + 1) / 7
        c.line([(0, y), (c.w, y)], fill=s.ink_alpha(60), width=1)
    # 墙上的画框
    c.rect([c.w * 0.62, c.h * 0.14, c.w * 0.8, c.h * 0.28], fill=s.area("muted", 0.2),
           outline=s.ink, width=_lw(s))


def paint_door(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    w, h = c.w * 0.28, c.h * 0.56
    x0, y0 = c.w * _xa(scene, "door", 0.68) - w / 2, c.h * 0.96 - h
    if s.fill_enabled:
        c.alpha_shape_polygon([(x0 + 8, y0 + h), (x0 + w - 8, y0 + h),
                               (x0 + w + 60, c.h), (x0 - 60, c.h)], s.accent, 55)
    c.rect([x0, y0, x0 + w, y0 + h], fill=s.area("muted", 0.6), outline=s.ink, width=_lw(s) + 2)
    c.rect([x0 + 22, y0 + 26, x0 + w - 22, y0 + h * 0.48], fill=None, outline=s.ink, width=_lw(s))
    c.rect([x0 + 22, y0 + h * 0.54, x0 + w - 22, y0 + h - 26], fill=None, outline=s.ink, width=_lw(s))
    c.circle((x0 + w - 34, y0 + h * 0.52), 6, fill=s.area("accent", 0.0), outline=s.ink, width=2)
    c.line([(x0, y0 + h), (x0 + w, y0 + h)], fill=s.ink, width=_lw(s) + 2)


def paint_lamp(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x = c.w * _xa(scene, "lamp", 0.14)
    base = c.h * 0.97
    top = base - c.h * 0.46
    c.line([(x, base), (x, top)], fill=s.ink, width=_lw(s) + 2)
    c.line([(x - 22, base), (x + 22, base)], fill=s.ink, width=_lw(s) + 2)
    c.polygon([(x - 40, top), (x + 40, top), (x + 24, top - 34), (x - 24, top - 34)],
              fill=s.area("accent", 0.05), outline=s.ink, width=_lw(s))
    if s.fill_enabled:
        c.radial_glow((x, top + 20), c.w * 0.18, s.accent, alpha=120, blur=26)
        c.alpha_shape_polygon([(x - 24, top), (x + 24, top), (x + 90, c.h), (x - 90, c.h)],
                              s.accent, 40)


def paint_candle(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x, base = c.w * _xa(scene, "candle", 0.5), c.h * 0.88
    c.rect([x - 12, base - 60, x + 12, base], fill=s.area("muted", 0.1), outline=s.ink, width=_lw(s))
    flame = [(x, base - 96), (x + 12, base - 72), (x, base - 58), (x - 12, base - 72)]
    c.polygon(flame, fill=s.area("accent", 0.0), outline=s.ink, width=_lw(s))
    if s.fill_enabled:
        c.radial_glow((x, base - 74), c.w * 0.16, s.accent, alpha=130, blur=24)


def paint_desk(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    y = c.h * 0.74
    c.rect([c.w * 0.08, y, c.w * 0.92, y + 18], fill=s.area("muted", 0.4), outline=s.ink,
           width=_lw(s) + 1)
    c.line([(c.w * 0.12, y + 18), (c.w * 0.12, c.h * 0.98)], fill=s.ink, width=_lw(s) + 1)
    c.line([(c.w * 0.88, y + 18), (c.w * 0.88, c.h * 0.98)], fill=s.ink, width=_lw(s) + 1)
    for i in range(2):
        x = c.w * (0.3 + i * 0.25)
        c.polygon([(x, y - 4), (x + 80, y - 10), (x + 74, y - 2), (x - 4, y + 2)],
                  fill=s.area("bg", 0.0), outline=s.ink, width=2)


def paint_letter(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x, y = c.w * _xa(scene, "letter", 0.5), c.h * 0.86
    w, h = c.w * 0.26, c.h * 0.11
    box = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]
    c.rect(box, fill=s.area("bg", 0.0), outline=s.ink, width=_lw(s) + 1)
    c.line([(box[0], box[1]), (x, y)], fill=s.ink, width=_lw(s))
    c.line([(box[2], box[1]), (x, y)], fill=s.ink, width=_lw(s))
    for i in range(3):
        c.line([(box[0] + 20, y + 14 + i * 10), (box[2] - 20, y + 14 + i * 10)],
               fill=s.ink_alpha(120), width=2)


def paint_book(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x, y = c.w * _xa(scene, "book", 0.5), c.h * 0.88
    w, h = c.w * 0.24, c.h * 0.09
    left = [(x, y - h * 0.5), (x - w / 2, y - h * 0.2), (x - w / 2, y + h * 0.5), (x, y + h * 0.2)]
    right = [(x, y - h * 0.5), (x + w / 2, y - h * 0.2), (x + w / 2, y + h * 0.5), (x, y + h * 0.2)]
    c.polygon(left, fill=s.area("bg", 0.0), outline=s.ink, width=_lw(s))
    c.polygon(right, fill=s.area("bg", 0.0), outline=s.ink, width=_lw(s))
    for i in range(3):
        yy = y - h * 0.28 + i * h * 0.16
        c.line([(x - w * 0.4, yy), (x - w * 0.08, yy + h * 0.08)], fill=s.ink_alpha(110), width=2)
        c.line([(x + w * 0.08, yy + h * 0.08), (x + w * 0.4, yy)], fill=s.ink_alpha(110), width=2)


def paint_clock(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    cx, cy = c.w * _xa(scene, "clock", 0.2), c.h * 0.2
    r = c.h * 0.09
    c.circle((cx, cy), r, fill=s.area("bg", 0.0), outline=s.ink, width=_lw(s) + 1)
    for i in range(12):
        a = i / 12 * math.tau
        c.line([(cx + math.cos(a) * r * 0.82, cy + math.sin(a) * r * 0.82),
                (cx + math.cos(a) * r * 0.92, cy + math.sin(a) * r * 0.92)],
               fill=s.ink, width=2)
    c.line([(cx, cy), (cx + r * 0.45, cy - r * 0.3)], fill=s.ink, width=_lw(s))
    c.line([(cx, cy), (cx - r * 0.1, cy - r * 0.62)], fill=s.ink, width=_lw(s))


def paint_mirror(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x, y = c.w * _xa(scene, "mirror", 0.5), c.h * 0.4
    w, h = c.w * 0.22, c.h * 0.32
    c.ellipse([x - w / 2, y - h / 2, x + w / 2, y + h / 2], fill=s.area("muted", 0.5),
              outline=s.ink, width=_lw(s) + 2)
    c.ellipse([x - w / 2 + 10, y - h / 2 + 10, x + w / 2 - 10, y + h / 2 - 10], fill=None,
              outline=s.ink_alpha(120), width=2)
    for i in range(3):
        c.line([(x - w * 0.22 + i * 14, y + h * 0.2), (x + w * 0.05 + i * 14, y - h * 0.24)],
               fill=s.ink_alpha(80), width=2)


def paint_stairs(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    steps = 7
    x0, x1 = c.w * 0.08, c.w * 0.66
    base = c.h * 0.96
    dh = c.h * 0.3 / steps
    dw = (x1 - x0) / steps
    # 阶梯轮廓（线稿模式下也能看出是楼梯）
    pts = [(x0, base)]
    for i in range(steps):
        pts.append((x0 + i * dw, base - (i + 1) * dh))
        pts.append((x0 + (i + 1) * dw, base - (i + 1) * dh))
    pts.append((x1, base))
    c.polygon(pts, fill=s.area("muted", 0.6), outline=s.ink, width=_lw(s))
    if s.fill_enabled:
        for i in range(steps):
            y_top = base - (i + 1) * dh
            c.rect((x0 + i * dw, y_top, x0 + (i + 1) * dw, y_top + dh),
                   fill=s.area("muted", 0.1 + i * 0.03), outline=s.ink_alpha(150), width=1)
    # 扶手
    c.line([(x0 + 6, base - dh * 1.4), (x1 - 6, base - dh * (steps - 0.6))],
           fill=s.ink_alpha(170), width=_lw(s))


def paint_crystal(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    base_cx = c.w * _xa(scene, "crystal", 0.5)
    for i in range(3):
        x = base_cx + (i - 1) * c.w * 0.14
        hh = c.h * (0.34 - i * 0.06)
        ww = c.w * 0.07
        base = c.h * 0.94
        pts = [(x, base - hh), (x + ww, base - hh * 0.62), (x + ww * 0.7, base),
               (x - ww * 0.7, base), (x - ww, base - hh * 0.62)]
        c.polygon(pts, fill=s.area("accent", 0.2) or None, outline=s.ink, width=_lw(s))
        c.line([(x, base - hh), (x, base)], fill=s.ink_alpha(120), width=2)


def paint_orbit(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    cx, cy = c.w * 0.5, c.h * 0.48
    for i in range(3):
        rx, ry = c.w * (0.18 + i * 0.09), c.h * (0.06 + i * 0.03)
        c.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=None, outline=s.ink_alpha(150),
                  width=_lw(s))
        a = rng.uniform(0, math.tau)
        c.circle((cx + math.cos(a) * rx, cy + math.sin(a) * ry), 7,
                 fill=s.area("accent", 0.0), outline=s.ink, width=2)
    c.circle((cx, cy), c.h * 0.05, fill=s.area("accent", 0.1), outline=s.ink, width=_lw(s))


def paint_portal(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    cx, cy = c.w * 0.5, c.h * 0.55
    for i in range(6, 0, -1):
        r = c.h * 0.05 * i
        c.circle((cx, cy), r, fill=None, outline=s.ink_alpha(200 - i * 22), width=max(2, _lw(s)))
    if s.fill_enabled:
        c.radial_glow((cx, cy), c.h * 0.3, s.accent2, alpha=130, blur=34)
        c.circle((cx, cy), c.h * 0.04, fill=s.area("accent"), outline=None)


def paint_butterfly(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    for _ in range(2):
        x, y = rng.uniform(0.3, 0.7) * c.w, rng.uniform(0.25, 0.6) * c.h
        sz = rng.uniform(26, 40)
        for side in (-1, 1):
            c.ellipse([x + side * 4, y - sz, x + side * sz * 0.9, y - sz * 0.05],
                      fill=s.area("accent", 0.15), outline=s.ink, width=2)
            c.ellipse([x + side * 4, y, x + side * sz * 0.7, y + sz * 0.7],
                      fill=s.area("accent2", 0.15), outline=s.ink, width=2)
        c.line([(x, y - sz * 0.9), (x, y + sz * 0.7)], fill=s.ink, width=2)


def paint_lantern(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    x, y = c.w * _xa(scene, "lantern", 0.5), c.h * 0.34
    c.line([(x, 0), (x, y - 40)], fill=s.ink, width=2)
    c.polygon([(x - 34, y - 40), (x + 34, y - 40), (x + 26, y + 40), (x - 26, y + 40)],
              fill=s.area("accent", 0.0), outline=s.ink, width=_lw(s))
    c.line([(x - 30, y - 8), (x + 30, y - 8)], fill=s.ink_alpha(150), width=2)
    if s.fill_enabled:
        c.radial_glow((x, y), c.w * 0.2, s.accent, alpha=140, blur=30)


def paint_room_lamp(c: Canvas, s: Style, rng: random.Random, scene) -> None:  # 兼容别名
    paint_lamp(c, s, rng, scene)


REGISTRY = {
    "sky": paint_sky,
    "stars": paint_stars,
    "moon": paint_moon,
    "sun": paint_sun,
    "clouds": paint_clouds,
    "fog": paint_fog,
    "rain": paint_rain,
    "snow": paint_snow,
    "wind": paint_wind,
    "hills": paint_hills,
    "mountain": paint_mountain,
    "sea": paint_sea,
    "waves": paint_waves,
    "boat": paint_boat,
    "lighthouse": paint_lighthouse,
    "forest": paint_forest,
    "tree": paint_tree,
    "grass": paint_grass,
    "flower": paint_flower,
    "bird": paint_bird,
    "city": paint_city,
    "street": paint_street,
    "bridge": paint_bridge,
    "train": paint_train,
    "window": paint_window,
    "room": paint_room,
    "door": paint_door,
    "lamp": paint_lamp,
    "candle": paint_candle,
    "desk": paint_desk,
    "letter": paint_letter,
    "book": paint_book,
    "clock": paint_clock,
    "mirror": paint_mirror,
    "stairs": paint_stairs,
    "crystal": paint_crystal,
    "orbit": paint_orbit,
    "portal": paint_portal,
    "butterfly": paint_butterfly,
    "lantern": paint_lantern,
}

# 需要先画的（远景）
BACK_ELEMENTS = {"sky", "stars", "moon", "sun", "clouds", "fog", "rain", "snow", "wind",
                 "mountain", "hills", "city", "forest", "sea", "waves", "orbit", "portal",
                 "crystal", "mirror", "clock", "window", "room", "street", "bridge"}


def paint_fallback(c: Canvas, s: Style, rng: random.Random, scene) -> None:
    """未知元素时的保底装饰：同心弧 + 点阵，保证画面不空。"""
    cx, cy = c.w * rng.uniform(0.3, 0.7), c.h * rng.uniform(0.3, 0.6)
    for i in range(4):
        r = c.w * (0.08 + i * 0.07)
        c.circle((cx, cy), r, fill=None, outline=s.ink_alpha(90), width=max(2, _lw(s)))


def paint_element(name: str, c: Canvas, s: Style, rng: random.Random, scene) -> None:
    painter = REGISTRY.get((name or "").lower().strip())
    if painter is None:
        paint_fallback(c, s, rng, scene)
    else:
        painter(c, s, rng, scene)
