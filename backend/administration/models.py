from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class Report(models.Model):
    """Metadata for a protected export. One record per generated file."""

    class Kind(models.TextChoices):
        CAMP_SUMMARY = 'camp_summary', 'Camp Summary'
        DISTRIBUTION = 'distribution', 'Distribution'
        RECEIPT = 'receipt', 'Receipt'
        OVERVIEW = 'overview', 'Overview'

    id = models.BigAutoField(primary_key=True)
    generated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="report_generated_by_set")
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="report_camp_set", null=True, blank=True)
    allocation = models.ForeignKey('donations.DonationAllocation', on_delete=models.PROTECT, related_name="report_allocation_set", null=True, blank=True)
    kind = models.CharField(max_length=32, choices=Kind.choices)
    storage_key = models.CharField(max_length=255, unique=True)
    generated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "rc_report"
        constraints = [
            models.CheckConstraint(condition=(Q(kind="receipt") & Q(allocation__isnull=False)) | (~Q(kind="receipt") & Q(allocation__isnull=True)), name="rc_report_ck1"),
            models.CheckConstraint(condition=Q(kind__in=['camp_summary', 'distribution', 'receipt', 'overview']), name="rc_report_kind_valid"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class AuditLog(models.Model):
    """Append-only event history. The target is a historical identifier, not a live foreign key."""

    id = models.BigAutoField(primary_key=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="audit_log_actor_set", null=True, blank=True)
    action = models.CharField(max_length=80)
    target_type = models.CharField(max_length=80)
    target_id = models.BigIntegerField()
    created_at = models.DateTimeField(default=timezone.now)
    summary = models.CharField(max_length=255)

    class Meta:
        db_table = "rc_audit_log"
        indexes = [
            models.Index(fields=['target_type', 'target_id', 'created_at'], name="rc_audit_log_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
