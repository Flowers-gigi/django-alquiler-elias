from django.contrib import admin
from django import forms
from django.contrib import messages
from decimal import Decimal
from datetime import timedelta
from django.db.models import DecimalField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.utils import timezone

from .models import Alquiler, Categoria, Cliente, EventoDominio, HistorialPrecioPelicula, IntentoLoginFallido, Pelicula, PerfilUsuario


class BaseDateRangeFilter(admin.SimpleListFilter):
    title = "rango de fechas"
    parameter_name = "date_range"
    field_name = None
    use_date_lookup = False

    def lookups(self, request, model_admin):
        return [
            ("today", "Hoy"),
            ("last_7_days", "Últimos 7 días"),
            ("last_30_days", "Últimos 30 días"),
            ("empty", "Sin fecha"),
        ]

    def queryset(self, request, queryset):
        if not self.field_name:
            return queryset

        value = self.value()
        today = timezone.localdate()
        lookup_field = f"{self.field_name}__date" if self.use_date_lookup else self.field_name

        if value == "today":
            return queryset.filter(**{lookup_field: today})
        if value == "last_7_days":
            return queryset.filter(**{f"{lookup_field}__gte": today - timedelta(days=7)})
        if value == "last_30_days":
            return queryset.filter(**{f"{lookup_field}__gte": today - timedelta(days=30)})
        if value == "empty":
            return queryset.filter(**{f"{self.field_name}__isnull": True})
        return queryset


class FechaAlquilerRangeFilter(BaseDateRangeFilter):
    title = "rango fecha alquiler"
    parameter_name = "fecha_alquiler_range"
    field_name = "fecha_alquiler"


class FechaDevolucionRangeFilter(BaseDateRangeFilter):
    title = "rango fecha devolución"
    parameter_name = "fecha_devolucion_range"
    field_name = "fecha_devolucion"


class CreadoEnRangeFilter(BaseDateRangeFilter):
    title = "rango creado en"
    parameter_name = "creado_en_range"
    field_name = "creado_en"
    use_date_lookup = True


class AlquilerAdminForm(forms.ModelForm):
    class Meta:
        model = Alquiler
        fields = "__all__"

    def clean(self):
        cleaned_data = super().clean()
        pagado = cleaned_data.get("pagado")
        anulado = cleaned_data.get("anulado")
        fecha_devolucion = cleaned_data.get("fecha_devolucion")

        if pagado and not fecha_devolucion:
            raise forms.ValidationError(
                "Un alquiler marcado como pagado debe registrar una fecha de devolución."
            )

        if pagado and anulado:
            raise forms.ValidationError(
                "Un alquiler no puede estar pagado y anulado al mismo tiempo."
            )

        return cleaned_data


class AlquilerInline(admin.TabularInline):
    model = Alquiler
    extra = 0
    fields = ["pelicula", "fecha_alquiler", "fecha_devolucion", "precio", "pagado", "anulado"]
    autocomplete_fields = ["pelicula"]
    readonly_fields = ["pelicula", "fecha_alquiler", "fecha_devolucion", "precio", "pagado", "anulado"]
    can_delete = False
    show_change_link = True

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ["nombre", "descripcion"]
    search_fields = ["nombre"]


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ["nombre", "email", "telefono", "total_gastado"]
    search_fields = ["nombre", "email"]
    inlines = [AlquilerInline]

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.annotate(
            total_gastado_admin=Coalesce(
                Sum("alquileres__precio", filter=Q(alquileres__pagado=True)),
                Value(Decimal("0.00")),
                output_field=DecimalField(max_digits=8, decimal_places=2),
            )
        )

    @admin.display(description="Total gastado")
    def total_gastado(self, obj):
        return obj.total_gastado_admin


@admin.register(Pelicula)
class PeliculaAdmin(admin.ModelAdmin):
    list_display = ["titulo", "anio", "categoria", "precio_alquiler"]
    list_filter = ["categoria", "anio"]
    search_fields = ["titulo"]
    autocomplete_fields = ["categoria"]


@admin.register(Alquiler)
class AlquilerAdmin(admin.ModelAdmin):
    form = AlquilerAdminForm
    list_display = ["fecha_alquiler", "cliente", "pelicula", "pagado", "precio", "fecha_devolucion"]
    list_filter = ["pagado", FechaAlquilerRangeFilter, FechaDevolucionRangeFilter]
    search_fields = ["cliente__nombre", "pelicula__titulo"]
    autocomplete_fields = ["cliente", "pelicula"]
    actions = ["marcar_pagados_en_lote"]

    def get_readonly_fields(self, request, obj=None):
        readonly_fields = list(super().get_readonly_fields(request, obj))
        if request and not request.user.is_superuser:
            readonly_fields.extend(["precio", "pagado", "anulado"])
        if obj and obj.pagado:
            readonly_fields.extend(["cliente", "pelicula", "fecha_alquiler", "precio", "pagado"])
        if obj and obj.anulado:
            readonly_fields.extend(["cliente", "pelicula", "fecha_alquiler", "precio", "anulado"])
        return list(dict.fromkeys(readonly_fields))

    @admin.action(description="Marcar alquileres seleccionados como pagados")
    def marcar_pagados_en_lote(self, request, queryset):
        actualizados = 0
        omitidos = 0

        for alquiler in queryset:
            if alquiler.marcar_pagado():
                actualizados += 1
            else:
                omitidos += 1

        if actualizados:
            self.message_user(
                request,
                f"Se marcaron {actualizados} alquiler(es) como pagados.",
                level=messages.SUCCESS,
            )
        if omitidos:
            self.message_user(
                request,
                f"Se omitieron {omitidos} alquiler(es) porque ya estaban pagados o anulados.",
                level=messages.WARNING,
            )


@admin.register(EventoDominio)
class EventoDominioAdmin(admin.ModelAdmin):
    list_display = ["tipo_evento", "entidad", "entidad_id", "creado_en"]
    list_filter = ["tipo_evento", "entidad", CreadoEnRangeFilter]
    search_fields = ["tipo_evento", "entidad", "descripcion"]


@admin.register(HistorialPrecioPelicula)
class HistorialPrecioPeliculaAdmin(admin.ModelAdmin):
    list_display = ["pelicula", "precio_anterior", "precio_nuevo", "creado_en"]
    list_filter = [CreadoEnRangeFilter]
    search_fields = ["pelicula__titulo"]
    autocomplete_fields = ["pelicula"]


@admin.register(PerfilUsuario)
class PerfilUsuarioAdmin(admin.ModelAdmin):
    list_display = ["usuario", "debe_cambiar_password", "creado_en"]
    list_filter = ["debe_cambiar_password", CreadoEnRangeFilter]
    search_fields = ["usuario__username"]
    autocomplete_fields = ["usuario"]


@admin.register(IntentoLoginFallido)
class IntentoLoginFallidoAdmin(admin.ModelAdmin):
    list_display = ["username_intentado", "direccion_ip", "creado_en"]
    list_filter = [CreadoEnRangeFilter]
    search_fields = ["username_intentado", "direccion_ip", "user_agent"]
