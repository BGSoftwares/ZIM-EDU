from django.contrib.auth import get_user_model, password_validation
from django.db import transaction
from accounts.email_verification import send_verification_email
from django.utils.text import slugify
from rest_framework import serializers

from .models import School

User = get_user_model()

class SchoolRegistrationSerializer(serializers.Serializer):
    school_name = serializers.CharField(max_length=180)
    registration_number = serializers.CharField(max_length=80, required=False, allow_blank=True)
    contact_email = serializers.EmailField()
    contact_phone = serializers.CharField(max_length=32, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    admin_first_name = serializers.CharField(max_length=150)
    admin_last_name = serializers.CharField(max_length=150)
    admin_email = serializers.EmailField()
    admin_username = serializers.RegexField(r"^[\w.@+-]+$", max_length=150)
    admin_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_admin_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate_admin_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    def validate_admin_password(self, value):
        password_validation.validate_password(value)
        return value

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("admin_password")
        first_name = validated_data.pop("admin_first_name")
        last_name = validated_data.pop("admin_last_name")
        username = validated_data.pop("admin_username")
        email = validated_data.pop("admin_email")
        name = validated_data.pop("school_name")
        base_slug = slugify(name)[:180] or "school"
        slug = base_slug
        suffix = 2
        while School.objects.filter(slug=slug).exists():
            slug = f"{base_slug[:175]}-{suffix}"
            suffix += 1
        school = School.objects.create(name=name, slug=slug, **validated_data)
        User.objects.create_user(
            username=username, email=email, password=password,
            first_name=first_name, last_name=last_name,
            role=User.Role.SCHOOL_ADMIN, school=school, is_active=False, email_verified=False,
        )
        admin = User.objects.get(username=username)
        transaction.on_commit(lambda: send_verification_email(admin))
        return school

class SchoolSummarySerializer(serializers.ModelSerializer):
    member_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = School
        fields = ("id", "name", "slug", "registration_number", "contact_email",
                  "contact_phone", "address", "status", "created_at", "approved_at", "member_count")
        read_only_fields = fields

class SchoolMemberSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=10)
    school_name = serializers.CharField(source="school.name", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "phone_number",
                  "role", "school", "school_name", "is_active", "must_change_password", "password")
        read_only_fields = ("id", "school", "school_name", "is_active", "must_change_password")

    def validate_role(self, value):
        allowed = {User.Role.TEACHER, User.Role.STUDENT, User.Role.PARENT, User.Role.CONTENT_MANAGER, User.Role.FINANCE_OFFICER}
        if value not in allowed:
            raise serializers.ValidationError("School administrators cannot create this role.")
        return value

    def validate_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value

    def validate_email(self, value):
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return value.lower()

    def validate_username(self, value):
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("This username is already taken.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        password = validated_data.pop("password")
        request = self.context["request"]
        user = User(**validated_data, school=request.user.school, is_active=True, must_change_password=True, email_verified=False)
        user.set_password(password)
        user.save()
        transaction.on_commit(lambda: send_verification_email(user))
        return user
