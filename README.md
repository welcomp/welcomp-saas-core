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
```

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
