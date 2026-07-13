"""Tests for output language resolution and system prompts."""
import os
import sys
import unittest

os.environ.update({
    "DEV_MODE": "1",
    "KEY_ALEMLLM": "test-key",
    "KEY_KAZLLM": "test-key",
    "KEY_OCR": "test-key",
    "KEY_STT": "test-key",
})
sys.path.insert(0, os.path.dirname(__file__))

import ai  # noqa: E402
from ai import _chat_plans, api_key_for, model_key_for_lang, resolve_output_lang, system_prompt
from unittest.mock import patch


class OutputLangTests(unittest.TestCase):
    def test_system_prompt_kz_has_kazakh_format(self):
        s = system_prompt("kz")
        self.assertIn("НҰСҚА 1", s)
        self.assertIn("ЖАУАП ПАРАҒЫ", s)
        self.assertIn("қазақша", s.lower())

    def test_system_prompt_ru_has_russian_format(self):
        s = system_prompt("ru")
        self.assertIn("ВАРИАНТ 1", s)
        self.assertIn("ЛИСТ ОТВЕТОВ", s)

    def test_model_key_kz_uses_kazllm(self):
        self.assertEqual(model_key_for_lang("kz"), "kazllm")
        self.assertEqual(model_key_for_lang("ru"), "alemllm")

    def test_resolve_from_lang_field(self):
        self.assertEqual(resolve_output_lang({"lang": "kz"}), "kz")

    def test_resolve_from_meta_content_lang(self):
        self.assertEqual(resolve_output_lang({"meta": {"contentLang": "kz"}}), "kz")

    def test_resolve_from_kz_sector_fallback(self):
        self.assertEqual(resolve_output_lang({"meta": {"sector": "kz", "subject": "Физика"}}), "kz")

    def test_kz_chat_plans_fallback_to_alemllm(self):
        with patch.dict(
            ai.KEYS,
            {"kazllm": "sk-dead-kaz-key-xxxxxxxx", "alemllm": "sk-live-alem-key-yyyyyyyy"},
            clear=False,
        ):
            plans = _chat_plans("kz")
        self.assertEqual(plans[0], ("kazllm", "sk-dead-kaz-key-xxxxxxxx"))
        self.assertEqual(plans[1], ("alemllm", "sk-live-alem-key-yyyyyyyy"))

    def test_api_key_for_kazllm_falls_back_to_alem(self):
        with patch.dict(ai.KEYS, {"kazllm": "", "alemllm": "sk-live-alem-key-yyyyyyyy"}, clear=False):
            self.assertEqual(api_key_for("kazllm"), "sk-live-alem-key-yyyyyyyy")


if __name__ == "__main__":
    unittest.main(verbosity=2)
