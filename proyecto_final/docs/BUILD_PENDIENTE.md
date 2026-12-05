# Hoja de build · Cuatro firmwares verificados

Base comprobada por lectura. Workspace `/Users/nicocasper/IoT_Development_Systems`, Zephyr `2f0bc11264a8e72e214f3db0a3fa221eb022453a`, OpenThread `e4d97681c53ec1cc34af1404ad2960adda4ba691` y SDK Zephyr 1.0.1 con ambos toolchains. Los scripts invocan West desde el workspace activo y dejan cada build en `proyecto_final/build`.

| Rol | Board West | App → salida | Prerrequisito y comprobación del build | Estado |
|---|---|---|---|---|
| RCP | `esp32c6_devkitc/esp32c6/hpcore` | `firmware/rcp` → `build/rcp` | Flash medida de 16 MB. Overlay de capacidad aplicado. Se comprobó RCP, UART1 a 460800 y Thread 1.4 en el build. | PASS build, escritura y Spinel |
| BR | `esp32s3_devkitc/esp32s3/procpu` | `firmware/border_router` → `build/br` | Flash medida de 16 MB. PSRAM octal de 8 MB, Thread 1.4 y arranque manual verificados. | PASS build, escritura y Spinel |
| S | `esp32c6_devkitc/esp32c6/hpcore` | `firmware/node` → `build/s` | Flash de 16 MB, UART0 a 115200, MAX6675 y servidor UDP 5683. | PASS build, escritura y arranque |
| C | `esp32c6_devkitc/esp32c6/hpcore` | `firmware/node` → `build/c` | Placa actual de 8 MB, CP2102N, UART0 a 115200 y perfil cliente con salud UDP 5690. | PASS build, escritura y arranque |

Si hace falta reconstruir los firmwares, usa los perfiles y los overlays correspondientes a las unidades verificadas. Ejecuta desde `proyecto_final` en el workspace fijado.

```bash
bash scripts/build.sh --role rcp --extra-overlay "$PWD/config/overlays/rcp-flash-16mb.overlay" --execute
bash scripts/build.sh --role br --extra-overlay "$PWD/config/overlays/br-flash-16mb.overlay" --execute
bash scripts/build.sh --role s --console uart --extra-overlay "$PWD/config/overlays/node-flash-16mb.overlay" --execute
bash scripts/build.sh --role c --console uart --execute
```

H01 pasó con los cuatro builds y la escritura verificada. Para cualquier reconstrucción, conserva el comando, revisiones, toolchain, warnings, `zephyr/.config`, `zephyr/zephyr.dts`, uso de memoria y SHA-256. Verifica el puerto físico antes de flashear. [Montaje](HARDWARE.md) · [Inventario](../config/ports.example.yaml)

## Resultado · RCP

El RCP ESP32-C6 v0.2 del hub respondió a `esptool flash-id` con 16 MB. Se añadió [rcp-flash-16mb.overlay](../config/overlays/rcp-flash-16mb.overlay) y se compiló desde el workspace activo con SDK 1.0.1 y compilador GCC 14.3.0. El devicetree, el runner y el header de la imagen coinciden en 16 MB. El binario contiene Thread 1.4 y el UART1 de Spinel a 460800 baudios. Se observó la advertencia heredada del proveedor de claves de PSA ITS.

```bash
project_root=/Users/nicocasper/iot-systems-design-l4f/proyecto_final
zephyr_workspace=/Users/nicocasper/IoT_Development_Systems
mkdir -p "$project_root/build/.tmp"
export PATH="$zephyr_workspace/.venv/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$project_root/build/.tmp"
cd "$zephyr_workspace"
west build -p auto -b esp32c6_devkitc/esp32c6/hpcore \
  -d "$project_root/build/rcp" "$project_root/firmware/rcp" -- \
  "-DZEPHYR_SDK_INSTALL_DIR=/Users/nicocasper/zephyr-sdk-1.0.1" \
  "-DUSER_CACHE_DIR=$project_root/build/.zephyr-cache" \
  "-DUSE_CCACHE=0" \
  "-DEXTRA_DTC_OVERLAY_FILE=$project_root/config/overlays/rcp-flash-16mb.overlay"
```

El runner ESP32 escribió 324944 bytes en `0x0` en `/dev/cu.usbmodem5B140623681` y verificó el hash en la placa. Se reinició el RCP. El BR del proyecto consultó la versión del RCP y devolvió `Done`. Antes de un flasheo futuro, confirmar la placa y el puerto actuales.

## Resultado · BR

Para reproducir el build del BR, aplica el mismo entorno del comando anterior con el board `esp32s3_devkitc/esp32s3/procpu`, la aplicación `firmware/border_router` y el directorio `build/br`. Usa el [overlay medido del BR](../config/overlays/br-flash-16mb.overlay) en `EXTRA_DTC_OVERLAY_FILE`. El build mantuvo los tres wrappers del Lab 5. Se grabó en el puerto verificado de la S3 y pasó `ot rcp version`. Los builds de C y S se registran más abajo.

## Resultado histórico · C anterior de 4 MB

El build usa el mismo workspace, SDK y caché local que el RCP. Para reproducirlo, usa aplicación `firmware/node` y salida `build/c`. Agrega `-DEXTRA_CONF_FILE=.../firmware/node/profiles/client.conf`, `-DEXTRA_DTC_OVERLAY_FILE=.../config/overlays/node-flash-4mb.overlay` y `-DCONFIG_L4F_OBSERVE=n`, con las rutas absolutas del proyecto. La consola es UART0 a 115200 y el nodo expone salud en UDP 5690 por perfil.

## Resultado · C actual de 8 MB

El C de reemplazo es ESP32-C6 v0.1 de 8 MB. Se repitió el comando de build de C con `EXTRA_DTC_OVERLAY_FILE` vacío para usar la capacidad del board base. Los 4 MB corresponden a la placa anterior. La imagen actual tiene SHA-256 `6eaba627883e9ba8afd4ba067372731b5e268b6905e663a38ce158c24ed7bea7`. Se grabó con `bash scripts/flash.sh --role c --port /dev/cu.usbserial-1230 --execute` y el runner verificó los 602912 bytes escritos. El arranque confirmó el perfil `SoilSense C health, UDP 5690` y la consola respondió a `ot version` y `ot state`. La incorporación de C a Thread se verificó después junto con BR y S. [Pruebas](PRUEBAS.md)

## Resultado · S de 16 MB

S apareció en el puerto físico del hub liberado por C. `esptool flash-id` identificó ESP32-C6 v0.2 de 16 MB en `/dev/cu.usbmodem5B140624081`. El build usó `profiles/server.conf` y los overlays `sensors/max6675.overlay` y `config/overlays/node-flash-16mb.overlay` con el SDK 1.0.1. Se verificaron Thread 1.4, SPI, MAX6675 y puerto de consola 115200. SHA-256 de `build/s/zephyr/zephyr.bin`: `0cc71446dd79fbfcf221ad08d176835b8a0db17d6b2089c515481c8b24c8eea0`.

Se ejecutó `bash scripts/flash.sh --role s --port /dev/cu.usbmodem5B140624081 --execute`. El runner escribió 617856 bytes y verificó el hash. La consola mostró `SoilSense S, UDP 5683` y `MAX6675 state: ok, error 0`. El comando `health` devolvió `sensor: ok` y `read_fail: 0`. La lectura por CoAP y su publicación en Grafana real se verificaron después. Queda registrar la prueba con un estímulo térmico controlado. [Pruebas](PRUEBAS.md)
