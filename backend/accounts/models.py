from django.db import models
from django.db.models import Q, F
from django.conf import settings
from django.utils import timezone
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin


class AccountManager(BaseUserManager):
    def _create_user(self, email, full_name, password, **extra_fields):
        if not email or not email.strip():
            raise ValueError("Email is required.")
        if not full_name or not full_name.strip():
            raise ValueError("Full name is required.")
        user = self.model(email=self.normalize_email(email.strip()).lower(),
                          full_name=full_name.strip(), **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, full_name, password=None, **extra_fields):
        extra_fields.setdefault("role", "affected")
        if extra_fields["role"] not in ["manager", "volunteer", "donor", "affected"]:
            raise ValueError("Invalid registration role.")
        extra_fields.update(approval="pending", is_active=False,
                            is_staff=False, is_superuser=False)
        return self._create_user(email, full_name, password, **extra_fields)

    def create_household_user(self, login_id, full_name, password, *, created_by):
        """Create a family login without requiring an email address."""
        login_id = str(login_id).strip().upper()
        if not login_id or not full_name.strip() or not password or created_by is None:
            raise ValueError("Household ID, name, password and creator are required.")
        user = self.model(email=None, login_id=login_id, full_name=full_name.strip(),
                          role="affected", approval="approved", is_active=True,
                          created_by=created_by, must_change_password=True)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, full_name, password=None, **extra_fields):
        if not password:
            raise ValueError("Superuser password is required.")
        extra_fields.update(role="admin", approval="approved", is_active=True,
                            is_staff=True, is_superuser=True)
        return self._create_user(email, full_name, password, **extra_fields)


class Account(AbstractBaseUser, PermissionsMixin):
    """One login per person. Guests browse public camps without accounts."""

    class Role(models.TextChoices):
        ADMIN = 'admin', 'Admin'
        MANAGER = 'manager', 'Camp Manager'
        VOLUNTEER = 'volunteer', 'Volunteer'
        DONOR = 'donor', 'Donor'
        AFFECTED = 'affected', 'Affected Person'

    class Approval(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'

    id = models.BigAutoField(primary_key=True)
    email = models.EmailField(max_length=254, unique=True, null=True, blank=True)
    login_id = models.CharField(max_length=32, unique=True, null=True, blank=True)
    created_by = models.ForeignKey("self", on_delete=models.PROTECT, related_name="created_accounts", null=True, blank=True)
    must_change_password = models.BooleanField(default=False)
    full_name = models.CharField(max_length=150)
    phone = models.CharField(max_length=25, null=True, blank=True)
    role = models.CharField(max_length=32, choices=Role.choices, default="affected")
    approval = models.CharField(max_length=32, choices=Approval.choices, default="pending")
    is_active = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey('self', on_delete=models.PROTECT, related_name="reviewed_accounts", null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = AccountManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    class Meta:
        db_table = "rc_account"
        constraints = [
            models.CheckConstraint(condition=(Q(email__isnull=False)&~Q(email="")) | (Q(role="affected",login_id__isnull=False)&~Q(login_id="")), name="rc_account_identity_required"),
            models.CheckConstraint(condition=Q(login_id__isnull=True) | (Q(role="affected")&~Q(login_id="")), name="rc_account_family_login_only"),
            models.CheckConstraint(condition=Q(approval="approved") | Q(is_active=False), name="account_active_requires_approval"),
            models.CheckConstraint(condition=Q(role__in=['admin', 'manager', 'volunteer', 'donor', 'affected']), name="account_valid_role"),
            models.CheckConstraint(condition=Q(approval__in=['pending', 'approved', 'rejected']), name="account_valid_approval"),
        ]

    def __str__(self):
        return self.email or self.login_id or f"Account #{self.pk}"
