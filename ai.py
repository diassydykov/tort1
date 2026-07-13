import base64
import json
import re
import urllib.error
import urllib.request
import uuid
from urllib.parse import urljoin

from config import ALEM_URL, ALEM_AUDIO_URL, GEMINI_API_KEY, GEMINI_MODEL, KEYS

_MATH_RULES_RU = """ДРОБИ И ФОРМУЛЫ (ОБЯЗАТЕЛЬНО):
- Только обычный текст для печати. Без LaTeX и без TeX-команд.
- ЗАПРЕЩЕНО: \\( \\), \\[ \\], $...$, \\frac, \\sqrt, \\times, \\cdot, \\text{}
- Переменные и буквы пиши просто: P, Q, x, a — без скобок и без обратных слэшей
- Дроби школьным способом: 2 1/3, 1/5, 3/4 (НЕ 2\\frac{1}{3})
- Отношения: 1 : 5 или P : Q = 6 : 1"""

_MATH_RULES_KZ = """БӨЛШЕКТЕР МЕН ФОРМУЛАЛАР (МІНДЕТТІ):
- Тек қағазға басып шығаруға арналған қарапайым мәтін. LaTeX жоқ.
- ТЫЙЫМ: \\( \\), \\[ \\], $...$, \\frac, \\sqrt, \\times, \\cdot, \\text{}
- Айнымалылар: P, Q, x, a — жай әріптер
- Бөлшектер: 2 1/3, 1/5, 3/4
- Қатынас: 1 : 5 немесе P : Q = 6 : 1"""

_MATH_RULES_EN = """FRACTIONS AND FORMULAS (REQUIRED):
- Plain printable text only. No LaTeX.
- FORBIDDEN: \\( \\), \\[ \\], $...$, \\frac, \\sqrt, \\times, \\cdot, \\text{}
- Variables: P, Q, x, a — plain letters
- Fractions: 2 1/3, 1/5, 3/4
- Ratios: 1 : 5 or P : Q = 6 : 1"""

SYSTEM = f"""Ты — AI-ассистент для учителей РК. Генерируй тренажёр по классу, предмету, теме.
Строго соблюдай язык вывода (Output language) из запроса учителя: весь текст заданий, заголовки и инструкции — только на указанном языке.

{_MATH_RULES_RU}

ФОРМАТ:
===ТРЕНАЖЁР===
[Тема] — [Класс] класс
[Тип работы]
Имя ученика: _______________________  Дата: __________  Оценка: ______

ВАРИАНТ 1
1) ...
2) ...

[Если нужен лист ответов — СТРОГО после заданий:]
═════════ ЛИСТ ОТВЕТОВ ═════════
Вариант 1: 1) ...  2) ...
===КОНЕЦ==="""

_SYSTEM_BY_LANG = {
    "ru": SYSTEM,
    "kz": f"""Сен — Қазақстан МЖБ бойынша мұғалімдерге арналған AI-көмекшісің. Сынып, пән, тақырып бойынша жаттығу генерацияла.
Output language = qazaqsha болса — БАРЛЫҚ мәтін, тапсырма формулировкалары, тақырыптар, нұсқаулар ТЕК ҚАЗАҚША болуы керек. Орысша жазба.

{_MATH_RULES_KZ}

ФОРМАТ (қазақша):
===ТРЕНАЖЁР===
[Тақырып] — [Сынып] сынып
[Жұмыс түрі]
Оқушының аты: _______________________  Күні: __________  Баға: ______

НҰСҚА 1
1) ...
2) ...

[Жауап парағы керек болса — тапсырмалардан КЕЙІН:]
═════════ ЖАУАП ПАРАҒЫ ═════════
Нұсқа 1: 1) ...  2) ...
===КОНЕЦ===""",
    "en": f"""You are an AI assistant for teachers in Kazakhstan. Generate worksheets by grade, subject, and topic.
Follow Output language from the teacher request exactly — all task text, headers, and labels in that language only.

{_MATH_RULES_EN}

FORMAT:
===WORKSHEET===
[Topic] — Grade [Class]
[Work type]
Student name: _______________________  Date: __________  Grade: ______

VARIANT 1
1) ...
2) ...

[If answer key needed — STRICTLY after tasks:]
========= ANSWER KEY =========
Variant 1: 1) ...  2) ...
===END===""",
}


def system_prompt(lang: str = "ru") -> str:
    return _SYSTEM_BY_LANG.get(lang, _SYSTEM_BY_LANG["ru"])


def resolve_output_lang(body: dict) -> str:
    lang = (body.get("lang") or "").strip()
    if lang in _SYSTEM_BY_LANG:
        return lang
    meta = body.get("meta") or {}
    content = (meta.get("contentLang") or "").strip()
    if content in _SYSTEM_BY_LANG:
        return content
    if meta.get("sector") == "kz":
        return "kz"
    return "ru"


def model_key_for_lang(lang: str) -> str:
    return "kazllm" if lang == "kz" else "alemllm"


def api_key_for(model_key: str) -> str:
    key = (KEYS.get(model_key) or "").strip()
    if key:
        return key
    if model_key == "kazllm":
        return (KEYS.get("alemllm") or "").strip()
    return ""


def _chat_plans(lang: str) -> list[tuple[str, str]]:
    """Model + bearer token attempts (deduped). Kazakh tries kazllm then alemllm."""
    alem = api_key_for("alemllm")
    kaz = api_key_for("kazllm")
    plans: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()

    def add(model: str, token: str) -> None:
        if not token:
            return
        pair = (model, token)
        if pair in seen:
            return
        seen.add(pair)
        plans.append(pair)

    if lang == "kz":
        add("kazllm", kaz)
        add("alemllm", alem)
    else:
        add("alemllm", alem)
    return plans


def _make_chat_request(model_name, bearer, messages, stream=False, temperature=0.4):
    payload = json.dumps(
        {"model": model_name, "messages": messages, "stream": stream, "temperature": temperature}
    ).encode()
    return urllib.request.Request(
        ALEM_URL,
        data=payload,
        headers={"Authorization": f"Bearer {bearer}", "Content-Type": "application/json"},
        method="POST",
    )


def ai_request(model_key, model_name, messages, stream=False, temperature=0.4):
    bearer = api_key_for(model_key)
    return _make_chat_request(model_name, bearer, messages, stream=stream, temperature=temperature)


def stream_chat_completion(lang, messages, temperature=0.4):
    """Stream text deltas; on 401/403 retry next model/key plan."""
    plans = _chat_plans(lang)
    if not plans:
        raise RuntimeError("API ключ не настроен (KEY_ALEMLLM / KEY_KAZLLM)")

    last_err = None
    for model_name, bearer in plans:
        try:
            req = _make_chat_request(model_name, bearer, messages, stream=True, temperature=temperature)
            with urllib.request.urlopen(req, timeout=120) as resp:
                for raw in resp:
                    line = raw.decode("utf-8", "ignore").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        return
                    try:
                        delta = json.loads(data)["choices"][0]["delta"].get("content", "")
                        if delta:
                            yield delta
                    except Exception:
                        continue
            return
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 403):
                continue
            raise RuntimeError(f"HTTP Error {e.code}: {_http_error_message(e)}") from e
        except Exception as e:
            last_err = e
            continue

    if isinstance(last_err, urllib.error.HTTPError):
        raise RuntimeError(f"HTTP Error {last_err.code}: {_http_error_message(last_err)}")
    raise RuntimeError(str(last_err) if last_err else "Не удалось подключиться к AI API")


def chat_completion(lang, messages, temperature=0.4) -> str:
    """Non-streaming chat with the same fallback logic."""
    plans = _chat_plans(lang)
    if not plans:
        raise RuntimeError("API ключ не настроен (KEY_ALEMLLM / KEY_KAZLLM)")

    last_err = None
    for model_name, bearer in plans:
        try:
            req = _make_chat_request(model_name, bearer, messages, stream=False, temperature=temperature)
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read())["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            last_err = e
            if e.code in (401, 403):
                continue
            raise RuntimeError(f"HTTP Error {e.code}: {_http_error_message(e)}") from e
        except Exception as e:
            last_err = e
            continue

    if isinstance(last_err, urllib.error.HTTPError):
        raise RuntimeError(f"HTTP Error {last_err.code}: {_http_error_message(last_err)}")
    raise RuntimeError(str(last_err) if last_err else "Не удалось подключиться к AI API")


def normalize_school_math(text):
    """Убирает LaTeX из текста тренажёра — для печати в школьном формате."""
    if not text:
        return text
    s = text

    def frac(m):
        a, b = m.group(1).strip(), m.group(2).strip()
        return f"{a}/{b}"

    # 2\frac{1}{3} -> 2 1/3
    s = re.sub(r"(\d)\\frac\{([^{}]+)\}\{([^{}]+)\}", r"\1 \2/\3", s)
    # \frac{a}{b}
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", frac, s)
    # \sqrt{x}
    s = re.sub(r"\\sqrt\{([^{}]+)\}", r"√\1", s)
    # \(...\) and \[...\]
    s = re.sub(r"\\\((.+?)\\\)", r"\1", s, flags=re.DOTALL)
    s = re.sub(r"\\\[(.+?)\\\]", r"\1", s, flags=re.DOTALL)
    # $...$
    s = re.sub(r"\$([^$]+?)\$", r"\1", s)
    # \text{...}, \mathrm{...}
    s = re.sub(r"\\(?:text|mathrm|mathbf|mathit)\{([^{}]*)\}", r"\1", s)
    # common symbols
    for pat, repl in (
        (r"\\times", "×"),
        (r"\\cdot", "·"),
        (r"\\div", ":"),
        (r"\\leq", "≤"),
        (r"\\geq", "≥"),
        (r"\\neq", "≠"),
        (r"\\approx", "≈"),
        (r"\\pm", "±"),
        (r"\\,", " "),
        (r"\\;", " "),
        (r"\\!", ""),
    ):
        s = re.sub(pat, repl, s)
    # remaining \command{arg}
    s = re.sub(r"\\[a-zA-Z]+\{([^{}]*)\}", r"\1", s)
    # remaining \command
    s = re.sub(r"\\[a-zA-Z]+", "", s)
    # stray backslashes before punctuation
    s = re.sub(r"\\([(){}])", r"\1", s)
    return s


def gemini_generate(system_text, user_text, temperature=0.4):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY не задан")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )
    payload = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": system_text}]},
            "contents": [{"role": "user", "parts": [{"text": user_text}]}],
            "generationConfig": {"temperature": temperature},
        }
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "X-goog-api-key": GEMINI_API_KEY},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read())
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts)


def _http_error_message(err):
    try:
        body = err.read().decode("utf-8", "ignore")
        data = json.loads(body)
        if isinstance(data.get("error"), dict):
            return data["error"].get("message") or str(data["error"])
        return data.get("error") or body[:300]
    except Exception:
        return err.reason or str(err)


def _fetch_bytes(url, max_size=15 * 1024 * 1024):
    req = urllib.request.Request(
        url.strip(),
        headers={"User-Agent": "Mozilla/5.0 (compatible; TortOCR/1.0)"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read(max_size + 1)
        if len(raw) > max_size:
            raise ValueError("Файл слишком большой (макс. 15 МБ)")
        return raw


def _content_kind(data):
    if data[:4] == b"%PDF":
        return "pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "image"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image"
    head = data.lstrip()[:64].lower()
    if head.startswith(b"<!doctype") or head.startswith(b"<html") or b"<html" in head[:200]:
        return "html"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        raise ValueError("WebP не поддерживается. Используйте JPG, PNG или PDF.")
    raise ValueError("Формат не распознан. Загрузите JPG, PNG или PDF, либо ссылку на учебник.")


def _resolve_media_from_html(html, page_url):
    patterns = [
        r'data-src=["\']([^"\']+\.pdf[^"\']*)["\']',
        r'href=["\']([^"\']+\.pdf[^"\']*)["\']',
        r'(https://books\.okulyk\.kz/\d+/\d+\.pdf)',
        r'data-src=["\']([^"\']+\.(?:jpg|jpeg|png)[^"\']*)["\']',
        r'(https://books\.okulyk\.kz/\d+/\d+\.jpg)',
    ]
    for pattern in patterns:
        m = re.search(pattern, html, re.I)
        if m:
            return urljoin(page_url, m.group(1))
    m = re.search(r"okulyk\.kz/[^/]+/(\d+)", page_url, re.I)
    if m:
        book_id = m.group(1)
        return f"https://books.okulyk.kz/{book_id}/{book_id}.pdf"
    raise ValueError("На странице не найден PDF или фото учебника")


def _detect_mime(data):
    if data[:4] == b"%PDF":
        return "application/pdf"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    raise ValueError("Не удалось прочитать изображение. Используйте JPG, PNG или PDF.")


def _ocr_extension(mime):
    return {
        "image/jpeg": "jpg",
        "image/png": "png",
        "image/gif": "gif",
        "application/pdf": "pdf",
    }.get(mime, "jpg")


def _pdf_first_page_png(pdf_bytes, page_num=1):
    try:
        import fitz
    except ImportError as e:
        raise RuntimeError("Для PDF установите pymupdf или добавьте GEMINI_API_KEY") from e
    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        idx = min(max(page_num, 1), len(doc)) - 1
        page = doc.load_page(idx)
        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
        return pix.tobytes("png")
    finally:
        doc.close()


def _image_bytes_from_input(image_url="", image_data=""):
    if image_data:
        mime, b64 = _parse_image_data(image_data)
        raw = base64.b64decode(b64)
        if mime == "application/pdf":
            return raw, "pdf"
        return raw, _ocr_extension(mime)

    if not image_url.startswith(("http://", "https://")):
        raise ValueError("Вставьте ссылку на учебник/фото или загрузите файл")

    raw = _fetch_bytes(image_url)
    kind = _content_kind(raw)
    if kind == "html":
        media_url = _resolve_media_from_html(raw.decode("utf-8", "ignore"), image_url)
        raw = _fetch_bytes(media_url)
        kind = _content_kind(raw)
    if kind == "pdf":
        return raw, "pdf"
    if kind == "image":
        mime = _detect_mime(raw)
        return raw, _ocr_extension(mime)
    raise ValueError("Не удалось получить фото или PDF по ссылке")


def _mime_for_ext(ext):
    if ext == "jpg":
        return "image/jpeg"
    if ext == "pdf":
        return "application/pdf"
    return f"image/{ext}"


def _upload_catbox(raw_bytes, ext):
    boundary = "----tort" + uuid.uuid4().hex
    filename = f"ocr.{ext}"
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="reqtype"\r\n\r\nfileupload\r\n'.encode(),
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="fileToUpload"; '
                f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'
            ).encode(),
            raw_bytes,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    req = urllib.request.Request(
        "https://catbox.moe/user/api.php",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "Mozilla/5.0 (compatible; TortOCR/1.0)",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        public_url = r.read().decode("utf-8", "ignore").strip()
    if not public_url.startswith("https://"):
        raise RuntimeError("catbox: invalid response")
    return public_url


def _upload_litterbox(raw_bytes, ext):
    boundary = "----tort" + uuid.uuid4().hex
    filename = f"ocr.{ext}"
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="reqtype"\r\n\r\nfileupload\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="time"\r\n\r\n1h\r\n'.encode(),
            (
                f'--{boundary}\r\nContent-Disposition: form-data; name="fileToUpload"; '
                f'filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'
            ).encode(),
            raw_bytes,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    req = urllib.request.Request(
        "https://litterbox.catbox.moe/resources/internals/api.php",
        data=body,
        headers={
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "User-Agent": "Mozilla/5.0 (compatible; TortOCR/1.0)",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        public_url = r.read().decode("utf-8", "ignore").strip()
    if not public_url.startswith("https://"):
        raise RuntimeError("litterbox: invalid response")
    return public_url


def _upload_public_image(raw_bytes, ext):
    """Публичная ссылка — только если inline OCR недоступен."""
    errors = []
    for upload in (_upload_litterbox, _upload_catbox):
        try:
            return upload(raw_bytes, ext)
        except Exception as e:
            errors.append(str(e))
    raise RuntimeError(f"Не удалось подготовить фото для OCR: {'; '.join(errors[:2])}")


def _parse_image_data(image_data):
    image_data = (image_data or "").strip()
    if image_data.startswith("data:"):
        header, b64 = image_data.split(",", 1)
        mime = header.split(";")[0].split(":")[1] if ":" in header else "image/jpeg"
        raw = base64.b64decode(b64)
        if mime == "application/pdf" or raw[:4] == b"%PDF":
            return "application/pdf", base64.b64encode(raw).decode()
        detected = _detect_mime(raw)
        return detected, base64.b64encode(raw).decode()
    raw = base64.b64decode(image_data)
    if raw[:4] == b"%PDF":
        return "application/pdf", base64.b64encode(raw).decode()
    detected = _detect_mime(raw)
    return detected, base64.b64encode(raw).decode()


def _gemini_ocr_pdf(pdf_bytes, page_num=1):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY не задан")
    b64 = base64.b64encode(pdf_bytes).decode()
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )
    payload = json.dumps(
        {
            "contents": [
                {
                    "parts": [
                        {"inline_data": {"mime_type": "application/pdf", "data": b64}},
                        {
                            "text": (
                                f"Распознай текст на странице {page_num} учебника. "
                                "Сохрани переносы строк. Только текст, без комментариев."
                            ),
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0},
        }
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "X-goog-api-key": GEMINI_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini PDF OCR: {_http_error_message(e)}") from e
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def _gemini_ocr_image(mime_type, b64_data):
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY не задан")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{GEMINI_MODEL}:generateContent"
    )
    payload = json.dumps(
        {
            "contents": [
                {
                    "parts": [
                        {"inline_data": {"mime_type": mime_type, "data": b64_data}},
                        {
                            "text": (
                                "Распознай весь текст на изображении учебника. "
                                "Сохрани переносы строк. Только текст, без комментариев."
                            ),
                        },
                    ]
                }
            ],
            "generationConfig": {"temperature": 0},
        }
    ).encode()
    req = urllib.request.Request(
        url,
        data=payload,
        headers={"Content-Type": "application/json", "X-goog-api-key": GEMINI_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Gemini OCR: {_http_error_message(e)}") from e
    parts = data["candidates"][0]["content"]["parts"]
    return "".join(p.get("text", "") for p in parts).strip()


def _deepseek_ocr_url(image_url):
    """DeepSeek OCR через Alem API — прямая https-ссылка (как в документации Alem)."""
    return _deepseek_ocr_content(
        [
            {"type": "image_url", "image_url": {"url": image_url.strip()}},
            {"type": "text", "text": "Free OCR."},
        ]
    )


def _deepseek_ocr_inline(mime_type, b64_data):
    """DeepSeek OCR с base64 data URL — без загрузки на сторонние хостинги."""
    data_url = f"data:{mime_type};base64,{b64_data}"
    return _deepseek_ocr_content(
        [
            {"type": "image_url", "image_url": {"url": data_url}},
            {"type": "text", "text": "Free OCR."},
        ]
    )


def _deepseek_ocr_content(content_parts):
    messages = [{"role": "user", "content": content_parts}]
    payload = json.dumps(
        {"model": "deepseek-ocr", "temperature": 0, "messages": messages}
    ).encode()
    req = urllib.request.Request(
        ALEM_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {KEYS['ocr']}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.loads(r.read())
        return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"DeepSeek OCR: {_http_error_message(e)}") from e


def ocr_extract(image_url="", image_data="", page=1):
    url = (image_url or "").strip()
    data = (image_data or "").strip()
    raw, ext = _image_bytes_from_input(image_url=url, image_data=data)

    if ext == "pdf":
        if GEMINI_API_KEY:
            try:
                return _gemini_ocr_pdf(raw, page_num=page)
            except RuntimeError:
                pass
        raw = _pdf_first_page_png(raw, page_num=page)
        ext = "png"

    mime = _mime_for_ext(ext)
    b64 = base64.b64encode(raw).decode()
    errors = []

    if GEMINI_API_KEY:
        try:
            return _gemini_ocr_image(mime, b64)
        except RuntimeError as e:
            errors.append(str(e))

    try:
        return _deepseek_ocr_inline(mime, b64)
    except RuntimeError as e:
        errors.append(str(e))

    if url.startswith(("http://", "https://")) and not data:
        try:
            return _deepseek_ocr_url(url)
        except RuntimeError as e:
            errors.append(str(e))

    try:
        public_url = _upload_public_image(raw, ext)
        return _deepseek_ocr_url(public_url)
    except RuntimeError as e:
        errors.append(str(e))

    detail = errors[-1] if errors else "OCR недоступен"
    raise RuntimeError(detail)


def stt_transcribe(audio_b64, filename="speech.webm"):
    audio_bytes = base64.b64decode(audio_b64.split(",")[-1])
    boundary = "----alem" + uuid.uuid4().hex
    body = b"".join(
        [
            f'--{boundary}\r\nContent-Disposition: form-data; name="model"\r\n\r\nspeech-to-text-kk\r\n'.encode(),
            f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(),
            audio_bytes,
            f"\r\n--{boundary}--\r\n".encode(),
        ]
    )
    req = urllib.request.Request(
        ALEM_AUDIO_URL,
        data=body,
        headers={
            "Authorization": f"Bearer {KEYS['stt']}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read()).get("text", "")
