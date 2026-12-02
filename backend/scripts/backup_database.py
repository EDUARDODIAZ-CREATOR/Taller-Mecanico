"""Respaldo consistente de la base SQLite del taller.

Uso (desde backend/):
    .\.venv\Scripts\python.exe scripts\backup_database.py
    .\.venv\Scripts\python.exe scripts\backup_database.py --output D:\respaldos
"""
from __future__ import annotations

import argparse
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DB = BASE_DIR / "taller.db"
DEFAULT_OUTPUT = BASE_DIR / "backups"


def backup_database(source: Path, output: Path) -> Path:
    if not source.is_file():
        raise FileNotFoundError(f"No existe la base de datos: {source}")
    output.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    target = output / f"taller-{stamp}.db"
    with sqlite3.connect(source) as origin, sqlite3.connect(target) as destination:
        origin.backup(destination)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera un respaldo consistente de taller.db")
    parser.add_argument("--database", type=Path, default=DEFAULT_DB, help="Ruta de la base de datos")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Carpeta de respaldos")
    args = parser.parse_args()
    target = backup_database(args.database, args.output)
    print(f"Respaldo creado: {target}")


if __name__ == "__main__":
    main()
