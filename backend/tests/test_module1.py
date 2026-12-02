"""Pruebas funcionales de autenticación y registro de clientes.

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


class ModuleOneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.TemporaryDirectory()
        main.DB_PATH = Path(cls.temp_dir.name) / "test.db"
        main.init_db()
        cls.client = TestClient(main.app)

    @classmethod
    def tearDownClass(cls):
        cls.temp_dir.cleanup()

    def login(self, email="admin@taller.com", password="Admin123!", branch_id=1):
        response = self.client.post("/auth/login", json={"email": email, "password": password, "branch_id": branch_id})
        self.assertEqual(response.status_code, 200)
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    def test_login_rejects_bad_password(self):
        response = self.client.post("/auth/login", json={"email": "admin@taller.com", "password": "incorrecta", "branch_id": 1})
        self.assertEqual(response.status_code, 401)

    def test_reception_cannot_enter_unauthorized_branch(self):
        response = self.client.post("/auth/login", json={"email": "recepcion@taller.com", "password": "Recepcion123!", "branch_id": 2})
        self.assertEqual(response.status_code, 401)

    def client_payload(self, primary_email="ANA@EXAMPLE.COM", given_names="  ana   maría "):
        return {
            "given_names": given_names, "paternal_surname": " pérez ", "maternal_surname": " lópez ",
            "primary_email": primary_email, "alternative_email": "ana.alt@example.com",
            "primary_phone": "+52 (55) 1234-5678", "alternative_phone": "55 7654 3210",
            "state": "ciudad de méxico", "municipality": "benito juárez", "city": "ciudad de méxico",
            "neighborhood": "narvarte", "street": "avenida universidad", "exterior_number": " 125-A ",
        }

    def test_registers_full_client_and_prevents_duplicate(self):
        headers = self.login()
        payload = self.client_payload()
        created = self.client.post("/clients", json=payload, headers=headers)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["full_name"], "Ana María Pérez López")
        self.assertEqual(created.json()["primary_phone"], "525512345678")
        check = self.client.post("/clients/duplicate-check", json=payload, headers=headers)
        self.assertEqual(check.status_code, 200)
        self.assertTrue(check.json()["duplicate"])
        duplicate = self.client.post("/clients", json=payload, headers=headers)
        self.assertEqual(duplicate.status_code, 409)

    def test_backend_rejects_invalid_phone(self):
        payload = self.client_payload()
        payload["primary_phone"] = "123"
        response = self.client.post("/clients", json=payload, headers=self.login())
        self.assertEqual(response.status_code, 422)

    def test_registration_creates_complete_audit_entry(self):
        payload = self.client_payload("auditoria@example.com", "Beatriz")
        payload["primary_phone"] = "55 8888 7777"
        response = self.client.post("/clients", json=payload, headers=self.login())
        self.assertEqual(response.status_code, 201)
        with main.db() as con:
            audit = con.execute("SELECT at, actor_id, actor_name, subject_name, action FROM audit_log WHERE entity_id = ?", (response.json()["id"],)).fetchone()
        self.assertIsNotNone(audit)
        self.assertEqual(audit["action"], "CREATE")
        self.assertEqual(audit["actor_name"], "Administrador General")
        self.assertEqual(audit["subject_name"], "Beatriz Pérez López")

    def test_client_role_cannot_register_client(self):
        headers = self.login("cliente@taller.com", "Cliente123!", 1)
        response = self.client.post("/clients", json=self.client_payload(), headers=headers)
        self.assertEqual(response.status_code, 403)

    def vehicle_payload(self, vin="3HGB4C5A1NT123456", plate="ABC-123-D", serial_number="NIS-123456"):
        return {
            "vin": vin, "plate": plate, "serial_number": serial_number,
            "brand": "Nissan", "model": "Versa", "year": 2024, "version": "Advance",
            "color": "Blanco", "mileage": 15200,
        }

    def test_staff_can_update_complete_vehicle_and_audits_change(self):
        headers = self.login()
        payload = self.vehicle_payload("3HGB4C5A1NT123457", "DEF-456-E", "NIS-123457")
        created = self.client.post("/vehicles", data={"data": json.dumps(payload)}, headers=headers)
        self.assertEqual(created.status_code, 201)
        vehicle_id = created.json()["id"]
        updated_payload = payload.copy()
        updated_payload.update({"color": "Rojo", "mileage": 16450})
        updated = self.client.put(f"/vehicles/{vehicle_id}", data={"data": json.dumps(updated_payload)}, headers=headers)
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()["color"], "Rojo")
        self.assertEqual(updated.json()["mileage"], 16450)
        with main.db() as con:
            audit = con.execute("SELECT action, actor_name FROM audit_log WHERE entity = 'VEHICLE' AND entity_id = ? ORDER BY id DESC LIMIT 1", (vehicle_id,)).fetchone()
        self.assertEqual(audit["action"], "UPDATE")
        self.assertEqual(audit["actor_name"], "Administrador General")

    def test_vehicle_update_requires_all_main_data_and_staff_role(self):
        headers = self.login()
        payload = self.vehicle_payload("3HGB4C5A1NT123458", "GHI-789-F", "NIS-123458")
        created = self.client.post("/vehicles", data={"data": json.dumps(payload)}, headers=headers)
        vehicle_id = created.json()["id"]
        incomplete = payload.copy()
        incomplete.pop("mileage")
        rejected = self.client.put(f"/vehicles/{vehicle_id}", data={"data": json.dumps(incomplete)}, headers=headers)
        self.assertEqual(rejected.status_code, 422)
        client_headers = self.login("cliente@taller.com", "Cliente123!", 1)
        forbidden = self.client.put(f"/vehicles/{vehicle_id}", data={"data": json.dumps(payload)}, headers=client_headers)
        self.assertEqual(forbidden.status_code, 403)

    def test_vehicle_update_rejects_vin_change_and_preserves_registered_value(self):
        headers = self.login()
        payload = self.vehicle_payload("3HGB4C5A1NT123459", "JKL-012-G", "NIS-123459")
        created = self.client.post("/vehicles", data={"data": json.dumps(payload)}, headers=headers)
        self.assertEqual(created.status_code, 201)
        vehicle_id = created.json()["id"]

        tampered = payload.copy()
        tampered["vin"] = "3HGB4C5A1NT654321"
        rejected = self.client.put(f"/vehicles/{vehicle_id}", data={"data": json.dumps(tampered)}, headers=headers)

        self.assertEqual(rejected.status_code, 422)
        self.assertIn("VIN", rejected.json()["detail"]["message"])
        with main.db() as con:
            stored = con.execute("SELECT vin FROM vehicles WHERE id = ?", (vehicle_id,)).fetchone()
        self.assertEqual(stored["vin"], payload["vin"])


if __name__ == "__main__":
    unittest.main()
