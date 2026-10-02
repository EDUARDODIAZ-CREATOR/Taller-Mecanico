import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field, field_validator

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "taller.db"
JWT_SECRET = os.getenv("TALLER_JWT_SECRET", "cambiar-esta-clave-en-produccion")
TOKEN_MINUTES = 60
ROLES = {"ADMINISTRADOR", "RECEPCIONISTA", "TECNICO_CONSULTOR", "CLIENTE", "SISTEMA"}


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


class LoginInput(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    branch_id: int = Field(gt=0)


class ClientInput(BaseModel):
    full_name: str = Field(min_length=3, max_length=160)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=25)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("full_name")
    @classmethod
    def valid_name(cls, value: str) -> str:
        value = normalize_text(value)
        if not re.fullmatch(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ' .-]+", value):
            raise ValueError("El nombre sólo puede contener letras, espacios, apóstrofes, puntos o guiones")
        return value.title()

    @field_validator("phone")
    @classmethod
    def valid_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value)

    @field_validator("notes")
    @classmethod
    def clean_notes(cls, value: str | None) -> str | None:
        return normalize_text(value) if value else None


class BranchChoice(BaseModel):
    branch_id: int = Field(gt=0)


app = FastAPI(title="Taller Mecánico API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"], allow_credentials=False, allow_methods=["*"], allow_headers=["*"])


def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS branches (id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, full_name TEXT NOT NULL, password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('ADMINISTRADOR','RECEPCIONISTA','TECNICO_CONSULTOR','CLIENTE','SISTEMA')), active INTEGER NOT NULL DEFAULT 1);
        CREATE TABLE IF NOT EXISTS user_branches (user_id INTEGER NOT NULL, branch_id INTEGER NOT NULL, PRIMARY KEY(user_id, branch_id), FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(branch_id) REFERENCES branches(id));
        CREATE TABLE IF NOT EXISTS clients (id INTEGER PRIMARY KEY, branch_id INTEGER NOT NULL, full_name TEXT NOT NULL, normalized_name TEXT NOT NULL, email TEXT, phone TEXT, notes TEXT, created_at TEXT NOT NULL, created_by INTEGER NOT NULL, UNIQUE(branch_id, normalized_name), FOREIGN KEY(branch_id) REFERENCES branches(id), FOREIGN KEY(created_by) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS audit_log (id INTEGER PRIMARY KEY, at TEXT NOT NULL, actor_id INTEGER, action TEXT NOT NULL, entity TEXT NOT NULL, entity_id INTEGER, branch_id INTEGER, detail TEXT NOT NULL);
        """)
        con.execute("INSERT OR IGNORE INTO branches (id, name) VALUES (1, 'Matriz Centro')")
        con.execute("INSERT OR IGNORE INTO branches (id, name) VALUES (2, 'Sucursal Norte')")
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
    if not user or not user["active"] or not authorized:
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


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/login")
def login(data: LoginInput):
    with db() as con:
        user = con.execute("SELECT * FROM users WHERE email = ?", (str(data.email).lower(),)).fetchone()
        allowed = user and con.execute("SELECT 1 FROM user_branches WHERE user_id = ? AND branch_id = ?", (user["id"], data.branch_id)).fetchone()
        branch = con.execute("SELECT name FROM branches WHERE id = ? AND active = 1", (data.branch_id,)).fetchone()
    if not user or not user["active"] or not allowed or not branch or not verify_password(data.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Credenciales o sucursal inválidas")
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


@app.post("/clients/duplicate-check")
def duplicate_check(data: ClientInput, user: StaffUser):
    normalized = data.full_name.casefold()
    with db() as con:
        row = con.execute("SELECT id, full_name, email, phone FROM clients WHERE branch_id=? AND normalized_name=?", (user["branch_id"], normalized)).fetchone()
    return {"duplicate": bool(row), "client": dict(row) if row else None}


@app.post("/clients", status_code=201)
def create_client(data: ClientInput, user: StaffUser):
    normalized = data.full_name.casefold()
    with db() as con:
        duplicate = con.execute("SELECT id, full_name FROM clients WHERE branch_id=? AND normalized_name=?", (user["branch_id"], normalized)).fetchone()
        if duplicate:
            raise HTTPException(status_code=409, detail={"message": "Ya existe un cliente con ese nombre en la sucursal activa", "client": dict(duplicate)})
        cursor = con.execute("INSERT INTO clients (branch_id, full_name, normalized_name, email, phone, notes, created_at, created_by) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (user["branch_id"], data.full_name, normalized, str(data.email).lower() if data.email else None, data.phone, data.notes, now(), user["id"]))
        client_id = cursor.lastrowid
        con.execute("INSERT INTO audit_log (at, actor_id, action, entity, entity_id, branch_id, detail) VALUES (?, ?, ?, ?, ?, ?, ?)", (now(), user["id"], "CREATE", "CLIENT", client_id, user["branch_id"], json.dumps({"full_name": data.full_name, "email": str(data.email) if data.email else None})))
        client = con.execute("SELECT id, full_name, email, phone, notes, created_at FROM clients WHERE id=?", (client_id,)).fetchone()
    return dict(client)

