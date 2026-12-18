"""Queue counts for the staff dashboard (contracts/api.md). Status filters and counts only."""

from datetime import datetime, time, timedelta

from django.db.models import Exists, OuterRef
from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from bills.models import BillPurchase
from deals.models import Deal, DealPayment
from deposits.models import Deposit
from financing.models import FinancingApplication, ReferralCommission
from listings.models import Listing
from moving.models import MovePayment, MoveRequest
from rent.models import RentMonth, RentPayment, RentPayout
from scouting.models import LandlordRequest, ScoutVisit
from viewings.models import ViewingBooking

from ..permissions import IsStaff

REFUND = "refund"
SETTLED_OR_RUNNING = ["pending", "succeeded", "manual"]


def _open_failed_refunds(model, parent):
    """Failed refunds with no later refund for the same parent that is pending or done."""
    later = model.objects.filter(
        **{parent: OuterRef(parent)},
        direction=REFUND,
        status__in=SETTLED_OR_RUNNING,
        created_at__gt=OuterRef("created_at"),
    )
    return (
        model.objects.filter(direction=REFUND, status="failed")
        .annotate(resolved=Exists(later))
        .filter(resolved=False)
        .values(parent)
        .distinct()
        .count()
    )


def eat_day_bounds(day=None):
    day = day or timezone.localdate()
    tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, time.min), tz)
    return start, start + timedelta(days=1)


class DashboardView(APIView):
    permission_classes = [IsStaff]

    def get(self, request):
        today = timezone.localdate()
        start, end = eat_day_bounds(today)

        payouts_failed = {
            "deals": Deal.objects.filter(payout_status=Deal.PayoutStatus.FAILED).count(),
            "rent": RentPayout.objects.filter(status=RentPayout.Status.FAILED).count(),
            "moving": MoveRequest.objects.filter(payout_status=MoveRequest.PayoutStatus.FAILED).count(),
        }
        payouts_needs_details = {
            "deals": Deal.objects.filter(payout_status=Deal.PayoutStatus.NEEDS_DETAILS).count(),
            "rent": RentPayout.objects.filter(status=RentPayout.Status.NEEDS_DETAILS).count(),
        }
        refunds_failed = {
            "deposits": Deposit.objects.filter(status=Deposit.Status.REFUND_FAILED).count(),
            "deals": _open_failed_refunds(DealPayment, "deal"),
            "rent": _open_failed_refunds(RentPayment, "month"),
            "bills": BillPurchase.objects.filter(status=BillPurchase.Status.REFUND_FAILED).count(),
            "moving": _open_failed_refunds(MovePayment, "move"),
        }

        return Response({
            "listings_draft": Listing.objects.filter(status=Listing.Status.DRAFT).count(),
            "visits_submitted": ScoutVisit.objects.filter(status=ScoutVisit.Status.SUBMITTED).count(),
            "requests_new": LandlordRequest.objects.filter(status=LandlordRequest.Status.NEW).count(),
            "viewings_today": ViewingBooking.objects.filter(
                status=ViewingBooking.Status.CONFIRMED, starts_at__gte=start, starts_at__lt=end
            ).count(),
            "deals_requested": Deal.objects.filter(status=Deal.Status.REQUESTED).count(),
            "deals_awaiting_landlord": Deal.objects.filter(status=Deal.Status.PAID).count(),
            "payouts_failed": sum(payouts_failed.values()),
            "payouts_needs_details": sum(payouts_needs_details.values()),
            "refunds_failed": sum(refunds_failed.values()),
            "rent_overdue": RentMonth.objects.filter(
                status=RentMonth.Status.OPEN, due_date__lt=today
            ).count(),
            "moves_to_quote": MoveRequest.objects.filter(status=MoveRequest.Status.REQUESTED).count(),
            "financing_awaiting_decision": FinancingApplication.objects.filter(
                status=FinancingApplication.Status.SENT
            ).count(),
            "commissions_owed": ReferralCommission.objects.filter(
                status=ReferralCommission.Status.OWED
            ).count(),
            "by_app": {
                "payouts_failed": payouts_failed,
                "payouts_needs_details": payouts_needs_details,
                "refunds_failed": refunds_failed,
            },
        })
