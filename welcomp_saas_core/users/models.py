from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class CustomUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError(_("Email is required."))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("A superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("A superuser must have is_superuser=True."))

        return self.create_user(email, password, **extra_fields)


class CustomUser(AbstractUser):
    TENANT_ADMIN_ROLE = "tenant_admin"
    TENANT_MEMBER_ROLE = "tenant_member"
    PUBLIC_ADMIN_ROLE = "public_admin"

    ROLE_ALIASES = {
        "tenant_admin": "tenant_admin",
        "admin": "tenant_admin",
        "tenantadmin": "tenant_admin",
        "tenant_member": "tenant_member",
        "member": "tenant_member",
        "tenantmember": "tenant_member",
        "public_admin": "public_admin",
        "publicadmin": "public_admin",
        "public_admin_role": "public_admin",
    }

    ROLE_POLICY_MATRIX = {
        PUBLIC_ADMIN_ROLE: {
            "scope": "public",
            "tenant_required": False,
            "description": _("Platform administrator who is not bound to a tenant."),
        },
        TENANT_ADMIN_ROLE: {
            "scope": "tenant",
            "tenant_required": True,
            "description": _("Tenant administrator with write access to tenant resources."),
        },
        TENANT_MEMBER_ROLE: {
            "scope": "tenant",
            "tenant_required": True,
            "description": _("Tenant member with read access to tenant resources."),
        },
    }

    username = None
    email = models.EmailField(_("Email address"), unique=True)

    tenant = models.ForeignKey(
        settings.TENANT_MODEL,
        verbose_name=_("Tenant"),
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="users",
        help_text=_("The tenant this user belongs to.")
    )

    is_public_admin = models.BooleanField(
        verbose_name=_("Public administrator"),
        default=False,
        help_text=_("Allow access to the public admin site.")
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    @classmethod
    def normalize_role_name(cls, role_name):
        value = (role_name or "").strip().lower().replace("-", "_")
        return cls.ROLE_ALIASES.get(value, value)

    @classmethod
    def get_role_policy_matrix(cls):
        return dict(cls.ROLE_POLICY_MATRIX)

    @property
    def tenant_roles(self):
        if self.pk is None:
            return set()
        return set(self.groups.filter(name__in=[self.TENANT_ADMIN_ROLE, self.TENANT_MEMBER_ROLE]).values_list('name', flat=True))

    @property
    def is_tenant_admin(self):
        if self.is_superuser:
            return True
        return self.groups.filter(name=self.TENANT_ADMIN_ROLE).exists()

    @property
    def is_tenant_member(self):
        if self.is_superuser or self.is_tenant_admin:
            return True
        return self.groups.filter(name=self.TENANT_MEMBER_ROLE).exists() or self.tenant_id is not None

    def has_tenant_role(self, role_name):
        value = self.normalize_role_name(role_name)
        if not value:
            return False

        if value in {"tenant_admin", "admin"}:
            return self.is_tenant_admin
        if value in {"tenant_member", "member"}:
            return self.is_tenant_member
        if value in {"public_admin", "public_admin_role", "publicadmin"}:
            return bool(self.is_public_admin)
        if value == "superuser":
            return bool(self.is_superuser)

        return False

    def clean(self):
        super().clean()

        if self.is_superuser:
            return

        if self.is_public_admin and self.tenant_id is not None:
            raise ValidationError({
                "tenant": _("Public administrators cannot be associated with a tenant."),
                "is_public_admin": _("Public administrators cannot be associated with a tenant.")
            })

        tenant_roles = self.tenant_roles
        if self.tenant_id is None and tenant_roles:
            raise ValidationError({
                "tenant": _("Users with tenant roles must be associated with a tenant.")
            })

    def save(self, *args, **kwargs):
        self.clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.email