from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='PlatformSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('project_name', models.CharField(default='Secunity', help_text='Nombre visible del producto / plataforma.', max_length=120)),
                ('project_short_name', models.CharField(default='Secunity', help_text='Nombre corto usado en encabezados compactos.', max_length=60)),
                ('company_name', models.CharField(blank=True, default='', help_text='Nombre legal o comercial de la empresa.', max_length=120)),
                ('support_email', models.EmailField(blank=True, default='', help_text='Correo de soporte general.', max_length=254)),
                ('primary_color', models.CharField(default='#1f6feb', help_text='Color principal para branding.', max_length=20)),
                ('accent_color', models.CharField(default='#0ea5e9', help_text='Color secundario para branding.', max_length=20)),
                ('logo_url', models.URLField(blank=True, default='', help_text='URL del logotipo principal.')),
                ('favicon_url', models.URLField(blank=True, default='', help_text='URL del favicon.')),
                ('default_timezone', models.CharField(default='UTC', help_text='Zona horaria por defecto del sistema.', max_length=80)),
                ('default_language', models.CharField(default='es', help_text='Idioma principal del sistema.', max_length=10)),
                ('default_currency', models.CharField(default='USD', help_text='Moneda por defecto del sistema.', max_length=10)),
                ('maintenance_mode', models.BooleanField(default=False, help_text='Activa el modo de mantenimiento global.')),
                ('maintenance_message', models.TextField(blank=True, default='', help_text='Mensaje visible durante mantenimiento.')),
                ('allow_self_registration', models.BooleanField(default=True, help_text='Permite que nuevos usuarios creen tenants o cuentas.')),
                ('allow_tenant_signup', models.BooleanField(default=True, help_text='Permite registro de nuevos tenants.')),
                ('require_email_verification', models.BooleanField(default=True, help_text='Requiere verificación del correo del usuario.')),
                ('allow_tenant_creation', models.BooleanField(default=True, help_text='Permite crear tenants desde la plataforma.')),
                ('terms_url', models.URLField(blank=True, default='', help_text='URL de términos y condiciones.')),
                ('privacy_url', models.URLField(blank=True, default='', help_text='URL de privacidad.')),
                ('login_banner_text', models.TextField(blank=True, default='', help_text='Texto promocional o informativo del login.')),
                ('welcome_message', models.TextField(blank=True, default='', help_text='Mensaje de bienvenida para el panel principal.')),
                ('session_timeout_minutes', models.PositiveIntegerField(default=60, help_text='Tiempo de sesión en minutos.')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
            options={
                'verbose_name': 'Configuración de plataforma',
                'verbose_name_plural': 'Configuraciones de plataforma',
            },
        ),
    ]
