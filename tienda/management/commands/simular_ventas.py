from django.core.management.base import BaseCommand
from django.utils import timezone
from tienda.models import Cliente, Pelicula, Alquiler
import random
from datetime import timedelta


class Command(BaseCommand):
    help = 'Simula ventas aleatorias con datos de prueba'

    def add_arguments(self, parser):
        parser.add_argument('--cantidad', type=int, default=10, help='Número de ventas a simular')

    def handle(self, *args, **options):
        cantidad = options['cantidad']

        # Verificar que existan clientes y películas
        if not Cliente.objects.exists():
            self.stdout.write(self.style.ERROR('No hay clientes en la base de datos. Crea algunos primero.'))
            return

        if not Pelicula.objects.exists():
            self.stdout.write(self.style.ERROR('No hay películas en la base de datos. Crea algunas primero.'))
            return

        clientes = list(Cliente.objects.all())
        peliculas = list(Pelicula.objects.filter(stock__gt=0))  # Solo películas con stock disponible

        if not peliculas:
            self.stdout.write(self.style.ERROR('No hay películas con stock disponible.'))
            return

        ventas_creadas = 0

        for _ in range(cantidad):
            cliente = random.choice(clientes)
            pelicula = random.choice(peliculas)

            # Verificar stock antes de crear alquiler
            if pelicula.stock <= 0:
                continue

            # Generar fechas aleatorias (últimos 30 días)
            dias_atras = random.randint(0, 30)
            fecha_alquiler = timezone.now() - timedelta(days=dias_atras)
            fecha_devolucion = fecha_alquiler + timedelta(days=random.randint(1, 7))

            # Crear alquiler
            alquiler = Alquiler.objects.create(
                cliente=cliente,
                pelicula=pelicula,
                fecha_alquiler=fecha_alquiler,
                fecha_devolucion=fecha_devolucion,
                precio=pelicula.precio_alquiler,
                pagado=True  # Marcar como pagado (venta)
            )

            # Reducir stock
            pelicula.stock -= 1
            pelicula.save()

            ventas_creadas += 1
            self.stdout.write(f'Venta simulada: {cliente.nombre} alquiló "{pelicula.titulo}" por S/ {alquiler.precio}')

        self.stdout.write(self.style.SUCCESS(f'Se simularon {ventas_creadas} ventas aleatorias.'))