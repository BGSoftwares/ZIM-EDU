from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from schools.academic_models import Curriculum, Subject
from schools.models import School
from schools.resource_models import LearningResource


@override_settings(MEDIA_ROOT="/tmp/zimedu-tenant-isolation-tests")
class SchoolTenantIsolationApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school_a = School.objects.create(
            name="Tenant A Academy",
            slug="tenant-a-academy",
            contact_email="office@tenant-a.test",
            status=School.Status.APPROVED,
        )
        self.school_b = School.objects.create(
            name="Tenant B Academy",
            slug="tenant-b-academy",
            contact_email="office@tenant-b.test",
            status=School.Status.APPROVED,
        )
        self.admin_a = User.objects.create_user(
            username="tenant_a_admin",
            email="admin@tenant-a.test",
            password="Strong-admin-pass-123",
            role=User.Role.SCHOOL_ADMIN,
            school=self.school_a,
        )
        self.admin_b = User.objects.create_user(
            username="tenant_b_admin",
            email="admin@tenant-b.test",
            password="Strong-admin-pass-123",
            role=User.Role.SCHOOL_ADMIN,
            school=self.school_b,
        )
        self.student_a = User.objects.create_user(
            username="tenant_a_student",
            email="student@tenant-a.test",
            password="Strong-student-pass-123",
            role=User.Role.STUDENT,
            school=self.school_a,
        )
        self.teacher_a = User.objects.create_user(
            username="tenant_a_teacher",
            email="teacher@tenant-a.test",
            password="Strong-teacher-pass-123",
            role=User.Role.TEACHER,
            school=self.school_a,
        )
        self.curriculum_a = Curriculum.objects.create(
            school=self.school_a, name="ZIMSEC A", code="zimsec-a",
        )
        self.curriculum_b = Curriculum.objects.create(
            school=self.school_b, name="ZIMSEC B", code="zimsec-b",
        )
        self.subject_a = Subject.objects.create(
            school=self.school_a, curriculum=self.curriculum_a, name="Mathematics",
        )
        self.subject_b = Subject.objects.create(
            school=self.school_b, curriculum=self.curriculum_b, name="Mathematics",
        )
        self.resource_a = self.create_resource(
            school=self.school_a, title="Tenant A notes", uploaded_by=self.teacher_a,
        )
        self.resource_b = self.create_resource(
            school=self.school_b, title="Tenant B confidential notes", uploaded_by=self.admin_b,
        )

    def create_resource(self, school, title, uploaded_by):
        return LearningResource.objects.create(
            school=school,
            title=title,
            category=LearningResource.Category.NOTES,
            file=SimpleUploadedFile("notes.pdf", b"%PDF-1.4 tenant test"),
            original_filename="notes.pdf",
            file_size=20,
            content_type="application/pdf",
            status=LearningResource.Status.PUBLISHED,
            uploaded_by=uploaded_by,
        )

    def test_school_admin_academic_list_and_detail_are_tenant_scoped(self):
        self.client.force_authenticate(self.admin_a)

        listing = self.client.get("/api/schools/academic/subjects/")
        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual([item["id"] for item in listing.data], [self.subject_a.id])

        foreign_detail = self.client.get(
            f"/api/schools/academic/subjects/{self.subject_b.id}/"
        )
        self.assertEqual(foreign_detail.status_code, 404)

    def test_school_admin_member_list_never_returns_another_school_members(self):
        self.client.force_authenticate(self.admin_a)

        response = self.client.get(
            f"/api/schools/members/?school={self.school_b.id}"
        )

        self.assertEqual(response.status_code, 200, response.data)
        returned_ids = {item["id"] for item in response.data}
        self.assertIn(self.admin_a.id, returned_ids)
        self.assertIn(self.student_a.id, returned_ids)
        self.assertNotIn(self.admin_b.id, returned_ids)

    def test_resource_catalog_is_scoped_to_the_authenticated_school(self):
        self.client.force_authenticate(self.admin_a)

        response = self.client.get("/api/schools/resources/")

        self.assertEqual(response.status_code, 200, response.data)
        returned_ids = {item["id"] for item in response.data}
        self.assertIn(self.resource_a.id, returned_ids)
        self.assertNotIn(self.resource_b.id, returned_ids)

    def test_cross_school_resource_download_and_moderation_return_not_found(self):
        self.client.force_authenticate(self.admin_a)

        download = self.client.get(
            f"/api/schools/resources/{self.resource_b.id}/download/"
        )
        review = self.client.post(
            f"/api/schools/resources/{self.resource_b.id}/review/",
            {"decision": "archive"},
            format="json",
        )

        self.assertEqual(download.status_code, 404)
        self.assertEqual(review.status_code, 404)

    def test_student_cannot_discover_or_download_another_schools_resource(self):
        self.client.force_authenticate(self.student_a)

        listing = self.client.get("/api/schools/resources/")
        download = self.client.get(
            f"/api/schools/resources/{self.resource_b.id}/download/"
        )

        self.assertEqual(listing.status_code, 200, listing.data)
        self.assertEqual([item["id"] for item in listing.data], [self.resource_a.id])
        self.assertEqual(download.status_code, 404)


    def test_academic_create_rejects_nested_cross_school_relationships(self):
        # A record can appear tenant-local while its own foreign key points to
        # another school's data. The API must reject that corrupted relationship.
        cross_tenant_subject = Subject.objects.create(
            school=self.school_a,
            curriculum=self.curriculum_b,
            name="Cross-tenant subject",
        )
        self.client.force_authenticate(self.admin_a)
        response = self.client.post(
            "/api/schools/academic/topics/",
            {"subject": cross_tenant_subject.id, "name": "Unsafe topic", "sequence": 1},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.data)
        self.assertFalse(
            cross_tenant_subject.topics.filter(name="Unsafe topic").exists()
        )
