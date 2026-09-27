import getpass
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.contrib.auth import get_user_model
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()

class Command(BaseCommand):
    help = 'Crea un tenant, dominio, su primer admin (usando email), grupos y asigna permisos.'

    def add_arguments(self, parser):
        parser.add_argument('--schema', required=True, help='Nombre del schema para el nuevo tenant')
        parser.add_argument('--name', required=True, help='Nombre público del tenant')
        parser.add_argument('--domain', required=True, help='Dominio principal para el tenant')
        parser.add_argument('--admin_email', required=True, help='Email para el administrador del tenant')

    def handle(self, *args, **options):
        schema_name = options['schema']
        name = options['name']
        domain_name = options['domain']
        admin_email = options['admin_email']

        admin_password = getpass.getpass(f"Introduce la contraseña para el usuario '{admin_email}': ")
        if not admin_password:
            raise CommandError("La contraseña no puede estar vacía.")

        try:
            with transaction.atomic():
                if Client.objects.filter(schema_name=schema_name).exists():
                    raise CommandError(f"El schema '{schema_name}' ya existe.")

                self.stdout.write(self.style.SUCCESS(f"Creando tenant '{name}' con schema '{schema_name}'..."))
                tenant = Client.objects.create(schema_name=schema_name, name=name)

                if Domain.objects.filter(domain=domain_name).exists():
                    raise CommandError(f"El dominio '{domain_name}' ya existe.")
                
                Domain.objects.create(domain=domain_name, tenant=tenant, is_primary=True)
                self.stdout.write(self.style.SUCCESS(f"Dominio '{domain_name}' creado y asociado."))


                # 1. Crear el usuario en el schema 'public', pero ASOCIADO al tenant
                if User.objects.filter(email=admin_email).exists():
                    # Como todos los usuarios están en la misma tabla, el email debe ser único en todo el sistema.
                    raise CommandError(f"Un usuario con el email '{admin_email}' ya existe.")

                admin_user = User.objects.create_user(
                    email=admin_email, 
                    password=admin_password, 
                    tenant=tenant  # <-- CAMBIO CLAVE: Asociamos el usuario al tenant.
                )
                admin_user.is_staff = True
                admin_user.save()
                self.stdout.write(self.style.SUCCESS(f"Administrador '{admin_email}' creado y asociado al tenant '{name}'."))

                # 2. AHORA, cambiar al schema del tenant SOLO para crear los grupos/permisos
                try:
                    connection.set_tenant(tenant)
                    self.stdout.write(self.style.SUCCESS(f"Cambiando a schema '{schema_name}' para crear grupos y permisos..."))

                    # --- LÓGICA DE PERMISOS (dentro del contexto del tenant) ---
                    admin_group, _ = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
                    member_group, _ = Group.objects.get_or_create(name=User.TENANT_MEMBER_ROLE)

                    # Los permisos se asignan al grupo que existe DENTRO del tenant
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
                    self.stdout.write(self.style.SUCCESS(f"Permisos de administración asignados al grupo '{User.TENANT_ADMIN_ROLE}'."))

                    # Asignar el usuario (que existe en 'public') al grupo (que existe en el tenant)
                    # Django maneja esta relación correctamente.
                    admin_user.groups.add(admin_group, member_group)
                    self.stdout.write(self.style.SUCCESS(f"Usuario '{admin_email}' asignado a los grupos de tenant '{User.TENANT_ADMIN_ROLE}' y '{User.TENANT_MEMBER_ROLE}'."))

                finally:
                    connection.set_schema_to_public()
                    self.stdout.write(self.style.SUCCESS("Contexto restaurado a 'public'."))

        except Exception as e:
            raise CommandError(f"Ocurrió un error durante la creación: {e}")

        self.stdout.write(self.style.SUCCESS(f"\n¡Proceso completado! Tenant '{name}' está listo en http://{domain_name}:8000/admin/"))