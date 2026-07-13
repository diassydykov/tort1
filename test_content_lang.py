"""Tests for worksheet output language by sector and subject."""
import unittest

from content_lang import content_lang


class ContentLangTests(unittest.TestCase):
    def test_kz_sector_math_uses_kazakh(self):
        self.assertEqual(content_lang("kz", "Математика"), "kz")
        self.assertEqual(content_lang("kz", "Физика"), "kz")
        self.assertEqual(content_lang("kz", "История Казахстана"), "kz")

    def test_ru_sector_math_uses_russian(self):
        self.assertEqual(content_lang("ru", "Математика"), "ru")
        self.assertEqual(content_lang("ru", "Химия"), "ru")

    def test_english_always_english(self):
        self.assertEqual(content_lang("kz", "Английский язык"), "en")
        self.assertEqual(content_lang("ru", "Английский язык"), "en")

    def test_language_subjects_native(self):
        self.assertEqual(content_lang("kz", "Казахский язык"), "kz")
        self.assertEqual(content_lang("kz", "Казахская литература"), "kz")
        self.assertEqual(content_lang("kz", "Русский язык и литература"), "ru")
        self.assertEqual(content_lang("ru", "Казахский язык и литература"), "kz")
        self.assertEqual(content_lang("ru", "Русский язык"), "ru")
        self.assertEqual(content_lang("ru", "Русская литература"), "ru")

    def test_sector_default_without_subject(self):
        self.assertEqual(content_lang("kz"), "kz")
        self.assertEqual(content_lang("ru"), "ru")


if __name__ == "__main__":
    unittest.main(verbosity=2)
