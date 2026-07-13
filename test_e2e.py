"""Practical E2E checks against local server or production URL."""
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

BASE = os.environ.get("TORT_URL", "https://tort-omega.vercel.app")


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
            parsed = {"_raw": raw[:300]}
        return resp.status, parsed, resp.getheader("Set-Cookie")


def test_static_has_core_js():
    with urllib.request.urlopen(f"{BASE}/", timeout=30) as resp:
        html = resp.read().decode()
    for needle in ("buildPrompt", "contentLang", "lblSubj", "renderTypeGrid", "typeIdx", "STRICT SCOPE", "subject_program.js", "app-header", "tools-center", "subjectsForClass", "view-pricing"):
        assert needle in html, f"missing {needle} in index.html"
    with urllib.request.urlopen(f"{BASE}/subject_program.js", timeout=30) as resp:
        js = resp.read().decode()
    for needle in ("SUBJECT_PROGRAM", "GENERIC_PROGRAM", "Клетка и основы биологии"):
        assert needle in js, f"missing {needle} in subject_program.js"
    assert "Мат. диктант" not in html, "old work type still present"
    assert "Мини-тест" in html, "new work type missing"


def test_api_flow():
    email = f"qa_{uuid.uuid4().hex[:10]}@test.local"
    st, _, _ = req("GET", "/health")
    assert st == 200
    st, data, cookie = req(
        "POST",
        "/api/register",
        {"email": email, "password": "testpass123", "name": "QA"},
    )
    assert st == 200 and data.get("user"), data
    sid = cookie.split(";")[0] if cookie else ""
    st, data, _ = req("POST", "/api/me", {}, sid)
    assert data.get("user")
    prompt = (
        "=== WORKSHEET GENERATION REQUEST ===\n"
        "STRICT SCOPE\n  Grade: 5\n  Subject: Mathematics\n"
        "  Section: Fractions\n  Topic: Comparison\n"
        "Number of tasks: 3\nOutput language: русский\n"
    )
    t0 = time.time()
    r = urllib.request.Request(
        f"{BASE}/api/generate",
        data=json.dumps(
            {
                "prompt": prompt,
                "lang": "ru",
                "title": "QA",
                "meta": {
                    "class": "5",
                    "subject": "Математика",
                    "section": "Дроби",
                    "topic": "Сравнение",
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
    assert len(body) > 40, "empty generation"
    assert elapsed < 115, f"generation too slow: {elapsed:.0f}s"
    assert "[Ошибка" not in body[:250], body[:250]
    st, data, _ = req("POST", "/api/history", {}, sid)
    assert data.get("items"), "history empty after generate"


if __name__ == "__main__":
    print(f"E2E against {BASE}")
    try:
        test_static_has_core_js()
        print("  static HTML OK")
        test_api_flow()
        print("  API flow OK")
    except (AssertionError, urllib.error.URLError) as e:
        print(f"FAIL: {e}")
        sys.exit(1)
    print("ALL E2E OK")
