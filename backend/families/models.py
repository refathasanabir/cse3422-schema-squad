from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone
from uuid import uuid4

def new_household_reference():
    return "RC-" + uuid4().hex[:12].upper()


class AffectedFamily(models.Model):
    """A household may be registered by staff before anyone has an account."""

    id = models.BigAutoField(primary_key=True)
    reference_code = models.CharField(max_length=32, unique=True, default=new_household_reference, editable=False)
    registration_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    intake_camp = models.ForeignKey("camps.Camp", on_delete=models.PROTECT, related_name="intake_families", null=True, blank=True)
    intake_review_reason = models.CharField(max_length=255, blank=True, default="")
    contact_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=25, null=True, blank=True)
    home_address = models.CharField(max_length=255, null=True, blank=True)
    representative = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="affected_family_representative_set", null=True, blank=True)
    registered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="affected_family_registered_by_set")
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "rc_affected_family"
        constraints = [
            models.UniqueConstraint(fields=["representative"], name="rc_one_family_per_portal"),
        ]

    def __str__(self):
        return self.contact_name


class FamilyMember(models.Model):
    """Include the contact if staying. Count people from this roster at admission."""

    id = models.BigAutoField(primary_key=True)
    family = models.ForeignKey('families.AffectedFamily', on_delete=models.PROTECT, related_name="family_member_family_set")
    full_name = models.CharField(max_length=120)
    birth_year = models.BigIntegerField(null=True, blank=True)
    relationship = models.CharField(max_length=60)

    class Meta:
        db_table = "rc_family_member"
        constraints = [
            models.CheckConstraint(condition=Q(birth_year__gte=1800, birth_year__lte=9999) | Q(birth_year__isnull=True), name="rc_family_member_ck1"),
        ]

    def __str__(self):
        return self.full_name


class CampAdmission(models.Model):
    """A stay for one household. Preserve earlier stays after transfer."""

    class EndReason(models.TextChoices):
        TRANSFER = 'transfer', 'Transfer'
        RELEASED = 'released', 'Released'

    id = models.BigAutoField(primary_key=True)
    family = models.ForeignKey('families.AffectedFamily', on_delete=models.PROTECT, related_name="camp_admission_family_set")
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="camp_admission_camp_set")
    headcount = models.BigIntegerField()
    admitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="camp_admission_admitted_by_set")
    admitted_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    end_reason = models.CharField(max_length=32, choices=EndReason.choices, null=True, blank=True)
    open_slot = models.GeneratedField(
        expression=models.Case(
            models.When(ended_at__isnull=True, then=models.Value(1)),
            default=models.Value(None), output_field=models.IntegerField(),
        ),
        output_field=models.IntegerField(), db_persist=True, null=True,
    )

    class Meta:
        db_table = "rc_camp_admission"
        constraints = [
            models.CheckConstraint(condition=Q(headcount__gt=0), name="rc_camp_admission_ck1"),
            models.CheckConstraint(condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("admitted_at")), name="rc_camp_admission_ck2"),
            models.CheckConstraint(condition=(Q(ended_at__isnull=True) & Q(end_reason__isnull=True)) | (Q(ended_at__isnull=False) & Q(end_reason__isnull=False)), name="rc_camp_admission_ck3"),
            models.CheckConstraint(condition=Q(end_reason__in=['transfer', 'released']) | Q(end_reason__isnull=True), name="rc_camp_admission_end_reason_valid"),
            models.UniqueConstraint(fields=['family', 'open_slot'], name="rc_camp_admission_uq1"),
        ]
        indexes = [
            models.Index(fields=['camp', 'ended_at'], name="rc_camp_admission_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
