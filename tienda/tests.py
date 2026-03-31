from django.test import TestCase
from django.contrib.auth.models import User
from .models import Categoria, Pelicula, Cliente, Alquiler
from .forms import AlquilerCreateForm, PeliculaForm, ClienteForm
from datetime import date, timedelta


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

    def test_cliente_creation(self):
        """Test creación de cliente."""
        cliente = Cliente.objects.get(pk=1)
        self.assertEqual(cliente.nombre, "Juan Pérez")
        self.assertEqual(cliente.email, "juan@example.com")

    def test_alquiler_creation(self):
        """Test creación de alquiler con relaciones."""
        alquiler = Alquiler.objects.get(pk=1)
        self.assertEqual(alquiler.cliente.nombre, "Juan Pérez")
        self.assertEqual(alquiler.pelicula.titulo, "Matrix")
        self.assertTrue(alquiler.pagado)
        self.assertEqual(alquiler.precio, 5.00)

    def test_alquiler_pendiente(self):
        """Test alquiler pendiente."""
        alquiler = Alquiler.objects.get(pk=2)
        self.assertFalse(alquiler.pagado)

    def test_pelicula_str_method(self):
        """Test método __str__ de Pelicula."""
        pelicula = Pelicula.objects.get(pk=1)
        self.assertEqual(str(pelicula), "Matrix (1999)")

    def test_cliente_str_method(self):
        """Test método __str__ de Cliente."""
        cliente = Cliente.objects.get(pk=1)
        self.assertEqual(str(cliente), "Juan Pérez")

    def test_alquiler_str_method(self):
        """Test método __str__ de Alquiler."""
        alquiler = Alquiler.objects.get(pk=1)
        expected = "Alquiler: Matrix (1999) - Juan Pérez"
        self.assertEqual(str(alquiler), expected)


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

    def test_cliente_list_view(self):
        """Test vista lista de clientes."""
        response = self.client.get('/clientes/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Juan Pérez')
        self.assertContains(response, 'María García')

    def test_alquiler_list_view(self):
        """Test vista lista de alquileres."""
        response = self.client.get('/alquileres/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Matrix')  # Película alquilada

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
        form_data = {
            'cliente': self.cliente.id,
            'pelicula': self.pelicula.id,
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
            'categoria': self.categoria.id,
            'precio_alquiler': 15.00,
            'stock': 10
        }
        form = PeliculaForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('anio', form.errors)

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

    def test_cliente_form_valid(self):
        """Test caso válido para ClienteForm."""
        form_data = {
            'nombre': 'María García',
            'email': 'maria@example.com'
        }
        form = ClienteForm(data=form_data)
        self.assertTrue(form.is_valid(), f"Errores: {form.errors}")

    def test_cliente_form_invalid_email_duplicado(self):
        """Test caso inválido: email duplicado."""
        form_data = {
            'nombre': 'Otro Cliente',
            'email': 'juan@example.com'  # Ya existe
        }
        form = ClienteForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)
