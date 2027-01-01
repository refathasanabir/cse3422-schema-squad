from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class HelpRequest(models.Model):
    """Submit before admission. Staff can route it to a camp later."""

    class Need(models.TextChoices):
        FOOD = 'food', 'Food'
        WATER = 'water', 'Water'
        MEDICINE = 'medicine', 'Medicine'
        SHELTER = 'shelter', 'Shelter'
        RESCUE = 'rescue', 'Rescue'
        OTHER = 'other', 'Other'

    class Urgency(models.TextChoices):
        NORMAL = 'normal', 'Normal'
        URGENT = 'urgent', 'Urgent'
        CRITICAL = 'critical', 'Critical'

    class Status(models.TextChoices):
        SUBMITTED = 'submitted', 'Submitted'
        REVIEWING = 'reviewing', 'Reviewing'
        APPROVED = 'approved', 'Approved'
        ASSIGNED = 'assigned', 'Assigned'
        IN_PROGRESS = 'in_progress', 'In Progress'
        RESOLVED = 'resolved', 'Resolved'
        REJECTED = 'rejected', 'Rejected'

    id = models.BigAutoField(primary_key=True)
    submission_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    requester = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="help_request_requester_set")
    family = models.ForeignKey('families.AffectedFamily', on_delete=models.PROTECT, related_name="help_request_family_set", null=True, blank=True)
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="help_request_camp_set", null=True, blank=True)
    need = models.CharField(max_length=32, choices=Need.choices)
    urgency = models.CharField(max_length=32, choices=Urgency.choices, default="normal")
    details = models.TextField()
    location_text = models.CharField(max_length=255)
    status = models.CharField(max_length=32, choices=Status.choices, default="submitted")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="help_request_reviewed_by_set", null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rc_help_request"
        constraints = [
            models.CheckConstraint(condition=(Q(status__in=["resolved", "rejected"]) & Q(closed_at__isnull=False)) | (~Q(status__in=["resolved", "rejected"]) & Q(closed_at__isnull=True)), name="rc_help_request_ck1"),
            models.CheckConstraint(condition=~Q(status__in=["assigned", "in_progress"]) | Q(camp__isnull=False), name="rc_help_request_ck2"),
            models.CheckConstraint(condition=Q(need__in=['food', 'water', 'medicine', 'shelter', 'rescue', 'other']), name="rc_help_request_need_valid"),
            models.CheckConstraint(condition=Q(urgency__in=['normal', 'urgent', 'critical']), name="rc_help_request_urgency_valid"),
            models.CheckConstraint(condition=Q(status__in=['submitted', 'reviewing', 'approved', 'assigned', 'in_progress', 'resolved', 'rejected']), name="rc_help_request_status_valid"),
        ]
        indexes = [
            models.Index(fields=['camp', 'status', 'urgency'], name="rc_help_request_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class AidDistribution(models.Model):
    """One delivered item per row. Admission identifies the receiving family and camp."""

    id = models.BigAutoField(primary_key=True)
    admission = models.ForeignKey('families.CampAdmission', on_delete=models.PROTECT, related_name="aid_distribution_admission_set")
    stock = models.ForeignKey('inventory.CampStock', on_delete=models.PROTECT, related_name="aid_distribution_stock_set")
    request = models.ForeignKey('relief.HelpRequest', on_delete=models.PROTECT, related_name="aid_distribution_request_set", null=True, blank=True)
    quantity = models.DecimalField(max_digits=15, decimal_places=3)
    delivered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="aid_distribution_delivered_by_set")
    delivered_at = models.DateTimeField(default=timezone.now)
    note = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "rc_aid_distribution"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gt=0), name="rc_aid_distribution_ck1"),
        ]
        indexes = [
            models.Index(fields=['stock', 'delivered_at'], name="rc_aid_distribution_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
