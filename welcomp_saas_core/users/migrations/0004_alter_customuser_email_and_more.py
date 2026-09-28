# Generado por Django 6.1.1 el 2026-09-28 a las 22:07.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenants', '0002_alter_client_options_alter_domain_options_and_more'),
        ('users', '0003_alter_customuser_is_public_admin_and_more'),
    ]

    operations = [
        migrations.AlterField(
            model_name='customuser',
            name='email',
            field=models.EmailField(max_length=254, unique=True, verbose_name='Email address'),
        ),
        migrations.AlterField(
            model_name='customuser',
            name='is_public_admin',
            field=models.BooleanField(default=False, help_text='Allow access to the public admin site.', verbose_name='Public administrator'),
        ),
        migrations.AlterField(
            model_name='customuser',
            name='tenant',
            field=models.ForeignKey(blank=True, help_text='The tenant this user belongs to.', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='users', to='tenants.client', verbose_name='Tenant'),
        ),
    ]
