"""文本模型抽象层：任何能返回 JSON 的对话模型都可以接进来。"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass


class TextModelError(RuntimeError):
    pass


class TextModel:
    """文本模型接口：只需实现 name 与 chat()。"""

    name = "base"

    def chat(self, system: str, user: str, json_mode: bool = True) -> str:
        raise NotImplementedError


@dataclass
class OpenAICompatibleModel(TextModel):
    """OpenAI Chat Completions 协议的通用实现（DeepSeek 等均兼容）。"""

    api_key: str
    base_url: str = "https://api.deepseek.com"
    model: str = "deepseek-chat"
    timeout: float = 180.0
    temperature: float = 0.7
    max_tokens: int = 8000
    retries: int = 3
    name = "openai_compatible"

    def chat(self, system: str, user: str, json_mode: bool = True) -> str:
        if not self.api_key:
            raise TextModelError("缺少 API Key：请在 .env 中设置 DEEPSEEK_API_KEY")
        payload: dict = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        url = f"{self.base_url.rstrip('/')}/chat/completions"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        last_error: Exception | None = None
        for attempt in range(1, self.retries + 1):
            request = urllib.request.Request(
                url,
                data=body,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.api_key}",
                },
                method="POST",
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                return data["choices"][0]["message"]["content"]
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "ignore")[:400]
                last_error = TextModelError(f"HTTP {exc.code}: {detail}")
                if exc.code in (400, 401, 403, 404):
                    raise last_error from exc
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                last_error = TextModelError(f"请求失败: {exc}")
            if attempt < self.retries:
                time.sleep(1.5 * attempt)
        raise last_error or TextModelError("未知错误")


class DeepSeekModel(OpenAICompatibleModel):
    name = "deepseek"


def extract_json(text: str) -> dict:
    """从模型回复里稳妥地抠出 JSON 对象。"""
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        chunk = text[start:end + 1]
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            # 容忍尾随逗号
            cleaned = re.sub(r",\s*([}\]])", r"\1", chunk)
            try:
                return json.loads(cleaned)
            except json.JSONDecodeError as exc:
                raise TextModelError(f"模型返回内容不是合法 JSON: {exc}") from exc
    raise TextModelError("模型返回内容里找不到 JSON 对象")
