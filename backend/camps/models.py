from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class DisasterCategory(models.Model):
    """Reusable category such as flood, fire or cyclone."""

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=80, unique=True)
    description = models.TextField(null=True, blank=True)

    class Meta:
        db_table = "rc_disaster_category"

    def __str__(self):
        return self.name


class CampLocation(models.Model):
    """A site with coordinates for forecasts. Station mapping needs local verification."""

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=120)
    district = models.CharField(max_length=80)
    address = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    flood_station = models.CharField(max_length=80, null=True, blank=True)

    class Meta:
        db_table = "rc_camp_location"
        constraints = [
            models.CheckConstraint(condition=(Q(latitude__isnull=True) & Q(longitude__isnull=True)) | (Q(latitude__isnull=False) & Q(longitude__isnull=False)), name="rc_camp_location_ck1"),
            models.CheckConstraint(condition=Q(latitude__gte=-90, latitude__lte=90) | Q(latitude__isnull=True), name="rc_camp_location_ck2"),
            models.CheckConstraint(condition=Q(longitude__gte=-180, longitude__lte=180) | Q(longitude__isnull=True), name="rc_camp_location_ck3"),
        ]

    def __str__(self):
        return self.name


class Camp(models.Model):
    """A manager can oversee several sites. Derive occupancy from open admissions."""

    class Status(models.TextChoices):
        STANDBY = 'standby', 'Standby'
        ACTIVE = 'active', 'Active'
        CLOSED = 'closed', 'Closed'

    id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=120)
    category = models.ForeignKey('camps.DisasterCategory', on_delete=models.PROTECT, related_name="camp_category_set")
    location = models.ForeignKey('camps.CampLocation', on_delete=models.PROTECT, related_name="camp_location_set")
    manager = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="camp_manager_set", null=True, blank=True)
    capacity = models.BigIntegerField()
    status = models.CharField(max_length=32, choices=Status.choices, default="standby")

    class Meta:
        db_table = "rc_camp"
        constraints = [
            models.CheckConstraint(condition=Q(capacity__gt=0), name="rc_camp_ck1"),
            models.CheckConstraint(condition=~Q(status="active") | Q(manager__isnull=False), name="rc_camp_ck2"),
            models.CheckConstraint(condition=Q(status__in=['standby', 'active', 'closed']), name="rc_camp_status_valid"),
        ]

    def __str__(self):
        return self.name
