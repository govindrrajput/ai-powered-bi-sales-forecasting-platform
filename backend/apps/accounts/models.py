"""User, Role, and UserRole models for multi-tenant RBAC."""
import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.db import models

from common.models import BaseModel


class RoleCode(models.TextChoices):
    """Canonical system role codes."""

    SUPER_ADMIN = "SUPER_ADMIN", "Super Admin"
    COMPANY_ADMIN = "COMPANY_ADMIN", "Company Admin"
    MANAGER = "MANAGER", "Manager"
    EMPLOYEE = "EMPLOYEE", "Employee"
    BUSINESS_ANALYST = "BUSINESS_ANALYST", "Business Analyst"


class Role(BaseModel):
    """Role definition mapped to permissions."""

    code = models.CharField(max_length=32, choices=RoleCode.choices, unique=True)
    name = models.CharField(max_length=64)
    description = models.TextField(blank=True)
    permissions = models.JSONField(default=list, blank=True)

    class Meta(BaseModel.Meta):
        db_table = "roles"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class UserManager(BaseUserManager):
    """Custom manager for email-authenticated users."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra_fields):
        if not email:
            raise ValueError("The email address must be set.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email: str, password: str | None = None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Platform user identified by email and scoped to an organization."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    phone = models.CharField(max_length=30, blank=True)
    job_title = models.CharField(max_length=100, blank=True)
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="users",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    class Meta:
        db_table = "users"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "is_active"]),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def get_role_codes(self) -> set[str]:
        """Return active role codes for this user within their organization."""
        if self.is_superuser:
            codes = {RoleCode.SUPER_ADMIN}
        else:
            codes = set()
        qs = self.user_roles.select_related("role")
        if self.organization_id:
            qs = qs.filter(models.Q(organization_id=self.organization_id) | models.Q(organization__isnull=True))
        codes.update(qs.values_list("role__code", flat=True))
        return codes

    def has_role(self, *role_codes: str) -> bool:
        """Check whether the user holds at least one of the specified roles."""
        user_codes = self.get_role_codes()
        return any(code in user_codes for code in role_codes)

    @property
    def is_super_admin(self) -> bool:
        return self.is_superuser or self.has_role(RoleCode.SUPER_ADMIN)


class UserRole(BaseModel):
    """Join table assigning roles to users within an organization."""

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="user_roles")
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="user_roles")
    organization = models.ForeignKey(
        "organizations.Organization",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="user_roles",
    )
    assigned_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="roles_assigned",
    )

    class Meta(BaseModel.Meta):
        db_table = "user_roles"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "role", "organization"],
                name="uniq_user_role_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user.email} -> {self.role.code}"
