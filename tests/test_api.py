import unittest
from fastapi.testclient import TestClient
from ui.server import app

class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_serve_html(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("MTC-P", response.text)
        self.assertIn("CRG", response.text)

    def test_download_endpoint(self):
        response = self.client.post("/api/download", json={
            "links": [
                "ed2k://|file|Absolute%20Wonder%20Woman%2015.cbr|61235442|D4D7149F01BAD8E6A10CDAB0517CA59F|/"
            ],
            "method": "protocol"
        })
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["sent_count"], 1)

    def test_settings_endpoint(self):
        response = self.client.get("/api/settings")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data["success"])

if __name__ == "__main__":
    unittest.main()
