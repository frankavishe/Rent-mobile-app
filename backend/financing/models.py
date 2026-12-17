"""Rent-split financing through a partner lender (Phase 7, US5/US6; data-model.md "financing").

The platform refers the tenant and earns a referral commission; the lender lends, sets the plan
and collects the instalments. The lender's money enters the deal as a ``lender`` deal collect.
"""
import uuid

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

DEFAULT_CONSENT_SW = (
    "Ninakubali Digital Dalali kushiriki jina langu, namba yangu ya simu, jina langu lililothibitishwa "
    "na NIDA (ikiwa nimesaini mkataba), kiasi cha malipo ya mkataba, idadi ya miezi ya kodi ya awali, "
    "kiwango cha kipato na chanzo cha kipato na {lender} ili kuomba mkopo wa kugawa kodi. "
    "{lender} ndiye mkopeshaji, si Digital Dalali."
)
DEFAULT_CONSENT_EN = (
    "I agree that Digital Dalali shares my name, phone number, NIDA-verified name (if I have signed "
    "the lease), the deal amount, the number of advance months, my income band and income source with "
    "{lender} to apply for rent-split financing. {lender} is the lender, not Digital Dalali."
)


class FinancingSettings(models.Model):
    """Single row (pk=1): the active partner lender and the referral terms."""

    active = models.BooleanField(default=False, help_text="Offer financing on eligible deals.")
    lender_name = models.CharField(max_length=80, blank=True)
    commission_percent = models.PositiveSmallIntegerField(
        default=3, validators=[MaxValueValidator(10)],
        help_text="Referral commission owed by the lender, % of the amount funded (0–10). "
        "Stored on each application when it is sent.",
    )
    decision_timeout_hours = models.PositiveSmallIntegerField(
        default=48, validators=[MinValueValidator(1)],
        help_text="Applications with no lender decision after this long expire.",
    )
    consent_text_sw = models.TextField(default=DEFAULT_CONSENT_SW, help_text="Use {lender} for the lender's name.")
    consent_text_en = models.TextField(default=DEFAULT_CONSENT_EN, help_text="Use {lender} for the lender's name.")

    class Meta:
        verbose_name = "financing settings"
        verbose_name_plural = "financing settings"

    def __str__(self):
        state = "active" if self.active else "inactive"
        return f"{self.lender_name or 'No lender'} ({state}), commission {self.commission_percent}%"

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def current(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    @property
    def is_available(self) -> bool:
        return self.active and bool(self.lender_name.strip())


class IncomeBand(models.TextChoices):
    LT_300K = "lt_300k", "Below TSh 300,000"
    B_300K_700K = "300k_700k", "TSh 300,000–700,000"
    B_700K_1500K = "700k_1500k", "TSh 700,000–1,500,000"
    GT_1500K = "gt_1500k", "Above TSh 1,500,000"


class IncomeSource(models.TextChoices):
    SALARIED = "salaried", "Salaried"
    BUSINESS = "business", "Business"
    CASUAL = "casual", "Casual work"
    OTHER = "other", "Other"


class FinancingApplication(models.Model):
    class Status(models.TextChoices):
        SENT = "sent", "Sent to lender"
        APPROVED = "approved", "Approved by lender"
        DECLINED = "declined", "Declined by lender"
        ACCEPTED = "accepted", "Accepted, waiting for funds"
        FUNDED = "funded", "Funded"
        EXPIRED = "expired", "Expired"
        WITHDRAWN = "withdrawn", "Withdrawn"

    OPEN = (Status.SENT, Status.APPROVED, Status.ACCEPTED)
    FINAL = (Status.FUNDED, Status.DECLINED, Status.EXPIRED, Status.WITHDRAWN)

    deal = models.ForeignKey("deals.Deal", on_delete=models.PROTECT, related_name="financing_applications")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="financing_applications")
    ref = models.UUIDField(default=uuid.uuid4, unique=True, editable=False, help_text="application_ref sent to the lender")
    lender_name = models.CharField(max_length=80)
    amount_tsh = models.PositiveIntegerField()
    income_band = models.CharField(max_length=10, choices=IncomeBand.choices)
    income_source = models.CharField(max_length=8, choices=IncomeSource.choices)
    employer = models.CharField(max_length=120, blank=True)
    consent_text = models.TextField()
    consent_language = models.CharField(max_length=2, choices=[("sw", "Kiswahili"), ("en", "English")])
    consented_at = models.DateTimeField()
    commission_percent = models.PositiveSmallIntegerField()
    status = models.CharField(max_length=9, choices=Status.choices, default=Status.SENT, db_index=True)
    lender_ref = models.CharField(max_length=64, blank=True)
    decision_reason = models.CharField(max_length=300, blank=True)
    plan_instalments = models.PositiveSmallIntegerField(null=True, blank=True)
    plan_instalment_tsh = models.PositiveIntegerField(null=True, blank=True)
    plan_total_tsh = models.PositiveIntegerField(null=True, blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    funded_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    decision_duplicates = models.PositiveSmallIntegerField(default=0)
    funding_payment = models.ForeignKey(
        "deals.DealPayment", on_delete=models.PROTECT, null=True, blank=True, related_name="+",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["deal"], condition=Q(status__in=["sent", "approved", "accepted"]),
                name="one_open_financing_per_deal",
            ),
        ]

    def __str__(self):
        return f"Financing {self.deal} – {self.lender_name} ({self.get_status_display()})"

    @property
    def is_open(self) -> bool:
        return self.status in self.OPEN

    @property
    def plan(self):
        if self.plan_instalments is None:
            return None
        return {
            "instalments": self.plan_instalments,
            "instalment_tsh": self.plan_instalment_tsh,
            "total_repayable_tsh": self.plan_total_tsh,
        }


class ReferralCommission(models.Model):
    class Status(models.TextChoices):
        OWED = "owed", "Owed by lender"
        RECEIVED = "received", "Received"
        VOIDED = "voided", "Voided"

    application = models.OneToOneField(FinancingApplication, on_delete=models.PROTECT, related_name="commission")
    amount_tsh = models.PositiveIntegerField()
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OWED, db_index=True)
    received_reference = models.CharField(max_length=64, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="+",
    )
    voided_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Commission TSh {self.amount_tsh:,} ({self.get_status_display()})"
