"""Tests for Kazakh/Russian class sector subject lists — all grades."""
import json
import re
import unittest
from pathlib import Path

from curriculum_sectors import (
    KZ_COMBINED,
    KZ_LANG,
    KZ_LIT,
    RU_COMBINED,
    RU_LANG,
    RU_LIT,
    expected_language_subjects,
    has_separate_literature,
    language_subjects,
    subjects_for_class,
)

HTML = Path(__file__).parent / "static" / "index.html"
SUBJECTS_BY_CLASS = json.loads(
    re.search(r"const SUBJECTS_BY_CLASS=(\{.*?\});", HTML.read_text(encoding="utf-8"), re.S).group(1)
)
GRADES = [str(g) for g in range(1, 12)]


class SectorSubjectTests(unittest.TestCase):
    def test_all_grades_kz_language_subjects(self):
        for grade in GRADES:
            base = SUBJECTS_BY_CLASS[grade]
            subs = subjects_for_class(grade, "kz", base)
            langs = language_subjects(subs)
            expected = expected_language_subjects(grade, "kz")
            self.assertEqual(
                langs,
                expected,
                msg=f"grade {grade} kz: got {langs}, want {expected}",
            )

    def test_all_grades_ru_language_subjects(self):
        for grade in GRADES:
            base = SUBJECTS_BY_CLASS[grade]
            subs = subjects_for_class(grade, "ru", base)
            langs = language_subjects(subs)
            expected = expected_language_subjects(grade, "ru")
            self.assertEqual(
                langs,
                expected,
                msg=f"grade {grade} ru: got {langs}, want {expected}",
            )

    def test_kz_grade7_user_example(self):
        subs = language_subjects(subjects_for_class(7, "kz", SUBJECTS_BY_CLASS["7"]))
        self.assertEqual(subs, [KZ_LANG, KZ_LIT, RU_COMBINED])

    def test_ru_grade7_user_example(self):
        subs = language_subjects(subjects_for_class(7, "ru", SUBJECTS_BY_CLASS["7"]))
        self.assertEqual(subs, [KZ_COMBINED, RU_LANG, RU_LIT])

    def test_kz_grade7_kundelik_ru_sector_mirror(self):
        """Russian-medium schools on Kundelik list KZ combined + RU split."""
        subs = language_subjects(subjects_for_class(7, "ru", SUBJECTS_BY_CLASS["7"]))
        self.assertIn(KZ_COMBINED, subs)
        self.assertIn(RU_LANG, subs)
        self.assertIn(RU_LIT, subs)
        self.assertNotIn(RU_COMBINED, subs)
        self.assertNotIn(KZ_LANG, subs)

    def test_kz_grade5_ru_combined_not_split(self):
        subs = language_subjects(subjects_for_class(5, "kz", SUBJECTS_BY_CLASS["5"]))
        self.assertIn(RU_COMBINED, subs)
        self.assertNotIn(RU_LANG, subs)
        self.assertNotIn(RU_LIT, subs)

    def test_ru_grade5_kz_combined_not_split(self):
        subs = language_subjects(subjects_for_class(5, "ru", SUBJECTS_BY_CLASS["5"]))
        self.assertIn(KZ_COMBINED, subs)
        self.assertNotIn(KZ_LANG, subs)
        self.assertNotIn(KZ_LIT, subs)

    def test_kz_grade4_no_literature_subjects(self):
        subs = language_subjects(subjects_for_class(4, "kz", SUBJECTS_BY_CLASS["4"]))
        self.assertEqual(subs, [KZ_LANG, RU_LANG])
        self.assertFalse(has_separate_literature(subs))

    def test_ru_grade4_russian_lang_only(self):
        subs = language_subjects(subjects_for_class(4, "ru", SUBJECTS_BY_CLASS["4"]))
        self.assertEqual(subs, [KZ_COMBINED, RU_LANG])

    def test_ru_grade7_no_double_literature_combined(self):
        subs = subjects_for_class(7, "ru", SUBJECTS_BY_CLASS["7"])
        lit_count = sum(
            1
            for s in subs
            if "литература" in s.lower() and s not in (KZ_COMBINED, RU_COMBINED)
        )
        self.assertEqual(lit_count, 1)

    def test_ru_grade10_math_subjects_preserved(self):
        subs = subjects_for_class(10, "ru", SUBJECTS_BY_CLASS["10"])
        self.assertIn("Химия", subs)
        self.assertIn("Алгебра", subs)


if __name__ == "__main__":
    unittest.main(verbosity=2)
