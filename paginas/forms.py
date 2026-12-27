from django import forms

from .models import MensajeContacto


class ContactoForm(forms.ModelForm):
    """El formulario de contacto: Django arma los campos desde el modelo y valida lo que llega."""

    class Meta:
        model = MensajeContacto
        fields = ["nombre", "correo", "mensaje"]
        widgets = {"mensaje": forms.Textarea(attrs={"rows": 6})}

    def clean_mensaje(self):
        mensaje = self.cleaned_data["mensaje"].strip()
        if len(mensaje) < 10:
            raise forms.ValidationError("Escribe un mensaje un poco más largo (al menos 10 letras).")
        return mensaje
