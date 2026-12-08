"""Клиент OpenAI-совместимого Chat Completions API (Ollama, vLLM, OpenAI) с дисковым кэшем."""

from __future__ import annotations

import hashlib
import http.client
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from .config import LLM_CACHE_DIR, LLMConfig


class LLMError(RuntimeError):
    pass


class LLMFormatError(LLMError):
    """GPT-OSS exhausted its format retry for this example."""


class LLMTransientError(LLMError):
    """Retries for a temporary transport error were exhausted."""


def extract_json(text: str):
    """Достаёт первый JSON-объект или массив из ответа модели (с учётом ```json и <think>)."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for opener, closer in (("{", "}"), ("[", "]")):
        start = text.find(opener)
        end = text.rfind(closer)
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                continue
    raise LLMError(f"Не удалось разобрать JSON: {text[:300]!r}")


class LLMClient:
    def __init__(self, config: LLMConfig, *, cache_dir: Path | None = LLM_CACHE_DIR, retries: int = 3):
        self.config = config
        self.cache_dir = cache_dir
        self.retries = retries
        self.calls = 0
        self.cache_hits = 0

    def _key(self, messages: list[dict], extra: dict) -> str:
        payload = json.dumps(
            {"cfg": self.config.public(), "messages": messages, "extra": extra},
            ensure_ascii=False,
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def chat(self, messages: list[dict], *, json_mode: bool = True, cache_salt: str = "", think_override: str | None = None) -> str:
        self.last_done_reason = None
        self.last_usage = {}
        key = self._key(messages, {"json": json_mode, "salt": cache_salt})
        path = self.cache_dir / key[:2] / f"{key}.json" if self.cache_dir else None
        if path and path.exists():
            self.cache_hits += 1
            return json.loads(path.read_text(encoding="utf-8"))["content"]
        cfg = self.config
        if cfg.api == "ollama":
            url = f"{cfg.base_url}/api/chat"
            body = {
                "model": cfg.model,
                "messages": messages,
                "stream": False,
                "keep_alive": "30m",
                "options": {"temperature": cfg.temperature, "seed": cfg.seed, "num_ctx": cfg.num_ctx,
                            "num_predict": cfg.max_tokens},
            }
            if cfg.think is not None:
                body["think"] = cfg.think
            if think_override is not None:
                body["think"] = think_override
                body["options"]["num_predict"] = 2048
            if json_mode:
                body["format"] = "json"
        else:
            url = f"{cfg.base_url}/chat/completions"
            body = {
                "model": cfg.model,
                "messages": messages,
                "temperature": cfg.temperature,
                "seed": cfg.seed,
                "max_tokens": cfg.max_tokens,
            }
            if json_mode:
                body["response_format"] = {"type": "json_object"}
        req = urllib.request.Request(
            url,
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {cfg.api_key}"},
        )
        last: Exception | None = None
        attempts = 2 if os.environ.get("BENCH_STRICT_RUN") == "1" else self.retries
        for attempt in range(attempts):
            try:
                started = time.monotonic()
                with urllib.request.urlopen(req, timeout=cfg.timeout_s) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                if data.get("error"):
                    raise LLMError("API вернул ошибку: " + self._redact(str(data["error"]))[:300])
                self.last_done_reason = data.get("done_reason")
                self.last_usage = {"prompt_tokens": data.get("prompt_eval_count"),
                                   "output_tokens": data.get("eval_count")}
                usage_file = os.environ.get("BENCH_USAGE_LOG")
                if usage_file:
                    with open(usage_file, "a", encoding="utf-8") as usage:
                        usage.write(json.dumps({"model": cfg.model, "seconds": round(time.monotonic() - started, 3),
                                                "prompt_tokens": data.get("prompt_eval_count"),
                                                "output_tokens": data.get("eval_count"),
                                                "done_reason": self.last_done_reason,
                                                "think": think_override if think_override else cfg.think}) + "\n")
                if cfg.api == "ollama":
                    content = data.get("message", {}).get("content") if self.uses_gpt_oss and json_mode else data["message"]["content"]
                else:
                    content = data["choices"][0]["message"]["content"]
                self.calls += 1
                if path:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(
                        json.dumps({"config": self.config.public(), "messages": messages, "content": content},
                                   ensure_ascii=False),
                        encoding="utf-8",
                    )
                return content
            except urllib.error.HTTPError as exc:
                detail = self._redact(exc.read().decode("utf-8", "replace"))[:300]
                quota = re.search(
                    r"(?i)quota|credit|billing|usage limit|rate.limit|budget|insufficient funds|unauthori[sz]ed|invalid api key",
                    detail,
                )
                if exc.code < 500 or quota:
                    raise LLMError(f"LLM недоступна ({cfg.base_url}, {cfg.model}): HTTP {exc.code} {detail}") from exc
                last = f"HTTP {exc.code}"
            except (OSError, http.client.HTTPException, KeyError, ValueError) as exc:
                last = type(exc).__name__
            if attempt + 1 < attempts:
                print(f"{cfg.model}: временная ошибка {last}; повтор через 2 с", file=sys.stderr, flush=True)
                time.sleep(2)
        raise LLMTransientError(f"{cfg.model}: временная ошибка после повтора ({last})")

    def list_models(self) -> list[str] | None:
        """Модели, скачанные в Ollama (None для OpenAI-совместимого API или при ошибке)."""
        if self.config.api != "ollama":
            return None
        try:
            with urllib.request.urlopen(f"{self.config.base_url}/api/tags", timeout=10) as resp:
                return [m["name"] for m in json.loads(resp.read().decode("utf-8")).get("models", [])]
        except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
            raise LLMError(f"LLM недоступна ({self.config.base_url}): {exc}") from exc

    @property
    def uses_gpt_oss(self):
        return self.config.api == "ollama" and self.config.model.startswith("gpt-oss:")

    def _redact(self, text):
        for key in (self.config.api_key, os.getenv("OLLAMA_API_KEY"), os.getenv("BENCH_LLM_API_KEY")):
            if key:
                text = text.replace(key, "[redacted]")
        return re.sub(r'(?i)bearer\s+[^\s,";]+', "[redacted]", text)

    def _gpt_oss_json(self, messages, cache_salt, validator):
        for retry in (False, True):
            think = "low" if retry else self.config.think
            content = self.chat(messages, cache_salt=cache_salt + (":retry-low" if retry else ""),
                                think_override="low" if retry else None)
            # Capture only the final content, already redacted, before invoking the parser.
            diagnostic = {"model": self.config.model, "think": think, "retry": retry,
                          "done_reason": self.last_done_reason, **self.last_usage,
                          "content": self._redact(content) if isinstance(content, str) else None}
            try:
                if not isinstance(content, str):
                    raise LLMError("Missing or non-text content")
                value = extract_json(content)
                if validator is not None and not validator(value):
                    raise LLMError("Invalid response schema")
                return value
            except LLMError as exc:
                diagnostic["error"] = self._redact(str(exc))
                usage_log = os.environ.get("BENCH_USAGE_LOG")
                if usage_log:
                    with Path(usage_log).with_name("invalid_responses.jsonl").open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(diagnostic, ensure_ascii=False) + "\n")
                if retry:
                    raise LLMFormatError("GPT-OSS: невалидный ответ после повтора think=low") from None
                print(f"GPT-OSS: невалидный ответ, done_reason={self.last_done_reason!r}; "
                      "повтор think=low, num_predict=2048", file=sys.stderr, flush=True)

    def _judge_json(self, messages, cache_salt, validator):
        for retry in (False, True):
            salt = cache_salt + (":retry" if retry else "")
            content = self.chat(messages, cache_salt=salt)
            try:
                value = extract_json(content)
                if not validator(value):
                    raise LLMError("Invalid judge schema")
                return value
            except LLMError:
                if self.cache_dir is not None:
                    key = self._key(messages, {"json": True, "salt": salt})
                    path = self.cache_dir / key[:2] / f"{key}.json"
                    if path.exists():
                        # Keep the original reply for audit, but never serve it again.
                        path.replace(path.with_suffix(f".{time.time_ns()}.invalid"))
                if retry:
                    raise LLMFormatError("Невалидный ответ судьи после повтора") from None
                print(f"{self.config.model}: невалидный ответ судьи; повтор с теми же параметрами",
                      file=sys.stderr, flush=True)

    def chat_json(self, system: str, user: str, *, cache_salt: str = "", validator=None):
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        if self.uses_gpt_oss:
            return self._gpt_oss_json(messages, cache_salt, validator)
        if validator is not None:
            return self._judge_json(messages, cache_salt, validator)
        content = self.chat(messages, cache_salt=cache_salt)
        try:
            return extract_json(content)
        except LLMError:
            content = self.chat(messages, cache_salt=cache_salt + ":retry")
            return extract_json(content)
