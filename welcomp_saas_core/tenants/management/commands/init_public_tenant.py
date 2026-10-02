import getpass
import re

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.utils.translation import gettext as _
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()

DEFAULT_DOMAIN = "localhost"
_LABEL_RE = re.compile(r"^[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?$")


def normalize_hostname(value):
    hostname = (value or "").strip().lower()
    if (
        not hostname
        or len(hostname) > 253
        or not all(_LABEL_RE.match(label) for label in hostname.split("."))
    ):
        raise CommandError(
            _(
                "Invalid domain '%(domain)s'. Use only a hostname, without protocol, "
                "path, or port."
            )
            % {"domain": value}
        )
    return hostname


class Command(BaseCommand):
    help = _("Create the public tenant and its public domain for the platform administrator.")

    def add_arguments(self, parser):
        parser.add_argument("--email", default="admin@localhost")
        parser.add_argument("--password", default=None)
        parser.add_argument("--name", default="Public")
        parser.add_argument("--schema", default="public")
        parser.add_argument(
            "--domain",
            default=None,
            help=_("Public hostname (no protocol, path, or port). Prompted if omitted."),
        )

    def handle(self, *args, **options):
        schema_name = options["schema"]
        email = options["email"]

        domain_value = options["domain"]
        if domain_value is None:
            domain_value = input(_("Public domain [%(default)s]: ") % {"default": DEFAULT_DOMAIN})
            domain_value = domain_value.strip() or DEFAULT_DOMAIN
        hostname = normalize_hostname(domain_value)

        # Se comprueba antes de crear o modificar cualquier registro.
        existing = Domain.objects.filter(domain=hostname).first()
        if existing is not None and existing.tenant.schema_name != schema_name:
            raise CommandError(
                _("Domain '%(domain)s' already belongs to tenant '%(schema)s'.")
                % {"domain": hostname, "schema": existing.tenant.schema_name}
            )

        password = options["password"] or getpass.getpass(
            _("Enter a password for the public administrator: ")
        )
        if not password:
            raise CommandError(_("The public administrator password cannot be empty."))

        public_tenant, _created = Client.objects.get_or_create(
            schema_name=schema_name,
            defaults={
                "name": options["name"],
                "on_trial": False,
            },
        )

        if existing is None:
            has_primary = Domain.objects.filter(tenant=public_tenant, is_primary=True).exists()
            Domain.objects.create(
                domain=hostname,
                tenant=public_tenant,
                is_primary=not has_primary,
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

        admin_url = (
            "http://localhost:8000/admin/"
            if hostname == DEFAULT_DOMAIN
            else f"https://{hostname}/admin/"
        )
        self.stdout.write(self.style.SUCCESS(
            _("\nSetup complete.\nPublic admin available at: %(url)s\nEmail: %(email)s")
            % {"url": admin_url, "email": email}
        ))