import hashlib
import json
import secrets
import time

from config import PLAN_LIMITS, SESSION_MAX_AGE, COOKIE_SECURE
from db import db_exec

SELECT_USER = "SELECT id,email,pass_hash,name,plan,usage_count,usage_period FROM app_users"


def hash_pw(password, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 100_000)
    return f"{salt}${h.hex()}"


def verify_pw(password, stored):
    try:
        salt, _ = stored.split("$", 1)
        return hash_pw(password, salt) == stored
    except Exception:
        return False


def current_period():
    return time.strftime("%Y-%m")


def user_create(email, password, name):
    row = db_exec(
        "INSERT INTO app_users (email,pass_hash,name,usage_period) VALUES (%s,%s,%s,%s) RETURNING id",
        (email.lower().strip(), hash_pw(password), name, current_period()),
        fetch="one",
    )
    return row[0]


def user_by_email(email):
    return db_exec(f"{SELECT_USER} WHERE email=%s", (email.lower().strip(),), fetch="one")


def user_by_id(uid):
    return db_exec(f"{SELECT_USER} WHERE id=%s", (uid,), fetch="one")


def user_public(row):
    if not row:
        return None
    uid, email, _, name, plan, usage, period = row
    if period != current_period():
        usage = 0
    limit = PLAN_LIMITS.get(plan, 5)
    return {
        "id": uid,
        "email": email,
        "name": name,
        "plan": plan,
        "usage": usage,
        "limit": None if limit >= 10**9 else limit,
    }


def user_can_generate(row):
    _, _, _, _, plan, usage, period = row
    if period != current_period():
        usage = 0
    return usage < PLAN_LIMITS.get(plan, 5)


def user_inc_usage(uid):
    p = current_period()
    db_exec(
        "UPDATE app_users SET usage_count=CASE WHEN usage_period=%s THEN usage_count+1 ELSE 1 END, usage_period=%s WHERE id=%s",
        (p, p, uid),
    )


def user_set_plan(uid, plan):
    db_exec("UPDATE app_users SET plan=%s WHERE id=%s", (plan, uid))


def ws_save(uid, title, content, meta):
    row = db_exec(
        "INSERT INTO app_worksheets (user_id,title,content,meta) VALUES (%s,%s,%s,%s) RETURNING id",
        (uid, title, content, json.dumps(meta, ensure_ascii=False)),
        fetch="one",
    )
    return row[0]


def ws_list(uid):
    rows = db_exec(
        "SELECT id,title,created_at FROM app_worksheets WHERE user_id=%s ORDER BY id DESC LIMIT 50",
        (uid,),
        fetch="all",
    ) or []
    return [{"id": r[0], "title": r[1], "date": r[2].strftime("%d.%m.%Y %H:%M")} for r in rows]


def ws_get(uid, wid):
    r = db_exec(
        "SELECT id,title,content FROM app_worksheets WHERE id=%s AND user_id=%s",
        (wid, uid),
        fetch="one",
    )
    return {"id": r[0], "title": r[1], "content": r[2]} if r else None


def session_cookie(token):
    flags = f"sid={token}; Path=/; HttpOnly; SameSite=Lax; Max-Age={SESSION_MAX_AGE}"
    if COOKIE_SECURE:
        flags += "; Secure"
    return flags


def new_session(uid):
    token = secrets.token_urlsafe(32)
    db_exec("INSERT INTO app_sessions (token,user_id) VALUES (%s,%s)", (token, uid))
    return token


def session_uid(token):
    if not token:
        return None
    row = db_exec("SELECT user_id FROM app_sessions WHERE token=%s", (token,), fetch="one")
    return row[0] if row else None


def session_destroy(token):
    if token:
        db_exec("DELETE FROM app_sessions WHERE token=%s", (token,))
