import getpass

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext as _
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()


class Command(BaseCommand):
    help = _("Create the public tenant and localhost domain for the platform administrator.")

    def add_arguments(self, parser):
        parser.add_argument("--email", default="admin@localhost")
        parser.add_argument("--password", default=None)
        parser.add_argument("--name", default="Public")
        parser.add_argument("--schema", default="public")

    def handle(self, *args, **options):
        schema_name = options["schema"]
        email = options["email"]
        password = options["password"] or getpass.getpass(
            _("Enter a password for the public administrator: ")
        )
        if not password:
            raise CommandError(_("The public administrator password cannot be empty."))
        tenant_name = options["name"]

        public_tenant, created = Client.objects.get_or_create(
            schema_name=schema_name,
            defaults={
                "name": tenant_name,
                "on_trial": False,
            },
        )

        Domain.objects.get_or_create(
            domain="localhost",
            defaults={
                "tenant": public_tenant,
                "is_primary": True,
            }
        )

        user, created = User.objects.get_or_create(
            email=email,
            defaults={
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
                "is_public_admin": True,
                "tenant": None,
                "first_name": "Platform",
                "last_name": "Admin",
            },
        )

        if created:
            user.set_password(password)
            user.save()

        self.stdout.write(self.style.SUCCESS(
            _("\nSetup complete.\nPublic admin available at: http://localhost:8000/admin/\nEmail: %(email)s")
            % {'email': email}
        ))