import getpass
from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext as _
from django.db import connection, transaction
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth import get_user_model
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()

class Command(BaseCommand):
    help = _('Create a tenant, domain, first administrator, groups, and permissions.')

    def add_arguments(self, parser):
        parser.add_argument('--schema', required=True, help=_('Schema name for the new tenant.'))
        parser.add_argument('--name', required=True, help=_('Public name of the tenant.'))
        parser.add_argument('--domain', required=True, help=_('Primary domain for the tenant.'))
        parser.add_argument('--admin_email', required=True, help=_('Email address for the tenant administrator.'))

    def handle(self, *args, **options):
        schema_name = options['schema']
        name = options['name']
        domain_name = options['domain']
        admin_email = options['admin_email']

        admin_password = getpass.getpass(
            _("Enter the password for user '%(email)s': ") % {'email': admin_email}
        )
        if not admin_password:
            raise CommandError(_("The password cannot be empty."))

        try:
            with transaction.atomic():
                if Client.objects.filter(schema_name=schema_name).exists():
                    raise CommandError(_("Schema '%(schema)s' already exists.") % {'schema': schema_name})

                self.stdout.write(self.style.SUCCESS(
                    _("Creating tenant '%(name)s' with schema '%(schema)s'...")
                    % {'name': name, 'schema': schema_name}
                ))
                tenant = Client.objects.create(schema_name=schema_name, name=name)

                if Domain.objects.filter(domain=domain_name).exists():
                    raise CommandError(_("Domain '%(domain)s' already exists.") % {'domain': domain_name})
                
                Domain.objects.create(domain=domain_name, tenant=tenant, is_primary=True)
                self.stdout.write(self.style.SUCCESS(
                    _("Domain '%(domain)s' created and linked.") % {'domain': domain_name}
                ))


                # Crea el usuario en el esquema público y lo asocia con el tenant.
                if User.objects.filter(email=admin_email).exists():
                    # El correo debe ser único en la tabla compartida de usuarios.
                    raise CommandError(_("A user with email '%(email)s' already exists.") % {'email': admin_email})

                admin_user = User.objects.create_user(
                    email=admin_email, 
                    password=admin_password, 
                    tenant=tenant
                )
                admin_user.is_staff = True
                admin_user.save()
                self.stdout.write(self.style.SUCCESS(
                    _("Administrator '%(email)s' created and linked to tenant '%(name)s'.")
                    % {'email': admin_email, 'name': name}
                ))

                # Cambia al esquema del tenant para crear sus grupos y permisos.
                try:
                    connection.set_tenant(tenant)
                    self.stdout.write(self.style.SUCCESS(
                        _("Switching to schema '%(schema)s' to create groups and permissions...")
                        % {'schema': schema_name}
                    ))

                    # Asigna los permisos dentro del esquema del tenant.
                    admin_group, _ = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
                    Group.objects.get_or_create(name=User.TENANT_OPERATOR_ROLE)
                    Group.objects.get_or_create(name=User.TENANT_VIEWER_ROLE)
                    member_group, _ = Group.objects.get_or_create(name=User.TENANT_MEMBER_ROLE)

                    # Asigna permisos al grupo guardado en el esquema del tenant.
                    content_types = ContentType.objects.filter(
                        app_label='users',
                        model='customuser'
                    )
                    content_types = content_types | ContentType.objects.filter(
                        app_label='auth',
                        model='group'
                    )
                    permissions = Permission.objects.filter(content_type__in=content_types)
                    admin_group.permissions.set(permissions)
                    self.stdout.write(self.style.SUCCESS(
                        _("Administrator permissions assigned to group '%(group)s'.")
                        % {'group': User.TENANT_ADMIN_ROLE}
                    ))

                    # Django administra esta relación entre esquemas de usuario y grupo.
                    admin_user.groups.add(admin_group, member_group)
                    self.stdout.write(self.style.SUCCESS(
                        _("User '%(email)s' added to tenant groups '%(admin_group)s' and '%(member_group)s'.")
                        % {
                            'email': admin_email,
                            'admin_group': User.TENANT_ADMIN_ROLE,
                            'member_group': User.TENANT_MEMBER_ROLE,
                        }
                    ))

                finally:
                    connection.set_schema_to_public()
                    self.stdout.write(self.style.SUCCESS(_("Restored the 'public' schema context.")))

        except Exception as e:
            raise CommandError(_("Tenant creation failed: %(error)s") % {'error': e})

        self.stdout.write(self.style.SUCCESS(
            _("\nSetup complete. Tenant '%(name)s' is ready at http://%(domain)s:8000/admin/")
            % {'name': name, 'domain': domain_name}
        ))