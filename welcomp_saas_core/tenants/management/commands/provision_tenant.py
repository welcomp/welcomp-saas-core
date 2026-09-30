import getpass
from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext as _
from django.contrib.auth import get_user_model
from welcomp_saas_core.tenants import services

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

        def write_progress(event, context):
            messages = {
                'tenant_creating': _("Creating tenant '%(name)s' with schema '%(schema)s'..."),
                'domain_created': _("Domain '%(domain)s' created and linked."),
                'admin_created': _("Administrator '%(email)s' created and linked to tenant '%(name)s'."),
                'tenant_schema_selected': _("Switching to schema '%(schema)s' to create groups and permissions..."),
                'admin_permissions_assigned': _("Administrator permissions assigned to group '%(group)s'."),
                'user_groups_assigned': _("User '%(email)s' added to tenant groups '%(admin_group)s' and '%(member_group)s'."),
                'public_schema_restored': _("Restored the 'public' schema context."),
            }
            self.stdout.write(self.style.SUCCESS(messages[event] % context))

        try:
            tenant, domain, admin_user = services.provision_tenant(
                schema_name=schema_name,
                name=name,
                domain_name=domain_name,
                admin_email=admin_email,
                admin_password=admin_password,
                progress_callback=write_progress,
            )
        except services.TenantProvisioningError as error:
            raise CommandError(_("Tenant creation failed: %(error)s") % {'error': error}) from None

        self.stdout.write(self.style.SUCCESS(
            _("\nSetup complete. Tenant '%(name)s' is ready at http://%(domain)s:8000/admin/")
            % {'name': name, 'domain': domain_name}
        ))