"""Alta de taller mecánico.

El taller ES la sucursal: se amplía la tabla `branches` en lugar de crear una
paralela, de modo que las claves foráneas de usuarios y clientes siguen siendo
válidas. La fachada coordina validación, duplicados, la imagen en disco y la
publicación del evento de auditoría.
"""
from dataclasses import dataclass
from pathlib import Path
import re
import sqlite3
import unicodedata

from pydantic import BaseModel, EmailStr, Field, field_validator

MAX_PHOTO_BYTES = 15 * 1024 * 1024
ALLOWED_PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
RFC_PATTERN = re.compile(r"^[A-ZÑ&]{3,4}\d{6}[A-Z0-9]{3}$")
PHOTO_DIR = Path(__file__).resolve().parent.parent / "uploads" / "talleres"


def normalize_text(value: str) -> str:
    return " ".join(value.strip().split())


def slugify(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_").lower()


class WorkshopCreate(BaseModel):
    name: str = Field(min_length=3, max_length=160)
    rfc: str = Field(min_length=12, max_length=13)
    email: EmailStr
    street: str = Field(min_length=3, max_length=160)
    exterior_number: str = Field(min_length=1, max_length=20)
    postal_code: str = Field(min_length=5, max_length=5)
    localidad: str = Field(min_length=3, max_length=160)
    entidad: str = Field(min_length=3, max_length=80)
    entidad_code: str = Field(min_length=2, max_length=2)
    municipio: str = Field(min_length=3, max_length=80)

    @field_validator("rfc")
    @classmethod
    def valid_rfc(cls, value: str) -> str:
        value = normalize_text(value).upper().replace(" ", "").replace("-", "")
        if not re.fullmatch(r"[A-ZÑ&0-9]{12,13}", value):
            raise ValueError("El RFC debe tener 12 o 13 caracteres alfanuméricos")
        if not RFC_PATTERN.fullmatch(value):
            raise ValueError("El RFC no cumple el formato: 3 o 4 letras, 6 del año, 3 homoclave")
        return value

    @field_validator("postal_code")
    @classmethod
    def valid_postal(cls, value: str) -> str:
        value = normalize_text(value).replace(" ", "")
        if not value.isdigit():
            raise ValueError("El código postal debe tener 5 dígitos")
        return value

    @field_validator("name", "street", "localidad", "entidad", "municipio")
    @classmethod
    def valid_text(cls, value: str) -> str:
        return normalize_text(value)

    @field_validator("entidad_code")
    @classmethod
    def valid_entity_code(cls, value: str) -> str:
        value = normalize_text(value)
        if not re.fullmatch(r"(0[1-9]|[12][0-9]|3[0-2])", value):
            raise ValueError("La clave de entidad debe ir de 01 a 32")
        return value


@dataclass(frozen=True)
class WorkshopEvent:
    action: str
    branch_id: int
    actor_id: int | None
    actor_name: str | None
    subject_name: str
    detail: dict
    occurred_at: str


class WorkshopObserver:
    def notify(self, connection: sqlite3.Connection, event: WorkshopEvent) -> None: ...


class WorkshopAuditObserver:
    def notify(self, connection: sqlite3.Connection, event: WorkshopEvent) -> None:
        import json

        columns = {row[1] for row in connection.execute("PRAGMA table_info(audit_log)")}
        fields = ["at", "actor_id"]
        values = [event.occurred_at, event.actor_id]
        if "actor_name" in columns:
            fields.append("actor_name")
            values.append(event.actor_name)
        if "subject_name" in columns:
            fields.append("subject_name")
            values.append(event.subject_name)
        fields += ["action", "entity", "entity_id", "branch_id", "detail"]
        values += [event.action, "WORKSHOP", event.branch_id, event.branch_id, json.dumps(event.detail, ensure_ascii=False)]
        connection.execute(f"INSERT INTO audit_log ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})", values)


WORKSHOP_COLUMNS = ("id", "name", "rfc", "email", "street", "exterior_number", "postal_code", "localidad", "entidad", "entidad_code", "municipio", "photo_path", "created_at")


class WorkshopFacade:
    def __init__(self, observers: list[WorkshopObserver]):
        self._observers = observers

    def _publish(self, connection: sqlite3.Connection, action: str, branch_id: int, actor: dict | None, subject: str, detail: dict, occurred_at: str) -> None:
        event = WorkshopEvent(action, branch_id, (actor or {}).get("id"), (actor or {}).get("full_name"), subject, detail, occurred_at)
        for observer in self._observers:
            observer.notify(connection, event)

    def find_duplicates(self, connection: sqlite3.Connection, rfc: str, name: str) -> dict:
        by_rfc = connection.execute("SELECT id, name FROM branches WHERE rfc = ?", (rfc,)).fetchone()
        if by_rfc:
            return {"field": "rfc", "message": f"Ya existe un taller con el RFC {rfc}", "branch": dict(by_rfc)}
        by_name = connection.execute("SELECT id, name FROM branches WHERE name = ?", (name,)).fetchone()
        if by_name:
            return {"field": "name", "message": f"Ya existe un taller con el nombre {name}", "branch": dict(by_name)}
        return {}

    def store_photo(self, upload, workshop_name: str) -> str:
        content_type = (upload.content_type or "").lower()
        if content_type not in ALLOWED_PHOTO_TYPES:
            raise ValueError("La imagen debe estar en formato JPG, PNG o WebP")
        data = upload.file.read()
        if len(data) > MAX_PHOTO_BYTES:
            raise ValueError("La imagen supera el límite de 15 MB")
        if not data:
            raise ValueError("La imagen está vacía")
        PHOTO_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{slugify(workshop_name)[:60]}{ALLOWED_PHOTO_TYPES[content_type]}"
        target = PHOTO_DIR / filename
        target.write_bytes(data)
        return f"/uploads/talleres/{filename}"

    def create(self, connection: sqlite3.Connection, data: WorkshopCreate, actor: dict, photo_path: str | None, occurred_at: str) -> dict:
        duplicate = self.find_duplicates(connection, data.rfc, data.name)
        if duplicate:
            raise KeyError(duplicate)
        cursor = connection.execute(
            """INSERT INTO branches (name, rfc, email, street, exterior_number, postal_code, localidad, entidad, entidad_code, municipio, photo_path, created_at, active)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)""",
            (data.name, data.rfc, str(data.email).lower(), data.street, data.exterior_number, data.postal_code, data.localidad, data.entidad, data.entidad_code, data.municipio, photo_path, occurred_at),
        )
        branch_id = cursor.lastrowid
        row = connection.execute(f"SELECT {', '.join(WORKSHOP_COLUMNS)}, active FROM branches WHERE id = ?", (branch_id,)).fetchone()
        created = dict(row)
        self._publish(connection, "CREATE", branch_id, actor, data.name, {"rfc": data.rfc, "postal_code": data.postal_code, "photo": bool(photo_path)}, occurred_at)
        return created

    def list_all(self, connection: sqlite3.Connection) -> list[dict]:
        rows = connection.execute(f"SELECT {', '.join(WORKSHOP_COLUMNS)}, active FROM branches ORDER BY name").fetchall()
        return [dict(row) for row in rows]

    def update(self, connection: sqlite3.Connection, branch_id: int, data: WorkshopCreate, actor: dict, photo_path: str | None, occurred_at: str) -> dict:
        exists = connection.execute("SELECT id, name FROM branches WHERE id = ?", (branch_id,)).fetchone()
        if not exists:
            raise LookupError("El taller no existe")
        # Verificar duplicados excluyendo este mismo registro
        dup_rfc = connection.execute("SELECT id FROM branches WHERE rfc = ? AND id != ?", (data.rfc, branch_id)).fetchone()
        if dup_rfc:
            raise KeyError({"field": "rfc", "message": f"Ya existe un taller con el RFC {data.rfc}"})
        dup_name = connection.execute("SELECT id FROM branches WHERE name = ? AND id != ?", (data.name, branch_id)).fetchone()
        if dup_name:
            raise KeyError({"field": "name", "message": f"Ya existe un taller con el nombre {data.name}"})

        if photo_path:
            connection.execute(
                """UPDATE branches SET name=?, rfc=?, email=?, street=?, exterior_number=?, postal_code=?,
                                      localidad=?, entidad=?, entidad_code=?, municipio=?, photo_path=?
                                   WHERE id=?""",
                (data.name, data.rfc, str(data.email).lower(), data.street, data.exterior_number,
                 data.postal_code, data.localidad, data.entidad, data.entidad_code, data.municipio,
                 photo_path, branch_id),
            )
        else:
            connection.execute(
                """UPDATE branches SET name=?, rfc=?, email=?, street=?, exterior_number=?, postal_code=?,
                                      localidad=?, entidad=?, entidad_code=?, municipio=?
                                   WHERE id=?""",
                (data.name, data.rfc, str(data.email).lower(), data.street, data.exterior_number,
                 data.postal_code, data.localidad, data.entidad, data.entidad_code, data.municipio,
                 branch_id),
            )
        row = connection.execute(f"SELECT {', '.join(WORKSHOP_COLUMNS)}, active FROM branches WHERE id = ?", (branch_id,)).fetchone()
        updated = dict(row)
        self._publish(connection, "UPDATE", branch_id, actor, data.name, {"rfc": data.rfc, "postal_code": data.postal_code, "photo": bool(photo_path)}, occurred_at)
        return updated