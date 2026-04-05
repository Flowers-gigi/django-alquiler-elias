from __future__ import annotations

import csv
import datetime
import io
from decimal import Decimal, ROUND_HALF_UP

from django import forms
from django.conf import settings

from .models import Alquiler, Categoria, Cliente, MetodoPago, Pelicula


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "descripcion"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nombre"].help_text = "Usa un nombre corto y único para identificar la categoría."
        self.fields["descripcion"].help_text = "Describe el tipo de películas que agrupa esta categoría."


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["nombre", "dni", "email", "telefono"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["nombre"].help_text = "Ingresa el nombre completo del cliente."
        self.fields["dni"].help_text = "Debe tener exactamente 8 dígitos y ser único."
        self.fields["email"].help_text = "Debe ser un correo único para poder identificarlo sin confusión."
        self.fields["telefono"].help_text = "Opcional, pero útil para contacto o seguimiento."


class ClienteImportCsvForm(forms.Form):
    archivo = forms.FileField(
        label="Archivo CSV",
        help_text="Sube un CSV con columnas: nombre,email,telefono",
    )

    required_columns = ("nombre", "email", "telefono")

    def clean_archivo(self):
        archivo = self.cleaned_data["archivo"]
        if not archivo.name.lower().endswith(".csv"):
            raise forms.ValidationError("El archivo debe tener extensión .csv.")

        try:
            content = archivo.read().decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise forms.ValidationError("El archivo CSV debe estar codificado en UTF-8.") from exc
        finally:
            archivo.seek(0)

        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames:
            raise forms.ValidationError("El CSV no tiene encabezados válidos.")

        normalized = tuple((field or "").strip().lower() for field in reader.fieldnames)
        if normalized != self.required_columns:
            raise forms.ValidationError("El CSV debe tener exactamente las columnas: nombre,email,telefono.")

        rows = []
        seen_emails = set()
        for index, row in enumerate(reader, start=2):
            nombre = (row.get("nombre") or "").strip()
            email = (row.get("email") or "").strip().lower()
            telefono = (row.get("telefono") or "").strip()

            if not nombre:
                raise forms.ValidationError(f"Fila {index}: el nombre es obligatorio.")
            if not email:
                raise forms.ValidationError(f"Fila {index}: el email es obligatorio.")
            if "@" not in email:
                raise forms.ValidationError(f"Fila {index}: el email no es válido.")
            if email in seen_emails:
                raise forms.ValidationError(f"Fila {index}: el email '{email}' está duplicado dentro del CSV.")
            if Cliente.objects.filter(email=email).exists():
                raise forms.ValidationError(f"Fila {index}: el email '{email}' ya existe en la base de datos.")

            seen_emails.add(email)
            rows.append({
                "nombre": nombre,
                "email": email,
                "telefono": telefono,
            })

        if not rows:
            raise forms.ValidationError("El CSV no contiene filas para importar.")

        self.cleaned_data["parsed_rows"] = rows
        return archivo


class PeliculaForm(forms.ModelForm):
    class Meta:
        model = Pelicula
        fields = ["titulo", "anio", "duracion_minutos", "director", "pais_origen", "categoria", "precio_alquiler", "stock", "slug"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["categoria"].queryset = Categoria.objects.filter(is_active=True)
        self.fields["titulo"].strip = False
        self.fields["titulo"].help_text = "Escribe el título tal como quieres verlo en listados y reportes."
        self.fields["anio"].help_text = "No puede ser mayor al año actual."
        self.fields["duracion_minutos"].help_text = "Duración total de la película en minutos."
        self.fields["director"].help_text = "Opcional, pero útil para búsquedas y fichas técnicas."
        self.fields["pais_origen"].help_text = "País principal de producción de la película."
        self.fields["categoria"].help_text = "Solo se muestran categorías activas."
        self.fields["precio_alquiler"].help_text = "Precio base que se copiará al crear un alquiler."
        self.fields["stock"].help_text = "Cantidad disponible para nuevos alquileres."
        self.fields["slug"].help_text = "Si lo ingresas manualmente, debe empezar con elias--17."

    def clean_anio(self):
        anio = self.cleaned_data.get('anio')
        if anio and anio > datetime.date.today().year:
            raise forms.ValidationError("El año no puede ser mayor al actual.")
        return anio

    def clean_titulo(self):
        titulo = (self.cleaned_data.get("titulo") or "").strip()
        if not titulo:
            raise forms.ValidationError("El título no puede estar vacío.")
        return titulo

    def clean_slug(self):
        slug = self.cleaned_data.get('slug')
        if slug and not slug.startswith("elias--17"):
            raise forms.ValidationError("El slug debe empezar con 'elias--17'.")
        return slug

    def clean_precio_alquiler(self):
        precio = self.cleaned_data.get("precio_alquiler")
        minimo = getattr(settings, "MIN_PRECIO_ALQUILER", Decimal("1.00"))
        if precio is not None and precio < minimo:
            raise forms.ValidationError(f"El precio de alquiler no puede ser menor a {minimo}.")
        return precio


class PrecioCategoriaLoteForm(forms.Form):
    TIPO_AJUSTE_CHOICES = [
        ("fijo", "Monto fijo"),
        ("porcentaje", "Porcentaje"),
    ]

    categoria = forms.ModelChoiceField(
        queryset=Categoria.objects.filter(is_active=True),
        label="Categoría",
        help_text="Se actualizarán las películas activas de esta categoría.",
    )
    tipo_ajuste = forms.ChoiceField(
        choices=TIPO_AJUSTE_CHOICES,
        label="Tipo de ajuste",
        help_text="Elige si el valor se aplicará como monto fijo o como porcentaje.",
    )
    valor = forms.DecimalField(
        max_digits=8,
        decimal_places=2,
        label="Valor del ajuste",
        help_text="Usa positivo para aumentar y negativo para reducir.",
    )

    def calcular_nuevo_precio(self, precio_actual: Decimal) -> Decimal:
        tipo = self.cleaned_data["tipo_ajuste"]
        valor = self.cleaned_data["valor"]
        if tipo == "fijo":
            nuevo_precio = precio_actual + valor
        else:
            nuevo_precio = precio_actual + (precio_actual * valor / Decimal("100"))
        return nuevo_precio.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def clean(self):
        cleaned_data = super().clean()
        categoria = cleaned_data.get("categoria")
        valor = cleaned_data.get("valor")
        if categoria and not categoria.peliculas.filter(is_active=True).exists():
            raise forms.ValidationError("La categoría seleccionada no tiene películas activas para actualizar.")
        if valor is None:
            return cleaned_data

        peliculas = categoria.peliculas.filter(is_active=True) if categoria else []
        for pelicula in peliculas:
            nuevo_precio = self.calcular_nuevo_precio(pelicula.precio_alquiler)
            if nuevo_precio < 0:
                raise forms.ValidationError(
                    f"El ajuste dejaría un precio negativo para '{pelicula.titulo}'."
                )
        return cleaned_data


class AlquilerCreateForm(forms.ModelForm):
    class Meta:
        model = Alquiler
        fields = ["cliente", "pelicula", "metodo_pago", "fecha_alquiler", "fecha_devolucion", "precio"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["cliente"].queryset = Cliente.objects.filter(is_active=True)
        self.fields["pelicula"].queryset = Pelicula.objects.filter(is_active=True)
        self.fields["metodo_pago"].queryset = MetodoPago.objects.filter(is_active=True)
        self.fields["cliente"].help_text = "Solo se muestran clientes activos."
        self.fields["pelicula"].help_text = "Solo se muestran películas activas con datos vigentes."
        self.fields["metodo_pago"].help_text = "Opcional. Úsalo cuando quieras registrar cómo se cobrará el alquiler."
        self.fields["fecha_alquiler"].help_text = "Fecha en la que se registra el alquiler."
        self.fields["fecha_devolucion"].help_text = "Opcional al inicio, pero no puede ser anterior a la fecha de alquiler."
        self.fields["precio"].help_text = "Si lo dejas vacío, se usará el precio actual de la película."

    def clean_pelicula(self):
        pelicula = self.cleaned_data.get("pelicula")
        if pelicula and pelicula.stock <= 0:
            raise forms.ValidationError("No hay stock disponible para esta película.")
        return pelicula

    def clean(self):
        cleaned_data = super().clean()
        fecha_alquiler = cleaned_data.get("fecha_alquiler")
        fecha_devolucion = cleaned_data.get("fecha_devolucion")
        if fecha_alquiler and fecha_devolucion and fecha_devolucion < fecha_alquiler:
            raise forms.ValidationError("La fecha de devolución no puede ser anterior a la fecha de alquiler.")
        return cleaned_data


class MarcarPagadoForm(forms.Form):
    fecha_devolucion = forms.DateField(
        required=False,
        label="Fecha de devolución (opcional)",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Si no la indicas, se usará la fecha actual al marcar el alquiler como pagado.",
    )


class CobroMasivoForm(forms.Form):
    alquiler_ids = forms.CharField(
        label="IDs de alquiler",
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Ejemplo: 1,2,3"}),
        help_text="Ingresa IDs separados por coma, espacio o salto de línea.",
    )
    fecha_devolucion = forms.DateField(
        required=False,
        label="Fecha de devolución para todos (opcional)",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Si la defines, se aplicará la misma fecha a todos los alquileres procesados.",
    )

    def clean_alquiler_ids(self):
        raw_value = self.cleaned_data["alquiler_ids"]
        normalized = raw_value.replace("\n", ",").replace(" ", ",")
        tokens = [token.strip() for token in normalized.split(",") if token.strip()]
        if not tokens:
            raise forms.ValidationError("Debes ingresar al menos un ID de alquiler.")

        invalid_tokens = [token for token in tokens if not token.isdigit()]
        if invalid_tokens:
            raise forms.ValidationError(
                f"Los siguientes valores no son IDs válidos: {', '.join(invalid_tokens)}."
            )

        ids = []
        for token in tokens:
            value = int(token)
            if value not in ids:
                ids.append(value)
        self.cleaned_data["parsed_ids"] = ids
        return raw_value

    def clean(self):
        cleaned_data = super().clean()
        ids = cleaned_data.get("parsed_ids")
        fecha_devolucion = cleaned_data.get("fecha_devolucion")
        if not ids:
            return cleaned_data

        alquileres = list(
            Alquiler.objects.filter(pk__in=ids).select_related("cliente", "pelicula")
        )
        encontrados = {alquiler.pk for alquiler in alquileres}
        faltantes = [str(pk) for pk in ids if pk not in encontrados]
        if faltantes:
            raise forms.ValidationError(
                f"No existen estos alquileres: {', '.join(faltantes)}."
            )

        errores = []
        for alquiler in alquileres:
            if alquiler.anulado:
                errores.append(f"#{alquiler.pk} está anulado")
            elif alquiler.pagado:
                errores.append(f"#{alquiler.pk} ya está pagado")
            elif fecha_devolucion and fecha_devolucion < alquiler.fecha_alquiler:
                errores.append(f"#{alquiler.pk} tendría devolución anterior al alquiler")

        if errores:
            raise forms.ValidationError(
                "No se puede procesar el cobro masivo: " + "; ".join(errores) + "."
            )

        self.cleaned_data["alquileres"] = alquileres
        return cleaned_data


class SimularVentasForm(forms.Form):
    numero_ventas = forms.IntegerField(
        min_value=1,
        max_value=200,
        label="Cantidad de ventas a simular",
        help_text="Número de alquileres pagados que el sistema intentará generar.",
    )
    desde = forms.DateField(
        required=False,
        label="Desde (opcional)",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Inicio del rango de fechas para la simulación.",
    )
    hasta = forms.DateField(
        required=False,
        label="Hasta (opcional)",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Fin del rango de fechas para la simulación.",
    )

    def clean(self):
        cleaned = super().clean()
        desde = cleaned.get("desde")
        hasta = cleaned.get("hasta")

        if desde and hasta and desde > hasta:
            raise forms.ValidationError("La fecha 'Desde' no puede ser posterior a 'Hasta'.")

        if not desde and not hasta:
            today = datetime.date.today()
            cleaned["desde"] = today
            cleaned["hasta"] = today

        return cleaned


class AlquilerSearchForm(forms.Form):
    cliente = forms.ModelChoiceField(
        queryset=Cliente.objects.filter(is_active=True),
        required=False,
        label="Cliente",
        empty_label="Todos los clientes",
        help_text="Filtra por un cliente activo específico.",
    )
    pelicula = forms.ModelChoiceField(
        queryset=Pelicula.objects.filter(is_active=True),
        required=False,
        label="Película",
        empty_label="Todas las películas",
        help_text="Filtra por una película activa específica.",
    )
    pagado = forms.ChoiceField(
        required=False,
        label="Estado de pago",
        choices=[('', 'Todos'), ('True', 'Pagados'), ('False', 'Pendientes')],
        help_text="Permite ver solo pagados, pendientes o todos.",
    )
    fecha_alquiler_desde = forms.DateField(
        required=False,
        label="Fecha de alquiler desde",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Muestra alquileres desde esta fecha en adelante.",
    )
    fecha_alquiler_hasta = forms.DateField(
        required=False,
        label="Fecha de alquiler hasta",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Muestra alquileres hasta esta fecha.",
    )
    fecha_devolucion_desde = forms.DateField(
        required=False,
        label="Fecha de devolución desde",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Filtra por devoluciones registradas desde esta fecha.",
    )
    fecha_devolucion_hasta = forms.DateField(
        required=False,
        label="Fecha de devolución hasta",
        widget=forms.DateInput(attrs={"type": "date"}),
        help_text="Filtra por devoluciones registradas hasta esta fecha.",
    )

