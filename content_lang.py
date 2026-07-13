"""Worksheet output language from class sector and subject."""
from __future__ import annotations

LANG_SUBJECT_PIN: dict[str, str] = {
    "Английский язык": "en",
    "Казахский язык и литература": "kz",
    "Казахский язык": "kz",
    "Казахская литература": "kz",
    "Русский язык": "ru",
    "Русский язык и литература": "ru",
    "Русская литература": "ru",
}


def content_lang(sector: str, subject: str | None = None) -> str:
    """Instruction-medium language, except language subjects use their teaching language."""
    if subject and subject in LANG_SUBJECT_PIN:
        return LANG_SUBJECT_PIN[subject]
    return "kz" if sector == "kz" else "ru"
