#!/usr/bin/env bash
# Первичная настройка Ubuntu 24.04 на Hetzner для Tórt.
# Запуск на сервере: bash hetzner-bootstrap.sh
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Запустите от root: sudo bash hetzner-bootstrap.sh"
  exit 1
fi

apt-get update
apt-get upgrade -y
apt-get install -y git curl ca-certificates ufw

if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sh
fi

apt-get install -y docker-compose-plugin nginx certbot python3-certbot-nginx

ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

APP_DIR="/opt/tort"
mkdir -p "${APP_DIR}"

cat <<'NOTE'

✅ Docker и firewall готовы.

Дальше (от обычного пользователя с доступом к git):

  1) Клонируйте репозиторий:
     sudo git clone https://github.com/YOUR_USER/tort.git ${APP_DIR}
     sudo chown -R $SUDO_USER:$SUDO_USER ${APP_DIR}

  2) Создайте .env из .env.example и вставьте KEY_* из .env.local:
     cd ${APP_DIR}
     cp .env.example .env
     nano .env

     Минимум для старта без домена (доступ по IP):
       DEV_MODE=0
       COOKIE_SECURE=0
       DEMO_BILLING=1
       ENABLE_ADMIN_RESET=0

  3) Запуск:
     docker compose up -d --build
     curl -s http://127.0.0.1:8000/health

  4) Nginx (прокси на :8000) — см. deploy/nginx.conf.example
     Пока без домена: server_name _; и listen 80;

  5) Когда купите домен:
     certbot --nginx -d your-domain.kz
     В .env: COOKIE_SECURE=1

NOTE
