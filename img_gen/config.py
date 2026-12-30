"""全局配置：读取 .env / 环境变量，定位字体。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Noto CJK 字体候选（按优先级），保证中英文都能渲染
SANS_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
SERIF_FONTS = [
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
]


def _strip_quotes(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def load_dotenv(path: str | Path | None = None) -> None:
    """极简 .env 解析：不覆盖已存在的环境变量。"""
    candidates = []
    if path:
        candidates.append(Path(path))
    candidates.append(PROJECT_ROOT / ".env")
    candidates.append(Path.cwd() / ".env")
    for candidate in candidates:
        if not candidate or not candidate.is_file():
            continue
        for raw in candidate.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            if key.startswith("export "):
                key = key[len("export "):].strip()
            if key and key not in os.environ:
                os.environ[key] = _strip_quotes(value)
        return


@dataclass
class Settings:
    api_key: str = ""
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    provider: str = "deepseek"
    timeout: float = 180.0
    out_dir: Path = field(default_factory=lambda: PROJECT_ROOT / "out")
    page_size: tuple[int, int] = (1080, 1440)
    # HTTP 服务
    host: str = "127.0.0.1"
    port: int = 7861
    # 字体族 -> 字体文件
    sans_font: str = ""
    serif_font: str = ""

    @classmethod
    def load(cls, dotenv: str | Path | None = None) -> "Settings":
        load_dotenv(dotenv)
        out = os.environ.get("IMG_GEN_OUT", "out")
        out_path = Path(out)
        if not out_path.is_absolute():
            out_path = PROJECT_ROOT / out_path
        return cls(
            api_key=os.environ.get("DEEPSEEK_API_KEY", "") or os.environ.get("LLM_API_KEY", ""),
            base_url=(os.environ.get("DEEPSEEK_BASE_URL") or os.environ.get("LLM_BASE_URL")
                      or "https://api.deepseek.com").rstrip("/"),
            model=os.environ.get("DEEPSEEK_MODEL") or os.environ.get("LLM_MODEL") or "deepseek-chat",
            provider=os.environ.get("LLM_PROVIDER", "deepseek"),
            out_dir=out_path,
            host=os.environ.get("IMG_GEN_HOST") or os.environ.get("HOST") or "127.0.0.1",
            port=int(os.environ.get("IMG_GEN_PORT") or os.environ.get("PORT") or 7861),
            sans_font=_first_existing(SANS_FONTS),
            serif_font=_first_existing(SERIF_FONTS),
        )


def _first_existing(paths: list[str]) -> str:
    for path in paths:
        if Path(path).is_file():
            return path
    raise FileNotFoundError("找不到可用字体，请安装 Noto CJK 字体（fonts-noto-cjk）")
