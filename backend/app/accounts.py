"""Módulo de administración de cuentas y roles.

Fachada (patrón estructural) sobre el catálogo de roles, los usuarios y los
solicitudes de recuperación de contraseña. Los observadores publican la
bitácora sin acoplar los endpoints.
"""
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import json
import re
import sqlite3

from pydantic import BaseModel, EmailStr, Field, field_validator

ACTIVE_ROLE = "ACTIVO"
SUSPENDED_ROLE = "SUSPENDIDO"
PENDING_REQUEST = "PENDIENTE"
DELIVERED_REQUEST = "ENTREGADO"
TEMP_PASSWORD_MINUTES = 60
# Roles del sistema: no pueden renombrarse ni suspenderse porque gobiernan el acceso.
PROTECTED_ROLES = {"ADMINISTRADOR", "CLIENTE"}
RECOVERY_GENERIC_RESPONSE = {
    "status": "received",
    "message": "Si la cuenta existe, un administrador la atenderá.",
}


def normalize_text(value: str) -> str:
    return " ".join(value.strip().split())


def normalize_role_name(value: str) -> str:
    value = normalize_text(value).upper()
    if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,39}", value):
        raise ValueError("El rol debe iniciar con letra y sólo admite letras mayúsculas, números y guiones bajos")
    return value


class RoleCreate(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    description: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return normalize_role_name(value)

    @field_validator("description")
    @classmethod
    def valid_description(cls, value: str | None) -> str | None:
        return normalize_text(value) if value else None


class RoleUpdate(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    description: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return normalize_role_name(value)

    @field_validator("description")
    @classmethod
    def valid_description(cls, value: str | None) -> str | None:
        return normalize_text(value) if value else ""


class RoleStatusChange(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    status: str

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        return normalize_role_name(value)

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        value = normalize_text(value).upper()
        if value not in {ACTIVE_ROLE, SUSPENDED_ROLE}:
            raise ValueError(f"El estado debe ser {ACTIVE_ROLE} o {SUSPENDED_ROLE}")
        return value


class StateCreate(BaseModel):
    name: str = Field(min_length=3, max_length=40)
    description: str | None = Field(default=None, max_length=200)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = normalize_text(value).upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9_]{2,39}", value):
            raise ValueError("El estado debe iniciar con letra y sólo admite letras mayúsculas, números y guiones bajos")
        return value

    @field_validator("description")
    @classmethod
    def valid_description(cls, value: str | None) -> str | None:
        return normalize_text(value) if value else None


class PublicRegistration(BaseModel):
    full_name: str = Field(min_length=3, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("full_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = normalize_text(value)
        if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+", value):
            raise ValueError("El nombre sólo puede contener letras, espacios, apóstrofes, puntos o guiones")
        return value.title()


class PasswordRecovery(BaseModel):
    email: EmailStr


@dataclass(frozen=True)
class AccountsEvent:
    action: str
    entity: str
    entity_id: int | None
    branch_id: int | None
    actor_id: int | None
    actor_name: str | None
    subject_name: str | None
    detail: dict
    occurred_at: str


class AccountsObserver:
    def notify(self, connection: sqlite3.Connection, event: AccountsEvent) -> None: ...


class AuditLogObserver:
    def notify(self, connection: sqlite3.Connection, event: AccountsEvent) -> None:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(audit_log)")}
        extra = [name for name in ("actor_name", "subject_name") if name in columns]
        fields = ["at", "actor_id", *extra, "action", "entity", "entity_id", "branch_id", "detail"]
        values = [event.occurred_at, event.actor_id]
        values.extend([event.actor_name] if "actor_name" in extra else [])
        values.extend([event.subject_name] if "subject_name" in extra else [])
        values.extend([event.action, event.entity, event.entity_id, event.branch_id, json.dumps(event.detail, ensure_ascii=False)])
        placeholders = ", ".join("?" * len(fields))
        connection.execute(f"INSERT INTO audit_log ({', '.join(fields)}) VALUES ({placeholders})", values)


def temporary_password() -> str:
    import secrets
    import string

    alphabet = string.ascii_letters + string.digits
    while True:
        candidate = "Tmp" + "".join(secrets.choice(alphabet) for _ in range(8))
        if any(c.isdigit() for c in candidate) and any(c.isupper() for c in candidate) and any(c.islower() for c in candidate):
            return candidate


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


class AccountsFacade:
    def __init__(self, observers: list[AccountsObserver], hash_password, verify_password, role_of: str = "CLIENTE"):
        self._observers = observers
        self._hash = hash_password
        self._verify = verify_password
        self._public_role = role_of

    def publish(self, connection: sqlite3.Connection, action: str, entity: str, entity_id: int | None, actor: dict | None, subject: str | None, detail: dict) -> None:
        event = AccountsEvent(action, entity, entity_id, (actor or {}).get("branch_id"), (actor or {}).get("id"), (actor or {}).get("full_name"), subject, detail, utc_now())
        for observer in self._observers:
            observer.notify(connection, event)

    def state_id(self, connection: sqlite3.Connection, name: str) -> int:
        row = connection.execute("SELECT id FROM estados WHERE nombre = ?", (name,)).fetchone()
        return int(row[0])

    def list_states(self, connection: sqlite3.Connection) -> list[dict]:
        rows = connection.execute("SELECT id, nombre, descripcion, created_at FROM estados ORDER BY id").fetchall()
        return [{"id": r[0], "name": r[1], "description": r[2], "created_at": r[3]} for r in rows]

    def create_state(self, connection: sqlite3.Connection, data: StateCreate, actor: dict) -> dict:
        if connection.execute("SELECT 1 FROM estados WHERE nombre = ?", (data.name,)).fetchone():
            raise ValueError(f"Ya existe el estado {data.name}")
        cursor = connection.execute("INSERT INTO estados (nombre, descripcion, created_at) VALUES (?, ?, ?)", (data.name, data.description, utc_now()))
        self.publish(connection, "CREATE", "STATE", cursor.lastrowid, actor, data.name, {"name": data.name})
        return {"id": cursor.lastrowid, "name": data.name, "description": data.description}

    def list_roles(self, connection: sqlite3.Connection) -> list[dict]:
        rows = connection.execute(
            """SELECT r.name, r.description, r.created_at, r.actualizado_at, r.eliminado_at,
                      e.nombre AS status,
                      (SELECT COUNT(*) FROM users u WHERE u.role = r.name) AS users_count
               FROM roles r JOIN estados e ON e.id = r.estado_id
               ORDER BY r.name"""
        ).fetchall()
        return [
            {
                "name": r[0],
                "description": r[1],
                "created_at": r[2],
                "updated_at": r[3],
                "deleted": r[4] is not None,
                "status": r[5],
                "active": r[5] == ACTIVE_ROLE,
                "users_count": r[6],
            }
            for r in rows
        ]

    def role_users(self, connection: sqlite3.Connection, name: str) -> dict:
        assigned = connection.execute(
            "SELECT id, full_name, email, active FROM users WHERE role = ? ORDER BY full_name", (name,)
        ).fetchall()
        available = connection.execute(
            "SELECT id, full_name, email FROM users WHERE role <> ? ORDER BY full_name", (name,)
        ).fetchall()
        return {
            "assigned": [{"id": r[0], "full_name": r[1], "email": r[2], "active": r[3]} for r in assigned],
            "available": [{"id": r[0], "full_name": r[1], "email": r[2]} for r in available],
        }

    def create_role(self, connection: sqlite3.Connection, data: RoleCreate, actor: dict) -> dict:
        if connection.execute("SELECT 1 FROM roles WHERE name = ?", (data.name,)).fetchone():
            raise KeyError(f"Ya existe un rol con el nombre {data.name}")
        stamp = utc_now()
        connection.execute(
            "INSERT INTO roles (name, description, estado_id, created_at, actualizado_at) VALUES (?, ?, ?, ?, ?)",
            (data.name, data.description, self.state_id(connection, ACTIVE_ROLE), stamp, stamp),
        )
        self.publish(connection, "CREATE", "ROLE", None, actor, data.name, {"name": data.name})
        return {"name": data.name, "description": data.description, "status": ACTIVE_ROLE, "active": True, "deleted": False, "created_at": stamp, "updated_at": stamp, "users_count": 0}

    def update_role(self, connection: sqlite3.Connection, current: str, data: RoleUpdate, actor: dict) -> dict:
        row = connection.execute("SELECT name FROM roles WHERE name = ? AND eliminado_at IS NULL", (current,)).fetchone()
        if not row:
            raise LookupError(f"No existe el rol activo {current}")
        if current in PROTECTED_ROLES and data.name != current:
            raise ValueError(f"El rol {current} es del sistema y no puede renombrarse")
        if data.name != current and connection.execute("SELECT 1 FROM roles WHERE name = ?", (data.name,)).fetchone():
            raise KeyError(f"Ya existe un rol con el nombre {data.name}")
        stamp = utc_now()
        connection.execute("UPDATE roles SET name = ?, description = ?, actualizado_at = ? WHERE name = ?", (data.name, data.description, stamp, current))
        affected = connection.execute("SELECT COUNT(*) FROM users WHERE role = ?", (data.name,)).fetchone()[0]
        self.publish(connection, "UPDATE", "ROLE", None, actor, data.name, {"from": current, "to": data.name, "users_followed": affected})
        return {"name": data.name, "description": data.description, "updated_at": stamp, "users_count": affected}

    def change_role_status(self, connection: sqlite3.Connection, data: RoleStatusChange, actor: dict) -> dict:
        row = connection.execute("SELECT name FROM roles WHERE name = ? AND eliminado_at IS NULL", (data.name,)).fetchone()
        if not row:
            raise LookupError(f"No existe el rol activo {data.name}")
        if data.name in PROTECTED_ROLES and data.status == SUSPENDED_ROLE:
            raise ValueError(f"El rol {data.name} es del sistema y no puede suspenderse")
        stamp = utc_now()
        connection.execute("UPDATE roles SET estado_id = ?, actualizado_at = ? WHERE name = ?", (self.state_id(connection, data.status), stamp, data.name))
        self.publish(connection, "STATUS_CHANGE", "ROLE", None, actor, data.name, {"status": data.status})
        return {"name": data.name, "status": data.status}

    def register_public_user(self, connection: sqlite3.Connection, data: PublicRegistration) -> dict:
        email = str(data.email).lower()
        if connection.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            raise KeyError("Ya existe un usuario con ese correo")
        if connection.execute("SELECT 1 FROM roles WHERE name = ? AND eliminado_at IS NULL", (self._public_role,)).fetchone() is None:
            raise ValueError("El rol de registro público no está disponible")
        branch = connection.execute("SELECT id FROM branches WHERE active = 1 ORDER BY id LIMIT 1").fetchone()
        if not branch:
            raise ValueError("No hay sucursales activas")
        stamp = utc_now()
        cursor = connection.execute("INSERT INTO users (email, full_name, password_hash, role) VALUES (?, ?, ?, ?)", (email, data.full_name, self._hash(data.password), self._public_role))
        connection.execute("INSERT INTO user_branches (user_id, branch_id) VALUES (?, ?)", (cursor.lastrowid, branch[0]))
        self.publish(connection, "CREATE", "USER", cursor.lastrowid, None, data.full_name, {"email": email, "role": self._public_role, "origin": "registro_publico"})
        return {"id": cursor.lastrowid, "full_name": data.full_name, "email": email, "role": self._public_role}

    def request_password_recovery(self, connection: sqlite3.Connection, email: str) -> dict:
        email = email.lower()
        user = connection.execute("SELECT id, full_name FROM users WHERE email = ?", (email,)).fetchone()
        # Respuesta uniforme: no revela si la cuenta existe ni datos personales.
        if user:
            pending = connection.execute("SELECT id FROM password_requests WHERE email = ? AND estado_id = (SELECT id FROM estados WHERE nombre = ?)", (email, PENDING_REQUEST)).fetchone()
            if not pending:
                cursor = connection.execute("INSERT INTO password_requests (email, estado_id, requested_at) VALUES (?, ?, ?)", (email, self.state_id(connection, PENDING_REQUEST), utc_now()))
                self.publish(connection, "REQUEST", "PASSWORD_REQUEST", cursor.lastrowid, None, user[1], {"email": email})
        return dict(RECOVERY_GENERIC_RESPONSE)

    def list_password_requests(self, connection: sqlite3.Connection) -> list[dict]:
        rows = connection.execute(
            """SELECT p.id, p.email, p.requested_at, e.nombre AS status, u.full_name
               FROM password_requests p
               JOIN estados e ON e.id = p.estado_id
               LEFT JOIN users u ON u.email = p.email
               ORDER BY CASE e.nombre WHEN 'PENDIENTE' THEN 0 ELSE 1 END, p.id DESC"""
        ).fetchall()
        return [{"id": r[0], "email": r[1], "requested_at": r[2], "status": r[3], "full_name": r[4]} for r in rows]

    def deliver_temporary_password(self, connection: sqlite3.Connection, request_id: int, actor: dict) -> dict:
        row = connection.execute(
            """SELECT p.id, p.email, u.id AS user_id, u.full_name
               FROM password_requests p JOIN users u ON u.email = p.email
               WHERE p.id = ? AND p.estado_id = (SELECT id FROM estados WHERE nombre = ?)""",
            (request_id, PENDING_REQUEST),
        ).fetchone()
        if not row:
            raise LookupError("No hay una solicitud pendiente con ese identificador")
        secret = temporary_password()
        stamp = utc_now()
        expires = (datetime.now(UTC) + timedelta(minutes=TEMP_PASSWORD_MINUTES)).isoformat()
        connection.execute("UPDATE users SET password_hash = ? WHERE id = ?", (self._hash(secret), row[2]))
        connection.execute(
            "UPDATE password_requests SET estado_id = ?, delivered_at = ?, delivered_by = ?, temp_expires_at = ? WHERE id = ?",
            (self.state_id(connection, DELIVERED_REQUEST), stamp, actor["id"], expires, request_id),
        )
        self.publish(connection, "DELIVER", "PASSWORD_REQUEST", request_id, actor, row[3], {"email": row[1], "expires_at": expires})
        return {"email": row[1], "full_name": row[3], "temporary_password": secret, "expires_at": expires}