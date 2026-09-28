# Generado por Django 6.1.1 el 2026-09-28 a las 22:07.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('welcomp_core', '0001_initial'),
    ]

    operations = [
        migrations.AlterModelOptions(
            name='platformsettings',
            options={'verbose_name': 'Platform settings', 'verbose_name_plural': 'Platform settings'},
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='accent_color',
            field=models.CharField(default='#0ea5e9', help_text='The accent brand color.', max_length=20, verbose_name='Accent color'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='allow_self_registration',
            field=models.BooleanField(default=True, help_text='Allow new users to create tenants or accounts.', verbose_name='Allow self-registration'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='allow_tenant_creation',
            field=models.BooleanField(default=True, help_text='Allow tenant creation from the platform.', verbose_name='Allow tenant creation'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='allow_tenant_signup',
            field=models.BooleanField(default=True, help_text='Allow new tenants to sign up.', verbose_name='Allow tenant sign-up'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='company_name',
            field=models.CharField(blank=True, default='', help_text='The legal or commercial name of the company.', max_length=120, verbose_name='Company name'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='created_at',
            field=models.DateTimeField(auto_now_add=True, verbose_name='Created at'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='default_currency',
            field=models.CharField(default='USD', help_text="The system's default currency.", max_length=10, verbose_name='Default currency'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='default_language',
            field=models.CharField(default='en', help_text="The system's default language.", max_length=10, verbose_name='Default language'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='default_timezone',
            field=models.CharField(default='UTC', help_text="The system's default time zone.", max_length=80, verbose_name='Default time zone'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='favicon_url',
            field=models.URLField(blank=True, default='', help_text='The URL of the favicon.', verbose_name='Favicon URL'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='login_banner_text',
            field=models.TextField(blank=True, default='', help_text='Promotional or informational text displayed on the login page.', verbose_name='Login banner text'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='logo_url',
            field=models.URLField(blank=True, default='', help_text='The URL of the primary logo.', verbose_name='Logo URL'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='maintenance_message',
            field=models.TextField(blank=True, default='', help_text='The message displayed while maintenance mode is enabled.', verbose_name='Maintenance message'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='maintenance_mode',
            field=models.BooleanField(default=False, help_text='Enable platform-wide maintenance mode.', verbose_name='Maintenance mode'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='primary_color',
            field=models.CharField(default='#1f6feb', help_text='The primary brand color.', max_length=20, verbose_name='Primary color'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='privacy_url',
            field=models.URLField(blank=True, default='', help_text='The URL of the privacy policy.', verbose_name='Privacy policy URL'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='project_name',
            field=models.CharField(default='Secunity', help_text='The name displayed for the product or platform.', max_length=120, verbose_name='Project name'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='project_short_name',
            field=models.CharField(default='Secunity', help_text='The short name used in compact headers.', max_length=60, verbose_name='Project short name'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='require_email_verification',
            field=models.BooleanField(default=True, help_text='Require users to verify their email address.', verbose_name='Require email verification'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='session_timeout_minutes',
            field=models.PositiveIntegerField(default=60, help_text='The session duration in minutes.', verbose_name='Session timeout in minutes'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='support_email',
            field=models.EmailField(blank=True, default='', help_text='The general support email address.', max_length=254, verbose_name='Support email'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='terms_url',
            field=models.URLField(blank=True, default='', help_text='The URL of the terms and conditions.', verbose_name='Terms URL'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='updated_at',
            field=models.DateTimeField(auto_now=True, verbose_name='Updated at'),
        ),
        migrations.AlterField(
            model_name='platformsettings',
            name='welcome_message',
            field=models.TextField(blank=True, default='', help_text='The welcome message displayed on the main dashboard.', verbose_name='Welcome message'),
        ),
    ]
