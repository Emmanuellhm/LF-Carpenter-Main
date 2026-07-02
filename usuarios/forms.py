"""
usuarios/forms.py
=================
Formularios de validación y edición para el perfil de clientes.

Define:
  - UserProfileForm: Formulario de modelo (ModelForm) basado en el modelo User personalizado
    que permite modificar los campos básicos del cliente (nombre, teléfono, ciudad y avatar).
"""

from django import forms
from core.models import User

class UserProfileForm(forms.ModelForm):
    """
    Formulario para actualizar los datos personales de un usuario cliente.

    Campos editados:
      - full_name : Nombre completo del cliente.
      - phone     : Teléfono de contacto.
      - city      : Ciudad de residencia.
      - avatar    : Imagen de perfil.

    Los widgets incluyen clases CSS Bootstrap/Tailwind ('form-control') y placeholders
    adecuados para mantener la consistencia del diseño de la aplicación.
    """
    class Meta:
        model = User
        fields = ['full_name', 'phone', 'city', 'avatar']
        widgets = {
            'full_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre completo'}),
            'phone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Teléfono'}),
            'city': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ciudad'}),
            'avatar': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }
