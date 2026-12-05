"""How money and categories are presented on the pages."""

from datetime import date


def rupees(paise: int) -> str:
    """Format paise with Indian digit grouping: 12345678 -> ₹1,23,456.78."""
    whole, fraction = divmod(paise, 100)
    digits = str(whole)
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"₹{','.join([*groups, tail])}.{fraction:02d}"


def short_rupees(paise: int) -> str:
    """A compact amount for small charts: ₹950, ₹15.2K, ₹1.5L, ₹2.3Cr."""
    value = paise / 100
    if round(value) < 1_000:
        return f"₹{value:.0f}"
    # Move up a unit only when this one would round to its limit: ₹99,999 is ₹1L, not ₹100K.
    for size, suffix in [(1_000, "K"), (100_000, "L")]:
        if round(value / size, 1) < 100:
            return f"₹{value / size:.1f}".removesuffix(".0") + suffix
    return f"₹{value / 10_000_000:.1f}".removesuffix(".0") + "Cr"


def category_tones(categories) -> dict[int, str]:
    """Give each category a colour that stays the same as new ones are added."""
    ids = sorted(category.id for category in categories)
    return {category_id: f"c{index % 6}" for index, category_id in enumerate(ids)}


def ring_segments(categories: list[dict], total: int) -> list[dict]:
    """Add each category's share, and where its arc starts, on a ring of length 100."""
    start = 0.0
    segments = []
    for item in categories:
        share = item["paise"] * 100 / total
        segments.append({**item, "share": round(share, 2), "start": round(start, 2)})
        start += share
    return segments


def recent_months(months: dict, today: date, count: int = 6) -> list[dict]:
    """Totals for the last `count` months, oldest first, including empty ones."""
    trend = []
    for back in range(count - 1, -1, -1):
        year, month = divmod(today.year * 12 + today.month - 1 - back, 12)
        first = date(year, month + 1, 1)
        total = months.get(first.strftime("%Y-%m"), {}).get("total", 0)
        trend.append({"short": first.strftime("%b"), "label": first.strftime("%B"), "total": total})
    highest = max(item["total"] for item in trend) or 1
    for item in trend:
        item["height"] = round(item["total"] * 100 / highest, 2)
    return trend
