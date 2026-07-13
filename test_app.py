"""Automated tests for Tórt (no external DB/AI required)."""
import json
import os
import sys
import threading
import time
import unittest
from http.client import HTTPConnection
from unittest.mock import patch

os.environ.update({
    "DEV_MODE": "1",
    "DEMO_BILLING": "1",
    "ENABLE_ADMIN_RESET": "1",
    "ADMIN_RESET_KEY": "test-reset-key",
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
import auth  # noqa: E402
import config  # noqa: E402
from server import Handler  # noqa: E402
from http.server import ThreadingHTTPServer  # noqa: E402


class PureLogicTests(unittest.TestCase):
    def test_normalize_school_math_strips_latex(self):
        from ai import normalize_school_math

        src = r"Длина отрезка \(P\) равна 30 см, а отрезок \(Q\) в 5 раз меньше."
        out = normalize_school_math(src)
        self.assertIn("отрезка P равна", out)
        self.assertNotIn(r"\(", out)
        self.assertNotIn(r"\)", out)

    def test_normalize_school_math_fractions(self):
        from ai import normalize_school_math

        self.assertEqual(normalize_school_math(r"\frac{1}{5}"), "1/5")
        self.assertEqual(normalize_school_math(r"2\frac{1}{3}"), "2 1/3")

    def test_password_hash_roundtrip(self):
        stored = auth.hash_pw("secret123")
        self.assertTrue(auth.verify_pw("secret123", stored))
        self.assertFalse(auth.verify_pw("wrong", stored))

    def test_user_can_generate_at_limit(self):
        row = (1, "t@example.com", "hash", "Teacher", "free", 5, auth.current_period())
        self.assertFalse(auth.user_can_generate(row))

    def test_session_cookie_secure_flag(self):
        with patch.object(auth, "COOKIE_SECURE", True):
            cookie = auth.session_cookie("abc")
            self.assertIn("Secure", cookie)


class HandlerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 18766
        cls.server = ThreadingHTTPServer(("127.0.0.1", cls.port), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.2)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def _post(self, path, body=None, cookie=None):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/json"}
        if cookie:
            headers["Cookie"] = cookie
        payload = json.dumps(body or {}).encode()
        conn.request("POST", path, body=payload, headers=headers)
        resp = conn.getresponse()
        data = resp.read().decode()
        set_cookie = resp.getheader("Set-Cookie")
        conn.close()
        parsed = json.loads(data) if data else {}
        return resp.status, parsed, set_cookie

    def _get(self, path):
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request("GET", path)
        resp = conn.getresponse()
        body = resp.read()
        conn.close()
        return resp.status, body

    @patch("server.db_ping", return_value=(True, None))
    def test_health_and_config(self, _mock_ping):
        status, body = self._get("/health")
        self.assertEqual(status, 200)
        payload = json.loads(body.decode())
        self.assertTrue(payload.get("db"))
        status, body = self._get("/api/config")
        self.assertEqual(status, 200)
        cfg = json.loads(body.decode())
        self.assertTrue(cfg["demo_billing"])
        self.assertTrue(cfg["admin_reset"])

    @patch("server.user_by_email", return_value=None)
    def test_login_unknown_user(self, _mock_email):
        status, data, _ = self._post("/api/login", {"email": "ghost@test.local", "password": "pass12345"})
        self.assertEqual(status, 401)
        self.assertIn("не зарегистрирован", data.get("error", ""))

    @patch("server.user_by_email")
    @patch("server.user_create", return_value=42)
    @patch("server.user_by_id")
    @patch("server.new_session", return_value="tok123")
    def test_register_success(self, _mock_session, mock_by_id, _mock_create, mock_email):
        row = (42, "u@test.com", "hash", "U", "free", 0, auth.current_period())
        mock_email.return_value = None
        mock_by_id.return_value = row
        status, data, cookie = self._post("/api/register", {
            "email": "u@test.com", "password": "pass1234", "name": "U"
        })
        self.assertEqual(status, 200)
        self.assertIn("sid=", cookie or "")

    @patch("db.db_reset_all_users")
    def test_admin_reset_disabled_when_flag_off(self, mock_reset):
        with patch.object(config, "ENABLE_ADMIN_RESET", False):
            status, data, _ = self._post("/api/admin-reset", {"key": "test-reset-key"})
            self.assertEqual(status, 404)
            mock_reset.assert_not_called()

    @patch("server.session_uid", return_value=1)
    @patch("server.user_by_id")
    def test_upgrade_blocked_when_demo_off(self, mock_by_id, _mock_uid):
        mock_by_id.return_value = (1, "u@test.com", "hash", "U", "free", 0, auth.current_period())
        with patch.object(config, "DEMO_BILLING", False):
            status, data, _ = self._post("/api/upgrade", {"plan": "pro"}, cookie="sid=x")
            self.assertEqual(status, 403)


if __name__ == "__main__":
    unittest.main(verbosity=2)
