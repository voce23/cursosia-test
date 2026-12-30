from django import forms
from django.utils import timezone
from django.contrib.auth.forms import UserCreationForm

from .models import Usuario


class RegistroForm(UserCreationForm):
    """Crear una cuenta: nombre de usuario, correo y contraseña (dos veces). Django revisa la contraseña."""

    email = forms.EmailField(label="Correo electrónico")
    acepto = forms.BooleanField(
        label="Acepto los términos y condiciones y la política de privacidad", label_suffix="",  # sin los dos puntos: es una casilla, no un campo
        error_messages={"required": "Para crear tu cuenta tienes que aceptar los términos y la política de privacidad."},
    )

    class Meta:
        model = Usuario
        fields = ("username", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if Usuario.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ya existe una cuenta con ese correo.")
        return email

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.acepto_terminos_el = timezone.now()  # la fecha en que marcó la casilla: la prueba de que aceptó
        if commit:
            usuario.save()
        return usuario
