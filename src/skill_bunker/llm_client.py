"""Zero-dependency OpenAI-Compatible LLM client (supports OpenAI, DeepSeek, Qwen, Gemini, OpenRouter, Ollama)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any
import urllib.error
import urllib.request

from .fs_utils import atomic_write_json, read_json
from .models import SkillBunkerError
from .paths import WorkspacePaths

LLM_BASE_URL_ENV = "SKILL_BUNKER_LLM_BASE_URL"
LLM_API_KEY_ENV = "SKILL_BUNKER_LLM_API_KEY"
LLM_MODEL_ENV = "SKILL_BUNKER_LLM_MODEL"

LLM_PRESETS: dict[str, dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "note": "Requires OpenAI API key",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "note": "Requires DeepSeek API key",
    },
    "qwen": {
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "note": "Requires Alibaba DashScope API key",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
        "note": "Requires Google Gemini API key",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openai/gpt-4o-mini",
        "note": "Requires OpenRouter API key",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "model": "qwen2.5:7b",
        "note": "Local free Ollama server (no real API key needed)",
    },
}


def llm_config_path(ws: WorkspacePaths) -> Path:
    return ws.config_dir / "llm.local.json"


def mask_api_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}...{key[-4:]}"


def load_llm_config(ws: WorkspacePaths) -> dict[str, Any]:
    """Load LLM config with env vars overriding workspace config/llm.local.json."""
    file_cfg = read_json(llm_config_path(ws), {}) or {}
    base_url = (os.environ.get(LLM_BASE_URL_ENV) or file_cfg.get("base_url") or "").strip().rstrip("/")
    api_key = (os.environ.get(LLM_API_KEY_ENV) or file_cfg.get("api_key") or "").strip()
    model = (os.environ.get(LLM_MODEL_ENV) or file_cfg.get("model") or "").strip()
    timeout = int(file_cfg.get("timeout", 90) or 90)
    temperature = float(file_cfg.get("temperature", 0.2) if file_cfg.get("temperature") is not None else 0.2)

    return {
        "base_url": base_url,
        "api_key": api_key,
        "model": model,
        "timeout": timeout,
        "temperature": temperature,
        "configured": bool(base_url and model),
        "config_path": str(llm_config_path(ws)),
    }


def save_llm_config(
    ws: WorkspacePaths,
    *,
    preset: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    model: str | None = None,
    timeout: int | None = None,
    temperature: float | None = None,
) -> dict[str, Any]:
    path = llm_config_path(ws)
    existing = read_json(path, {}) or {}

    if preset:
        key = preset.strip().lower()
        if key not in LLM_PRESETS:
            raise SkillBunkerError(f"Unknown LLM preset `{preset}`. Available: {', '.join(sorted(LLM_PRESETS.keys()))}")
        p = LLM_PRESETS[key]
        existing["base_url"] = p["base_url"]
        existing["model"] = p["model"]
        if key == "ollama" and not existing.get("api_key") and api_key is None:
            existing["api_key"] = "ollama"

    if base_url is not None:
        existing["base_url"] = base_url.strip().rstrip("/")
    if api_key is not None:
        existing["api_key"] = api_key.strip()
    if model is not None:
        existing["model"] = model.strip()
    if timeout is not None:
        existing["timeout"] = int(timeout)
    if temperature is not None:
        existing["temperature"] = float(temperature)

    if not existing.get("base_url") or not existing.get("model"):
        raise SkillBunkerError(
            "LLM config requires at least --base-url and --model (or use --preset openai|deepseek|qwen|gemini|openrouter|ollama)."
        )

    atomic_write_json(path, existing)
    return {
        "base_url": existing["base_url"],
        "model": existing["model"],
        "api_key_masked": mask_api_key(existing.get("api_key", "")),
        "timeout": existing.get("timeout", 90),
        "config_path": str(path),
    }


def chat_completion(
    ws: WorkspacePaths,
    messages: list[dict[str, str]],
    *,
    temperature: float | None = None,
    max_tokens: int = 2400,
) -> dict[str, Any]:
    """Send a Chat Completions request to any OpenAI-compatible endpoint via Python stdlib."""
    cfg = load_llm_config(ws)
    if not cfg["configured"]:
        raise SkillBunkerError(
            "Standalone LLM is not configured yet. "
            "Option 1 (No API key needed): open your vault in Antigravity / Claude Code / Cursor / Codex and chat directly. "
            "Option 2 (Standalone AI): run `skill-bunker llm config --preset deepseek --api-key <KEY>` (or `--preset ollama` for local free models)."
        )

    endpoint = f"{cfg['base_url']}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "skill-bunker/0.1",
    }
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"

    body = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": cfg["temperature"] if temperature is None else temperature,
        "max_tokens": max_tokens,
    }
    data_bytes = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(endpoint, data=data_bytes, headers=headers, method="POST")

    try:
        with urllib.request.urlopen(req, timeout=cfg["timeout"]) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise SkillBunkerError(f"LLM API HTTP {exc.code} from {endpoint}: {err_body}") from exc
    except Exception as exc:
        raise SkillBunkerError(f"Failed to reach LLM endpoint {endpoint}: {exc}") from exc

    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise SkillBunkerError(f"LLM endpoint returned non-JSON response: {raw[:300]}") from exc

    choices = parsed.get("choices") or []
    if not choices:
        raise SkillBunkerError(f"LLM response contained no choices: {raw[:300]}")
    content = (choices[0].get("message") or {}).get("content") or ""
    return {
        "model": parsed.get("model", cfg["model"]),
        "content": str(content).strip(),
        "usage": parsed.get("usage") or {},
    }


def extract_json_object(text: str) -> dict[str, Any]:
    """Robustly extract a JSON object from an LLM response (handles ```json fences and prose wrappers)."""
    stripped = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", stripped, re.DOTALL | re.IGNORECASE)
    if fence:
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            pass
    try:
        obj = json.loads(stripped)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    start = stripped.find("{")
    end = stripped.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(stripped[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    raise SkillBunkerError(f"Could not parse JSON object from LLM output: {stripped[:300]}")
