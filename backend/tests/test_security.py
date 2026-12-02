"""Pruebas de regresión de seguridad.

Ejecutar desde backend: python -m unittest discover -s tests -v
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app.main as main

os.environ.setdefault("SEED_DEMO_USERS", "1")

PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        main.DB_PATH = Path(cls.temp_dir.name) / "security.db"
        main.init_db()
        cls.client = TestClient(main.app)

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def login(self, email="admin@taller.com", password="Admin123!", branch_id=1):
        response = self.client.post("/auth/login", json={"email": email, "password": password, "branch_id": branch_id})
        self.assertEqual(response.status_code, 200, response.text)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}, response.json()["access_token"]

    def vehicle_payload(self, vin="1HGCM82633A004352", plate="SEC-001-A", serial_number="SEC-0001"):
        return {
            "vin": vin, "plate": plate, "serial_number": serial_number,
            "brand": "Honda", "model": "Civic", "year": 2020, "version": "LX",
            "color": "Gris", "mileage": 1000,
        }

    def test_health_checks_database(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["database"], "ok")

    def test_password_recovery_is_generic_for_existing_and_unknown_accounts(self):
        existing = self.client.post("/auth/password-recovery", json={"email": "admin@taller.com"})
        unknown = self.client.post("/auth/password-recovery", json={"email": "nadie@example.com"})
        self.assertEqual(existing.status_code, 200)
        self.assertEqual(unknown.status_code, 200)
        self.assertEqual(existing.json(), unknown.json())
        self.assertNotIn("full_name", existing.json())
        self.assertNotIn("id", existing.json())

    def test_protected_roles_cannot_be_renamed_or_suspended(self):
        headers, _ = self.login()
        renamed = self.client.put("/roles/ADMINISTRADOR", json={"name": "ADMIN_RENOMBRADO"}, headers=headers)
        self.assertEqual(renamed.status_code, 409)
        suspended_client = self.client.put("/roles/estado", json={"name": "CLIENTE", "status": "SUSPENDIDO"}, headers=headers)
        self.assertEqual(suspended_client.status_code, 409)
        suspended_admin = self.client.put("/roles/estado", json={"name": "ADMINISTRADOR", "status": "SUSPENDIDO"}, headers=headers)
        self.assertEqual(suspended_admin.status_code, 409)

    def test_invalid_json_and_invalid_role_route_return_422(self):
        headers, _ = self.login()
        vehicle = self.client.post("/vehicles", data={"data": "{not-json"}, headers=headers)
        self.assertEqual(vehicle.status_code, 422)
        workshop = self.client.post("/workshops", data={"data": "{not-json"}, headers=headers)
        self.assertEqual(workshop.status_code, 422)
        role_users = self.client.get("/roles/1/usuarios", headers=headers)
        self.assertEqual(role_users.status_code, 422)

    def test_receptionist_cannot_edit_another_branch(self):
        headers, _ = self.login("recepcion@taller.com", "Recepcion123!", 1)
        payload = {
            "name": "Sucursal Norte", "rfc": "ABC010101ABC", "email": "norte@example.com",
            "street": "Calle Falsa", "exterior_number": "123", "postal_code": "01000",
            "localidad": "Centro", "entidad": "Ciudad de México", "entidad_code": "09",
            "municipio": "Cuauhtémoc",
        }
        response = self.client.put("/workshops/2", data={"data": json.dumps(payload)}, headers=headers)
        self.assertEqual(response.status_code, 403)

    def test_uploads_require_authentication(self):
        headers, token = self.login()
        response = self.client.post(
            "/vehicles",
            data={"data": json.dumps(self.vehicle_payload())},
            files={"photo": ("foto.png", PNG_BYTES, "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 201, response.text)
        stored_path = response.json()["photo_path"]
        self.addCleanup(main.remove_upload, stored_path)
        self.assertEqual(self.client.get(stored_path).status_code, 401)
        self.assertEqual(self.client.get(stored_path, params={"token": token}).status_code, 200)
        self.assertEqual(self.client.get(stored_path, headers=headers).status_code, 200)

    def test_invalid_image_content_is_rejected(self):
        headers, _ = self.login()
        payload = self.vehicle_payload("1HGCM82633A004353", "SEC-002-A", "SEC-0002")
        response = self.client.post(
            "/vehicles",
            data={"data": json.dumps(payload)},
            files={"photo": ("falsa.png", b"no soy una imagen", "image/png")},
            headers=headers,
        )
        self.assertEqual(response.status_code, 422)

    def test_removing_a_photo_deletes_the_file(self):
        headers, token = self.login()
        payload = self.vehicle_payload("1HGCM82633A004354", "SEC-003-A", "SEC-0003")
        created = self.client.post(
            "/vehicles",
            data={"data": json.dumps(payload)},
            files={"photo": ("foto.png", PNG_BYTES, "image/png")},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201, created.text)
        stored_path = created.json()["photo_path"]
        self.addCleanup(main.remove_upload, stored_path)
        updated = self.client.put(
            f"/vehicles/{created.json()['id']}",
            data={"data": json.dumps(payload), "keep_photos": "[]"},
            headers=headers,
        )
        self.assertEqual(updated.status_code, 200, updated.text)
        self.assertEqual(updated.json()["photos"], [])
        self.assertEqual(self.client.get(stored_path, params={"token": token}).status_code, 404)

    def test_expired_temporary_password_is_rejected_and_reset_clears_expiration(self):
        headers, _ = self.login()
        email = "temporal@example.com"
        created = self.client.post(
            "/users",
            json={"full_name": "Usuario Temporal", "email": email, "password": "Inicial123!", "role": "CLIENTE", "branch_ids": [1]},
            headers=headers,
        )
        self.assertEqual(created.status_code, 201, created.text)
        recovery = self.client.post("/auth/password-recovery", json={"email": email})
        self.assertEqual(recovery.status_code, 200)
        requests = self.client.get("/password-requests", headers=headers).json()
        request = next(item for item in requests if item["email"] == email and item["status"] == "PENDIENTE")
        delivered = self.client.post(f"/password-requests/{request['id']}/entregar", headers=headers)
        self.assertEqual(delivered.status_code, 200)
        temporary = delivered.json()["temporary_password"]
        with main.db() as con:
            con.execute("UPDATE password_requests SET temp_expires_at = ? WHERE id = ?", ("2000-01-01T00:00:00+00:00", request["id"]))
        expired = self.client.post("/auth/login", json={"email": email, "password": temporary, "branch_id": 1})
        self.assertEqual(expired.status_code, 401)
        reset = self.client.put("/users/password", json={"email": email, "password": "Definitiva123!"}, headers=headers)
        self.assertEqual(reset.status_code, 200)
        renewed = self.client.post("/auth/login", json={"email": email, "password": "Definitiva123!", "branch_id": 1})
        self.assertEqual(renewed.status_code, 200)

    def test_suspending_a_role_revokes_active_sessions(self):
        headers, _ = self.login()
        technician_headers, _ = self.login("tecnico@taller.com", "Tecnico123!", 1)
        self.assertEqual(self.client.get("/auth/me", headers=technician_headers).status_code, 200)
        try:
            suspended = self.client.put("/roles/estado", json={"name": "TECNICO_CONSULTOR", "status": "SUSPENDIDO"}, headers=headers)
            self.assertEqual(suspended.status_code, 200)
            self.assertEqual(self.client.get("/auth/me", headers=technician_headers).status_code, 401)
        finally:
            self.client.put("/roles/estado", json={"name": "TECNICO_CONSULTOR", "status": "ACTIVO"}, headers=headers)


if __name__ == "__main__":
    unittest.main()
