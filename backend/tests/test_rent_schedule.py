"""Schedule and fee maths (research R7/R9, spec FR-013/FR-014)."""
from datetime import date
from types import SimpleNamespace

import pytest

from rent.schedule import add_months, default_first_due, due_date, split_fee


def test_month_end_clamps_from_the_anchor():
    first = date(2027, 1, 31)
    assert [due_date(first, i) for i in range(4)] == [
        date(2027, 1, 31), date(2027, 2, 28), date(2027, 3, 31), date(2027, 4, 30),
    ]


def test_leap_february():
    assert due_date(date(2028, 1, 31), 1) == date(2028, 2, 29)


def test_crosses_the_year():
    assert add_months(date(2026, 11, 30), 3) == date(2027, 2, 28)
    assert add_months(date(2026, 12, 15), 1) == date(2027, 1, 15)


def test_default_first_due_is_move_in_plus_advance_months():
    deal = SimpleNamespace(move_in_date=date(2027, 6, 15), advance_months=6)
    assert default_first_due(deal) == date(2027, 12, 15)
    deal = SimpleNamespace(move_in_date=date(2027, 8, 31), advance_months=6)
    assert default_first_due(deal) == date(2028, 2, 29)


def test_split_fee_examples():
    assert split_fee(250_000, 5) == (12_500, 237_500)
    assert split_fee(10_010, 5) == (501, 9_509)  # 500.5 rounds half up
    assert split_fee(10_009, 5) == (500, 9_509)


@pytest.mark.parametrize("amount", [1, 9, 10, 19_999, 150_000, 333_333, 9_999_999])
@pytest.mark.parametrize("percent", [1, 5, 7, 20])
def test_fee_plus_landlord_share_is_the_amount(amount, percent):
    fee, landlord = split_fee(amount, percent)
    assert fee + landlord == amount
    assert fee >= 0 and landlord >= 0
    assert abs(fee * 100 - amount * percent) <= 50
