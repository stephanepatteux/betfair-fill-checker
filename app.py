import html
import os
import threading
import time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv
from flask import Flask, request

from fill import walk_ladder

load_dotenv()
KEY = os.environ["ODDS_API_KEY"].strip()
BASE = "https://api.odds-api.net/v1"
HEADERS = {
    "X-API-Key": KEY,
    "Accept": "application/json",
    "User-Agent": "FillCheckerTutorial/1.0",
}
SAMPLE_SECONDS = 60
DEPTH = 3
LONDON = ZoneInfo("Europe/London")
app = Flask(__name__)
lock = threading.RLock()
state = {
    "credits": 0,
    "notice": "Starting…",
    "event": "",
    "event_id": "",
    "market": None,
    "as_of": None,
}


def api_get(path, params):
    response = requests.get(BASE + path, params=params, headers=HEADERS, timeout=30)
    with lock:
        state["credits"] = int(state.get("credits") or 0) + 1
    if response.status_code == 401:
        raise RuntimeError("API key was rejected (401). Check .env.")
    if response.status_code == 403:
        raise RuntimeError("This plan cannot make that call (403).")
    response.raise_for_status()
    return response.json()


def rows(payload):
    found = payload.get("items") or payload.get("events") or []
    return found if isinstance(found, list) else []


def event_title(item):
    title = item.get("name") or item.get("title")
    if title:
        return str(title)
    home = item.get("home_team") or item.get("home")
    away = item.get("away_team") or item.get("away")
    if home and away:
        return f"{home} v {away}"
    return "Unnamed event"


def choose_event():
    listed = rows(api_get("/events", {"bookmakers": "betfair", "limit": 6}))
    try:
        live = rows(
            api_get(
                "/events",
                {"bookmakers": "betfair", "limit": 4, "event_states": "in_play"},
            )
        )
    except Exception:
        live = []
    for item in live + listed:
        if not isinstance(item, dict):
            continue
        event_id = str(item.get("event_id") or item.get("id") or "")
        if event_id:
            return event_id, event_title(item)
    return "", ""


def choose_market(payload):
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return None
    match = []
    rest = []
    for market in items:
        if not isinstance(market, dict) or not market.get("selections"):
            continue
        name = str(market.get("market_name") or "")
        key = str(market.get("market_key") or "")
        if "match odds" in name.lower() or "moneyline" in key.lower():
            match.append(market)
        else:
            rest.append(market)
    found = match + rest
    return found[0] if found else None


def sample():
    # List events once. An empty list must not call the API again every minute.
    if not state.get("listed"):
        state["listed"] = True
        event_id, title = choose_event()
        state["event_id"] = event_id
        state["event"] = title
    if not state.get("event_id"):
        state["notice"] = "No Betfair event was listed. Stop the script and start it again later."
        return
    event_id = state["event_id"]
    book = api_get(
        "/events/" + event_id + "/exchange/orderbook/snapshot",
        {"exchanges": "betfair", "depth": DEPTH, "price_view": "standard"},
    )
    state["market"] = choose_market(book)
    state["as_of"] = time.time()
    if state["market"] is None:
        state["notice"] = "The event was listed, but no order book came back."
    else:
        state["notice"] = "Book stored. Changing the stake does not call the API."


def money(amount, currency):
    digits = 0 if abs(amount) >= 100 else 2
    text = f"{amount:,.{digits}f}"
    cur = (currency or "").upper()
    if cur == "GBP":
        return "£" + text
    if cur == "EUR":
        return "€" + text
    if cur == "USD":
        return "$" + text
    if cur == "AUD":
        return "A$" + text
    if cur:
        return text + " " + cur
    return text


def esc(value):
    return html.escape(str(value or ""), quote=True)


def page(stake, side):
    market = state.get("market") or {}
    currency = market.get("currency") or ""
    levels_key = "available_to_lay" if side == "lay" else "available_to_back"
    cards = []
    for sel in market.get("selections") or []:
        if not isinstance(sel, dict):
            continue
        levels = sel.get(levels_key) or []
        fill = walk_ladder(levels, stake, side=side)
        best = fill.get("best_price")
        avg = fill.get("average_price")
        rows_html = []
        taken_by_price = {
            round(level["price"], 2): level["taken"] for level in fill.get("levels") or []
        }
        usable = []
        for level in levels:
            try:
                price = float(level.get("price"))
                size = float(level.get("size"))
            except (TypeError, ValueError):
                continue
            if price <= 1 or size <= 0:
                continue
            usable.append((price, size))
        # Back: highest price first. Lay: lowest price first. Same order as the fill.
        usable.sort(reverse=(side == "back"))
        for price, size in usable[:DEPTH]:
            taken = taken_by_price.get(round(price, 2), 0.0)
            rows_html.append(
                "<tr><td>"
                + f"{price:.2f}"
                + "</td><td>"
                + money(size, currency)
                + "</td><td>"
                + (money(taken, currency) if taken else "—")
                + "</td></tr>"
            )
        summary = "No ladder published for this side right now."
        if best is not None and fill.get("matched", 0) <= 0:
            summary = "No size available on this side."
        elif avg is not None and not fill.get("complete"):
            summary = (
                "Only "
                + money(fill["matched"], currency)
                + " of "
                + money(stake, currency)
                + " could fill. The rest would sit unmatched."
            )
        elif avg is not None and abs(avg - best) < 0.00005:
            summary = "The whole stake fills at the headline price."
        elif avg is not None:
            summary = (
                f"The average is {avg:.3f}, not the {best:.2f} on the card."
            )
        cards.append(
            "<article><h2>"
            + esc(sel.get("selection_name"))
            + "</h2><p>"
            + esc(summary)
            + "</p><p>Best "
            + esc(side)
            + " "
            + (f"{best:.2f}" if best is not None else "—")
            + "</p><table><tr><th>Price</th><th>Waiting</th><th>This stake takes</th></tr>"
            + "".join(rows_html)
            + "</table></article>"
        )
    body = "".join(cards) if cards else ("<p>" + esc(state.get("notice") or "") + "</p>")
    as_of = ""
    if state.get("as_of"):
        as_of = datetime.fromtimestamp(state["as_of"], LONDON).strftime("%a %d %b, %H:%M")
    flag = ""
    if market.get("in_play"):
        flag = " · In play"
    return (
        "<!doctype html><meta charset='utf-8'><title>Fill checker</title>"
        "<meta http-equiv='refresh' content='30'>"
        "<h1>"
        + esc(state.get("event") or "Fill checker")
        + "</h1>"
        "<p>"
        + esc(market.get("market_name") or "")
        + esc(flag)
        + " · "
        + esc(currency)
        + " · Snapshot "
        + esc(as_of)
        + " UK. Credits used: "
        + str(state.get("credits") or 0)
        + ". This refresh did not call the API.</p>"
        "<form><label>Stake <input name='stake' value='"
        + esc(int(stake) if float(stake).is_integer() else stake)
        + "'></label> "
        "<label>Side <select name='side'>"
        "<option value='back'"
        + (" selected" if side == "back" else "")
        + ">Back</option>"
        "<option value='lay'"
        + (" selected" if side == "lay" else "")
        + ">Lay</option>"
        "</select></label> <button>Apply</button></form>"
        "<p>Back fills from the highest price down. Lay fills from the lowest price up. "
        "Depth is the best 3 prices. Educational only. Not a bet. 18+.</p>"
        + body
    )


def loop():
    while True:
        with lock:
            try:
                sample()
            except RuntimeError as exc:
                state["notice"] = str(exc)
                # A rejected key must not keep spending a credit every minute.
                if "401" in str(exc):
                    return
            except Exception as exc:
                state["notice"] = str(exc)
        time.sleep(SAMPLE_SECONDS)


@app.route("/")
def home():
    raw = (request.args.get("stake") or "").strip()
    try:
        stake = float(raw) if raw else 100
    except ValueError:
        stake = 100
    if stake <= 0:
        stake = 100
    side = "lay" if (request.args.get("side") or "").strip().lower() == "lay" else "back"
    with lock:
        return page(stake, side)


if __name__ == "__main__":
    threading.Thread(target=loop, daemon=True).start()
    app.run(host="127.0.0.1", port=5057)
