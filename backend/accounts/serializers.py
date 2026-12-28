from django.contrib.auth import authenticate, get_user_model, password_validation
from django.contrib.auth.hashers import check_password
from rest_framework import serializers

User = get_user_model()

class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        identifier = attrs["identifier"].strip()
        user = User.objects.filter(email__iexact=identifier).first()
        if user is None:
            user = User.objects.filter(username__iexact=identifier).first()
        if user and user.check_password(attrs["password"]):
            if not user.email_verified:
                raise serializers.ValidationError({"detail": "Please verify your email address before signing in. You can request a new verification link."})
            if not user.is_active:
                raise serializers.ValidationError({"detail": "This account is not active. If your school registration is pending, please wait for platform approval."})
            if not user.is_superuser and user.role != User.Role.SUPER_ADMIN:
                if not user.school or user.school.status != "approved":
                    raise serializers.ValidationError({"detail": "Your school has not yet been approved."})
        username = user.username if user else identifier
        authenticated = authenticate(
            request=self.context.get("request"),
            username=username,
            password=attrs["password"],
        )
        if not authenticated:
            raise serializers.ValidationError({"detail": "Invalid sign-in details."})
        if not authenticated.email_verified:
            raise serializers.ValidationError({"detail": "Please verify your email address before signing in. You can request a new verification link."})
        if not authenticated.is_active:
            raise serializers.ValidationError({"detail": "This account is not active. If your school is awaiting approval, please contact the platform administrator."})
        school = getattr(authenticated, "school", None)
        if authenticated.role != User.Role.SUPER_ADMIN and not authenticated.is_superuser:
            if not school or school.status != "approved":
                raise serializers.ValidationError({"detail": "Your school has not yet been approved."})
        attrs["user"] = authenticated
        return attrs

class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, trim_whitespace=False)
    new_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate_new_password(self, value):
        password_validation.validate_password(value, self.context["request"].user)
        return value

    def validate(self, attrs):
        if not check_password(attrs["current_password"], self.context["request"].user.password):
            raise serializers.ValidationError({"current_password": "Current password is incorrect."})
        if attrs["current_password"] == attrs["new_password"]:
            raise serializers.ValidationError({"new_password": "Choose a password different from your current password."})
        return attrs

class UserProfileSerializer(serializers.ModelSerializer):
    school_name = serializers.CharField(source="school.name", read_only=True, default=None)
    school_status = serializers.CharField(source="school.status", read_only=True, default=None)
    role_label = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "first_name", "last_name", "phone_number",
                  "role", "role_label", "school", "school_name", "school_status",
                  "must_change_password", "date_joined")
        read_only_fields = fields
