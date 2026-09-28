# Generado por Django 6.1.1 el 2026-09-27 a las 00:32.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('users', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='customuser',
            name='is_public_admin',
            field=models.BooleanField(default=False, help_text='Designates whether this user can log into the public admin site.'),
        ),
    ]
