from __future__ import annotations

from decimal import Decimal

from django.core.management.base import BaseCommand

from tienda.models import Categoria, Cliente, Pelicula


CATEGORIAS_BASE = [
    ("Acción", "Películas con ritmo rápido y escenas intensas."),
    ("Comedia", "Películas orientadas al humor y entretenimiento."),
    ("Drama", "Historias centradas en conflictos emocionales."),
    ("Ciencia Ficción", "Relatos futuristas, tecnológicos o espaciales."),
    ("Animación", "Películas animadas para distintos públicos."),
]

NOMBRES_CLIENTES = [
    "Ana Torres",
    "Luis Rojas",
    "Carla Mendoza",
    "Diego Salazar",
    "María Paredes",
    "José Cárdenas",
    "Elena Vargas",
    "Pedro Quispe",
    "Lucía Herrera",
    "Mario Castillo",
]

PELICULAS_BASE = [
    ("Rescate Final", 2021, Decimal("8.50"), 4, 110),
    ("Risas de Barrio", 2020, Decimal("7.00"), 6, 95),
    ("Horizonte Rojo", 2022, Decimal("9.50"), 3, 125),
    ("Código Estelar", 2023, Decimal("10.00"), 5, 118),
    ("Sueños de Papel", 2019, Decimal("6.50"), 4, 102),
    ("Circuito Lunar", 2024, Decimal("11.00"), 2, 130),
    ("Pequeños Héroes", 2021, Decimal("7.50"), 7, 89),
    ("Sombras del Puerto", 2018, Decimal("6.00"), 3, 107),
]


class Command(BaseCommand):
    help = "Carga datos semilla de clientes y películas para desarrollo o demos."

    def add_arguments(self, parser):
        parser.add_argument(
            "--clientes",
            type=int,
            default=5,
            help="Cantidad de clientes a generar (default: 5).",
        )
        parser.add_argument(
            "--peliculas",
            type=int,
            default=5,
            help="Cantidad de películas a generar (default: 5).",
        )

    def handle(self, *args, **options):
        cantidad_clientes = max(0, options["clientes"])
        cantidad_peliculas = max(0, options["peliculas"])

        categorias = []
        for nombre, descripcion in CATEGORIAS_BASE:
            categoria, _ = Categoria.objects.get_or_create(
                nombre=nombre,
                defaults={"descripcion": descripcion},
            )
            categorias.append(categoria)

        clientes_creados = 0
        for index in range(cantidad_clientes):
            nombre_base = NOMBRES_CLIENTES[index % len(NOMBRES_CLIENTES)]
            sufijo = index // len(NOMBRES_CLIENTES)
            nombre = nombre_base if sufijo == 0 else f"{nombre_base} {sufijo + 1}"
            email = f"seed.cliente.{index + 1}@example.com"

            _, created = Cliente.objects.get_or_create(
                email=email,
                defaults={
                    "nombre": nombre,
                    "telefono": f"900000{index + 1:03d}",
                },
            )
            if created:
                clientes_creados += 1

        peliculas_creadas = 0
        for index in range(cantidad_peliculas):
            titulo_base, anio, precio, stock, duracion = PELICULAS_BASE[index % len(PELICULAS_BASE)]
            sufijo = index // len(PELICULAS_BASE)
            titulo = titulo_base if sufijo == 0 else f"{titulo_base} {sufijo + 1}"
            categoria = categorias[index % len(categorias)]

            _, created = Pelicula.objects.get_or_create(
                titulo=titulo,
                anio=anio + sufijo,
                defaults={
                    "categoria": categoria,
                    "precio_alquiler": precio,
                    "stock": stock,
                    "duracion_minutos": duracion,
                },
            )
            if created:
                peliculas_creadas += 1

        self.stdout.write(
            self.style.SUCCESS(
                "Seed completado: "
                f"{clientes_creados} cliente(s) nuevos, "
                f"{peliculas_creadas} película(s) nuevas, "
                f"{len(categorias)} categoría(s) disponibles."
            )
        )
