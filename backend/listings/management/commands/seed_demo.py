"""Demo data for local development (T033): neighborhoods, landlords and listings with placeholder photos."""
import random
from io import BytesIO

from django.contrib.gis.geos import Point
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from PIL import Image, ImageDraw

from accounts.models import User
from listings.models import Landlord, Listing, ListingMedia, Neighborhood

SEED_TAG = "seed_demo"
SEED_STAFF_PHONE = "+255700000099"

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
    help = "Create demo neighborhoods and listings (~20 verified, 3 draft, 1 rented)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete earlier demo data first.")
        parser.add_argument("--seed", type=int, default=7, help="Random seed (default 7).")

    @transaction.atomic
    def handle(self, *args, reset=False, seed=7, **options):
        rng = random.Random(seed)
        demo_landlords = Landlord.objects.filter(notes=SEED_TAG)
        if demo_landlords.exists():
            if not reset:
                self.stdout.write(self.style.WARNING("Demo data already exists. Use --reset to recreate it."))
                return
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
            elif status == Listing.Status.RENTED:
                listing.mark_verified(staff)
                listing.mark_rented()

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {len(hoods)} neighborhoods, {len(landlords)} landlords, "
            f"{plan.count(Listing.Status.VERIFIED)} verified / {plan.count(Listing.Status.DRAFT)} draft / "
            f"{plan.count(Listing.Status.RENTED)} rented listings."
        ))
