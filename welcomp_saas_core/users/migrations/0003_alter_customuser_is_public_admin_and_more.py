# Generado por Django 6.1.1 el 2026-09-27 a las 22:09.

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tenants', '0001_initial'),
        ('users', '0002_customuser_is_public_admin'),
    ]

    operations = [
        migrations.AlterField(
            model_name='customuser',
            name='is_public_admin',
            field=models.BooleanField(default=False, help_text='Permite acceder al admin público'),
        ),
        migrations.AlterField(
            model_name='customuser',
            name='tenant',
            field=models.ForeignKey(blank=True, help_text='Tenant al que pertenece este usuario', null=True, on_delete=django.db.models.deletion.CASCADE, related_name='users', to='tenants.client'),
        ),
    ]
