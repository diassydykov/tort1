#!/usr/bin/env bash
# Обновление Tórt на сервере после git pull.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
  echo "Нет файла .env — скопируйте .env.example и заполните KEY_*"
  exit 1
fi

docker compose pull 2>/dev/null || true
docker compose build --pull
docker compose up -d
docker compose ps
curl -sf http://127.0.0.1:8000/health | head -c 500
echo
