"""Точка входа: python -m bot.main [--mode auto|news|sessions|scheduled|check] [--dry-run] [--now ISO]"""
import argparse
import datetime as dt
import json
import sys
import time

from . import movers, news, sessions, state as st, telegram

MSK = sessions.MSK


def stage_scheduled(cfg, s, now, send):
    """Плановые посты из scheduled_posts.json (анонсы биржи, обновления, «новогоднее ралли» и т.д.)."""
    try:
        with open("scheduled_posts.json", encoding="utf-8") as f:
            posts = json.load(f).get("posts", [])
    except FileNotFoundError:
        return
    for p in posts:
        pid = f"sched-{p['id']}"
        if pid in s["done"]:
            continue
        when = dt.datetime.fromisoformat(f"{p['date']}T{p['time_msk']}").replace(tzinfo=MSK)
        if when <= now < when + dt.timedelta(hours=p.get("window_hours", 6)):
            send(p["text"])
            s["done"].append(pid)
            time.sleep(3)


def stage_sessions(cfg, s, now, send):
    for ev in sessions.due_events(cfg, now):
        eid = ev["id"]
        if eid in s["done"]:
            continue
        send(ev["text"])
        s["done"].append(eid)
        time.sleep(3)
        if ev["kind"] == "close" and cfg.get("movers", {}).get("enabled", True):
            try:
                text = movers.build(cfg, ev["day"])
            except Exception as e:
                print(f"[movers] {type(e).__name__}: {e}", file=sys.stderr)
                text = None
            if text:
                send(text)
            else:
                print("[movers] данных за сегодня нет — пост пропущен", file=sys.stderr)


def stage_news(cfg, s, now, send):
    n = cfg["news"]
    today = now.astimezone(MSK).date().isoformat()
    count = s["daily"].get(today, 0)
    if count >= n["daily_cap"]:
        print(f"[news] дневной лимит {n['daily_cap']} достигнут")
        return
    gap = None
    if s["last_news_at"]:
        gap = now - dt.datetime.fromisoformat(s["last_news_at"])
        if gap < dt.timedelta(minutes=n["interval_minutes"]):
            print("[news] ещё рано для следующей новости")
            return
    quiet = n.get("quiet_hours_msk")  # например [2, 6] — не публиковать с 02:00 до 06:00 МСК
    if quiet and quiet[0] <= now.astimezone(MSK).hour < quiet[1]:
        print("[news] тихие часы")
        return
    items = news.collect(cfg, now)
    cands = news.pick_candidates(items, s, n["max_candidates"])
    if not cands:
        print("[news] свежих новых новостей нет")
        return
    k = n["per_run"]
    if gap and gap > dt.timedelta(minutes=n["interval_minutes"] * 2.5):
        k += 1  # наверстываем, если был долгий простой
    k = min(k, n["daily_cap"] - count)
    posts = news.write_posts(cfg, cands, s["recent_titles"], k)
    if not posts:
        print("[news] модель не выбрала ни одной новости")
        return
    for i, (c, text) in enumerate(posts):
        send(text)
        s["seen"].append(c["uid"])
        s["recent_titles"].append(c["title"])
        s["daily"][today] = s["daily"].get(today, 0) + 1
        s["last_news_at"] = now.isoformat()
        if i < len(posts) - 1:
            time.sleep(3)


def stage_check(cfg, s, now, send):
    print("== Ленты ==")
    news.collect(cfg, now, verbose=True)
    print("== Календарь на сейчас ==")
    print(sessions.due_events(cfg, now) or "нет событий в текущем окне")
    print("== Stooq ==")
    try:
        print(movers.fetch_quotes(list(cfg["movers"]["tickers"])[:3]))
    except Exception as e:
        print(f"ошибка: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="auto", choices=["auto", "news", "sessions", "scheduled", "check"])
    ap.add_argument("--dry-run", action="store_true", help="ничего не отправлять и не сохранять состояние")
    ap.add_argument("--now", help="подменить текущее время (ISO, с часовым поясом) — для тестов")
    a = ap.parse_args()

    with open("config.json", encoding="utf-8") as f:
        cfg = json.load(f)
    now = dt.datetime.fromisoformat(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)

    s = st.load()

    def send(text):
        telegram.send(text, a.dry_run)

    stages = {
        "scheduled": stage_scheduled, "sessions": stage_sessions,
        "news": stage_news, "check": stage_check,
    }
    order = ["scheduled", "sessions", "news"] if a.mode == "auto" else [a.mode]
    failed = False
    for name in order:
        try:
            stages[name](cfg, s, now, send)
        except Exception as e:
            print(f"[{name}] ОШИБКА: {e}", file=sys.stderr)
            failed = True
    if not a.dry_run and a.mode != "check":
        st.save(s)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
