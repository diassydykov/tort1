"""
Tórt — AI-генератор тренажёров | AlemPlus 2026

Переменные окружения: см. .env.example
Локальная разработка: DEV_MODE=1 DEMO_BILLING=1 ENABLE_ADMIN_RESET=1
"""
import os
import threading
from http.server import ThreadingHTTPServer

from config import DEV_MODE, PORT
from db import db_init, db_reset_all_users
from server import Handler

if __name__ == "__main__":
    print("=" * 60)
    print(f"🌐 Сервер: http://localhost:{PORT}")
    if DEV_MODE:
        print("⚙️  DEV_MODE=1 — секреты необязательны, демо-функции через env")
    print("⏹  Стоп: Ctrl+C")
    print("=" * 60)

    def init_db_bg():
        try:
            db_init()
            print("✅ PostgreSQL подключён")
            if os.environ.get("RESET_USERS") == "1":
                db_reset_all_users()
                print("🗑  Все аккаунты удалены")
        except Exception as e:
            print(f"⚠️  PostgreSQL недоступен: {e}")
            print("    Сайт откроется, но вход/регистрация не будут работать")

    threading.Thread(target=init_db_bg, daemon=True).start()
    ThreadingHTTPServer(("", PORT), Handler).serve_forever()
