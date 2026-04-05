from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Crea un backup de la base SQLite con timestamp."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output-dir",
            default="backups",
            help="Carpeta donde se guardará el backup (default: backups).",
        )
        parser.add_argument(
            "--prefix",
            default="db_backup",
            help="Prefijo del archivo de backup (default: db_backup).",
        )

    def handle(self, *args, **options):
        database_path = Path(settings.DATABASES["default"]["NAME"]).resolve()
        if not database_path.exists():
            raise CommandError(f"No existe la base de datos activa: {database_path}")

        output_dir = Path(options["output_dir"]).expanduser().resolve()
        output_dir.mkdir(parents=True, exist_ok=True)

        prefix = options["prefix"].strip() or "db_backup"
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = output_dir / f"{prefix}_{timestamp}{database_path.suffix}"

        shutil.copy2(database_path, backup_path)
        self.stdout.write(
            self.style.SUCCESS(f"Backup creado correctamente: {backup_path}")
        )
