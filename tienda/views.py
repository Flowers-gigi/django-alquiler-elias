import datetime
import random
import csv

from django.core.cache import cache
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, TemplateView, UpdateView

from .forms import AlquilerCreateForm, AlquilerSearchForm, CategoriaForm, ClienteForm, ClienteImportCsvForm, CobroMasivoForm, MarcarPagadoForm, PeliculaForm, PrecioCategoriaLoteForm, SimularVentasForm
from .models import Alquiler, Categoria, CierreCajaDiaria, Cliente, EventoDominio, IntentoLoginFallido, Pelicula


class SessionRateLimitMixin:
    rate_limit_scope = "default"
    rate_limit_max_attempts = 5
    rate_limit_window_seconds = 60
    rate_limit_message = "Demasiados intentos en poco tiempo. Espera un momento e intenta de nuevo."

    def get_rate_limit_session_key(self) -> str:
        return f"rate_limit:{self.rate_limit_scope}"

    def get_rate_limit_events(self):
        session_key = self.get_rate_limit_session_key()
        cutoff = timezone.now().timestamp() - self.rate_limit_window_seconds
        events = [
            event
            for event in self.request.session.get(session_key, [])
            if event >= cutoff
        ]
        self.request.session[session_key] = events
        return events

    def is_rate_limited(self) -> bool:
        return len(self.get_rate_limit_events()) >= self.rate_limit_max_attempts

    def register_rate_limit_attempt(self) -> None:
        events = self.get_rate_limit_events()
        events.append(timezone.now().timestamp())
        self.request.session[self.get_rate_limit_session_key()] = events
        self.request.session.modified = True

    def clear_rate_limit_attempts(self) -> None:
        self.request.session.pop(self.get_rate_limit_session_key(), None)
        self.request.session.modified = True

    def rate_limit_response(self, form=None) -> HttpResponse:
        if form is not None:
            form.add_error(None, self.rate_limit_message)
            if not hasattr(self, "object"):
                self.object = None
            context = self.get_context_data(form=form)
            return self.render_to_response(context, status=429)
        return HttpResponse(self.rate_limit_message, status=429)


class PaginatedOrderedListMixin:
    paginate_by = 20
    ordering = None
    allowed_ordering_fields = ()
    order_query_param = "orden"
    paginate_by_query_param = "por_pagina"

    def get_paginate_by(self, queryset):
        raw_value = self.request.GET.get(self.paginate_by_query_param)
        if raw_value:
            try:
                value = int(raw_value)
            except (TypeError, ValueError):
                value = self.paginate_by
            return min(max(value, 1), 100)
        return self.paginate_by

    def get_ordering(self):
        requested = self.request.GET.get(self.order_query_param)
        if requested in self.allowed_ordering_fields:
            return requested
        return self.ordering

    def apply_list_options(self, queryset):
        ordering = self.get_ordering()
        if ordering:
            queryset = queryset.order_by(ordering)
        return queryset

    def get_preserved_querystring(self):
        query = self.request.GET.copy()
        query.pop("page", None)
        encoded = query.urlencode()
        return f"&{encoded}" if encoded else ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["current_ordering"] = self.get_ordering()
        context["preserved_querystring"] = self.get_preserved_querystring()
        context["current_page_size"] = self.get_paginate_by(None)
        return context


class PrivateViewMixin(LoginRequiredMixin):
    login_url = reverse_lazy("tienda:login")
    redirect_field_name = "next"


class AlquilerObjectPermissionMixin:
    def can_manage_alquiler(self, user, alquiler: Alquiler) -> bool:
        if user.is_staff or user.is_superuser:
            return True
        return not alquiler.pagado and not alquiler.anulado

    def get_permitted_alquiler(self, request: HttpRequest, pk: int) -> Alquiler:
        alquiler = get_object_or_404(Alquiler, pk=pk)
        if not self.can_manage_alquiler(request.user, alquiler):
            raise PermissionDenied("No tienes permiso para operar sobre este alquiler.")
        return alquiler


def user_is_supervisor(user) -> bool:
    return bool(
        user.is_authenticated
        and (user.is_staff or user.is_superuser or user.groups.filter(name="supervisor").exists())
    )


def caja_diaria_cerrada(fecha=None) -> bool:
    return CierreCajaDiaria.esta_cerrada(fecha=fecha or datetime.date.today())


def get_index_metrics():
    cache_key = "tienda:index_metrics"
    metrics = cache.get(cache_key)
    if metrics is not None:
        return metrics

    metrics = {
        "total_peliculas": Pelicula.objects.count(),
        "total_clientes": Cliente.objects.count(),
        "alquileres_pendientes": Alquiler.objects.filter(pagado=False).count(),
        "ingresos": (
            Alquiler.objects.filter(pagado=True)
            .aggregate(total=Sum("precio"))
            .get("total")
            or 0
        ),
    }
    cache.set(cache_key, metrics, 60)
    return metrics


class DashboardView(TemplateView):
    template_name = "tienda/index.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(get_index_metrics())
        context["caja_cerrada_hoy"] = caja_diaria_cerrada()
        return context


def custom_404(request, exception):
    return render(request, "404.html", status=404)


def custom_500(request):
    return render(request, "500.html", status=500)


class CategoriaListView(PaginatedOrderedListMixin, ListView):
    model = Categoria
    template_name = "tienda/categoria_list.html"
    context_object_name = "categorias"
    ordering = "nombre"
    allowed_ordering_fields = ("nombre", "-nombre")

    def get_queryset(self):
        queryset = Categoria.objects.filter(is_active=True)
        return self.apply_list_options(queryset)


class CategoriaCreateView(PrivateViewMixin, CreateView):
    model = Categoria
    form_class = None  # se usa el form del modelo con campos del template
    fields = ["nombre", "descripcion"]
    template_name = "tienda/categoria_form.html"
    success_url = reverse_lazy("tienda:categoria_list")


class CategoriaUpdateView(PrivateViewMixin, UpdateView):
    model = Categoria
    form_class = None
    fields = ["nombre", "descripcion"]
    template_name = "tienda/categoria_form.html"
    success_url = reverse_lazy("tienda:categoria_list")


class CategoriaDeleteView(PrivateViewMixin, DeleteView):
    model = Categoria
    template_name = "tienda/categoria_confirm_delete.html"
    success_url = reverse_lazy("tienda:categoria_list")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.is_active = False
        self.object.save(update_fields=["is_active"])
        messages.warning(request, "Categoría enviada a inactivos.")
        return redirect(self.success_url)


class CategoriaInactivaListView(PrivateViewMixin, ListView):
    model = Categoria
    template_name = "tienda/categoria_inactiva_list.html"
    context_object_name = "categorias"

    def get_queryset(self):
        return Categoria.objects.filter(is_active=False)


class CategoriaRestoreView(PrivateViewMixin, View):
    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        categoria = get_object_or_404(Categoria, pk=pk, is_active=False)
        categoria.is_active = True
        categoria.save(update_fields=["is_active"])
        messages.success(request, "Categoría restaurada correctamente.")
        return redirect("tienda:categoria_inactivas")


class ClienteListView(PaginatedOrderedListMixin, ListView):
    model = Cliente
    template_name = "tienda/cliente_list.html"
    context_object_name = "clientes"
    ordering = "nombre"
    allowed_ordering_fields = ("nombre", "-nombre", "email", "-email")

    def get_queryset(self):
        queryset = Cliente.objects.filter(is_active=True)
        return self.apply_list_options(queryset)


class ClienteDetailView(DetailView):
    model = Cliente
    template_name = "tienda/cliente_detail.html"
    context_object_name = "cliente"

    def get_queryset(self):
        return Cliente.objects.filter(is_active=True)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        alquileres = (
            self.object.alquileres.select_related("pelicula", "pelicula__categoria")
            .order_by("-fecha_alquiler", "-id")
        )
        metricas = alquileres.aggregate(
            total_alquileres=Count("id"),
            alquileres_pagados=Count("id", filter=Q(pagado=True)),
            alquileres_pendientes=Count("id", filter=Q(pagado=False, anulado=False)),
            total_gastado=Sum("precio", filter=Q(pagado=True)),
        )
        context["metricas"] = {
            "total_alquileres": metricas["total_alquileres"] or 0,
            "alquileres_pagados": metricas["alquileres_pagados"] or 0,
            "alquileres_pendientes": metricas["alquileres_pendientes"] or 0,
            "total_gastado": metricas["total_gastado"] or 0,
        }
        context["historial_alquileres"] = alquileres[:15]
        return context


class ClienteCreateView(PrivateViewMixin, CreateView):
    model = Cliente
    fields = ["nombre", "dni", "email", "telefono"]
    template_name = "tienda/cliente_form.html"
    success_url = reverse_lazy("tienda:cliente_list")


class ClienteUpdateView(PrivateViewMixin, UpdateView):
    model = Cliente
    fields = ["nombre", "dni", "email", "telefono"]
    template_name = "tienda/cliente_form.html"
    success_url = reverse_lazy("tienda:cliente_list")


class ClienteDeleteView(PrivateViewMixin, DeleteView):
    model = Cliente
    template_name = "tienda/cliente_confirm_delete.html"
    success_url = reverse_lazy("tienda:cliente_list")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.is_active = False
        self.object.save(update_fields=["is_active"])
        messages.warning(request, "Cliente enviado a inactivos.")
        return redirect(self.success_url)


class ClienteInactivoListView(PrivateViewMixin, ListView):
    model = Cliente
    template_name = "tienda/cliente_inactivo_list.html"
    context_object_name = "clientes"

    def get_queryset(self):
        return Cliente.objects.filter(is_active=False)


class ClienteRestoreView(PrivateViewMixin, View):
    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        cliente = get_object_or_404(Cliente, pk=pk, is_active=False)
        cliente.is_active = True
        cliente.save(update_fields=["is_active"])
        messages.success(request, "Cliente restaurado correctamente.")
        return redirect("tienda:cliente_inactivos")


class ClienteImportCsvView(PrivateViewMixin, FormView):
    template_name = "tienda/cliente_import_csv.html"
    form_class = ClienteImportCsvForm
    success_url = reverse_lazy("tienda:cliente_list")

    def form_valid(self, form):
        rows = form.cleaned_data["parsed_rows"]
        with transaction.atomic():
            for row in rows:
                Cliente.objects.create(**row)
        messages.success(self.request, f"Se importaron {len(rows)} cliente(s) correctamente.")
        return super().form_valid(form)


class ClientesSinAlquileresListView(ListView):
    """Reto #13: Listar clientes sin alquileres usando annotate + filtro."""
    model = Cliente
    template_name = "tienda/clientes_sin_alquileres_list.html"
    context_object_name = "clientes"

    def get_queryset(self):
        # Usar annotate para contar alquileres por cliente
        # Luego filtrar solo aquellos con count = 0
        from django.db.models import Q
        qs = Cliente.objects.annotate(total_alquileres=Count('alquileres')).filter(total_alquileres=0)
        return qs


class PeliculaListView(PaginatedOrderedListMixin, ListView):
    model = Pelicula
    template_name = "tienda/pelicula_list.html"
    context_object_name = "peliculas"
    ordering = "titulo"
    allowed_ordering_fields = ("titulo", "-titulo", "anio", "-anio", "stock", "-stock", "precio_alquiler", "-precio_alquiler")

    def get_queryset(self):
        queryset = Pelicula.objects.filter(is_active=True).select_related("categoria")
        return self.apply_list_options(queryset)


class PeliculaDetailView(DetailView):
    model = Pelicula
    template_name = "tienda/pelicula_detail.html"
    context_object_name = "pelicula"

    def get_queryset(self):
        return Pelicula.objects.filter(is_active=True).select_related("categoria")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        pelicula = self.object
        alquileres = (
            Alquiler.objects.filter(pelicula=pelicula)
            .select_related("cliente")
            .order_by("-fecha_alquiler", "-id")
        )
        metricas = alquileres.aggregate(
            veces_alquilada=Count("id"),
            alquileres_pagados=Count("id", filter=Q(pagado=True)),
            alquileres_pendientes=Count("id", filter=Q(pagado=False, anulado=False)),
            ingresos_generados=Sum("precio", filter=Q(pagado=True)),
        )
        context["metricas"] = {
            "veces_alquilada": metricas["veces_alquilada"] or 0,
            "alquileres_pagados": metricas["alquileres_pagados"] or 0,
            "alquileres_pendientes": metricas["alquileres_pendientes"] or 0,
            "ingresos_generados": metricas["ingresos_generados"] or 0,
        }
        context["alquileres_recientes"] = alquileres[:10]
        return context


class PeliculaCreateView(PrivateViewMixin, CreateView):
    model = Pelicula
    fields = ["titulo", "anio", "duracion_minutos", "director", "pais_origen", "categoria", "precio_alquiler", "stock", "slug"]
    template_name = "tienda/pelicula_form.html"
    success_url = reverse_lazy("tienda:pelicula_list")


class PeliculaUpdateView(PrivateViewMixin, UpdateView):
    model = Pelicula
    fields = ["titulo", "anio", "duracion_minutos", "director", "pais_origen", "categoria", "precio_alquiler", "stock", "slug"]
    template_name = "tienda/pelicula_form.html"
    success_url = reverse_lazy("tienda:pelicula_list")


class PeliculaDeleteView(PrivateViewMixin, DeleteView):
    model = Pelicula
    template_name = "tienda/pelicula_confirm_delete.html"
    success_url = reverse_lazy("tienda:pelicula_list")

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        self.object.is_active = False
        self.object.save(update_fields=["is_active"])
        messages.warning(request, "Película enviada a inactivos.")
        return redirect(self.success_url)


class PeliculaInactivaListView(PrivateViewMixin, ListView):
    model = Pelicula
    template_name = "tienda/pelicula_inactiva_list.html"
    context_object_name = "peliculas"

    def get_queryset(self):
        return Pelicula.objects.filter(is_active=False).select_related("categoria")


class PeliculaRestoreView(PrivateViewMixin, View):
    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        pelicula = get_object_or_404(Pelicula, pk=pk, is_active=False)
        pelicula.is_active = True
        pelicula.save(update_fields=["is_active"])
        messages.success(request, "Película restaurada correctamente.")
        return redirect("tienda:pelicula_inactivas")


class PrecioCategoriaLoteView(PrivateViewMixin, FormView):
    template_name = "tienda/precio_categoria_lote.html"
    form_class = PrecioCategoriaLoteForm
    success_url = reverse_lazy("tienda:pelicula_list")

    def form_valid(self, form):
        categoria = form.cleaned_data["categoria"]
        peliculas = list(categoria.peliculas.filter(is_active=True))

        with transaction.atomic():
            for pelicula in peliculas:
                pelicula.precio_alquiler = form.calcular_nuevo_precio(pelicula.precio_alquiler)
                pelicula.save(update_fields=["precio_alquiler"])

        messages.success(
            self.request,
            f"Se actualizaron {len(peliculas)} película(s) de la categoría {categoria.nombre}.",
        )
        return super().form_valid(form)


class AlquilerCreateView(SessionRateLimitMixin, PrivateViewMixin, CreateView):
    model = Alquiler
    form_class = AlquilerCreateForm
    template_name = "tienda/alquiler_form.html"
    success_url = reverse_lazy("tienda:alquiler_list")
    rate_limit_scope = "alquiler_create"

    def post(self, request, *args, **kwargs):
        if self.is_rate_limited():
            form = self.get_form()
            return self.rate_limit_response(form=form)
        self.register_rate_limit_attempt()
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        with transaction.atomic():
            pelicula = (
                Pelicula.objects.select_for_update()
                .select_related("categoria")
                .get(pk=form.cleaned_data["pelicula"].pk)
            )

            if pelicula.stock <= 0:
                form.add_error("pelicula", "No hay stock disponible para esta película.")
                return self.form_invalid(form)

            form.instance.pelicula = pelicula
            self.object = form.save()

            pelicula.stock -= 1
            pelicula.save(update_fields=["stock"])

        self.clear_rate_limit_attempts()
        messages.success(self.request, "Alquiler registrado correctamente.")
        return redirect(self.get_success_url())


class CobroMasivoView(SessionRateLimitMixin, PrivateViewMixin, FormView):
    template_name = "tienda/cobro_masivo.html"
    form_class = CobroMasivoForm
    success_url = reverse_lazy("tienda:alquiler_list")
    rate_limit_scope = "cobro_masivo"

    def post(self, request, *args, **kwargs):
        if self.is_rate_limited():
            form = self.get_form()
            return self.rate_limit_response(form=form)
        self.register_rate_limit_attempt()
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        if caja_diaria_cerrada():
            messages.warning(
                self.request,
                "La caja del día ya está cerrada. No se pueden registrar nuevas ventas hoy.",
            )
            return redirect(self.success_url)

        fecha_devolucion = form.cleaned_data.get("fecha_devolucion")
        actualizados = 0
        with transaction.atomic():
            alquileres = (
                Alquiler.objects.select_for_update()
                .filter(pk__in=[alquiler.pk for alquiler in form.cleaned_data["alquileres"]])
                .order_by("pk")
            )
            for alquiler in alquileres:
                if alquiler.marcar_pagado(fecha_devolucion=fecha_devolucion):
                    actualizados += 1

        self.clear_rate_limit_attempts()
        messages.success(
            self.request,
            f"Se marcaron como pagados {actualizados} alquiler(es).",
        )
        return super().form_valid(form)


class AlquilerListView(PaginatedOrderedListMixin, ListView):
    model = Alquiler
    template_name = "tienda/alquiler_list.html"
    context_object_name = "alquileres"
    ordering = "-fecha_alquiler"
    allowed_ordering_fields = (
        "fecha_alquiler",
        "-fecha_alquiler",
        "precio",
        "-precio",
        "cliente__nombre",
        "-cliente__nombre",
    )

    def get_queryset(self):
        qs = super().get_queryset().select_related("cliente", "pelicula", "pelicula__categoria")
        pagado = self.request.GET.get("pagado")
        if pagado == "1":
            qs = qs.filter(pagado=True)
        elif pagado == "0":
            qs = qs.filter(pagado=False)
        return self.apply_list_options(qs)


class AlquilerExportCsvView(View):
    def get(self, request: HttpRequest) -> HttpResponse:
        queryset = (
            Alquiler.objects.select_related("cliente", "pelicula", "pelicula__categoria")
            .order_by("-fecha_alquiler", "-id")
        )

        pagado = request.GET.get("pagado")
        if pagado == "1":
            queryset = queryset.filter(pagado=True)
        elif pagado == "0":
            queryset = queryset.filter(pagado=False)

        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="alquileres.csv"'

        writer = csv.writer(response)
        writer.writerow([
            "id",
            "fecha_alquiler",
            "cliente",
            "pelicula",
            "categoria",
            "precio",
            "pagado",
            "fecha_devolucion",
        ])

        for alquiler in queryset:
            writer.writerow([
                alquiler.id,
                alquiler.fecha_alquiler,
                alquiler.cliente.nombre,
                alquiler.pelicula.titulo,
                alquiler.pelicula.categoria.nombre,
                alquiler.precio,
                "si" if alquiler.pagado else "no",
                alquiler.fecha_devolucion or "",
            ])

        return response


class MarcarPagadoView(AlquilerObjectPermissionMixin, SessionRateLimitMixin, PrivateViewMixin, View):
    template_name = "tienda/marcar_pagado.html"
    rate_limit_scope = "alquiler_marcar_pagado"

    def get_success_url(self) -> str:
        next_url = self.request.POST.get("next") or self.request.GET.get("next")
        return next_url or str(reverse_lazy("tienda:alquiler_list"))

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        alquiler = self.get_permitted_alquiler(request, pk)
        form = MarcarPagadoForm()
        return render(
            request,
            self.template_name,
            {
                "alquiler": alquiler,
                "form": form,
                "next_url": request.GET.get("next") or reverse_lazy("tienda:alquiler_list"),
            },
        )

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        alquiler = self.get_permitted_alquiler(request, pk)
        form = MarcarPagadoForm(request.POST)
        if self.is_rate_limited():
            form.add_error(None, self.rate_limit_message)
            return render(
                request,
                self.template_name,
                {
                    "alquiler": alquiler,
                    "form": form,
                    "next_url": request.POST.get("next") or reverse_lazy("tienda:alquiler_list"),
                },
                status=429,
            )

        self.register_rate_limit_attempt()
        if form.is_valid():
            if caja_diaria_cerrada():
                messages.warning(request, "La caja del día ya está cerrada. No se pueden registrar nuevas ventas hoy.")
                return redirect(self.get_success_url())
            with transaction.atomic():
                alquiler = get_object_or_404(
                    Alquiler.objects.select_for_update(),
                    pk=pk,
                )
                actualizado = alquiler.marcar_pagado(fecha_devolucion=form.cleaned_data.get("fecha_devolucion"))
            self.clear_rate_limit_attempts()
            if actualizado:
                messages.success(request, "Alquiler marcado como pagado.")
            else:
                messages.warning(request, "El alquiler no pudo marcarse como pagado.")
            return redirect(self.get_success_url())
        return render(
            request,
            self.template_name,
            {
                "alquiler": alquiler,
                "form": form,
                    "next_url": request.POST.get("next") or reverse_lazy("tienda:alquiler_list"),
            },
        )


class VentasListView(ListView):
    model = Alquiler
    template_name = "tienda/ventas_list.html"
    context_object_name = "ventas"

    def get_queryset(self):
        return (
            Alquiler.objects.filter(pagado=True)
            .select_related("cliente", "pelicula", "pelicula__categoria")
            .order_by("-fecha_alquiler")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["total_ingresos"] = self.get_queryset().aggregate(total=Sum("precio")).get("total") or 0
        ctx["caja_cerrada_hoy"] = caja_diaria_cerrada()
        return ctx


class CerrarCajaDiariaView(PrivateViewMixin, View):
    def post(self, request: HttpRequest) -> HttpResponse:
        if not user_is_supervisor(request.user):
            raise PermissionDenied("Solo supervisor puede cerrar la caja diaria.")

        cierre, created = CierreCajaDiaria.objects.get_or_create(
            fecha=datetime.date.today(),
            defaults={"cerrado_por": request.user},
        )
        if created:
            messages.success(request, "Caja diaria cerrada correctamente.")
        else:
            messages.warning(request, "La caja diaria de hoy ya estaba cerrada.")
        return redirect("tienda:ventas_list")


class TicketPromedioView(ListView):
    """Reto #14: Mostrar ticket promedio (Avg) de alquileres pagados."""
    model = Alquiler
    template_name = "tienda/ticket_promedio.html"
    context_object_name = "ventas"

    def get_queryset(self):
        return (
            Alquiler.objects.filter(pagado=True)
            .select_related("cliente", "pelicula", "pelicula__categoria")
            .order_by("-fecha_alquiler")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Calcular estadísticas de alquileres pagados
        stats = Alquiler.objects.filter(pagado=True).aggregate(
            ticket_promedio=Avg("precio"),
            total_ventas=Sum("precio"),
            cantidad_pagos=Count("id")
        )
        ctx["ticket_promedio"] = stats.get("ticket_promedio") or 0
        ctx["total_ventas"] = stats.get("total_ventas") or 0
        ctx["cantidad_pagos"] = stats.get("cantidad_pagos") or 0
        return ctx


class SimularVentasView(SessionRateLimitMixin, PrivateViewMixin, FormView):
    template_name = "tienda/simular_ventas.html"
    form_class = SimularVentasForm
    success_url = reverse_lazy("tienda:ventas_simular")
    rate_limit_scope = "ventas_simular"
    summary_session_key = "ventas_simular_resumen"

    def dispatch(self, request, *args, **kwargs):
        if not user_is_supervisor(request.user):
            raise PermissionDenied("Solo el grupo supervisor puede simular ventas.")
        return super().dispatch(request, *args, **kwargs)

    def get_initial(self):
        initial = super().get_initial()
        today = timezone.localdate()
        initial.setdefault("numero_ventas", 10)
        initial.setdefault("desde", today)
        initial.setdefault("hasta", today)
        return initial

    def post(self, request, *args, **kwargs):
        if self.is_rate_limited():
            form = self.get_form()
            return self.rate_limit_response(form=form)
        self.register_rate_limit_attempt()
        return super().post(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["simulation_summary"] = self.request.session.pop(self.summary_session_key, None)
        return context

    def form_valid(self, form):
        if caja_diaria_cerrada():
            messages.warning(
                self.request,
                "La caja del día ya está cerrada. No se pueden registrar nuevas ventas hoy.",
            )
            return redirect("tienda:ventas_list")

        clientes = list(Cliente.objects.filter(is_active=True))
        peliculas = list(Pelicula.objects.filter(is_active=True, stock__gt=2))

        if not clientes or not peliculas:
            messages.warning(
                self.request,
                "No se pudo ejecutar la simulación: faltan clientes o películas con stock suficiente.",
            )
            form.add_error(
                None,
                "Necesitas al menos 1 cliente activo y películas activas con stock > 2 para simular.",
            )
            return self.form_invalid(form)

        numero = form.cleaned_data["numero_ventas"]
        desde = form.cleaned_data["desde"]
        hasta = form.cleaned_data["hasta"]
        resumen = {
            "solicitadas": numero,
            "generadas": 0,
            "omitidas_limite_pendientes": 0,
            "omitidas_stock_minimo": 0,
            "omitidas_duplicado": 0,
            "desde": desde.isoformat(),
            "hasta": hasta.isoformat(),
            "total_ingresos": "0.00",
        }
        total_ingresos = 0
        delta_dias = (hasta - desde).days if hasta >= desde else 0

        for _ in range(numero):
            cliente = random.choice(clientes)
            pelicula = random.choice(peliculas)

            pendientes_cliente = Alquiler.objects.filter(cliente=cliente, pagado=False).count()
            if pendientes_cliente >= 3:
                resumen["omitidas_limite_pendientes"] += 1
                continue

            offset = random.randint(0, max(delta_dias, 0))
            fecha_alquiler = desde + datetime.timedelta(days=offset)
            dias_alquiler = random.randint(1, 7)
            retraso = random.randint(0, 3)
            fecha_devolucion = fecha_alquiler + datetime.timedelta(days=dias_alquiler + retraso)

            if pelicula.stock <= 2:
                resumen["omitidas_stock_minimo"] += 1
                continue

            if Alquiler.objects.filter(
                cliente=cliente,
                pelicula=pelicula,
                fecha_alquiler=fecha_alquiler,
            ).exists():
                resumen["omitidas_duplicado"] += 1
                continue

            pelicula.stock -= 1
            pelicula.save(update_fields=["stock"])
            Alquiler.objects.create(
                cliente=cliente,
                pelicula=pelicula,
                fecha_alquiler=fecha_alquiler,
                pagado=True,
                fecha_pago=fecha_alquiler,
                fecha_devolucion=fecha_devolucion,
                precio=pelicula.precio_alquiler,
            )
            resumen["generadas"] += 1
            total_ingresos += pelicula.precio_alquiler

        resumen["total_ingresos"] = f"{total_ingresos:.2f}"
        self.request.session[self.summary_session_key] = resumen
        self.request.session.modified = True
        self.clear_rate_limit_attempts()

        if resumen["generadas"]:
            messages.success(
                self.request,
                f"Simulación completada con {resumen['generadas']} venta(s) generadas.",
            )
        else:
            messages.warning(self.request, "La simulación terminó sin generar ventas.")
        return redirect(self.get_success_url())


class AlquileresVencidosListView(ListView):
    model = Alquiler
    template_name = "tienda/alquileres_vencidos_list.html"
    context_object_name = "alquileres"

    def get_queryset(self):
        hoy = timezone.localdate()
        return (
            Alquiler.objects.filter(pagado=False, fecha_devolucion__lt=hoy)
            .select_related("cliente", "pelicula", "pelicula__categoria")
            .order_by("fecha_devolucion")
        )


class AlquilerSearchListView(ListView):
    model = Alquiler
    template_name = "tienda/alquiler_search_list.html"
    context_object_name = "alquileres"

    def get_queryset(self):
        queryset = Alquiler.objects.select_related("cliente", "pelicula", "pelicula__categoria")
        form = AlquilerSearchForm(self.request.GET)
        if form.is_valid():
            cliente = form.cleaned_data.get('cliente')
            pelicula = form.cleaned_data.get('pelicula')
            pagado = form.cleaned_data.get('pagado')
            fecha_alquiler_desde = form.cleaned_data.get('fecha_alquiler_desde')
            fecha_alquiler_hasta = form.cleaned_data.get('fecha_alquiler_hasta')
            fecha_devolucion_desde = form.cleaned_data.get('fecha_devolucion_desde')
            fecha_devolucion_hasta = form.cleaned_data.get('fecha_devolucion_hasta')

            if cliente:
                queryset = queryset.filter(cliente=cliente)
            if pelicula:
                queryset = queryset.filter(pelicula=pelicula)
            if pagado:
                if pagado == 'True':
                    queryset = queryset.filter(pagado=True)
                elif pagado == 'False':
                    queryset = queryset.filter(pagado=False)
            if fecha_alquiler_desde:
                queryset = queryset.filter(fecha_alquiler__gte=fecha_alquiler_desde)
            if fecha_alquiler_hasta:
                queryset = queryset.filter(fecha_alquiler__lte=fecha_alquiler_hasta)
            if fecha_devolucion_desde:
                queryset = queryset.filter(fecha_devolucion__gte=fecha_devolucion_desde)
            if fecha_devolucion_hasta:
                queryset = queryset.filter(fecha_devolucion__lte=fecha_devolucion_hasta)

        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['form'] = AlquilerSearchForm(self.request.GET)
        return context


class AuditoriaRecienteListView(PrivateViewMixin, PaginatedOrderedListMixin, ListView):
    model = EventoDominio
    template_name = "tienda/auditoria_list.html"
    context_object_name = "eventos"
    ordering = "-creado_en"
    allowed_ordering_fields = ("creado_en", "-creado_en", "tipo_evento", "-tipo_evento", "entidad", "-entidad")

    def get_queryset(self):
        queryset = EventoDominio.objects.all()
        return self.apply_list_options(queryset)


class LoginView(SessionRateLimitMixin, LoginView):
    template_name = 'tienda/login.html'
    redirect_authenticated_user = True
    rate_limit_scope = "login"

    def form_invalid(self, form):
        if self.is_rate_limited():
            return self.rate_limit_response(form=form)

        self.register_rate_limit_attempt()
        forwarded_for = self.request.META.get("HTTP_X_FORWARDED_FOR", "")
        ip_address = forwarded_for.split(",")[0].strip() if forwarded_for else self.request.META.get("REMOTE_ADDR")
        IntentoLoginFallido.objects.create(
            username_intentado=self.request.POST.get("username", "").strip(),
            direccion_ip=ip_address or None,
            user_agent=self.request.META.get("HTTP_USER_AGENT", "")[:500],
        )
        return super().form_invalid(form)

    def form_valid(self, form):
        self.clear_rate_limit_attempts()
        return super().form_valid(form)


class LogoutView(LogoutView):
    next_page = 'tienda:login'


class PasswordChangeInitialView(SessionRateLimitMixin, PrivateViewMixin, PasswordChangeView):
    template_name = "tienda/password_change_initial.html"
    success_url = reverse_lazy("tienda:index")
    rate_limit_scope = "password_change_initial"

    def post(self, request, *args, **kwargs):
        if self.is_rate_limited():
            form = self.get_form()
            return self.rate_limit_response(form=form)
        self.register_rate_limit_attempt()
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        perfil = self.request.user.perfil_seguridad
        if perfil.debe_cambiar_password:
            perfil.debe_cambiar_password = False
            perfil.save(update_fields=["debe_cambiar_password"])
        self.clear_rate_limit_attempts()
        messages.success(self.request, "Tu contraseña fue actualizada correctamente.")
        return response

