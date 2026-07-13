"""Tests for OCR: okulyk pages, PDF, images."""
import json
import os
import sys
import unittest
from unittest.mock import MagicMock, patch

os.environ.setdefault("DEV_MODE", "1")
os.environ.setdefault("KEY_OCR", "sk-test-ocr-key-1234567890")
sys.path.insert(0, os.path.dirname(__file__))

import ai  # noqa: E402

TINY_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    b"\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89"
    b"\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4"
    b"\x00\x00\x00\x00IEND\xaeB`\x82"
)

OKULYK_HTML = b'<html><body data-src="https://books.okulyk.kz/207/207.pdf"></body></html>'


class OcrResolveTests(unittest.TestCase):
    def test_resolve_okulyk_page_id(self):
        url = ai._resolve_media_from_html("<html></html>", "https://okulyk.kz/matematika/207/")
        self.assertEqual(url, "https://books.okulyk.kz/207/207.pdf")

    def test_resolve_data_src_pdf(self):
        url = ai._resolve_media_from_html(OKULYK_HTML.decode(), "https://example.com")
        self.assertEqual(url, "https://books.okulyk.kz/207/207.pdf")

    def test_content_kind_pdf_and_html(self):
        self.assertEqual(ai._content_kind(b"%PDF-1.4"), "pdf")
        self.assertEqual(ai._content_kind(b"<!DOCTYPE html><html>"), "html")


class OcrFlowTests(unittest.TestCase):
    def _mock_deepseek(self):
        fake = MagicMock()
        fake.read.return_value = json.dumps(
            {"choices": [{"message": {"content": "math text"}}]}
        ).encode()
        fake.__enter__ = lambda s: s
        fake.__exit__ = MagicMock(return_value=False)
        return fake

    def test_file_upload_uses_inline_deepseek(self):
        b64 = "data:image/png;base64," + __import__("base64").b64encode(TINY_PNG).decode()
        with patch.object(ai, "KEYS", {"ocr": "sk-test-ocr-key-1234567890"}):
            with patch.object(ai, "GEMINI_API_KEY", ""):
                with patch.object(ai, "_deepseek_ocr_inline", return_value="file text") as inline:
                    with patch.object(ai, "_upload_public_image") as upload:
                        text = ai.ocr_extract(image_data=b64)
        self.assertEqual(text, "file text")
        inline.assert_called_once()
        upload.assert_not_called()

    def test_okulyk_url_fetches_pdf_then_ocrs(self):
        pdf_bytes = b"%PDF-1.4 fake"
        png_bytes = TINY_PNG

        def fake_fetch(url, max_size=15 * 1024 * 1024):
            if "okulyk.kz/matematika/207" in url:
                return OKULYK_HTML
            if url.endswith(".pdf"):
                return pdf_bytes
            raise AssertionError(url)

        with patch.object(ai, "KEYS", {"ocr": "sk-test-ocr-key-1234567890"}):
            with patch.object(ai, "GEMINI_API_KEY", ""):
                with patch.object(ai, "_fetch_bytes", side_effect=fake_fetch):
                    with patch.object(ai, "_pdf_first_page_png", return_value=png_bytes):
                        with patch.object(ai, "_deepseek_ocr_inline", return_value="math text") as inline:
                            text = ai.ocr_extract(image_url="https://okulyk.kz/matematika/207/")

        self.assertEqual(text, "math text")
        inline.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
