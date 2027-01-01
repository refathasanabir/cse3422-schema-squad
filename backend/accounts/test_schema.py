"""Database constraint smoke tests; use config.schema_test_settings."""
from django.apps import apps
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from camps.models import Camp, CampLocation, DisasterCategory
from families.models import AffectedFamily, CampAdmission
from donations.models import Donation, DonationAllocation
from inventory.models import SupplyItem, CampStock, StockAlert, StockTransaction
from volunteers.models import VolunteerAssignment

class SchemaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        account = get_user_model()
        cls.admin = account.objects.create_superuser(
            email="admin@example.invalid", full_name="Test Admin", password="test-only-password"
        )
        cls.volunteer = account.objects.create_user(
            email="volunteer@example.invalid", full_name="Test Volunteer", password="test-only-password", role="volunteer"
        )
        cls.donor = account.objects.create_user(
            email="donor@example.invalid", full_name="Test Donor", role="donor"
        )
        loc = CampLocation.objects.create(name="Site", district="Test", address="Test")
        cat = DisasterCategory.objects.create(name="Flood")
        cls.camp = Camp.objects.create(name="Camp A", location=loc, category=cat, manager=cls.admin, capacity=100, status="active")
        cls.camp2 = Camp.objects.create(name="Camp B", location=loc, category=cat, manager=cls.admin, capacity=100, status="active")
        cls.family = AffectedFamily.objects.create(contact_name="Family", registered_by=cls.admin)
        cls.item = SupplyItem.objects.create(name="Water", category="water", unit="bottle")
        cls.stock = CampStock.objects.create(camp=cls.camp, item=cls.item, quantity=50, minimum_required=200)

    def reject(self, fn):
        with self.assertRaises(IntegrityError), transaction.atomic():
            fn()

    def test_all_business_models(self):
        self.assertEqual(len([m for m in apps.get_models() if m._meta.db_table.startswith("rc_")]), 25)

    def test_password_and_approval(self):
        self.assertTrue(self.admin.check_password("test-only-password"))
        self.assertIsNotNone(authenticate(email=self.admin.email, password="test-only-password"))
        self.assertIsNone(authenticate(email=self.volunteer.email, password="test-only-password"))
        self.assertEqual(self.volunteer.approval, "pending")
        self.reject(lambda: get_user_model().objects.filter(pk=self.volunteer.pk).update(is_active=True))

    def test_duplicate_email(self):
        self.reject(lambda: get_user_model().objects.create_user(email="ADMIN@example.invalid", full_name="Duplicate", password="test"))

    def test_family_transfer(self):
        a = CampAdmission.objects.create(camp=self.camp, family=self.family, admitted_by=self.admin, headcount=5)
        self.reject(lambda: CampAdmission.objects.create(camp=self.camp2, family=self.family, admitted_by=self.admin, headcount=5))
        a.ended_at, a.end_reason = timezone.now(), "transfer"
        a.save()
        b = CampAdmission.objects.create(camp=self.camp2, family=self.family, admitted_by=self.admin, headcount=5)
        b.refresh_from_db()
        self.assertEqual(b.open_slot, 1)

    def test_stock_constraints(self):
        self.reject(lambda: CampStock.objects.create(camp=self.camp, item=self.item))
        self.reject(lambda: CampStock.objects.filter(pk=self.stock.pk).update(quantity=-1))

    def test_alert_reopen(self):
        a = StockAlert.objects.create(stock=self.stock)
        self.reject(lambda: StockAlert.objects.create(stock=self.stock))
        a.resolved_at = timezone.now()
        a.save()
        StockAlert.objects.create(stock=self.stock)

    def test_duplicate_assignment(self):
        a = VolunteerAssignment.objects.create(camp=self.camp, volunteer=self.volunteer, assigned_by=self.admin)
        self.reject(lambda: VolunteerAssignment.objects.create(camp=self.camp, volunteer=self.volunteer, assigned_by=self.admin))
        a.ended_at = timezone.now()
        a.save()
        VolunteerAssignment.objects.create(camp=self.camp, volunteer=self.volunteer, assigned_by=self.admin)

    def test_donation_and_receipt(self):
        self.reject(lambda: Donation.objects.create(donor=self.donor, kind="supply", item=self.item, amount_bdt=10, quantity=180))
        d = Donation.objects.create(donor=self.donor, kind="supply", item=self.item, quantity=180, status="accepted")
        a = DonationAllocation.objects.create(donation=d, camp=self.camp, allocated_by=self.admin, quantity=180, status="received", received_by=self.admin, received_at=timezone.now(), receipt_no="T-1")
        StockTransaction.objects.create(stock=self.stock, kind="receipt", delta=180, allocation=a, actor=self.admin, operation_key="receipt-1")
        self.reject(lambda: StockTransaction.objects.create(stock=self.stock, kind="receipt", delta=180, allocation=a, actor=self.admin, operation_key="receipt-2"))
