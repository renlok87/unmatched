#!/usr/bin/env bash
# Скрипт для запуска проекта в WSL через Docker Compose
set -euo pipefail

if grep -qi microsoft /proc/version 2>/dev/null; then
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
else
    WIN_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    WIN_PROJECT_DIR="$(dirname "$WIN_SCRIPT_DIR")"
    if command -v cygpath >/dev/null 2>&1; then
        WIN_PROJECT_DIR="$(cygpath -w "$WIN_PROJECT_DIR")"
    fi
    PROJECT_DIR="$(wsl -d Ubuntu -e wslpath -u "$WIN_PROJECT_DIR" | tr -d '\r')"
    echo "🔄 Перенаправление в WSL ($PROJECT_DIR)..."
    exec wsl -d Ubuntu --cd "$PROJECT_DIR" -e bash "scripts/$(basename "$0")" "$@"
fi

if [ ! -d "$PROJECT_DIR" ]; then
    echo "Ошибка: Директория проекта не найдена: $PROJECT_DIR" >&2
    exit 1
fi

cd "$PROJECT_DIR"

echo "🚀 Запуск проекта unmatched в Docker..."
echo "📂 Директория: $PROJECT_DIR"

docker compose up -d

echo ""
echo "📊 Статус контейнеров:"
docker compose ps

echo ""
echo "✅ Проект запущен!"
echo ""
echo "🌐 Доступные сервисы:"
echo "   - GraphQL API:    http://localhost:3000/graphql"
echo "   - Health Check:   http://localhost:3000/health"
echo "   - PostgreSQL:     localhost:5433"
echo "   - Redis:          localhost:6379"
echo ""
echo "Для остановки проекта используйте: npm run docker:stop"
