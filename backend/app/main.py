import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import threading
import time
import unicodedata
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, EmailStr, Field, ValidationError, field_validator
from app.client_registration import AuditLogObserver, ClientRegistrationFacade, ClientRegistrationInput, ClientStatusChange, ClientUpdate
from app import accounts, vehicles, workshops
from app.accounts import AccountsFacade, normalize_role_name
from app.vehicles import VehicleCreate, VehicleFacade, VehicleStatusChange
from app.workshops import WorkshopCreate, WorkshopFacade

workshop_facade = WorkshopFacade([workshops.WorkshopAuditObserver()])
client_facade = ClientRegistrationFacade([AuditLogObserver()])
vehicle_facade = VehicleFacade([vehicles.VehicleAuditObserver()])

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "taller.db"
DEFAULT_JWT_SECRET = "cambiar-esta-clave-en-produccion"
JWT_SECRET_FILE = BASE_DIR / ".jwt_secret"
ENVIRONMENT = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "development")).strip().lower()
IS_RENDER = bool(os.getenv("RENDER") or os.getenv("RENDER_SERVICE_ID"))
IS_PRODUCTION = ENVIRONMENT in {"production", "prod"} or IS_RENDER


def _resolve_jwt_secret() -> str:
    """Devuelve el secreto de firma, generando uno local si falta en producción.

    TEMPORAL: permite arrancar en Render sin configurar TALLER_JWT_SECRET.
    En cuanto se defina un secreto válido por entorno, éste tiene prioridad.
    El archivo .jwt_secret está ignorado por git; en un disco efímero se
    regenera en cada despliegue y los tokens previos dejan de ser válidos.
    """
    configured = (os.getenv("TALLER_JWT_SECRET") or "").strip()
    if configured and configured != DEFAULT_JWT_SECRET and len(configured) >= 32:
        return configured
    if not IS_PRODUCTION:
        return configured or DEFAULT_JWT_SECRET
    for _ in range(3):
        try:
            saved = JWT_SECRET_FILE.read_text(encoding="utf-8").strip()
            if len(saved) >= 32:
                return saved
            JWT_SECRET_FILE.unlink(missing_ok=True)
        except FileNotFoundError:
            pass
        except OSError:
            break
        generated = secrets.token_urlsafe(48)
        try:
            descriptor = os.open(JWT_SECRET_FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            continue
        except OSError:
            break
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(generated)
        print("WARNING: TALLER_JWT_SECRET no configurado; se generó uno temporal en .jwt_secret", flush=True)
        return generated
    print("WARNING: no se pudo persistir .jwt_secret; se usará un secreto temporal en memoria", flush=True)
    return secrets.token_urlsafe(48)


JWT_SECRET = _resolve_jwt_secret()
TOKEN_MINUTES = 60
# La documentación se conserva disponible, pero por defecto sólo en desarrollo.
DOCS_ENABLED = os.getenv("DOCS_ENABLED", "1" if not IS_PRODUCTION else "0").strip() == "1"
SEED_ROLES = ("ADMINISTRADOR", "RECEPCIONISTA", "TECNICO_CONSULTOR", "CLIENTE", "SISTEMA")
UPLOAD_ROOT = (BASE_DIR / "uploads").resolve()


@contextmanager
def db():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        yield con
        con.commit()
    finally:
        con.close()


def now() -> str:
    return datetime.now(UTC).isoformat()


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"pbkdf2_sha256$310000${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, rounds, salt, saved = stored.split("$")
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.b64decode(salt), int(rounds))
        return hmac.compare_digest(digest, base64.b64decode(saved))
    except (ValueError, TypeError):
        return False


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64(data: str) -> bytes:
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4))


def create_token(user_id: int, branch_id: int, role: str) -> str:
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = b64(json.dumps({"sub": str(user_id), "branch_id": branch_id, "role": role, "exp": int((datetime.now(UTC) + timedelta(minutes=TOKEN_MINUTES)).timestamp())}, separators=(",", ":")).encode())
    signature = b64(hmac.new(JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
    return f"{header}.{payload}.{signature}"


def read_token(token: str) -> dict:
    try:
        header, payload, signature = token.split(".")
        expected = b64(hmac.new(JWT_SECRET.encode(), f"{header}.{payload}".encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise ValueError
        claims = json.loads(unb64(payload))
        if claims["exp"] < int(datetime.now(UTC).timestamp()):
            raise ValueError
        return claims
    except Exception:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión inválida o expirada")


def normalize_text(value: str) -> str:
    return " ".join(value.strip().split())


def normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    if not 10 <= len(digits) <= 15:
        raise ValueError("El teléfono debe tener entre 10 y 15 dígitos")
    return digits


def normalize_person_name(value: str) -> str:
    value = normalize_text(value)
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+", value):
        raise ValueError("El nombre sólo puede contener letras, espacios, apóstrofes, puntos o guiones")
    return value.title()


def parse_form_json(raw: str) -> dict:
    """Convierte el campo `data` de los formularios multipart en un objeto JSON."""
    try:
        payload = json.loads(raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "Los datos del formulario no contienen un JSON válido"})
    if not isinstance(payload, dict):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "Los datos del formulario deben ser un objeto JSON"})
    return payload


def remove_upload(public_path: str | None) -> None:
    """Borra un archivo de uploads/ a partir de su ruta pública, sin salir del directorio."""
    if not public_path or not public_path.startswith("/uploads/"):
        return
    target = (UPLOAD_ROOT / public_path[len("/uploads/"):]).resolve()
    if UPLOAD_ROOT not in target.parents or not target.is_file():
        return
    try:
        target.unlink()
    except OSError:
        pass


_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_HITS: dict[tuple[str, str], list[float]] = {}


def _rate_limit_key(request: Request, scope: str) -> tuple[str, str]:
    forwarded = request.headers.get("x-forwarded-for", "")
    client = forwarded.split(",")[0].strip() if forwarded else (request.client.host if request.client else "desconocido")
    return scope, client


def _recent_rate_limit_hits(key: tuple[str, str], window_seconds: int) -> list[float]:
    current = time.monotonic()
    hits = [stamp for stamp in _RATE_LIMIT_HITS.get(key, []) if current - stamp < window_seconds]
    if hits:
        _RATE_LIMIT_HITS[key] = hits
    else:
        _RATE_LIMIT_HITS.pop(key, None)
    return hits


def enforce_rate_limit(request: Request, scope: str, limit: int, window_seconds: int) -> None:
    key = _rate_limit_key(request, scope)
    with _RATE_LIMIT_LOCK:
        if len(_recent_rate_limit_hits(key, window_seconds)) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={"message": "Demasiados intentos. Intente de nuevo más tarde."},
                headers={"Retry-After": str(window_seconds)},
            )


def register_rate_limit_hit(request: Request, scope: str, window_seconds: int) -> None:
    key = _rate_limit_key(request, scope)
    with _RATE_LIMIT_LOCK:
        _recent_rate_limit_hits(key, window_seconds)
        _RATE_LIMIT_HITS.setdefault(key, []).append(time.monotonic())


def clear_rate_limit(request: Request, scope: str) -> None:
    key = _rate_limit_key(request, scope)
    with _RATE_LIMIT_LOCK:
        _RATE_LIMIT_HITS.pop(key, None)


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    branch_id: int = Field(gt=0)


class BranchChoice(BaseModel):
    branch_id: int = Field(gt=0)


class UserCreate(BaseModel):
    full_name: str = Field(min_length=3, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: str
    branch_ids: list[int] = Field(min_length=1)

    @field_validator("full_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return normalize_person_name(value)

    @field_validator("branch_ids")
    @classmethod
    def valid_branches(cls, value: list[int]) -> list[int]:
        if any(branch_id <= 0 for branch_id in value):
            raise ValueError("Las sucursales deben ser identificadores válidos")
        return sorted(set(value))


class RoleCreate(BaseModel):
    name: str = Field(min_length=3, max_length=40)

    @field_validator("name")
    @classmethod
    def valid_role_name(cls, value: str) -> str:
        value = normalize_text(value).upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9_]*", value):
            raise ValueError("El rol debe iniciar con letra y sólo admite letras mayúsculas, números y guiones bajos")
        return value


class PasswordReset(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserStatusChange(BaseModel):
    status: Literal["ACTIVO", "SUSPENDIDO"]


class UserUpdate(BaseModel):
    full_name: str = Field(min_length=3, max_length=160)
    email: EmailStr
    role: str
    branch_ids: list[int] = Field(min_length=1)

    @field_validator("full_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return normalize_person_name(value)

    @field_validator("branch_ids")
    @classmethod
    def valid_branches(cls, value: list[int]) -> list[int]:
        if any(branch_id <= 0 for branch_id in value):
            raise ValueError("Las sucursales deben ser identificadores válidos")
        return sorted(set(value))


app = FastAPI(
    title="Taller Mecánico API",
    version="0.1.0",
    description="API del sistema Taller Mecánico. La documentación interactiva se habilita con DOCS_ENABLED=1.",
    docs_url="/docs" if DOCS_ENABLED else None,
    redoc_url="/redoc" if DOCS_ENABLED else None,
    openapi_url="/openapi.json" if DOCS_ENABLED else None,
)
_cors_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if o.strip()]
app.add_middleware(CORSMiddleware, allow_origins=_cors_origins, allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    """Cabeceras de seguridad para API y Swagger (desarrollo y producción)."""
    response = await call_next(request)
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; "
        "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
        "style-src 'self' https://cdn.jsdelivr.net; "
        "style-src-elem 'self' https://cdn.jsdelivr.net; "
        "style-src-attr 'unsafe-inline'; "
        "img-src 'self' data: https://cdn.jsdelivr.net; "
        "font-src 'self' data: https://cdn.jsdelivr.net; "
        "connect-src 'self'; "
        "frame-ancestors 'self'; object-src 'none'; base-uri 'self'",
    )
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not request.url.path.startswith("/uploads"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


def migrate_schema():
    con = sqlite3.connect(DB_PATH)
    try:
        con.execute("PRAGMA foreign_keys = OFF")
        schema = con.execute("SELECT sql FROM sqlite_master WHERE name = 'users'").fetchone()
        if not schema or "CHECK" not in schema[0].upper():
            return
        con.execute("CREATE TABLE IF NOT EXISTS roles (name TEXT PRIMARY KEY, created_at TEXT NOT NULL)")
        for role in SEED_ROLES:
            con.execute("INSERT OR IGNORE INTO roles (name, created_at) VALUES (?, ?)", (role, now()))
        con.execute("CREATE TABLE users_migrated (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL REFERENCES roles(name), active INTEGER NOT NULL DEFAULT 1)")
        con.execute("INSERT INTO users_migrated (id, email, full_name, password_hash, role, active) SELECT id, email, full_name, password_hash, role, active FROM users")
        con.execute("DROP TABLE users")
        con.execute("ALTER TABLE users_migrated RENAME TO users")
        con.commit()
    finally:
        con.execute("PRAGMA foreign_keys = ON")
        con.close()


def ensure_client_registration_schema(con: sqlite3.Connection):
    """Migra el esquema existente sin perder los clientes ya registrados."""
    client_columns = {row["name"] for row in con.execute("PRAGMA table_info(clients)")}
    additions = {
        "first_names": "TEXT",
        "paternal_surname": "TEXT",
        "maternal_surname": "TEXT",
        "primary_email": "TEXT",
        "alternative_email": "TEXT",
        "primary_phone": "TEXT",
        "alternative_phone": "TEXT",
        "address_state": "TEXT",
        "municipality": "TEXT",
        "city": "TEXT",
        "neighborhood": "TEXT",
        "street": "TEXT",
        "exterior_number": "TEXT",
    }
    for column, definition in additions.items():
        if column not in client_columns:
            con.execute(f"ALTER TABLE clients ADD COLUMN {column} {definition}")
    audit_columns = {row["name"] for row in con.execute("PRAGMA table_info(audit_log)")}
    for column in ("actor_name", "subject_name"):
        if column not in audit_columns:
            con.execute(f"ALTER TABLE audit_log ADD COLUMN {column} TEXT")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS clients_branch_email_unique ON clients(branch_id, primary_email) WHERE primary_email IS NOT NULL")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS clients_branch_phone_unique ON clients(branch_id, primary_phone) WHERE primary_phone IS NOT NULL")


def ensure_clients_panel_schema(con: sqlite3.Connection):
    """Estado, actualización y borrado lógico para el panel de control de clientes."""
    columns = {row["name"] for row in con.execute("PRAGMA table_info(clients)")}
    for column, ddl in (("estado_id", "INTEGER REFERENCES estados(id)"), ("actualizado_at", "TEXT"), ("eliminado_at", "TEXT")):
        if column not in columns:
            con.execute(f"ALTER TABLE clients ADD COLUMN {column} {ddl}")
    con.execute("UPDATE clients SET estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO') WHERE estado_id IS NULL")
    con.execute("CREATE INDEX IF NOT EXISTS clients_estado ON clients(branch_id, estado_id)")


POSTAL_CATALOG = BASE_DIR / "data" / "cpdescarga.txt"


def ensure_workshop_schema(con: sqlite3.Connection):
    """El taller es la sucursal: se amplía branches conservando sus ids."""
    columns = {row["name"] for row in con.execute("PRAGMA table_info(branches)")}
    additions = {
        "rfc": "TEXT",
        "email": "TEXT",
        "street": "TEXT",
        "exterior_number": "TEXT",
        "neighborhood": "TEXT",
        "postal_code": "TEXT",
        "state": "TEXT",
        "municipality": "TEXT",
        "localidad": "TEXT",
        "entidad": "TEXT",
        "entidad_code": "TEXT",
        "municipio": "TEXT",
        "photo_path": "TEXT",
        "created_at": "TEXT",
    }
    for column, ddl in additions.items():
        if column not in columns:
            con.execute(f"ALTER TABLE branches ADD COLUMN {column} {ddl}")
    con.execute("UPDATE branches SET localidad = neighborhood WHERE localidad IS NULL AND neighborhood IS NOT NULL")
    con.execute("UPDATE branches SET entidad = state WHERE entidad IS NULL AND state IS NOT NULL")
    con.execute("UPDATE branches SET municipio = municipality WHERE municipio IS NULL AND municipality IS NOT NULL")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS branches_rfc_unique ON branches(rfc) WHERE rfc IS NOT NULL")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS branches_name_unique ON branches(name)")


def _key(value: str) -> str:
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return " ".join(plain.strip().lower().split())


POSTAL_COLUMNS = "cp TEXT NOT NULL, colonia TEXT NOT NULL, tipo_asentamiento TEXT, municipio TEXT NOT NULL, estado TEXT NOT NULL, ciudad TEXT, colonia_key TEXT NOT NULL, municipio_key TEXT NOT NULL, estado_key TEXT NOT NULL, PRIMARY KEY (cp, colonia)"


def _ensure_postal_table(con: sqlite3.Connection) -> None:
    if _postal_table_exists(con):
        return
    con.execute(f"CREATE TABLE codigos_postales ({POSTAL_COLUMNS})")
    con.execute("CREATE INDEX IF NOT EXISTS postal_lookup ON codigos_postales(estado_key, municipio_key, colonia_key)")


def ensure_postal_catalog(con: sqlite3.Connection) -> bool:
    """Catálogo Nacional de Códigos Postales (SEPOMEX). Se carga una sola vez.
    Si el archivo no existe (p. ej. despliegue sin cpdescarga.txt), crea la tabla
    vacía para evitar errores 500 y permitir fallback/entrada manual."""
    _ensure_postal_table(con)
    current = {row["name"] for row in con.execute("PRAGMA table_info(codigos_postales)")}
    if "colonia_key" in current and con.execute("SELECT COUNT(*) FROM codigos_postales").fetchone()[0] > 0:
        return False
    if not current or "colonia_key" not in current:
        con.execute("DROP TABLE IF EXISTS codigos_postales")
        _ensure_postal_table(con)
    if not POSTAL_CATALOG.exists():
        return False
    rows = []
    seen = set()
    with POSTAL_CATALOG.open(encoding="latin-1") as handle:
        next(handle, None)
        for line in handle:
            parts = line.rstrip("\n").split("|")
            if len(parts) < 5:
                continue
            cp, colonia, tipo_asenta, municipio, estado = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip(), parts[4].strip()
            ciudad = parts[5].strip() if len(parts) > 5 else ""
            if not cp.isdigit() or len(cp) != 5 or not colonia or not municipio or not estado:
                continue
            key = (cp, colonia, tipo_asenta, municipio, estado, ciudad)
            if key in seen:
                continue
            seen.add(key)
            rows.append((*key, _key(colonia), _key(municipio), _key(estado)))
    con.executemany("INSERT OR IGNORE INTO codigos_postales (cp, colonia, tipo_asentamiento, municipio, estado, ciudad, colonia_key, municipio_key, estado_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return True


def _postal_table_exists(con: sqlite3.Connection) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='codigos_postales'").fetchone() is not None


def ensure_vehicles_schema(con: sqlite3.Connection):
    """Vehículos asociados a un cliente, con estado e imagen opcional."""
    con.execute("""
    CREATE TABLE IF NOT EXISTS vehicles (
        id INTEGER PRIMARY KEY,
        branch_id INTEGER NOT NULL,
        client_id INTEGER,
        vin TEXT NOT NULL,
        plate TEXT NOT NULL,
        serial_number TEXT NOT NULL,
        brand TEXT NOT NULL,
        model TEXT NOT NULL,
        year INTEGER NOT NULL,
        version TEXT NOT NULL,
        color TEXT NOT NULL,
        mileage INTEGER,
        photo_path TEXT,
        state INTEGER NOT NULL,
        created_at TEXT NOT NULL,
        actualizado_at TEXT,
        eliminado_at TEXT,
        FOREIGN KEY (branch_id) REFERENCES branches(id),
        FOREIGN KEY (client_id) REFERENCES clients(id),
        FOREIGN KEY (state) REFERENCES estados(id)
    )
    """)
    for column, ddl in (("eliminado_at", "TEXT"), ("actualizado_at", "TEXT")):
        if column not in {row["name"] for row in con.execute("PRAGMA table_info(vehicles)")}:
            con.execute(f"ALTER TABLE vehicles ADD COLUMN {column} {ddl}")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS vehicles_vin_unique ON vehicles(branch_id, vin)")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS vehicles_plate_unique ON vehicles(branch_id, plate)")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS vehicles_serial_unique ON vehicles(branch_id, serial_number)")
    con.execute("CREATE INDEX IF NOT EXISTS vehicles_client ON vehicles(client_id)")
    con.execute("""
    CREATE TABLE IF NOT EXISTS vehicle_photos (
        id INTEGER PRIMARY KEY,
        vehicle_id INTEGER NOT NULL,
        photo_path TEXT NOT NULL,
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        FOREIGN KEY (vehicle_id) REFERENCES vehicles(id)
    )
    """)
    con.execute("CREATE INDEX IF NOT EXISTS vehicle_photos_vehicle ON vehicle_photos(vehicle_id)")


def ensure_vehicles_nullable_client():
    """Un vehículo puede existir sin cliente y afiliarse después a uno o varios."""
    con = sqlite3.connect(DB_PATH)
    try:
        info = list(con.execute("PRAGMA table_info(vehicles)"))
        if not info:
            return False
        required = next((row[3] for row in info if row[1] == "client_id"), None)
        if required == 0:
            return False
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("BEGIN")
        con.execute("""
        CREATE TABLE vehicles_migrated (
            id INTEGER PRIMARY KEY, branch_id INTEGER NOT NULL, client_id INTEGER, vin TEXT NOT NULL,
            plate TEXT NOT NULL, serial_number TEXT NOT NULL, brand TEXT NOT NULL, model TEXT NOT NULL,
            year INTEGER NOT NULL, version TEXT NOT NULL, color TEXT NOT NULL, mileage INTEGER,
            photo_path TEXT, state INTEGER NOT NULL, created_at TEXT NOT NULL, actualizado_at TEXT,
            eliminado_at TEXT,
            FOREIGN KEY (branch_id) REFERENCES branches(id),
            FOREIGN KEY (client_id) REFERENCES clients(id),
            FOREIGN KEY (state) REFERENCES estados(id)
        )
        """)
        con.execute("""INSERT INTO vehicles_migrated
                       (id, branch_id, client_id, vin, plate, serial_number, brand, model, year, version,
                        color, mileage, photo_path, state, created_at, actualizado_at, eliminado_at)
                       SELECT id, branch_id, client_id, vin, plate, serial_number, brand, model, year, version,
                              color, mileage, photo_path, state, created_at, actualizado_at, eliminado_at
                       FROM vehicles""")
        con.execute("DROP TABLE vehicles")
        con.execute("ALTER TABLE vehicles_migrated RENAME TO vehicles")
        con.execute("CREATE UNIQUE INDEX vehicles_vin_unique ON vehicles(branch_id, vin)")
        con.execute("CREATE UNIQUE INDEX vehicles_plate_unique ON vehicles(branch_id, plate)")
        con.execute("CREATE UNIQUE INDEX vehicles_serial_unique ON vehicles(branch_id, serial_number)")
        con.execute("CREATE INDEX vehicles_client ON vehicles(client_id)")
        con.commit()
        return True
    finally:
        con.execute("PRAGMA foreign_keys = ON")
        con.close()


def ensure_role_rename_cascade():
    """Permite renombrar un rol y que los usuarios asignados le sigan automáticamente."""
    con = sqlite3.connect(DB_PATH)
    try:
        rows = con.execute("PRAGMA foreign_key_list(users)").fetchall()
        for row in rows:
            if row[2] == "roles" and str(row[6]).upper() == "CASCADE":
                return
        con.execute("PRAGMA foreign_keys = OFF")
        con.execute("BEGIN")
        con.execute("CREATE TABLE users_cascade (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL REFERENCES roles(name) ON UPDATE CASCADE, active INTEGER NOT NULL DEFAULT 1)")
        con.execute("INSERT INTO users_cascade (id, email, full_name, password_hash, role, active) SELECT id, email, full_name, password_hash, role, active FROM users")
        con.execute("DROP TABLE users")
        con.execute("ALTER TABLE users_cascade RENAME TO users")
        con.commit()
    finally:
        con.execute("PRAGMA foreign_keys = ON")
        con.close()


def ensure_accounts_schema(con: sqlite3.Connection):
    """Catálogo exclusivo de estados, roles administrables y solicitudes de contraseña."""
    con.execute("CREATE TABLE IF NOT EXISTS estados (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL UNIQUE, descripcion TEXT, created_at TEXT NOT NULL)")
    for name, description in (("ACTIVO", "Registro habilitado para operar"), ("SUSPENDIDO", "Registro temporalmente sin operación"), ("PENDIENTE", "Solicitud en espera de atención"), ("ENTREGADO", "Solicitud atendida por un administrador")):
        con.execute("INSERT OR IGNORE INTO estados (nombre, descripcion, created_at) VALUES (?, ?, ?)", (name, description, now()))

    role_columns = {row["name"] for row in con.execute("PRAGMA table_info(roles)")}
    for column, ddl in (("description", "TEXT"), ("estado_id", "INTEGER REFERENCES estados(id)"), ("actualizado_at", "TEXT"), ("eliminado_at", "TEXT")):
        if column not in role_columns:
            con.execute(f"ALTER TABLE roles ADD COLUMN {column} {ddl}")
    con.execute("UPDATE roles SET estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO') WHERE estado_id IS NULL")
    con.execute("UPDATE roles SET description = COALESCE(description, '') WHERE description IS NULL")
    con.execute("UPDATE roles SET actualizado_at = COALESCE(actualizado_at, created_at)")

    con.execute("""
    CREATE TABLE IF NOT EXISTS password_requests (
        id INTEGER PRIMARY KEY,
        email TEXT NOT NULL,
        estado_id INTEGER NOT NULL REFERENCES estados(id),
        requested_at TEXT NOT NULL,
        delivered_at TEXT,
        delivered_by INTEGER,
        temp_expires_at TEXT
    )
    """)
    con.execute("CREATE INDEX IF NOT EXISTS password_requests_email ON password_requests(email)")


def ensure_bootstrap_admin(con: sqlite3.Connection) -> None:
    """Permite inicializar una instalación nueva sin cuentas de demostración.

    Sólo actúa si no existe ningún ADMINISTRADOR y si se definieron credenciales
    explícitas por entorno; nunca crea cuentas con contraseñas conocidas.
    """
    email = os.getenv("BOOTSTRAP_ADMIN_EMAIL", "").strip().lower()
    password = os.getenv("BOOTSTRAP_ADMIN_PASSWORD", "")
    if not email or len(password) < 12:
        return
    if con.execute("SELECT 1 FROM users WHERE role = 'ADMINISTRADOR'").fetchone():
        return
    if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return
    branch = con.execute("SELECT id FROM branches WHERE active = 1 ORDER BY id LIMIT 1").fetchone()
    if not branch:
        return
    cursor = con.execute(
        "INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, 'ADMINISTRADOR')",
        (email, "Administrador Inicial", hash_password(password)),
    )
    con.execute("INSERT OR IGNORE INTO user_branches (user_id, branch_id) VALUES (?, ?)", (cursor.lastrowid, branch["id"]))


def init_db():
    migrate_schema()
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS branches (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS roles (name TEXT PRIMARY KEY, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL REFERENCES roles(name), active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS user_branches (user_id INTEGER NOT NULL, branch_id INTEGER NOT NULL, PRIMARY KEY(user_id, branch_id), FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(branch_id) REFERENCES branches(id));
        CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY, branch_id INTEGER NOT NULL, full_name TEXT NOT NULL, normalized_name TEXT NOT NULL, email TEXT, phone TEXT, notes TEXT, created_at TEXT NOT NULL, created_by INTEGER NOT NULL, UNIQUE(branch_id, normalized_name), FOREIGN KEY(branch_id) REFERENCES branches(id), FOREIGN KEY(created_by) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor_id INTEGER, actor_name TEXT, subject_name TEXT, action TEXT NOT NULL, entity TEXT NOT NULL, entity_id INTEGER, branch_id INTEGER, detail TEXT NOT NULL);
        """)
        ensure_client_registration_schema(con)
        ensure_accounts_schema(con)
        ensure_clients_panel_schema(con)
        ensure_vehicles_schema(con)
        ensure_postal_catalog(con)
        ensure_workshop_schema(con)
        con.execute("INSERT OR IGNORE INTO branches (id, name) VALUES (1, 'Matriz Centro')")
        con.execute("INSERT OR IGNORE INTO branches (id, name) VALUES (2, 'Sucursal Norte')")
        for role in SEED_ROLES:
            con.execute("INSERT OR IGNORE INTO roles (name, description, estado_id, created_at, actualizado_at) VALUES (?, ?, (SELECT id FROM estados WHERE nombre = 'ACTIVO'), ?, ?)", (role, "", now(), now()))
        con.execute("UPDATE roles SET estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO') WHERE estado_id IS NULL")
        con.execute("UPDATE roles SET description = COALESCE(description, '')")
        con.execute("UPDATE roles SET actualizado_at = COALESCE(actualizado_at, created_at)")
        if os.getenv("SEED_DEMO_USERS", "0") == "1":
            users = [
                ("admin@taller.com", "Administrador General", "Admin123!", "ADMINISTRADOR", (1, 2)),
                ("recepcion@taller.com", "Recepción Matriz", "Recepcion123!", "RECEPCIONISTA", (1,)),
                ("tecnico@taller.com", "Técnico Consultor", "Tecnico123!", "TECNICO_CONSULTOR", (1,)),
                ("cliente@taller.com", "Cliente de Demostración", "Cliente123!", "CLIENTE", (1,)),
                ("sistema@taller.com", "Cuenta de Sistema", "Sistema123!", "SISTEMA", (1, 2)),
            ]
            for email, name, password, role, ids in users:
                if not con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
                    cursor = con.execute("INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)", (email, name, hash_password(password), role))
                    for branch_id in ids:
                        con.execute("INSERT INTO user_branches (user_id, branch_id) VALUES (?, ?)", (cursor.lastrowid, branch_id))
        ensure_bootstrap_admin(con)
    ensure_role_rename_cascade()
    ensure_vehicles_nullable_client()


@app.on_event("startup")
def startup():
    init_db()


def current_user(request: Request) -> dict:
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Debe iniciar sesión")
    claims = read_token(auth[7:])
    with db() as con:
        user = con.execute("SELECT id, email, full_name, role, active FROM users WHERE id = ?", (claims["sub"],)).fetchone()
        authorized = con.execute("SELECT 1 FROM user_branches WHERE user_id = ? AND branch_id = ?", (claims["sub"], claims["branch_id"])).fetchone()
        role_active = con.execute(
            "SELECT 1 FROM roles WHERE name = ? AND eliminado_at IS NULL AND estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO')",
            (user["role"],),
        ).fetchone() if user else None
    if not user or not user["active"] or not authorized or not role_active:
        raise HTTPException(status_code=401, detail="Sesión no autorizada")
    return {**dict(user), "branch_id": claims["branch_id"]}


CurrentUser = Annotated[dict, Depends(current_user)]


def require_roles(*roles: str):
    def validate(user: CurrentUser):
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail="No tiene permiso para esta operación")
        return user
    return validate


StaffUser = Annotated[dict, Depends(require_roles("ADMINISTRADOR", "RECEPCIONISTA"))]
AdminUser = Annotated[dict, Depends(require_roles("ADMINISTRADOR"))]

@app.post("/auth/register", status_code=201)
def register(request: Request, data: accounts.PublicRegistration):
    enforce_rate_limit(request, "register", limit=10, window_seconds=3600)
    register_rate_limit_hit(request, "register", 3600)
    with db() as con:
        try:
            return accounts_facade.register_public_user(con, data)
        except KeyError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error.args[0])})


@app.post("/auth/password-recovery")
def request_password_recovery(request: Request, data: accounts.PasswordRecovery):
    enforce_rate_limit(request, "recovery", limit=10, window_seconds=900)
    register_rate_limit_hit(request, "recovery", 900)
    with db() as con:
        return accounts_facade.request_password_recovery(con, str(data.email))


@app.get("/password-requests")
def list_password_requests(user: AdminUser):
    with db() as con:
        return accounts_facade.list_password_requests(con)


@app.post("/password-requests/{request_id}/entregar")
def deliver_password(request_id: int, user: AdminUser):
    with db() as con:
        try:
            return accounts_facade.deliver_temporary_password(con, request_id, user)
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error.args[0]))


@app.get("/clients/{client_id}/vehicles")
def client_vehicles(client_id: int, user: StaffUser):
    with db() as con:
        if not client_facade.find_client(con, client_id, user["branch_id"]):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ese cliente no existe en la sucursal activa")
        return vehicle_facade.client_vehicles(con, client_id, user["branch_id"])


@app.get("/vehicles/disponibles")
def available_vehicles(user: StaffUser, search: str | None = None):
    with db() as con:
        return vehicle_facade.available_vehicles(con, user["branch_id"], search)


@app.post("/clients/{client_id}/vehicles/{vehicle_id}")
def affiliate_vehicle(client_id: int, vehicle_id: int, user: StaffUser):
    with db() as con:
        try:
            return vehicle_facade.affiliate(con, client_id, vehicle_id, user, user["branch_id"], now())
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})


@app.delete("/clients/{client_id}/vehicles/{vehicle_id}")
def detach_vehicle(client_id: int, vehicle_id: int, user: StaffUser):
    with db() as con:
        try:
            return vehicle_facade.detach(con, client_id, vehicle_id, user, user["branch_id"], now())
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})


@app.post("/vehicles", status_code=201)
async def create_vehicle(user: StaffUser, data: str = Form(...), photo: UploadFile | None = File(None), photos: list[UploadFile] | None = File(None)):
    payload = parse_form_json(data)
    try:
        parsed = VehicleCreate(**payload)
    except ValidationError as error:
        campos = [{"campo": " · ".join(str(p) for p in item["loc"]), "mensaje": item["msg"]} for item in error.errors()]
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": campos[0]["mensaje"], "errores": campos})

    uploaded = []
    files = []
    if photo is not None and photo.filename:
        files.append(photo)
    if photos:
        for p in photos:
            if p is not None and p.filename:
                files.append(p)
    for f in files[:5]:
        try:
            uploaded.append(vehicle_facade.store_photo(f, parsed.plate))
        except ValueError as error:
            for path in uploaded:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})

    photo_path = uploaded[0] if uploaded else None
    with db() as con:
        try:
            result = vehicle_facade.create(con, parsed, user, photo_path, now())
        except KeyError as error:
            for path in uploaded:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error.args[0])
        except LookupError as error:
            for path in uploaded:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})
        # La fachada ya registró la primera foto; aquí se agregan las restantes.
        for order, path in enumerate(uploaded[1:], start=1):
            con.execute("INSERT INTO vehicle_photos (vehicle_id, photo_path, sort_order, created_at) VALUES (?, ?, ?, ?)", (result["id"], path, order, now()))
        rows = con.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (result["id"],)).fetchall()
        result["photos"] = [row["photo_path"] for row in rows] or uploaded
        return result


@app.get("/vehicles")
def list_vehicles(user: StaffUser, client_id: int | None = None, search: str | None = None):
    with db() as con:
        return vehicle_facade.list_vehicles(con, user["branch_id"], client_id, search)


@app.put("/vehicles/{vehicle_id}")
async def update_vehicle(vehicle_id: int, user: StaffUser, data: str = Form(...), photo: UploadFile | None = File(None), photos: list[UploadFile] | None = File(None), keep_photos: str = Form(None)):
    payload = parse_form_json(data)
    try:
        parsed = VehicleCreate(**payload)
    except ValidationError as error:
        campos = [{"campo": " · ".join(str(p) for p in item["loc"]), "mensaje": item["msg"]} for item in error.errors()]
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": campos[0]["mensaje"], "errores": campos})

    keep_set = None
    if keep_photos is not None:
        try:
            keep = json.loads(keep_photos)
        except (TypeError, ValueError):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "La lista de fotografías conservadas no es válida"})
        keep_set = set(keep) if isinstance(keep, list) else set()

    with db() as con:
        owned = con.execute("SELECT 1 FROM vehicles WHERE id = ? AND branch_id = ? AND eliminado_at IS NULL", (vehicle_id, user["branch_id"])).fetchone()
    if not owned:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": "El vehículo no existe en la sucursal activa"})

    incoming = []
    if photos:
        for p in photos:
            if p is not None and p.filename:
                incoming.append(p)
    if photo is not None and photo.filename:
        incoming.insert(0, photo)

    added_paths = []
    for up in incoming[:5]:
        try:
            added_paths.append(vehicle_facade.store_photo(up, parsed.plate))
        except ValueError as error:
            for path in added_paths:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})

    removed_paths = []
    with db() as con:
        try:
            for path in added_paths:
                order = con.execute("SELECT COALESCE(MAX(sort_order), -1)+1 FROM vehicle_photos WHERE vehicle_id = ?", (vehicle_id,)).fetchone()[0]
                con.execute("INSERT INTO vehicle_photos (vehicle_id, photo_path, sort_order, created_at) VALUES (?, ?, ?, ?)", (vehicle_id, path, order, now()))
            # Sincronizar fotos existentes: borrar las que no estén en keep_photos.
            if keep_set is not None:
                rows = con.execute("SELECT id, photo_path FROM vehicle_photos WHERE vehicle_id = ?", (vehicle_id,)).fetchall()
                for row in rows:
                    if row["photo_path"] not in keep_set and row["photo_path"] not in added_paths:
                        con.execute("DELETE FROM vehicle_photos WHERE id = ?", (row["id"],))
                        removed_paths.append(row["photo_path"])
            result = vehicle_facade.update(con, vehicle_id, parsed, user, added_paths[0] if added_paths else None, now())
            rows = con.execute("SELECT photo_path FROM vehicle_photos WHERE vehicle_id = ? ORDER BY sort_order, id", (vehicle_id,)).fetchall()
            result["photos"] = [row["photo_path"] for row in rows]
            main_photo = result["photos"][0] if result["photos"] else None
            if result.get("photo_path") != main_photo:
                con.execute("UPDATE vehicles SET photo_path = ? WHERE id = ?", (main_photo, vehicle_id))
            result["photo_path"] = main_photo
        except KeyError as error:
            for path in added_paths:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error.args[0])
        except LookupError as error:
            for path in added_paths:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})
        except ValueError as error:
            for path in added_paths:
                remove_upload(path)
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})
    # El borrado en disco ocurre sólo después de confirmar la transacción.
    for path in removed_paths:
        remove_upload(path)
    return result


@app.put("/vehicles/{vehicle_id}/estado")
def change_vehicle_status(vehicle_id: int, data: VehicleStatusChange, user: StaffUser):
    with db() as con:
        try:
            return vehicle_facade.change_status(con, vehicle_id, data.status, user, user["branch_id"], now())
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})


@app.get("/uploads/{path:path}")
def serve_upload(path: str, request: Request, token: str | None = Query(default=None)):
    """Sirve las imágenes sólo a usuarios autenticados, con token por cabecera o query."""
    raw_token = token or ""
    if not raw_token:
        auth = request.headers.get("Authorization", "")
        raw_token = auth[7:] if auth.startswith("Bearer ") else ""
    if not raw_token:
        raise HTTPException(status_code=401, detail="Debe iniciar sesión")
    claims = read_token(raw_token)
    with db() as con:
        user = con.execute("SELECT id, role, active FROM users WHERE id = ?", (claims["sub"],)).fetchone()
        authorized = con.execute("SELECT 1 FROM user_branches WHERE user_id = ? AND branch_id = ?", (claims["sub"], claims["branch_id"])).fetchone()
        role_active = con.execute(
            "SELECT 1 FROM roles WHERE name = ? AND eliminado_at IS NULL AND estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO')",
            (user["role"],),
        ).fetchone() if user else None
    if not user or not user["active"] or not authorized or not role_active:
        raise HTTPException(status_code=401, detail="Sesión no autorizada")
    target = (UPLOAD_ROOT / path).resolve()
    if UPLOAD_ROOT not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="Archivo no encontrado")
    return FileResponse(target, headers={"Cache-Control": "private, max-age=300"})


@app.post("/workshops", status_code=201)
async def create_workshop(user: StaffUser, data: str = Form(...), photo: UploadFile | None = File(None)):
    payload = parse_form_json(data)
    try:
        parsed = WorkshopCreate(**payload)
    except ValidationError as error:
        campos = []
        for item in error.errors():
            ubicacion = " · ".join(str(part) for part in item["loc"]) or "formulario"
            campos.append({"campo": ubicacion, "mensaje": item["msg"]})
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": campos[0]["mensaje"], "errores": campos})

    if photo is None or not photo.filename:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "La foto del taller es obligatoria"})
    try:
        photo_path = workshop_facade.store_photo(photo, parsed.name)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})

    with db() as con:
        try:
            return workshop_facade.create(con, parsed, user, photo_path, now())
        except KeyError as error:
            remove_upload(photo_path)
            conflict = error.args[0]
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=conflict)


@app.put("/workshops/{branch_id}")
async def update_workshop(branch_id: int, user: StaffUser, data: str = Form(...), photo: UploadFile | None = File(None)):
    payload = parse_form_json(data)
    try:
        parsed = WorkshopCreate(**payload)
    except ValidationError as error:
        campos = []
        for item in error.errors():
            ubicacion = " · ".join(str(part) for part in item["loc"]) or "formulario"
            campos.append({"campo": ubicacion, "mensaje": item["msg"]})
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": campos[0]["mensaje"], "errores": campos})

    with db() as con:
        branch = con.execute("SELECT photo_path FROM branches WHERE id = ?", (branch_id,)).fetchone()
        allowed = con.execute(
            "SELECT 1 FROM user_branches ub JOIN branches b ON b.id = ub.branch_id WHERE ub.user_id = ? AND ub.branch_id = ? AND b.active = 1",
            (user["id"], branch_id),
        ).fetchone()
    if not branch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": "El taller no existe"})
    if not allowed:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"message": "No tiene permiso para editar esta sucursal"})
    old_photo_path = branch["photo_path"]

    photo_path = None
    if photo is not None and photo.filename:
        try:
            photo_path = workshop_facade.store_photo(photo, parsed.name)
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})

    with db() as con:
        try:
            result = workshop_facade.update(con, branch_id, parsed, user, photo_path, now())
        except KeyError as error:
            remove_upload(photo_path)
            conflict = error.args[0]
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=conflict)
        except LookupError as error:
            remove_upload(photo_path)
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": str(error.args[0])})
    if photo_path and old_photo_path and old_photo_path != photo_path:
        remove_upload(old_photo_path)
    return result


@app.get("/public/workshops")
def public_workshops():
    """Solo el nombre y el identificador: alimenta el selector del inicio de sesión."""
    with db() as con:
        rows = con.execute("SELECT id, name FROM branches WHERE active = 1 ORDER BY name").fetchall()
    return [{"id": r[0], "name": r[1]} for r in rows]


@app.get("/workshops")
def list_workshops(user: CurrentUser):
    with db() as con:
        return workshop_facade.list_all(con)


@app.get("/postal-codes/{postal_code}")
def postal_code_lookup(postal_code: str, user: CurrentUser):
    postal_code = re.sub(r"\D", "", postal_code)
    if len(postal_code) != 5:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "El código postal debe tener 5 dígitos"})
    try:
        with db() as con:
            rows = con.execute("SELECT colonia, tipo_asentamiento, municipio, estado, ciudad FROM codigos_postales WHERE cp = ? ORDER BY colonia", (postal_code,)).fetchall()
    except sqlite3.OperationalError:
        rows = []
    if rows:
        return {"postal_code": postal_code, "matches": [dict(row) for row in rows], "count": len(rows)}
    # Fallback externo gratuito cuando no hay catálogo local (p. ej. Render sin cpdescarga.txt).
    ext = _external_postal_lookup(postal_code)
    if not ext:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail={"message": "El código postal no existe en el catálogo disponible"})
    return {"postal_code": postal_code, "matches": ext, "count": len(ext), "source": "external"}


@app.get("/postal-codes")
def postal_code_search(user: CurrentUser, neighborhood: str | None = None, municipality: str | None = None, state: str | None = None):
    clauses, params = [], []
    for column, value in (("colonia", neighborhood), ("municipio", municipality), ("estado", state)):
        if value and value.strip():
            clauses.append(f"{column}_key = ?")
            params.append(_key(value))
    if not clauses:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "Indique colonia, municipio o estado"})
    try:
        with db() as con:
            rows = con.execute(f"SELECT cp, colonia, tipo_asentamiento, municipio, estado, ciudad FROM codigos_postales WHERE {' AND '.join(clauses)} ORDER BY cp LIMIT 50", params).fetchall()
    except sqlite3.OperationalError:
        rows = []
    return {"matches": [dict(row) for row in rows], "count": len(rows)}


INEGI_ENTIDADES = {
    "Aguascalientes": "01", "Baja California": "02", "Baja California Sur": "03", "Campeche": "04",
    "Coahuila de Zaragoza": "05", "Colima": "06", "Chiapas": "07", "Chihuahua": "08",
    "Ciudad de México": "09", "Durango": "10", "Guanajuato": "11", "Guerrero": "12",
    "Hidalgo": "13", "Jalisco": "14", "México": "15", "Michoacán de Ocampo": "16",
    "Morelos": "17", "Nayarit": "18", "Nuevo León": "19", "Oaxaca": "20", "Puebla": "21",
    "Querétaro": "22", "Quintana Roo": "23", "San Luis Potosí": "24", "Sinaloa": "25",
    "Sonora": "26", "Tabasco": "27", "Tamaulipas": "28", "Tlaxcala": "29",
    "Veracruz de Ignacio de la Llave": "30", "Yucatán": "31", "Zacatecas": "32",
}

_STATE_ALIASES = {
    "distrito federal": "Ciudad de México",
    "ciudad de mexico": "Ciudad de México",
    "coahuila": "Coahuila de Zaragoza",
    "michoacan": "Michoacán de Ocampo",
    "michoacan de ocampo": "Michoacán de Ocampo",
    "nuevo leon": "Nuevo León",
    "queretaro": "Querétaro",
    "san luis potosi": "San Luis Potosí",
    "veracruz": "Veracruz de Ignacio de la Llave",
    "yucatan": "Yucatán",
    "mexico": "México",
    "estado de mexico": "México",
}


def _normalize_estado(name: str | None) -> str:
    if not name:
        return ""
    clean = " ".join(str(name).strip().split())
    return _STATE_ALIASES.get(_key(clean), clean)


def _external_postal_lookup(postal_code: str) -> list[dict]:
    """Fallback a API pública gratuita (Zippopotam.us) cuando no hay catálogo local."""
    try:
        resp = httpx.get(f"https://api.zippopotam.us/mx/{postal_code}", timeout=8.0)
        if resp.status_code != 200:
            return []
        data = resp.json()
        estado = _normalize_estado(data.get("state") or data.get("state abbreviation"))
        places = data.get("places") or []
        matches = []
        for place in places:
            colonia = " ".join(str(place.get("place name") or "").strip().split())
            if not colonia:
                continue
            # Zippopotam no expone municipio SEPOMEX; se usa estado como fallback funcional.
            municipio = estado or colonia
            matches.append({
                "colonia": colonia,
                "tipo_asentamiento": None,
                "municipio": municipio,
                "estado": estado,
                "ciudad": estado,
            })
        return matches
    except Exception:
        return []


@app.get("/geo/entidades")
def geo_entidades(user: CurrentUser):
    try:
        with db() as con:
            rows = con.execute("SELECT DISTINCT estado FROM codigos_postales ORDER BY estado").fetchall()
    except sqlite3.OperationalError:
        rows = []
    if rows:
        return [{"name": r[0], "code": INEGI_ENTIDADES.get(r[0])} for r in rows]
    # Fallback sin catálogo SEPOMEX (p. ej. cpdescarga.txt no desplegado): usa INEGI.
    return [{"name": name, "code": code} for name, code in sorted(INEGI_ENTIDADES.items())]


@app.get("/geo/municipios")
def geo_municipios(user: CurrentUser, entidad: str = Query(...)):
    try:
        with db() as con:
            rows = con.execute("SELECT DISTINCT municipio FROM codigos_postales WHERE estado_key = ? ORDER BY municipio", (_key(entidad),)).fetchall()
    except sqlite3.OperationalError:
        rows = []
    return [{"name": r[0]} for r in rows]


@app.get("/geo/localidades")
def geo_localidades(user: CurrentUser, entidad: str = Query(...), municipio: str = Query(...)):
    try:
        with db() as con:
            rows = con.execute("SELECT DISTINCT colonia FROM codigos_postales WHERE estado_key = ? AND municipio_key = ? ORDER BY colonia", (_key(entidad), _key(municipio))).fetchall()
    except sqlite3.OperationalError:
        rows = []
    return [{"name": r[0]} for r in rows]


@app.get("/health")
def health():
    try:
        with db() as con:
            con.execute("SELECT 1 FROM users LIMIT 1").fetchone()
    except sqlite3.Error:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail={"status": "error", "database": "unavailable"})
    return {"status": "ok", "database": "ok"}


accounts_facade = AccountsFacade([accounts.AuditLogObserver()], hash_password, verify_password)


@app.post("/auth/login")
def login(request: Request, data: LoginInput):
    enforce_rate_limit(request, "login", limit=10, window_seconds=300)
    email = str(data.email).lower()
    with db() as con:
        user = con.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        allowed = user and con.execute("SELECT 1 FROM user_branches WHERE user_id = ? AND branch_id = ?", (user["id"], data.branch_id)).fetchone()
        branch = con.execute("SELECT name FROM branches WHERE id = ? AND active = 1", (data.branch_id,)).fetchone()
        # Un rol suspendido o dado de baja bloquea el acceso de todos sus usuarios.
        role_ok = user and con.execute(
            "SELECT 1 FROM roles WHERE name = ? AND eliminado_at IS NULL AND estado_id = ?",
            (user["role"], accounts_facade.state_id(con, "ACTIVO")),
        ).fetchone()
        temp = con.execute(
            "SELECT temp_expires_at FROM password_requests WHERE email = ? AND temp_expires_at IS NOT NULL ORDER BY id DESC LIMIT 1",
            (email,),
        ).fetchone()
    temp_expired = False
    if temp and temp["temp_expires_at"]:
        try:
            expires = datetime.fromisoformat(temp["temp_expires_at"])
            if expires.tzinfo is None:
                expires = expires.replace(tzinfo=UTC)
            temp_expired = expires < datetime.now(UTC)
        except (TypeError, ValueError):
            temp_expired = True
    if not user or not user["active"] or not allowed or not branch or not role_ok or temp_expired or not verify_password(data.password, user["password_hash"]):
        register_rate_limit_hit(request, "login", 300)
        raise HTTPException(status_code=401, detail="Credenciales o sucursal inválidas")
    clear_rate_limit(request, "login")
    token = create_token(user["id"], data.branch_id, user["role"])
    return {"access_token": token, "user": {"id": user["id"], "full_name": user["full_name"], "email": user["email"], "role": user["role"]}, "branch": {"id": data.branch_id, "name": branch["name"]}}


@app.get("/auth/me")
def me(user: CurrentUser):
    with db() as con:
        branch = con.execute("SELECT id, name FROM branches WHERE id = ?", (user["branch_id"],)).fetchone()
    return {"user": {k: user[k] for k in ("id", "full_name", "email", "role")}, "active_branch": dict(branch)}


@app.get("/branches")
def branches(user: CurrentUser):
    with db() as con:
        rows = con.execute("SELECT b.id, b.name FROM branches b JOIN user_branches ub ON ub.branch_id=b.id WHERE ub.user_id=? AND b.active=1", (user["id"],)).fetchall()
    return [dict(row) for row in rows]


@app.get("/roles")
def roles(user: AdminUser):
    with db() as con:
        return [row["name"] for row in con.execute("SELECT name FROM roles WHERE eliminado_at IS NULL ORDER BY name")]


@app.get("/roles/catalogo")
def roles_catalogo(user: AdminUser):
    with db() as con:
        return accounts_facade.list_roles(con)


@app.get("/roles/{name}/usuarios")
def roles_usuarios(name: str, user: AdminUser):
    try:
        normalized = normalize_role_name(name)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})
    with db() as con:
        return accounts_facade.role_users(con, normalized)


@app.post("/roles", status_code=201)
def create_role(data: accounts.RoleCreate, user: AdminUser):
    with db() as con:
        try:
            return accounts_facade.create_role(con, data, user)
        except KeyError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})


@app.put("/roles/estado")
def change_role_status(data: accounts.RoleStatusChange, user: AdminUser):
    with db() as con:
        try:
            return accounts_facade.change_role_status(con, data, user)
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error.args[0]))
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})


@app.put("/roles/{name}")
def update_role(name: str, data: accounts.RoleUpdate, user: AdminUser):
    try:
        normalized = normalize_role_name(name)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})
    with db() as con:
        try:
            return accounts_facade.update_role(con, normalized, data, user)
        except KeyError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error.args[0]))
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})


@app.get("/estados")
def list_estados(user: AdminUser):
    with db() as con:
        return accounts_facade.list_states(con)


@app.post("/estados", status_code=201)
def create_estado(data: accounts.StateCreate, user: AdminUser):
    with db() as con:
        try:
            return accounts_facade.create_state(con, data, user)
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": str(error.args[0])})


@app.get("/users")
def list_users(user: AdminUser):
    with db() as con:
        rows = con.execute("SELECT id, email, full_name, role, active FROM users ORDER BY role, full_name").fetchall()
        result = []
        for row in rows:
            assignments = con.execute("SELECT branch_id FROM user_branches WHERE user_id=? ORDER BY branch_id", (row["id"],)).fetchall()
            result.append({**dict(row), "branch_ids": [item["branch_id"] for item in assignments]})
    return result


@app.post("/users", status_code=201)
def create_user(data: UserCreate, user: AdminUser):
    email = str(data.email).lower()
    with db() as con:
        if con.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": "Ya existe un usuario con ese correo"})
        role = con.execute("SELECT name, eliminado_at, estado_id FROM roles WHERE name = ?", (data.role,)).fetchone()
        if not role or role["eliminado_at"] is not None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "El rol seleccionado no existe o no está disponible"})
        role_active = con.execute("SELECT 1 FROM estados WHERE id = ? AND nombre = 'ACTIVO'", (role["estado_id"],)).fetchone()
        if not role_active:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "El rol seleccionado está suspendido"})
        valid = con.execute(f"SELECT id FROM branches WHERE id IN ({','.join('?' * len(data.branch_ids))}) AND active = 1", data.branch_ids).fetchall()
        if len(valid) != len(data.branch_ids):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Una o más sucursales no existen o están inactivas")
        cursor = con.execute("INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)", (email, data.full_name, hash_password(data.password), data.role))
        user_id = cursor.lastrowid
        for branch_id in data.branch_ids:
            con.execute("INSERT INTO user_branches (user_id, branch_id) VALUES (?, ?)", (user_id, branch_id))
        con.execute("INSERT INTO audit_log (at, actor_id, action, entity, entity_id, branch_id, detail) VALUES (?, ?, ?, ?, ?, ?, ?)", (now(), user["id"], "CREATE", "USER", user_id, user["branch_id"], json.dumps({"email": email, "role": data.role, "branch_ids": data.branch_ids})))
    return {"id": user_id, "email": email, "full_name": data.full_name, "role": data.role, "active": 1, "branch_ids": data.branch_ids}


@app.put("/users/password")
def reset_password(data: PasswordReset, user: AdminUser):
    email = str(data.email).lower()
    with db() as con:
        target = con.execute("SELECT id, email FROM users WHERE email = ?", (email,)).fetchone()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No existe un usuario con ese correo")
        con.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(data.password), target["id"]))
        # Una contraseña definitiva cancela cualquier caducidad de contraseña temporal.
        con.execute("UPDATE password_requests SET temp_expires_at = NULL WHERE email = ?", (email,))
        con.execute("INSERT INTO audit_log (at, actor_id, action, entity, entity_id, branch_id, detail) VALUES (?, ?, ?, ?, ?, ?, ?)", (now(), user["id"], "PASSWORD_RESET", "USER", target["id"], user["branch_id"], json.dumps({"email": email})))
    return {"message": f"Contraseña actualizada para {email}"}


@app.put("/users/{user_id}")
def update_user(user_id: int, data: UserUpdate, user: AdminUser):
    email = str(data.email).lower()
    with db() as con:
        target = con.execute("SELECT id, email, full_name, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No existe el usuario seleccionado")
        if con.execute("SELECT 1 FROM users WHERE email = ? AND id <> ?", (email, user_id)).fetchone():
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"message": "Ya existe un usuario con ese correo"})
        role = con.execute("SELECT name, eliminado_at, estado_id FROM roles WHERE name = ?", (data.role,)).fetchone()
        if not role or role["eliminado_at"] is not None:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "El rol seleccionado no existe o no está disponible"})
        role_active = con.execute("SELECT 1 FROM estados WHERE id = ? AND nombre = 'ACTIVO'", (role["estado_id"],)).fetchone()
        if not role_active:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "El rol seleccionado está suspendido"})
        valid = con.execute(f"SELECT id FROM branches WHERE id IN ({','.join('?' * len(data.branch_ids))}) AND active = 1", data.branch_ids).fetchall()
        if len(valid) != len(data.branch_ids):
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "Una o más sucursales no existen o están inactivas"})
        con.execute("UPDATE users SET full_name = ?, email = ?, role = ? WHERE id = ?", (data.full_name, email, data.role, user_id))
        con.execute("DELETE FROM user_branches WHERE user_id = ?", (user_id,))
        for branch_id in data.branch_ids:
            con.execute("INSERT INTO user_branches (user_id, branch_id) VALUES (?, ?)", (user_id, branch_id))
        con.execute("INSERT INTO audit_log (at, actor_id, action, entity, entity_id, branch_id, detail) VALUES (?, ?, ?, ?, ?, ?, ?)", (now(), user["id"], "UPDATE", "USER", user_id, user["branch_id"], json.dumps({"email": email, "role": data.role, "branch_ids": data.branch_ids})))
        row = con.execute("SELECT id, email, full_name, role, active FROM users WHERE id = ?", (user_id,)).fetchone()
        return {**dict(row), "branch_ids": data.branch_ids}


@app.put("/users/{user_id}/estado")
def change_user_status(user_id: int, data: UserStatusChange, user: AdminUser):
    if user_id == user["id"] and data.status == "SUSPENDIDO":
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": "No puede suspender su propia cuenta"})
    with db() as con:
        target = con.execute("SELECT id, email, full_name, active FROM users WHERE id = ?", (user_id,)).fetchone()
        if not target:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No existe el usuario seleccionado")
        active = 1 if data.status == "ACTIVO" else 0
        con.execute("UPDATE users SET active = ? WHERE id = ?", (active, user_id))
        con.execute("INSERT INTO audit_log (at, actor_id, action, entity, entity_id, branch_id, detail) VALUES (?, ?, ?, ?, ?, ?, ?)", (now(), user["id"], "STATUS_CHANGE", "USER", user_id, user["branch_id"], json.dumps({"status": data.status, "email": target["email"]})))
    return {"id": user_id, "status": data.status, "active": active}


@app.get("/clients")
def list_clients(user: StaffUser, search: str | None = None, solo_activos: bool = False):
    with db() as con:
        return client_facade.list_clients(con, user["branch_id"], search, solo_activos)


@app.put("/clients/{client_id}")
def update_client(client_id: int, data: ClientUpdate, user: StaffUser):
    with db() as con:
        try:
            return client_facade.update_client(con, client_id, data, user, user["branch_id"], now())
        except KeyError as error:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=error.args[0])
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error.args[0]))


@app.put("/clients/{client_id}/estado")
def change_client_status(client_id: int, data: ClientStatusChange, user: StaffUser):
    with db() as con:
        try:
            return client_facade.change_client_status(con, client_id, data, user, user["branch_id"], now())
        except LookupError as error:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error.args[0]))
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail={"message": str(error)})


@app.post("/clients/duplicate-check")
def duplicate_check(data: ClientRegistrationInput, user: StaffUser):
    facade = ClientRegistrationFacade([])
    with db() as con:
        row = facade.find_duplicate(con, data, user["branch_id"])
    return {"duplicate": bool(row), "client": dict(row) if row else None}


@app.post("/clients", status_code=201)
def create_client(data: ClientRegistrationInput, user: StaffUser):
    facade = ClientRegistrationFacade([AuditLogObserver()])
    with db() as con:
        result = facade.register(con, data, user, now())
    if "duplicate" in result:
        raise HTTPException(status_code=409, detail={"message": "Ya existe un cliente con el mismo nombre, correo o teléfono en la sucursal activa", "client": result["duplicate"]})
    return result["client"]

