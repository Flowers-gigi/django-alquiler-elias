from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Restaura un backup SQLite con confirmación previa."

    def add_arguments(self, parser):
        parser.add_argument(
            "backup_path",
            help="Ruta del archivo backup SQLite que se desea restaurar.",
        )
        parser.add_argument(
            "--yes",
            action="store_true",
            help="Confirma automáticamente la restauración sin pedir validación interactiva.",
        )

    def handle(self, *args, **options):
        database_path = Path(settings.DATABASES["default"]["NAME"]).resolve()
        backup_path = Path(options["backup_path"]).expanduser().resolve()

        if not backup_path.exists():
            raise CommandError(f"El backup indicado no existe: {backup_path}")

        if backup_path.is_dir():
            raise CommandError("Debes indicar un archivo de backup, no una carpeta.")

        if database_path == backup_path:
            raise CommandError("El archivo de backup no puede ser el mismo archivo activo de la base de datos.")

        if not options["yes"]:
            self.stdout.write(
                "Vas a restaurar la base de datos activa con este archivo:\n"
                f"- origen: {backup_path}\n"
                f"- destino: {database_path}"
            )
            confirmation = input("Escribe RESTAURAR para continuar: ").strip()
            if confirmation != "RESTAURAR":
                raise CommandError("Operación cancelada por el usuario.")

        database_path.parent.mkdir(parents=True, exist_ok=True)

        if database_path.exists():
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safety_copy = database_path.with_name(f"{database_path.stem}.pre_restore_{timestamp}{database_path.suffix}")
            shutil.copy2(database_path, safety_copy)
            self.stdout.write(
                self.style.WARNING(f"Copia de seguridad previa creada: {safety_copy}")
            )

        shutil.copy2(backup_path, database_path)
        self.stdout.write(
            self.style.SUCCESS(f"Backup restaurado correctamente en: {database_path}")
        )
