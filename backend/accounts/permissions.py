from django.conf import settings
from rest_framework.permissions import BasePermission


def platform_mfa_satisfied(user):
    is_platform_admin = (
        getattr(user, "is_superuser", False)
        or getattr(user, "role", None) == "super_admin"
    )
    return not (
        is_platform_admin
        and getattr(settings, "ZIMEDU_REQUIRE_PLATFORM_ADMIN_MFA", False)
        and not getattr(user, "mfa_enabled", False)
    )


def privileged_mfa_satisfied(user):
    """Apply role-specific MFA rollout policy consistently across API permissions."""
    role_settings = {
        "school_admin": "ZIMEDU_REQUIRE_SCHOOL_ADMIN_MFA",
        "finance_officer": "ZIMEDU_REQUIRE_FINANCE_OFFICER_MFA",
        "content_manager": "ZIMEDU_REQUIRE_CONTENT_MANAGER_MFA",
    }
    setting_name = role_settings.get(getattr(user, "role", None))
    if not setting_name:
        return platform_mfa_satisfied(user)
    return not (
        getattr(settings, setting_name, False)
        and not getattr(user, "mfa_enabled", False)
    )


class IsAuthenticatedAndPasswordChanged(BasePermission):
    message = "You must change your temporary password and satisfy your account's MFA policy before accessing this resource."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active
            and not getattr(user, "must_change_password", False)
            and privileged_mfa_satisfied(user)
        )


class IsPlatformAdministrator(BasePermission):
    message = "Platform administrator access is required."
    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active
            and not getattr(user, "must_change_password", False)
            and (user.is_superuser or getattr(user, "role", None) == "super_admin")
            and platform_mfa_satisfied(user)
        )


class IsApprovedSchoolMember(BasePermission):
    message = "An active account linked to an approved school and satisfying its MFA policy is required."

    def has_permission(self, request, view):
        user = request.user
        if (
            not user or not user.is_authenticated or not user.is_active
            or getattr(user, "must_change_password", False)
            or not privileged_mfa_satisfied(user)
        ):
            return False
        if user.is_superuser or getattr(user, "role", None) == "super_admin":
            return platform_mfa_satisfied(user)
        school = getattr(user, "school", None)
        return bool(school and school.status == "approved")


class IsSchoolObjectMember(BasePermission):
    message = "You do not have access to this school's records."

    def has_object_permission(self, request, view, obj):
        user = request.user
        if (
            not user or not user.is_authenticated or not user.is_active
            or getattr(user, "must_change_password", False)
            or not privileged_mfa_satisfied(user)
        ):
            return False
        if user.is_superuser or getattr(user, "role", None) == "super_admin":
            return platform_mfa_satisfied(user)
        obj_school = getattr(obj, "school", obj if obj.__class__.__name__ == "School" else None)
        return bool(obj_school and getattr(user, "school_id", None) == obj_school.pk)
