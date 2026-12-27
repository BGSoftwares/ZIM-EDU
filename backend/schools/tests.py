from django.test import TestCase
from .models import School

class SchoolModelTests(TestCase):
    def test_school_defaults_to_pending_approval(self):
        school = School.objects.create(name="Muchengeti Secondary", contact_email="office@example.test")
        self.assertEqual(school.status, School.Status.PENDING)
        self.assertEqual(school.slug, "muchengeti-secondary")
