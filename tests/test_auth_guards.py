import unittest
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient

from ui.server import app
from config.settings import settings
from modules.discord.session import DiscordSessionManager

class TestAuthGuards(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_search_crg_unauthenticated(self):
        """Verifica que /api/search retorne 401 si no hay credenciales CRG."""
        original_user = settings.CRG_USERNAME
        original_pass = settings.CRG_PASSWORD
        try:
            settings.CRG_USERNAME = ""
            settings.CRG_PASSWORD = ""
            resp = self.client.post("/api/search", json={"query": "Batman"})
            self.assertEqual(resp.status_code, 401)
            data = resp.json()
            self.assertFalse(data["success"])
            self.assertEqual(data["error"], "crg_auth_required")
        finally:
            settings.CRG_USERNAME = original_user
            settings.CRG_PASSWORD = original_pass

    def test_search_discord_unauthenticated(self):
        """Verifica que /api/discord/search retorne 401 si no hay sesión guardada ni email."""
        original_email = settings.DISCORD_EMAIL
        try:
            settings.DISCORD_EMAIL = ""
            with patch.object(DiscordSessionManager, 'is_session_saved', return_value=False):
                resp = self.client.post("/api/discord/search", json={"query": "Absolute Batman"})
                self.assertEqual(resp.status_code, 401)
                data = resp.json()
                self.assertFalse(data["success"])
                self.assertEqual(data["error"], "discord_auth_required")
        finally:
            settings.DISCORD_EMAIL = original_email

    def test_auth_status_endpoint(self):
        """Verifica que /api/auth/status retorne la configuración actual correctamente."""
        resp = self.client.get("/api/auth/status")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertIn("crg", data)
        self.assertIn("discord", data)

if __name__ == "__main__":
    unittest.main()
