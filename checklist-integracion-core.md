# Checklist de integración para Welcomp SaaS Core

Esta guía ayuda a cualquier proyecto consumidor a integrar el core sin romper el patrón multi-tenant.

## 1. Modelo base

- El modelo de negocio debe heredar de `TenantScopedModelMixin`.
- No re-declarar el campo `tenant` en la clase del modelo.
- El `tenant` lo maneja el core y la request del usuario autenticado.

Ejemplo:

```python
from welcomp_saas_core.core.utils import TenantScopedModelMixin

class Device(TenantScopedModelMixin):
    name = models.CharField(max_length=120)
    mqtt_topic = models.CharField(max_length=255)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
```

## 2. Admin base

- El admin del modelo debe heredar de `TenantScopedAdminMixin`.
- No incluir `tenant` en `fields`, `fieldsets` ni en `exclude`.
- Dejar el tenant oculto/deshabilitado, no eliminado.

Ejemplo:

```python
from django.contrib import admin
from welcomp_saas_core.core.utils import TenantScopedAdminMixin

@admin.register(Device)
class DeviceAdmin(TenantScopedAdminMixin, admin.ModelAdmin):
    list_display = ("name", "mqtt_topic", "is_active", "created_at")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        ("General", {
            "fields": ("name", "mqtt_topic", "is_active")
        }),
    )
```

## 3. Formularios custom

Si usas un `ModelForm` custom:

- no hagas `exclude = ("tenant",)`
- solo oculta el campo si existe

```python
from django import forms

class DeviceForm(forms.ModelForm):
    class Meta:
        model = Device
        fields = "__all__"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "tenant" in self.fields:
            self.fields["tenant"].disabled = True
            self.fields["tenant"].widget = forms.HiddenInput()
```

## 4. Timestamps

- `created_at` y `updated_at` deben quedar como campos de solo lectura en el admin.
- No se deben incluir como campos editables.

```python
readonly_fields = ("created_at", "updated_at")
```

## 5. Reglas de seguridad

- El tenant del usuario debe ser el mismo que el del registro.
- Los registros de negocio nunca deben apuntar al tenant público.
- El admin del tenant no debe permitir elegir otro tenant.

## 6. Errores comunes

Evita estas prácticas:

- `fields = ("tenant", ...)`
- `exclude = ("tenant",)`
- `self.fields["tenant"]` sin verificar si existe
- incluir `created_at` o `updated_at` en campos editables

## 7. Regla final

Si el campo `tenant` está en tu modelo, el core debe ser quien lo gestione. El consumidor solo define la lógica de negocio, no la seguridad multi-tenant.
