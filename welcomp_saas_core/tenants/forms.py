from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

from .services import TenantProvisioningError, validate_tenant_provisioning


class TenantProvisioningForm(forms.Form):
    name = forms.CharField(label=_('Tenant name'), max_length=100)
    schema_name = forms.CharField(
        label=_('Schema name'),
        max_length=63,
        help_text=_('Schema names must contain 1 to 63 characters and cannot start with "pg_".'),
    )
    domain_name = forms.CharField(label=_('Primary domain'), max_length=253)
    admin_email = forms.EmailField(label=_('Administrator email'))
    admin_password = forms.CharField(
        label=_('Administrator password'),
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    password_confirmation = forms.CharField(
        label=_('Confirm administrator password'),
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    on_trial = forms.BooleanField(label=_('On trial'), required=False, initial=True)
    paid_until = forms.DateField(
        label=_('Paid until'),
        required=False,
        widget=forms.DateInput(attrs={'type': 'date'}),
    )

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('admin_password')
        confirmation = cleaned_data.get('password_confirmation')

        if password and confirmation and password != confirmation:
            self.add_error('password_confirmation', _('Passwords do not match.'))

        required_fields = ('name', 'schema_name', 'domain_name', 'admin_email')
        if all(field in cleaned_data for field in required_fields):
            try:
                validate_tenant_provisioning(
                    name=cleaned_data['name'],
                    schema_name=cleaned_data['schema_name'],
                    domain_name=cleaned_data['domain_name'],
                    admin_email=cleaned_data['admin_email'],
                )
            except TenantProvisioningError as error:
                for field, messages in error.errors.items():
                    target = field if field in self.fields else None
                    for message in messages:
                        self.add_error(target, ValidationError(message))

        return cleaned_data