"""Demo data for local development: neighborhoods, landlords, listings with placeholder photos, scouting data
(Phase 2), viewing windows (Phase 3), deposits (Phase 4), deals (Phase 5), a gate sign and rent management (Phase 6)
and the Phase 7 add-ons (settings, partner movers, Demo Lender, a saved LUKU meter, a second offered deal)."""
import random
from datetime import datetime, time, timedelta
from io import BytesIO

from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from accounts.models import User
from deals.models import DealSettings
from deposits.models import Deposit, DepositSettings, PaymentAttempt, RentCredit
from listings.models import Landlord, Listing, ListingMedia, Neighborhood
from scouting.models import LandlordRequest, ScoutSettings
from viewings.models import ViewingBooking, ViewingSettings, VisitingWindow

SEED_TAG = "seed_demo"
SEED_TENANT_PHONE = "+255700000097"
SEED_STAFF_PHONE = "+255700000099"
# Phase 8: the staff web sign-in account (phone + OTP, no password).
SEED_STAFF_WEB_PHONE = "+255711000001"
SEED_SCOUT_PHONE = "+255711000002"
# Own number so demo requests never use up a real user's daily request limit.
SEED_REQUESTER_PHONE = "+255700000098"

NEIGHBORHOODS = [
    # name, slug, ward, district, lng, lat, landmarks
    ("Sinza Kijiweni", "sinza-kijiweni", "Sinza", "Ubungo", 39.2196, -6.7728,
     ["Near Kijiweni bus stop", "Behind Sinza Kijiweni market", "5 mins from Shekilango Rd"]),
    ("Sinza Mori", "sinza-mori", "Sinza", "Ubungo", 39.2249, -6.7765,
     ["3 mins from Shekilango Rd", "Near Mori primary school", "Opposite Sinza Mori church"]),
    ("Sinza Palestina", "sinza-palestina", "Sinza", "Ubungo", 39.2293, -6.7812,
     ["Near Palestina hospital", "Off Sam Nujoma Rd", "Behind Palestina mosque"]),
    ("Kinondoni Studio", "kinondoni-studio", "Kinondoni", "Kinondoni", 39.2600, -6.7790,
     ["Near Studio bus stop", "Off Kawawa Rd", "Behind Studio petrol station"]),
    ("Kinondoni Biafra", "kinondoni-biafra", "Kinondoni", "Kinondoni", 39.2655, -6.7868,
     ["Near Biafra grounds", "Off Kinondoni Rd", "Behind Biafra market"]),
]

LANDLORDS = [
    ("Mzee Hamisi Omari", "+255754100001", "Bi Rehema", "+255715100001"),
    ("Mama Neema Mushi", "+255754100002", "", ""),
    ("Bwana Joseph Mrema", "+255754100003", "Ally", "+255715100003"),
    ("Bi Zuhura Said", "+255754100004", "", ""),
]

TYPES = [
    (Listing.ListingType.SINGLE_ROOM, "Single room", (60_000, 120_000)),
    (Listing.ListingType.MASTER, "Master room", (120_000, 250_000)),
    (Listing.ListingType.SELF_CONTAINED, "Self-contained", (200_000, 450_000)),
    (Listing.ListingType.HOUSE, "Whole house", (450_000, 1_200_000)),
]

# Phase 7 add-ons.
SEED_LENDER = "Demo Lender"
SEED_METER = "01712345678"  # 11 digits; not 0000… (not found) and not …9999 (delivery fails first)
SEED_METER_NICKNAME = "Nyumbani"
MOVERS = [
    # name, phone (job sheets), sizes, M-Pesa wallet (payouts)
    ("Demo Kirikuu Movers", "+255765100001", ["kirikuu"], "+255765100001"),
    ("Demo Canter Movers", "+255765100002", ["kirikuu", "canter"], "+255765100002"),
]

# Viewing windows of every verified demo listing, Monday–Saturday (Dar es Salaam time).
VIEWING_WINDOWS = [(time(9), time(12)), (time(15), time(18))]

REQUESTS = [
    # lng, lat, listing type, note, assign to the demo scout
    (39.2190, -6.7722, Listing.ListingType.SINGLE_ROOM, "Vyumba viwili vipya, karibu na stendi.", True),
    (39.2300, -6.7818, Listing.ListingType.SELF_CONTAINED, "Self-contained with parking.", False),
    (39.2607, -6.7795, Listing.ListingType.HOUSE, "", False),
]

COLORS = [(11, 122, 85), (196, 120, 60), (60, 110, 180), (150, 80, 140), (200, 170, 60)]


def placeholder_photo(label: str, color) -> ContentFile:
    img = Image.new("RGB", (960, 720), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, 920, 680], outline=(255, 255, 255), width=6)
    draw.text((80, 330), label, fill=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return ContentFile(buf.getvalue())


class Command(BaseCommand):
    help = "Create demo neighborhoods, listings (20 verified, 3 draft, 1 rented), a demo scout and 3 landlord requests."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete earlier demo data first.")
        parser.add_argument("--seed", type=int, default=7, help="Random seed (default 7).")

    @transaction.atomic
    def handle(self, *args, reset=False, seed=7, **options):
        rng = random.Random(seed)
        # Created even when the rest of the demo data already exists, and never deleted by --reset.
        self.seed_staff_web_user()
        demo_landlords = Landlord.objects.filter(notes=SEED_TAG)
        # Requests that already have a scout visit own a listing (PROTECT); they were made by hand, so keep them.
        demo_requests = LandlordRequest.objects.filter(
            requester__phone=SEED_REQUESTER_PHONE, visit__isnull=True
        )
        if demo_landlords.exists() or demo_requests.exists():
            if not reset:
                self.stdout.write(self.style.WARNING("Demo data already exists. Use --reset to recreate it."))
                return
            demo_requests.delete()
            # Deposits protect their bookings, so money rows go first (Phase 4).
            on_demo = {"listing__landlord__in": demo_landlords}
            # Phase 5: deals protect bookings and listings; payments, leases and payouts cascade.
            from deals.models import Deal

            # Phase 6: rent management and gate signs protect deals and listings.
            from rent.models import ManagedTenancy, RentPayment, RentPayoutAttempt
            from signs.models import GateSign, SignScan

            on_tenancy = {"deal__listing__landlord__in": demo_landlords}
            RentPayoutAttempt.objects.filter(payout__month__tenancy__deal__listing__landlord__in=demo_landlords).delete()
            RentPayment.objects.filter(month__tenancy__deal__listing__landlord__in=demo_landlords, refund_of__isnull=False).delete()
            RentPayment.objects.filter(month__tenancy__deal__listing__landlord__in=demo_landlords).delete()
            ManagedTenancy.objects.filter(**on_tenancy).delete()  # months and payouts cascade
            SignScan.objects.filter(sign__listing__landlord__in=demo_landlords).delete()
            GateSign.objects.filter(listing__landlord__in=demo_landlords).delete()

            # Phase 7: financing applications and their commissions protect deals.
            from financing.models import FinancingApplication, ReferralCommission

            ReferralCommission.objects.filter(application__deal__listing__landlord__in=demo_landlords).delete()
            FinancingApplication.objects.filter(deal__listing__landlord__in=demo_landlords).delete()

            RentCredit.objects.filter(**on_demo).update(deal=None, used_at=None)
            Deal.objects.filter(**on_demo).delete()
            RentCredit.objects.filter(**on_demo).delete()
            PaymentAttempt.objects.filter(deposit__listing__landlord__in=demo_landlords).delete()
            Deposit.objects.filter(**on_demo).delete()
            ViewingBooking.objects.filter(**on_demo).delete()
            Listing.objects.filter(landlord__in=demo_landlords).delete()
            demo_landlords.delete()

        # Stamped as verifier on demo listings; has no usable password, so it cannot log in.
        staff = User.objects.filter(phone=SEED_STAFF_PHONE).first() or User.objects.create_user(
            SEED_STAFF_PHONE, full_name="Demo Verifier", role=User.Role.STAFF
        )

        hoods = []
        for name, slug, ward, district, lng, lat, landmarks in NEIGHBORHOODS:
            hood, _ = Neighborhood.objects.update_or_create(
                slug=slug,
                defaults={"name": name, "ward": ward, "district": district, "center": Point(lng, lat)},
            )
            hoods.append((hood, lng, lat, landmarks))

        landlords = [
            Landlord.objects.create(
                full_name=n, phone=p, caretaker_name=cn, caretaker_phone=cp, notes=SEED_TAG
            )
            for n, p, cn, cp in LANDLORDS
        ]
        # Viewing alerts (Phase 3): one caretaker on WhatsApp, one landlord who reads English.
        landlords[0].caretaker_channel = Landlord.Channel.WHATSAPP
        landlords[0].save(update_fields=["caretaker_channel"])
        landlords[1].language = Landlord.Language.ENGLISH
        landlords[1].save(update_fields=["language"])

        plan = [Listing.Status.VERIFIED] * 20 + [Listing.Status.DRAFT] * 3 + [Listing.Status.RENTED]
        amenities = [a for a, _ in Listing.Amenity.choices]
        for i, status in enumerate(plan):
            hood, lng, lat, landmarks = hoods[i % len(hoods)]
            listing_type, label, (low, high) = TYPES[rng.randrange(len(TYPES))]
            rent = rng.randrange(low, high + 1, 5_000)
            listing = Listing.objects.create(
                title=f"{label}, {hood.name}",
                description=f"Clean {label.lower()} in {hood.name}. Demo listing #{i + 1}.",
                listing_type=listing_type,
                rent_tsh=rent,
                advance_months=rng.choice([3, 6, 6, 6, 12]),
                neighborhood=hood,
                landlord=landlords[i % len(landlords)],
                location=Point(lng + rng.uniform(-0.004, 0.004), lat + rng.uniform(-0.004, 0.004)),
                landmark=rng.choice(landmarks),
                amenities=rng.sample(amenities, rng.randint(2, 5)),
                luku_meter=rng.choice([c for c, _ in Listing.LukuMeter.choices]),
                water_source=rng.choice(
                    [Listing.WaterSource.PIPED_INSIDE] * 3
                    + [Listing.WaterSource.SHARED_TAP, Listing.WaterSource.NONE]
                ),
                water_tank=rng.random() < 0.4,
            )
            for order in range(rng.randint(1, 3)):
                media = ListingMedia(listing=listing, kind=ListingMedia.Kind.PHOTO, order=order)
                media.file.save(
                    f"demo_{listing.id}_{order}.jpg",
                    placeholder_photo(f"{listing.title} - photo {order + 1}", rng.choice(COLORS)),
                    save=False,
                )
                media.save()
            if status == Listing.Status.VERIFIED:
                listing.mark_verified(staff)
                VisitingWindow.objects.bulk_create([
                    VisitingWindow(listing=listing, weekday=day, start_time=start, end_time=end)
                    for day in range(6)  # Monday–Saturday
                    for start, end in VIEWING_WINDOWS
                ])
            elif status == Listing.Status.RENTED:
                listing.mark_verified(staff)
                listing.mark_rented()

        ViewingSettings.current()
        assigned = self.seed_scouting()
        self.seed_deposits(staff)
        self.seed_deals(staff)
        sign = self.seed_signs(staff)
        self.seed_rent(staff)
        movers = self.seed_addons(staff)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(hoods)} neighborhoods, {len(landlords)} landlords, "
            f"{plan.count(Listing.Status.VERIFIED)} verified / {plan.count(Listing.Status.DRAFT)} draft / "
            f"{plan.count(Listing.Status.RENTED)} rented listings, "
            f"{len(REQUESTS)} landlord requests ({assigned} assigned to demo scout {SEED_SCOUT_PHONE}); "
            f"viewing windows Mon–Sat 09:00–12:00 and 15:00–18:00; "
            f"demo tenant {SEED_TENANT_PHONE} with a held and a credited deposit and an offered deal; "
            f"demo landlords get an M-Pesa payout account; "
            f"gate sign {sign.display_code} ({sign.link}); "
            f"a managed tenancy for {SEED_TENANT_PHONE} with one month 8 days overdue; "
            f"add-ons: bill and moving settings, {movers} partner movers, financing with {SEED_LENDER}, "
            f"a saved LUKU meter \"{SEED_METER_NICKNAME}\" and a second offered deal for financing."
        ))
        hours = DealSettings.current().offer_window_hours
        self.stdout.write(self.style.WARNING(
            f"The two offered deals expire in {hours} h: run the financing walk-through before then or reseed."
        ))

    def seed_staff_web_user(self):
        user = User.objects.filter(phone=SEED_STAFF_WEB_PHONE).first()
        if user is None:
            user = User.objects.create_user(
                SEED_STAFF_WEB_PHONE, full_name="Demo Staff", role=User.Role.STAFF, is_staff=True
            )
        else:
            user.full_name = user.full_name or "Demo Staff"
            user.role, user.is_staff, user.is_active = User.Role.STAFF, True, True
            user.save(update_fields=["full_name", "role", "is_staff", "is_active"])
        self.stdout.write(f"Staff web sign-in: {SEED_STAFF_WEB_PHONE} (code in the api logs).")
        return user

    def seed_scouting(self) -> int:
        """Demo scout, demo requester, the payout settings row and landlord requests. Returns the assigned count."""
        scout = User.objects.filter(phone=SEED_SCOUT_PHONE).first() or User.objects.create_user(
            SEED_SCOUT_PHONE, full_name="Demo Scout", role=User.Role.SCOUT
        )
        if scout.role != User.Role.SCOUT:
            scout.role = User.Role.SCOUT
            scout.save(update_fields=["role"])
        requester = User.objects.filter(phone=SEED_REQUESTER_PHONE).first() or User.objects.create_user(
            SEED_REQUESTER_PHONE, full_name="Demo Landlord"
        )
        ScoutSettings.current()

        now = timezone.now()
        assigned = 0
        for lng, lat, listing_type, note, assign in REQUESTS:
            LandlordRequest.objects.create(
                requester=requester,
                contact_phone=requester.phone,
                pin=Point(lng, lat, srid=4326),
                listing_type=listing_type,
                note=note,
                status=LandlordRequest.Status.ASSIGNED if assign else LandlordRequest.Status.NEW,
                assigned_scout=scout if assign else None,
                assigned_at=now if assign else None,
            )
            assigned += assign
        return assigned

    def seed_deposits(self, staff) -> None:
        """Phase 4: a demo tenant with an upcoming paid viewing (held) and a past one credited to rent."""
        tenant = User.objects.filter(phone=SEED_TENANT_PHONE).first() or User.objects.create_user(
            SEED_TENANT_PHONE, full_name="Demo Tenant"
        )
        amount = DepositSettings.current().amount_tsh
        first, second = Listing.verified.filter(landlord__notes=SEED_TAG).order_by("id")[:2]
        today = timezone.localdate()
        upcoming_day = today + timedelta(days=1)
        while upcoming_day.weekday() == 6:  # no windows on Sunday
            upcoming_day += timedelta(days=1)
        tz = timezone.get_current_timezone()
        now = timezone.now()
        slot = ViewingSettings.current().slot_minutes
        for listing, day, booking_status, deposit_status in [
            (first, upcoming_day, ViewingBooking.Status.CONFIRMED, Deposit.Status.HELD),
            (second, today - timedelta(days=3), ViewingBooking.Status.ATTENDED, Deposit.Status.CREDITED),
        ]:
            start = datetime.combine(day, time(10), tzinfo=tz)
            booking = ViewingBooking.objects.create(
                tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=slot),
                status=booking_status,
            )
            settled = deposit_status == Deposit.Status.CREDITED
            deposit = Deposit.objects.create(
                booking=booking, tenant=tenant, listing=listing, amount_tsh=amount, provider="mpesa",
                payer_phone="+255754123456", status=deposit_status, held_at=now,
                settled_at=now if settled else None, settled_by=staff if settled else None,
            )
            PaymentAttempt.objects.create(
                deposit=deposit, direction=PaymentAttempt.Direction.COLLECT, amount_tsh=amount,
                received_amount_tsh=amount, status=PaymentAttempt.Status.SUCCEEDED,
                provider_ref=f"DEMO-{booking.pk}", resolved_at=now,
            )
            if settled:
                RentCredit.objects.create(deposit=deposit, tenant=tenant, listing=listing, amount_tsh=amount)

    def seed_deals(self, staff) -> None:
        """Phase 5: payout accounts for demo landlords and an offered deal for the demo tenant."""
        from deals import services as deal_services
        from deals.models import LandlordPayoutAccount

        for landlord in Landlord.objects.filter(notes=SEED_TAG):
            LandlordPayoutAccount.objects.update_or_create(
                landlord=landlord,
                defaults={"kind": "wallet", "wallet_provider": "mpesa", "wallet_phone": landlord.phone},
            )
        credit = RentCredit.objects.filter(tenant__phone=SEED_TENANT_PHONE, listing__landlord__notes=SEED_TAG).first()
        if credit is None:
            return
        booking = credit.deposit.booking
        deal = deal_services.request_deal(booking.tenant, booking)
        deal_services.issue_offer(
            deal, staff, move_in_date=timezone.localdate() + timedelta(days=14),
            advance_months=booking.listing.advance_months, rent_tsh=booking.listing.rent_tsh,
        )

    def seed_signs(self, staff):
        """Phase 6: an active gate sign on the newest demo listing still for rent."""
        from signs import services as sign_services

        listing = Listing.verified.filter(landlord__notes=SEED_TAG).order_by("-id").first()
        return sign_services.create_sign(listing, staff)

    def seed_rent(self, staff) -> None:
        """Phase 6: a closed demo deal under rent management, its oldest month 8 days overdue."""
        from deals.models import Deal, Lease
        from rent import services as rent_services
        from rent.models import ManagedTenancy
        from rent.schedule import add_months

        tenant = User.objects.get(phone=SEED_TENANT_PHONE)
        used = Deal.objects.values_list("listing_id", flat=True)
        listing = (
            Listing.verified.filter(landlord__notes=SEED_TAG).exclude(pk__in=used)
            .exclude(signs__status="active").order_by("id")[2:3].first()
        )
        today = timezone.localdate()
        now = timezone.now()
        tz = timezone.get_current_timezone()
        start = datetime.combine(today - timedelta(days=60), time(10), tzinfo=tz)
        booking = ViewingBooking.objects.create(
            tenant=tenant, listing=listing, starts_at=start, ends_at=start + timedelta(minutes=30),
            status=ViewingBooking.Status.ATTENDED,
        )
        from deals import services as deal_services

        deal = deal_services.request_deal(tenant, booking)
        overdue_due = today - timedelta(days=8)
        advance = 3
        deal_services.issue_offer(
            deal, staff, move_in_date=add_months(overdue_due, -advance), advance_months=advance,
            rent_tsh=listing.rent_tsh,
        )
        # Shortcut for demo data: signed by both parties, paid and closed (no payment rows).
        Deal.objects.filter(pk=deal.pk).update(
            status=Deal.Status.CLOSED, paid_at=now, signed_at=now, closed_at=now,
            payout_status=Deal.PayoutStatus.PAID_OUT,
        )
        Lease.objects.filter(deal=deal).update(status=Lease.Status.SIGNED, locked_at=now)
        listing.mark_rented()
        tenancy = ManagedTenancy.objects.create(
            deal=deal, status=ManagedTenancy.Status.ACTIVE, fee_percent=5, rent_tsh=listing.rent_tsh,
            first_due_date=overdue_due, started_by=staff, confirmed_by=staff, confirmed_at=now, code_sent_at=now,
        )
        rent_services._build_months(tenancy, now)

    def seed_addons(self, staff) -> int:
        """Phase 7: add-on settings, partner movers, Demo Lender, a saved meter and a second offered deal.

        Returns the number of active demo movers. Upserts, so reruns never duplicate."""
        from bills.models import BillSettings, Kind, SavedAccount
        from deals import services as deal_services
        from deals.models import Deal
        from financing.models import FinancingSettings
        from moving.models import MoverPartner, MovingSettings

        BillSettings.current()
        MovingSettings.current()
        financing = FinancingSettings.current()
        financing.active = True
        financing.lender_name = SEED_LENDER
        financing.save()

        for name, phone, sizes, wallet in MOVERS:
            MoverPartner.objects.update_or_create(
                phone=phone,
                defaults={"name": name, "sizes": sizes, "wallet_provider": "mpesa", "wallet_phone": wallet,
                          "active": True},
            )

        tenant = User.objects.get(phone=SEED_TENANT_PHONE)
        SavedAccount.objects.update_or_create(
            user=tenant, kind=Kind.LUKU, number=SEED_METER,
            defaults={"nickname": SEED_METER_NICKNAME, "customer_name": f"DEMO CUSTOMER {SEED_METER[-4:]}"},
        )

        # A second offered deal, so quickstart §6.5 (cancel a lender-funded deal) and §6.6 (pay by
        # wallet, the application is withdrawn) each have their own deal.
        used = set(Deal.objects.values_list("listing_id", flat=True)) | set(
            ViewingBooking.objects.filter(tenant=tenant).values_list("listing_id", flat=True)
        )
        listing = (
            Listing.verified.filter(landlord__notes=SEED_TAG).exclude(pk__in=used)
            .exclude(signs__status="active").order_by("id").first()
        )
        tz = timezone.get_current_timezone()
        start = datetime.combine(timezone.localdate() - timedelta(days=3), time(10), tzinfo=tz)
        booking = ViewingBooking.objects.create(
            tenant=tenant, listing=listing, starts_at=start,
            ends_at=start + timedelta(minutes=ViewingSettings.current().slot_minutes),
            status=ViewingBooking.Status.ATTENDED,
        )
        deal = deal_services.request_deal(tenant, booking)
        deal_services.issue_offer(
            deal, staff, move_in_date=timezone.localdate() + timedelta(days=21),
            advance_months=listing.advance_months, rent_tsh=listing.rent_tsh,
        )
        return MoverPartner.objects.filter(phone__in=[m[1] for m in MOVERS], active=True).count()
