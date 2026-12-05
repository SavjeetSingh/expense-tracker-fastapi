import pytest

from expense_tracker.display import rupees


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
