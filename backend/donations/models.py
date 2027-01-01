from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class Donation(models.Model):
    """One pledge is either money in BDT or one supply item. No payment processing."""

    class Kind(models.TextChoices):
        MONEY = 'money', 'Money'
        SUPPLY = 'supply', 'Supply'

    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACCEPTED = 'accepted', 'Accepted'
        REJECTED = 'rejected', 'Rejected'

    id = models.BigAutoField(primary_key=True)
    destination_camp = models.ForeignKey("camps.Camp", on_delete=models.PROTECT, related_name="direct_donations", null=True, blank=True)
    pledge_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    donor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donation_donor_set")
    kind = models.CharField(max_length=32, choices=Kind.choices)
    amount_bdt = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    item = models.ForeignKey('inventory.SupplyItem', on_delete=models.PROTECT, related_name="donation_item_set", null=True, blank=True)
    quantity = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    status = models.CharField(max_length=32, choices=Status.choices, default="pending")
    created_at = models.DateTimeField(default=timezone.now)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donation_reviewed_by_set", null=True, blank=True)

    class Meta:
        db_table = "rc_donation"
        constraints = [
            models.CheckConstraint(condition=Q(kind="money", amount_bdt__isnull=False, amount_bdt__gt=0, item__isnull=True, quantity__isnull=True) | Q(kind="supply", amount_bdt__isnull=True, item__isnull=False, quantity__isnull=False, quantity__gt=0), name="rc_donation_ck1"),
            models.CheckConstraint(condition=Q(kind__in=['money', 'supply']), name="rc_donation_kind_valid"),
            models.CheckConstraint(condition=Q(status__in=['pending', 'accepted', 'rejected']), name="rc_donation_status_valid"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class DonationAllocation(models.Model):
    """Split a pledge between camps. Each row represents one expected receipt."""

    class Status(models.TextChoices):
        ALLOCATED = 'allocated', 'Allocated'
        RECEIVED = 'received', 'Received'
        CANCELLED = 'cancelled', 'Cancelled'

    id = models.BigAutoField(primary_key=True)
    donation = models.ForeignKey('donations.Donation', on_delete=models.PROTECT, related_name="donation_allocation_donation_set")
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="donation_allocation_camp_set")
    allocated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donation_allocation_allocated_by_set")
    amount_bdt = models.DecimalField(max_digits=15, decimal_places=2, null=True, blank=True)
    quantity = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    status = models.CharField(max_length=32, choices=Status.choices, default="allocated")
    allocated_at = models.DateTimeField(default=timezone.now)
    received_quantity = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="donation_allocation_received_by_set", null=True, blank=True)
    receipt_no = models.CharField(max_length=64, unique=True, null=True, blank=True)

    class Meta:
        db_table = "rc_donation_allocation"
        constraints = [
            models.CheckConstraint(condition=(Q(amount_bdt__isnull=False) & Q(quantity__isnull=True)) | (Q(amount_bdt__isnull=True) & Q(quantity__isnull=False)), name="rc_donation_allocation_ck1"),
            models.CheckConstraint(condition=Q(amount_bdt__isnull=True) | Q(amount_bdt__gt=0), name="rc_donation_allocation_ck2"),
            models.CheckConstraint(condition=Q(quantity__isnull=True) | Q(quantity__gt=0), name="rc_donation_allocation_ck3"),
            models.CheckConstraint(condition=Q(status="received", received_at__isnull=False, received_by__isnull=False, receipt_no__isnull=False) | (~Q(status="received") & Q(received_at__isnull=True, received_by__isnull=True, receipt_no__isnull=True)), name="rc_donation_allocation_ck4"),
            models.CheckConstraint(condition=Q(status__in=['allocated', 'received', 'cancelled']), name="rc_donation_allocation_status_valid"),
            models.CheckConstraint(condition=Q(received_quantity__isnull=True) | Q(status="received",quantity__isnull=False,received_quantity__gt=0,received_quantity__lte=F("quantity")), name="rc_receipt_actual_quantity_valid"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
