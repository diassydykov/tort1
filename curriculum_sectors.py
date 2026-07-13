"""Class sector subject lists — mirror of frontend subjectsForClass().

Kazakh-medium (kz): Kazakh lang (+ lit from grade 5) separate; Russian combined.
Russian-medium (ru): Kazakh combined; Russian lang + lit separate.
"""
from __future__ import annotations

KZ_COMBINED = "Казахский язык и литература"
RU_COMBINED = "Русский язык и литература"
KZ_LANG = "Казахский язык"
KZ_LIT = "Казахская литература"
RU_LANG = "Русский язык"
RU_LIT = "Русская литература"
SPLIT_LANG_SUBJECTS = {KZ_LANG, KZ_LIT, RU_LANG, RU_LIT, RU_COMBINED}

LANG_SUBJECTS = {
    KZ_COMBINED,
    KZ_LANG,
    KZ_LIT,
    RU_COMBINED,
    RU_LANG,
    RU_LIT,
}


def _grade_num(class_num: int | str) -> int:
    c = str(class_num)
    return int(c) if c.isdigit() else 0


def language_subjects(subjects: list[str]) -> list[str]:
    return [s for s in subjects if s in LANG_SUBJECTS]


def subjects_for_class(class_num: int | str, sector: str, base: list[str]) -> list[str]:
    n = _grade_num(class_num)

    if sector == "kz":
        out: list[str] = []
        ru_pending = False
        for s in base:
            if s == KZ_COMBINED:
                out.append(KZ_LANG)
                if n >= 5:
                    out.append(KZ_LIT)
            elif s == RU_LANG:
                ru_pending = True
            elif s == RU_LIT:
                out.append(RU_COMBINED)
                ru_pending = False
            elif s != RU_COMBINED:
                if ru_pending:
                    out.append(RU_LANG)
                    ru_pending = False
                out.append(s)
        if ru_pending:
            out.append(RU_LANG)
        return out

    out: list[str] = []
    for s in base:
        if s == KZ_COMBINED:
            out.append(s)
        elif s == RU_COMBINED:
            out.append(RU_LANG)
            if n >= 5:
                out.append(RU_LIT)
        elif s not in (KZ_LANG, KZ_LIT):
            out.append(s)
    return out


def has_separate_literature(subjects: list[str]) -> bool:
    return KZ_LIT in subjects or RU_LIT in subjects


def expected_language_subjects(class_num: int | str, sector: str) -> list[str]:
    """Reference lists aligned with Kundelik / GOSO sector rules."""
    n = _grade_num(class_num)
    if sector == "kz":
        expected = [KZ_LANG]
        if n >= 5:
            expected.append(KZ_LIT)
        if n >= 5:
            expected.append(RU_COMBINED)
        elif n >= 2:
            expected.append(RU_LANG)
        return expected
    expected = [KZ_COMBINED]
    if n >= 2:
        expected.append(RU_LANG)
    if n >= 5:
        expected.append(RU_LIT)
    return expected
