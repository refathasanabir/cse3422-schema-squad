from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class SupplyItem(models.Model):
    """A product has one fixed base unit. Use separate items for bottles and litres."""

    class Category(models.TextChoices):
        FOOD = 'food', 'Food'
        MEDICINE = 'medicine', 'Medicine'
        SHELTER = 'shelter', 'Shelter'
        WATER = 'water', 'Water'
        CLOTHING = 'clothing', 'Clothing'
        OTHER = 'other', 'Other'

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=32, choices=Category.choices)
    unit = models.CharField(max_length=30)

    class Meta:
        db_table = "rc_supply_item"
        constraints = [
            models.CheckConstraint(condition=Q(category__in=['food', 'medicine', 'shelter', 'water', 'clothing', 'other']), name="rc_supply_item_category_valid"),
            models.UniqueConstraint(fields=['name', 'unit'], name="rc_supply_item_uq1"),
        ]

    def __str__(self):
        return self.name


class CampStock(models.Model):
    """One balance per item per camp. Start at zero and record opening stock as a movement."""

    id = models.BigAutoField(primary_key=True)
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="camp_stock_camp_set")
    item = models.ForeignKey('inventory.SupplyItem', on_delete=models.PROTECT, related_name="camp_stock_item_set")
    quantity = models.DecimalField(max_digits=15, decimal_places=3, default=0)
    minimum_required = models.DecimalField(max_digits=15, decimal_places=3, default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "rc_camp_stock"
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=0, minimum_required__gte=0), name="rc_camp_stock_ck1"),
            models.UniqueConstraint(fields=['camp', 'item'], name="rc_camp_stock_uq1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class StockAlert(models.Model):
    """One open shortage per stock row. Resolve when quantity reaches minimum."""

    id = models.BigAutoField(primary_key=True)
    stock = models.ForeignKey('inventory.CampStock', on_delete=models.PROTECT, related_name="stock_alert_stock_set")
    opened_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)
    open_slot = models.GeneratedField(
        expression=models.Case(
            models.When(resolved_at__isnull=True, then=models.Value(1)),
            default=models.Value(None), output_field=models.IntegerField(),
        ),
        output_field=models.IntegerField(), db_persist=True, null=True,
    )

    class Meta:
        db_table = "rc_stock_alert"
        constraints = [
            models.CheckConstraint(condition=Q(resolved_at__isnull=True) | Q(resolved_at__gte=F("opened_at")), name="rc_stock_alert_ck1"),
            models.UniqueConstraint(fields=['stock', 'open_slot'], name="rc_stock_alert_uq1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class StockTransaction(models.Model):
    """Append-only signed changes. A unique operation key makes retries safe."""

    class Kind(models.TextChoices):
        OPENING = 'opening', 'Opening'
        RECEIPT = 'receipt', 'Receipt'
        DISTRIBUTION = 'distribution', 'Distribution'
        ADJUSTMENT = 'adjustment', 'Adjustment'

    id = models.BigAutoField(primary_key=True)
    stock = models.ForeignKey('inventory.CampStock', on_delete=models.PROTECT, related_name="stock_transaction_stock_set")
    kind = models.CharField(max_length=32, choices=Kind.choices)
    delta = models.DecimalField(max_digits=15, decimal_places=3)
    allocation = models.OneToOneField('donations.DonationAllocation', on_delete=models.PROTECT, related_name="stock_transaction_allocation_set", null=True, blank=True)
    distribution = models.OneToOneField('relief.AidDistribution', on_delete=models.PROTECT, related_name="stock_transaction_distribution_set", null=True, blank=True)
    operation_key = models.CharField(max_length=64, unique=True)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="stock_transaction_actor_set")
    created_at = models.DateTimeField(default=timezone.now)
    reason = models.CharField(max_length=255, null=True, blank=True)

    class Meta:
        db_table = "rc_stock_transaction"
        constraints = [
            models.CheckConstraint(condition=Q(kind="receipt", allocation__isnull=False, distribution__isnull=True, delta__gt=0) | Q(kind="distribution", distribution__isnull=False, allocation__isnull=True, delta__lt=0) | Q(kind="opening", delta__gt=0, allocation__isnull=True, distribution__isnull=True) | (Q(kind="adjustment", reason__isnull=False, allocation__isnull=True, distribution__isnull=True) & ~Q(delta=0)), name="rc_stock_transaction_ck1"),
            models.CheckConstraint(condition=Q(kind__in=['opening', 'receipt', 'distribution', 'adjustment']), name="rc_stock_transaction_kind_valid"),
        ]
        indexes = [
            models.Index(fields=['stock', 'created_at'], name="rc_stock_transaction_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
