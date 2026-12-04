from io import BytesIO
from pathlib import Path

from django.conf import settings
from django.contrib.gis.db import models
from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import FileExtensionValidator, MaxValueValidator, MinValueValidator
from django.utils import timezone
from PIL import Image

THUMBNAIL_WIDTH = 480
PHOTO_MAX_BYTES = 10 * 1024 * 1024
VIDEO_MAX_BYTES = 200 * 1024 * 1024


class Neighborhood(models.Model):
    name = models.CharField(max_length=80)
    slug = models.SlugField(unique=True)
    ward = models.CharField(max_length=80)
    district = models.CharField(max_length=80)
    center = models.PointField(srid=4326)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Landlord(models.Model):
    """Private contact record — never exposed to tenants (Constitution II)."""

    class Channel(models.TextChoices):
        SMS = "sms", "SMS"
        WHATSAPP = "whatsapp", "WhatsApp"

    class Language(models.TextChoices):
        SWAHILI = "sw", "Kiswahili"
        ENGLISH = "en", "English"

    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=16)
    channel = models.CharField(
        max_length=10, choices=Channel.choices, default=Channel.SMS,
        help_text="How viewing alerts reach the landlord.",
    )
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.SWAHILI)
    caretaker_name = models.CharField(max_length=120, blank=True)
    caretaker_phone = models.CharField(
        max_length=16, blank=True,
        help_text="If set, viewing alerts go to the caretaker/mlinzi instead of the landlord.",
    )
    caretaker_channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.SMS)
    caretaker_language = models.CharField(
        max_length=2, choices=Language.choices, default=Language.SWAHILI
    )
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.full_name} ({self.phone})"


class VerifiedListingManager(models.Manager):
    def get_queryset(self):
        return super().get_queryset().filter(status=Listing.Status.VERIFIED)


class Listing(models.Model):
    class ListingType(models.TextChoices):
        SINGLE_ROOM = "single_room", "Chumba cha kawaida (single room)"
        MASTER = "master", "Master room"
        SELF_CONTAINED = "self_contained", "Self-contained"
        HOUSE = "house", "Nyumba nzima (whole house)"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        VERIFIED = "verified", "Verified"
        RENTED = "rented", "Rented"

    class LukuMeter(models.TextChoices):
        OWN = "own", "Own LUKU meter"
        SHARED = "shared", "Shared LUKU meter"
        NONE = "none", "No LUKU meter"

    class WaterSource(models.TextChoices):
        PIPED_INSIDE = "piped_inside", "DAWASA piped inside"
        SHARED_TAP = "shared_tap", "Shared DAWASA tap"
        NONE = "none", "No DAWASA water"
        OTHER = "other", "Other source"

    class Amenity(models.TextChoices):
        TILES = "tiles", "Tiles"
        GYPSUM = "gypsum", "Gypsum ceiling"
        FENCE = "fence", "Fence"
        PARKING = "parking", "Parking"
        PRIVATE_TOILET = "private_toilet", "Private toilet"
        KITCHEN = "kitchen", "Kitchen"
        WARDROBE = "wardrobe", "Wardrobe"
        AC = "ac", "Air conditioning"
        CEILING_FAN = "ceiling_fan", "Ceiling fan"
        SECURITY_GUARD = "security_guard", "Security guard"

    title = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    listing_type = models.CharField(max_length=20, choices=ListingType.choices)
    rent_tsh = models.PositiveIntegerField(
        validators=[MinValueValidator(10_000), MaxValueValidator(10_000_000)],
        help_text="Monthly rent in whole Tanzanian shillings.",
    )
    advance_months = models.PositiveSmallIntegerField(
        default=6, validators=[MinValueValidator(1), MaxValueValidator(12)]
    )
    neighborhood = models.ForeignKey(
        Neighborhood, on_delete=models.PROTECT, related_name="listings"
    )
    landlord = models.ForeignKey(Landlord, on_delete=models.PROTECT, related_name="listings")
    location = models.PointField(srid=4326, help_text="Exact location — private.")
    landmark = models.CharField(max_length=160, blank=True)
    amenities = ArrayField(
        models.CharField(max_length=20, choices=Amenity.choices), default=list, blank=True
    )
    luku_meter = models.CharField(max_length=10, choices=LukuMeter.choices, default=LukuMeter.OWN)
    water_source = models.CharField(
        max_length=12, choices=WaterSource.choices, default=WaterSource.PIPED_INSIDE
    )
    # Phase 1 API field, derived from water_source on save (research R9).
    dawasa_water = models.BooleanField(default=True)
    water_tank = models.BooleanField(default=False)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_listings",
    )
    verified_at = models.DateTimeField(null=True, blank=True, db_index=True)
    # Scout Mode verification metadata (Constitution I). Private — never in tenant serializers.
    verified_scout = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="scouted_listings",
    )
    verified_location = models.PointField(
        srid=4326, null=True, blank=True, help_text="Scout's GPS fix at capture — private."
    )
    verified_captured_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = models.Manager()
    verified = VerifiedListingManager()

    class Meta:
        ordering = ["-verified_at", "-created_at"]

    def __str__(self):
        return f"{self.title} — TSh {self.rent_tsh:,}"

    def save(self, *args, **kwargs):
        self.dawasa_water = self.water_source in (
            self.WaterSource.PIPED_INSIDE,
            self.WaterSource.SHARED_TAP,
        )
        update_fields = kwargs.get("update_fields")
        if update_fields is not None and "water_source" in update_fields:
            kwargs["update_fields"] = {*update_fields, "dawasa_water"}
        super().save(*args, **kwargs)

    @property
    def approx_lat(self):
        return round(self.location.y, 3) if self.location else None

    @property
    def approx_lng(self):
        return round(self.location.x, 3) if self.location else None

    def mark_verified(self, user):
        if not self.media.exists():
            raise ValidationError("A listing needs at least one video or photo before verification.")
        self.status = self.Status.VERIFIED
        self.verified_by = user
        self.verified_at = timezone.now()
        self.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])

    def mark_rented(self):
        self.status = self.Status.RENTED
        self.save(update_fields=["status", "updated_at"])

    def unpublish(self):
        self.status = self.Status.DRAFT
        self.save(update_fields=["status", "updated_at"])


def _validate_media_size(file):
    if file.size > VIDEO_MAX_BYTES:
        raise ValidationError("File too large (max 200 MB).")


class ListingMedia(models.Model):
    class Kind(models.TextChoices):
        VIDEO = "video", "Video"
        PHOTO = "photo", "Photo"

    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="media")
    kind = models.CharField(max_length=5, choices=Kind.choices)
    file = models.FileField(
        upload_to="listings/%Y/%m/",
        validators=[
            FileExtensionValidator(["jpg", "jpeg", "png", "webp", "mp4"]),
            _validate_media_size,
        ],
    )
    thumbnail = models.ImageField(upload_to="listings/thumbs/%Y/%m/", blank=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]
        verbose_name_plural = "listing media"

    def __str__(self):
        return f"{self.get_kind_display()} #{self.order} for listing {self.listing_id}"

    def clean(self):
        ext = Path(self.file.name or "").suffix.lower()
        if self.kind == self.Kind.VIDEO:
            if ext != ".mp4":
                raise ValidationError({"file": "Videos must be MP4."})
            if not self.thumbnail:
                raise ValidationError({"thumbnail": "Upload a poster image for the video."})
        elif self.kind == self.Kind.PHOTO:
            if ext not in {".jpg", ".jpeg", ".png", ".webp"}:
                raise ValidationError({"file": "Photos must be JPG, PNG or WEBP."})
            if self.file and self.file.size > PHOTO_MAX_BYTES:
                raise ValidationError({"file": "Photos must be 10 MB or smaller."})

    def save(self, *args, **kwargs):
        if self.kind == self.Kind.PHOTO and self.file and not self.thumbnail:
            self.thumbnail.save(self._thumbnail_name(), self._make_thumbnail(), save=False)
        super().save(*args, **kwargs)

    def _thumbnail_name(self):
        return f"{Path(self.file.name).stem}_thumb.jpg"

    def _make_thumbnail(self):
        self.file.seek(0)
        img = Image.open(self.file)
        img = img.convert("RGB")
        ratio = THUMBNAIL_WIDTH / float(img.width)
        if ratio < 1:
            img = img.resize((THUMBNAIL_WIDTH, int(img.height * ratio)))
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=80)
        self.file.seek(0)
        return ContentFile(buf.getvalue())


class Favourite(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourites"
    )
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="favourited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "listing"], name="unique_favourite")
        ]
