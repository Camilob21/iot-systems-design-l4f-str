#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)

if [[ $# -eq 0 ]]; then
    printf 'Plan: crear o reutilizar %s/.venv e instalar el paquete host del proyecto.\n' "$project"
    printf 'Para proceder: bash scripts/setup_host.sh --execute\n'
    exit 0
fi
if [[ $# -ne 1 || $1 != --execute ]]; then
    printf 'Uso: %s [--execute]\n' "$0" >&2
    exit 2
fi

python3 -m venv "$project/.venv"
"$project/.venv/bin/python" -m pip install -e "$project/host[dev]"
"$project/.venv/bin/python" -m pip check
