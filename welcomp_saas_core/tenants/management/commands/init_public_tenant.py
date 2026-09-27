from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()


class Command(BaseCommand):
    help = "Creates the public tenant and localhost domain for the platform admin"

    def add_arguments(self, parser):
        parser.add_argument("--email", default="admin@localhost")
        parser.add_argument("--password", default="admin123")
        parser.add_argument("--name", default="Public")
        parser.add_argument("--schema", default="public")

    def handle(self, *args, **options):
        schema_name = options["schema"]
        email = options["email"]
        password = options["password"]
        tenant_name = options["name"]

        public_tenant, created = Client.objects.get_or_create(
            schema_name=schema_name,
            defaults={
                "name": tenant_name,
                "on_trial": False,
            },
        )

        if created:
            self.stdout.write(self.style.SUCCESS(f"Tenant público creado: {schema_name}"))
        else:
            self.stdout.write(self.style.WARNING(f"Tenant público ya existía: {schema_name}"))

        # Si el tenant no tiene schema real y ya existe en public, esto no crea el esquema.
        # En proyectos con django-tenants, el schema public ya debe existir antes.
        public_tenant.auto_create_schema = False
        public_tenant.save(update_fields=["auto_create_schema"])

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
            self.stdout.write(self.style.SUCCESS(f"Superuser creado: {email}"))
        else:
            self.stdout.write(self.style.WARNING(f"Usuario ya existía: {email}"))

        self.stdout.write(self.style.SUCCESS(
            "\n✅ Configuración lista\n"
            "Admin público disponible en:\n"
            "http://localhost:8000/admin/\n"
            f"Email: {email}\n"
            f"Password: {password}"
        ))