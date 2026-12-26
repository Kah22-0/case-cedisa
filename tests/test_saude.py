import unittest

from fastapi.testclient import TestClient

from backend.app.main import criar_app


class TestSaude(unittest.TestCase):
    def test_saude_publica(self):
        with TestClient(criar_app()) as cliente:
            resposta = cliente.get("/api/saude")
            self.assertEqual(resposta.status_code, 200)
            self.assertEqual(resposta.json(), {"status": "ok"})
