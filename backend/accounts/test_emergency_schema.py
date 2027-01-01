"""Emergency schema tests, isolated via config.schema_test_settings."""
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from camps.models import Camp, CampLocation, DisasterCategory
from families.models import AffectedFamily
from volunteers.models import VolunteerAssignment, VolunteerTask
from donations.models import Donation, DonationAllocation
from inventory.models import SupplyItem
A=get_user_model()
class EmergencySchemaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin=A.objects.create_superuser("admin@reliefconnect.invalid","Admin","Test-only-password")
        cls.manager=A.objects.create_user("manager@reliefconnect.invalid","Manager","Test-only-password",role="manager",created_by=cls.admin)
        cls.volunteer=A.objects.create_user("volunteer@reliefconnect.invalid","Volunteer","Test-only-password",role="volunteer",created_by=cls.manager)
        loc=CampLocation.objects.create(name="Site",district="Test",address="Site")
        cat=DisasterCategory.objects.create(name="Flood")
        cls.camp=Camp.objects.create(name="Camp A",location=loc,category=cat,manager=cls.manager,capacity=50,status="active")
        cls.other=Camp.objects.create(name="Camp B",location=loc,category=cat,manager=cls.manager,capacity=50,status="active")
        cls.assignment=VolunteerAssignment.objects.create(camp=cls.camp,volunteer=cls.volunteer,assigned_by=cls.manager)
    def rejected(self, fn):
        with self.assertRaises(IntegrityError),transaction.atomic():fn()
    def test_account_creator_and_household_login(self):
        family=A.objects.create_household_user("RC-123456789012","Household","Unique-test-pass",created_by=self.volunteer)
        self.assertIsNone(family.email)
        self.assertEqual(family.created_by_id,self.volunteer.pk)
        self.assertTrue(family.check_password("Unique-test-pass"))
        self.assertTrue(family.is_active and family.must_change_password)
        self.rejected(lambda:A.objects.create_household_user("rc-123456789012","Other","another-secret",created_by=self.volunteer))
        self.rejected(lambda:A.objects.create(full_name="Missing login",email=None,role="manager"))
        self.assertEqual(self.volunteer.created_by_id,self.manager.pk)
    def test_reference_and_registration_key(self):
        first=AffectedFamily.objects.create(contact_name="Family A",registered_by=self.volunteer,intake_camp=self.camp,registration_key="test-registration-key")
        second=AffectedFamily.objects.create(contact_name="Family B",registered_by=self.volunteer,intake_camp=self.camp)
        self.assertNotEqual(first.reference_code,second.reference_code)
        self.rejected(lambda:AffectedFamily.objects.create(contact_name="Repeat",registered_by=self.volunteer,registration_key="test-registration-key"))
        self.rejected(lambda:AffectedFamily.objects.create(contact_name="Duplicate reference",registered_by=self.volunteer,reference_code=first.reference_code))
    def test_one_family_per_portal_account(self):
        u=A.objects.create_household_user("RC-OTHER","Household","Secret-test-pass",created_by=self.volunteer)
        AffectedFamily.objects.create(contact_name="Family A",registered_by=self.volunteer,representative=u)
        self.rejected(lambda:AffectedFamily.objects.create(contact_name="Family B",registered_by=self.volunteer,representative=u))
    def test_one_active_camp_per_volunteer(self):
        self.rejected(lambda:VolunteerAssignment.objects.create(camp=self.other,volunteer=self.volunteer,assigned_by=self.manager))
        self.assignment.ended_at=timezone.now();self.assignment.save(update_fields=["ended_at"])
        VolunteerAssignment.objects.create(camp=self.other,volunteer=self.volunteer,assigned_by=self.manager)
    def test_task_pool_and_claim_state(self):
        t=VolunteerTask.objects.create(camp=self.camp,status="available",self_claimable=True,assigned_by=self.manager,title="Pack supplies")
        self.assertIsNone(t.assignment)
        self.rejected(lambda:VolunteerTask.objects.filter(pk=t.pk).update(status="pending"))
        t.assignment=self.assignment;t.status="pending";t.claimed_at=timezone.now();t.save()
        t.refresh_from_db();self.assertEqual(t.assignment_id,self.assignment.pk)
        self.rejected(lambda:VolunteerTask.objects.filter(pk=t.pk).update(status="available"))
    def test_critical_task_and_cross_camp_guard(self):
        self.rejected(lambda:VolunteerTask.objects.create(camp=self.camp,status="available",self_claimable=True,priority="critical",assigned_by=self.manager,title="Not open"))
        with self.assertRaises(ValueError):
            VolunteerTask.objects.create(camp=self.other,assignment=self.assignment,assigned_by=self.manager,title="Wrong camp")
        direct=VolunteerTask.objects.create(camp=self.camp,assignment=self.assignment,priority="critical",assigned_by=self.manager,title="Assigned")
        self.assertEqual(direct.status,"pending")
    def test_donation_target_and_actual_receipt(self):
        donor=A.objects.create_user("donor@reliefconnect.invalid","Donor","Test-only-password",role="donor")
        item=SupplyItem.objects.create(name="Water",category="water",unit="bottle")
        d=Donation.objects.create(donor=donor,destination_camp=self.camp,kind="supply",item=item,quantity=50,pledge_key="one-pledge")
        self.assertEqual(d.destination_camp_id,self.camp.pk)
        self.rejected(lambda:Donation.objects.create(donor=donor,destination_camp=self.camp,kind="supply",item=item,quantity=50,pledge_key="one-pledge"))
        a=DonationAllocation.objects.create(donation=d,camp=self.camp,allocated_by=self.manager,quantity=50)
        self.rejected(lambda:DonationAllocation.objects.filter(pk=a.pk).update(received_quantity=40))
        a.status="received";a.received_by=self.volunteer;a.received_at=timezone.now();a.receipt_no="RC-TEST-1";a.received_quantity=40;a.save()
        self.rejected(lambda:DonationAllocation.objects.filter(pk=a.pk).update(received_quantity=51))
