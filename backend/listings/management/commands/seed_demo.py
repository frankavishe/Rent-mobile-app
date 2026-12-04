"""Demo data for local development (T033, T057): neighborhoods, landlords, listings with placeholder photos,
and Phase 2 scouting data (a demo scout, landlord requests, the payout settings row), and Phase 3
viewing windows on every verified listing."""
import random
from datetime import time
from io import BytesIO

from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw

from accounts.models import User
from listings.models import Landlord, Listing, ListingMedia, Neighborhood
from scouting.models import LandlordRequest, ScoutSettings
from viewings.models import ViewingBooking, ViewingSettings, VisitingWindow

SEED_TAG = "seed_demo"
SEED_STAFF_PHONE = "+255700000099"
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
            ViewingBooking.objects.filter(listing__landlord__in=demo_landlords).delete()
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

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(hoods)} neighborhoods, {len(landlords)} landlords, "
            f"{plan.count(Listing.Status.VERIFIED)} verified / {plan.count(Listing.Status.DRAFT)} draft / "
            f"{plan.count(Listing.Status.RENTED)} rented listings, "
            f"{len(REQUESTS)} landlord requests ({assigned} assigned to demo scout {SEED_SCOUT_PHONE}); "
            f"viewing windows Mon–Sat 09:00–12:00 and 15:00–18:00."
        ))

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
