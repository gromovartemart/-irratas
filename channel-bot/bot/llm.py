"""Вызов Claude через Anthropic Messages API (только стандартная библиотека)."""
import json
import os
import urllib.error
import urllib.request

API = "https://api.anthropic.com/v1/messages"


def ask(system, user, max_tokens=3000):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError("Не задан ANTHROPIC_API_KEY")
    model = os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5"
    body = json.dumps({
        "model": model,
        "max_tokens": max_tokens,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }).encode("utf-8")
    req = urllib.request.Request(
        API,
        data=body,
        headers={
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Anthropic API {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Anthropic API недоступен: {e.reason}") from None
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def parse_json(text):
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("В ответе модели нет JSON")
    return json.loads(text[a:b + 1])
