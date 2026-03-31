import datetime
import random

from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView, LogoutView
from django.db.models import Count, Sum, Avg
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from .forms import AlquilerCreateForm, AlquilerSearchForm, CategoriaForm, ClienteForm, MarcarPagadoForm, PeliculaForm, SimularVentasForm
from .models import Alquiler, Categoria, Cliente, Pelicula


def index(request: HttpRequest) -> HttpResponse:
    total_peliculas = Pelicula.objects.count()
    total_clientes = Cliente.objects.count()
    alquileres_pendientes = Alquiler.objects.filter(pagado=False).count()
    ingresos = (
        Alquiler.objects.filter(pagado=True)
        .aggregate(total=Sum("precio"))
        .get("total")
        or 0
    )

    return render(
        request,
        "tienda/index.html",
        {
            "total_peliculas": total_peliculas,
            "total_clientes": total_clientes,
            "alquileres_pendientes": alquileres_pendientes,
            "ingresos": ingresos,
        },
    )


class CategoriaListView(ListView):
    model = Categoria
    template_name = "tienda/categoria_list.html"
    context_object_name = "categorias"


class CategoriaCreateView(CreateView):
    model = Categoria
    form_class = None  # se usa el form del modelo con campos del template
    fields = ["nombre", "descripcion"]
    template_name = "tienda/categoria_form.html"
    success_url = reverse_lazy("categoria_list")


class CategoriaUpdateView(UpdateView):
    model = Categoria
    form_class = None
    fields = ["nombre", "descripcion"]
    template_name = "tienda/categoria_form.html"
    success_url = reverse_lazy("categoria_list")


class CategoriaDeleteView(DeleteView):
    model = Categoria
    template_name = "tienda/categoria_confirm_delete.html"
    success_url = reverse_lazy("categoria_list")


class ClienteListView(ListView):
    model = Cliente
    template_name = "tienda/cliente_list.html"
    context_object_name = "clientes"


class ClienteCreateView(CreateView):
    model = Cliente
    fields = ["nombre", "email", "telefono"]
    template_name = "tienda/cliente_form.html"
    success_url = reverse_lazy("cliente_list")


class ClienteUpdateView(UpdateView):
    model = Cliente
    fields = ["nombre", "email", "telefono"]
    template_name = "tienda/cliente_form.html"
    success_url = reverse_lazy("cliente_list")


class ClienteDeleteView(DeleteView):
    model = Cliente
    template_name = "tienda/cliente_confirm_delete.html"
    success_url = reverse_lazy("cliente_list")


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


class PeliculaListView(ListView):
    model = Pelicula
    template_name = "tienda/pelicula_list.html"
    context_object_name = "peliculas"


class PeliculaCreateView(CreateView):
    model = Pelicula
    fields = ["titulo", "anio", "categoria", "precio_alquiler", "stock"]
    template_name = "tienda/pelicula_form.html"
    success_url = reverse_lazy("pelicula_list")


class PeliculaUpdateView(UpdateView):
    model = Pelicula
    fields = ["titulo", "anio", "categoria", "precio_alquiler", "stock"]
    template_name = "tienda/pelicula_form.html"
    success_url = reverse_lazy("pelicula_list")


class PeliculaDeleteView(DeleteView):
    model = Pelicula
    template_name = "tienda/pelicula_confirm_delete.html"
    success_url = reverse_lazy("pelicula_list")


class AlquilerCreateView(CreateView):
    model = Alquiler
    form_class = AlquilerCreateForm
    template_name = "tienda/alquiler_form.html"
    success_url = reverse_lazy("alquiler_list")


class AlquilerListView(ListView):
    model = Alquiler
    template_name = "tienda/alquiler_list.html"
    context_object_name = "alquileres"
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related("cliente", "pelicula", "pelicula__categoria")
        pagado = self.request.GET.get("pagado")
        if pagado == "1":
            qs = qs.filter(pagado=True)
        elif pagado == "0":
            qs = qs.filter(pagado=False)
        return qs


class MarcarPagadoView(View):
    template_name = "tienda/marcar_pagado.html"

    def get(self, request: HttpRequest, pk: int) -> HttpResponse:
        alquiler = get_object_or_404(Alquiler, pk=pk)
        form = MarcarPagadoForm()
        return render(request, self.template_name, {"alquiler": alquiler, "form": form})

    def post(self, request: HttpRequest, pk: int) -> HttpResponse:
        alquiler = get_object_or_404(Alquiler, pk=pk)
        form = MarcarPagadoForm(request.POST)
        if form.is_valid():
            alquiler.marcar_pagado(fecha_devolucion=form.cleaned_data.get("fecha_devolucion"))
            return redirect("alquiler_list")
        return render(request, self.template_name, {"alquiler": alquiler, "form": form})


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
        return ctx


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


def simular_ventas(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = SimularVentasForm(request.POST)
        if form.is_valid():
            numero = form.cleaned_data["numero_ventas"]
            desde = form.cleaned_data["desde"]
            hasta = form.cleaned_data["hasta"]

            clientes = list(Cliente.objects.all())
            peliculas = list(Pelicula.objects.filter(stock__gt=2))  # Usar parámetro stock_minimo_pelicula=2

            if not clientes or not peliculas:
                return render(
                    request,
                    "tienda/simular_ventas.html",
                    {"form": form, "error": "Necesitas al menos 1 cliente y películas con stock > 2 para simular."},
                )

            # Generamos fechas aleatorias en el rango.
            alquileres_creados = 0
            delta_dias = (hasta - desde).days if hasta >= desde else 0

            for _ in range(numero):
                cliente = random.choice(clientes)
                pelicula = random.choice(peliculas)

                # Verificar límite de alquileres pendientes por cliente (limite_alquileres_pendientes=3)
                pendientes_cliente = Alquiler.objects.filter(cliente=cliente, pagado=False).count()
                if pendientes_cliente >= 3:
                    continue  # Saltar si ya tiene 3 pendientes

                offset = random.randint(0, max(delta_dias, 0))
                fecha_alquiler = desde + datetime.timedelta(days=offset)

                # Calcular fecha devolución con posibilidad de retraso (dias_maximo_retraso=3)
                dias_alquiler = random.randint(1, 7)
                retraso = random.randint(0, 3)  # Máximo 3 días de retraso
                fecha_devolucion = fecha_alquiler + datetime.timedelta(days=dias_alquiler + retraso)

                # Reducir stock (lógica de negocio)
                if pelicula.stock > 2:  # Mantener stock mínimo
                    pelicula.stock -= 1
                    pelicula.save()

                    # Crear alquiler pagado (venta)
                    Alquiler.objects.create(
                        cliente=cliente,
                        pelicula=pelicula,
                        fecha_alquiler=fecha_alquiler,
                        pagado=True,
                        fecha_devolucion=fecha_devolucion,
                        precio=pelicula.precio_alquiler
                    )
                    alquileres_creados += 1

            return redirect("ventas_list")
    else:
        form = SimularVentasForm(
            initial={
                "numero_ventas": 10,
                "desde": timezone.localdate(),
                "hasta": timezone.localdate(),
            }
        )

    return render(request, "tienda/simular_ventas.html", {"form": form})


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


class LoginView(LoginView):
    template_name = 'tienda/login.html'
    redirect_authenticated_user = True


class LogoutView(LogoutView):
    next_page = 'login'

