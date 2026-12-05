#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
workspace=${L4F_ZEPHYR_WORKSPACE:-/Users/nicocasper/IoT_Development_Systems}
west_bin=${L4F_WEST:-"$workspace/.venv/bin/west"}
role=
port=
run=false

usage() {
    printf 'Uso: %s --role s|c|br|rcp --port /dev/cu.PUERTO_CONFIRMADO [--execute]\n' "$0" >&2
    exit 2
}
while (($#)); do
    case $1 in
        --role) (($# >= 2)) || usage; role=$2; shift 2 ;;
        --port) (($# >= 2)) || usage; port=$2; shift 2 ;;
        --execute) run=true; shift ;;
        *) usage ;;
    esac
done

case "$role" in s|c|br|rcp) ;; *) usage ;; esac
[[ $port == /dev/cu.* ]] || usage
build="$project/build/$role"
args=(flash --no-rebuild -d "$build" --esp-device "$port")
printf 'Rol: %s · Puerto indicado: %s\n' "$role" "$port"
printf '%q ' "$west_bin" "${args[@]}"
printf '\n'
$run || exit 0
[[ -x $west_bin && -c $port && -f $build/zephyr/zephyr.bin && -f $build/zephyr/runners.yaml ]] || {
    printf 'Falta un artefacto o el puerto confirmado ya no está disponible.\n' >&2
    exit 1
}
if [[ $role == s || $role == c ]]; then
    [[ $role == s ]] && setting=L4F_NODE_SERVER || setting=L4F_NODE_CLIENT
    grep -q "^CONFIG_${setting}=y$" "$build/zephyr/.config" || {
        printf 'El perfil compilado no coincide con el rol %s.\n' "$role" >&2
        exit 1
    }
else
    [[ $role == br ]] && app=border_router || app=rcp
    grep -Fxq "APPLICATION_SOURCE_DIR:PATH=$project/firmware/$app" "$build/CMakeCache.txt" || {
        printf 'La aplicación compilada no coincide con el rol %s.\n' "$role" >&2
        exit 1
    }
fi
cd -- "$workspace"
export PATH="$(dirname -- "$west_bin"):$PATH"
exec "$west_bin" "${args[@]}"
