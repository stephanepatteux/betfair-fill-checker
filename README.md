# Betfair Fill Checker

[![CI](https://github.com/stephanepatteux/betfair-fill-checker/actions/workflows/ci.yml/badge.svg)](https://github.com/stephanepatteux/betfair-fill-checker/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)

A small Python page that reads a Betfair order book and shows the size behind each price, then the average your stake would actually get.

This is the open-source version of the board hosted at **[botblog.co.uk/betfair-fill-checker](https://botblog.co.uk/betfair-fill-checker/)**. The step-by-step write-up is **[how to build this board](https://botblog.co.uk/odds-api-fill-checker/)**.

It does not place, cancel or recommend a bet. A fill estimate is arithmetic on one snapshot. Size can disappear before an order reaches the exchange. This is not an official Betfair feed. 18+.

![Hosted Betfair fill checker showing a live Match Odds book, the stake box, and the average price beside the size waiting](docs/images/hosted-board.png)

## Quick start

You need an [Odds API](https://odds-api.net/) key. Readers get **15% off all plans** through this link (no coupon code):

**[Get Odds API — 15% off](https://odds-api.net/r/partner-6ad984b225729f7ebd8f)**

```bash
git clone https://github.com/stephanepatteux/betfair-fill-checker.git
cd betfair-fill-checker
python -m venv .venv
```

Windows:

```powershell
.venv\Scripts\activate
python -m pip install -r requirements.txt
copy .env.example .env
```

Mac or Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Put your key in `.env` with no spaces around the equals sign:

```text
ODDS_API_KEY=paste_your_real_key_here
```

Check the key (two credits):

```bash
python list_events.py
```

Then run the board:

```bash
python app.py
```

Open http://127.0.0.1:5057/. The stake box starts at 100. Changing it does **not** call the API. Leaving the script running does.

## Credits

Each request costs one credit. The first start spends up to three: two event lists and one order book. After that the script asks for that same book every 60 seconds (`SAMPLE_SECONDS = 60` in `app.py`). Left on all month, that is about 43,000 credits, close to the 50,000 on the Starter plan this site's key matches. Run it while you are at the computer, or change `60` to `120`. Do not set it below 60 while you are learning. If the event list is empty, the script stops calling. A rejected key stops it too.

The key this site uses matches Starter: 50,000 credits a month and 60 requests a minute. In-play markets are switched on for that key. They are not included on every plan. A 401 means the key is wrong, and the script stops so it does not keep spending credits. A 403 means that plan cannot make the call.

## What the page calculates

**Back** fills from the highest price down. **Lay** fills from the lowest price up. The script reads the best three prices on the chosen side (`depth=3`), which is the same depth the hosted board requests. A large stake can look better here than on the full ladder, because anything past those three prices is not in the snapshot.

`price_view=standard` asks for real resting orders. Virtual prices include cross-matched prices and need separate approval, so this project does not use them.

The currency on the card is the currency the book was published in. It is not converted.

## Affiliate disclosure

The Odds API button is an affiliate link. Readers get 15% off all plans. BotBlog may earn a commission if you subscribe. There is no coupon code. The how-to steps are independent. [Full disclosure](https://botblog.co.uk/affiliate-disclaimer/).

## Disclaimer

Educational only. Not financial or betting advice. Not an official Betfair feed. BotBlog has no Betfair data licence. The figures can differ from the Betfair website. 18+.
