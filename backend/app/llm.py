from __future__ import annotations

import os
import json
import httpx
from .models import LLMConfig


async def call_optional_llm(
    system_prompt: str,
    user_prompt: str,
    config: LLMConfig | None = None,
) -> tuple[str | None, str]:
    """
    Calls an optional LLM provider (Gemini, OpenAI, or Ollama).
    Returns (response_text_or_None, mode_label).
    Falls back cleanly to None when no key/provider is configured.
    """
    cfg = config or LLMConfig()
    provider = cfg.provider

    gemini_key = cfg.api_key if provider == "gemini" else os.getenv("GEMINI_API_KEY")
    openai_key = cfg.api_key if provider == "openai" else os.getenv("OPENAI_API_KEY")
    ollama_url = cfg.base_url or os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")

    if provider == "heuristic":
        return None, "Agentic Rule + sqlglot AST Engine"

    if provider in ("gemini", "auto") and gemini_key:
        model = cfg.model or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={gemini_key}"
        payload = {
            "contents": [
                {"role": "user", "parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}
            ],
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 1500},
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(url, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    text = (
                        data.get("candidates", [{}])[0]
                        .get("content", {})
                        .get("parts", [{}])[0]
                        .get("text")
                    )
                    if text:
                        return text.strip(), f"Hybrid LangGraph + Gemini ({model})"
        except Exception:
            pass

    if provider in ("openai", "auto") and openai_key:
        model = cfg.model or "gpt-4o-mini"
        base = (cfg.base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        headers = {"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "temperature": 0.2,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(f"{base}/chat/completions", headers=headers, json=payload)
                if resp.status_code == 200:
                    data = resp.json()
                    text = data["choices"][0]["message"]["content"]
                    if text:
                        return text.strip(), f"Hybrid LangGraph + OpenAI ({model})"
        except Exception:
            pass

    if provider == "ollama":
        model = cfg.model or os.getenv("OLLAMA_MODEL", "llama3.1")
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    f"{ollama_url.rstrip('/')}/api/chat",
                    json={
                        "model": model,
                        "stream": False,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                if resp.status_code == 200:
                    text = resp.json().get("message", {}).get("content")
                    if text:
                        return text.strip(), f"Hybrid LangGraph + Ollama ({model})"
        except Exception:
            pass

    return None, "Agentic Rule + sqlglot AST Engine"


def try_extract_json(text: str | None) -> dict | None:
    if not text:
        return None
    cleaned = text.strip()
    if "```" in cleaned:
        parts = cleaned.split("```")
        for part in parts:
            candidate = part.strip()
            if candidate.startswith("json"):
                candidate = candidate[4:].strip()
            if candidate.startswith("{") and candidate.endswith("}"):
                try:
                    return json.loads(candidate)
                except Exception:
                    continue
    if cleaned.startswith("{") and cleaned.endswith("}"):
        try:
            return json.loads(cleaned)
        except Exception:
            return None
    return None
