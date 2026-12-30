"""风格注册表。"""

from __future__ import annotations

from .abstract_scifi import AbstractScifi
from .anime_jp import AnimeJP
from .base import Style
from .bw_lineart import BWLineart
from .clean_light import CleanLight
from .neon_night import NeonNight
from .warm_paper import WarmPaper

_FACTORIES = {
    "clean_light": CleanLight,
    "bw_lineart": BWLineart,
    "anime_jp": AnimeJP,
    "abstract_scifi": AbstractScifi,
    "warm_paper": WarmPaper,
    "neon_night": NeonNight,
}

STYLE_LABELS = {
    "clean_light": "浅色极简（白底 + 黑色大字）",
    "bw_lineart": "黑白线框（黑底白线、几何线稿）",
    "anime_jp": "日本动漫（高饱和色块 + 速度线）",
    "abstract_scifi": "抽象科幻（深色霓虹渐变 + 网格）",
    "warm_paper": "暖调纸质（米色底 + 衬线字）",
    "neon_night": "赛博朋克夜景（深紫底 + 粉/青描边）",
}

STYLE_KEYS = list(_FACTORIES)


def get_style(key: str) -> Style:
    key = (key or "clean_light").lower()
    if key not in _FACTORIES:
        raise KeyError(f"未知风格 {key}，可选：{', '.join(STYLE_KEYS)}")
    return _FACTORIES[key]()


__all__ = ["Style", "get_style", "STYLE_KEYS", "STYLE_LABELS"]
