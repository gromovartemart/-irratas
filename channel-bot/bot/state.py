"""Состояние бота: что уже опубликовано. Хранится в state/state.json и коммитится обратно в репозиторий."""
import hashlib
import json
import os

PATH = os.environ.get("STATE_PATH", "state/state.json")


def uid(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:16]


def load():
    try:
        with open(PATH, encoding="utf-8") as f:
            s = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        s = {}
    s.setdefault("seen", [])           # uid опубликованных ссылок
    s.setdefault("recent_titles", [])  # последние заголовки (чтобы не повторять темы)
    s.setdefault("last_news_at", None)
    s.setdefault("daily", {})          # дата (МСК) -> число новостных постов
    s.setdefault("done", [])           # id уже отправленных событий (сессии, плановые посты)
    return s


def save(s):
    s["seen"] = s["seen"][-3000:]
    s["recent_titles"] = s["recent_titles"][-40:]
    s["done"] = s["done"][-400:]
    keep = sorted(s["daily"])[-10:]
    s["daily"] = {k: s["daily"][k] for k in keep}
    os.makedirs(os.path.dirname(PATH) or ".", exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    os.replace(tmp, PATH)
