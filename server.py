import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler

from ai import (
    gemini_generate,
    normalize_school_math,
    ocr_extract,
    resolve_output_lang,
    stt_transcribe,
    stream_chat_completion,
    system_prompt,
)
from auth import (
    new_session,
    session_cookie,
    session_destroy,
    session_uid,
    user_by_email,
    user_by_id,
    user_can_generate,
    user_create,
    user_inc_usage,
    user_public,
    user_set_plan,
    verify_pw,
    ws_get,
    ws_list,
    ws_save,
)
import config
from db import db_ping, db_reset_all_users
from rate_limit import allow as rate_limit_allow

with open(config.INDEX_HTML, encoding="utf-8") as f:
    PAGE = f.read()

MAX_JSON_BYTES = 512 * 1024
MAX_PROMPT_CHARS = 20_000
MAX_TITLE_CHARS = 500


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _cookies(self):
        out = {}
        for part in self.headers.get("Cookie", "").split(";"):
            if "=" in part:
                k, v = part.strip().split("=", 1)
                out[k] = v
        return out

    def _auth_uid(self):
        return session_uid(self._cookies().get("sid"))

    def _read_json(self):
        n = int(self.headers.get("Content-Length", 0))
        if n > MAX_JSON_BYTES:
            raise ValueError("payload too large")
        if n <= 0:
            return {}
        raw = self.rfile.read(n)
        try:
            return json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError("invalid json") from e

    def _json(self, obj, code=200, set_cookie=None):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        if set_cookie:
            self.send_header("Set-Cookie", set_cookie)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _chunk(self, text):
        data = text.encode()
        self.wfile.write(f"{len(data):X}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()

    def log_message(self, fmt, *args):
        print(f"  → {fmt % args}")

    def _client_ip(self):
        xff = self.headers.get("X-Forwarded-For", "")
        if xff:
            return xff.split(",")[0].strip()
        return self.client_address[0]

    def _rate_limited(self, bucket, limit=None, uid=None):
        limit = limit or config.RATE_LIMIT_API
        keys = [f"{bucket}:ip:{self._client_ip()}"]
        if uid:
            keys.append(f"{bucket}:uid:{uid}")
        for key in keys:
            if not rate_limit_allow(key, limit, config.RATE_LIMIT_WINDOW):
                self._json({"error": "Слишком много запросов. Подождите минуту."}, 429)
                return True
        return False

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            body = PAGE.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/subject_program.js":
            path = os.path.join(config.STATIC_DIR, "subject_program.js")
            with open(path, encoding="utf-8") as f:
                body = f.read().encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "public, max-age=3600")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/health":
            db_ok, db_err = db_ping()
            body = {"ok": db_ok, "db": db_ok}
            if db_err:
                body["db_error"] = db_err
            self._json(body, 200 if db_ok else 503)
        elif self.path == "/api/config":
            self._json(config.public_config())
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        try:
            p = self.path
            uid = self._auth_uid()
            if p in ("/api/register", "/api/login"):
                if self._rate_limited("auth", config.RATE_LIMIT_AUTH):
                    return
            elif p in ("/api/generate", "/api/ocr", "/api/transcribe"):
                if self._rate_limited("ai", config.RATE_LIMIT_AI, uid=uid):
                    return
            elif p.startswith("/api/"):
                if self._rate_limited("api", config.RATE_LIMIT_API, uid=uid):
                    return
            if p == "/api/register":
                return self._register()
            if p == "/api/login":
                return self._login()
            if p == "/api/logout":
                return self._logout()
            if p == "/api/me":
                return self._me()
            if p == "/api/generate":
                return self._generate()
            if p == "/api/ocr":
                return self._ocr()
            if p == "/api/transcribe":
                return self._transcribe()
            if p == "/api/upgrade":
                return self._upgrade()
            if p == "/api/history":
                return self._history()
            if p == "/api/worksheet":
                return self._worksheet()
            if p == "/api/admin-reset":
                return self._admin_reset()
            self._json({"error": "not found"}, 404)
        except ValueError as e:
            msg = str(e)
            code = 413 if "too large" in msg else 400
            self._json({"error": msg}, code)
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def _admin_reset(self):
        if not config.ENABLE_ADMIN_RESET:
            return self._json({"error": "Сброс отключён"}, 404)
        d = self._read_json()
        if d.get("key") != config.ADMIN_RESET_KEY:
            return self._json({"error": "Неверный ключ"}, 403)
        db_reset_all_users()
        return self._json({"ok": True, "message": "Все аккаунты и история удалены"})

    def _register(self):
        d = self._read_json()
        email = (d.get("email") or "").strip()
        password = d.get("password") or ""
        name = (d.get("name") or "").strip() or "Учитель"
        if "@" not in email or len(password) < 8:
            return self._json({"error": "Email или пароль (мин. 8 символов)"}, 400)
        if user_by_email(email):
            return self._json({"error": "Email уже зарегистрирован"}, 400)
        uid = user_create(email, password, name)
        token = new_session(uid)
        self._json({"user": user_public(user_by_id(uid))}, set_cookie=session_cookie(token))

    def _login(self):
        d = self._read_json()
        row = user_by_email(d.get("email") or "")
        if not row:
            return self._json({"error": "Пользователь не зарегистрирован"}, 401)
        if not verify_pw(d.get("password") or "", row[2]):
            return self._json({"error": "Неверный пароль"}, 401)
        token = new_session(row[0])
        self._json({"user": user_public(row)}, set_cookie=session_cookie(token))

    def _logout(self):
        session_destroy(self._cookies().get("sid"))
        self._json({"ok": True}, set_cookie="sid=; Path=/; Max-Age=0")

    def _me(self):
        token = self._cookies().get("sid")
        uid = session_uid(token)
        if not uid:
            return self._json({"user": None})
        self._json({"user": user_public(user_by_id(uid))}, set_cookie=session_cookie(token))

    def _finish_generation(self, text, uid, d):
        if text and "[Ошибка" not in text:
            try:
                user_inc_usage(uid)
                ws_save(uid, d.get("title", "Тренажёр"), text, d.get("meta", {}))
            except Exception:
                pass

    def _stream_text(self, text, uid, d, chunk_size=80):
        """Chunked response so the client can show text (and answers) while loading."""
        text = normalize_school_math(text)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Transfer-Encoding", "chunked")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        for i in range(0, len(text), chunk_size):
            self._chunk(text[i : i + chunk_size])
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except Exception:
            pass
        self._finish_generation(text, uid, d)

    def _generate(self):
        uid = self._auth_uid()
        if not uid:
            return self._json({"error": "Войдите в аккаунт"}, 401)
        row = user_by_id(uid)
        if not user_can_generate(row):
            return self._json({"error": "limit", "message": "Лимит исчерпан"}, 402)
        d = self._read_json()
        lang = resolve_output_lang(d)
        system = system_prompt(lang)
        user_prompt = (d.get("prompt") or "")[:MAX_PROMPT_CHARS]
        title = (d.get("title") or "Тренажёр")[:MAX_TITLE_CHARS]
        d["title"] = title
        d["lang"] = lang
        messages = [{"role": "system", "content": system}, {"role": "user", "content": user_prompt}]
        use_gemini = bool(config.GEMINI_API_KEY) and lang != "kz"
        if use_gemini:
            try:
                text = gemini_generate(system, user_prompt)
                return self._stream_text(text, uid, d)
            except Exception as e:
                return self._stream_text(f"\n[Ошибка: {e}]", uid, d)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        collected = []
        try:
            for delta in stream_chat_completion(lang, messages):
                collected.append(delta)
                self._chunk(delta)
        except Exception as e:
            self._chunk(f"\n[Ошибка: {e}]")
        try:
            self.wfile.write(b"0\r\n\r\n")
            self.wfile.flush()
        except Exception:
            pass
        self._finish_generation(normalize_school_math("".join(collected)), uid, d)

    def _ocr(self):
        if not self._auth_uid():
            return self._json({"error": "Войдите"}, 401)
        d = self._read_json()
        image_url = (d.get("image_url") or "").strip()
        image_data = (d.get("image_data") or "").strip()
        if not image_url and not image_data:
            return self._json({"error": "Укажите ссылку или загрузите фото"}, 400)
        try:
            self._json({"text": ocr_extract(image_url=image_url, image_data=image_data)})
        except ValueError as e:
            return self._json({"error": str(e)}, 400)
        except Exception as e:
            msg = str(e)
            if "HTTP Error 400" in msg and "прямую" not in msg.lower():
                msg += ". Используйте прямую ссылку на .jpg/.png (не страницу Google Drive)."
            return self._json({"error": msg}, 500)

    def _transcribe(self):
        if not self._auth_uid():
            return self._json({"error": "Войдите"}, 401)
        d = self._read_json()
        try:
            self._json({"text": stt_transcribe(d.get("audio", ""), d.get("filename", "speech.webm"))})
        except Exception as e:
            self._json({"error": str(e)}, 500)

    def _upgrade(self):
        if not config.DEMO_BILLING:
            return self._json({"error": "Оплата недоступна. Свяжитесь с администратором."}, 403)
        uid = self._auth_uid()
        if not uid:
            return self._json({"error": "Войдите"}, 401)
        plan = self._read_json().get("plan", "pro")
        if plan not in ("pro", "school", "free"):
            return self._json({"error": "Неизвестный тариф"}, 400)
        user_set_plan(uid, plan)
        self._json({"user": user_public(user_by_id(uid))})

    def _history(self):
        uid = self._auth_uid()
        if not uid:
            return self._json({"error": "Войдите"}, 401)
        self._json({"items": ws_list(uid)})

    def _worksheet(self):
        uid = self._auth_uid()
        if not uid:
            return self._json({"error": "Войдите"}, 401)
        ws = ws_get(uid, self._read_json().get("id"))
        self._json({"worksheet": ws} if ws else {"error": "not found"})
