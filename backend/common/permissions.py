"""Role-based and organization-scoped DRF permission classes."""
from rest_framework.permissions import SAFE_METHODS, BasePermission

from apps.accounts.models import RoleCode


class BaseRolePermission(BasePermission):
    """Base permission verifying active authentication, active org, and role membership."""

    allowed_roles: tuple[str, ...] = ()

    def has_permission(self, request, view) -> bool:
        user = request.user
        if not user or not user.is_authenticated or not user.is_active:
            return False

        if user.is_super_admin:
            return True

        if not user.organization_id or not user.organization.is_active:
            return False

        return user.has_role(*self.allowed_roles)

    def has_object_permission(self, request, view, obj) -> bool:
        user = request.user
        if user.is_super_admin:
            return True
        obj_org_id = getattr(obj, "organization_id", None)
        if obj_org_id is not None:
            return obj_org_id == user.organization_id
        return True


class IsSuperAdmin(BaseRolePermission):
    """Allows access strictly to Super Admins."""

    allowed_roles = (RoleCode.SUPER_ADMIN,)


class IsCompanyAdminOrSuperAdmin(BaseRolePermission):
    """Allows access to Company Admins (within their org) and Super Admins."""

    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.COMPANY_ADMIN)


class IsManagerOrAbove(BaseRolePermission):
    """Allows access to Super Admins, Company Admins, and Managers."""

    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.COMPANY_ADMIN, RoleCode.MANAGER)


class IsOperationalUser(BaseRolePermission):
    """Allows access to operational staff (Employee, Manager, Company Admin, Super Admin)."""

    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.COMPANY_ADMIN,
        RoleCode.MANAGER,
        RoleCode.EMPLOYEE,
    )


class IsAnyOrgRoleReadOnlyOrManagerWrite(BaseRolePermission):
    """Any org role (including Business Analyst & Employee) can read; Manager+ can write."""

    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.COMPANY_ADMIN,
        RoleCode.MANAGER,
        RoleCode.EMPLOYEE,
        RoleCode.BUSINESS_ANALYST,
    )

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS:
            return True
        if request.user.is_super_admin:
            return True
        return request.user.has_role(RoleCode.COMPANY_ADMIN, RoleCode.MANAGER)


class IsAuditViewer(BaseRolePermission):
    """Allows read access to audit logs for Company Admin, Business Analyst, and Super Admin."""

    allowed_roles = (RoleCode.SUPER_ADMIN, RoleCode.COMPANY_ADMIN, RoleCode.BUSINESS_ANALYST)


class IsAnalyticsViewer(BaseRolePermission):
    """Allows BI & forecasting access for Business Analyst, Manager, Company Admin, Super Admin."""

    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.COMPANY_ADMIN,
        RoleCode.MANAGER,
        RoleCode.BUSINESS_ANALYST,
    )


class IsOperationalWriteOrAnalystReadOnly(BaseRolePermission):
    """Operational roles can read/write; Business Analyst can read."""

    allowed_roles = (
        RoleCode.SUPER_ADMIN,
        RoleCode.COMPANY_ADMIN,
        RoleCode.MANAGER,
        RoleCode.EMPLOYEE,
        RoleCode.BUSINESS_ANALYST,
    )

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False
        if request.method in SAFE_METHODS or request.user.is_super_admin:
            return True
        return request.user.has_role(RoleCode.COMPANY_ADMIN, RoleCode.MANAGER, RoleCode.EMPLOYEE)
