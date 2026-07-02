"""
core/forms.py
=============
Formularios del módulo core de LF Carpinter.

Formularios definidos:
    - LoginForm              : Autenticación con email y contraseña.
    - UserRegistroForm       : Registro de nuevo usuario general (cliente).
    - CarpinteroRegistroForm : Registro de nuevo carpintero (requiere aprobación admin).
    - PasswordRecoveryForm   : Solicitud de recuperación de contraseña.
    - SetNewPasswordForm     : Establecer nueva contraseña (con token).
    - ContactForm            : Formulario de contacto público.

Catálogo de especialidades:
    ESPECIALIDADES_CHOICES define las 20 especialidades estándar disponibles
    para carpinteros. La opción 'otro' activa un campo de texto libre en la UI
    mediante JavaScript (ver templates/core/registro_carpintero.html).
"""

from django import forms
from django.contrib.auth.forms import SetPasswordForm, PasswordResetForm
from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode
from django.utils.encoding import force_str
from django.core.exceptions import ValidationError
from .models import User


# ─── Catálogo de Especialidades ──────────────────────────────────────────────
# Lista de 20 especialidades estándar para el registro de carpinteros.
# La opción ('otro', 'Otro (especifica)') activa un campo de texto libre
# en el formulario mediante JavaScript para especialidades personalizadas.
ESPECIALIDADES_CHOICES = [
    ('', '-- Selecciona una especialidad --'),
    ('Muebles a medida', 'Muebles a medida'),
    ('Cocinas', 'Cocinas'),
    ('Puertas y ventanas', 'Puertas y ventanas'),
    ('Escaleras', 'Escaleras'),
    ('Pisos de madera', 'Pisos de madera'),
    ('Closets y armarios', 'Closets y armarios'),
    ('Decks y Terrazas', 'Decks y Terrazas'),
    ('Restauración', 'Restauración'),
    ('Acabados y Barniz', 'Acabados y Barniz'),
    ('Tallado artístico', 'Tallado artístico'),
    ('Muebles de oficina', 'Muebles de oficina'),
    ('Marcos y molduras', 'Marcos y molduras'),
    ('Techos y cielos rasos', 'Techos y cielos rasos'),
    ('Muebles de baño', 'Muebles de baño'),
    ('Comedores', 'Comedores'),
    ('Alcobas', 'Alcobas'),
    ('Muebles infantiles', 'Muebles infantiles'),
    ('Decoración rústica', 'Decoración rústica'),
    ('Madera exterior', 'Madera exterior'),
    ('Estructuras', 'Estructuras'),
    ('otro', 'Otro (especifica)'),
]


class LoginForm(forms.Form):
    """
    Formulario de autenticación con email y contraseña.

    Se utiliza en la vista login_view (core/views.py).
    La validación real del usuario (verificar contraseña, is_active, etc.)
    ocurre en la vista, no en el formulario.

    Campos:
        email       : Email del usuario (campo de login principal).
        password    : Contraseña en texto plano (se valida contra el hash en BD).
        remember_me : Si True, la sesión dura 2 semanas; si False, expira al cerrar browser.
    """
    email = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'tu@email.com',
            'autocomplete': 'email'
        })
    )
    password = forms.CharField(
        label='Contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': '••••••••',
            'autocomplete': 'current-password'
        })
    )
    remember_me = forms.BooleanField(
        required=False,
        label='Recordarme',
        widget=forms.CheckboxInput(attrs={
            'class': 'w-4 h-4 text-amber-600 border-stone-300 rounded focus:ring-amber-500'
        })
    )


class UserRegistroForm(forms.ModelForm):
    """
    Formulario de registro para usuarios generales (clientes).

    Extiende ModelForm del modelo User. Al validarse exitosamente,
    la vista registro_usuario (core/views.py) crea el usuario con
    is_active=False y envía el email de confirmación.

    Validaciones personalizadas:
        clean_email()     : Verifica que el email no esté ya registrado.
        clean_password2() : Verifica que las dos contraseñas coincidan.

    Campos del modelo incluidos: full_name, email, phone, city
    Campos adicionales (no en el modelo): password, password2, accept_terms
    """
    # Campo de contraseña con mínimo 8 caracteres
    password = forms.CharField(
        label='Contraseña',
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Mínimo 8 caracteres'
        })
    )

    # Campo de confirmación de contraseña (para detectar errores de tipeo)
    password2 = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Repite tu contraseña'
        })
    )

    # Aceptación de términos obligatoria (requerido=True)
    accept_terms = forms.BooleanField(
        required=True,
        label='Acepto los términos y condiciones',
        widget=forms.CheckboxInput(attrs={
            'class': 'w-4 h-4 text-amber-600 border-stone-300 rounded focus:ring-amber-500'
        })
    )

    class Meta:
        model = User
        fields = ['full_name', 'email', 'phone', 'city', 'password']
        widgets = {
            'full_name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
                'placeholder': 'Nombre completo'
            }),
            'email': forms.EmailInput(attrs={
                'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
                'placeholder': 'tu@email.com'
            }),
            'phone': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
                'placeholder': '+57 300 123 4567'
            }),
            'city': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
                'placeholder': 'Ciudad'
            }),
        }

    def clean_email(self):
        """
        Validación del campo email: verifica unicidad.

        Se ejecuta automáticamente por Django al llamar form.is_valid().
        Si el email ya existe en la BD, lanza ValidationError con mensaje amigable.

        Returns:
            str: Email validado y limpio.

        Raises:
            ValidationError: Si el email ya está registrado.
        """
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('Ya existe un usuario con este correo electrónico.')
        return email

    def clean_password(self):
        """
        Validación de la fortaleza de la contraseña.
        """
        password = self.cleaned_data.get('password')
        if password:
            if len(password) < 8:
                raise forms.ValidationError('La contraseña debe tener al menos 8 caracteres.')
            if not any(char.isalpha() for char in password):
                raise forms.ValidationError('La contraseña debe contener al menos una letra.')
            if not any(char.isdigit() for char in password):
                raise forms.ValidationError('La contraseña debe contener al menos un número.')
        return password

    def clean_password2(self):
        """
        Validación de confirmación de contraseña.

        Verifica que password y password2 sean idénticos.
        Se ejecuta automáticamente por Django al llamar form.is_valid().

        Returns:
            str: password2 validado.

        Raises:
            ValidationError: Si las contraseñas no coinciden.
        """
        password = self.cleaned_data.get('password')
        password2 = self.cleaned_data.get('password2')
        if password and password2 and password != password2:
            raise forms.ValidationError('Las contraseñas no coinciden.')
        return password2


class CarpinteroRegistroForm(forms.Form):
    """
    Formulario de registro para carpinteros.

    No extiende ModelForm porque crea tanto un User como un Carpintero,
    por lo que la lógica de creación está en la vista registro_carpintero (core/views.py).

    Campos especiales:
        especialidad      : Selector con 20 opciones estándar (ESPECIALIDADES_CHOICES).
        especialidad_otro : Campo de texto libre visible solo cuando se elige 'otro'.
                            La lógica de visibilidad se controla con JavaScript en el template.
        hoja_vida         : PDF del currículum. OBLIGATORIO (required=True).
                            Es la base de la validación del administrador.

    Validaciones personalizadas:
        clean_email()     : Verifica unicidad del email.
        clean_password2() : Verifica que las contraseñas coincidan.
    """

    nombre = forms.CharField(
        label='Nombre completo',
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Nombre completo'
        })
    )

    email = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'tu@email.com'
        })
    )

    telefono = forms.CharField(
        label='Teléfono',
        max_length=20,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': '+57 300 123 4567'
        })
    )

    ciudad = forms.CharField(
        label='Ciudad',
        max_length=100,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Ciudad'
        })
    )

    # Selector de especialidad del catálogo estándar
    especialidad = forms.ChoiceField(
        label='Especialidad principal',
        choices=ESPECIALIDADES_CHOICES,
        widget=forms.Select(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'id': 'id_especialidad',  # ID usado por JavaScript para detectar cambios
        })
    )

    # Campo libre para especialidad personalizada (se muestra con JS cuando se elige 'otro')
    especialidad_otro = forms.CharField(
        label='Especifica tu especialidad',
        required=False,  # No requerido porque solo aplica cuando se elige 'otro'
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Ej: Tallas en madera, Carpintería náutica...',
            'id': 'id_especialidad_otro',  # ID usado por JavaScript para visibilidad
        })
    )

    experiencia = forms.IntegerField(
        label='Años de experiencia',
        min_value=0,
        max_value=50,
        widget=forms.NumberInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'min': '0',
            'max': '50'
        })
    )

    descripcion = forms.CharField(
        label='Descripción',
        required=False,
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition resize-none',
            'rows': '4',
            'placeholder': 'Cuéntanos sobre tu experiencia y especialidades...'
        })
    )

    # URL externa de portafolio (Behance, Instagram, sitio web, etc.)
    portafolio = forms.URLField(
        label='URL de portafolio (opcional)',
        required=False,
        widget=forms.URLInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'https://tusitio.com'
        })
    )

    # Hoja de vida en PDF: OBLIGATORIA para que el admin pueda validar al carpintero
    hoja_vida = forms.FileField(
        label='Hoja de vida (PDF)',
        required=True,  # Campo obligatorio: sin CV no se puede completar el registro
        widget=forms.FileInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'accept': '.pdf,.doc,.docx'  # Solo permite PDF y Word
        })
    )

    password = forms.CharField(
        label='Contraseña',
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Mínimo 8 caracteres'
        })
    )

    password2 = forms.CharField(
        label='Confirmar contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Repite tu contraseña'
        })
    )

    accept_terms = forms.BooleanField(
        required=True,
        label='Acepto los términos y condiciones',
        widget=forms.CheckboxInput(attrs={
            'class': 'w-4 h-4 text-amber-600 border-stone-300 rounded focus:ring-amber-500'
        })
    )

    def clean_email(self):
        """
        Validación del campo email: verifica unicidad.

        Raises:
            ValidationError: Si el email ya está registrado como usuario.
        """
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('Ya existe un usuario con este correo electrónico.')
        return email

    def clean_password(self):
        """
        Validación de la fortaleza de la contraseña.
        """
        password = self.cleaned_data.get('password')
        if password:
            if len(password) < 8:
                raise forms.ValidationError('La contraseña debe tener al menos 8 caracteres.')
            if not any(char.isalpha() for char in password):
                raise forms.ValidationError('La contraseña debe contener al menos una letra.')
            if not any(char.isdigit() for char in password):
                raise forms.ValidationError('La contraseña debe contener al menos un número.')
        return password

    def clean_password2(self):
        """
        Validación de confirmación de contraseña.

        Raises:
            ValidationError: Si las contraseñas no coinciden.
        """
        password = self.cleaned_data.get('password')
        password2 = self.cleaned_data.get('password2')
        if password and password2 and password != password2:
            raise forms.ValidationError('Las contraseñas no coinciden.')
        return password2


class PasswordRecoveryForm(forms.Form):
    """
    Formulario para solicitar recuperación de contraseña.

    El usuario ingresa su email y la vista password_recovery (core/views.py)
    busca el usuario y envía el email con el enlace de restablecimiento.

    No se informa si el email existe o no (por seguridad): siempre muestra
    el mismo mensaje de confirmación.
    """
    email = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'tu@email.com',
            'autocomplete': 'email'
        })
    )


class SetNewPasswordForm(SetPasswordForm):
    """
    Formulario para establecer una nueva contraseña usando un token seguro.

    Extiende SetPasswordForm de Django que ya incluye:
        - Validación de que las contraseñas coincidan
        - Validación de fortaleza de contraseña (AUTH_PASSWORD_VALIDATORS)
        - Invalidación automática del token tras el uso

    Se usa en la vista restablecer_contrasena_confirm (core/views.py)
    con la URL: /restablecer-contrasena/<uidb64>/<token>/

    Sobreescribe los widgets para aplicar los estilos de la plataforma.
    """
    new_password1 = forms.CharField(
        label='Nueva contraseña',
        min_length=8,
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Mínimo 8 caracteres'
        })
    )
    new_password2 = forms.CharField(
        label='Confirmar nueva contraseña',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Repite tu nueva contraseña'
        })
    )


class ContactForm(forms.Form):
    """
    Formulario de contacto público.

    Permite que cualquier visitante (autenticado o no) envíe un mensaje
    al administrador de la plataforma.

    Al enviarse, la vista contactanos (core/views.py) llama a
    email_service.send_contact_form_email() que envía el mensaje
    al correo del administrador configurado en EMAIL_HOST_USER.

    Campos:
        nombre  : Nombre del remitente.
        correo  : Email del remitente (para poder responderle).
        asunto  : Asunto del mensaje (opcional).
        mensaje : Cuerpo del mensaje.
    """
    nombre = forms.CharField(
        label='Nombre completo',
        max_length=255,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Tu nombre'
        })
    )
    correo = forms.EmailField(
        label='Correo electrónico',
        widget=forms.EmailInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'tu@email.com'
        })
    )
    asunto = forms.CharField(
        label='Asunto',
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition',
            'placeholder': 'Asunto del mensaje'
        })
    )
    mensaje = forms.CharField(
        label='Mensaje',
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 border border-stone-300 rounded-lg focus:ring-2 focus:ring-amber-500 focus:border-transparent transition resize-none',
            'rows': '5',
            'placeholder': 'Escribe tu mensaje aquí...'
        })
    )