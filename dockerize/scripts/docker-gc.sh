#!/bin/sh
set -eu

echo "Останавливаем контейнер dockerize-app (если запущен)..."
docker stop dockerize-app 2>/dev/null || true

echo "Удаляем остановленные контейнеры..."
docker container prune -f

echo "Удаляем неиспользуемые образы (dangling)..."
docker image prune -f

echo "Очищаем build cache..."
docker builder prune -f

echo "Готово."
