import os

import requests
from dotenv import load_dotenv

load_dotenv()
KEY = os.environ["ODDS_API_KEY"].strip()
BASE = "https://api.odds-api.net/v1"
HEADERS = {
    "X-API-Key": KEY,
    "Accept": "application/json",
    "User-Agent": "FillCheckerTutorial/1.0",
}


def titles(payload):
    rows = payload.get("items") or payload.get("events") or []
    return rows if isinstance(rows, list) else []


general = requests.get(
    BASE + "/events",
    params={"bookmakers": "betfair", "limit": 6},
    headers=HEADERS,
    timeout=30,
)
print("Event list:", general.status_code)
general.raise_for_status()
for item in titles(general.json()):
    name = item.get("name") or item.get("title") or item.get("event_id") or item.get("id")
    print("-", name)

live = requests.get(
    BASE + "/events",
    params={"bookmakers": "betfair", "limit": 4, "event_states": "in_play"},
    headers=HEADERS,
    timeout=30,
)
print("In-play list:", live.status_code)
if live.status_code == 200:
    for item in titles(live.json()):
        name = item.get("name") or item.get("title") or item.get("event_id")
        print("*", name)
else:
    print("No in-play list. The ordinary list above is still usable.")
    print(live.text[:200])
