from django.test import TestCase, TransactionTestCase
from django.test import RequestFactory
from django.urls import reverse
from django.contrib.auth.models import User
from django.contrib.auth.models import Group
from django.contrib.auth.models import Permission
from django.contrib.admin.sites import AdminSite
from django.core.management import call_command
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.core.cache import cache
from django.db import close_old_connections
from django.db import connection
from django.db import OperationalError
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from django.conf import settings
from .models import Alquiler, Categoria, CierreCajaDiaria, Cliente, EventoDominio, HistorialPrecioPelicula, IntentoLoginFallido, MetodoPago, Pelicula, PerfilUsuario
from .forms import AlquilerCreateForm, AlquilerSearchForm, ClienteForm, PeliculaForm
from . import views as tienda_views
from .admin import (
    AlquilerInline,
    AlquilerAdmin,
    ClienteAdmin,
    CreadoEnRangeFilter,
    FechaAlquilerRangeFilter,
    FechaDevolucionRangeFilter,
    HistorialPrecioPeliculaAdmin,
    PeliculaAdmin,
    PerfilUsuarioAdmin,
)
from datetime import date, timedelta
from io import StringIO
import csv
from decimal import Decimal
import threading
from unittest.mock import patch


class ModelTests(TestCase):
    """Tests de modelos con fixtures para datos de prueba."""

    fixtures = ['test_data.json']

    def test_categoria_creation(self):
        """Test creación de categoría."""
        categoria = Categoria.objects.get(pk=1)
        self.assertEqual(categoria.nombre, "Acción")

    def test_pelicula_creation(self):
        """Test creación de película con relaciones."""
        pelicula = Pelicula.objects.get(pk=1)
        self.assertEqual(pelicula.titulo, "Matrix")
        self.assertEqual(pelicula.anio, 1999)
        self.assertEqual(pelicula.categoria.nombre, "Acción")
        self.assertEqual(pelicula.stock, 5)
        self.assertTrue(hasattr(pelicula, "director"))
        self.assertTrue(hasattr(pelicula, "pais_origen"))

    def test_cliente_creation(self):
        """Test creación de cliente."""
        cliente = Cliente.objects.get(pk=1)
        self.assertEqual(cliente.nombre, "Juan Pérez")
        self.assertEqual(cliente.email, "juan@example.com")
        self.assertEqual(len(cliente.dni), 8)

    def test_alquiler_creation(self):
        """Test creación de alquiler con relaciones."""
        alquiler = Alquiler.objects.get(pk=1)
        self.assertEqual(alquiler.cliente.nombre, "Juan Pérez")
        self.assertEqual(alquiler.pelicula.titulo, "Matrix")
        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.precio, 5.00)
        self.assertTrue(hasattr(alquiler, "metodo_pago"))
        self.assertTrue(hasattr(alquiler, "fecha_pago"))
        self.assertTrue(hasattr(alquiler, "estado"))

    def test_alquiler_pendiente(self):
        """Test alquiler pendiente."""
        alquiler = Alquiler.objects.get(pk=2)
        self.assertFalse(alquiler.pagado)
        self.assertEqual(alquiler.estado, Alquiler.ESTADO_PENDIENTE)

    def test_alquiler_no_permite_duplicado_mismo_cliente_pelicula_y_fecha(self):
        cliente = Cliente.objects.create(nombre="Cliente Unico", email="cliente-unico@example.com")
        categoria = Categoria.objects.create(nombre="Categoria Unica")
        pelicula = Pelicula.objects.create(
            titulo="Pelicula Unica",
            anio=2024,
            categoria=categoria,
            precio_alquiler=Decimal("9.00"),
            stock=5,
        )
        fecha = date.today()
        Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=fecha,
            precio=Decimal("9.00"),
            pagado=False,
        )

        duplicado = Alquiler(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=fecha,
            precio=Decimal("9.00"),
            pagado=False,
        )

        with self.assertRaises(ValidationError):
            duplicado.full_clean()

    def test_pelicula_str_method(self):
        """Test método __str__ de Pelicula."""
        pelicula = Pelicula.objects.get(pk=1)
        self.assertEqual(str(pelicula), "Matrix (1999)")

    def test_cliente_str_method(self):
        """Test método __str__ de Cliente."""
        cliente = Cliente.objects.get(pk=1)
        self.assertEqual(str(cliente), "Juan Pérez")

    def test_metodo_pago_str_method(self):
        metodo = MetodoPago.objects.create(nombre="Efectivo")
        self.assertEqual(str(metodo), "Efectivo")

    def test_alquiler_puede_asociar_metodo_pago_opcional(self):
        metodo = MetodoPago.objects.create(nombre="Tarjeta")
        cliente = Cliente.objects.create(nombre="Cliente Pago", email="cliente-pago@example.com")
        categoria = Categoria.objects.create(nombre="Drama Pago")
        pelicula = Pelicula.objects.create(
            titulo="Pago Asociado",
            anio=2024,
            categoria=categoria,
            precio_alquiler=Decimal("12.00"),
            stock=4,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            metodo_pago=metodo,
            fecha_alquiler=date.today(),
            precio=Decimal("12.00"),
            pagado=False,
        )

        self.assertEqual(alquiler.metodo_pago, metodo)

    def test_alquiler_pagado_asigna_fecha_pago_automatica(self):
        cliente = Cliente.objects.create(nombre="Cliente Fecha Pago", email="cliente-fecha@example.com")
        categoria = Categoria.objects.create(nombre="Categoria Fecha Pago")
        pelicula = Pelicula.objects.create(
            titulo="Fecha Pago",
            anio=2024,
            categoria=categoria,
            precio_alquiler=Decimal("10.00"),
            stock=4,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("10.00"),
            pagado=True,
        )

        self.assertEqual(alquiler.fecha_pago, timezone.localdate())
        self.assertEqual(alquiler.estado, Alquiler.ESTADO_PAGADO)

    def test_alquiler_str_method(self):
        """Test método __str__ de Alquiler."""
        alquiler = Alquiler.objects.get(pk=1)
        expected = "Alquiler: Matrix (1999) - Juan Pérez"
        self.assertEqual(str(alquiler), expected)

    def test_pelicula_rechaza_slug_sin_prefijo_obligatorio(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula(
            titulo="Slug Inválido",
            anio=2020,
            categoria=categoria,
            precio_alquiler=Decimal("7.50"),
            stock=2,
            slug="prefijo-incorrecto",
        )

        with self.assertRaises(ValidationError):
            pelicula.full_clean()

    def test_pelicula_rechaza_duracion_minutos_invalida(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula(
            titulo="Duracion Inválida",
            anio=2020,
            categoria=categoria,
            precio_alquiler=Decimal("7.50"),
            stock=2,
            duracion_minutos=0,
        )

        with self.assertRaises(ValidationError):
            pelicula.full_clean()

    def test_pelicula_rechaza_precio_negativo(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula(
            titulo="Precio Inválido",
            anio=2020,
            categoria=categoria,
            precio_alquiler=Decimal("-1.00"),
            stock=2,
        )

        with self.assertRaises(ValidationError):
            pelicula.full_clean()

    def test_alquiler_autocompleta_precio_desde_pelicula(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Autoprecio",
            anio=2021,
            categoria=categoria,
            precio_alquiler=Decimal("12.25"),
            stock=4,
        )

        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            pagado=False,
        )

        self.assertEqual(alquiler.precio, Decimal("12.25"))

    def test_marcar_pagado_asigna_fecha_pago(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Pago Manual",
            anio=2024,
            categoria=categoria,
            precio_alquiler=Decimal("7.50"),
            stock=5,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("7.50"),
            pagado=False,
        )

        alquiler.marcar_pagado()
        alquiler.refresh_from_db()

        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.fecha_pago, timezone.localdate())
        self.assertEqual(alquiler.estado, Alquiler.ESTADO_PAGADO)

    def test_anular_actualiza_estado_anulado(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Anular Estado",
            anio=2024,
            categoria=categoria,
            precio_alquiler=Decimal("7.50"),
            stock=5,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("7.50"),
            pagado=False,
        )

        alquiler.anular()
        alquiler.refresh_from_db()

        self.assertTrue(alquiler.anulado)
        self.assertEqual(alquiler.estado, Alquiler.ESTADO_ANULADO)

    def test_evento_dominio_creacion_y_str(self):
        evento = EventoDominio.objects.create(
            tipo_evento="alquiler_creado",
            entidad="Alquiler",
            entidad_id=99,
            descripcion="Se registró un alquiler de prueba.",
            payload={"cliente": "Juan Pérez", "precio": "5.00"},
        )

        self.assertEqual(evento.payload["cliente"], "Juan Pérez")
        self.assertEqual(str(evento), "alquiler_creado - Alquiler#99")

    def test_post_delete_registra_evento_de_auditoria(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Eliminarme",
            anio=2022,
            categoria=categoria,
            precio_alquiler=Decimal("7.00"),
            stock=2,
        )
        pelicula_id = pelicula.pk

        pelicula.delete()

        evento = EventoDominio.objects.filter(
            tipo_evento="eliminacion",
            entidad="Pelicula",
            entidad_id=pelicula_id,
        ).latest("id")
        self.assertEqual(evento.payload["titulo"], "Eliminarme")

    def test_post_save_registra_evento_de_creacion(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=Pelicula.objects.create(
                titulo="Evento Creacion",
                anio=2022,
                categoria=categoria,
                precio_alquiler=Decimal("6.00"),
                stock=2,
            ),
            fecha_alquiler=date.today(),
            precio=Decimal("6.00"),
            pagado=False,
        )

        evento = EventoDominio.objects.filter(
            tipo_evento="creacion",
            entidad="Alquiler",
            entidad_id=alquiler.pk,
        ).latest("id")
        self.assertEqual(evento.payload["pagado"], False)

    def test_post_save_registra_evento_de_actualizacion(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Evento Actualizacion",
            anio=2022,
            categoria=categoria,
            precio_alquiler=Decimal("7.00"),
            stock=2,
        )

        pelicula.stock = 4
        pelicula.save()

        evento = EventoDominio.objects.filter(
            tipo_evento="actualizacion",
            entidad="Pelicula",
            entidad_id=pelicula.pk,
        ).latest("id")
        self.assertEqual(evento.payload["stock"], 4)

    def test_historial_precio_se_registra_cuando_cambia_precio_pelicula(self):
        categoria = Categoria.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Con Historial",
            anio=2021,
            categoria=categoria,
            precio_alquiler=Decimal("8.00"),
            stock=2,
        )

        pelicula.precio_alquiler = Decimal("9.50")
        pelicula.save()

        historial = HistorialPrecioPelicula.objects.get(pelicula=pelicula)
        self.assertEqual(historial.precio_anterior, Decimal("8.00"))
        self.assertEqual(historial.precio_nuevo, Decimal("9.50"))

    def test_alquiler_rechaza_fecha_devolucion_anterior_a_alquiler_en_modelo(self):
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.get(pk=1)
        alquiler = Alquiler(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() - timedelta(days=1),
            precio=Decimal("5.00"),
        )

        with self.assertRaises(ValidationError):
            alquiler.full_clean()

    def test_alquiler_rechaza_pelicula_sin_stock_en_modelo(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Sin Stock",
            anio=2021,
            categoria=categoria,
            precio_alquiler=Decimal("6.50"),
            stock=0,
        )
        alquiler = Alquiler(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("6.50"),
        )

        with self.assertRaises(ValidationError):
            alquiler.full_clean()

    def test_marcar_pagado_es_idempotente(self):
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.get(pk=1)
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("5.00"),
            pagado=False,
        )

        primera_fecha = date.today() + timedelta(days=2)
        segunda_fecha = date.today() + timedelta(days=5)

        primer_resultado = alquiler.marcar_pagado(fecha_devolucion=primera_fecha)
        segundo_resultado = alquiler.marcar_pagado(fecha_devolucion=segunda_fecha)
        alquiler.refresh_from_db()

        self.assertTrue(primer_resultado)
        self.assertFalse(segundo_resultado)
        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.fecha_devolucion, primera_fecha)

    def test_anular_alquiler_restituye_stock(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Reversible",
            anio=2021,
            categoria=categoria,
            precio_alquiler=Decimal("8.00"),
            stock=1,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.00"),
            pagado=False,
        )

        resultado = alquiler.anular()
        pelicula.refresh_from_db()
        alquiler.refresh_from_db()

        self.assertTrue(resultado)
        self.assertTrue(alquiler.anulado)
        self.assertEqual(pelicula.stock, 2)

    def test_anular_alquiler_es_idempotente_y_no_duplica_stock(self):
        categoria = Categoria.objects.get(pk=1)
        cliente = Cliente.objects.get(pk=1)
        pelicula = Pelicula.objects.create(
            titulo="Anulacion Idempotente",
            anio=2021,
            categoria=categoria,
            precio_alquiler=Decimal("8.00"),
            stock=1,
        )
        alquiler = Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.00"),
            pagado=False,
        )

        primer_resultado = alquiler.anular()
        segundo_resultado = alquiler.anular()
        pelicula.refresh_from_db()

        self.assertTrue(primer_resultado)
        self.assertFalse(segundo_resultado)
        self.assertEqual(pelicula.stock, 2)

    def test_usuario_nuevo_crea_perfil_con_cambio_password_pendiente(self):
        user = User.objects.create_user(username="nuevo", password="Temporal123!")
        perfil = PerfilUsuario.objects.get(usuario=user)
        self.assertTrue(perfil.debe_cambiar_password)


class ViewTests(TestCase):
    """Tests de vistas con datos de prueba usando fixtures."""

    fixtures = ['test_data.json']

    def test_index_view(self):
        """Test vista index con datos de prueba."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Películas')  # Etiqueta presente
        self.assertContains(response, '2')  # Número de películas de fixture

    def test_pelicula_list_view(self):
        """Test vista lista de películas."""
        response = self.client.get('/peliculas/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Matrix')
        self.assertContains(response, 'Toy Story')

    def test_pelicula_detail_view_muestra_metricas(self):
        pelicula = Pelicula.objects.get(titulo="Matrix")

        response = self.client.get(reverse("tienda:pelicula_detail", args=[pelicula.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Veces alquilada")
        self.assertContains(response, "Historial reciente de alquileres")
        self.assertContains(response, pelicula.titulo)

    def test_cliente_list_view(self):
        """Test vista lista de clientes."""
        response = self.client.get('/clientes/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Juan Pérez')
        self.assertContains(response, 'María García')
        self.assertContains(response, 'Ver inactivos')

    def test_cliente_detail_view_muestra_historial(self):
        cliente = Cliente.objects.get(nombre="Juan Pérez")

        response = self.client.get(reverse("tienda:cliente_detail", args=[cliente.pk]))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Historial de alquileres")
        self.assertContains(response, cliente.nombre)

    def test_alquiler_list_view(self):
        """Test vista lista de alquileres."""
        response = self.client.get('/alquileres/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Matrix')  # Película alquilada

    def test_alquiler_list_permite_ordenar_por_precio(self):
        cliente = Cliente.objects.get(nombre="Juan Pérez")
        pelicula = Pelicula.objects.get(titulo="Toy Story")
        Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("1.00"),
            pagado=False,
        )

        response = self.client.get("/alquileres/?orden=precio")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["alquileres"][0].precio, Decimal("1.00"))

    def test_alquiler_list_preserva_querystring_en_paginacion(self):
        response = self.client.get("/alquileres/?pagado=0&orden=precio")

        self.assertEqual(response.status_code, 200)
        self.assertIn("pagado=0", response.context["preserved_querystring"])
        self.assertIn("orden=precio", response.context["preserved_querystring"])

    def test_ventas_list_view(self):
        """Test vista lista de ventas (alquileres pagados)."""
        response = self.client.get('/ventas/')
        self.assertEqual(response.status_code, 200)
        # Debería mostrar el alquiler pagado de la fixture

    def test_categoria_list_view(self):
        """Test vista lista de categorías."""
        response = self.client.get('/categorias/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Acción')
        self.assertContains(response, 'Comedia')
        self.assertContains(response, 'Ver inactivas')

    def test_index_view_reutiliza_metricas_cacheadas(self):
        cache.clear()
        primera = self.client.get('/')
        Categoria.objects.create(nombre="Nueva desde cache")
        response = self.client.get('/')

        self.assertEqual(primera.status_code, 200)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '2')

    def test_listado_clientes_muestra_breadcrumbs(self):
        response = self.client.get('/clientes/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Inicio')
        self.assertContains(response, 'Clientes')

    def test_pelicula_list_view_muestra_enlace_inactivas(self):
        response = self.client.get('/peliculas/')

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Ver inactivas')


class CachedMetricsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.categoria = Categoria.objects.create(nombre="Cache")
        self.pelicula = Pelicula.objects.create(
            titulo="Cacheada",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("9.00"),
            stock=4,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Cache",
            email="cache@example.com",
        )

    def test_get_index_metrics_guarda_y_reutiliza_cache(self):
        from . import views as tienda_views

        primera = tienda_views.get_index_metrics()
        Categoria.objects.create(nombre="No deberia verse aun")
        segunda = tienda_views.get_index_metrics()

        self.assertEqual(primera, segunda)
        self.assertEqual(segunda["total_peliculas"], 1)

    def test_dashboard_view_expone_metricas_en_contexto(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn("total_peliculas", response.context)
        self.assertIn("total_clientes", response.context)
        self.assertIn("alquileres_pendientes", response.context)
        self.assertIn("ingresos", response.context)


class ErrorPageTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()

    def test_custom_404_renderiza_pagina_personalizada(self):
        request = self.factory.get("/ruta-inexistente/")

        response = tienda_views.custom_404(request, exception=Exception("not found"))

        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Página no encontrada", status_code=404)

    def test_custom_500_renderiza_pagina_personalizada(self):
        request = self.factory.get("/error-interno/")

        response = tienda_views.custom_500(request)

        self.assertEqual(response.status_code, 500)
        self.assertContains(response, "Ocurrió un error interno", status_code=500)


class UrlSchemeTests(TestCase):
    def test_reverse_usa_rutas_canonicas_consistentes(self):
        self.assertEqual(reverse("tienda:categoria_create"), "/categorias/crear/")
        self.assertEqual(reverse("tienda:pelicula_detail", args=[1]), "/peliculas/1/")
        self.assertEqual(reverse("tienda:pelicula_create"), "/peliculas/crear/")
        self.assertEqual(reverse("tienda:cliente_detail", args=[1]), "/clientes/1/")
        self.assertEqual(reverse("tienda:cliente_create"), "/clientes/crear/")
        self.assertEqual(reverse("tienda:alquiler_create"), "/alquileres/crear/")
        self.assertEqual(reverse("tienda:alquiler_search"), "/alquileres/busqueda/")
        self.assertEqual(reverse("tienda:alquiler_export_csv"), "/alquileres/exportar/")
        self.assertEqual(reverse("tienda:ventas_simular"), "/ventas/simulacion/")


class GroupPermissionSetupTests(TestCase):
    def test_grupo_cajero_se_crea_con_permisos_base(self):
        grupo = Group.objects.get(name="cajero")
        permisos = set(grupo.permissions.values_list("codename", flat=True))

        self.assertIn("add_alquiler", permisos)
        self.assertIn("change_cliente", permisos)
        self.assertIn("puede_marcar_pagado", permisos)
        self.assertNotIn("puede_simular_ventas", permisos)

    def test_grupo_supervisor_se_crea_con_permiso_para_simular_ventas(self):
        grupo = Group.objects.get(name="supervisor")
        permisos = set(grupo.permissions.values_list("codename", flat=True))

        self.assertIn("puede_simular_ventas", permisos)
        self.assertIn("delete_pelicula", permisos)
        self.assertIn("delete_alquiler", permisos)


class AdminValidationTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.alquiler_admin = AlquilerAdmin(Alquiler, self.site)
        self.categoria = Categoria.objects.create(nombre="Admin Validacion")
        self.pelicula = Pelicula.objects.create(
            titulo="Control Manual",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("9.50"),
            stock=4,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Admin",
            email="admin@example.com",
        )

    def test_admin_rechaza_pagado_sin_fecha_devolucion(self):
        form_class = self.alquiler_admin.get_form(request=None)
        form = form_class(
            data={
                "cliente": self.cliente.pk,
                "pelicula": self.pelicula.pk,
                "fecha_alquiler": date.today().isoformat(),
                "fecha_devolucion": "",
                "pagado": "on",
                "anulado": "",
                "precio": "9.50",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "Un alquiler marcado como pagado debe registrar una fecha de devolución.",
            form.non_field_errors(),
        )

    def test_admin_rechaza_alquiler_pagado_y_anulado_al_mismo_tiempo(self):
        form_class = self.alquiler_admin.get_form(request=None)
        form = form_class(
            data={
                "cliente": self.cliente.pk,
                "pelicula": self.pelicula.pk,
                "fecha_alquiler": date.today().isoformat(),
                "fecha_devolucion": (date.today() + timedelta(days=1)).isoformat(),
                "pagado": "on",
                "anulado": "on",
                "precio": "9.50",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn(
            "Un alquiler no puede estar pagado y anulado al mismo tiempo.",
            form.non_field_errors(),
        )


class AdminAutocompleteTests(TestCase):
    def setUp(self):
        self.site = AdminSite()

    def test_admins_configuran_autocomplete_fields_en_relaciones(self):
        pelicula_admin = PeliculaAdmin(Pelicula, self.site)
        alquiler_admin = AlquilerAdmin(Alquiler, self.site)
        historial_admin = HistorialPrecioPeliculaAdmin(HistorialPrecioPelicula, self.site)
        perfil_admin = PerfilUsuarioAdmin(PerfilUsuario, self.site)

        self.assertEqual(pelicula_admin.autocomplete_fields, ["categoria"])
        self.assertEqual(alquiler_admin.autocomplete_fields, ["cliente", "pelicula"])
        self.assertEqual(historial_admin.autocomplete_fields, ["pelicula"])
        self.assertEqual(perfil_admin.autocomplete_fields, ["usuario"])


class AdminInlineTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.staff_user = User.objects.create_user(username="inline_staff", password="Clave123!")
        self.staff_user.is_staff = True
        self.staff_user.save(update_fields=["is_staff"])

    def test_cliente_admin_incluye_inline_de_alquileres(self):
        cliente_admin = ClienteAdmin(Cliente, self.site)
        self.assertIn(AlquilerInline, cliente_admin.inlines)

    def test_inline_de_alquiler_no_permita_agregar_desde_cliente(self):
        inline = AlquilerInline(Cliente, self.site)
        request = type("Request", (), {"user": self.staff_user})()

        self.assertFalse(inline.has_add_permission(request))
        self.assertTrue(inline.show_change_link)
        self.assertIn("pelicula", inline.readonly_fields)


class AdminCalculatedColumnsTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.admin = ClienteAdmin(Cliente, self.site)
        self.categoria = Categoria.objects.create(nombre="Admin Gastos")
        self.pelicula = Pelicula.objects.create(
            titulo="Cuenta Cliente",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("10.00"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Gasto",
            email="gasto@example.com",
        )
        Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=1),
            precio=Decimal("10.00"),
            pagado=True,
        )
        Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() + timedelta(days=1),
            precio=Decimal("7.50"),
            pagado=False,
        )

    def test_cliente_admin_muestra_columna_total_gastado(self):
        self.assertIn("total_gastado", self.admin.list_display)

    def test_total_gastado_solo_suma_alquileres_pagados(self):
        request = type("Request", (), {"user": None})()
        cliente = self.admin.get_queryset(request).get(pk=self.cliente.pk)

        self.assertEqual(self.admin.total_gastado(cliente), Decimal("10.00"))


class AdminActionsTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.admin = AlquilerAdmin(Alquiler, self.site)
        self.categoria = Categoria.objects.create(nombre="Acciones Admin")
        self.pelicula = Pelicula.objects.create(
            titulo="Lote Pago",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("12.00"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Lote",
            email="lote@example.com",
        )
        self.alquiler_pendiente = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("12.00"),
            pagado=False,
        )
        self.alquiler_pagado = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() + timedelta(days=1),
            fecha_devolucion=date.today() + timedelta(days=1),
            precio=Decimal("12.00"),
            pagado=True,
        )
        self.alquiler_anulado = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() + timedelta(days=2),
            precio=Decimal("12.00"),
            pagado=False,
            anulado=True,
        )

    def test_accion_marcar_pagados_en_lote_actualiza_solo_alquileres_validos(self):
        messages = []
        request = type("Request", (), {})()
        self.admin.message_user = lambda req, message, level=None: messages.append((message, level))

        queryset = Alquiler.objects.filter(pk__in=[
            self.alquiler_pendiente.pk,
            self.alquiler_pagado.pk,
            self.alquiler_anulado.pk,
        ])

        self.admin.marcar_pagados_en_lote(request, queryset)

        self.alquiler_pendiente.refresh_from_db()
        self.alquiler_pagado.refresh_from_db()
        self.alquiler_anulado.refresh_from_db()

        self.assertTrue(self.alquiler_pendiente.pagado)
        self.assertIsNotNone(self.alquiler_pendiente.fecha_devolucion)
        self.assertTrue(self.alquiler_pagado.pagado)
        self.assertFalse(self.alquiler_anulado.pagado)

        self.assertEqual(len(messages), 2)
        self.assertIn("Se marcaron 1 alquiler(es) como pagados.", messages[0][0])
        self.assertIn("Se omitieron 2 alquiler(es)", messages[1][0])


class AdminReadonlyFieldsTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.admin = AlquilerAdmin(Alquiler, self.site)
        self.staff_user = User.objects.create_user(username="staff_admin", password="Clave123!")
        self.staff_user.is_staff = True
        self.staff_user.save(update_fields=["is_staff"])
        self.superuser = User.objects.create_superuser(
            username="root_admin",
            email="root@example.com",
            password="Clave123!",
        )
        self.categoria = Categoria.objects.create(nombre="Solo Lectura")
        self.pelicula = Pelicula.objects.create(
            titulo="Estado Admin",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("8.50"),
            stock=3,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Solo Lectura",
            email="readonly@example.com",
        )

    def test_alquiler_nuevo_no_agrega_readonly_fields_extra(self):
        request = type("Request", (), {"user": self.superuser})()
        readonly_fields = self.admin.get_readonly_fields(request=request, obj=None)
        self.assertEqual(readonly_fields, [])

    def test_usuario_no_superuser_tiene_campos_sensibles_como_solo_lectura(self):
        request = type("Request", (), {"user": self.staff_user})()

        readonly_fields = self.admin.get_readonly_fields(request=request, obj=None)

        self.assertIn("precio", readonly_fields)
        self.assertIn("pagado", readonly_fields)
        self.assertIn("anulado", readonly_fields)

    def test_superuser_puede_editar_campos_sensibles_si_el_objeto_sigue_abierto(self):
        request = type("Request", (), {"user": self.superuser})()

        readonly_fields = self.admin.get_readonly_fields(request=request, obj=None)

        self.assertNotIn("precio", readonly_fields)
        self.assertNotIn("pagado", readonly_fields)
        self.assertNotIn("anulado", readonly_fields)

    def test_alquiler_pagado_bloquea_campos_clave(self):
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=1),
            precio=Decimal("8.50"),
            pagado=True,
        )
        request = type("Request", (), {"user": self.superuser})()

        readonly_fields = self.admin.get_readonly_fields(request=request, obj=alquiler)

        self.assertIn("cliente", readonly_fields)
        self.assertIn("pelicula", readonly_fields)
        self.assertIn("fecha_alquiler", readonly_fields)
        self.assertIn("precio", readonly_fields)
        self.assertIn("pagado", readonly_fields)

    def test_alquiler_anulado_bloquea_campos_clave(self):
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.50"),
            pagado=False,
            anulado=True,
        )
        request = type("Request", (), {"user": self.superuser})()

        readonly_fields = self.admin.get_readonly_fields(request=request, obj=alquiler)

        self.assertIn("cliente", readonly_fields)
        self.assertIn("pelicula", readonly_fields)
        self.assertIn("fecha_alquiler", readonly_fields)
        self.assertIn("precio", readonly_fields)
        self.assertIn("anulado", readonly_fields)


class AdminDateRangeFilterTests(TestCase):
    def setUp(self):
        self.site = AdminSite()
        self.categoria = Categoria.objects.create(nombre="Filtros Admin")
        self.pelicula = Pelicula.objects.create(
            titulo="Fecha Admin",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("7.00"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Filtro",
            email="filtro@example.com",
        )
        self.alquiler_hoy = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=1),
            precio=Decimal("7.00"),
            pagado=False,
        )
        self.alquiler_antiguo = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() - timedelta(days=10),
            fecha_devolucion=None,
            precio=Decimal("7.00"),
            pagado=False,
        )

    def test_filtro_fecha_alquiler_ultimos_7_dias(self):
        filtro = FechaAlquilerRangeFilter(
            request=None,
            params={"fecha_alquiler_range": "last_7_days"},
            model=Alquiler,
            model_admin=AlquilerAdmin(Alquiler, self.site),
        )
        filtro.used_parameters[filtro.parameter_name] = "last_7_days"

        queryset = filtro.queryset(None, Alquiler.objects.all())

        self.assertIn(self.alquiler_hoy, queryset)
        self.assertNotIn(self.alquiler_antiguo, queryset)

    def test_filtro_fecha_devolucion_sin_fecha(self):
        filtro = FechaDevolucionRangeFilter(
            request=None,
            params={"fecha_devolucion_range": "empty"},
            model=Alquiler,
            model_admin=AlquilerAdmin(Alquiler, self.site),
        )
        filtro.used_parameters[filtro.parameter_name] = "empty"

        queryset = filtro.queryset(None, Alquiler.objects.all())

        self.assertIn(self.alquiler_antiguo, queryset)
        self.assertNotIn(self.alquiler_hoy, queryset)

    def test_filtro_creado_en_hoy_incluye_evento_reciente(self):
        evento = EventoDominio.objects.create(
            tipo_evento="prueba",
            entidad="Alquiler",
            entidad_id=self.alquiler_hoy.pk,
            descripcion="evento reciente",
            payload={},
        )
        filtro = CreadoEnRangeFilter(
            request=None,
            params={"creado_en_range": "today"},
            model=EventoDominio,
            model_admin=None,
        )
        filtro.used_parameters[filtro.parameter_name] = "today"

        queryset = filtro.queryset(None, EventoDominio.objects.all())

        self.assertIn(evento, queryset)


class FormTests(TestCase):
    """Tests para formularios con casos válidos e inválidos."""

    def setUp(self):
        """Crear datos de prueba."""
        self.categoria = Categoria.objects.create(nombre="Acción")
        self.pelicula = Pelicula.objects.create(
            titulo="Test Movie",
            anio=2023,
            categoria=self.categoria,
            precio_alquiler=10.00,
            stock=5
        )
        self.cliente = Cliente.objects.create(
            nombre="Juan Pérez",
            email="juan@example.com"
        )
        self.user = User.objects.create_user(username="testuser", password="12345")

    def test_alquiler_create_form_valid(self):
        """Test caso válido para AlquilerCreateForm."""
        metodo = MetodoPago.objects.create(nombre="Yape")
        form_data = {
            'cliente': self.cliente.id,
            'pelicula': self.pelicula.id,
            'metodo_pago': metodo.id,
            'fecha_alquiler': date.today(),
            'fecha_devolucion': date.today() + timedelta(days=3),
            'precio': 10.00
        }
        form = AlquilerCreateForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_alquiler_create_form_acepta_metodo_pago_vacio(self):
        form_data = {
            'cliente': self.cliente.id,
            'pelicula': self.pelicula.id,
            'metodo_pago': '',
            'fecha_alquiler': date.today(),
            'fecha_devolucion': date.today() + timedelta(days=3),
            'precio': 10.00
        }
        form = AlquilerCreateForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_alquiler_create_form_invalid_stock_insuficiente(self):
        """Test caso inválido: stock insuficiente."""
        # Crear alquiler que agote stock
        Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=1),
            precio=10.00,
            pagado=False
        )
        # Intentar otro alquiler con stock=0
        self.pelicula.stock = 0
        self.pelicula.save()

        form_data = {
            'cliente': self.cliente.id,
            'pelicula': self.pelicula.id,
            'fecha_alquiler': date.today(),
            'fecha_devolucion': date.today() + timedelta(days=3),
            'precio': 10.00
        }
        form = AlquilerCreateForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('pelicula', form.errors)

    def test_alquiler_create_form_invalid_fecha_devolucion_pasada(self):
        """Test caso inválido: fecha devolución en el pasado."""
        form_data = {
            'cliente': self.cliente.id,
            'pelicula': self.pelicula.id,
            'fecha_alquiler': date.today(),
            'fecha_devolucion': date.today() - timedelta(days=1),  # Pasado
            'precio': 10.00
        }
        form = AlquilerCreateForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('__all__', form.errors)

    def test_pelicula_form_valid(self):
        """Test caso válido para PeliculaForm."""
        form_data = {
            'titulo': 'Nueva Película',
            'anio': 2024,
            'duracion_minutos': 120,
            'director': 'Directora Test',
            'pais_origen': 'Perú',
            'categoria': self.categoria.id,
            'precio_alquiler': 15.00,
            'stock': 10
        }
        form = PeliculaForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_pelicula_form_invalid_anio_futuro(self):
        """Test caso inválido: año mayor al actual."""
        form_data = {
            'titulo': 'Película Futura',
            'anio': 2030,  # Futuro
            'duracion_minutos': 120,
            'categoria': self.categoria.id,
            'precio_alquiler': 15.00,
            'stock': 10
        }
        form = PeliculaForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('anio', form.errors)

    def test_pelicula_form_invalid_titulo_solo_espacios(self):
        form_data = {
            'titulo': '   ',
            'anio': 2024,
            'duracion_minutos': 120,
            'categoria': self.categoria.id,
            'precio_alquiler': 15.00,
            'stock': 10
        }
        form = PeliculaForm(data=form_data)

        self.assertFalse(form.is_valid())
        self.assertIn('titulo', form.errors)
        self.assertIn('vacío', form.errors['titulo'][0])

    def test_pelicula_form_invalid_stock_negativo(self):
        """Test caso inválido: stock negativo."""
        form_data = {
            'titulo': 'Película Test',
            'anio': 2023,
            'categoria': self.categoria.id,
            'precio_alquiler': 15.00,
            'stock': -1  # Negativo
        }
        form = PeliculaForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('stock', form.errors)

    def test_pelicula_form_invalid_precio_menor_al_minimo_setting(self):
        form_data = {
            'titulo': 'Película Barata',
            'anio': 2023,
            'duracion_minutos': 120,
            'categoria': self.categoria.id,
            'precio_alquiler': '0.50',
            'stock': 5,
        }
        form = PeliculaForm(data=form_data)

        self.assertFalse(form.is_valid())
        self.assertIn('precio_alquiler', form.errors)
        self.assertIn(str(settings.MIN_PRECIO_ALQUILER), form.errors['precio_alquiler'][0])

    def test_cliente_form_valid(self):
        """Test caso válido para ClienteForm."""
        form_data = {
            'nombre': 'María García',
            'dni': '12345678',
            'email': 'maria@example.com'
        }
        form = ClienteForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_cliente_form_invalid_email_duplicado(self):
        """Test caso inválido: email duplicado."""
        form_data = {
            'nombre': 'Otro Cliente',
            'dni': '87654321',
            'email': 'juan@example.com'  # Ya existe
        }
        form = ClienteForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)

    def test_cliente_form_invalid_dni_longitud(self):
        form_data = {
            'nombre': 'Cliente DNI',
            'dni': '1234',
            'email': 'dni@example.com'
        }
        form = ClienteForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('dni', form.errors)

    def test_cliente_form_invalid_dni_duplicado(self):
        cliente_existente = Cliente.objects.get(pk=1)
        form_data = {
            'nombre': 'Otro Cliente',
            'dni': cliente_existente.dni,
            'email': 'otro-dni@example.com'
        }
        form = ClienteForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('dni', form.errors)

    def test_pelicula_slug_prefijo(self):
        """Test que el slug se guarda con el prefijo obligatorio."""
        pelicula = Pelicula.objects.create(
            titulo='Pelicula Slug',
            anio=2022,
            categoria=self.categoria,
            precio_alquiler=20.00,
            stock=3
        )

        self.assertTrue(pelicula.slug.startswith('elias--17'))

    def test_simular_ventas_form_valid(self):
        """Test SimularVentasForm con fechas válidas."""
        form_data = {
            'numero_ventas': 10,
            'desde': date.today() - timedelta(days=10),
            'hasta': date.today()
        }
        from .forms import SimularVentasForm
        form = SimularVentasForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_formularios_filtran_clientes_y_peliculas_inactivas(self):
        self.cliente.is_active = False
        self.cliente.save(update_fields=["is_active"])
        self.pelicula.is_active = False
        self.pelicula.save(update_fields=["is_active"])

        alquiler_form = AlquilerCreateForm()
        search_form = AlquilerSearchForm()

        self.assertNotIn(self.cliente, alquiler_form.fields["cliente"].queryset)
        self.assertNotIn(self.pelicula, alquiler_form.fields["pelicula"].queryset)
        self.assertNotIn(self.cliente, search_form.fields["cliente"].queryset)
        self.assertNotIn(self.pelicula, search_form.fields["pelicula"].queryset)

    def test_cliente_import_csv_form_valid(self):
        from .forms import ClienteImportCsvForm

        archivo = SimpleUploadedFile(
            "clientes.csv",
            b"nombre,email,telefono\nAna,ana@example.com,999111222\n",
            content_type="text/csv",
        )
        form = ClienteImportCsvForm(data={}, files={"archivo": archivo})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(len(form.cleaned_data["parsed_rows"]), 1)

    def test_cliente_import_csv_form_rechaza_columnas_invalidas(self):
        from .forms import ClienteImportCsvForm

        archivo = SimpleUploadedFile(
            "clientes.csv",
            b"nombre,correo,telefono\nAna,ana@example.com,999111222\n",
            content_type="text/csv",
        )
        form = ClienteImportCsvForm(data={}, files={"archivo": archivo})

        self.assertFalse(form.is_valid())
        self.assertIn("exactamente las columnas", form.errors["archivo"][0])

    def test_precio_categoria_lote_form_valid(self):
        from .forms import PrecioCategoriaLoteForm

        form = PrecioCategoriaLoteForm(
            data={
                "categoria": self.categoria.pk,
                "tipo_ajuste": "porcentaje",
                "valor": "10.00",
            }
        )

        self.assertTrue(form.is_valid(), form.errors)

    def test_precio_categoria_lote_form_rechaza_precio_negativo(self):
        from .forms import PrecioCategoriaLoteForm

        form = PrecioCategoriaLoteForm(
            data={
                "categoria": self.categoria.pk,
                "tipo_ajuste": "fijo",
                "valor": "-20.00",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("precio negativo", form.errors["__all__"][0])

    def test_cobro_masivo_form_valid(self):
        from .forms import CobroMasivoForm

        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("10.00"),
            pagado=False,
        )
        form = CobroMasivoForm(data={"alquiler_ids": str(alquiler.pk)})

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(len(form.cleaned_data["alquileres"]), 1)

    def test_cobro_masivo_form_rechaza_alquiler_ya_pagado(self):
        from .forms import CobroMasivoForm

        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("10.00"),
            pagado=True,
            fecha_devolucion=date.today(),
        )
        form = CobroMasivoForm(data={"alquiler_ids": str(alquiler.pk)})

        self.assertFalse(form.is_valid())
        self.assertIn("ya está pagado", form.errors["__all__"][0])

    def test_formularios_principales_exponen_help_text(self):
        from .forms import CategoriaForm, CobroMasivoForm, MarcarPagadoForm, PrecioCategoriaLoteForm, SimularVentasForm

        categoria_form = CategoriaForm()
        cliente_form = ClienteForm()
        pelicula_form = PeliculaForm()
        alquiler_form = AlquilerCreateForm()
        marcar_pagado_form = MarcarPagadoForm()
        cobro_masivo_form = CobroMasivoForm()
        simulacion_form = SimularVentasForm()
        precio_lote_form = PrecioCategoriaLoteForm()
        search_form = AlquilerSearchForm()

        self.assertTrue(categoria_form.fields["nombre"].help_text)
        self.assertTrue(cliente_form.fields["email"].help_text)
        self.assertTrue(pelicula_form.fields["precio_alquiler"].help_text)
        self.assertTrue(alquiler_form.fields["cliente"].help_text)
        self.assertTrue(marcar_pagado_form.fields["fecha_devolucion"].help_text)
        self.assertTrue(cobro_masivo_form.fields["alquiler_ids"].help_text)
        self.assertTrue(simulacion_form.fields["numero_ventas"].help_text)
        self.assertTrue(precio_lote_form.fields["tipo_ajuste"].help_text)
        self.assertTrue(search_form.fields["pagado"].help_text)

    def test_settings_define_min_precio_alquiler(self):
        self.assertTrue(hasattr(settings, "MIN_PRECIO_ALQUILER"))
        self.assertGreaterEqual(settings.MIN_PRECIO_ALQUILER, Decimal("0"))


class RegressionTests(TestCase):
    """Suite de regresión para bugs reportados o comportamientos frágiles."""

    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Suspenso")
        self.pelicula = Pelicula.objects.create(
            titulo="Caso Límite",
            anio=2023,
            categoria=self.categoria,
            precio_alquiler=12.50,
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Regresión",
            email="regresion@example.com",
        )

    def test_simular_ventas_form_completa_fechas_si_no_se_envian(self):
        """Evita regresión donde la simulación fallaba si no se enviaban fechas."""
        from .forms import SimularVentasForm

        form = SimularVentasForm(data={"numero_ventas": 5})

        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")
        self.assertEqual(form.cleaned_data["desde"], date.today())
        self.assertEqual(form.cleaned_data["hasta"], date.today())

    def test_marcar_pagado_asigna_fecha_actual_si_no_se_indica(self):
        """Evita regresión donde marcar pagado dejaba la devolución en blanco."""
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() - timedelta(days=2),
            pagado=False,
        )

        alquiler.marcar_pagado()
        alquiler.refresh_from_db()

        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.fecha_devolucion, timezone.localdate())

    def test_busqueda_de_alquileres_pendientes_respeta_filtro_false(self):
        """Evita regresión donde el filtro de pendientes podía ignorarse."""
        Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() - timedelta(days=3),
            pagado=False,
        )
        Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() - timedelta(days=1),
            pagado=True,
        )

        response = self.client.get("/alquileres/buscar/", {"pagado": "False"})

        self.assertEqual(response.status_code, 200)
        alquileres = list(response.context["alquileres"])
        self.assertEqual(len(alquileres), 1)
        self.assertFalse(alquileres[0].pagado)


class ManagementCommandTests(TestCase):
    """Tests para comandos custom de carga de datos."""

    def test_seed_data_crea_clientes_peliculas_y_categorias(self):
        output = StringIO()

        call_command("seed_data", clientes=2, peliculas=3, stdout=output)

        self.assertEqual(Categoria.objects.count(), 5)
        self.assertEqual(Cliente.objects.count(), 2)
        self.assertEqual(Pelicula.objects.count(), 3)
        self.assertIn("Seed completado", output.getvalue())

    def test_seed_data_no_duplica_registros_existentes(self):
        call_command("seed_data", clientes=2, peliculas=2)
        call_command("seed_data", clientes=2, peliculas=2)

        self.assertEqual(Categoria.objects.count(), 5)
        self.assertEqual(Cliente.objects.count(), 2)
        self.assertEqual(Pelicula.objects.count(), 2)


class CsvExportTests(TestCase):
    """Tests para exportación CSV y encabezado esperado."""

    def setUp(self):
        categoria = Categoria.objects.create(nombre="Aventura")
        pelicula = Pelicula.objects.create(
            titulo="Viaje Final",
            anio=2022,
            categoria=categoria,
            precio_alquiler=Decimal("9.90"),
            stock=4,
        )
        cliente = Cliente.objects.create(
            nombre="Cliente CSV",
            email="csv@example.com",
        )
        Alquiler.objects.create(
            cliente=cliente,
            pelicula=pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=2),
            precio=Decimal("9.90"),
            pagado=True,
        )

    def test_exportacion_csv_devuelve_encabezado_esperado(self):
        response = self.client.get("/alquileres/exportar-csv/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/csv")
        self.assertIn('attachment; filename="alquileres.csv"', response["Content-Disposition"])

        content = response.content.decode("utf-8").splitlines()
        rows = list(csv.reader(content))

        self.assertEqual(
            rows[0],
            ["id", "fecha_alquiler", "cliente", "pelicula", "categoria", "precio", "pagado", "fecha_devolucion"],
        )
        self.assertEqual(rows[1][2], "Cliente CSV")


class QueryOptimizationTests(TestCase):
    """Tests para evitar regresiones N+1 en listados optimizados."""

    def setUp(self):
        categoria = Categoria.objects.create(nombre="Optimizada")

        for index in range(15):
            pelicula = Pelicula.objects.create(
                titulo=f"Pelicula {index}",
                anio=2020 + (index % 3),
                categoria=categoria,
                precio_alquiler=Decimal("7.50"),
                stock=5,
            )
            cliente = Cliente.objects.create(
                nombre=f"Cliente {index}",
                email=f"cliente{index}@example.com",
            )
            Alquiler.objects.create(
                cliente=cliente,
                pelicula=pelicula,
                fecha_alquiler=date.today() - timedelta(days=index),
                fecha_devolucion=date.today() + timedelta(days=2),
                precio=Decimal("7.50"),
                pagado=index % 2 == 0,
            )

    def test_alquiler_list_no_hace_n_plus_one_para_relaciones(self):
        with CaptureQueriesContext(connection) as queries:
            response = self.client.get("/alquileres/")

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(
            len(queries),
            6,
            f"Se ejecutaron demasiadas consultas para el listado optimizado: {len(queries)}",
        )


class IntegrationFlowTests(TestCase):
    """Tests de integración para el flujo crear alquiler -> pagar -> venta."""

    def setUp(self):
        self.user = User.objects.create_user(username="flowuser", password="12345seguro")
        self.user.perfil_seguridad.debe_cambiar_password = False
        self.user.perfil_seguridad.save(update_fields=["debe_cambiar_password"])
        self.categoria = Categoria.objects.create(nombre="Integración")
        self.pelicula = Pelicula.objects.create(
            titulo="Ruta Completa",
            anio=2021,
            categoria=self.categoria,
            precio_alquiler=Decimal("8.75"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Integración",
            email="integracion@example.com",
        )

    def test_flujo_crear_alquiler_marcar_pagado_y_ver_en_ventas(self):
        self.client.login(username="flowuser", password="12345seguro")
        fecha_alquiler = date.today()
        fecha_devolucion = fecha_alquiler + timedelta(days=3)

        create_response = self.client.post(
            "/alquileres/nuevo/",
            {
                "cliente": self.cliente.id,
                "pelicula": self.pelicula.id,
                "fecha_alquiler": fecha_alquiler.isoformat(),
                "fecha_devolucion": fecha_devolucion.isoformat(),
                "precio": "8.75",
            },
        )
        self.assertEqual(create_response.status_code, 302)

        alquiler = Alquiler.objects.get(cliente=self.cliente, pelicula=self.pelicula)
        self.assertFalse(alquiler.pagado)

        pagar_response = self.client.post(
            f"/alquileres/{alquiler.pk}/marcar-pagado/",
            {"fecha_devolucion": fecha_devolucion.isoformat()},
        )
        self.assertEqual(pagar_response.status_code, 302)

        alquiler.refresh_from_db()
        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.fecha_devolucion, fecha_devolucion)

        ventas_response = self.client.get("/ventas/")
        self.assertEqual(ventas_response.status_code, 200)
        self.assertContains(ventas_response, "Cliente Integración")
        self.assertContains(ventas_response, "Ruta Completa")

    def test_marcar_pagado_respeta_next_para_volver_a_listado_filtrado(self):
        self.client.login(username="flowuser", password="12345seguro")
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.75"),
            pagado=False,
        )
        next_url = "/alquileres/?pagado=0"

        response = self.client.post(
            f"/alquileres/{alquiler.pk}/marcar-pagado/",
            {
                "fecha_devolucion": (date.today() + timedelta(days=1)).isoformat(),
                "next": next_url,
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, next_url)

    def test_crear_alquiler_muestra_mensaje_success(self):
        self.client.login(username="flowuser", password="12345seguro")

        response = self.client.post(
            "/alquileres/nuevo/",
            {
                "cliente": self.cliente.id,
                "pelicula": self.pelicula.id,
                "fecha_alquiler": date.today().isoformat(),
                "fecha_devolucion": (date.today() + timedelta(days=2)).isoformat(),
                "precio": "8.75",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alquiler registrado correctamente.")

    def test_crear_alquiler_invalido_muestra_bloque_de_errores_globales(self):
        self.client.login(username="flowuser", password="12345seguro")

        response = self.client.post(
            "/alquileres/nuevo/",
            {
                "cliente": self.cliente.id,
                "pelicula": self.pelicula.id,
                "fecha_alquiler": date.today().isoformat(),
                "fecha_devolucion": (date.today() - timedelta(days=1)).isoformat(),
                "precio": "8.75",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Revisa estos errores:")
        self.assertContains(response, "La fecha de devolución no puede ser anterior")

    def test_marcar_pagado_muestra_mensaje_success(self):
        self.client.login(username="flowuser", password="12345seguro")
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.75"),
            pagado=False,
        )

        response = self.client.post(
            f"/alquileres/{alquiler.pk}/marcar-pagado/",
            {"fecha_devolucion": (date.today() + timedelta(days=1)).isoformat()},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Alquiler marcado como pagado.")

    def test_cerrar_caja_diaria_bloquea_marcar_pagado(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="flowuser", password="12345seguro")
        alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("8.75"),
            pagado=False,
        )
        CierreCajaDiaria.objects.create(fecha=date.today(), cerrado_por=self.user)

        response = self.client.post(
            f"/alquileres/{alquiler.pk}/marcar-pagado/",
            {"fecha_devolucion": (date.today() + timedelta(days=1)).isoformat()},
            follow=True,
        )

        alquiler.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertFalse(alquiler.pagado)
        self.assertContains(response, "La caja del día ya está cerrada")


class ViewPermissionTests(TestCase):
    """Tests de vistas para permisos y respuestas HTTP."""

    def setUp(self):
        self.user = User.objects.create_user(username="permuser", password="12345seguro")
        self.user.perfil_seguridad.debe_cambiar_password = False
        self.user.perfil_seguridad.save(update_fields=["debe_cambiar_password"])
        self.categoria = Categoria.objects.create(nombre="Permisos")
        self.pelicula = Pelicula.objects.create(
            titulo="Protegida",
            anio=2020,
            categoria=self.categoria,
            precio_alquiler=Decimal("10.00"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Permisos",
            email="permiso@example.com",
        )
        self.alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            fecha_devolucion=date.today() + timedelta(days=2),
            precio=Decimal("10.00"),
            pagado=False,
        )

    def test_usuario_anonimo_es_redirigido_en_vistas_de_escritura(self):
        protected_urls = [
            "/categorias/nueva/",
            "/clientes/nuevo/",
            "/clientes/importar-csv/",
            "/peliculas/nueva/",
            "/peliculas/precios/lote/",
            "/alquileres/nuevo/",
            "/alquileres/cobro-masivo/",
            f"/alquileres/{self.alquiler.pk}/marcar-pagado/",
        ]

        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302)
            self.assertIn("/login/", response.url)

    def test_private_view_mixin_define_login_namespaced(self):
        self.assertEqual(str(tienda_views.PrivateViewMixin.login_url), "/login/")

    def test_usuario_autenticado_puede_abrir_vistas_protegidas(self):
        self.client.login(username="permuser", password="12345seguro")

        protected_urls = [
            "/categorias/nueva/",
            "/clientes/nuevo/",
            "/clientes/importar-csv/",
            "/peliculas/nueva/",
            "/peliculas/precios/lote/",
            "/alquileres/nuevo/",
            "/alquileres/cobro-masivo/",
            f"/alquileres/{self.alquiler.pk}/marcar-pagado/",
        ]

        for url in protected_urls:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, f"La ruta {url} no respondió 200 para usuario autenticado.")

    def test_importar_clientes_csv_crea_registros(self):
        self.client.login(username="permuser", password="12345seguro")
        archivo = SimpleUploadedFile(
            "clientes.csv",
            b"nombre,email,telefono\nCliente Importado,importado@example.com,999888777\n",
            content_type="text/csv",
        )

        response = self.client.post(
            "/clientes/importar-csv/",
            {"archivo": archivo},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Cliente.objects.filter(email="importado@example.com").exists())
        self.assertContains(response, "Se importaron 1 cliente(s) correctamente.")

    def test_importar_clientes_csv_invalido_no_crea_registros(self):
        self.client.login(username="permuser", password="12345seguro")
        archivo = SimpleUploadedFile(
            "clientes.csv",
            b"nombre,correo,telefono\nCliente Malo,malo@example.com,999888777\n",
            content_type="text/csv",
        )

        response = self.client.post("/clientes/importar-csv/", {"archivo": archivo})

        self.assertEqual(response.status_code, 200)
        self.assertFalse(Cliente.objects.filter(email="malo@example.com").exists())
        self.assertContains(response, "exactamente las columnas")

    def test_actualizar_precios_por_categoria_en_lote(self):
        self.client.login(username="permuser", password="12345seguro")
        otra = Pelicula.objects.create(
            titulo="Otra Protegida",
            anio=2021,
            categoria=self.categoria,
            precio_alquiler=Decimal("20.00"),
            stock=3,
        )

        response = self.client.post(
            "/peliculas/precios/lote/",
            {
                "categoria": self.categoria.pk,
                "tipo_ajuste": "porcentaje",
                "valor": "10.00",
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.pelicula.refresh_from_db()
        otra.refresh_from_db()
        self.assertEqual(self.pelicula.precio_alquiler, Decimal("11.00"))
        self.assertEqual(otra.precio_alquiler, Decimal("22.00"))
        self.assertContains(response, "Se actualizaron 2 película(s)")

    def test_cobro_masivo_por_ids_marca_alquileres_como_pagados(self):
        self.client.login(username="permuser", password="12345seguro")
        alquiler_2 = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today() + timedelta(days=1),
            precio=Decimal("10.00"),
            pagado=False,
        )

        response = self.client.post(
            "/alquileres/cobro-masivo/",
            {
                "alquiler_ids": f"{self.alquiler.pk},{alquiler_2.pk}",
                "fecha_devolucion": (date.today() + timedelta(days=1)).isoformat(),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.alquiler.refresh_from_db()
        alquiler_2.refresh_from_db()
        self.assertTrue(self.alquiler.pagado)
        self.assertTrue(alquiler_2.pagado)
        self.assertContains(response, "Se marcaron como pagados 2 alquiler(es).")

    def test_marcar_pagado_usa_select_for_update_en_post(self):
        self.client.login(username="permuser", password="12345seguro")

        with patch(
            "django.db.models.query.QuerySet.select_for_update",
            autospec=True,
            side_effect=lambda queryset, *args, **kwargs: queryset,
        ) as mocked_select_for_update:
            response = self.client.post(
                f"/alquileres/{self.alquiler.pk}/marcar-pagado/",
                {"fecha_devolucion": (date.today() + timedelta(days=2)).isoformat()},
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(mocked_select_for_update.called)

    def test_usuario_con_cambio_password_pendiente_es_redirigido(self):
        self.user.perfil_seguridad.debe_cambiar_password = True
        self.user.perfil_seguridad.save(update_fields=["debe_cambiar_password"])
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/cambiar-password-inicial/", response.url)

    def test_cambio_password_inicial_limpia_bloqueo(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post(
            "/cambiar-password-inicial/",
            {
                "old_password": "12345seguro",
                "new_password1": "NuevaClaveSegura123!",
                "new_password2": "NuevaClaveSegura123!",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.user.refresh_from_db()
        self.assertFalse(self.user.perfil_seguridad.debe_cambiar_password)

    def test_crear_alquiler_descuenta_stock(self):
        self.client.login(username="permuser", password="12345seguro")
        stock_inicial = self.pelicula.stock

        response = self.client.post(
            "/alquileres/nuevo/",
            {
                "cliente": self.cliente.id,
                "pelicula": self.pelicula.id,
                "fecha_alquiler": (date.today() + timedelta(days=3)).isoformat(),
                "fecha_devolucion": (date.today() + timedelta(days=5)).isoformat(),
                "precio": "10.00",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.pelicula.refresh_from_db()
        self.assertEqual(self.pelicula.stock, stock_inicial - 1)

    def test_crear_alquiler_usa_select_for_update(self):
        self.client.login(username="permuser", password="12345seguro")

        with patch(
            "django.db.models.query.QuerySet.select_for_update",
            autospec=True,
            side_effect=lambda queryset, *args, **kwargs: queryset,
        ) as mocked_select_for_update:
            response = self.client.post(
                "/alquileres/nuevo/",
                {
                    "cliente": self.cliente.id,
                    "pelicula": self.pelicula.id,
                    "fecha_alquiler": (date.today() + timedelta(days=3)).isoformat(),
                    "fecha_devolucion": (date.today() + timedelta(days=5)).isoformat(),
                    "precio": "10.00",
                },
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(mocked_select_for_update.called)

    def test_permiso_por_objeto_deniega_marcar_pagado_si_ya_esta_pagado(self):
        self.alquiler.pagado = True
        self.alquiler.save(update_fields=["pagado"])
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get(f"/alquileres/{self.alquiler.pk}/marcar-pagado/")

        self.assertEqual(response.status_code, 403)

    def test_staff_puede_ver_marcar_pagado_aunque_el_alquiler_ya_este_pagado(self):
        self.alquiler.pagado = True
        self.alquiler.save(update_fields=["pagado"])
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get(f"/alquileres/{self.alquiler.pk}/marcar-pagado/")

        self.assertEqual(response.status_code, 200)

    def test_usuario_sin_grupo_supervisor_no_puede_simular_ventas(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/ventas/simular/")

        self.assertEqual(response.status_code, 403)

    def test_usuario_con_grupo_supervisor_puede_simular_ventas(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/ventas/simular/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Simular ventas")

    def test_navegacion_anonima_no_muestra_enlaces_restringidos(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "Nuevo Alquiler")
        self.assertNotContains(response, "Simular Ventas")
        self.assertNotContains(response, ">Admin<", html=False)

    def test_navegacion_de_cajero_muestra_nuevo_alquiler_pero_no_simulacion(self):
        cajero_group, _ = Group.objects.get_or_create(name="cajero")
        self.user.groups.add(cajero_group)
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/")

        self.assertContains(response, "Nuevo Alquiler")
        self.assertNotContains(response, "Simular Ventas")

    def test_navegacion_de_supervisor_muestra_simulacion(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/")

        self.assertContains(response, "Simular Ventas")

    def test_navegacion_staff_muestra_enlace_admin(self):
        self.user.is_staff = True
        self.user.save(update_fields=["is_staff"])
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/")

        self.assertContains(response, "/admin/")

    def test_usuario_anonimo_no_puede_ver_auditoria(self):
        response = self.client.get("/auditoria/")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_usuario_autenticado_puede_ver_auditoria_reciente(self):
        EventoDominio.objects.create(
            tipo_evento="creacion",
            entidad="Cliente",
            entidad_id=self.cliente.pk,
            descripcion="Alta de cliente de prueba.",
            payload={"cliente": self.cliente.nombre},
        )
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.get("/auditoria/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Auditoría reciente")
        self.assertContains(response, "Alta de cliente de prueba.")

    def test_borrado_logico_de_cliente_lo_oculta_de_lista_activa(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post(f"/clientes/{self.cliente.pk}/eliminar/", follow=True)

        self.assertEqual(response.status_code, 200)
        self.cliente.refresh_from_db()
        self.assertFalse(self.cliente.is_active)
        self.assertContains(response, "Cliente enviado a inactivos.")
        self.assertNotContains(response, "Cliente Permisos")

    def test_restaurar_cliente_inactivo_lo_reactiva(self):
        self.client.login(username="permuser", password="12345seguro")
        self.cliente.is_active = False
        self.cliente.save(update_fields=["is_active"])

        response = self.client.post(f"/clientes/{self.cliente.pk}/restaurar/", follow=True)

        self.assertEqual(response.status_code, 200)
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.is_active)
        self.assertContains(response, "Cliente restaurado correctamente.")

    def test_lista_de_inactivos_muestra_clientes_desactivados(self):
        self.client.login(username="permuser", password="12345seguro")
        self.cliente.is_active = False
        self.cliente.save(update_fields=["is_active"])

        response = self.client.get("/clientes/inactivos/")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Clientes inactivos")
        self.assertContains(response, "Cliente Permisos")

    def test_borrado_logico_de_categoria_y_restauracion(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post(f"/categorias/{self.categoria.pk}/eliminar/", follow=True)

        self.assertEqual(response.status_code, 200)
        self.categoria.refresh_from_db()
        self.assertFalse(self.categoria.is_active)
        self.assertContains(response, "Categoría enviada a inactivos.")

        restore_response = self.client.post(f"/categorias/{self.categoria.pk}/restaurar/", follow=True)

        self.assertEqual(restore_response.status_code, 200)
        self.categoria.refresh_from_db()
        self.assertTrue(self.categoria.is_active)
        self.assertContains(restore_response, "Categoría restaurada correctamente.")

    def test_borrado_logico_de_pelicula_y_restauracion(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post(f"/peliculas/{self.pelicula.pk}/eliminar/", follow=True)

        self.assertEqual(response.status_code, 200)
        self.pelicula.refresh_from_db()
        self.assertFalse(self.pelicula.is_active)
        self.assertContains(response, "Película enviada a inactivos.")

        restore_response = self.client.post(f"/peliculas/{self.pelicula.pk}/restaurar/", follow=True)

        self.assertEqual(restore_response.status_code, 200)
        self.pelicula.refresh_from_db()
        self.assertTrue(self.pelicula.is_active)
        self.assertContains(restore_response, "Película restaurada correctamente.")

    def test_formulario_marcar_pagado_preserva_next_en_boton_volver(self):
        self.client.login(username="permuser", password="12345seguro")
        response = self.client.get(
            f"/alquileres/{self.alquiler.pk}/marcar-pagado/",
            {"next": "/alquileres/?pagado=0"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'value="/alquileres/?pagado=0"', html=False)

    def test_marcar_pagado_muestra_breadcrumb_con_next(self):
        self.client.login(username="permuser", password="12345seguro")
        response = self.client.get(
            f"/alquileres/{self.alquiler.pk}/marcar-pagado/",
            {"next": "/alquileres/?pagado=0"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'href="/alquileres/?pagado=0"', html=False)
        self.assertContains(response, "Marcar pagado")

    def test_simular_ventas_muestra_mensaje_success(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="permuser", password="12345seguro")
        Pelicula.objects.create(
            titulo="Disponible para Simular",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("11.00"),
            stock=4,
        )

        response = self.client.post(
            "/ventas/simular/",
            {
                "numero_ventas": 1,
                "desde": (date.today() + timedelta(days=10)).isoformat(),
                "hasta": (date.today() + timedelta(days=10)).isoformat(),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Simulación completada con")
        self.assertContains(response, "Resumen de la simulación")
        self.assertContains(response, "Ventas generadas:")

    def test_supervisor_puede_cerrar_caja_diaria(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post("/ventas/cerrar-caja/", follow=True)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(CierreCajaDiaria.objects.filter(fecha=date.today()).exists())
        self.assertContains(response, "Caja diaria cerrada correctamente.")

    def test_usuario_sin_supervisor_no_puede_cerrar_caja(self):
        self.client.login(username="permuser", password="12345seguro")

        response = self.client.post("/ventas/cerrar-caja/")

        self.assertEqual(response.status_code, 403)

    def test_simular_ventas_bloqueada_si_caja_ya_esta_cerrada(self):
        supervisor_group, _ = Group.objects.get_or_create(name="supervisor")
        self.user.groups.add(supervisor_group)
        self.client.login(username="permuser", password="12345seguro")
        CierreCajaDiaria.objects.create(fecha=date.today(), cerrado_por=self.user)
        Pelicula.objects.create(
            titulo="Cierre Diario",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("11.00"),
            stock=4,
        )

        response = self.client.post(
            "/ventas/simular/",
            {
                "numero_ventas": 1,
                "desde": date.today().isoformat(),
                "hasta": date.today().isoformat(),
            },
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "La caja del día ya está cerrada")


class LoginAuditTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="audituser", password="ClaveSegura123!")
        self.user.perfil_seguridad.debe_cambiar_password = False
        self.user.perfil_seguridad.save(update_fields=["debe_cambiar_password"])

    def test_login_fallido_registra_auditoria(self):
        response = self.client.post(
            "/login/",
            {
                "username": "audituser",
                "password": "clave-incorrecta",
            },
            HTTP_USER_AGENT="AuditTestAgent/1.0",
            REMOTE_ADDR="127.0.0.9",
        )

        self.assertEqual(response.status_code, 200)
        intento = IntentoLoginFallido.objects.get()
        self.assertEqual(intento.username_intentado, "audituser")
        self.assertEqual(str(intento.direccion_ip), "127.0.0.9")
        self.assertEqual(intento.user_agent, "AuditTestAgent/1.0")

    def test_login_exitoso_no_registra_auditoria(self):
        response = self.client.post(
            "/login/",
            {
                "username": "audituser",
                "password": "ClaveSegura123!",
            },
            REMOTE_ADDR="127.0.0.10",
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(IntentoLoginFallido.objects.count(), 0)

    def test_login_aplica_rate_limit_por_sesion(self):
        with patch.object(tienda_views.LoginView, "rate_limit_max_attempts", 2):
            primer_intento = self.client.post(
                "/login/",
                {"username": "audituser", "password": "mal-1"},
            )
            segundo_intento = self.client.post(
                "/login/",
                {"username": "audituser", "password": "mal-2"},
            )
            tercer_intento = self.client.post(
                "/login/",
                {"username": "audituser", "password": "mal-3"},
            )

        self.assertEqual(primer_intento.status_code, 200)
        self.assertEqual(segundo_intento.status_code, 200)
        self.assertEqual(tercer_intento.status_code, 429)
        self.assertContains(tercer_intento, "Demasiados intentos", status_code=429)
        self.assertEqual(IntentoLoginFallido.objects.count(), 2)

    def test_login_exitoso_limpia_rate_limit(self):
        with patch.object(tienda_views.LoginView, "rate_limit_max_attempts", 2):
            self.client.post("/login/", {"username": "audituser", "password": "mal-1"})
            response = self.client.post(
                "/login/",
                {"username": "audituser", "password": "ClaveSegura123!"},
            )
            self.client.logout()
            nuevo_fallo = self.client.post(
                "/login/",
                {"username": "audituser", "password": "mal-2"},
            )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(nuevo_fallo.status_code, 200)


class ConcurrencyTransactionTests(TransactionTestCase):
    """Tests transaccionales para escenarios de concurrencia."""

    reset_sequences = True

    def setUp(self):
        self.categoria = Categoria.objects.create(nombre="Concurrencia")
        self.pelicula = Pelicula.objects.create(
            titulo="Bloqueo Ligero",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("11.00"),
            stock=3,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Concurrente",
            email="concurrente@example.com",
        )
        self.alquiler = Alquiler.objects.create(
            cliente=self.cliente,
            pelicula=self.pelicula,
            fecha_alquiler=date.today(),
            precio=Decimal("11.00"),
            pagado=False,
        )

    def test_marcar_pagado_en_paralelo_mantiene_estado_consistente(self):
        target_date = date.today() + timedelta(days=1)
        errors = []

        def worker():
            try:
                close_old_connections()
                alquiler = Alquiler.objects.get(pk=self.alquiler.pk)
                alquiler.marcar_pagado(fecha_devolucion=target_date)
            except Exception as exc:
                errors.append(exc)
            finally:
                close_old_connections()

        threads = [threading.Thread(target=worker) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()

        self.alquiler.refresh_from_db()
        self.assertTrue(self.alquiler.pagado)
        self.assertEqual(self.alquiler.fecha_devolucion, target_date)

        if connection.vendor == "sqlite":
            self.assertTrue(
                all(isinstance(error, OperationalError) for error in errors),
                f"En SQLite solo se esperan bloqueos de escritura o ningún error, pero se obtuvo: {errors}",
            )
        else:
            self.assertEqual(errors, [], f"Hubo errores en ejecución concurrente: {errors}")


class RateLimitTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="ratelimit", password="ClaveSegura123!")
        self.user.perfil_seguridad.debe_cambiar_password = False
        self.user.perfil_seguridad.save(update_fields=["debe_cambiar_password"])
        self.categoria = Categoria.objects.create(nombre="Rate Limit")
        self.pelicula = Pelicula.objects.create(
            titulo="Proteccion",
            anio=2024,
            categoria=self.categoria,
            precio_alquiler=Decimal("11.50"),
            stock=5,
        )
        self.cliente = Cliente.objects.create(
            nombre="Cliente Rate Limit",
            email="ratelimit@example.com",
        )
        self.client.login(username="ratelimit", password="ClaveSegura123!")

    def test_crear_alquiler_bloquea_exceso_de_post_en_sesion(self):
        datos_invalidos = {
            "cliente": self.cliente.id,
            "pelicula": self.pelicula.id,
            "fecha_alquiler": date.today().isoformat(),
            "fecha_devolucion": (date.today() - timedelta(days=1)).isoformat(),
            "precio": "11.50",
        }

        with patch.object(tienda_views.AlquilerCreateView, "rate_limit_max_attempts", 2):
            primer_intento = self.client.post("/alquileres/nuevo/", datos_invalidos)
            segundo_intento = self.client.post("/alquileres/nuevo/", datos_invalidos)
            tercer_intento = self.client.post("/alquileres/nuevo/", datos_invalidos)

        self.assertEqual(primer_intento.status_code, 200)
        self.assertEqual(segundo_intento.status_code, 200)
        self.assertEqual(tercer_intento.status_code, 429)
        self.assertContains(tercer_intento, "Demasiados intentos", status_code=429)

    def test_crear_alquiler_exitoso_limpia_contador(self):
        datos_invalidos = {
            "cliente": self.cliente.id,
            "pelicula": self.pelicula.id,
            "fecha_alquiler": date.today().isoformat(),
            "fecha_devolucion": (date.today() - timedelta(days=1)).isoformat(),
            "precio": "11.50",
        }
        datos_validos = {
            "cliente": self.cliente.id,
            "pelicula": self.pelicula.id,
            "fecha_alquiler": date.today().isoformat(),
            "fecha_devolucion": (date.today() + timedelta(days=2)).isoformat(),
            "precio": "11.50",
        }

        with patch.object(tienda_views.AlquilerCreateView, "rate_limit_max_attempts", 2):
            self.client.post("/alquileres/nuevo/", datos_invalidos)
            respuesta_ok = self.client.post("/alquileres/nuevo/", datos_validos)
            nuevo_intento = self.client.post("/alquileres/nuevo/", datos_invalidos)

        self.assertEqual(respuesta_ok.status_code, 302)
        self.assertEqual(nuevo_intento.status_code, 200)
