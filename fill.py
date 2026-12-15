"""Fill maths for the Betfair Fill Checker.

A quoted price is only useful if there is size behind it. This module walks a
back or lay ladder and answers the trader's real question: "if I ask for this
stake, what price would I actually average, and how much would go unfilled?"

The sign of "better" flips by side, which is the trap this module exists to
handle once:

  * Backing — you want the highest price, so a lower average price is worse.
  * Laying  — you want the lowest price, so a higher average price is worse.

Kept separate from the web app so the arithmetic can be tested without a
server, a key, or the network.
"""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def normalise_side(side: str | None) -> str:
    return "lay" if (side or "").strip().lower() == "lay" else "back"


def _clean_levels(levels: Iterable[Mapping[str, Any]]) -> list[dict[str, float]]:
    """Normalise ladder levels: usable prices only, in executable order.

    Betfair publishes both sides best-first (back descending price, lay
    ascending price). A malformed or re-ordered upstream response must not
    silently produce a nonsense average, so levels are sorted into the order
    you would actually take them and invalid odds are dropped.
    """
    cleaned: list[dict[str, float]] = []
    for level in levels or ():
        try:
            price = float(level.get("price"))
            size = float(level.get("size"))
        except (TypeError, ValueError):
            continue
        if price <= 1.0 or size <= 0:
            continue
        cleaned.append({"price": price, "size": size})
    return cleaned


def walk_ladder(
    levels: Iterable[Mapping[str, Any]],
    stake: float,
    side: str = "back",
) -> dict[str, Any]:
    """Fill `stake` against a ladder and return the realised average price.

    `levels` must already be in the order you would take them (best first).
    `side` only changes how the result is described — the fill itself is the
    same walk either way.
    """
    side = normalise_side(side)
    ladder = _clean_levels(levels)
    # Back: highest price first. Lay: lowest price first.
    ladder.sort(key=lambda lv: lv["price"], reverse=(side == "back"))

    try:
        wanted = float(stake)
    except (TypeError, ValueError):
        wanted = 0.0
    if wanted <= 0:
        wanted = 0.0

    best_price = ladder[0]["price"] if ladder else None
    available = sum(level["size"] for level in ladder)

    taken_total = 0.0
    notional = 0.0
    annotated: list[dict[str, float]] = []

    remaining = wanted
    for level in ladder:
        take = min(remaining, level["size"]) if remaining > 0 else 0.0
        remaining -= take
        taken_total += take
        notional += take * level["price"]
        annotated.append({**level, "taken": take})

    matched = round(taken_total, 2)
    vwap = round(notional / taken_total, 4) if taken_total > 0 else None
    unfilled = round(max(0.0, wanted - taken_total), 2)

    # Positive = better than the headline price, negative = worse off.
    edge: float | None = None
    if vwap is not None and best_price is not None:
        delta = vwap - best_price
        edge = round(matched * delta if side == "back" else -matched * delta, 2)

    at_best = annotated[0]["taken"] if annotated else 0.0
    best_coverage = round(at_best / wanted, 4) if wanted > 0 else 0.0

    return {
        "side": side,
        "stake": round(wanted, 2),
        "matched": matched,
        "unfilled": unfilled,
        # A zero request is not a completed fill; it is an empty one.
        "complete": wanted > 0 and unfilled <= 0.0,
        "best_price": best_price,
        "average_price": vwap,
        "price_delta": (
            round(vwap - best_price, 4)
            if vwap is not None and best_price is not None
            else None
        ),
        "worse_off_vs_best": edge,
        "available_size": round(available, 2),
        "best_level_coverage": best_coverage,
        "levels": [
            {
                "price": level["price"],
                "size": level["size"],
                "taken": round(level["taken"], 2),
                "remaining": round(level["size"] - level["taken"], 2),
            }
            for level in annotated
        ],
    }


def _money(value: Any) -> str:
    """Format a £ amount: whole pounds stay whole, part-pounds keep their pence.

    Rounding £31.57 to "£32" on a board that reports an average price to four
    decimals reads as sloppiness, and it overstates how much was actually
    matched — the one number a reader is here to find out.
    """
    try:
        v = float(value)
    except (TypeError, ValueError):
        return "£0"
    if abs(v - round(v)) < 0.005:
        return f"£{round(v):,.0f}"
    return f"£{v:,.2f}"


def describe_fill(fill: Mapping[str, Any], side: str = "back") -> str:
    """One plain-English sentence for the board. Arithmetic, never advice."""
    side = normalise_side(side)
    past = "laid" if side == "lay" else "backed"
    best = fill.get("best_price")
    avg = fill.get("average_price")
    stake = fill.get("stake") or 0.0
    matched = fill.get("matched") or 0.0

    if best is None:
        return "No ladder published for this side right now."

    if matched <= 0:
        return f"No size available to {side} at any published price."

    if avg is None:
        return f"Nothing available to {side}."

    if not fill.get("complete"):
        return (
            f"Only {_money(matched)} of {_money(stake)} could be {past} at the "
            f"published prices. The rest would sit unmatched."
        )

    if abs(avg - best) < 0.00005:
        return f"{_money(stake)} fills entirely at {best:.2f}. The quote holds at size."

    worse = fill.get("worse_off_vs_best")
    effect = (
        f"£{abs(worse):,.2f} {'worse' if (worse or 0) < 0 else 'better'} "
        "than the headline"
    )
    return (
        f"{_money(stake)} averages {avg:.3f}, not the {best:.2f} on the card — {effect}."
    )
