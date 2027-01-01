from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone


class VolunteerAssignment(models.Model):
    """A volunteer may work at several camps. End the assignment to preserve history."""

    id = models.BigAutoField(primary_key=True)
    camp = models.ForeignKey('camps.Camp', on_delete=models.PROTECT, related_name="volunteer_assignment_camp_set")
    volunteer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="volunteer_assignment_volunteer_set")
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="volunteer_assignment_assigned_by_set")
    started_at = models.DateTimeField(default=timezone.now)
    ended_at = models.DateTimeField(null=True, blank=True)
    open_slot = models.GeneratedField(
        expression=models.Case(
            models.When(ended_at__isnull=True, then=models.Value(1)),
            default=models.Value(None), output_field=models.IntegerField(),
        ),
        output_field=models.IntegerField(), db_persist=True, null=True,
    )

    class Meta:
        db_table = "rc_volunteer_assignment"
        constraints = [
            models.CheckConstraint(condition=Q(ended_at__isnull=True) | Q(ended_at__gte=F("started_at")), name="rc_volunteer_assignment_ck1"),
            models.UniqueConstraint(fields=['camp', 'volunteer', 'open_slot'], name="rc_volunteer_assignment_uq1"),
            models.UniqueConstraint(fields=["volunteer","open_slot"], name="rc_one_active_volunteer_camp"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"


class VolunteerTask(models.Model):
    """A camp task may be published to its volunteer pool or directly assigned."""

    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        PENDING = 'pending', 'Assigned'
        IN_PROGRESS = 'in_progress', 'In Progress'
        COMPLETED = 'completed', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'

    id = models.BigAutoField(primary_key=True)
    camp = models.ForeignKey("camps.Camp", on_delete=models.PROTECT, related_name="task_pool")
    assignment = models.ForeignKey('volunteers.VolunteerAssignment', on_delete=models.PROTECT, related_name="volunteer_task_assignment_set", null=True, blank=True)
    self_claimable = models.BooleanField(default=False)
    priority = models.CharField(max_length=16, choices=[("normal","Normal"),("urgent","Urgent"),("critical","Critical")], default="normal")
    claimed_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    request = models.ForeignKey('relief.HelpRequest', on_delete=models.PROTECT, related_name="volunteer_task_request_set", null=True, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="volunteer_task_assigned_by_set")
    title = models.CharField(max_length=150)
    details = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=32, choices=Status.choices, default="pending")
    created_at = models.DateTimeField(default=timezone.now)
    due_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rc_volunteer_task"
        constraints = [
            models.CheckConstraint(condition=(Q(status="completed") & Q(completed_at__isnull=False)) | (~Q(status="completed") & Q(completed_at__isnull=True)), name="rc_volunteer_task_ck1"),
            models.CheckConstraint(condition=Q(due_at__isnull=True) | Q(due_at__gte=F("created_at")), name="rc_volunteer_task_ck2"),
            models.CheckConstraint(condition=Q(status__in=['available', 'pending', 'in_progress', 'completed', 'cancelled']), name="rc_volunteer_task_status_valid"),
            models.CheckConstraint(condition=(Q(status="available", assignment__isnull=True,self_claimable=True) | Q(status="cancelled") | Q(status__in=["pending","in_progress","completed"],assignment__isnull=False)), name="rc_task_assignment_state"),
            models.CheckConstraint(condition=Q(priority__in=["normal","urgent","critical"]), name="rc_task_priority_valid"),
            models.CheckConstraint(condition=~Q(status="available",priority="critical"), name="rc_task_critical_direct_only"),
            models.CheckConstraint(condition=Q(claimed_at__isnull=True) | Q(assignment__isnull=False), name="rc_task_claim_requires_assignment"),
            models.CheckConstraint(condition=Q(started_at__isnull=True) | Q(assignment__isnull=False), name="rc_task_start_requires_assignment"),
        ]
        indexes = [
            models.Index(fields=['assignment', 'status'], name="rc_volunteer_task_ix1"),
            models.Index(fields=['camp','status','priority'], name="rc_task_pool_ix"),
        ]

    def save(self, *args, **kwargs):
        # Legacy V1 creation calls derive camp from their assignment; self-assigned task pool
        # creation always provides camp explicitly. Cross-camp checks also run in the service.
        if self.assignment_id:
            assigned_camp = self.assignment.camp_id
            if self.camp_id is None:
                self.camp_id = assigned_camp
                if kwargs.get("update_fields") is not None:
                    kwargs["update_fields"] = set(kwargs["update_fields"]) | {"camp"}
            elif self.camp_id != assigned_camp:
                raise ValueError("Task and volunteer assignment must belong to the same camp.")
        super().save(*args, **kwargs)
    def __str__(self):
        return self.title


class FieldIssue(models.Model):
    """Report a camp problem with or without a task."""

    class Status(models.TextChoices):
        OPEN = 'open', 'Open'
        REVIEWING = 'reviewing', 'Reviewing'
        RESOLVED = 'resolved', 'Resolved'

    id = models.BigAutoField(primary_key=True)
    assignment = models.ForeignKey('volunteers.VolunteerAssignment', on_delete=models.PROTECT, related_name="field_issue_assignment_set")
    task = models.ForeignKey('volunteers.VolunteerTask', on_delete=models.PROTECT, related_name="field_issue_task_set", null=True, blank=True)
    details = models.TextField()
    status = models.CharField(max_length=32, choices=Status.choices, default="open")
    reported_at = models.DateTimeField(default=timezone.now)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "rc_field_issue"
        constraints = [
            models.CheckConstraint(condition=(Q(status="resolved") & Q(resolved_at__isnull=False)) | (~Q(status="resolved") & Q(resolved_at__isnull=True)), name="rc_field_issue_ck1"),
            models.CheckConstraint(condition=Q(status__in=['open', 'reviewing', 'resolved']), name="rc_field_issue_status_valid"),
        ]

    def __str__(self):
        return f"{self.__class__.__name__} #{self.pk}"
