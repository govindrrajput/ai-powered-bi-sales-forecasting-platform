"""Views for authentication, profile management, and organization user RBAC."""
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer

from apps.accounts.models import Role
from apps.accounts.serializers import (
    AuthResponseSerializer,
    ChangePasswordSerializer,
    DetailMessageSerializer,
    LoginSerializer,
    LogoutSerializer,
    OrgUserCreateSerializer,
    OrgUserUpdateSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    RoleSerializer,
    TokenPairSerializer,
    UserRoleAssignSerializer,
    UserSummarySerializer,
)
from apps.accounts.services import (
    assign_user_roles,
    authenticate_user,
    change_user_password,
    confirm_password_reset,
    create_org_user,
    ensure_default_roles,
    logout_user,
    register_organization_and_admin,
    request_password_reset,
)
from apps.audit.services import record_audit_log
from apps.organizations.models import Organization
from common.exceptions import BusinessLogicError
from common.permissions import IsCompanyAdminOrSuperAdmin, IsManagerOrAbove
from common.responses import success_response

User = get_user_model()


class RegisterView(APIView):
    """Register a new organization and its initial Company Admin."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=RegisterSerializer, responses={201: AuthResponseSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = register_organization_and_admin(
            **serializer.validated_data,
            request=request,
        )
        return success_response(
            data={"user": UserSummarySerializer(user).data, "tokens": tokens},
            status_code=status.HTTP_201_CREATED,
        )


class LoginView(APIView):
    """Authenticate via email & password and obtain JWT tokens."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    def get_authenticate_header(self, request: Request) -> str:
        return 'Bearer realm="api"'

    @extend_schema(request=LoginSerializer, responses={200: AuthResponseSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = authenticate_user(
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
            request=request,
        )
        return success_response(
            data={"user": UserSummarySerializer(user).data, "tokens": tokens},
        )


class RefreshTokenView(APIView):
    """Rotate JWT refresh token and issue a fresh access token."""

    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(request=TokenRefreshSerializer, responses={200: TokenPairSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = TokenRefreshSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise BusinessLogicError("Invalid or expired refresh token.") from exc
        return success_response(data=serializer.validated_data)


class LogoutView(APIView):
    """Blacklist refresh token to invalidate the session."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=LogoutSerializer, responses={200: DetailMessageSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        logout_user(
            refresh_token=serializer.validated_data["refresh"],
            user=request.user,
            request=request,
        )
        return success_response(data={"detail": "Successfully logged out."})


class PasswordResetRequestView(APIView):
    """Request a password reset email."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetRequestSerializer, responses={200: DetailMessageSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        request_password_reset(email=serializer.validated_data["email"], request=request)
        return success_response(
            data={"detail": "If an account with that email exists, a reset link has been sent."}
        )


class PasswordResetConfirmView(APIView):
    """Confirm password reset using uid and token."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "auth"

    @extend_schema(request=PasswordResetConfirmSerializer, responses={200: DetailMessageSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        confirm_password_reset(
            uidb64=serializer.validated_data["uid"],
            token=serializer.validated_data["token"],
            new_password=serializer.validated_data["new_password"],
            request=request,
        )
        return success_response(data={"detail": "Password has been reset successfully."})


class ProfileView(APIView):
    """View or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(responses={200: UserSummarySerializer}, tags=["Auth"])
    def get(self, request: Request) -> Response:
        return success_response(data=UserSummarySerializer(request.user).data)

    @extend_schema(request=ProfileUpdateSerializer, responses={200: UserSummarySerializer}, tags=["Auth"])
    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return success_response(data=UserSummarySerializer(request.user).data)


class ChangePasswordView(APIView):
    """Update password for the currently authenticated user."""

    permission_classes = [IsAuthenticated]

    @extend_schema(request=ChangePasswordSerializer, responses={200: DetailMessageSerializer}, tags=["Auth"])
    def post(self, request: Request) -> Response:
        serializer = ChangePasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        change_user_password(
            user=request.user,
            current_password=serializer.validated_data["current_password"],
            new_password=serializer.validated_data["new_password"],
            request=request,
        )
        return success_response(data={"detail": "Password updated successfully."})


class RoleListView(APIView):
    """List available RBAC roles."""

    permission_classes = [IsAuthenticated, IsManagerOrAbove]

    @extend_schema(responses={200: RoleSerializer(many=True)}, tags=["Users & Roles"])
    def get(self, request: Request) -> Response:
        ensure_default_roles()
        roles = Role.objects.all()
        return success_response(data=RoleSerializer(roles, many=True).data)


@extend_schema_view(
    list=extend_schema(summary="List organization users", tags=["Users & Roles"]),
    retrieve=extend_schema(summary="Retrieve user details", tags=["Users & Roles"]),
    create=extend_schema(summary="Create organization user", tags=["Users & Roles"]),
    partial_update=extend_schema(summary="Update organization user", tags=["Users & Roles"]),
)
class UserViewSet(viewsets.ModelViewSet):
    """Organization-scoped user and role management."""

    serializer_class = UserSummarySerializer
    search_fields = ["email", "first_name", "last_name", "job_title"]
    ordering_fields = ["created_at", "email", "first_name"]
    http_method_names = ["get", "post", "patch", "put", "head", "options"]

    def get_permissions(self):
        if self.action in {"create", "partial_update", "roles"}:
            return [IsAuthenticated(), IsCompanyAdminOrSuperAdmin()]
        return [IsAuthenticated(), IsManagerOrAbove()]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return User.objects.none()
        qs = User.objects.select_related("organization").prefetch_related("user_roles__role")
        if user.is_super_admin:
            return qs
        if user.organization_id:
            return qs.filter(organization_id=user.organization_id)
        return User.objects.none()

    def get_serializer_class(self):
        if self.action == "create":
            return OrgUserCreateSerializer
        if self.action == "partial_update":
            return OrgUserUpdateSerializer
        if self.action == "roles":
            return UserRoleAssignSerializer
        return UserSummarySerializer

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        role_codes = data.pop("roles")
        target_org_id = data.pop("organization_id", None)

        if request.user.is_super_admin and target_org_id:
            org = get_object_or_404(Organization, pk=target_org_id)
        else:
            org = request.user.organization

        user = create_org_user(
            organization=org,
            data=data,
            role_codes=role_codes,
            actor=request.user,
            request=request,
        )
        return success_response(
            data=UserSummarySerializer(user).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        return success_response(data=UserSummarySerializer(instance).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = OrgUserUpdateSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        if instance.id == request.user.id and serializer.validated_data.get("is_active") is False:
            raise BusinessLogicError("You cannot deactivate your own account.")

        serializer.save()
        record_audit_log(
            action="USER_UPDATED",
            resource_type="User",
            resource_id=str(instance.id),
            organization=instance.organization,
            actor=request.user,
            changes=serializer.validated_data,
            request=request,
        )
        return success_response(data=UserSummarySerializer(instance).data)

    @extend_schema(request=UserRoleAssignSerializer, responses={200: UserSummarySerializer}, tags=["Users & Roles"])
    @action(detail=True, methods=["put"], url_path="roles")
    def roles(self, request: Request, pk=None) -> Response:
        """Replace roles for a user within the organization."""
        target_user = self.get_object()
        serializer = UserRoleAssignSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated_user = assign_user_roles(
            target_user=target_user,
            role_codes=serializer.validated_data["roles"],
            actor=request.user,
            request=request,
        )
        return success_response(data=UserSummarySerializer(updated_user).data)
