"""API views for organization management."""
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.models import RoleCode
from apps.organizations.models import Organization
from apps.organizations.serializers import OrganizationCreateSerializer, OrganizationSerializer
from apps.organizations.services import create_organization, update_organization
from common.exceptions import BusinessLogicError
from common.permissions import IsCompanyAdminOrSuperAdmin, IsSuperAdmin
from common.responses import success_response


@extend_schema_view(
    list=extend_schema(summary="List organizations", tags=["Organizations"]),
    retrieve=extend_schema(summary="Retrieve organization details", tags=["Organizations"]),
    create=extend_schema(summary="Create organization (Super Admin)", tags=["Organizations"]),
    partial_update=extend_schema(summary="Update organization", tags=["Organizations"]),
)
class OrganizationViewSet(viewsets.ModelViewSet):
    """Manage tenant organizations with strict role isolation."""

    queryset = Organization.objects.all()
    serializer_class = OrganizationSerializer
    search_fields = ["name", "slug", "email"]
    ordering_fields = ["name", "created_at"]
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_permissions(self):
        if self.action in {"create", "list"}:
            return [IsAuthenticated(), IsSuperAdmin()]
        if self.action in {"retrieve", "partial_update"}:
            return [IsAuthenticated(), IsCompanyAdminOrSuperAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if not user.is_authenticated:
            return Organization.objects.none()
        if user.is_super_admin:
            return Organization.objects.all()
        if user.organization_id:
            return Organization.objects.filter(id=user.organization_id)
        return Organization.objects.none()

    def get_serializer_class(self):
        if self.action == "create":
            return OrganizationCreateSerializer
        return OrganizationSerializer

    def create(self, request: Request, *args, **kwargs) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        org = create_organization(data=serializer.validated_data, actor=request.user, request=request)
        return success_response(
            data=OrganizationSerializer(org).data,
            status_code=status.HTTP_201_CREATED,
        )

    def retrieve(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        return success_response(data=OrganizationSerializer(instance).data)

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        instance = self.get_object()
        serializer = OrganizationSerializer(instance, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        # Non-super-admins cannot deactivate their own organization directly or alter slug
        data = dict(serializer.validated_data)
        if not request.user.is_super_admin:
            data.pop("is_active", None)
        org = update_organization(
            organization=instance,
            data=data,
            actor=request.user,
            request=request,
        )
        return success_response(data=OrganizationSerializer(org).data)

    @extend_schema(summary="Get or update current user's organization", tags=["Organizations"])
    @action(detail=False, methods=["get", "patch"], url_path="current")
    def current(self, request: Request) -> Response:
        """Return or update the authenticated user's active organization."""
        if not request.user.organization:
            raise BusinessLogicError("Current user is not assigned to an organization.")

        org = request.user.organization
        if request.method == "GET":
            return success_response(data=OrganizationSerializer(org).data)

        if not (request.user.is_super_admin or request.user.has_role(RoleCode.COMPANY_ADMIN)):
            self.permission_denied(request, message="Only Company Admins can update organization settings.")

        serializer = OrganizationSerializer(org, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        data.pop("is_active", None)
        updated = update_organization(organization=org, data=data, actor=request.user, request=request)
        return success_response(data=OrganizationSerializer(updated).data)
