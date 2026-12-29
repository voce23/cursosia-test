from django import forms

from .comprobantes import validar_comprobante


class ComprobanteForm(forms.Form):
    """Lo que sube el alumno en su pedido: la foto o el PDF de su comprobante, revisados antes de guardarse."""

    comprobante = forms.FileField(
        label="Tu comprobante",
        max_length=100,  # el largo del NOMBRE que trae el navegador; el archivo se guarda con un nombre generado
        validators=[validar_comprobante],
        widget=forms.ClearableFileInput(attrs={"accept": ".png,.jpg,.jpeg,.webp,.pdf,image/*,application/pdf"}),
        error_messages={"required": "Elige la foto o el PDF de tu comprobante.", "empty": "El archivo está vacío.", "max_length": "El nombre del archivo es demasiado largo."},
    )
