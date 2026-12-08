"""Monthly schedule and fee maths (research R7, R9). Integer arithmetic only."""
import calendar
from datetime import date


def add_months(d: date, n: int, anchor_day: int | None = None) -> date:
    """``d`` moved ``n`` months, on ``anchor_day`` (default ``d.day``) clamped to the month's end.

    Clamping always starts from the anchor, so 31 Jan -> 28/29 Feb -> 31 Mar, not 28 Mar.
    """
    anchor = anchor_day or d.day
    index = d.year * 12 + (d.month - 1) + n
    year, month = divmod(index, 12)
    month += 1
    return date(year, month, min(anchor, calendar.monthrange(year, month)[1]))


def default_first_due(deal) -> date:
    """Move-in date plus the advance months already paid at deal closing."""
    move_in = deal.move_in_date
    return add_months(move_in, deal.advance_months or 0, move_in.day)


def due_date(first_due: date, index: int) -> date:
    return add_months(first_due, index, first_due.day)


def split_fee(amount_tsh: int, percent: int) -> tuple[int, int]:
    """(fee, landlord share): the fee is rounded half up and the two always add up to the amount."""
    fee = (amount_tsh * percent + 50) // 100
    return fee, amount_tsh - fee
