from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class ChatMessage(models.Model):
    """Direct message visible to its participants."""

    id = models.BigAutoField(primary_key=True)
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="chat_message_sender_set")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="chat_message_recipient_set")
    body = models.TextField()
    sent_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rc_chat_message"
        constraints = [
            models.CheckConstraint(condition=~Q(sender=F("recipient")), name="rc_chat_message_ck1"),
            models.CheckConstraint(condition=Q(read_at__isnull=True) | Q(read_at__gte=F("sent_at")), name="rc_chat_message_ck2"),
        ]
        indexes = [
            models.Index(fields=['recipient', 'sender', 'sent_at'], name="rc_chat_message_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class Announcement(models.Model):
    """A public or role-specific notice, optionally scoped to a camp."""

    class Audience(models.TextChoices):
        PUBLIC = 'public', 'Public'
        ALL_USERS = 'all_users', 'All Users'
        ADMIN = 'admin', 'Admin'
        MANAGER = 'manager', 'Manager'
        VOLUNTEER = 'volunteer', 'Volunteer'
        DONOR = 'donor', 'Donor'
        AFFECTED = 'affected', 'Affected'

    id = models.BigAutoField(primary_key=True)
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="announcement_author_set")
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="announcement_camp_set", null=True, blank=True)
    audience = models.CharField(max_length=32, choices=Audience.choices)
    title = models.CharField(max_length=160)
    body = models.TextField()
    published_at = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = "rc_announcement"
        constraints = [
            models.CheckConstraint(condition=Q(audience__in=['public', 'all_users', 'admin', 'manager', 'volunteer', 'donor', 'affected']), name="rc_announcement_audience_valid"),
        ]

    def __str__(self):
        return self.title


class Notification(models.Model):
    """Personal inbox item. Recheck permissions when opening its link."""

    id = models.BigAutoField(primary_key=True)
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="notification_recipient_set")
    kind = models.CharField(max_length=40)
    body = models.CharField(max_length=255)
    app_path = models.CharField(max_length=255, null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rc_notification"
        constraints = [
            models.CheckConstraint(condition=Q(read_at__isnull=True) | Q(read_at__gte=F("created_at")), name="rc_notification_ck1"),
        ]
        indexes = [
            models.Index(fields=['recipient', 'read_at', 'created_at'], name="rc_notification_ix1"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
