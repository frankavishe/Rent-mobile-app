"""Deal signals (Phase 7, research R7). Add-ons listen here so ``deals`` never imports them.

Both are sent on commit:
- ``deal_paid(deal, payment)``: the deal became paid; ``payment`` is the succeeded collect
  (``None`` when the total was zero).
- ``deal_ended(deal, status)``: the deal expired (offer window) or was cancelled.
"""
from django.dispatch import Signal

deal_paid = Signal()
deal_ended = Signal()
