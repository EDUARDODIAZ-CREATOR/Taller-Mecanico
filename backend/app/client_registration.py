"""Módulo de registro de clientes.

La fachada concentra la operación transaccional; los observadores reaccionan al
evento creado sin acoplar el alta con la bitácora.
"""
from dataclasses import dataclass
import json
import re
import sqlite3
from typing import Protocol

from pydantic import BaseModel, EmailStr, Field, field_validator


def normalize_text(value: str) -> str:
    return " ".join(value.strip().split())


def normalize_name(value: str) -> str:
    value = normalize_text(value)
    if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+", value):
        raise ValueError("Sólo se permiten letras, espacios, apóstrofes, puntos o guiones")
    return value.title()


def normalize_phone(value: str | None) -> str | None:
    if not value:
        return None
    digits = re.sub(r"\D", "", value)
    if not 10 <= len(digits) <= 15:
        raise ValueError("El teléfono debe tener entre 10 y 15 dígitos")
    return digits


class ClientRegistrationInput(BaseModel):
    given_names: str = Field(min_length=2, max_length=80)
    paternal_surname: str = Field(min_length=2, max_length=80)
    maternal_surname: str = Field(min_length=2, max_length=80)
    primary_email: EmailStr
    alternative_email: EmailStr | None = None
    primary_phone: str = Field(min_length=10, max_length=25)
    alternative_phone: str | None = Field(default=None, max_length=25)
    state: str = Field(min_length=2, max_length=80)
    municipality: str = Field(min_length=2, max_length=80)
    city: str = Field(min_length=2, max_length=80)
    neighborhood: str = Field(min_length=2, max_length=100)
    street: str = Field(min_length=2, max_length=120)
    exterior_number: str = Field(min_length=1, max_length=20)

    @field_validator("given_names", "paternal_surname", "maternal_surname")
    @classmethod
    def normalize_person_names(cls, value: str) -> str:
        return normalize_name(value)

    @field_validator("state", "municipality", "city", "neighborhood", "street", "exterior_number")
    @classmethod
    def normalize_address(cls, value: str) -> str:
        value = normalize_text(value)
        if not value:
            raise ValueError("El dato de domicilio es obligatorio")
        return value.title()

    @field_validator("primary_phone", "alternative_phone")
    @classmethod
    def normalize_phones(cls, value: str | None) -> str | None:
        return normalize_phone(value)

    @field_validator("primary_email", "alternative_email")
    @classmethod
    def normalize_emails(cls, value: EmailStr | None) -> str | None:
        return str(value).lower() if value else None

    @field_validator("alternative_email", mode="before")
    @classmethod
    def blank_alternative_email(cls, value):
        return None if value is None or (isinstance(value, str) and not value.strip()) else value

    @field_validator("alternative_phone", mode="before")
    @classmethod
    def blank_alternative_phone(cls, value):
        return None if value is None or (isinstance(value, str) and not value.strip()) else value

    @property
    def full_name(self) -> str:
        return f"{self.given_names} {self.paternal_surname} {self.maternal_surname}"

    @property
    def normalized_name(self) -> str:
        return self.full_name.casefold()


class ClientUpdate(ClientRegistrationInput):
    """Mismos datos del alta; el cliente solo se edita dentro de su sucursal."""


class ClientStatusChange(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def valid_status(cls, value: str) -> str:
        value = normalize_text(value).upper()
        if value not in {"ACTIVO", "SUSPENDIDO"}:
            raise ValueError("El estado debe ser ACTIVO o SUSPENDIDO")
        return value


@dataclass(frozen=True)
class ClientCreatedEvent:
    client_id: int
    branch_id: int
    actor_id: int
    actor_name: str
    client_name: str
    primary_email: str
    occurred_at: str
    action: str = "CREATE"
    detail: dict | None = None


class ClientCreatedObserver(Protocol):
    def notify(self, connection: sqlite3.Connection, event: ClientCreatedEvent) -> None: ...


class AuditLogObserver:
    """Observer que persiste la bitácora exigida para cada cliente creado."""

    def notify(self, connection: sqlite3.Connection, event: ClientCreatedEvent) -> None:
        detalle = event.detail if event.detail is not None else {"primary_email": event.primary_email}
        connection.execute(
            """INSERT INTO audit_log
               (at, actor_id, actor_name, subject_name, action, entity, entity_id, branch_id, detail)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                event.occurred_at,
                event.actor_id,
                event.actor_name,
                event.client_name,
                event.action,
                "CLIENT",
                event.client_id,
                event.branch_id,
                json.dumps(detalle, ensure_ascii=False),
            ),
        )


class ClientRegistrationFacade:
    """Fachada de creación: duplicados, persistencia y publicación de eventos."""

    def __init__(self, observers: list[ClientCreatedObserver]):
        self._observers = observers

    def _publish(self, connection: sqlite3.Connection, event: ClientCreatedEvent) -> None:
        for observer in self._observers:
            observer.notify(connection, event)

    def find_duplicate(self, connection: sqlite3.Connection, data: ClientRegistrationInput, branch_id: int):
        return connection.execute(
            """SELECT id, full_name, primary_email, primary_phone FROM clients
               WHERE branch_id = ?
                 AND (normalized_name = ? OR primary_email = ? OR primary_phone = ?)
               LIMIT 1""",
            (branch_id, data.normalized_name, data.primary_email, data.primary_phone),
        ).fetchone()

    def list_clients(self, connection: sqlite3.Connection, branch_id: int, search: str | None = None, only_active: bool = False) -> list[dict]:
        clauses = ["c.branch_id = ?", "c.eliminado_at IS NULL"]
        params: list = [branch_id]
        if only_active:
            clauses.append("c.estado_id = (SELECT id FROM estados WHERE nombre = 'ACTIVO')")
        if search and search.strip():
            term = f"%{search.strip()}%"
            clauses.append("(c.full_name LIKE ? OR c.primary_email LIKE ? OR c.primary_phone LIKE ?)")
            params += [term, term, term]
        rows = connection.execute(
            f"""SELECT c.id, c.first_names AS given_names, c.paternal_surname, c.maternal_surname, c.full_name,
                       c.primary_email, c.alternative_email, c.primary_phone, c.alternative_phone,
                       c.address_state AS state, c.municipality, c.city, c.neighborhood, c.street, c.exterior_number,
                       c.created_at, c.actualizado_at, e.nombre AS status,
                       (SELECT u.full_name FROM users u WHERE u.id = c.created_by) AS created_by_name
                FROM clients c JOIN estados e ON e.id = c.estado_id
                WHERE {' AND '.join(clauses)}
                ORDER BY c.id DESC""",
            params,
        ).fetchall()
        return [dict(row) for row in rows]

    def find_client(self, connection: sqlite3.Connection, client_id: int, branch_id: int):
        return connection.execute(
            "SELECT * FROM clients WHERE id = ? AND branch_id = ? AND eliminado_at IS NULL",
            (client_id, branch_id),
        ).fetchone()

    def update_client(self, connection: sqlite3.Connection, client_id: int, data: ClientUpdate, actor: dict, branch_id: int, occurred_at: str) -> dict:
        current = self.find_client(connection, client_id, branch_id)
        if not current:
            raise LookupError(f"No existe el cliente {client_id} en la sucursal activa")
        normalized = data.normalized_name
        conflict = connection.execute(
            "SELECT id, full_name FROM clients WHERE branch_id = ? AND normalized_name = ? AND id <> ? AND eliminado_at IS NULL",
            (branch_id, normalized, client_id),
        ).fetchone()
        if conflict:
            raise KeyError({"message": "Ya existe otro cliente con ese nombre en la sucursal activa", "client": dict(conflict)})
        connection.execute(
            """UPDATE clients SET full_name = ?, normalized_name = ?, first_names = ?, paternal_surname = ?, maternal_surname = ?,
                                    primary_email = ?, alternative_email = ?, primary_phone = ?, alternative_phone = ?,
                                    address_state = ?, municipality = ?, city = ?, neighborhood = ?, street = ?, exterior_number = ?,
                                    actualizado_at = ?
               WHERE id = ?""",
            (data.full_name, normalized, data.given_names, data.paternal_surname, data.maternal_surname,
             data.primary_email, data.alternative_email, data.primary_phone, data.alternative_phone,
             data.state, data.municipality, data.city, data.neighborhood, data.street, data.exterior_number,
             occurred_at, client_id),
        )
        row = connection.execute(
            "SELECT id, full_name, primary_email, primary_phone, actualizado_at FROM clients WHERE id = ?", (client_id,)
        ).fetchone()
        self._publish(
            connection,
            ClientCreatedEvent(client_id, branch_id, actor["id"], actor["full_name"], data.full_name, data.primary_email, occurred_at, "UPDATE", {"from": current["full_name"], "to": data.full_name}),
        )
        return dict(row)

    def change_client_status(self, connection: sqlite3.Connection, client_id: int, data: ClientStatusChange, actor: dict, branch_id: int, occurred_at: str) -> dict:
        current = self.find_client(connection, client_id, branch_id)
        if not current:
            raise LookupError(f"No existe el cliente {client_id} en la sucursal activa")
        estado = connection.execute("SELECT id FROM estados WHERE nombre = ?", (data.status,)).fetchone()
        if not estado:
            raise ValueError(f"El estado {data.status} no está en el catálogo")
        connection.execute("UPDATE clients SET estado_id = ?, actualizado_at = ? WHERE id = ?", (estado[0], occurred_at, client_id))
        self._publish(
            connection,
            ClientCreatedEvent(client_id, branch_id, actor["id"], actor["full_name"], current["full_name"], current["primary_email"] or "", occurred_at, "STATUS_CHANGE", {"status": data.status}),
        )
        return {"id": client_id, "status": data.status}

    def register(self, connection: sqlite3.Connection, data: ClientRegistrationInput, actor: dict, occurred_at: str) -> dict:
        duplicate = self.find_duplicate(connection, data, actor["branch_id"])
        if duplicate:
            return {"duplicate": dict(duplicate)}
        cursor = connection.execute(
            """INSERT INTO clients
               (branch_id, full_name, normalized_name, first_names, paternal_surname, maternal_surname,
                primary_email, alternative_email, primary_phone, alternative_phone, address_state,
                municipality, city, neighborhood, street, exterior_number, created_at, created_by, estado_id, actualizado_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                       (SELECT id FROM estados WHERE nombre = 'ACTIVO'), ?)""",
            (
                actor["branch_id"], data.full_name, data.normalized_name,
                data.given_names, data.paternal_surname, data.maternal_surname,
                data.primary_email, data.alternative_email, data.primary_phone, data.alternative_phone,
                data.state, data.municipality, data.city, data.neighborhood, data.street,
                data.exterior_number, occurred_at, actor["id"], occurred_at,
            ),
        )
        event = ClientCreatedEvent(
            client_id=cursor.lastrowid, branch_id=actor["branch_id"], actor_id=actor["id"],
            actor_name=actor["full_name"], client_name=data.full_name,
            primary_email=data.primary_email, occurred_at=occurred_at,
        )
        for observer in self._observers:
            observer.notify(connection, event)
        client = connection.execute(
            "SELECT id, full_name, primary_email, primary_phone, created_at FROM clients WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return {"client": dict(client)}
