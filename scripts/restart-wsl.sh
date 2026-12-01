#!/usr/bin/env bash
# Скрипт для перезапуска проекта в WSL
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

echo "🔄 Перезапуск проекта unmatched..."
docker compose down
docker compose up -d

echo ""
echo "📊 Статус контейнеров:"
docker compose ps

echo ""
echo "✅ Проект перезапущен!"
