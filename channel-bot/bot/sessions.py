"""Календарь торговых сессий NYSE/Nasdaq и события «открытие / закрытие / биржа закрыта»."""
import datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
MSK = ZoneInfo("Europe/Moscow")


def _hm(s):
    h, m = s.split(":")
    return dt.time(int(h), int(m))


class Calendar:
    def __init__(self, scfg):
        self.holidays = scfg.get("holidays", {})
        self.early = scfg.get("early_close", {})
        self.open = _hm(scfg.get("open", "09:30"))
        self.close = _hm(scfg.get("close", "16:00"))

    def session(self, d):
        """(открытие, закрытие) как aware-datetime или None, если в этот день торгов нет."""
        if d.weekday() >= 5 or d.isoformat() in self.holidays:
            return None
        close = _hm(self.early[d.isoformat()]) if d.isoformat() in self.early else self.close
        return (dt.datetime.combine(d, self.open, NY), dt.datetime.combine(d, close, NY))


def _msk(d):
    return d.astimezone(MSK).strftime("%H:%M")


def due_events(cfg, now):
    """События, которые пора опубликовать прямо сейчас (окно после наступления события)."""
    scfg = cfg["sessions"]
    label = scfg.get("label", "Уолл-стрит (NYSE и Nasdaq)")
    cal = Calendar(scfg)
    d = now.astimezone(NY).date()
    events = []
    sess = cal.session(d)
    if sess:
        o, c = sess
        early = d.isoformat() in cal.early
        if o <= now < o + dt.timedelta(minutes=scfg.get("open_window_min", 60)):
            text = (f"🔔 <b>Открытие торгов: {label}</b>\n"
                    f"Основная сессия началась в {o.strftime('%H:%M')} по Нью-Йорку ({_msk(o)} МСК).")
            if early:
                text += (f"\n⏱ Сегодня сокращённый день: торги завершатся в "
                         f"{c.strftime('%H:%M')} ET ({_msk(c)} МСК).")
            events.append({"id": f"open-{d}", "kind": "open", "text": text, "day": d})
        if c <= now < c + dt.timedelta(minutes=scfg.get("close_window_min", 90)):
            text = (f"🔕 <b>Закрытие торгов: {label}</b>\n"
                    f"Основная сессия завершилась в {c.strftime('%H:%M')} ET ({_msk(c)} МСК).")
            events.append({"id": f"close-{d}", "kind": "close", "text": text, "day": d})
    elif d.weekday() < 5:
        name = cfg["sessions"].get("holidays", {}).get(d.isoformat())
        ny_now = now.astimezone(NY)
        if name and 1 <= ny_now.hour < 9:
            text = f"🚫 <b>Сегодня американские биржи закрыты</b>\nВыходной: {name}. Криптовалютный рынок работает как обычно."
            events.append({"id": f"closed-{d}", "kind": "closed", "text": text, "day": d})
    return events
