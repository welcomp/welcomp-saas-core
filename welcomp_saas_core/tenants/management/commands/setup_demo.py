"""
Comando de gestión para crear tenants de demostración.
Uso: python manage.py setup_demo
"""
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.utils.translation import gettext as _
from welcomp_saas_core.tenants.models import Client, Domain
from django.db import connection

User = get_user_model()


class Command(BaseCommand):
    help = _('Create demo tenants with sample data for testing.')

    def handle(self, *args, **options):
        self.stdout.write(self.style.MIGRATE_HEADING('Setting up demo tenants...\n'))

        # Comprueba que exista el tenant público para acceder al admin local.
        public_tenant = Client.objects.filter(schema_name='public').first()
        if not public_tenant:
            self.stdout.write(_('Creating the public tenant for admin access...'))
            public_tenant = Client(
                schema_name='public',
                name='Public',
                on_trial=False
            )
            # No crea el esquema porque 'public' ya existe en PostgreSQL.
            public_tenant.auto_create_schema = False
            public_tenant.save()

            # Crea el dominio localhost para acceder al panel de administración.
            Domain.objects.create(
                domain='localhost',
                tenant=public_tenant,
                is_primary=True
            )
            self.stdout.write(
                self.style.SUCCESS(_('Public tenant created for http://localhost:8000/admin\n'))
            )
        else:
            self.stdout.write(
                self.style.WARNING(_('Public tenant already exists; skipping.\n'))
            )

        demo_tenants = [
            {
                'schema': 'school1',
                'name': 'School 1',
                'domain': 'school1.localhost',
            },
            {
                'schema': 'school2',
                'name': 'School 2',
                'domain': 'school2.localhost',
            },
        ]

        for tenant_data in demo_tenants:
            schema_name = tenant_data['schema']

            # Omite el tenant si ya existe.
            if Client.objects.filter(schema_name=schema_name).exists():
                self.stdout.write(
                    self.style.WARNING(
                        _('Tenant "%(name)s" already exists; skipping.') % {'name': tenant_data['name']}
                    )
                )
                continue

            self.stdout.write(_('Creating tenant: %(name)s') % {'name': tenant_data['name']})

            # Crea el tenant.
            tenant = Client(
                schema_name=schema_name,
                name=tenant_data['name'],
                on_trial=True
            )
            tenant.save()

            # Crea el dominio.
            domain = Domain(
                domain=tenant_data['domain'],
                tenant=tenant,
                is_primary=True
            )
            domain.save()

            # Cambia al esquema del tenant para crear un usuario de demostración.
            connection.set_tenant(tenant)

            # Crea un usuario de demostración para este tenant.
            demo_user = User.objects.create_user(
                email=f'demo@{schema_name}.com',
                password='demo123',
                tenant=tenant,
            )
            viewer_group, group_created = Group.objects.get_or_create(name=User.TENANT_VIEWER_ROLE)
            demo_user.groups.add(viewer_group)

            # Vuelve al esquema público antes de continuar.
            connection.set_schema_to_public()

            self.stdout.write(
                self.style.SUCCESS(
                    _('Created tenant "%(name)s"\n   URL: http://%(domain)s:8000\n   Demo user: demo / demo123')
                    % {'name': tenant_data['name'], 'domain': tenant_data['domain']}
                )
            )

        # Vuelve al esquema público.
        connection.set_schema_to_public()

        self.stdout.write(
            self.style.SUCCESS(
                _('\n\nDemo setup complete!'
                  '\nDemo credentials (same for both tenants):'
                  '\n   Username: demo'
                  '\n   Password: demo123'
                  '\n\nAccess points:'
                  '\n   Admin panel: http://localhost:8000/admin/'
                  '\n   School 1 API: http://school1.localhost:8000/api/'
                  '\n   School 2 API: http://school2.localhost:8000/api/'
                  '\n\nTo get JWT tokens, POST to: http://school1.localhost:8000/api/token/'
                  '\n   with {"username": "demo", "password": "demo123"}'
                  '\n\nTo create an admin superuser: python manage.py createsuperuser')
            )
        )
