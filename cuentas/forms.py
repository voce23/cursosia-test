from django import forms
from django.utils import timezone
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .limites import dicho_para_una_persona, segundos_de_espera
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


class FormularioDeEntrada(AuthenticationForm):
    """Entrar. Si la persona se pasó del límite de contraseñas equivocadas, ni siquiera se prueba lo que escribió: se le dice cuánto esperar."""

    espera = 0  # los segundos que debe esperar; la vista los usa para responder 429 y Retry-After

    def clean(self):
        usuario = self.cleaned_data.get("username")
        espera = segundos_de_espera("entrar", self.request, usuario) if self.request is not None else 0
        if espera:
            self.espera = espera
            raise forms.ValidationError(
                f"Escribiste demasiadas contraseñas equivocadas. Por seguridad, espera {dicho_para_una_persona(espera)} antes de probar otra vez. "
                "Si olvidaste tu contraseña, usa «¿Olvidaste tu contraseña?».",
                code="bloqueado",
            )
        return super().clean()
