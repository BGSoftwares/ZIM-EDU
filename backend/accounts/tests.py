from django.test import TestCase
from .models import User

class UserRoleTests(TestCase):
    def test_new_user_defaults_to_student_role(self):
        user = User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123")
        self.assertEqual(user.role, User.Role.STUDENT)
        self.assertTrue(user.check_password("Strong-test-pass-123"))

    def test_email_is_stored_and_unique(self):
        User.objects.create_user(username="learner01", email="learner@example.test", password="Strong-test-pass-123")
        with self.assertRaises(Exception):
            User.objects.create_user(username="learner02", email="learner@example.test", password="Strong-test-pass-123")
