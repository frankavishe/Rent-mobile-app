"""Listeners for the deals signals (research R7); connected in ``FinancingConfig.ready``."""
from django.dispatch import receiver

from deals.signals import deal_ended, deal_paid

from . import services


@receiver(deal_paid, dispatch_uid="financing.deal_paid")
def handle_deal_paid(sender, deal, payment, **kwargs):
    services.on_deal_paid(deal, payment)


@receiver(deal_ended, dispatch_uid="financing.deal_ended")
def handle_deal_ended(sender, deal, status, **kwargs):
    services.on_deal_ended(deal, status)
