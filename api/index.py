"""Vercel serverless entry — delegates to server.Handler."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from server import Handler  # noqa: E402

try:
    from db import db_init  # noqa: E402

    db_init()
except Exception as exc:
    print(f"DB init warning: {exc}")


class handler(Handler):
    def _normalize_path(self):
        if "?" in self.path:
            self.path = self.path.split("?", 1)[0]

    def do_GET(self):
        self._normalize_path()
        super().do_GET()

    def do_POST(self):
        self._normalize_path()
        super().do_POST()
