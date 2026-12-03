"""Serializers for authentication, user profiles, and RBAC."""
from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.accounts.models import Role, RoleCode

User = get_user_model()


class RoleSerializer(serializers.ModelSerializer):
    """Serializer for role metadata."""

    class Meta:
        model = Role
        fields = ["id", "code", "name", "description"]


class UserSummarySerializer(serializers.ModelSerializer):
    """Safe user representation including organization and role codes."""

    roles = serializers.SerializerMethodField()
    organization_name = serializers.CharField(source="organization.name", read_only=True, default=None)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "phone",
            "job_title",
            "organization",
            "organization_name",
            "roles",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "email", "organization", "roles", "created_at", "updated_at"]

    def get_roles(self, obj: User) -> list[str]:
        return sorted(obj.get_role_codes())


class RegisterSerializer(serializers.Serializer):
    """Registration payload creating a new organization and Company Admin."""

    organization_name = serializers.CharField(max_length=150)
    currency = serializers.CharField(max_length=10, default="USD")
    timezone = serializers.CharField(max_length=50, default="UTC")
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)


class LoginSerializer(serializers.Serializer):
    """Email & password login payload."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class LogoutSerializer(serializers.Serializer):
    """Refresh token blacklist payload."""

    refresh = serializers.CharField()


class PasswordResetRequestSerializer(serializers.Serializer):
    """Password reset email request payload."""

    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Password reset confirmation payload."""

    uid = serializers.CharField()
    token = serializers.CharField()
    new_password = serializers.CharField(write_only=True, min_length=8)


class ChangePasswordSerializer(serializers.Serializer):
    """Authenticated user password change payload."""

    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)


class ProfileUpdateSerializer(serializers.ModelSerializer):
    """Editable profile fields for /auth/me/."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "job_title"]


class OrgUserCreateSerializer(serializers.Serializer):
    """Admin payload for creating a user inside an organization."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    job_title = serializers.CharField(max_length=100, required=False, allow_blank=True, default="")
    roles = serializers.ListField(
        child=serializers.ChoiceField(choices=RoleCode.choices),
        allow_empty=False,
    )
    organization_id = serializers.UUIDField(required=False, allow_null=True)


class OrgUserUpdateSerializer(serializers.ModelSerializer):
    """Admin payload for updating user metadata or active status."""

    class Meta:
        model = User
        fields = ["first_name", "last_name", "phone", "job_title", "is_active"]


class UserRoleAssignSerializer(serializers.Serializer):
    """Payload to assign roles to a user."""

    roles = serializers.ListField(
        child=serializers.ChoiceField(choices=RoleCode.choices),
        allow_empty=False,
    )


class TokenPairSerializer(serializers.Serializer):
    """JWT refresh & access token response schema."""

    refresh = serializers.CharField()
    access = serializers.CharField()


class AuthResponseSerializer(serializers.Serializer):
    """Auth response containing user profile and JWT tokens."""

    user = UserSummarySerializer()
    tokens = TokenPairSerializer()


class DetailMessageSerializer(serializers.Serializer):
    """Standard detail message response."""

    detail = serializers.CharField()
