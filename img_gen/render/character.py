"""角色绘制：用简单几何体拼出可辨识、跨页一致的人形。"""

from __future__ import annotations

import math

from ..schema import Character
from .canvas import Canvas, mix
from .styles.base import Style


def character_plan(composition: str, count: int, w: float, h: float) -> list[dict]:
    """先算角色站位，再画背景元素，避免人物与大物件互相打架。"""
    comp = composition if composition in {"wide", "medium", "closeup", "silhouette", "aerial"} else "wide"
    count = max(1, count)
    if comp == "closeup":
        return [{"x": w * 0.5, "base_y": h * 1.02, "h": h * 1.0, "facing": -1,
                 "pose": "portrait", "silhouette": False}]
    if comp == "silhouette":
        xs = [w * 0.5] if count == 1 else [w * 0.42, w * 0.58]
        return [{"x": x, "base_y": h * 0.99, "h": h * 0.62, "facing": 1,
                 "pose": "stand", "silhouette": True} for x in xs[:count]]
    if comp == "aerial":
        return [{"x": w * (0.34 + i * 0.26), "base_y": h * 0.9, "h": h * 0.2, "facing": 1,
                 "pose": "stand", "silhouette": False} for i in range(min(2, count))]
    if comp == "medium":
        plan = [{"x": w * 0.32, "base_y": h * 0.96, "h": h * 0.76, "facing": 1,
                 "pose": "stand", "silhouette": False}]
        if count > 1:
            plan.append({"x": w * 0.70, "base_y": h * 0.93, "h": h * 0.58, "facing": -1,
                         "pose": "stand", "silhouette": False})
        return plan
    if count == 1:
        return [{"x": w * 0.32, "base_y": h * 0.95, "h": h * 0.5, "facing": 1,
                 "pose": "stand", "silhouette": False}]
    return [
        {"x": w * 0.26, "base_y": h * 0.95, "h": h * 0.5, "facing": 1,
         "pose": "stand", "silhouette": False},
        {"x": w * 0.70, "base_y": h * 0.93, "h": h * 0.45, "facing": -1,
         "pose": "stand", "silhouette": False},
    ][:count]


def draw_character(c: Canvas, s: Style, char: Character, cx: float, base_y: float, height: float,
                   pose: str = "stand", facing: int = 1, silhouette: bool = False) -> None:
    h = height
    lw = max(2, s.line_width + 1)
    silhouette_fill = s.ink
    cloth = silhouette_fill if silhouette else (char.color if s.fill_enabled else None)
    outline = None if silhouette else s.ink

    # 比例（以总高为 1 单位；portrait 为“特写”用的放大头身比）
    if pose == "portrait":
        r = dict(head_r=0.175, head_cy=-0.70, shoulder=-0.50, waist=-0.02, hip=0.05,
                 half_sh=0.205, half_waist=0.175, half_hip=0.165, leg_w=0.10,
                 arm_w=0.058, hand=0.20)
    else:
        r = dict(head_r=0.068, head_cy=-0.885, shoulder=-0.775, waist=-0.50, hip=-0.465,
                 half_sh=0.088, half_waist=0.062, half_hip=0.058, leg_w=0.040,
                 arm_w=0.026, hand=-0.40)

    head_r = h * r["head_r"]
    head_cy = base_y + h * r["head_cy"]
    chin_y = head_cy + head_r * 1.02
    shoulder_y = base_y + h * r["shoulder"]
    waist_y = base_y + h * r["waist"]
    hip_y = base_y + h * r["hip"]
    foot_y = base_y
    half_sh = h * r["half_sh"]
    half_waist = h * r["half_waist"]
    half_hip = h * r["half_hip"]
    leg_w = h * r["leg_w"]
    arm_w = h * r["arm_w"]
    hand_y = base_y + h * r["hand"]

    # ---- 披风 / 背包 ----
    if not silhouette and char.accessory == "cloak":
        cloak = [(cx - half_sh * 1.05, shoulder_y + h * 0.005),
                 (cx + half_sh * 1.05, shoulder_y + h * 0.005),
                 (cx + half_sh * 1.7, base_y - h * 0.05),
                 (cx - half_sh * 1.7, base_y - h * 0.05)]
        c.polygon(cloak, fill=s.area("accent", 0.1) if s.fill_enabled else None,
                  outline=outline, width=lw)
        c.line([(cx, shoulder_y + h * 0.02), (cx, base_y - h * 0.07)],
               fill=s.ink_alpha(70), width=2)
    if not silhouette and char.accessory == "backpack":
        bx = cx - half_sh * 1.15 * facing
        c.rect((bx - h * 0.03, shoulder_y + h * 0.02, bx + h * 0.03, waist_y + h * 0.03),
               fill=s.area("accent2", 0.1) if s.fill_enabled else None, outline=outline,
               width=lw, radius=int(h * 0.02))

    # ---- 腿 ----
    for side in (-1, 1):
        x = cx + side * leg_w * 0.85
        leg = [(x - leg_w / 2, hip_y), (x + leg_w / 2, hip_y),
               (x + leg_w * 0.55, foot_y), (x - leg_w * 0.55, foot_y)]
        c.polygon(leg, fill=s.area("muted", 0.5) if s.fill_enabled and not silhouette else cloth,
                  outline=outline, width=lw)

    # ---- 肩颈 + 躯干 ----
    neck_w = h * 0.022
    torso = [(cx - neck_w, chin_y - h * 0.004), (cx - half_sh, shoulder_y + h * 0.012),
             (cx - half_waist, waist_y), (cx - half_hip * 0.9, hip_y),
             (cx + half_hip * 0.9, hip_y), (cx + half_waist, waist_y),
             (cx + half_sh, shoulder_y + h * 0.012), (cx + neck_w, chin_y - h * 0.004)]
    c.polygon(torso, fill=cloth, outline=outline, width=lw)
    if not silhouette:
        c.line([(cx, chin_y + h * 0.01), (cx, waist_y - h * 0.005)],
               fill=s.ink_alpha(80), width=2)

    # ---- 手臂 ----
    for side in (-1, 1):
        x_top = cx + side * (half_sh - arm_w * 0.55)
        x_bot = cx + side * (half_sh + h * 0.005)
        arm = [(x_top - arm_w / 2, shoulder_y + h * 0.015),
               (x_top + arm_w / 2, shoulder_y + h * 0.015),
               (x_bot + arm_w * 0.38, hand_y),
               (x_bot - arm_w * 0.38, hand_y)]
        c.polygon(arm, fill=s.area("muted", 0.55) if s.fill_enabled and not silhouette else cloth,
                  outline=outline, width=lw)
        if s.fill_enabled and not silhouette:
            c.circle((x_bot, hand_y), arm_w * 0.42, fill=s.skin)

    hair = s.hair_fill() if s.fill_enabled else s.ink

    # ---- 长发（脑后）----
    if char.hair in {"long", "ponytail"}:
        back = [(cx - head_r * 1.02, head_cy - head_r * 0.15),
                (cx + head_r * 1.02, head_cy - head_r * 0.15),
                (cx + head_r * 1.1, shoulder_y + h * 0.01),
                (cx - head_r * 1.1, shoulder_y + h * 0.01)]
        c.polygon(back, fill=hair if s.fill_enabled else None,
                  outline=None if s.fill_enabled else s.ink, width=lw)

    # ---- 头 ----
    if s.fill_enabled and not silhouette:
        c.circle((cx, head_cy), head_r, fill=s.skin, outline=outline, width=lw)
    else:
        c.circle((cx, head_cy), head_r, fill=cloth, outline=outline, width=lw)

    # ---- 头发 ----
    if char.hair == "bald" or silhouette:
        pass
    elif char.hair == "hat":
        c.rect((cx - head_r * 1.15, head_cy - head_r * 1.35, cx + head_r * 1.15,
                head_cy - head_r * 0.62),
               fill=hair if s.fill_enabled else None,
               outline=None if s.fill_enabled else s.ink, width=lw)
        c.line([(cx - head_r * 1.55, head_cy - head_r * 0.62),
                (cx + head_r * 1.55, head_cy - head_r * 0.62)], fill=s.ink, width=max(3, lw + 1))
    elif char.hair == "hood":
        c.circle((cx, head_cy), head_r * 1.3, fill=hair if s.fill_enabled else None,
                 outline=None if s.fill_enabled else s.ink, width=lw)
        c.polygon([(cx - head_r * 1.15, head_cy + head_r * 0.95),
                   (cx - head_r * 0.25, head_cy - head_r * 0.2),
                   (cx + head_r * 0.25, head_cy - head_r * 0.2),
                   (cx + head_r * 1.15, head_cy + head_r * 0.95),
                   (cx, head_cy + head_r * 1.45)],
                  fill=hair if s.fill_enabled else None, outline=None, width=0)
    else:
        cap = []
        for i in range(15):
            a = math.pi + i / 14 * math.pi
            cap.append((cx + math.cos(a) * head_r * 1.07, head_cy + math.sin(a) * head_r * 0.98))
        cap += [(cx + head_r * 1.07, head_cy - head_r * 0.24),
                (cx - head_r * 1.07, head_cy - head_r * 0.24)]
        c.polygon(cap, fill=hair if s.fill_enabled else None,
                  outline=None if s.fill_enabled else s.ink, width=lw)
        if char.hair == "messy":
            for i in range(4):
                x = cx - head_r * 0.85 + i * head_r * 0.55
                c.polygon([(x, head_cy - head_r * 0.92), (x + head_r * 0.26, head_cy - head_r * 1.5),
                           (x + head_r * 0.52, head_cy - head_r * 0.92)],
                          fill=hair if s.fill_enabled else None, outline=None, width=0)
        if char.hair == "bun":
            c.circle((cx, head_cy - head_r * 1.2), head_r * 0.4,
                     fill=hair if s.fill_enabled else None,
                     outline=None if s.fill_enabled else s.ink, width=lw)
        if char.hair == "ponytail":
            c.ellipse((cx + head_r * 0.9, head_cy - head_r * 0.55, cx + head_r * 2.0,
                       head_cy + head_r * 1.1),
                      fill=hair if s.fill_enabled else None,
                      outline=None if s.fill_enabled else s.ink, width=lw)

    # ---- 五官 ----
    if not silhouette and pose != "back":
        feature = mix(s.skin, "#111111", 0.72) if s.fill_enabled else s.ink
        zoom = 1.3 if pose == "portrait" else 1.0
        eye_y = head_cy - head_r * 0.02
        for side in (-1, 1):
            ex = cx + side * head_r * 0.36 * zoom - facing * head_r * 0.04
            c.ellipse((ex - head_r * 0.093 * zoom, eye_y - head_r * 0.135 * zoom,
                       ex + head_r * 0.093 * zoom, eye_y + head_r * 0.135 * zoom), fill=feature)
        c.line([(cx - head_r * 0.16 * zoom + facing * head_r * 0.06, head_cy + head_r * 0.40),
                (cx + head_r * 0.16 * zoom + facing * head_r * 0.06, head_cy + head_r * 0.40)],
               fill=feature, width=max(2, int(lw * zoom * 0.8)))

    # ---- 配饰 ----
    if silhouette:
        return
    if char.accessory == "scarf":
        c.rect((cx - half_sh * 0.62, shoulder_y - h * 0.012, cx + half_sh * 0.62,
                shoulder_y + h * 0.028),
               fill=s.area("accent") if s.fill_enabled else None, outline=outline, width=lw,
               radius=int(h * 0.008))
        c.polygon([(cx + half_sh * 0.42 * facing, shoulder_y + h * 0.02),
                   (cx + half_sh * 0.78 * facing, shoulder_y + h * 0.11),
                   (cx + half_sh * 0.44 * facing, shoulder_y + h * 0.08)],
                  fill=s.area("accent") if s.fill_enabled else None, outline=outline, width=lw)
    elif char.accessory == "glasses":
        for side in (-1, 1):
            ex = cx + side * head_r * 0.36
            c.circle((ex, head_cy - head_r * 0.02), head_r * 0.24, fill=None, outline=s.ink,
                     width=max(2, lw - 1))
        c.line([(cx - head_r * 0.13, head_cy - head_r * 0.02),
                (cx + head_r * 0.13, head_cy - head_r * 0.02)], fill=s.ink, width=max(2, lw - 1))
    elif char.accessory == "sword":
        c.line([(cx + half_sh * 1.05, shoulder_y - h * 0.02),
                (cx + half_sh * 1.15, hip_y + h * 0.02)], fill=s.ink, width=max(3, lw + 1))
        c.line([(cx + half_sh * 0.88, hip_y - h * 0.02),
                (cx + half_sh * 1.32, hip_y + h * 0.01)], fill=s.ink, width=max(2, lw))
    elif char.accessory == "umbrella":
        tip_x = cx + h * 0.07
        c.line([(cx, shoulder_y), (tip_x, head_cy - head_r * 1.9)], fill=s.ink, width=max(2, lw))
        pts = [(tip_x - h * 0.17, head_cy - head_r * 1.55)]
        for i in range(9):
            a = math.pi + i / 8 * math.pi
            pts.append((tip_x + math.cos(a) * h * 0.17, head_cy - head_r * 1.4 + math.sin(a) * h * 0.1))
        pts.append((tip_x + h * 0.17, head_cy - head_r * 1.55))
        c.polygon(pts, fill=s.area("accent") if s.fill_enabled else None, outline=outline, width=lw)
    elif char.accessory == "lantern":
        lx = cx + half_sh * 1.1 * facing
        ly = hand_y + h * 0.04
        c.line([(lx, hand_y), (lx, ly)], fill=s.ink, width=max(2, lw))
        c.polygon([(lx - h * 0.022, ly), (lx + h * 0.022, ly),
                   (lx + h * 0.017, ly + h * 0.055), (lx - h * 0.017, ly + h * 0.055)],
                  fill=s.area("accent") if s.fill_enabled else None, outline=outline, width=lw)
        if s.fill_enabled:
            c.radial_glow((lx, ly + h * 0.03), h * 0.16, s.accent, alpha=110, blur=18)


def place_characters(canvas: Canvas, s: Style, cast: list[Character], composition: str,
                     plan: list[dict] | None = None) -> None:
    if not cast:
        return
    plan = plan or character_plan(composition, len(cast), canvas.w, canvas.h)
    for char, spot in zip(cast, plan):
        if s.fill_enabled:
            canvas.alpha_shape_ellipse(
                (spot["x"] - spot["h"] * 0.2, spot["base_y"] - spot["h"] * 0.012,
                 spot["x"] + spot["h"] * 0.2, spot["base_y"] + spot["h"] * 0.012),
                s.ink, 45)
        draw_character(canvas, s, char, spot["x"], spot["base_y"], spot["h"],
                       pose=spot.get("pose", "stand"), facing=spot.get("facing", 1),
                       silhouette=spot.get("silhouette", False))
