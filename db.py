import os

from psycopg2 import pool as pgpool

from config import DB, MIGRATIONS_DIR

_POOL = None


def db_pool():
    global _POOL
    if _POOL is None:
        _POOL = pgpool.SimpleConnectionPool(1, 8, **DB)
    return _POOL


def db_exec(query, args=(), fetch=None):
    pool = db_pool()
    conn = pool.getconn()
    try:
        with conn.cursor() as cur:
            cur.execute(query, args)
            result = None
            if fetch == "one":
                result = cur.fetchone()
            elif fetch == "all":
                result = cur.fetchall()
            conn.commit()
            return result
    except Exception:
        conn.rollback()
        raise
    finally:
        pool.putconn(conn)


def db_ping():
    try:
        db_exec("SELECT 1", fetch="one")
        return True, None
    except Exception as exc:
        return False, str(exc)


def _ensure_migrations_table():
    db_exec(
        """CREATE TABLE IF NOT EXISTS schema_migrations (
        version TEXT PRIMARY KEY,
        applied_at TIMESTAMP DEFAULT now())"""
    )


def db_run_migrations():
    _ensure_migrations_table()
    if not os.path.isdir(MIGRATIONS_DIR):
        return
    applied = {
        row[0]
        for row in (db_exec("SELECT version FROM schema_migrations", fetch="all") or [])
    }
    pool = db_pool()
    for fname in sorted(os.listdir(MIGRATIONS_DIR)):
        if not fname.endswith(".sql") or fname in applied:
            continue
        path = os.path.join(MIGRATIONS_DIR, fname)
        with open(path, encoding="utf-8") as f:
            sql = f.read()
        conn = pool.getconn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                cur.execute(
                    "INSERT INTO schema_migrations (version) VALUES (%s)",
                    (fname,),
                )
            conn.commit()
            print(f"  ✓ migration {fname}")
        except Exception:
            conn.rollback()
            raise
        finally:
            pool.putconn(conn)


def db_init():
    db_run_migrations()


def db_reset_all_users():
    try:
        db_exec("TRUNCATE app_worksheets, app_sessions, app_users RESTART IDENTITY CASCADE")
    except Exception:
        db_exec("DELETE FROM app_worksheets")
        db_exec("DELETE FROM app_sessions")
        db_exec("DELETE FROM app_users")
