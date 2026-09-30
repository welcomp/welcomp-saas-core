from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
try:
    from django.core.validators import DomainNameValidator
except ImportError:
    from django.core.validators import URLValidator

from django.db import connection, models, transaction
from django.utils.translation import gettext_lazy as _
from django_tenants.models import TenantMixin
from django_tenants.signals import post_schema_sync
from django_tenants.utils import get_public_schema_name, schema_exists

from .models import Client, Domain

User = get_user_model()
domain_name_validator = DomainNameValidator() if 'DomainNameValidator' in globals() else URLValidator()


class _SchemaCreationTracker:
    def __init__(self, schema_name):
        self.schema_name = schema_name
        self.created = False

    def __call__(self, execute, sql, params, many, context):
        result = execute(sql, params, many, context)
        expected = f'CREATE SCHEMA {connection.ops.quote_name(self.schema_name)}'.upper()
        if ' '.join(sql.split()).upper().startswith(expected):
            self.created = True
        return result


def _validate_domain_name(domain_name):
    value = domain_name if 'DomainNameValidator' in globals() else f'http://{domain_name}'
    domain_name_validator(value)


class TenantProvisioningError(Exception):
    def __init__(self, errors):
        self.errors = errors
        message = next(iter(next(iter(errors.values()))), _('Tenant provisioning failed.'))
        super().__init__(message)


def validate_tenant_provisioning(*, name, schema_name, domain_name, admin_email):
    errors = {}
    tenant = Client(name=name, schema_name=schema_name)
    domain = Domain(domain=domain_name, tenant=tenant, is_primary=True)
    normalized_email = User.objects.normalize_email(admin_email)

    for key, model_field, value, instance in (
        ('name', Client._meta.get_field('name'), name, tenant),
        ('schema_name', Client._meta.get_field('schema_name'), schema_name, tenant),
        ('domain_name', Domain._meta.get_field('domain'), domain_name, domain),
        ('admin_email', User._meta.get_field('email'), normalized_email, User()),
    ):
        try:
            model_field.clean(value, instance)
        except ValidationError as error:
            errors[key] = error.messages

    try:
        _validate_domain_name(domain_name)
    except ValidationError as error:
        errors.setdefault('domain_name', []).extend(error.messages)

    if 'schema_name' not in errors:
        if Client.objects.filter(schema_name=schema_name).exists() or schema_exists(schema_name):
            errors['schema_name'] = [_('Schema \'%(schema)s\' already exists.') % {'schema': schema_name}]

    if 'domain_name' not in errors and Domain.objects.filter(domain=domain_name).exists():
        errors['domain_name'] = [_('Domain \'%(domain)s\' already exists.') % {'domain': domain_name}]

    if 'admin_email' not in errors and User.objects.filter(email=normalized_email).exists():
        errors['admin_email'] = [
            _('A user with email \'%(email)s\' already exists.') % {'email': normalized_email}
        ]

    if errors:
        raise TenantProvisioningError(errors)

    return normalized_email


def provision_tenant(
    *,
    name,
    schema_name,
    domain_name,
    admin_email,
    admin_password,
    on_trial=True,
    paid_until=None,
    verbosity=1,
    progress_callback=None,
):
    if connection.schema_name != get_public_schema_name():
        raise TenantProvisioningError({
            '__all__': [_('Tenant provisioning must be performed from the public schema.')]
        })
    if not admin_password:
        raise TenantProvisioningError({
            'admin_password': [_('The password cannot be empty.')]
        })

    normalized_email = validate_tenant_provisioning(
        name=name,
        schema_name=schema_name,
        domain_name=domain_name,
        admin_email=admin_email,
    )

    tenant = None
    tenant_record_created = False
    schema_created = False
    schema_tracker = _SchemaCreationTracker(schema_name)

    try:
        with transaction.atomic():
            normalized_email = validate_tenant_provisioning(
                name=name,
                schema_name=schema_name,
                domain_name=domain_name,
                admin_email=normalized_email,
            )

            if progress_callback:
                progress_callback('tenant_creating', {'name': name, 'schema': schema_name})

            tenant = Client(
                schema_name=schema_name,
                name=name,
                on_trial=on_trial,
                paid_until=paid_until,
            )
            models.Model.save(tenant, force_insert=True)
            tenant_record_created = True

        try:
            with connection.execute_wrapper(schema_tracker):
                schema_result = tenant.create_schema(check_if_exists=True, verbosity=verbosity)
        finally:
            schema_created = schema_tracker.created

        if schema_result is False:
            raise TenantProvisioningError({
                'schema_name': [_('Schema \'%(schema)s\' already exists.') % {'schema': schema_name}]
            })
        if not schema_created:
            raise TenantProvisioningError({
                '__all__': [_('Tenant provisioning failed. No resources were created.')]
            })

        post_schema_sync.send(sender=TenantMixin, tenant=tenant.serializable_fields())

        with transaction.atomic():
            domain = Domain.objects.create(
                domain=domain_name,
                tenant=tenant,
                is_primary=True,
            )
            if progress_callback:
                progress_callback('domain_created', {'domain': domain.domain})

            admin_user = User.objects.create_user(
                email=normalized_email,
                password=admin_password,
                tenant=tenant,
                is_staff=True,
            )
            if progress_callback:
                progress_callback('admin_created', {'email': normalized_email, 'name': tenant.name})

            connection.set_tenant(tenant)
            if progress_callback:
                progress_callback('tenant_schema_selected', {'schema': schema_name})

            admin_group, admin_group_created = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
            operator_group, operator_group_created = Group.objects.get_or_create(name=User.TENANT_OPERATOR_ROLE)
            viewer_group, viewer_group_created = Group.objects.get_or_create(name=User.TENANT_VIEWER_ROLE)
            member_group, member_group_created = Group.objects.get_or_create(name=User.TENANT_MEMBER_ROLE)

            content_types = ContentType.objects.filter(
                app_label='users',
                model='customuser',
            ) | ContentType.objects.filter(
                app_label='auth',
                model='group',
            )
            admin_group.permissions.set(Permission.objects.filter(content_type__in=content_types))
            if progress_callback:
                progress_callback('admin_permissions_assigned', {'group': User.TENANT_ADMIN_ROLE})

            admin_user.groups.add(admin_group, member_group)
            if progress_callback:
                progress_callback('user_groups_assigned', {
                    'email': normalized_email,
                    'admin_group': User.TENANT_ADMIN_ROLE,
                    'member_group': User.TENANT_MEMBER_ROLE,
                })

            connection.set_schema_to_public()
            if progress_callback:
                progress_callback('public_schema_restored', {})

        return tenant, domain, admin_user
    except TenantProvisioningError:
        if tenant_record_created:
            _remove_provisioned_tenant(tenant, schema_created)
        raise
    except Exception:
        if tenant_record_created:
            _remove_provisioned_tenant(tenant, schema_created)
        raise TenantProvisioningError({
            '__all__': [_('Tenant provisioning failed. No resources were created.')]
        }) from None
    finally:
        connection.set_schema_to_public()


def _remove_provisioned_tenant(tenant, schema_created):
    connection.set_schema_to_public()
    with transaction.atomic():
        if schema_created and schema_exists(tenant.schema_name):
            quoted_schema = connection.ops.quote_name(tenant.schema_name)
            with connection.cursor() as cursor:
                cursor.execute(f'DROP SCHEMA {quoted_schema} CASCADE')
        Domain.objects.filter(tenant_id=tenant.pk).delete()
        User.objects.filter(tenant_id=tenant.pk).delete()
        models.Model.delete(tenant, using=connection.alias)