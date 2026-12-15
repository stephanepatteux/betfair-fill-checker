"""Worked numbers for the fill arithmetic. These are not a live market.
"""

from __future__ import annotations

import pytest

from fill import describe_fill, walk_ladder

EXAMPLE_BACK = [
    {"price": 2.18, "size": 410.0},
    {"price": 2.16, "size": 655.0},
    {"price": 2.14, "size": 1180.0},
]

EXAMPLE_LAY = [
    {"price": 2.2, "size": 305.5},
    {"price": 2.22, "size": 540.0},
    {"price": 2.24, "size": 910.0},
]


def test_small_stake_fills_entirely_at_best_price():
    fill = walk_ladder(EXAMPLE_BACK, 100)
    assert fill["complete"] is True
    assert fill["matched"] == 100
    assert fill["average_price"] == pytest.approx(2.18)
    assert fill["worse_off_vs_best"] == pytest.approx(0.0)
    assert fill["best_level_coverage"] == pytest.approx(1.0)


def test_back_stake_spans_two_levels_and_averages_between_them():
    fill = walk_ladder(EXAMPLE_BACK, 500)
    assert fill["complete"] is True
    assert fill["matched"] == 500
    # 410 @ 2.18 + 90 @ 2.16
    assert fill["average_price"] == pytest.approx(2.1764, abs=1e-4)
    assert fill["price_delta"] == pytest.approx(-0.0036, abs=1e-4)
    # Lower average price on a back bet means less return: a negative edge.
    assert fill["worse_off_vs_best"] == pytest.approx(-1.80, abs=0.02)
    assert fill["levels"][0]["taken"] == pytest.approx(410.0)
    assert fill["levels"][1]["taken"] == pytest.approx(90.0)
    assert fill["levels"][2]["taken"] == pytest.approx(0.0)


def test_lay_stake_averages_upwards_and_is_worse_off():
    fill = walk_ladder(EXAMPLE_LAY, 500, side="lay")
    assert fill["side"] == "lay"
    assert fill["complete"] is True
    assert fill["matched"] == 500
    # 305.5 @ 2.2 + 194.5 @ 2.22
    assert fill["average_price"] == pytest.approx(2.2078, abs=1e-4)
    assert fill["price_delta"] == pytest.approx(0.0078, abs=1e-4)
    # Higher average lay price means more liability: still a negative edge.
    assert fill["worse_off_vs_best"] < 0


def test_insufficient_size_reports_unfilled_remainder():
    fill = walk_ladder(EXAMPLE_BACK, 3000)
    assert fill["complete"] is False
    assert fill["matched"] == pytest.approx(2245.0)
    assert fill["unfilled"] == pytest.approx(755.0)
    assert fill["available_size"] == pytest.approx(2245.0)


def test_three_levels_are_used_when_stake_requires_it():
    fill = walk_ladder(EXAMPLE_BACK, 2000)
    assert fill["complete"] is True
    assert fill["levels"][2]["taken"] > 0
    assert fill["average_price"] == pytest.approx(2.1548, abs=1e-4)


def test_input_order_does_not_matter():
    shuffled = [EXAMPLE_BACK[2], EXAMPLE_BACK[0], EXAMPLE_BACK[1]]
    assert walk_ladder(shuffled, 500)["average_price"] == pytest.approx(
        walk_ladder(EXAMPLE_BACK, 500)["average_price"]
    )


def test_invalid_levels_are_ignored_not_averaged_in():
    dirty = [
        {"price": 1.0, "size": 500.0},
        {"price": 0.0, "size": 500.0},
        {"price": "n/a", "size": 10.0},
        {"price": 2.5, "size": 0.0},
        {"price": 2.18, "size": 410.0},
    ]
    fill = walk_ladder(dirty, 100)
    assert fill["best_price"] == pytest.approx(2.18)
    assert fill["average_price"] == pytest.approx(2.18)


def test_empty_ladder_is_not_a_crash():
    fill = walk_ladder([], 500)
    assert fill["best_price"] is None
    assert fill["average_price"] is None
    assert fill["complete"] is False
    assert fill["matched"] == 0


def test_non_positive_stake_is_handled():
    fill = walk_ladder(EXAMPLE_BACK, 0)
    assert fill["stake"] == 0
    assert fill["matched"] == 0
    assert fill["complete"] is False


def test_describe_fill_reads_plainly():
    exact = walk_ladder(EXAMPLE_BACK, 100)
    assert "fills entirely" in describe_fill(exact)

    slipped = walk_ladder(EXAMPLE_BACK, 500)
    text = describe_fill(slipped)
    assert "2.18" in text and "worse than the headline" in text
    # The average must not round to the headline price, or the sentence reads
    # "averages 2.18, not the 2.18 on the card".
    assert "averages 2.176" in text

    short = walk_ladder(EXAMPLE_BACK, 3000)
    assert "Only £2,245" in describe_fill(short)

    empty = describe_fill(walk_ladder([], 100))
    assert "No ladder" in empty


def test_lay_description_uses_past_tense_correctly():
    text = describe_fill(walk_ladder(EXAMPLE_LAY, 3000, side="lay"), side="lay")
    assert "laid" in text
    assert "layed" not in text
