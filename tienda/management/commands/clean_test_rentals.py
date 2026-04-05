from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Q

from tienda.models import Alquiler


DEFAULT_KEYWORDS = ("test", "prueba", "demo", "fixture", "simulado")


class Command(BaseCommand):
    help = "Limpia alquileres de prueba detectados por palabras clave o por filtro total."

    def add_arguments(self, parser):
        parser.add_argument(
            "--all",
            action="store_true",
            help="Elimina todos los alquileres registrados.",
        )
        parser.add_argument(
            "--keyword",
            action="append",
            dest="keywords",
            help="Palabra clave adicional para buscar alquileres de prueba. Puede repetirse.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Muestra cuántos registros se eliminarían sin borrarlos.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirma automáticamente la eliminación sin pedir validación interactiva.",
        )

    def handle(self, *args, **options):
        queryset = Alquiler.objects.all()

        if not options["all"]:
            keywords = list(DEFAULT_KEYWORDS)
            if options["keywords"]:
                keywords.extend(options["keywords"])

            filters = Q()
            for keyword in keywords:
                term = keyword.strip()
                if not term:
                    continue
                filters |= Q(cliente__nombre__icontains=term)
                filters |= Q(cliente__email__icontains=term)
                filters |= Q(pelicula__titulo__icontains=term)

            queryset = queryset.filter(filters).distinct()

        total = queryset.count()
        if total == 0:
            self.stdout.write(self.style.WARNING("No se encontraron alquileres para eliminar."))
            return

        self.stdout.write(f"Se encontraron {total} alquiler(es) candidatos para eliminar.")

        if options["dry_run"]:
            self.stdout.write("Modo simulación: no se eliminó ningún registro.")
            return

        if not options["yes"]:
            scope = "TODOS los alquileres" if options["all"] else "los alquileres de prueba detectados"
            confirmation = input(
                f"Escribe ELIMINAR para borrar {scope}: "
            ).strip()
            if confirmation != "ELIMINAR":
                raise CommandError("Operación cancelada por el usuario.")

        deleted_count, _ = queryset.delete()
        self.stdout.write(
            self.style.SUCCESS(f"Se eliminaron {deleted_count} registro(s) relacionados con alquileres.")
        )
