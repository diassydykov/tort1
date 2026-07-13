"""Security and crash-resilience tests for API."""
import json
import os
import sys
import threading
import time
import unittest
from http.client import HTTPConnection

os.environ.update({
    "DEV_MODE": "1",
    "DEMO_BILLING": "1",
    "ENABLE_ADMIN_RESET": "0",
    "PGHOST": "localhost",
    "PGPORT": "5432",
    "PGUSER": "test",
    "PGPASSWORD": "test",
    "PGDATABASE": "test",
    "KEY_ALEMLLM": "test-key",
    "KEY_KAZLLM": "test-key",
    "KEY_OCR": "test-key",
    "KEY_STT": "test-key",
})

sys.path.insert(0, os.path.dirname(__file__))
from http.server import ThreadingHTTPServer  # noqa: E402
from server import Handler  # noqa: E402


class SecurityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 18767
        cls.server = ThreadingHTTPServer(("127.0.0.1", cls.port), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _post(self, path, body=None, cookie=None, extra_headers=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        if extra_headers:
            headers.update(extra_headers)
        payload = json.dumps(body).encode() if body is not None else b""
        conn.request("POST", path, body=payload, headers=headers)
        resp = conn.getresponse()
        data = resp.read().decode()
        conn.close()
        try:
            parsed = json.loads(data) if data else {}
        except json.JSONDecodeError:
            parsed = {"_raw": data[:200]}
        return resp.status, parsed

    def test_generate_requires_auth(self):
        status, data = self._post("/api/generate", {"prompt": "test"})
        self.assertEqual(status, 401)

    def test_history_requires_auth(self):
        status, _ = self._post("/api/history")
        self.assertEqual(status, 401)

    def test_register_rejects_short_password(self):
        status, data = self._post("/api/register", {"email": "a@b.co", "password": "123"})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_register_rejects_bad_email(self):
        status, data = self._post("/api/register", {"email": "not-an-email", "password": "12345678"})
        self.assertEqual(status, 400)

    def test_unknown_route_404(self):
        status, data = self._post("/api/no-such-endpoint", {})
        self.assertEqual(status, 404)

    def test_malformed_json_500(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(
            "POST",
            "/api/login",
            body=b"{not-json",
            headers={"Content-Type": "application/json", "Content-Length": "8"},
        )
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertGreaterEqual(resp.status, 400)

    def test_oversized_body_rejected(self):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        big = b"x" * (600 * 1024)
        conn.request(
            "POST",
            "/api/login",
            body=big,
            headers={"Content-Type": "application/json", "Content-Length": str(len(big))},
        )
        resp = conn.getresponse()
        resp.read()
        conn.close()
        self.assertIn(resp.status, (400, 413, 500))

    def test_admin_reset_without_key(self):
        status, data = self._post("/api/admin-reset", {"key": "wrong"})
        self.assertIn(status, (403, 404))


if __name__ == "__main__":
    unittest.main(verbosity=2)
