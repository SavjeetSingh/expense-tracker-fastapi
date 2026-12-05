from datetime import date

import pytest

from expense_tracker.display import recent_months, ring_segments, rupees, short_rupees


@pytest.mark.parametrize(
    ("paise", "text"),
    [
        (0, "₹0.00"),
        (5, "₹0.05"),
        (99900, "₹999.00"),
        (100000, "₹1,000.00"),
        (12345678, "₹1,23,456.78"),
        (10_000_000_000, "₹10,00,00,000.00"),
    ],
)
def test_rupees_uses_indian_grouping(paise, text):
    assert rupees(paise) == text


def test_ring_segments_fill_the_ring_in_order():
    items = [{"paise": 750}, {"paise": 250}]
    segments = ring_segments(items, 1000)
    assert [(s["share"], s["start"]) for s in segments] == [(75.0, 0.0), (25.0, 75.0)]
    assert ring_segments([], 0) == []


def test_recent_months_crosses_a_year_and_keeps_empty_months():
    months = {"2025-12": {"total": 500}, "2026-02": {"total": 1000}}
    trend = recent_months(months, date(2026, 2, 15), count=3)
    assert [(m["short"], m["total"], m["height"]) for m in trend] == [
        ("Dec", 500, 50.0),
        ("Jan", 0, 0.0),
        ("Feb", 1000, 100.0),
    ]


@pytest.mark.parametrize(
    ("paise", "text"),
    [
        (0, "₹0"),
        (95000, "₹950"),
        (1520000, "₹15.2K"),
        (96000, "₹960"),
        (9600000, "₹96K"),
        (9999900, "₹1L"),
        (960000000, "₹96L"),
        (999999900, "₹1Cr"),
        (15000000, "₹1.5L"),
        (2_300_000_000, "₹2.3Cr"),
    ],
)
def test_short_rupees(paise, text):
    assert short_rupees(paise) == text
