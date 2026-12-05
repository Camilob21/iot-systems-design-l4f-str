#!/usr/bin/env bash
set -euo pipefail
for tool in python3 west cmake ninja docker; do
    command -v "$tool" || printf '%s: no disponible en PATH\n' "$tool"
done
python3 --version
if command -v west >/dev/null; then
    west --version
    west topdir || true
fi
if command -v docker >/dev/null; then
    docker compose version || true
fi
