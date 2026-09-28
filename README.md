# Welcomp SaaS Core

<p align="center">
  <img alt="Django" src="https://img.shields.io/badge/Django-5.x-092E20?style=for-the-badge&logo=django" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python" />
  <img alt="Multi-Tenant" src="https://img.shields.io/badge/Multi-Tenant-1D4ED8?style=for-the-badge" />
  <img alt="License" src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge" />
</p>

Welcomp SaaS Core es la base reutilizable para construir aplicaciones Django multi-tenant con seguridad, aislamiento por cliente, autenticación con contexto de tenant y un modelo de permisos preparado para evolucionar sin duplicar infraestructura en cada proyecto.

Está pensado para productos SaaS, plataformas B2B, comunidades segmentadas y soluciones empresariales que necesitan un núcleo común y sólido para crecer con varios clientes sin perder control ni seguridad.

---

## ¿Qué es?

Welcomp SaaS Core centraliza la infraestructura que normalmente se reimplementa una y otra vez en proyectos multi-tenant:

- aislamiento de datos por tenant
- gestión de clientes y dominios
- usuarios con roles y pertenencia por organización
- permisos por rol y acción
- validación de estados inconsistentes
- autenticación JWT con metadata del tenant
- diseño pensado para instalarse como dependencia reutilizable

La premisa es simple: el proyecto consumidor define la lógica de negocio; el core ofrece la base técnica segura y consistente.

---

## ¿Por qué existe?

Cuando una solución empieza como un producto único y luego se convierte en una plataforma para muchos clientes, aparecen necesidades repetitivas:

- separar datos por cliente
- gestionar roles por organización
- validar permisos explícitos y previsibles
- evitar fugas entre tenants
- evolucionar el núcleo sin romper la lógica de negocio de cada aplicación

Welcomp SaaS Core resuelve esta necesidad con una capa reutilizable, instalable y neutral, lista para apoyarlo en proyectos futuros.

---

## Casos de uso ideales

- SaaS multi-tenant
- plataformas B2B con clientes separados
- memberships o comunidades segmentadas
- aplicaciones internas multi-organización
- sistemas con acceso por rol y contexto empresarial

---

## Arquitectura

El paquete separa claramente los contextos de plataforma y tenant:

- schema público: administración global de la plataforma
- schema del tenant: datos aislados por cliente
- usuarios: identidad, roles y pertenencia
- permisos: validación por tenant, rol y acción

```mermaid
flowchart LR
    A[Public Admin] --> B[Shared platform context]
    C[Tenant Admin] --> D[Tenant data]
    E[Tenant Member] --> D
    B --> F[Platform operations]
    D --> G[Business logic per tenant]
```

---

## Modelo de roles

El core define una política clara y consistente de acceso:

| Rol | Alcance | Requiere tenant | Propósito |
|---|---|---:|---|
| `public_admin` | Plataforma | No | Administración global |
| `tenant_admin` | Tenant | Sí | Gestión del cliente u organización |
| `tenant_member` | Tenant | Sí | Acceso operativo dentro del tenant |

Reglas clave:

- `public_admin` no debe estar vinculado a un tenant
- `tenant_admin` debe pertenecer a un tenant
- `tenant_member` debe pertenecer a un tenant
- combinaciones inválidas se validan y bloquean en el modelo

---

## Seguridad y permisos

La capa de seguridad está diseñada para ser explícita, mantenible y segura por defecto:

- validación por tenant activo
- separación entre acceso público y acceso del tenant
- permisos por rol y acción
- validación del estado del usuario antes de autorizar
- autenticación JWT con contexto del tenant
- control centralizado para prevenir fugas entre clientes

---

## Filosofía del paquete

Welcomp SaaS Core sigue un enfoque de librería reutilizable:

- se instala como dependencia
- el proyecto consumidor conserva la lógica de negocio
- la infraestructura compartida vive en el core
- cada proyecto puede extender la base sin copiar patrones ad hoc
- el core puede evolucionar sin romper clientes consumidores
- no depende de apps concretas del proyecto final

Esta es la diferencia clave: no es una app demo, sino una infraestructura base para productos reales.

---

## Instalación

### Desde pip

```bash
pip install welcomp-saas-core
```

### Instalación local para desarrollo

```bash
git clone <repo>
cd welcomp-saas-core
pip install -e .
```

---

## Configuración rápida

En el proyecto consumidor, agrega las apps del core y la configuración relevante:

```python
INSTALLED_APPS = [
    "django_tenants",
    "welcomp_saas_core.tenants.apps.TenantsConfig",
    "welcomp_saas_core.users.apps.UsersConfig",
    "welcomp_saas_core.authentication.apps.AuthenticationConfig",
    # apps del proyecto consumidor
]

AUTH_USER_MODEL = "users.CustomUser"
TENANT_MODEL = "tenants.Client"
TENANT_DOMAIN_MODEL = "tenants.Domain"
PUBLIC_SCHEMA_NAME = "public"
```

```python
MIDDLEWARE = [
    "django_tenants.middleware.main.TenantMainMiddleware",
    "welcomp_saas_core.authentication.middleware.TenantJWTValidationMiddleware",
]
```

```python
ROOT_URLCONF = "config.urls"
PUBLIC_SCHEMA_URLCONF = "config.urls_public"
SHOW_PUBLIC_IF_NO_TENANT_FOUND = True
```

```python
AUTHENTICATION_BACKENDS = [
    "welcomp_saas_core.users.backends.PublicModelBackend",
    "welcomp_saas_core.users.backends.TenantModelBackend",
    "welcomp_saas_core.users.backends.TenantPermissionBackend",
]
```

> Importante: el paquete no incluye un `urls.py` de tenant ni un `urls_public.py` por defecto. El proyecto consumidor debe definir sus rutas públicas y tenant para que Django pueda resolver correctamente los dominios y el admin de plataforma.

### URL pública del schema principal

Crea un archivo `config/urls_public.py` en tu proyecto y define la parte pública que debe responder en `localhost` o en el dominio principal:

```python
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path
from rest_framework_simplejwt.views import TokenRefreshView

from welcomp_saas_core.authentication.views import TenantTokenObtainPairView


def health_check(request):
    return JsonResponse({"status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/token/", TenantTokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("health/", health_check, name="health_check"),
    path("core-test/", include("apps.core_test_app.urls")),
]
```

### Flujo recomendado de instalación en 4 pasos

1. Configura el proyecto consumidor con las apps, middleware, autenticación y rutas públicas.
2. Crea el archivo `config/urls_public.py` y apunta `PUBLIC_SCHEMA_URLCONF` a él.
3. Ejecuta las migraciones del proyecto y del core para preparar los modelos y los schemas.
4. Crea el tenant público, el dominio `localhost` y el primer admin público con el comando de bootstrap.

```bash
python manage.py migrate
python manage.py migrate_schemas
python manage.py init_public_tenant --email admin@localhost --password admin123
```

Esto deja el proyecto listo para entrar en `http://localhost:8000/admin/` con el usuario administrador público configurado.

### Migraciones y bootstrap inicial

Cuando instales el core en un proyecto Django, debes ejecutar las migraciones del paquete antes de empezar a usarlo:

```bash
python manage.py migrate
```

Si usas `django-tenants`, normalmente conviene usar el flujo de schemas del paquete:

```bash
python manage.py migrate_schemas
```

Luego crea el tenant público y el dominio `localhost` para que el admin global funcione correctamente. Este comando no solo crea el tenant, sino también el primer admin público con permisos de plataforma:

```bash
python manage.py init_public_tenant --email admin@localhost --password admin123
```

Si prefieres crear el admin público manualmente, también puedes hacerlo con el flujo clásico de Django, pero debes asegurarte de que exista el tenant público y el dominio `localhost`; de lo contrario, el admin no podrá resolverse correctamente:

```bash
python manage.py createsuperuser --email admin@localhost --username admin
```

> Importante: `createsuperuser` por sí solo no crea el tenant público ni el dominio `localhost`. Para el flujo multi-tenant, el comando `init_public_tenant` es la forma recomendada porque crea la estructura necesaria para el schema público y el usuario admin global.

El comando debe vivir en el proyecto cliente o en la app del paquete, siguiendo esta estructura:

```text
project_root/
    app_name/
        management/
            commands/
                init_public_tenant.py
```

Contenido recomendado del comando:

```python
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()


class Command(BaseCommand):
    help = "Crea el tenant público y el dominio localhost para el admin del sistema"

    def add_arguments(self, parser):
        parser.add_argument("--email", default="admin@localhost")
        parser.add_argument("--password", default="admin123")
        parser.add_argument("--name", default="Public")
        parser.add_argument("--schema", default="public")

    def handle(self, *args, **options):
        public_tenant, _ = Client.objects.get_or_create(
            schema_name=options["schema"],
            defaults={"name": options["name"], "on_trial": False},
        )

        Domain.objects.get_or_create(
            domain="localhost",
            defaults={"tenant": public_tenant, "is_primary": True},
        )

        user, created = User.objects.get_or_create(
            email=options["email"],
            defaults={
                "is_staff": True,
                "is_superuser": True,
                "is_active": True,
                "is_public_admin": True,
                "tenant": None,
            },
        )

        if created:
            user.set_password(options["password"])
            user.save()

        self.stdout.write(
            self.style.SUCCESS(
                f"\n✅ Tenant público y dominio localhost configurados.\n"
                f"Admin: http://localhost:8000/admin/\n"
                f"Email: {options['email']}\n"
                f"Password: {options['password']}"
            )
        )
```

Esto asegura que el admin público pueda resolverse en `http://localhost:8000/admin/` sin errores de tenant no encontrado.

---

## Uso básico

### 1. Crear un tenant

```python
from welcomp_saas_core.tenants.models import Client

client = Client.objects.create(
    schema_name="cliente_demo",
    name="Cliente Demo",
)
```

### 2. Crear un usuario asociado al tenant

```python
from django.contrib.auth import get_user_model

User = get_user_model()

user = User.objects.create_user(
    email="admin@cliente-demo.com",
    password="secret123",
    tenant=client,
)
```

### 3. Asignar un rol dentro del tenant

```python
from django.contrib.auth.models import Group

admin_group, _ = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
user.groups.add(admin_group)
```

### 4. Consultar permisos

```python
user.is_tenant_admin
user.is_tenant_member
user.has_tenant_role("tenant_admin")
user.is_public_admin
```

---

## Flujo recomendado de autenticación

El core incorpora JWT con contexto del tenant para validar que el usuario y el tenant coinciden.

El flujo típico es:

1. el usuario accede con un dominio o subdominio del tenant
2. el middleware valida el tenant actual
3. el token JWT incluye la metadata del tenant
4. el backend valida que el usuario pertenece al tenant correcto
5. la vista o permission class decide si la acción está autorizada

Esto evita que un usuario de un tenant pueda operar sobre otro.

---

## Patrón de integración para nuevos proyectos

La recomendación es mantener esta separación:

- `welcomp_saas_core`: infraestructura reutilizable
- `proyecto consumidor`: lógica de negocio y modelos del dominio
- `app de consumo`: endpoints, serializers, vistas y casos de uso del producto

Ejemplo de estructura:

```text
my_project/
    apps/
        billing/
        crm/
        reporting/
    config/
    requirements.txt
    manage.py
```

El core nunca debería depender de una app concreta del proyecto consumidor. Debe ser un paquete neutral y general.

---

## Estructura del paquete

```text
welcomp_saas_core/
    authentication/
    authorization/
    core/
    tenants/
    users/
```

### Módulos principales

- `tenants`: tenant, dominio y contexto multi-tenant
- `users`: usuario personalizado, validaciones y roles
- `authentication`: JWT, middleware y flujo seguro de acceso
- `authorization`: permisos y control de acceso
- `core`: utilidades reutilizables para infraestructura base

---

## Principios de diseño

- reutilización por paquete, no copia de lógica
- claridad de roles y permisos
- separación entre infraestructura y negocio
- validación estricta del modelo
- preparación para crecer con varios proyectos
- seguridad consistente por defecto
- compatibilidad con proyectos futuros sin acoplarse a un caso concreto

---

## Roadmap sugerido

Las siguientes evoluciones naturales son:

- facturación y suscripciones por tenant
- auditoría y trazabilidad de acciones
- permisos finos por recurso
- subtenants o jerarquías de organización
- límites, cuotas y planes por cliente
- dashboards administrativos globales
- webhooks e integraciones externas
- SSO y OAuth

---

## Estado actual

La base ya incluye una capa funcional para:

- autenticación consciente del tenant
- aislamiento por cliente
- validación de roles y pertenencia
- control de permisos por rol y acción
- administración pública frente a administración por tenant
- extensibilidad para múltiples proyectos
- instalación como dependencia reutilizable

---

## Licencia

MIT

---

## Resumen ejecutivo

Welcomp SaaS Core es una infraestructura multi-tenant reutilizable para Django, diseñada para ayudar a construir productos seguros, escalables y preparados para crecer con múltiples clientes sin duplicar la lógica base en cada proyecto.

Su objetivo no es resolver un caso de uso puntual, sino servir como eje compartido para varios productos futuros, cada uno con su propio dominio de negocio pero con la misma capa sólida de multi-tenancy, roles y seguridad.


Su valor real no está en un caso de uso único, sino en convertir la capa de tenancy, usuarios, seguridad y permisos en una base común, mantenible y reutilizable para proyectos futuros.

---

## Posicionamiento del producto

Welcomp SaaS Core es una capa de infraestructura SaaS para Django, creada para equipos que desean acelerar la construcción de productos multi-tenant sin reinventar la base de seguridad y arquitectura cada vez que lanzan un nuevo cliente o aplicación.
