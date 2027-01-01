from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class WeatherSnapshot(models.Model):
    """One forecast interval at a location, with provider and retrieval time."""

    id = models.BigAutoField(primary_key=True)
    location = models.ForeignKey('camps.CampLocation', on_delete=models.PROTECT, related_name="weather_snapshot_location_set")
    provider = models.CharField(max_length=80)
    valid_from = models.DateTimeField()
    valid_to = models.DateTimeField()
    fetched_at = models.DateTimeField(default=timezone.now)
    temperature_c = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    rainfall_mm = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    wind_kmh = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)

    class Meta:
        db_table = "rc_weather_snapshot"
        constraints = [
            models.CheckConstraint(condition=Q(valid_to__gt=F("valid_from")), name="rc_weather_snapshot_ck1"),
            models.CheckConstraint(condition=Q(rainfall_mm__isnull=True) | Q(rainfall_mm__gte=0), name="rc_weather_snapshot_ck2"),
            models.CheckConstraint(condition=Q(wind_kmh__isnull=True) | Q(wind_kmh__gte=0), name="rc_weather_snapshot_ck3"),
            models.UniqueConstraint(fields=['location', 'provider', 'valid_from', 'fetched_at'], name="rc_weather_snapshot_uq1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class FloodUpdate(models.Model):
    """A station observation shared by sites mapped to the same station code."""

    id = models.BigAutoField(primary_key=True)
    provider = models.CharField(max_length=80)
    station_code = models.CharField(max_length=80)
    observed_at = models.DateTimeField()
    fetched_at = models.DateTimeField(default=timezone.now)
    level_m = models.DecimalField(max_digits=15, decimal_places=3)
    danger_level_m = models.DecimalField(max_digits=15, decimal_places=3, null=True, blank=True)
    datum = models.CharField(max_length=60)

    class Meta:
        db_table = "rc_flood_update"
        constraints = [
            models.UniqueConstraint(fields=['provider', 'station_code', 'observed_at'], name="rc_flood_update_uq1"),
        ]

    def __str__(self):
        return self.station_code
