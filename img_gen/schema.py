"""分镜数据结构：模型输出的 JSON 在这里被清洗成稳定可渲染的对象。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

ANCHORS = {"top_left", "top_right", "bottom_left", "bottom_right", "center", "top_center"}
COMPOSITIONS = {"wide", "medium", "closeup", "silhouette", "aerial"}
HAIR_STYLES = {"short", "long", "bun", "ponytail", "bald", "hood", "hat", "messy"}
ACCESSORIES = {"scarf", "cloak", "glasses", "backpack", "lantern", "sword", "umbrella", "none"}


def _as_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, str):
        return value.strip()
    return default


def _as_str_list(value: Any, limit: int = 8) -> list[str]:
    if isinstance(value, str):
        items = [part.strip() for part in value.replace("，", ",").split(",")]
    elif isinstance(value, (list, tuple)):
        items = [_as_str(item) for item in value]
    else:
        items = []
    return [item for item in items if item][:limit]


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _as_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


@dataclass
class Character:
    id: str
    name: str
    color: str = "#2F6FB0"
    hair: str = "short"
    accessory: str = "none"
    note: str = ""

    @classmethod
    def from_dict(cls, data: Any, index: int = 0) -> "Character":
        data = _as_dict(data)
        name = _as_str(data.get("name")) or f"角色{index + 1}"
        cid = _as_str(data.get("id")) or f"c{index + 1}"
        hair = _as_str(data.get("hair"), "short").lower()
        accessory = _as_str(data.get("accessory"), "none").lower()
        return cls(
            id=cid,
            name=name,
            color=_as_str(data.get("color"), "#2F6FB0"),
            hair=hair if hair in HAIR_STYLES else "short",
            accessory=accessory if accessory in ACCESSORIES else "none",
            note=_as_str(data.get("note")),
        )


@dataclass
class Dialogue:
    speaker: str
    text: str
    anchor: str = "top_right"
    emotion: str = "neutral"

    @classmethod
    def from_dict(cls, data: Any) -> "Dialogue | None":
        if isinstance(data, str):
            text = data.strip()
            return cls(speaker="", text=text) if text else None
        data = _as_dict(data)
        text = _as_str(data.get("text"))
        if not text:
            return None
        anchor = _as_str(data.get("anchor"), "top_right").lower().replace("-", "_")
        if anchor not in ANCHORS:
            anchor = "top_right"
        return cls(
            speaker=_as_str(data.get("speaker")),
            text=text,
            anchor=anchor,
            emotion=_as_str(data.get("emotion"), "neutral"),
        )


@dataclass
class Scene:
    location: str = ""
    time: str = "day"
    weather: str = "clear"
    elements: list[str] = field(default_factory=list)
    cast: list[str] = field(default_factory=list)
    composition: str = "wide"

    @classmethod
    def from_dict(cls, data: Any) -> "Scene":
        data = _as_dict(data)
        composition = _as_str(data.get("composition"), "wide").lower()
        return cls(
            location=_as_str(data.get("location")),
            time=_as_str(data.get("time"), "day").lower(),
            weather=_as_str(data.get("weather"), "clear").lower(),
            elements=_as_str_list(data.get("elements")),
            cast=_as_str_list(data.get("cast"), limit=3),
            composition=composition if composition in COMPOSITIONS else "wide",
        )


@dataclass
class Panel:
    index: int
    title: str
    heading: str = ""
    narration: str = ""
    scene: Scene = field(default_factory=Scene)
    dialogue: list[Dialogue] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any, index: int) -> "Panel":
        data = _as_dict(data)
        dialogue = [d for d in (Dialogue.from_dict(x) for x in data.get("dialogue") or []) if d]
        return cls(
            index=index,
            title=_as_str(data.get("title")) or f"第{index}页",
            heading=_as_str(data.get("heading")),
            narration=_as_str(data.get("narration")),
            scene=Scene.from_dict(data.get("scene")),
            dialogue=dialogue[:3],
        )


@dataclass
class Storyboard:
    title: str
    subtitle: str = ""
    cast: list[Character] = field(default_factory=list)
    panels: list[Panel] = field(default_factory=list)

    def character_map(self) -> dict[str, Character]:
        return {c.id: c for c in self.cast}

    def to_dict(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "subtitle": self.subtitle,
            "cast": [
                {"id": c.id, "name": c.name, "color": c.color, "hair": c.hair,
                 "accessory": c.accessory, "note": c.note}
                for c in self.cast
            ],
            "pages": [
                {
                    "heading": p.heading,
                    "title": p.title,
                    "narration": p.narration,
                    "scene": {
                        "location": p.scene.location,
                        "time": p.scene.time,
                        "weather": p.scene.weather,
                        "elements": p.scene.elements,
                        "cast": p.scene.cast,
                        "composition": p.scene.composition,
                    },
                    "dialogue": [
                        {"speaker": d.speaker, "text": d.text, "anchor": d.anchor,
                         "emotion": d.emotion}
                        for d in p.dialogue
                    ],
                }
                for p in self.panels
            ],
        }

    @classmethod
    def from_dict(cls, data: Any) -> "Storyboard":
        data = _as_dict(data)
        cast = [Character.from_dict(item, i) for i, item in enumerate(data.get("cast") or [])]
        panels_raw = data.get("pages") or data.get("panels") or []
        panels = [Panel.from_dict(item, i + 1) for i, item in enumerate(panels_raw)]
        if not panels:
            raise ValueError("分镜内容为空：模型没有返回 pages 数组")
        board = cls(
            title=_as_str(data.get("title")) or "无题",
            subtitle=_as_str(data.get("subtitle")),
            cast=cast,
            panels=panels,
        )
        board._repair_references()
        return board

    def _repair_references(self) -> None:
        """把分镜里引用不到的说话人/角色回退到已有角色，保证画面连贯。"""
        ids = {c.id for c in self.cast}
        name_to_id = {c.name: c.id for c in self.cast}
        for panel in self.panels:
            fixed_cast = []
            for cid in panel.scene.cast:
                resolved = cid if cid in ids else name_to_id.get(cid)
                if resolved is None and self.cast:
                    resolved = self.cast[0].id
                if resolved and resolved not in fixed_cast:
                    fixed_cast.append(resolved)
            panel.scene.cast = fixed_cast
            for line in panel.dialogue:
                speaker = line.speaker
                if speaker in name_to_id:
                    line.speaker = name_to_id[speaker]
                elif speaker and speaker not in ids:
                    line.speaker = self.cast[0].id if self.cast else ""
