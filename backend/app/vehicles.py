"""Registro de vehículos asociados a un cliente.

La fachada coordina la validación, los duplicados, la imagen en disco y la
publicación del evento; los observadores escriben la bitácora sin acoplar el
endpoint, igual que en el módulo de clientes.
"""
from dataclasses import dataclass
from pathlib import Path
import json
import re
import secrets
import sqlite3
import unicodedata

from pydantic import BaseModel, Field, field_validator

MAX_PHOTO_BYTES = 15 * 1024 * 1024
ALLOWED_PHOTO_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
VIN_PATTERN = re.compile(r"^[A-HJ-NPR-Z0-9]{17}$")
PLATE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9-]{3,11}$")
CURRENT_YEAR = 2026
PHOTO_DIR = Path(__file__).resolve().parent.parent / "uploads" / "vehiculos"


def normalize_text(value: str) -> str:
    return " ".join(value.strip().split())


def slugify(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_").lower()


class VehicleCreate(BaseModel):
    client_id: int | None = Field(default=None, gt=0)
    vin: str = Field(min_length=17, max_length=17)
    plate: str = Field(min_length=4, max_length=12)
    serial_number: str = Field(min_length=4, max_length=40)
    brand: str = Field(min_length=2, max_length=60)
    model: str = Field(min_length=1, max_length=60)
    year: int = Field(ge=1900, le=CURRENT_YEAR + 1)
    version: str = Field(min_length=1, max_length=60)
    color: str = Field(min_length=3, max_length=40)
    mileage: int = Field(ge=0, le=2_000_000)

    @field_validator("vin")
    @classmethod
    def valid_vin(cls, value: str) -> str:
        value = normalize_text(value).upper().replace("-", "").replace(" ", "")
        if not VIN_PATTERN.fullmatch(value):
            raise ValueError("El VIN debe tener 17 caracteres y no puede incluir las letras I, O ni Q")
        return value

    @field_validator("plate")
    @classmethod
    def valid_plate(cls, value: str) -> str:
        value = normalize_text(value).upper().replace(" ", "")
        if not PLATE_PATTERN.fullmatch(value):
            raise ValueError("La placa sólo admite letras y números, con guiones opcionales")
        return value

    @field_validator("serial_number")
    @classmethod
    def valid_serial(cls, value: str) -> str:
        return normalize_text(value).upper()

    @field_validator("brand", "model", "version", "color")
    @classmethod
    def valid_text(cls, value: str) -> str:
        value = normalize_text(value)
        if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9 .()\-/]+", value):
            raise ValueError("Sólo se admiten letras, números, espacios y los signos . ( ) - /")
        return value


class VehicleStatusChange(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        value = normalize_text(value).upper()
        if value not in {"ACTIVO", "SUSPENDIDO"}:
            raise ValueError("El estado debe ser ACTIVO o SUSPENDIDO")
        return value

@dataclass(frozen=True)
class VehicleEvent:
    action: str
    vehicle_id: int
    branch_id: int
    client_id: int
    actor_id: int
    actor_name: str
    subject_name: str
    detail: dict
    occurred_at: str


class VehicleObserver:
    def notify(self, connection: sqlite3.Connection, event: VehicleEvent) -> None: ...


class VehicleAuditObserver:
    def notify(self, connection: sqlite3.Connection, event: VehicleEvent) -> None:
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
        values += [event.action, "VEHICLE", event.vehicle_id, event.branch_id, json.dumps(event.detail, ensure_ascii=False)]
        connection.execute(f"INSERT INTO audit_log ({', '.join(fields)}) VALUES ({', '.join('?' * len(fields))})", values)


VEHICLE_COLUMNS = (
    "id", "branch_id", "client_id", "vin", "plate", "serial_number", "brand", "model",
    "year", "version", "color", "mileage", "photo_path", "state", "created_at", "actualizado_at",
)


class VehicleFacade:
    def __init__(self, observers: list[VehicleObserver]):
        self._observers = observers

    def _publish(self, connection: sqlite3.Connection, event: VehicleEvent) -> None:
        for observer in self._observers:
            observer.notify(connection, event)

    def find_duplicates(self, connection: sqlite3.Connection, branch_id: int, vin: str, plate: str, serial: str) -> dict:
        for column, value, label in (("vin", vin, "VIN"), ("plate", plate, "placa"), ("serial_number", serial, "número de serie")):
            row = connection.execute(
                f"SELECT id, brand, model, plate FROM vehicles WHERE branch_id = ? AND {column} = ? AND eliminado_at IS NULL",
                (branch_id, value),
            ).fetchone()
            if row:
                return {"field": column, "message": f"Ya existe un vehículo registrado con ese {label} en la sucursal", "vehicle": dict(row)}
        return {}

    def store_photo(self, upload, plate: str) -> str:
        content_type = (upload.content_type or "").lower()
        if content_type not in ALLOWED_PHOTO_TYPES:
            raise ValueError("La imagen debe estar en formato JPG, PNG o WebP")
        data = upload.file.read()
        if len(data) > MAX_PHOTO_BYTES:
            raise ValueError("La imagen supera el límite de 15 MB")
        if not data:
            raise ValueError("La imagen está vacía")
        PHOTO_DIR.mkdir(parents=True, exist_ok=True)
        filename = f"{slugify(plate)[:40]}_{secrets.token_hex(8)}{ALLOWED_PHOTO_TYPES[content_type]}"
        (PHOTO_DIR / filename).write_bytes(data)
        return f"/uploads/vehiculos/{filename}"

    def create(self, connection: sqlite3.Connection, data: VehicleCreate, actor: dict, photo_path: str | None, occurred_at: str) -> dict:
        branch_id = actor["branch_id"]
        client_name = None
        if data.client_id is not None:
            client = connection.execute(
                "SELECT id, full_name FROM clients WHERE id = ? AND branch_id = ? AND eliminado_at IS NULL",
                (data.client_id, branch_id),
            ).fetchone()
            if not client:
                raise LookupError("El cliente no existe en la sucursal activa")
            client_name = client["full_name"]
        duplicate = self.find_duplicates(connection, branch_id, data.vin, data.plate, data.serial_number)
        if duplicate:
            raise KeyError(duplicate)
        active_id = connection.execute("SELECT id FROM estados WHERE nombre = 'ACTIVO'").fetchone()[0]
        cursor = connection.execute(
            """INSERT INTO vehicles (branch_id, client_id, vin, plate, serial_number, brand, model, year, version,
                                     color, mileage, photo_path, state, created_at, actualizado_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (branch_id, data.client_id, data.vin, data.plate, data.serial_number, data.brand, data.model,
             data.year, data.version, data.color, data.mileage, photo_path, active_id, occurred_at, occurred_at),
        )
        vehicle_id = cursor.lastrowid
        if photo_path:
            try:
                connection.execute("INSERT INTO vehicle_photos (vehicle_id, photo_path, sort_order, created_at) VALUES (?, ?, 0, ?)", (vehicle_id, photo_path, occurred_at))
            except Exception:
                pass
        row = connection.execute(
            f"""SELECT v.id, v.branch_id, v.client_id, v.vin, v.plate, v.serial_number, v.brand, v.model, v.year,
                       v.version, v.color, v.mileage, v.photo_path, e.nombre AS state, v.created_at, v.actualizado_at,
                       c.full_name AS client_name
                FROM vehicles v
                JOIN estados e ON e.id = v.state
                LEFT JOIN clients c ON c.id = v.client_id
                WHERE v.id = ?""",
            (vehicle_id,),
        ).fetchone()
        created = dict(row)
        try:
            photos = connection.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (vehicle_id,)).fetchall()
            created["photos"] = [p["photo_path"] for p in photos] if photos else ([created["photo_path"]] if created.get("photo_path") else [])
        except Exception:
            created["photos"] = [created["photo_path"]] if created.get("photo_path") else []
        self._publish(connection, VehicleEvent(
            "CREATE", vehicle_id, branch_id, data.client_id, actor["id"], actor["full_name"],
            f"{data.brand} {data.model} {data.plate}",
            {"vin": data.vin, "plate": data.plate, "client": client_name, "client_id": data.client_id, "photo": bool(photo_path)},
            occurred_at,
        ))
        return created

    def affiliate(self, connection: sqlite3.Connection, client_id: int, vehicle_id: int, actor: dict, branch_id: int, occurred_at: str) -> dict:
        client = connection.execute(
            "SELECT full_name FROM clients WHERE id = ? AND branch_id = ? AND eliminado_at IS NULL", (client_id, branch_id)
        ).fetchone()
        if not client:
            raise LookupError("El cliente no existe en la sucursal activa")
        vehicle = connection.execute(
            """SELECT v.plate, v.brand, v.model, e.nombre AS state
               FROM vehicles v JOIN estados e ON e.id = v.state
               WHERE v.id = ? AND v.branch_id = ? AND v.eliminado_at IS NULL""",
            (vehicle_id, branch_id),
        ).fetchone()
        if not vehicle:
            raise LookupError("El vehículo no existe en la sucursal activa")
        if vehicle["state"] != "ACTIVO":
            raise ValueError("No se puede afiliar un vehículo suspendido. Actívelo antes de afiliarlo a un cliente")
        connection.execute("UPDATE vehicles SET client_id = ?, actualizado_at = ? WHERE id = ?", (client_id, occurred_at, vehicle_id))
        self._publish(connection, VehicleEvent(
            "AFFILIATE", vehicle_id, branch_id, client_id, actor["id"], actor["full_name"],
            f"{vehicle['brand']} {vehicle['model']} {vehicle['plate']}",
            {"client": client["full_name"], "client_id": client_id},
            occurred_at,
        ))
        total = connection.execute("SELECT COUNT(*) FROM vehicles WHERE client_id = ? AND eliminado_at IS NULL", (client_id,)).fetchone()[0]
        return {"vehicle_id": vehicle_id, "client_id": client_id, "client_name": client["full_name"], "vehicles_count": total}

    def detach(self, connection: sqlite3.Connection, client_id: int, vehicle_id: int, actor: dict, branch_id: int, occurred_at: str) -> dict:
        vehicle = connection.execute(
            "SELECT plate, brand, model FROM vehicles WHERE id = ? AND client_id = ? AND branch_id = ? AND eliminado_at IS NULL",
            (vehicle_id, client_id, branch_id),
        ).fetchone()
        if not vehicle:
            raise LookupError("Ese vehículo no está afiliado a este cliente")
        connection.execute("UPDATE vehicles SET client_id = NULL, actualizado_at = ? WHERE id = ?", (occurred_at, vehicle_id))
        self._publish(connection, VehicleEvent(
            "DETACH", vehicle_id, branch_id, None, actor["id"], actor["full_name"],
            f"{vehicle['brand']} {vehicle['model']} {vehicle['plate']}",
            {"previous_client_id": client_id},
            occurred_at,
        ))
        total = connection.execute("SELECT COUNT(*) FROM vehicles WHERE client_id = ? AND eliminado_at IS NULL", (client_id,)).fetchone()[0]
        return {"vehicle_id": vehicle_id, "vehicles_count": total}

    def change_status(self, connection: sqlite3.Connection, vehicle_id: int, status: str, actor: dict, branch_id: int, occurred_at: str) -> dict:
        vehicle = connection.execute(
            """SELECT v.id, v.client_id, v.plate, v.brand, v.model, e.nombre AS state
               FROM vehicles v JOIN estados e ON e.id = v.state
               WHERE v.id = ? AND v.branch_id = ? AND v.eliminado_at IS NULL""",
            (vehicle_id, branch_id),
        ).fetchone()
        if not vehicle:
            raise LookupError("El vehículo no existe en la sucursal activa")
        if status == "SUSPENDIDO" and vehicle["client_id"] is not None:
            raise ValueError("No se puede suspender un vehículo afiliado. Quite primero la afiliación con el cliente")
        estado = connection.execute("SELECT id FROM estados WHERE nombre = ?", (status,)).fetchone()
        if not estado:
            raise ValueError(f"El estado {status} no está en el catálogo")
        connection.execute("UPDATE vehicles SET state = ?, actualizado_at = ? WHERE id = ?", (estado[0], occurred_at, vehicle_id))
        self._publish(connection, VehicleEvent(
            "STATUS_CHANGE", vehicle_id, branch_id, vehicle["client_id"], actor["id"], actor["full_name"],
            f"{vehicle['brand']} {vehicle['model']} {vehicle['plate']}",
            {"from": vehicle["state"], "to": status},
            occurred_at,
        ))
        return {"id": vehicle_id, "status": status}

    def client_vehicles(self, connection: sqlite3.Connection, client_id: int, branch_id: int) -> list[dict]:
        rows = connection.execute(
            """SELECT v.id, v.branch_id, v.client_id, v.vin, v.plate, v.serial_number, v.brand, v.model, v.year, v.version, v.color, v.mileage,
                      v.photo_path, e.nombre AS state, v.created_at, v.actualizado_at
               FROM vehicles v JOIN estados e ON e.id = v.state
               WHERE v.client_id = ? AND v.branch_id = ? AND v.eliminado_at IS NULL
               ORDER BY v.id DESC""",
            (client_id, branch_id),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                photos = connection.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (item["id"],)).fetchall()
                item["photos"] = [p["photo_path"] for p in photos] if photos else ([item["photo_path"]] if item.get("photo_path") else [])
            except Exception:
                item["photos"] = [item["photo_path"]] if item.get("photo_path") else []
            result.append(item)
        return result

    def available_vehicles(self, connection: sqlite3.Connection, branch_id: int, search: str | None = None) -> list[dict]:
        clauses = ["v.branch_id = ?", "v.eliminado_at IS NULL", "v.client_id IS NULL", "e.nombre = 'ACTIVO'"]
        params: list = [branch_id]
        if search and search.strip():
            term = f"%{search.strip()}%"
            clauses.append("(v.plate LIKE ? OR v.vin LIKE ? OR v.brand LIKE ? OR v.model LIKE ?)")
            params += [term] * 4
        rows = connection.execute(
            f"""SELECT v.id, v.vin, v.plate, v.brand, v.model, v.year, v.version, v.color, v.photo_path, e.nombre AS state
                FROM vehicles v
                JOIN estados e ON e.id = v.state
                WHERE {' AND '.join(clauses)}
                ORDER BY v.id DESC""",
            params,
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                photos = connection.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (item["id"],)).fetchall()
                item["photos"] = [p["photo_path"] for p in photos] if photos else ([item["photo_path"]] if item.get("photo_path") else [])
            except Exception:
                item["photos"] = [item["photo_path"]] if item.get("photo_path") else []
            result.append(item)
        return result

    def list_vehicles(self, connection: sqlite3.Connection, branch_id: int, client_id: int | None = None, search: str | None = None) -> list[dict]:
        clauses = ["v.branch_id = ?", "v.eliminado_at IS NULL"]
        params: list = [branch_id]
        if client_id:
            clauses.append("v.client_id = ?")
            params.append(client_id)
        if search and search.strip():
            term = f"%{search.strip()}%"
            clauses.append("(v.plate LIKE ? OR v.vin LIKE ? OR v.brand LIKE ? OR v.model LIKE ? OR c.full_name LIKE ?)")
            params += [term] * 5
        rows = connection.execute(
            f"""SELECT v.id, v.branch_id, v.client_id, v.vin, v.plate, v.serial_number, v.brand, v.model, v.year,
                       v.version, v.color, v.mileage, v.photo_path, e.nombre AS state, v.created_at, v.actualizado_at,
                       c.full_name AS client_name
                FROM vehicles v
                JOIN estados e ON e.id = v.state
                LEFT JOIN clients c ON c.id = v.client_id
                WHERE {' AND '.join(clauses)}
                ORDER BY v.id DESC""",
            params,
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            try:
                photos = connection.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (item["id"],)).fetchall()
                item["photos"] = [p["photo_path"] for p in photos] if photos else ([item["photo_path"]] if item.get("photo_path") else [])
            except Exception:
                item["photos"] = [item["photo_path"]] if item.get("photo_path") else []
            result.append(item)
        return result

    def update(self, connection: sqlite3.Connection, vehicle_id: int, data: VehicleCreate, actor: dict, photo_path: str | None, occurred_at: str) -> dict:
        branch_id = actor["branch_id"]
        vehicle = connection.execute("SELECT id, branch_id, vin FROM vehicles WHERE id = ? AND branch_id = ? AND eliminado_at IS NULL", (vehicle_id, branch_id)).fetchone()
        if not vehicle:
            raise LookupError("El vehículo no existe en la sucursal activa")
        if data.vin != vehicle["vin"]:
            raise ValueError("El VIN no puede modificarse después de registrar el vehículo")

        duplicate = self.find_duplicates(connection, branch_id, data.vin, data.plate, data.serial_number)
        if duplicate:
            # verificar que no sea el mismo registro
            dup_row = connection.execute(f"SELECT id FROM vehicles WHERE branch_id = ? AND {duplicate['field']} = ?", (branch_id, getattr(data, duplicate['field']) if duplicate['field'] != 'número de serie' else data.serial_number)).fetchone()
            # mejor verificar por id
            check = connection.execute("SELECT id FROM vehicles WHERE branch_id = ? AND (vin=? OR plate=? OR serial_number=?) AND id != ?", (branch_id, data.vin, data.plate, data.serial_number, vehicle_id)).fetchone()
            if check:
                raise KeyError(duplicate)

        if photo_path:
            connection.execute(
                """UPDATE vehicles SET plate=?, serial_number=?, brand=?, model=?, year=?, version=?, color=?, mileage=?, photo_path=?, actualizado_at=?
                   WHERE id=?""",
                (data.plate, data.serial_number, data.brand, data.model, data.year,
                 data.version, data.color, data.mileage, photo_path, occurred_at, vehicle_id),
            )
            try:
                connection.execute("INSERT INTO vehicle_photos (vehicle_id, photo_path, sort_order, created_at) VALUES (?, ?, COALESCE((SELECT MAX(sort_order)+1 FROM vehicle_photos WHERE vehicle_id=?),0), ?)", (vehicle_id, photo_path, vehicle_id, occurred_at))
            except Exception:
                pass
        else:
            connection.execute(
                """UPDATE vehicles SET plate=?, serial_number=?, brand=?, model=?, year=?, version=?, color=?, mileage=?, actualizado_at=?
                   WHERE id=?""",
                (data.plate, data.serial_number, data.brand, data.model, data.year,
                 data.version, data.color, data.mileage, occurred_at, vehicle_id),
            )

        row = connection.execute(
            """SELECT v.id, v.branch_id, v.client_id, v.vin, v.plate, v.serial_number, v.brand, v.model, v.year,
                      v.version, v.color, v.mileage, v.photo_path, e.nombre AS state, v.created_at, v.actualizado_at,
                      c.full_name AS client_name
               FROM vehicles v
               JOIN estados e ON e.id = v.state
               LEFT JOIN clients c ON c.id = v.client_id
               WHERE v.id = ?""",
            (vehicle_id,),
        ).fetchone()
        updated = dict(row)
        try:
            photos = connection.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (vehicle_id,)).fetchall()
            updated["photos"] = [p["photo_path"] for p in photos] if photos else ([updated["photo_path"]] if updated.get("photo_path") else [])
        except Exception:
            updated["photos"] = [updated["photo_path"]] if updated.get("photo_path") else []
        self._publish(connection, VehicleEvent(
            "UPDATE", vehicle_id, branch_id, updated.get("client_id"), actor["id"], actor["full_name"],
            f"{data.brand} {data.model} {data.plate}",
            {"vin": data.vin, "plate": data.plate},
            occurred_at,
        ))
        return updated
