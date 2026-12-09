# Compilar la alarma sin cambiar ni flashear la placa

La alarma es optativa y solo existe en el perfil S. Sin los fragmentos STR y sin el overlay de alarma se reconstruye el perfil original. La S de 16 MiB ya tiene instalado el firmware IoT + STR validado; no hay que volver a programarla para el montaje. Para otra unidad, volver a verificar geometría y recuperación. **El build con GPIO emulado nunca debe flashearse**. Véase el [informe final](INFORME_FINAL_STR.md).

## Comprobar la lógica en WSL

Ejecutar desde la raíz del repositorio. Solo requiere `cc`; no contacta servicios ni placas.

```bash
(
  set -eu
  scratch=$(mktemp -d)
  trap 'rm -f "$scratch/test"; rmdir "$scratch"' EXIT
  src=proyecto_final/firmware/node/src
  cc -std=c11 -Wall -Wextra -Werror -pedantic -fsanitize=undefined -I "$src" \
    proyecto_final/str/tests/test_rt_alarm.c "$src/rt_alarm_logic.c" -o "$scratch/test"
  "$scratch/test"
)
```

Deben pasar los grupos `hysteresis`, `sensor`, `gpio` y `overload`. Los valores del sensor y GPIO de estas pruebas son simulados.

## Reconstruir un perfil S en un directorio nuevo

Ejecutar una sola compilación a la vez con `west build -o=-j1` y `CMAKE_BUILD_PARALLEL_LEVEL=1`. En un build nuevo, un lanzador local de Ninja que imponga `-j1`, pasado mediante `-DCMAKE_MAKE_PROGRAM`, cubre también las pruebas internas de CMake. Los registros de invocaciones, RAM, swap y disco están en [PROGRESO](PROGRESO.md).

Usar el comando del [registro de línea base](PROGRESO.md#cómo-volver-a-compilar-sin-sobrescribir-la-base), manteniendo los dos overlays originales. Para **compilar con GPIO emulado**, reemplazar únicamente sus dos argumentos de fragmentos y overlays por:

```bash
"-DEXTRA_CONF_FILE=$project/firmware/node/profiles/server.conf;$project/firmware/node/profiles/rt_alarm.conf;$project/firmware/node/profiles/rt_alarm_diagnostics.conf"
"-DEXTRA_DTC_OVERLAY_FILE=$project/firmware/node/sensors/max6675.overlay;$project/config/overlays/node-flash-16mb.overlay;$project/str/tests/compile-only.overlay"
```

Comprobar en `zephyr/.config` que `CONFIG_L4F_NODE_SERVER=y` y `CONFIG_L4F_RT_ALARM=y`; en `zephyr/zephyr.dts`, confirmar que `l4f-alarm-led` apunta al emulador. No usar el overlay emulado en un binario de despliegue. Sin un alias activo con propiedad `gpios`, el build habilitado debe fallar.

Para verificar la fuente de tiempo en el ELF de ESP32-C6, desde la raíz ejecutar:

```bash
bash proyecto_final/str/tests/check_rt_alarm_clock.sh \
  "$HOME/zephyr-sdk-1.0.1/gnu/riscv64-zephyr-elf/bin/riscv64-zephyr-elf-objdump" \
  "$output/zephyr/zephyr.elf"
```

El chequeo verifica el reloj enlazado; no ejecuta el firmware ni mide los plazos.

Para la placa S con GPIO10, usar `config/overlays/node-rt-alarm-gpio10.overlay` **en lugar del overlay emulado**, sin quitar el del MAX6675. Mantener el overlay de flash de 16 MiB solo cuando corresponda a la capacidad verificada. Para otro modelo no reutilizar ese GPIO por suposición: partir de `config/overlays/node-rt-alarm.overlay.example` y verificar el pin y la geometría. El fragmento de diagnóstico es opcional. Consultar la [puerta de programación y recuperación](HITO_D_INTEGRACION.md#2-puerta-de-recuperación-y-autorización) antes de abrir la conexión con la placa.

## Interpretar el diagnóstico y volver atrás

- `rt_alarm_stats` solo existe con `CONFIG_L4F_RT_ALARM_DIAGNOSTICS=y`. Estado: `0` sin datos, `1` sano, `2` fallo de lectura, `3` fallo GPIO. `late_jobs` se refiere a trabajos ejecutados después del plazo; `coalesced` son liberaciones sin trabajo propio. Los campos `max_*_cycles` se convierten a segundos dividiendo por `cycles_per_second`; `max_sample_ms` ya está en milisegundos. Ver [RET](RET.md) para los límites de cada medida.
- Para volver al perfil original de software, compilar solo `server.conf` y los overlays originales, o conservar y utilizar la base del Hito A bajo `proyecto_final/build/str-baseline`. No se necesita retirar código de la rama.
- Restaurar físicamente exige una aprobación separada. Antes, comprobar el hash de `proyecto_final/build/str-baseline-recovery.tar.gz`, verificar que la placa y el puerto sean los de S y que pueda preservarse su estado Thread por el procedimiento privado autorizado. El paquete no contiene una copia de ese estado. El runner previsto y sus offsets están en `zephyr/runners.yaml`; el script histórico del Mac no acepta directamente puertos WSL. No hacer borrado masivo, no probar en C/BR/RCP y no usar el binario emulado para recuperación.
