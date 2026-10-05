# Welcomp SaaS Core

<p align="center">
  <img alt="Django" src="https://img.shields.io/badge/Django-5.x-092E20?style=for-the-badge&logo=django" />
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python" />
    <img alt="Multiinquilino" src="https://img.shields.io/badge/Multi--inquilino-1D4ED8?style=for-the-badge" />
    <img alt="Licencia" src="https://img.shields.io/badge/Licencia-MIT-green?style=for-the-badge" />
</p>

Welcomp SaaS Core es la base reutilizable para construir aplicaciones Django con arquitectura multiinquilino, seguridad, aislamiento por cliente, autenticación con contexto del inquilino y un modelo de permisos preparado para evolucionar sin duplicar infraestructura en cada proyecto.

Está pensado para productos SaaS, plataformas B2B, comunidades segmentadas y soluciones empresariales que necesitan un núcleo común y sólido para crecer con varios clientes sin perder control ni seguridad.

---

## ¿Qué es?

Welcomp SaaS Core centraliza la infraestructura que normalmente se reimplementa una y otra vez en proyectos con varios inquilinos:

- aislamiento de datos por inquilino
- gestión de clientes y dominios
- usuarios con roles y pertenencia por organización
- permisos por rol y acción
- validación de estados inconsistentes
- autenticación JWT con metadatos del inquilino
- diseño pensado para instalarse como dependencia reutilizable

La premisa es simple: el proyecto consumidor define la lógica de negocio; el core ofrece la base técnica segura y consistente.

---

## ¿Por qué existe?

Cuando una solución empieza como un producto único y luego se convierte en una plataforma para muchos clientes, aparecen necesidades repetitivas:

- separar datos por cliente
- gestionar roles por organización
- validar permisos explícitos y previsibles
- evitar filtraciones de datos entre inquilinos
- evolucionar el núcleo sin romper la lógica de negocio de cada aplicación

Welcomp SaaS Core resuelve esta necesidad con una capa reutilizable, instalable y neutral, lista para apoyarlo en proyectos futuros.


## Casos de uso ideales

- SaaS con varios inquilinos
- plataformas B2B con clientes separados
- comunidades de miembros o comunidades segmentadas
- aplicaciones internas para varias organizaciones
- sistemas con acceso por rol y contexto empresarial


## Arquitectura

El paquete separa claramente los contextos de plataforma e inquilino:

- esquema público: administración global de la plataforma
- esquema del inquilino: datos aislados por cliente
- usuarios: identidad, roles y pertenencia
- permisos: validación por inquilino, rol y acción

```mermaid
flowchart LR
    A[Administración pública] --> B[Contexto compartido de plataforma]
    C[Administración del inquilino] --> D[Datos del inquilino]
    E[Miembro del inquilino] --> D
    B --> F[Operaciones de plataforma]
    D --> G[Lógica de negocio por inquilino]
```


## Modelo de roles

El core define una política clara y consistente de acceso:

| Rol | Alcance | Requiere inquilino | Propósito |
|---|---|---:|---|
| `public_admin` | Plataforma | No | Administración global |
| `tenant_admin` | Inquilino | Sí | Gestión del cliente u organización |
| `tenant_operator` | Inquilino | Sí | Lectura y escritura de recursos del cliente |
| `tenant_viewer` | Inquilino | Sí | Acceso de solo lectura |
| `tenant_member` | Inquilino | Sí | Rol legado equivalente a visor |

Reglas clave:

- `public_admin` no debe estar vinculado a un inquilino
- `tenant_admin` debe pertenecer a un inquilino
- `tenant_operator` puede escribir en los recursos de su cliente
- `tenant_viewer` solo puede leer los recursos de su cliente
- `tenant_member` se conserva por compatibilidad y tiene acceso de solo lectura
- combinaciones inválidas se validan y bloquean en el modelo


## Seguridad y permisos

La capa de seguridad está diseñada para ser explícita, mantenible y segura por defecto:

- validación del inquilino activo
- separación entre el acceso público y el del inquilino
- permisos por rol y acción
- validación del estado del usuario antes de autorizar
- autenticación JWT con contexto del inquilino
- control centralizado para prevenir filtraciones de datos entre clientes

### Patrón reutilizable para modelos de negocio

Los modelos de negocio de cada consumidor deben heredar del mixin del core para asegurar que cada registro siempre pertenezca a un inquilino válido:

```python
from welcomp_saas_core.core.utils import TenantScopedModelMixin

class Device(TenantScopedModelMixin):
    name = models.CharField(max_length=120)
    mqtt_topic = models.CharField(max_length=255)
```

El mixin obtiene el inquilino activo de la conexión, lo asigna antes de validar las claves foráneas durante `full_clean()` y comprueba que coincida con el esquema actual. Rechaza operaciones en el esquema público y registros asociados a otro inquilino. El guardado directo también ejecuta estas validaciones.

El `TenantScopedAdminMixin` del core resuelve la parte administrativa sin exponer el inquilino al usuario final:

- fija el inquilino actual a partir de la solicitud del usuario
- valida que el inquilino sea el correcto
- deshabilita el campo para evitar cambios accidentales
- oculta visualmente el campo usando `HiddenInput()`
- mantiene el valor en el formulario para que las validaciones del modelo sigan funcionando

Esto evita errores comunes de Django: si se elimina el campo `tenant` del formulario, la validación del modelo puede fallar porque el campo ya no aparece en la interfaz.

### Regla base para cualquier consumidor del core

El consumidor nunca debe hacer esto:

```python
exclude = ("tenant",)
```

ni incluir `tenant` en `fields` o `fieldsets` si se quiere ocultarlo. Lo correcto es dejarlo en el formulario, deshabilitarlo y ocultarlo visualmente con `HiddenInput()`, mientras el core lo asigna automáticamente desde `request.tenant`.

También aplica para marcas de tiempo:

```python
readonly_fields = ("created_at", "updated_at")
```

Los campos de auditoría nunca deben ser editables en el panel de administración del negocio, para evitar errores de validación de Django.

### Conjuntos de vistas de API con inquilino automático

Para puntos de acceso REST basados en modelos asociados a inquilinos, hereda de `TenantScopedViewSet`:

```python
from rest_framework import serializers
from welcomp_saas_core.authorization.permissions import TenantRolePermission
from welcomp_saas_core.core.viewsets import TenantScopedViewSet

from .models import Device


class DeviceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Device
        fields = ("id", "name", "is_active")


class DeviceViewSet(TenantScopedViewSet):
    queryset = Device.objects.all()
    serializer_class = DeviceSerializer
    permission_classes = TenantScopedViewSet.permission_classes + (TenantRolePermission,)
    role_by_action = {
        "GET": "viewer",
        "POST": "operator",
        "PUT": "operator",
        "PATCH": "operator",
        "DELETE": "admin",
    }
```

El ViewSet exige autenticación y pertenencia al inquilino, filtra las consultas por el cliente activo, asigna ese cliente al crear o actualizar y rechaza objetos de otros clientes. No incluyas `tenant` como campo editable del serializador. Las operaciones asociadas a inquilinos también se rechazan en el esquema público.


## Filosofía del paquete

Welcomp SaaS Core sigue un enfoque de librería reutilizable:

- se instala como dependencia
- el proyecto consumidor conserva la lógica de negocio
- la infraestructura compartida vive en el core
- cada proyecto puede extender la base sin copiar patrones improvisados
- el core puede evolucionar sin romper clientes consumidores
- no depende de apps concretas del proyecto final

Esta es la diferencia clave: no es una app demo, sino una infraestructura base para productos reales.


## Instalación

### Desde pip

```bash
pip install welcomp-saas-core
```

El paquete declara como dependencias Django, `django-tenants`, Channels, Django REST Framework, SimpleJWT y el adaptador de PostgreSQL. En producción, configura además una capa Redis para Channels.

### Instalación local para desarrollo

```bash
git clone <repo>
cd welcomp-saas-core
pip install -e .
```

## Internacionalización

Los textos visibles del core tienen sus mensajes fuente en inglés y usan las herramientas de traducción de Django. Envuelve las etiquetas, los errores de validación, las respuestas de permisos y la salida de los comandos con `gettext_lazy` (`_`). Usa `gettext` cuando se necesite una cadena inmediata.

Para generar un catálogo, ejecuta el comando desde el directorio de la app correspondiente, por ejemplo `welcomp_saas_core/core`, con la configuración del proyecto consumidor:

```bash
python path/to/consumer/manage.py makemessages -l es
```

Traduce el archivo `locale/es/LC_MESSAGES/django.po` generado y compílalo:

```bash
django-admin compilemessages
```

El proyecto consumidor debe tener `USE_I18N` activado y seleccionar el idioma mediante el middleware de idioma de Django o `translation.activate()`.

### Personalizar las etiquetas visibles de tenant y dominio

El proyecto consumidor puede usar sus propios términos en la interfaz sin cambiar las clases `Client` y `Domain`, sus tablas, relaciones ni la configuración de `django-tenants`. Para ello, agrega un catálogo de traducciones propio. Configura la ruta del catálogo en `settings.py`:

```python
LOCALE_PATHS = [BASE_DIR / "locale"]
```

En `locale/es/LC_MESSAGES/django.po`, agrega o ajusta las traducciones de las etiquetas que quieras mostrar:

```po
msgid "Tenants"
msgstr "Zonas"

msgid "tenant"
msgstr "Zona"

msgid "tenants"
msgstr "Zonas"

msgid "domain"
msgstr "Conjunto"

msgid "domains"
msgstr "Conjuntos"

msgid "Tenant name (for example, 'School 1')."
msgstr "Nombre de la zona (por ejemplo, 'Zona 1')."

msgid "Primary domain"
msgstr "Conjunto principal"
```

Los `msgid` deben coincidir exactamente con los textos fuente del core. Cada etiqueta, ayuda o mensaje es una traducción independiente; por ejemplo, cambiar `tenant` no cambia automáticamente frases como `Tenant name`. El catálogo del proyecto consumidor tiene prioridad sobre las traducciones de las apps instaladas.

Compila el catálogo después de editarlo:

```bash
django-admin compilemessages
```

La etiqueta es solo visual: `Domain` sigue almacenando un dominio o hostname, como `cliente.ejemplo.com`, usado para resolver el tenant. El término personalizado no cambia el dato esperado ni el comportamiento del sistema. Asegúrate de que la etiqueta elegida y su texto de ayuda sean claros para quien introduzca ese valor. Esta personalización no requiere migraciones de base de datos.

---

## Configuración rápida

En el proyecto consumidor, agrega las apps del core y la configuración relevante:

```python
INSTALLED_APPS = [
    "django_tenants",
    "welcomp_saas_core.tenants.apps.TenantsConfig",
    "welcomp_saas_core.users.apps.UsersConfig",
    "welcomp_saas_core.authentication.apps.AuthenticationConfig",
    "welcomp_saas_core.authorization.apps.AuthorizationConfig",
    "welcomp_saas_core.core.apps.CoreConfig",
    "channels",
    "rest_framework",
    "rest_framework_simplejwt",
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
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "welcomp_saas_core.authentication.middleware.TenantJWTValidationMiddleware",
]

USE_I18N = True
LANGUAGE_CODE = "es"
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

Para habilitar Channels, configura la aplicación ASGI y usa Redis como capa de canales fuera del entorno de pruebas:

```python
ASGI_APPLICATION = "config.asgi.application"
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [("127.0.0.1", 6379)]},
    },
}
```

### Registros con contexto del inquilino

El core proporciona un filtro que admite solicitudes HTTP y registros de Channels, incluso cuando el esquema público no tiene un objeto de cliente:

```python
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "tenant_context": {
            "()": "welcomp_saas_core.core.logging.TenantContextFilter",
        },
    },
    "formatters": {
        "tenant": {
            "format": "[%(schema_name)s:%(domain_url)s tenant_id=%(tenant_id)s] %(levelname)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "filters": ["tenant_context"],
            "formatter": "tenant",
        },
    },
    "root": {"handlers": ["console"], "level": "INFO"},
}
```

> Importante: el paquete no incluye archivos `urls.py` ni `urls_public.py` para los inquilinos. El proyecto consumidor debe definir sus rutas públicas y de inquilinos para que Django pueda resolver correctamente los dominios y el panel de administración de la plataforma.

### Dirección pública del esquema principal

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
3. Ejecuta las migraciones del proyecto y del core para preparar los modelos y los esquemas.
4. Crea el inquilino público, el dominio `localhost` y el primer administrador público con el comando de inicialización.

```bash
python manage.py migrate
python manage.py migrate_schemas
python manage.py init_public_tenant --email admin@localhost
```

Esto deja el proyecto listo para entrar en `http://localhost:8000/admin/` con el usuario administrador público configurado.

### Migraciones e inicialización

Cuando instales el core en un proyecto Django, debes ejecutar las migraciones del paquete antes de empezar a usarlo:

```bash
python manage.py migrate
```

Si usas `django-tenants`, normalmente conviene usar el flujo de esquemas del paquete:

```bash
python manage.py migrate_schemas
```

Luego crea el inquilino público y el dominio `localhost` para que la administración global funcione correctamente. Este comando también crea el primer administrador público con permisos de plataforma:

```bash
python manage.py init_public_tenant --email admin@localhost
```

Si prefieres crear el administrador público manualmente, también puedes hacerlo con el flujo clásico de Django, pero debes asegurarte de que existan el inquilino público y el dominio `localhost`; de lo contrario, no se podrá acceder al panel de administración:

```bash
python manage.py createsuperuser --email admin@localhost
```

> Importante: `createsuperuser` por sí solo no crea el inquilino público ni el dominio `localhost`. Para la arquitectura multiinquilino, se recomienda el comando `init_public_tenant`, porque crea la estructura necesaria para el esquema público y el administrador global.

El paquete ya incluye el comando `init_public_tenant`; no es necesario copiarlo al proyecto consumidor. Si omites `--password`, el comando solicita la contraseña de forma interactiva y no la imprime en la salida:

```bash
python manage.py init_public_tenant --email admin@localhost
```

Al finalizar, el comando informa la dirección del panel y el correo configurado. La contraseña se mantiene fuera de los logs.

#### Dominio público

El comando asocia un dominio al inquilino público (`--schema`, por defecto `public`). El dominio debe ser solo un hostname, sin protocolo, ruta ni puerto.

- Modo interactivo: si omites `--domain`, pregunta `Public domain [localhost]:`; Enter o solo espacios usan `localhost`.
- Modo no interactivo (despliegues y CI): indica `--domain` y no se pregunta nada.

```bash
python manage.py init_public_tenant --email admin@welcomp.net --domain dev-secunity.welcomp.net
```

Reglas al ejecutarlo varias veces:

- Si el inquilino público no tiene dominio primario, el dominio indicado pasa a ser el primario.
- Si ya tiene uno, el nuevo se añade como secundario y el primario no cambia.
- Si el hostname ya está asociado al inquilino público, no se modifica nada.
- Si el hostname pertenece a otro inquilino, el comando falla con un error y no lo reasigna.

---

## Aprovisionamiento de inquilinos y gestión de grupos

El core separa claramente dos etapas:

1. inicialización de la plataforma
2. aprovisionamiento de cada inquilino

### 1. Inicialización pública

El inquilino público y el dominio principal deben configurarse una sola vez al iniciar la plataforma:

```bash
python manage.py migrate
python manage.py migrate_schemas
python manage.py init_public_tenant --email admin@localhost
```

Esto crea:

- el esquema público
- el dominio `localhost`
- el usuario administrador público
- la base para que funcione la administración global multiinquilino

> Importante: `createsuperuser` no es suficiente para este flujo. El inquilino público y el dominio principal deben existir antes de usar la administración global.

---

### 2. Aprovisionamiento de un inquilino

Cada cliente nuevo se crea con el comando de aprovisionamiento del core:

```bash
python manage.py provision_tenant \
  --schema cliente_demo \
  --name "Cliente Demo" \
  --domain cliente-demo.localhost \
  --admin_email admin@cliente-demo.com
```

Este comando realiza lo siguiente:

- crea el `Client` con su esquema aislado
- crea el `Domain` asociado
- crea el usuario administrador del inquilino
- cambia al esquema del inquilino
- crea los grupos `tenant_admin`, `tenant_operator`, `tenant_viewer` y el grupo legado `tenant_member`
- agrega al usuario administrador a los grupos `tenant_admin` y `tenant_member`

El aprovisionamiento no asigna permisos de Django a ninguno de esos grupos. En particular, `tenant_admin` queda sin permisos al crearse. El proyecto consumidor debe definir qué modelos y acciones puede administrar cada rol.

La lógica real ya está implementada en el comando de gestión del paquete y es la referencia correcta para este flujo.

---

### 3. Grupos y permisos

La seguridad del sistema se apoya en los grupos y permisos de Django, no solo en propiedades del modelo.

Los roles definidos por el usuario personalizado son:

- `public_admin`
- `tenant_admin`
- `tenant_operator`
- `tenant_viewer`
- `tenant_member`

Las reglas clave son:

- `public_admin` no debe estar asociado a un inquilino
- `tenant_admin` debe pertenecer a un inquilino
- `tenant_operator` y `tenant_viewer` deben pertenecer a un inquilino
- `tenant_member` se conserva como rol legado de solo lectura
- los permisos de Django se gestionan mediante `Group.permissions`, pero el core no los preasigna durante el aprovisionamiento
- `is_tenant_admin`, `is_tenant_operator`, `is_tenant_viewer` e `is_tenant_member` reflejan roles explícitos y su jerarquía

Ejemplo:

```python
from django.contrib.auth.models import Group
from django.contrib.auth import get_user_model

User = get_user_model()

admin_group, _ = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
operator_group, _ = Group.objects.get_or_create(name=User.TENANT_OPERATOR_ROLE)
viewer_group, _ = Group.objects.get_or_create(name=User.TENANT_VIEWER_ROLE)

user.groups.add(operator_group)
```

Asigna únicamente el rol que corresponda al usuario. Los permisos de Django que necesite cada rol deben limitarse a las operaciones del negocio; evita conceder `Permission.objects.all()` de forma indiscriminada.

El aprovisionamiento del core crea los grupos sin permisos. Después de crear el inquilino, el proyecto consumidor puede asignar explícitamente a cada grupo los permisos que requiera su aplicación. No dependas de que `tenant_admin` tenga permisos sobre usuarios, grupos u otros modelos por defecto.

---

### 4. Qué debe crear el consumidor del paquete

El paquete core debe permanecer neutral. La creación de inquilinos y dominios para cada cliente debe quedar en el proyecto consumidor, porque ese flujo suele estar ligado a:

- facturación
- incorporación de clientes
- registro de clientes
- dominio personalizado
- políticas internas del negocio

Es decir, el core ofrece la infraestructura, pero el proyecto consumidor define la API de aprovisionamiento.

Un patrón recomendado es crear una vista o servicio propio:

```python
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django_tenants.utils import schema_context

from welcomp_saas_core.tenants.models import Client, Domain

User = get_user_model()


def provision_tenant_for_customer(
    schema_name,
    name,
    domain_name,
    admin_email,
    password,
    role=User.TENANT_OPERATOR_ROLE,
):
    role_names = (
        User.TENANT_ADMIN_ROLE,
        User.TENANT_OPERATOR_ROLE,
        User.TENANT_VIEWER_ROLE,
        User.TENANT_MEMBER_ROLE,
    )
    if role not in role_names:
        raise ValueError("El rol indicado no está permitido para un inquilino.")

    tenant = Client.objects.create(schema_name=schema_name, name=name)
    Domain.objects.create(domain=domain_name, tenant=tenant, is_primary=True)

    admin_user = User.objects.create_user(
        email=admin_email,
        password=password,
        tenant=tenant,
        is_staff=role == User.TENANT_ADMIN_ROLE,
    )

    with schema_context(schema_name):
        groups = {
            role_name: Group.objects.get_or_create(name=role_name)[0]
            for role_name in role_names
        }
        admin_user.groups.add(groups[role])

    return tenant
```

El ejemplo crea los grupos base y asigna solo el rol solicitado. Configura los permisos de Django por aplicación y acción; no concedas `Permission.objects.all()` indiscriminadamente. Esto mantiene el core desacoplado de las reglas comerciales del consumidor.

---

### 5. Recomendación de escala

Si tienes 100 clientes o más, no debes crear inquilinos manualmente. Lo ideal es:

- una API interna del proyecto consumidor
- un servicio de incorporación de clientes
- validación de dominio
- creación automática del inquilino, el dominio y el administrador
- manejo de errores y reintentos
- registro de auditoría

El core no debe acoplarse a un único negocio; solo expone los bloques básicos para que cada proyecto los use de manera segura.

---

## Protección de modelos y administradores de negocio

Además de los roles y permisos base del core, existen dos protecciones recomendadas para cualquier modelo del proyecto consumidor que dependa del inquilino:

- `TenantScopedModelMixin`: fuerza que todo registro esté asociado a un inquilino real y nunca al inquilino público
- `TenantScopedAdminMixin`: fuerza que el panel de administración del consumidor use el inquilino de la solicitud actual y no permita seleccionar otro

Ejemplo de uso:

```python
from django.db import models
from welcomp_saas_core.core.utils import TenantScopedModelMixin


class Device(TenantScopedModelMixin):
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)
```

```python
from django.contrib import admin
from welcomp_saas_core.core.utils import TenantScopedAdminMixin


@admin.register(Device)
class DeviceAdmin(TenantScopedAdminMixin, admin.ModelAdmin):
    list_display = ["name", "tenant", "is_active"]
```

Estas dos piezas ayudan a evitar el problema más común en SaaS multiinquilino:

- un modelo de negocio con una clave foránea al inquilino visible en el panel de administración
- un administrador de inquilino que puede seleccionar el inquilino público o uno ajeno
- registros de negocio asociados al esquema `public`

La recomendación es clara:

- `tenant_admin`, `tenant_operator` y `tenant_viewer` son los roles base del core
- `tenant_member` se conserva como alias legado de visor
- los modelos de negocio del consumidor deben heredar del mixin de inquilino
- los paneles de administración del consumidor deben usar el mixin correspondiente para fijar el inquilino actual y ocultar su selección

Esto mantiene el core neutral, reutilizable y seguro a la vez.

---

## Uso básico

### 1. Crear un inquilino

```python
from welcomp_saas_core.tenants.models import Client

client = Client.objects.create(
    schema_name="cliente_demo",
    name="Cliente Demo",
)
```

### 2. Crear un usuario asociado al inquilino

```python
from django.contrib.auth import get_user_model

User = get_user_model()

user = User.objects.create_user(
    email="admin@cliente-demo.com",
    password="secret123",
    tenant=client,
)
```

### 3. Asignar un rol dentro del inquilino

```python
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django_tenants.utils import schema_context

User = get_user_model()

with schema_context(client.schema_name):
    admin_group, _ = Group.objects.get_or_create(name=User.TENANT_ADMIN_ROLE)
    user.groups.add(admin_group)
```

### 4. Consultar permisos

```python
user.is_tenant_admin
user.is_tenant_operator
user.is_tenant_viewer
user.is_tenant_member
user.has_tenant_role("tenant_admin")
user.has_tenant_role("tenant_operator")
user.has_tenant_role("tenant_viewer")
user.is_public_admin
```

---

## Flujo recomendado de autenticación

El core incorpora JWT con contexto del inquilino para validar que el usuario y el inquilino coinciden.

El flujo típico es:

1. el usuario accede mediante el dominio o subdominio del inquilino
2. el middleware valida el inquilino actual
3. el token JWT incluye los metadatos del inquilino
4. el backend valida que el usuario pertenece al inquilino correcto
5. la vista o clase de permisos decide si la acción está autorizada

Esto evita que un usuario de un inquilino pueda operar sobre otro.

El middleware JWT no cambia de esquema para seguir un cliente arbitrario indicado por el token. El cliente del token debe coincidir con el que el middleware de `django-tenants` resolvió a partir del dominio de la solicitud; si no coincide o no existe, la solicitud se rechaza. En rutas API se devuelve un error JSON `403`; el panel de administración conserva el manejo HTML de Django.

## WebSockets con Channels

El router ASGI del core se importa después de inicializar Django y se usa para las conexiones WebSocket:

```python
import os
from channels.routing import ProtocolTypeRouter
from django.core.asgi import get_asgi_application
from welcomp_saas_core.tenants.routing import tenant_ws_router

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django_asgi_app = get_asgi_application()

application = ProtocolTypeRouter({
    "http": django_asgi_app,
    "websocket": tenant_ws_router,
})
```

`TenantChannelsMiddleware` resuelve el dominio en el esquema público, agrega `tenant`, `tenant_schema` y `tenant_domain` al `scope`, y rechaza conexiones anónimas o asociadas a otro cliente. Define `websocket_urlpatterns` en `routing.py` de tus apps para que el core las descubra desde `TENANT_APPS`. Para consultas ORM síncronas en consumidores asíncronos, usa `tenant_database_sync_to_async`; establece el esquema para cada operación y lo restaura al terminar.

En producción, configura `ASGI_APPLICATION`, un servidor ASGI como Daphne y una capa de Channels basada en Redis. Publica el tráfico WebSocket a través del proxy inverso HTTPS y no expongas el puerto interno de Daphne directamente a Internet.

---

## Patrón de integración para nuevos proyectos

La recomendación es mantener esta separación:

- `welcomp_saas_core`: infraestructura reutilizable
- `proyecto consumidor`: lógica de negocio y modelos del dominio
- `app de consumo`: puntos de acceso, serializadores, vistas y casos de uso del producto

Ejemplo de estructura:

```text
mi_proyecto/
    apps/
        facturacion/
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

- `tenants`: inquilino, dominio y contexto multiinquilino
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

## Próximas mejoras sugeridas

Las siguientes evoluciones naturales son:

- facturación y suscripciones por inquilino
- auditoría y trazabilidad de acciones
- permisos finos por recurso
- subinquilinos o jerarquías de organización
- límites, cuotas y planes por cliente
- paneles de administración globales
- webhooks e integraciones externas
- SSO y OAuth

---

## Estado actual

La base ya incluye una capa funcional para:

- autenticación consciente del inquilino
- aislamiento por cliente
- validación de roles y pertenencia
- control de permisos por rol y acción
- administración pública frente a administración por inquilino
- extensibilidad para múltiples proyectos
- instalación como dependencia reutilizable

---

## Licencia

MIT

---

## Resumen ejecutivo

Welcomp SaaS Core es una infraestructura multiinquilino reutilizable para Django, diseñada para ayudar a construir productos seguros, escalables y preparados para crecer con múltiples clientes sin duplicar la lógica base en cada proyecto.

Su objetivo no es resolver un caso de uso puntual, sino servir como eje compartido para varios productos futuros, cada uno con su propio dominio de negocio pero con la misma base sólida de arquitectura multiinquilino, roles y seguridad.


Su valor real no está en un caso de uso único, sino en convertir la capa de tenancy, usuarios, seguridad y permisos en una base común, mantenible y reutilizable para proyectos futuros.

---

## Posicionamiento del producto

Welcomp SaaS Core es una capa de infraestructura SaaS para Django, creada para equipos que desean acelerar la construcción de productos multiinquilino sin reinventar la base de seguridad y arquitectura cada vez que lanzan un nuevo cliente o aplicación.
