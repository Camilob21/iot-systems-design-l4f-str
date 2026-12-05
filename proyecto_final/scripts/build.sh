#!/usr/bin/env bash
set -euo pipefail
project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)
workspace=${L4F_ZEPHYR_WORKSPACE:-/Users/nicocasper/IoT_Development_Systems}
west_bin=${L4F_WEST:-"$workspace/.venv/bin/west"}
sdk=${ZEPHYR_SDK_INSTALL_DIR:-/Users/nicocasper/zephyr-sdk-1.0.1}
role=
console=
overlay=
observe=false
run=false

usage() {
    printf 'Uso: %s --role s|c|br|rcp [--console uart|usb] [--extra-overlay ruta-absoluta] [--observe] [--execute]\n' "$0" >&2
    exit 2
}

while (($#)); do
    case $1 in
        --role) (($# >= 2)) || usage; role=$2; shift 2 ;;
        --console) (($# >= 2)) || usage; console=$2; shift 2 ;;
        --extra-overlay) (($# >= 2)) || usage; overlay=$2; shift 2 ;;
        --observe) observe=true; shift ;;
        --execute) run=true; shift ;;
        *) usage ;;
    esac
done

board=esp32c6_devkitc/esp32c6/hpcore
conf=
overlays=
case "$role" in
    s|c)
        app="$project/firmware/node"
        case "$console" in uart|usb) ;; *) usage ;; esac
        profile=client
        if [[ $role == s ]]; then
            profile=server
            overlays="$app/sensors/max6675.overlay"
        fi
        conf="$app/profiles/$profile.conf"
        if [[ $console == usb ]]; then
            conf="$conf;$app/usb_console.conf"
            overlays="${overlays:+$overlays;}$app/usb_console.overlay"
        fi
        ;;
    br) app="$project/firmware/border_router"; board=esp32s3_devkitc/esp32s3/procpu ;;
    rcp) app="$project/firmware/rcp" ;;
    *) usage ;;
esac

if [[ -n $overlay ]]; then
    [[ $overlay == /* && -f $overlay ]] || usage
    overlays="${overlays:+$overlays;}$overlay"
fi

build="$project/build/$role"
args=(build -p auto -b "$board" -d "$build" "$app" -- "-DZEPHYR_SDK_INSTALL_DIR=$sdk"
      "-DEXTRA_CONF_FILE=$conf" "-DEXTRA_DTC_OVERLAY_FILE=$overlays")

if $observe; then
    [[ $role == s || $role == c ]] || usage
    args+=("-DCONFIG_L4F_OBSERVE=y")
else
    if [[ $role == s || $role == c ]]; then args+=("-DCONFIG_L4F_OBSERVE=n"); fi
fi

printf 'Workspace: %s\n' "$workspace"
printf '%q ' "$west_bin" "${args[@]}"
printf '\n'
$run || exit 0
[[ -x $west_bin && -d $workspace/.west && -f $app/CMakeLists.txt ]] || {
    printf 'Falta el entorno West o la aplicación del rol %s.\n' "$role" >&2
    exit 1
}
cd -- "$workspace"
export PATH="$(dirname -- "$west_bin"):$PATH"
exec "$west_bin" "${args[@]}"
