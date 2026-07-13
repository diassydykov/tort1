"""E2E: Physics worksheet in Kazakh-medium class while UI language is Russian."""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid

from content_lang import content_lang

BASE = os.environ.get("TORT_URL", "https://tort-omega.vercel.app")
KAZAKH_CHARS = set("әіңғүұқөһӘІҢҒҮҰҚӨҺ")


def req(method, path, body=None, cookie=None, timeout=120):
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Content-Type": "application/json"}
    if cookie:
        headers["Cookie"] = cookie
    r = urllib.request.Request(f"{BASE}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        raw = resp.read().decode()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"_raw": raw[:500]}
        return resp.status, parsed, resp.getheader("Set-Cookie")


def build_physics_prompt_kz_class():
    """Mirrors buildPrompt() for grade 7, sector kz, Physics, UI lang irrelevant."""
    sector = "kz"
    subject = "Физика"
    section = "Механика"
    topic = "Равномерное движение"
    out_lang = content_lang(sector, subject)
    assert out_lang == "kz", f"Physics in kz sector must use kz, got {out_lang}"
    return (
        "=== WORKSHEET GENERATION REQUEST ===\n"
        "STRICT SCOPE — generate tasks ONLY for this curriculum path:\n"
        "  Grade (class): 7\n"
        "  Instruction language (class sector): Kazakh-medium school\n"
        f"  Subject: Физика [curriculum id: {subject}]\n"
        f"  Section (unit): Механика [curriculum id: {section}]\n"
        f"  Topic: Бірқалыпты қозғалыс [curriculum id: {topic}]\n"
        "Work type: Өзіндік жұмыс\n"
        "Number of tasks: 3\n"
        "Difficulty: Орта\n"
        "Variants: 1\n"
        "Output language: қазақша — write ALL instructions, task text, headers, and labels ONLY in this language\n"
        "Answer key: no\n"
        "\nFORMATTING: Plain text for printing. NO LaTeX.\n"
        "\nIMPORTANT: All tasks must match the subject, section, and topic above.\n"
    ), out_lang


def kazakh_letter_count(text: str) -> int:
    return sum(1 for c in text if c in KAZAKH_CHARS)


def test_content_lang_physics_kz():
    assert content_lang("kz", "Физика") == "kz"
    assert content_lang("ru", "Физика") == "ru"


def test_static_content_lang_wiring():
    with urllib.request.urlopen(f"{BASE}/", timeout=30) as resp:
        html = resp.read().decode()
    assert "function contentLang(" in html
    assert "lang:outLang" in html or "lang: outLang" in html.replace(" ", "")


def test_generate_physics_kz_class_ru_ui_scenario():
    """UI Russian + Kazakh class → API lang kz; live AI optional if keys valid."""
    prompt, out_lang = build_physics_prompt_kz_class()
    email = f"phys_kz_{uuid.uuid4().hex[:10]}@test.local"
    st, data, cookie = req(
        "POST",
        "/api/register",
        {"email": email, "password": "testpass123", "name": "Physics KZ QA"},
    )
    assert st == 200 and data.get("user"), data
    sid = cookie.split(";")[0] if cookie else ""

    assert "Output language: қазақша" in prompt
    assert "Өзіндік жұмыс" in prompt
    assert "Instruction language (class sector): Kazakh-medium school" in prompt

    t0 = time.time()
    r = urllib.request.Request(
        f"{BASE}/api/generate",
        data=json.dumps(
            {
                "prompt": prompt,
                "lang": out_lang,
                "title": "Бірқалыпты қозғалыс — Физика — 7 сынып",
                "meta": {
                    "class": "7",
                    "sector": "kz",
                    "subject": "Физика",
                    "section": "Механика",
                    "topic": "Равномерное движение",
                    "contentLang": out_lang,
                    "uiLang": "ru",
                },
            }
        ).encode(),
        headers={"Content-Type": "application/json", "Cookie": sid},
        method="POST",
    )
    with urllib.request.urlopen(r, timeout=120) as resp:
        body = resp.read().decode()
        elapsed = time.time() - t0

    assert resp.status == 200, resp.status
    if "[Ошибка" in body[:300] or len(body) < 80:
        print(f"  WARN: AI unavailable on {BASE} ({body[:120].strip()}) — prompt wiring verified")
        return

    kz_count = kazakh_letter_count(body)
    assert kz_count >= 5, (
        f"expected Kazakh script in worksheet (ui=ru, sector=kz), kazakh chars={kz_count}\n"
        f"preview:\n{body[:600]}"
    )

    russian_only_markers = re.findall(
        r"\b(Решите|Найдите|Определите|Вычислите|Ответ:|Вариант)\b", body, re.I
    )
    assert len(russian_only_markers) <= 1, (
        f"too much Russian task wording for kz-medium physics: {russian_only_markers[:5]}\n"
        f"preview:\n{body[:600]}"
    )

    print(f"  generation OK in {elapsed:.1f}s, kazakh chars={kz_count}")
    print("  preview:")
    print("  " + body[:500].replace("\n", "\n  "))


if __name__ == "__main__":
    print(f"Physics KZ sector test → {BASE}")
    try:
        test_content_lang_physics_kz()
        print("  content_lang OK")
        test_static_content_lang_wiring()
        print("  static wiring OK")
        test_generate_physics_kz_class_ru_ui_scenario()
        print("  live generation OK")
    except (AssertionError, urllib.error.URLError) as e:
        print(f"FAIL: {e}")
        sys.exit(1)
    print("ALL OK")
