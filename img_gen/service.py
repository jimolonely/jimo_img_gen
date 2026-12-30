"""HTTP 服务：把 img_gen 暴露成可直接被其它系统调用的 API + 一个自带的网页。

启动：
    python -m img_gen serve --host 127.0.0.1 --port 7861

接口（单张与批量是两个独立功能）：
    GET  /api/health          健康检查
    GET  /api/styles          可用风格
    POST /api/images/one      单张：一段文本 -> 一张图
    POST /api/images/batch    批量：故事或多段文本 -> 一组图
    GET  /files/{job}/{file}  取图 / 预览页
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel, Field

from .config import PROJECT_ROOT, Settings
from .llm import TextModelError, available_providers
from .pipeline import MODES, GenerationResult, generate, generate_from_texts, generate_one, parse_size
from .render.styles import STYLE_KEYS, STYLE_LABELS, get_style

log = logging.getLogger("img_gen.service")

MAX_TEXTS = 24
MAX_TEXT_LEN = 800

app = FastAPI(title="Jimo Img Gen", version="1.0.0",
              description="文本模型出分镜 + Python 绘制的故事漫画 / 配图服务")
WEB_INDEX = PROJECT_ROOT / "web" / "index.html"


# ---------------- 请求模型 ----------------

class OneRequest(BaseModel):
    text: str = Field(..., description="要画的一段文字")
    style: str = Field("clean_light", description=f"风格：{', '.join(STYLE_KEYS)}")
    mode: Literal["page", "panel"] = Field("page", description="page=完整漫画页，panel=纯画面")
    size: str | None = Field(None, description="尺寸，如 1080x1440 / 1080x1920")
    provider: str | None = Field(None, description="文本模型：deepseek / mock")
    note: str = Field("", description="给分镜师的额外要求")


class BatchRequest(BaseModel):
    story: str | None = Field(None, description="整段故事（会被拆成 pages 页）")
    texts: list[str] | None = Field(None, description="逐段文本，一段一页（优先于 story）")
    style: str = Field("clean_light")
    pages: int = Field(6, ge=1, le=MAX_TEXTS, description="仅 story 模式下生效")
    mode: Literal["page", "panel"] = "page"
    size: str | None = None
    provider: str | None = None
    title: str = ""
    note: str = ""


# ---------------- 工具 ----------------

def _job_dir(settings: Settings, job_id: str) -> Path:
    return settings.out_dir / "api" / job_id


def _new_job(settings: Settings) -> str:
    job_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    _job_dir(settings, job_id).mkdir(parents=True, exist_ok=True)
    return job_id


def _abs_url(request: Request, job_id: str, name: str) -> str:
    return f"{str(request.base_url).rstrip('/')}/files/{job_id}/{name}"


def _style_name(style: str) -> str:
    try:
        get_style(style)
    except KeyError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return style


def _size(value: str | None):
    try:
        return parse_size(value)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"size 非法：{exc}") from exc


def _payload(request: Request, job_id: str, result: GenerationResult, elapsed: float) -> dict:
    images = []
    for image in result.images:
        index = int(image.stem.split("_")[-1])
        panel = result.storyboard.panels[index - 1] if index - 1 < len(result.storyboard.panels) else None
        images.append({
            "index": index,
            "name": image.name,
            "url": _abs_url(request, job_id, image.name),
            "title": panel.title if panel else "",
            "narration": panel.narration if panel else "",
        })
    return {
        "job_id": job_id,
        "title": result.storyboard.title,
        "style": result.style,
        "style_label": STYLE_LABELS.get(result.style, result.style),
        "mode": result.mode,
        "size": list(result.size),
        "count": len(images),
        "images": images,
        "plan_url": _abs_url(request, job_id, "plan.json"),
        "preview_url": _abs_url(request, job_id, "index.html") if result.preview_path else None,
        "elapsed": round(elapsed, 2),
    }


def _run(job_id: str, settings: Settings, fn, *args, **kwargs) -> GenerationResult:
    target = _job_dir(settings, job_id)
    try:
        return fn(*args, settings, out_dir=target, **kwargs)
    except TextModelError as exc:
        raise HTTPException(status_code=502, detail=f"文本模型调用失败：{exc}") from exc
    except (ValueError, KeyError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


# ---------------- 页面 / 元信息 ----------------

@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    if not WEB_INDEX.is_file():
        return HTMLResponse("<h1>Jimo Img Gen</h1><p>web/index.html 缺失</p>")
    return HTMLResponse(WEB_INDEX.read_text(encoding="utf-8"))


@app.get("/api/health")
def health() -> dict:
    settings = Settings.load()
    return {
        "status": "ok",
        "provider_default": settings.provider,
        "providers": available_providers(),
        "api_key_configured": bool(settings.api_key),
        "styles": STYLE_KEYS,
        "modes": list(MODES),
    }


@app.get("/api/styles")
def styles() -> dict:
    return {"styles": [{"id": key, "label": STYLE_LABELS[key]} for key in STYLE_KEYS]}


@app.get("/api/jobs/{job_id}")
def job_meta(job_id: str) -> JSONResponse:
    settings = Settings.load()
    meta = _job_dir(settings, job_id) / "meta.json"
    if not meta.is_file():
        raise HTTPException(status_code=404, detail="unknown job")
    return JSONResponse(json.loads(meta.read_text(encoding="utf-8")))


# ---------------- 单张 ----------------

@app.post("/api/images/one")
def images_one(req: OneRequest, request: Request) -> dict:
    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="text 不能为空")
    if len(text) > MAX_TEXT_LEN:
        raise HTTPException(status_code=400, detail=f"text 过长（上限 {MAX_TEXT_LEN} 字）")
    style = _style_name(req.style)
    size = _size(req.size)
    settings = Settings.load()

    job_id = _new_job(settings)
    started = time.time()
    result = _run(job_id, settings, generate_one, text, style=style, provider=req.provider,
                  extra=req.note, mode=req.mode, size=size)
    payload = _payload(request, job_id, result, time.time() - started)
    payload["kind"] = "one"
    (_job_dir(settings, job_id) / "meta.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("one job %s done in %.1fs", job_id, payload["elapsed"])
    return payload


# ---------------- 批量 ----------------

@app.post("/api/images/batch")
def images_batch(req: BatchRequest, request: Request) -> dict:
    style = _style_name(req.style)
    size = _size(req.size)
    settings = Settings.load()

    texts = [t.strip() for t in (req.texts or []) if t and t.strip()]
    if texts:
        if len(texts) > MAX_TEXTS:
            raise HTTPException(status_code=400, detail=f"最多 {MAX_TEXTS} 段")
        too_long = [i for i, t in enumerate(texts) if len(t) > MAX_TEXT_LEN]
        if too_long:
            raise HTTPException(status_code=400, detail=f"第 {too_long[0] + 1} 段过长")
    elif not (req.story or "").strip():
        raise HTTPException(status_code=400, detail="story 与 texts 至少给一个")

    job_id = _new_job(settings)
    started = time.time()
    if texts:
        result = _run(job_id, settings, generate_from_texts, texts, style=style,
                      provider=req.provider, extra=req.note, title=req.title,
                      context=(req.story or ""), mode=req.mode, size=size)
    else:
        result = _run(job_id, settings, generate, req.story, style=style, pages=req.pages,
                      provider=req.provider, extra=req.note, mode=req.mode, size=size)
    payload = _payload(request, job_id, result, time.time() - started)
    payload["kind"] = "batch"
    (_job_dir(settings, job_id) / "meta.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("batch job %s done: %d images in %.1fs", job_id, payload["count"], payload["elapsed"])
    return payload


# ---------------- 文件 ----------------

@app.get("/files/{job_id}/{filename}")
def files(job_id: str, filename: str) -> FileResponse:
    settings = Settings.load()
    base = _job_dir(settings, job_id).resolve()
    target = (base / filename).resolve()
    if base not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="not found")
    media = {".png": "image/png", ".html": "text/html; charset=utf-8",
             ".json": "application/json", ".txt": "text/plain; charset=utf-8"}
    return FileResponse(target, media_type=media.get(target.suffix, "application/octet-stream"))
