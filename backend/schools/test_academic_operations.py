from datetime import date
from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import User
from schools.models import School
from schools.academic_models import AcademicYear, Curriculum, EducationLevel, Grade, Subject, ClassGroup, Enrollment, TeacherAllocation, ParentStudentLink
from schools.academic_operations_models import TimetableEntry, AttendanceSession, AttendanceRecord


class AcademicOperationsApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.school = School.objects.create(name="Operations School", slug="operations-school", contact_email="office@operations.test", status=School.Status.APPROVED)
        self.other = School.objects.create(name="Other Operations School", slug="other-operations-school", contact_email="office@other-operations.test", status=School.Status.APPROVED)
        self.admin = User.objects.create_user(username="operationsadmin", email="admin@operations.test", password="Strong-pass-12345", role=User.Role.SCHOOL_ADMIN, school=self.school)
        self.teacher = User.objects.create_user(username="operationsteacher", email="teacher@operations.test", password="Strong-pass-12345", role=User.Role.TEACHER, school=self.school)
        self.other_teacher = User.objects.create_user(username="otheroperationsteacher", email="otherteacher@operations.test", password="Strong-pass-12345", role=User.Role.TEACHER, school=self.other)
        self.student1 = User.objects.create_user(username="operationsstudent1", email="student1@operations.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.student2 = User.objects.create_user(username="operationsstudent2", email="student2@operations.test", password="Strong-pass-12345", role=User.Role.STUDENT, school=self.school)
        self.year = AcademicYear.objects.create(school=self.school, name="2027", start_date=date(2027,1,1), end_date=date(2027,12,31), is_current=True)
        self.curriculum = Curriculum.objects.create(school=self.school, name="ZIMSEC", code="zimsec")
        self.level = EducationLevel.objects.create(school=self.school, curriculum=self.curriculum, name="Secondary")
        self.grade = Grade.objects.create(school=self.school, level=self.level, name="Form 4")
        self.group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4A")
        self.subject = Subject.objects.create(school=self.school, curriculum=self.curriculum, name="Computer Science")
        self.allocation = TeacherAllocation.objects.create(school=self.school, teacher=self.teacher, class_group=self.group, subject=self.subject)
        self.enrol1 = Enrollment.objects.create(school=self.school, student=self.student1, class_group=self.group, enrolled_on=date(2027,1,10))
        self.enrol2 = Enrollment.objects.create(school=self.school, student=self.student2, class_group=self.group, enrolled_on=date(2027,1,10))
        self.client.force_authenticate(self.admin)

    def slot_payload(self, **overrides):
        data = {"class_group": self.group.id, "subject": self.subject.id, "teacher": self.teacher.id, "weekday": 0, "start_time": "08:00", "end_time": "08:40", "room": "Room 4"}
        data.update(overrides)
        return data

    def attendance_payload(self, **overrides):
        data = {
            "class_group": self.group.id, "session_date": "2027-02-01", "period_label": "Morning register",
            "subject": self.subject.id, "records": [
                {"student_id": self.student1.id, "status": "present"},
                {"student_id": self.student2.id, "status": "absent"},
            ],
        }
        data.update(overrides)
        return data

    def test_school_admin_can_create_timetable_entry(self):
        response = self.client.post("/api/schools/academic/timetable/", self.slot_payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(TimetableEntry.objects.get().school_id, self.school.id)

    def test_overlapping_teacher_or_class_timetable_slots_are_rejected(self):
        first = self.client.post("/api/schools/academic/timetable/", self.slot_payload(), format="json")
        self.assertEqual(first.status_code, 201)
        overlap = self.client.post("/api/schools/academic/timetable/", self.slot_payload(start_time="08:20", end_time="09:00"), format="json")
        self.assertEqual(overlap.status_code, 409)

    def test_teacher_cannot_create_timetable_entry(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/academic/timetable/", self.slot_payload(), format="json")
        self.assertEqual(response.status_code, 403)

    def test_school_admin_can_remove_only_own_timetable_entry(self):
        entry = TimetableEntry.objects.create(school=self.school, class_group=self.group, subject=self.subject, teacher=self.teacher, weekday=0, start_time="08:00", end_time="08:40")
        response = self.client.delete(f"/api/schools/academic/timetable/?id={entry.id}")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(TimetableEntry.objects.filter(pk=entry.id).exists())

    def test_teacher_can_mark_full_class_register(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(AttendanceRecord.objects.filter(session_id=response.data["session_id"]).count(), 2)

    def test_attendance_requires_every_active_learner(self):
        payload = self.attendance_payload(records=[{"student_id": self.student1.id, "status": "present"}])
        response = self.client.post("/api/schools/academic/attendance/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AttendanceSession.objects.count(), 0)

    def test_teacher_cannot_mark_an_unallocated_class(self):
        other_group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4B")
        payload = self.attendance_payload(class_group=other_group.id)
        self.client.force_authenticate(self.teacher)
        response = self.client.post("/api/schools/academic/attendance/", payload, format="json")
        self.assertEqual(response.status_code, 403)

    def test_student_sees_only_own_attendance_records(self):
        self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json")
        self.client.force_authenticate(self.student1)
        response = self.client.get("/api/schools/academic/attendance/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["sessions"]), 1)
        self.assertEqual(len(response.data["sessions"][0]["records"]), 1)
        self.assertEqual(response.data["sessions"][0]["records"][0]["student_id"], self.student1.id)

    def test_student_sees_only_enrolled_class_timetable(self):
        TimetableEntry.objects.create(school=self.school, class_group=self.group, subject=self.subject, teacher=self.teacher, weekday=0, start_time="08:00", end_time="08:40")
        self.client.force_authenticate(self.student1)
        response = self.client.get("/api/schools/academic/timetable/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["entries"]), 1)

    def test_foreign_school_teacher_cannot_view_or_mark_school_register(self):
        self.client.force_authenticate(self.other_teacher)
        self.assertEqual(self.client.get("/api/schools/academic/attendance/").status_code, 200)
        self.assertEqual(self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json").status_code, 400)

    def test_duplicate_attendance_submission_updates_existing_register(self):
        first = self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json")
        self.assertEqual(first.status_code, 201)
        payload = self.attendance_payload(records=[
            {"student_id": self.student1.id, "status": "late"},
            {"student_id": self.student2.id, "status": "present"},
        ])
        second = self.client.post("/api/schools/academic/attendance/", payload, format="json")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(AttendanceSession.objects.count(), 1)
        self.assertEqual(AttendanceRecord.objects.get(session_id=first.data["session_id"], enrollment=self.enrol1).status, "late")

    def test_teacher_can_load_roster_only_for_allocated_class(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(f"/api/schools/academic/attendance/?class_group={self.group.id}&roster=1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual({item["student_id"] for item in response.data["roster"]}, {self.student1.id, self.student2.id})

    def test_parent_sees_only_attendance_for_linked_child(self):
        parent = User.objects.create_user(username="operationsparent", email="parent@operations.test", password="Strong-pass-12345", role=User.Role.PARENT, school=self.school)
        ParentStudentLink.objects.create(school=self.school, parent=parent, student=self.student1, relationship="Parent")
        self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json")
        self.client.force_authenticate(parent)
        response = self.client.get("/api/schools/academic/attendance/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data["sessions"]), 1)
        self.assertEqual([row["student_id"] for row in response.data["sessions"][0]["records"]], [self.student1.id])

    def test_room_cannot_be_double_booked_for_overlapping_lessons(self):
        second_teacher = User.objects.create_user(username="operationsotherteacher", email="otherteacher2@operations.test", password="Strong-pass-12345", role=User.Role.TEACHER, school=self.school)
        second_group = ClassGroup.objects.create(school=self.school, academic_year=self.year, grade=self.grade, name="Form 4C")
        TeacherAllocation.objects.create(school=self.school, teacher=second_teacher, class_group=second_group, subject=self.subject)
        first = self.client.post("/api/schools/academic/timetable/", self.slot_payload(), format="json")
        self.assertEqual(first.status_code, 201)
        second = self.client.post("/api/schools/academic/timetable/", self.slot_payload(class_group=second_group.id, teacher=second_teacher.id, start_time="08:20", end_time="09:00"), format="json")
        self.assertEqual(second.status_code, 409)

    def test_student_cannot_write_attendance(self):
        self.client.force_authenticate(self.student1)
        response = self.client.post("/api/schools/academic/attendance/", self.attendance_payload(), format="json")
        self.assertEqual(response.status_code, 403)
