"""Pruebas funcionales del módulo 1.

Ejecutar desde backend: python -m unittest discover -s tests -v
"""
import tempfile
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
import app.main as main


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

    def test_normalizes_and_prevents_duplicate_client(self):
        headers = self.login()
        payload = {"full_name": "  ana   pérez  ", "email": "ANA@EXAMPLE.COM", "phone": "+52 (55) 1234-5678"}
        created = self.client.post("/clients", json=payload, headers=headers)
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.json()["full_name"], "Ana Pérez")
        self.assertEqual(created.json()["phone"], "525512345678")
        check = self.client.post("/clients/duplicate-check", json={"full_name": "ana pérez"}, headers=headers)
        self.assertEqual(check.status_code, 200)
        self.assertTrue(check.json()["duplicate"])
        duplicate = self.client.post("/clients", json={"full_name": "ANA PÉREZ"}, headers=headers)
        self.assertEqual(duplicate.status_code, 409)

    def test_backend_rejects_invalid_phone(self):
        response = self.client.post("/clients", json={"full_name": "Cliente Válido", "phone": "123"}, headers=self.login())
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
