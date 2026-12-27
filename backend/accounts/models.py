from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    class Role(models.TextChoices):
        SUPER_ADMIN = "super_admin", "Platform administrator"
        SCHOOL_ADMIN = "school_admin", "School administrator"
        TEACHER = "teacher", "Teacher"
        STUDENT = "student", "Student"
        PARENT = "parent", "Parent or guardian"
        CONTENT_MANAGER = "content_manager", "Content manager"
        FINANCE_OFFICER = "finance_officer", "Finance officer"

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=24, choices=Role.choices, default=Role.STUDENT, db_index=True)
    school = models.ForeignKey("schools.School", null=True, blank=True, on_delete=models.PROTECT, related_name="members")
    phone_number = models.CharField(max_length=32, blank=True)
    must_change_password = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.get_role_display()})"

    @property
    def is_platform_admin(self):
        return self.is_superuser or self.role == self.Role.SUPER_ADMIN
