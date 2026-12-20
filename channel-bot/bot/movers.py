"""Кто растёт за сессию: котировки с Stooq (бесплатно, без ключа). Список бумаг — в config.json."""
import csv
import datetime as dt
import html
import io
import urllib.request

UA = "Mozilla/5.0 (compatible; ChannelBot/1.0)"


def fetch_quotes(symbols):
    q = "+".join(f"{s.lower()}.us" for s in symbols)
    url = f"https://stooq.com/q/l/?s={q}&f=sd2ohlc&h&e=csv"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        raw = r.read(500_000).decode("utf-8", "replace")
    rows = {}
    for row in csv.DictReader(io.StringIO(raw)):
        try:
            sym = row["Symbol"].upper().removesuffix(".US")
            rows[sym] = {"date": row["Date"], "open": float(row["Open"]), "close": float(row["Close"])}
        except (KeyError, ValueError, TypeError):
            continue  # «N/D» и прочие пустые значения
    return rows


def build(cfg, day):
    """Текст поста или None, если данных за этот день нет (например, ещё не обновились)."""
    mcfg = cfg.get("movers", {})
    tickers = mcfg.get("tickers", {})
    if not tickers:
        return None
    quotes = fetch_quotes(list(tickers))
    res = []
    for sym, q in quotes.items():
        if q["date"] != day.isoformat() or q["open"] <= 0:
            continue
        res.append((sym, tickers.get(sym, ""), (q["close"] / q["open"] - 1) * 100))
    if len(res) < 3:
        return None
    res.sort(key=lambda x: x[2], reverse=True)
    up = [r for r in res if r[2] > 0][: mcfg.get("top", 5)]
    down = [r for r in reversed(res) if r[2] < 0][: mcfg.get("bottom", 3)]
    lines = [f"<b>📈 Кто растёт на Уолл-стрит</b>",
             f"Динамика за сессию {day.strftime('%d.%m.%Y')} от цены открытия, по отслеживаемым бумагам:", ""]
    if up:
        for i, (s, n, p) in enumerate(up, 1):
            lines.append(f"{i}. <b>{html.escape(s)}</b> {html.escape(n)} {p:+.1f}%")
    else:
        lines.append("Роста среди отслеживаемых бумаг сегодня не было.")
    if down:
        lines += ["", "<b>Слабее рынка:</b>"]
        for s, n, p in down:
            lines.append(f"• <b>{html.escape(s)}</b> {html.escape(n)} {p:+.1f}%")
    lines += ["", f"<i>Источник данных: Stooq, возможны задержки. {html.escape(cfg.get('disclaimer', ''))}</i>"]
    tags = list(cfg.get("hashtags", []))
    w = mcfg.get("rally_window")
    if w and w[0] <= day.isoformat() <= w[1]:
        tags.insert(0, "#новогоднеералли")
    if tags:
        lines.append(html.escape(" ".join(tags)))
    return "\n".join(lines)
