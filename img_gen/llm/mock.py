"""离线模型：不需要网络，用于开发和渲染调试。"""

from __future__ import annotations

import json

from .base import TextModel

_DEMO = {
    "title": "灯塔守夜人",
    "subtitle": "一段关于等待与重逢的短篇",
    "cast": [
        {"id": "lin", "name": "林", "color": "#2F6FB0", "hair": "short",
         "accessory": "scarf", "note": "守塔人，蓝色围巾"},
        {"id": "zhou", "name": "周", "color": "#C8543A", "hair": "long",
         "accessory": "cloak", "note": "远行者，红色斗篷"},
    ],
    "pages": [
        {
            "heading": "第一页 · 风起",
            "title": "风起",
            "narration": "深夜，海面像一块被揉皱的铁皮，灯塔的光缓慢地扫过礁石。",
            "scene": {"location": "lighthouse", "time": "night", "weather": "wind",
                      "elements": ["lighthouse", "sea", "moon", "clouds"],
                      "cast": ["lin"], "composition": "wide"},
            "dialogue": [{"speaker": "lin", "text": "今晚的风不对。", "anchor": "top_right"}],
        },
        {
            "heading": "第二页 · 敲门",
            "title": "敲门",
            "narration": "凌晨三点，塔下的木门被敲响，节奏很轻，却敲在他的心上。",
            "scene": {"location": "room", "time": "night", "weather": "wind",
                      "elements": ["door", "lamp", "window"],
                      "cast": ["lin"], "composition": "medium"},
            "dialogue": [{"speaker": "lin", "text": "谁在门外？", "anchor": "top_left"}],
        },
        {
            "heading": "第三页 · 旧信",
            "title": "旧信",
            "narration": "门外没有人，只有一封被雨浸透的信，落款是十二年前的字迹。",
            "scene": {"location": "room", "time": "night", "weather": "rain",
                      "elements": ["window", "rain", "letter", "lamp"],
                      "cast": ["lin"], "composition": "closeup"},
            "dialogue": [{"speaker": "lin", "text": "这不可能。", "anchor": "bottom_right"}],
        },
        {
            "heading": "第四页 · 归船",
            "title": "归船",
            "narration": "天亮时，一艘船穿过雾，桅杆上挂着那条褪色的红斗篷。",
            "scene": {"location": "sea", "time": "dawn", "weather": "fog",
                      "elements": ["sea", "boat", "clouds", "hills"],
                      "cast": ["zhou", "lin"], "composition": "wide"},
            "dialogue": [{"speaker": "zhou", "text": "我回来了。", "anchor": "top_right"}],
        },
    ],
}


class MockModel(TextModel):
    name = "mock"

    def __init__(self) -> None:
        self.calls = 0

    def chat(self, system: str, user: str, json_mode: bool = True) -> str:
        self.calls += 1
        return json.dumps(_DEMO, ensure_ascii=False)
