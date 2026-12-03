"""Service layer for authentication, registration, password reset, and RBAC."""
from typing import Any

from django.conf import settings
from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework.exceptions import AuthenticationFailed, PermissionDenied
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import Role, RoleCode, UserRole
from apps.audit.services import record_audit_log
from apps.organizations.services import create_organization
from common.exceptions import BusinessLogicError

User = get_user_model()

ROLE_SEED_DEFINITIONS = [
    (RoleCode.SUPER_ADMIN, "Super Admin", "Full platform-wide administration across organizations."),
    (RoleCode.COMPANY_ADMIN, "Company Admin", "Full administrative control within a single organization."),
    (RoleCode.MANAGER, "Manager", "Manage products, inventory, suppliers, customers, and orders."),
    (RoleCode.EMPLOYEE, "Employee", "Operational access for orders, customers, and inventory lookup."),
    (RoleCode.BUSINESS_ANALYST, "Business Analyst", "Read-only operations with full BI analytics, forecasting, and reports."),
]


def ensure_default_roles() -> dict[str, Role]:
    """Ensure all canonical system roles exist in the database."""
    roles: dict[str, Role] = {}
    for code, name, description in ROLE_SEED_DEFINITIONS:
        role, _ = Role.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description},
        )
        roles[code] = role
    return roles


def issue_jwt_tokens(user: User) -> dict[str, str]:
    """Generate JWT refresh and access tokens enriched with organization and role claims."""
    refresh = RefreshToken.for_user(user)
    refresh["email"] = user.email
    refresh["organization_id"] = str(user.organization_id) if user.organization_id else None
    refresh["roles"] = sorted(user.get_role_codes())
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


@transaction.atomic
def register_organization_and_admin(
    *,
    organization_name: str,
    email: str,
    password: str,
    first_name: str,
    last_name: str,
    currency: str = "USD",
    timezone: str = "UTC",
    request=None,
) -> tuple[User, dict[str, str]]:
    """Register a new tenant organization and its initial Company Admin user."""
    normalized_email = email.strip().lower()
    if User.objects.filter(email=normalized_email).exists():
        raise BusinessLogicError("A user with this email address already exists.")

    validate_password(password)
    roles = ensure_default_roles()

    org = create_organization(
        data={
            "name": organization_name,
            "currency": currency,
            "timezone": timezone,
        },
        request=request,
    )

    user = User.objects.create_user(
        email=normalized_email,
        password=password,
        first_name=first_name,
        last_name=last_name,
        organization=org,
    )

    UserRole.objects.create(
        user=user,
        role=roles[RoleCode.COMPANY_ADMIN],
        organization=org,
        assigned_by=user,
    )

    record_audit_log(
        action="USER_REGISTERED",
        resource_type="User",
        resource_id=str(user.id),
        organization=org,
        actor=user,
        changes={"email": user.email, "role": RoleCode.COMPANY_ADMIN},
        request=request,
    )

    tokens = issue_jwt_tokens(user)
    return user, tokens


def authenticate_user(*, email: str, password: str, request=None) -> tuple[User, dict[str, str]]:
    """Verify credentials, enforce active user/org checks, and return JWT tokens."""
    normalized_email = email.strip().lower()
    user = authenticate(request=request, username=normalized_email, password=password)
    if user is None:
        raise AuthenticationFailed("Invalid email or password.")
    if not user.is_active:
        raise AuthenticationFailed("User account is deactivated.")
    if user.organization and not user.organization.is_active:
        raise AuthenticationFailed("Your organization account is inactive.")

    tokens = issue_jwt_tokens(user)
    record_audit_log(
        action="USER_LOGIN",
        resource_type="User",
        resource_id=str(user.id),
        organization=user.organization,
        actor=user,
        changes={"email": user.email},
        request=request,
    )
    return user, tokens


def logout_user(*, refresh_token: str, user: User | None = None, request=None) -> None:
    """Blacklist the provided refresh token on logout."""
    try:
        token = RefreshToken(refresh_token)
        token.blacklist()
    except TokenError as exc:
        raise BusinessLogicError("Invalid or expired refresh token.") from exc

    if user and user.is_authenticated:
        record_audit_log(
            action="USER_LOGOUT",
            resource_type="User",
            resource_id=str(user.id),
            organization=user.organization,
            actor=user,
            request=request,
        )


def request_password_reset(*, email: str, request=None) -> None:
    """Send password reset link if an active user exists for the email."""
    normalized_email = email.strip().lower()
    user = User.objects.filter(email=normalized_email, is_active=True).first()
    if not user:
        return

    uid = urlsafe_base64_encode(force_bytes(user.pk))
    token = default_token_generator.make_token(user)
    frontend_url = getattr(settings, "FRONTEND_URL", "http://localhost:5173").rstrip("/")
    reset_url = f"{frontend_url}/reset-password?uid={uid}&token={token}"

    send_mail(
        subject="Password Reset Request - BI & Forecasting Platform",
        message=(
            f"Hello {user.first_name},\n\n"
            f"Use the following link to reset your password:\n{reset_url}\n\n"
            f"Reset parameters (if using API directly): uid={uid}, token={token}\n\n"
            "If you did not request this, please ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )

    record_audit_log(
        action="PASSWORD_RESET_REQUESTED",
        resource_type="User",
        resource_id=str(user.id),
        organization=user.organization,
        actor=user,
        request=request,
    )


@transaction.atomic
def confirm_password_reset(*, uidb64: str, token: str, new_password: str, request=None) -> None:
    """Validate reset token and update the user's password."""
    try:
        user_id = force_str(urlsafe_base64_decode(uidb64))
        user = User.objects.get(pk=user_id, is_active=True)
    except (TypeError, ValueError, OverflowError, User.DoesNotExist) as exc:
        raise BusinessLogicError("Invalid password reset link.") from exc

    if not default_token_generator.check_token(user, token):
        raise BusinessLogicError("Password reset token is invalid or expired.")

    validate_password(new_password, user=user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])

    record_audit_log(
        action="PASSWORD_RESET_COMPLETED",
        resource_type="User",
        resource_id=str(user.id),
        organization=user.organization,
        actor=user,
        request=request,
    )


@transaction.atomic
def change_user_password(*, user: User, current_password: str, new_password: str, request=None) -> None:
    """Change password for an authenticated user after verifying current password."""
    if not user.check_password(current_password):
        raise BusinessLogicError("Current password is incorrect.")
    validate_password(new_password, user=user)
    user.set_password(new_password)
    user.save(update_fields=["password", "updated_at"])

    record_audit_log(
        action="PASSWORD_CHANGED",
        resource_type="User",
        resource_id=str(user.id),
        organization=user.organization,
        actor=user,
        request=request,
    )


def _validate_assignable_roles(role_codes: list[str], actor: User) -> list[Role]:
    if not role_codes:
        raise BusinessLogicError("At least one role code must be provided.")
    if RoleCode.SUPER_ADMIN in role_codes and not actor.is_super_admin:
        raise PermissionDenied("Only a Super Admin can assign the SUPER_ADMIN role.")

    roles_map = ensure_default_roles()
    invalid = [code for code in role_codes if code not in roles_map]
    if invalid:
        raise BusinessLogicError(f"Unknown role code(s): {', '.join(invalid)}")
    return [roles_map[code] for code in dict.fromkeys(role_codes)]


@transaction.atomic
def create_org_user(
    *,
    organization,
    data: dict[str, Any],
    role_codes: list[str],
    actor: User,
    request=None,
) -> User:
    """Create a user inside the target organization and assign initial roles."""
    if organization is None:
        raise BusinessLogicError("Target organization is required.")

    normalized_email = data["email"].strip().lower()
    if User.objects.filter(email=normalized_email).exists():
        raise BusinessLogicError("A user with this email already exists.")

    roles = _validate_assignable_roles(role_codes, actor)
    validate_password(data["password"])

    user = User.objects.create_user(
        email=normalized_email,
        password=data["password"],
        first_name=data["first_name"],
        last_name=data["last_name"],
        phone=data.get("phone", ""),
        job_title=data.get("job_title", ""),
        organization=organization,
    )

    for role in roles:
        UserRole.objects.create(
            user=user,
            role=role,
            organization=organization,
            assigned_by=actor,
        )

    record_audit_log(
        action="USER_CREATED",
        resource_type="User",
        resource_id=str(user.id),
        organization=organization,
        actor=actor,
        changes={"email": user.email, "roles": [r.code for r in roles]},
        request=request,
    )
    return user


@transaction.atomic
def assign_user_roles(
    *,
    target_user: User,
    role_codes: list[str],
    actor: User,
    request=None,
) -> User:
    """Replace organization roles for target_user after verifying tenant isolation."""
    if not actor.is_super_admin and target_user.organization_id != actor.organization_id:
        raise PermissionDenied("Cannot modify roles for a user outside your organization.")

    roles = _validate_assignable_roles(role_codes, actor)
    old_roles = sorted(target_user.get_role_codes())

    if target_user.id == actor.id and RoleCode.COMPANY_ADMIN in old_roles and RoleCode.COMPANY_ADMIN not in role_codes:
        raise BusinessLogicError("You cannot remove your own Company Admin role.")

    UserRole.objects.filter(user=target_user, organization=target_user.organization).delete()
    for role in roles:
        UserRole.objects.create(
            user=target_user,
            role=role,
            organization=target_user.organization,
            assigned_by=actor,
        )

    record_audit_log(
        action="USER_ROLES_UPDATED",
        resource_type="User",
        resource_id=str(target_user.id),
        organization=target_user.organization,
        actor=actor,
        changes={"old_roles": old_roles, "new_roles": [r.code for r in roles]},
        request=request,
    )
    return target_user
