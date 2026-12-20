"""Отправка сообщений в Telegram-канал через Bot API."""
import json
import os
import urllib.error
import urllib.request

LIMIT = 4096


def send(text, dry=False):
    if len(text) > LIMIT:
        text = text[: LIMIT - 1] + "…"
    if dry:
        print("----- [dry-run] сообщение -----")
        print(text)
        print("-------------------------------")
        return
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        raise RuntimeError("Не заданы TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID")
    body = json.dumps({
        "chat_id": chat,
        "text": text,
        "parse_mode": "HTML",
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
    except urllib.error.HTTPError as e:
        # в сообщение об ошибке не попадает URL, чтобы токен не оказался в логах
        raise RuntimeError(f"Telegram вернул {e.code}: {e.read().decode('utf-8', 'replace')[:300]}") from None
    except urllib.error.URLError as e:
        raise RuntimeError(f"Telegram недоступен: {e.reason}") from None
