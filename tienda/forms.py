from __future__ import annotations

import datetime

from django import forms

from .models import Alquiler, Categoria, Cliente, Pelicula


class CategoriaForm(forms.ModelForm):
    class Meta:
        model = Categoria
        fields = ["nombre", "descripcion"]


class ClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ["nombre", "email", "telefono"]


class PeliculaForm(forms.ModelForm):
    class Meta:
        model = Pelicula
        fields = ["titulo", "anio", "categoria", "precio_alquiler", "stock"]

    def clean_anio(self):
        anio = self.cleaned_data.get('anio')
        if anio and anio > datetime.date.today().year:
            raise forms.ValidationError("El año no puede ser mayor al actual.")
        return anio


class AlquilerCreateForm(forms.ModelForm):
    class Meta:
        model = Alquiler
        fields = ["cliente", "pelicula", "fecha_alquiler", "fecha_devolucion", "precio"]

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
    )


class SimularVentasForm(forms.Form):
    numero_ventas = forms.IntegerField(min_value=1, max_value=200, label="Cantidad de ventas a simular")
    desde = forms.DateField(required=False, label="Desde (opcional)", widget=forms.DateInput(attrs={"type": "date"}))


class AlquilerSearchForm(forms.Form):
    cliente = forms.ModelChoiceField(
        queryset=Cliente.objects.all(),
        required=False,
        label="Cliente",
        empty_label="Todos los clientes"
    )
    pelicula = forms.ModelChoiceField(
        queryset=Pelicula.objects.all(),
        required=False,
        label="Película",
        empty_label="Todas las películas"
    )
    pagado = forms.ChoiceField(
        required=False,
        label="Estado de pago",
        choices=[('', 'Todos'), ('True', 'Pagados'), ('False', 'Pendientes')]
    )
    fecha_alquiler_desde = forms.DateField(
        required=False,
        label="Fecha de alquiler desde",
        widget=forms.DateInput(attrs={"type": "date"})
    )
    fecha_alquiler_hasta = forms.DateField(
        required=False,
        label="Fecha de alquiler hasta",
        widget=forms.DateInput(attrs={"type": "date"})
    )
    fecha_devolucion_desde = forms.DateField(
        required=False,
        label="Fecha de devolución desde",
        widget=forms.DateInput(attrs={"type": "date"})
    )
    fecha_devolucion_hasta = forms.DateField(
        required=False,
        label="Fecha de devolución hasta",
        widget=forms.DateInput(attrs={"type": "date"})
    )
    hasta = forms.DateField(required=False, label="Hasta (opcional)", widget=forms.DateInput(attrs={"type": "date"}))

    def clean(self):
        cleaned = super().clean()
        desde = cleaned.get("desde")
        hasta = cleaned.get("hasta")

        if desde and hasta and desde > hasta:
            raise forms.ValidationError("La fecha 'Desde' no puede ser posterior a 'Hasta'.")

        # Si no se manda rango, usaremos la fecha de hoy.
        if not desde and not hasta:
            today = datetime.date.today()
            cleaned["desde"] = today
            cleaned["hasta"] = today

        return cleaned

