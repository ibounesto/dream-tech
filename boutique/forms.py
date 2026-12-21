from django import forms
from django.contrib.auth.models import User
from django.core.validators import RegexValidator

from .models import Order


class CheckoutForm(forms.ModelForm):
    key = forms.UUIDField(widget=forms.HiddenInput)
    phone = forms.CharField(
        label="Téléphone", max_length=25,
        validators=[RegexValidator(r"^\+?[0-9][0-9 .()-]{6,23}[0-9]$", "Saisis un numéro de téléphone valide.")],
    )

    class Meta:
        model = Order
        fields = ("name", "email", "phone", "city", "address")
        widgets = {"address": forms.Textarea(attrs={"rows": 3})}


class QuantityForm(forms.Form):
    quantity = forms.IntegerField(min_value=1, max_value=99)


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name")
        labels = {"first_name": "Prénom", "last_name": "Nom"}



class ReturnForm(forms.Form):
    reason = forms.CharField(max_length=1000)
