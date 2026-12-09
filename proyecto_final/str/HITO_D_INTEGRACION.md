# Hito D — Integración física de la alarma en S

**Cierre:** S ya ejecuta el firmware IoT + STR verificado y no necesita otro flasheo. Las puertas e instrucciones siguientes son el registro histórico previo a esa instalación, no una orden de repetirla. El [informe final](INFORME_FINAL_STR.md) documenta el resultado. El overlay asigna GPIO10 activo en alto al LED externo para `esp32c6_devkitc/esp32c6/hpcore`; el perfil emulado es solo de compilación.

## 1. Conexión e identificación

1. Confirmar en la serigrafía que es la **S** y que su placa expone GPIO10. La [guía del DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32c6/esp32-c6-devkitc-1/user_guide.html#header-block) lo ubica en J1, posición 10. La [guía del DevKitM-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32c6/esp32-c6-devkitm-1/user_guide.html#header-block) no lo incluye en sus conectores. Usar la etiqueta **10** de la placa, no contar pines si la variante difiere.
2. En **PowerShell de Windows**, ejecutar `usbipd list` antes de conectar. Conectar únicamente **S** a ese computador con un cable de datos (preferir el USB-C marcado **UART**, si está identificado), sin añadir el LED todavía. Volver a listar y anotar la fila nueva. Si aparece más de un candidato o no aparece ninguno, detenerse: no inferir el BUSID ni tocar C, BR o RCP.
3. Con Ubuntu abierta, si solo esa fila dice **Not shared**, ejecutar desde PowerShell **como administrador** `usbipd bind --busid <BUSID-DE-S>`. Luego, desde PowerShell normal, ejecutar `usbipd attach --wsl --busid <BUSID-DE-S>`. Comprobar en `usbipd list` que la misma fila dice **Attached**, según la [guía de WSL](https://learn.microsoft.com/en-us/windows/wsl/connect-usb). Si ya dice **Shared**, no repetir el bind; si ya dice **Attached**, no repetir el attach. No hacer cambios globales ni instalar USB/IP.
4. En **Ubuntu/WSL**, enumerar sin abrir el puerto: `lsusb`, `ls -l /dev/serial/by-id/` y, si ese directorio no existe, las rutas nuevas bajo `/dev/ttyUSB*` o `/dev/ttyACM*`. Correlacionar la fila USB de Windows con VID:PID, nombre y enlace/puerto nuevos. Preferir el enlace estable; no deducir `/dev/ttyUSB0` del historial. No abrir monitor, no pulsar BOOT/RESET y no lanzar esptool en este paso.
5. Tras identificar S y verificar la recuperación, desconectar la alimentación y el USB. Dejar el MAX6675 y el LED original intactos. Conectar GPIO10 → resistencia de 330 Ω → ánodo del nuevo LED; cátodo → GND de la misma placa. No conectar a 5 V. No usar GPIO8 (LED original y strapping), GPIO4/5 (strapping) ni GPIO19/20/21 (sensor). Si el LED original deja de funcionar o el pin no coincide con la placa, detenerse.

**Identificación observada (2026-12-08):** Windows reportó CH343 `1a86:55d3` en BUSID `1-2` (COM11, `Attached`), como única placa conectada por el usuario. WSL confirmó el mismo VID:PID en `/dev/ttyACM0` mediante sysfs y udev, con el controlador `cdc_acm`. Validar nuevamente el vínculo si se desconecta o cambia de puerto. El diagnóstico posterior se limitó a ese dispositivo.

## 2. Puerta de recuperación y autorización

| Control | Lo verificado sin la placa | Lo que falta en S |
|---|---|---|
| Firmware original de referencia | Manifiesto SHA-256 de la base y paquete de recuperación íntegros. La base reconstruida no es una copia física. | El firmware instalado coincide con la imagen publicada de S. El respaldo físico se verificó por lectura; una restauración real no se ejecutó. |
| Geometría y seguridad | La imagen Simple Boot se programa desde `0x0`. El perfil histórico declara 16 MiB; `storage` ocupa `[0x3b0000, 0x3e0000)`. | S tiene 16 MiB físicos y permite las lecturas. No se programó aunque la geometría coincida. Una placa de 8 MiB exigiría reconstruir el perfil. |
| Estado persistente de Thread | OpenThread usa Zephyr Settings, no un backend RAM. Settings usa NVS en `storage`. | Copia privada de la NVS original comprobada. Thread se activó con el dataset guardado; no se observó un vecino. Falta demostrar conectividad con la malla original. |

**Capacidad y seguridad observadas:** ESP32-C6 QFN40 rev. v0.2, JEDEC `68:4018`, **16 MiB físicos**. Secure Boot, Flash Encryption y Secure Download Mode están deshabilitados según el cargador ROM. Los primeros 617 856 B del volcado coinciden por SHA-256 con el [firmware histórico de S](../docs/BUILD_PENDIENTE.md#resultado--s-de-16-mb). El encabezado residente también declara 16 MiB. Grabar cualquiera de los candidatos GPIO10 afectaría a los sectores `[0x0, 0x98000)`: no se solapan con `storage`. Es una comprobación de compatibilidad, no una autorización de escritura.

El usuario autorizó identificación y lecturas no destructivas. Antes de cualquier reinicio, avisar qué interrupción habrá, confirmar que el puerto corresponde a S y cerrar monitores. Esptool normalmente reinicia al entrar y salir; tras entrar de forma controlada al cargador, se pueden evitar pulsos adicionales con `--before no-reset --after no-reset`, según los [modos de reinicio de Espressif](https://docs.espressif.com/projects/esptool/en/latest/esp32c6/esptool/advanced-options.html#reset-modes). No usar sondeo automático de otros puertos.

### Respaldo de la unidad real

1. En el puerto inequívoco, consultar `flash-id` y `get-security-info` y guardar un resumen sin identificadores privados. No deducir la capacidad del encabezado de una imagen. Si hay secure boot, cifrado, modo de descarga restrictivo o una lectura denegada, detenerse: no alterar eFuses ni eludir protecciones y no asumir que un volcado es restaurable.
2. Si la lectura está soportada, con la aplicación detenida en modo descarga, guardar un volcado opaco de `0x0` hasta la capacidad JEDEC (por ejemplo, longitud `0x800000` o `0x1000000`), mediante `read-flash`. Guardarlo en un directorio privado ignorado por Git (modo `0700`, archivos `0600`), no en capturas, documentación ni Engram. No mostrar bytes del volcado. Validar longitud y SHA-256 en privado; repetir la lectura sin arrancar la aplicación entre ambas y comprobar que los bytes coinciden. Si el cargador auxiliar es necesario, comprobar que solo se carga en RAM.
3. Si se confirma que el firmware residente usa la geometría local, preservar además el tramo `[0x3b0000, 0x3e0000)` de la misma placa y verificar tamaño (196 608 B) y hash contra el tramo del volcado completo. Si la geometría no está confirmada, no etiquetar ese tramo como respaldo del estado Thread: conservar únicamente el volcado completo como evidencia privada y no programar hasta resolver el mapa. Nunca exportar ni reconfigurar el dataset para verificarlo.
4. Si JEDEC confirma **8 MiB**, no usar ninguna imagen con encabezado de 16 MiB, aunque su binario quepa. Reconstruir en directorios nuevos con el DevKitC-1 de 8 MiB, quitando solo el overlay de capacidad de 16 MiB y manteniendo el sensor y GPIO10. Comprobar encabezado, `.config`, DTS, runner y rango redondeado contra el mapa realmente verificado. Mantener como recuperación la copia compatible de esa unidad, no una imagen histórica de 16 MiB tratada como equivalente.
5. Dejar un manifiesto privado con capacidad, offsets, tamaños, hashes y relación con el puerto de S. Solo para una restauración futura autorizada: verificar ese manifiesto, restaurar los sectores del firmware original con NVS intacta y confirmar el funcionamiento de S. No escribir el respaldo NVS salvo recuperación excepcional expresamente autorizada en **la misma S**. Si no se puede validar la restauración sin escribir hoy, consignar el límite; no hacer un ensayo de escritura.

**Resultado del respaldo:** las dos lecturas completas a 460 800 baudios coincidieron byte a byte. La lectura independiente de los 196 608 B de NVS coincidió con el tramo del volcado completo. Los SHA-256 se verificaron y quedaron en los manifiestos privados, junto con un binario de reversión de **622 592 B** que conserva exactamente el intervalo original `[0x0, 0x98000)`. Para una reversión futura, usar ese intervalo exacto —la imagen original por sí sola llega hasta el sector anterior— y volver a verificar el hash antes de pedir permiso para escribir. El volcado completo se conserva para recuperación, no como imagen por defecto para programar. No se hizo ninguna escritura de prueba.

La propuesta de programación debe identificar **puerto**, **archivo y SHA-256**, **tamaño de flash**, **rango redondeado a sectores** y **comando exacto**. Solo con aprobación de esa propuesta se escribe la imagen física a `0x0`. No usar borrado completo, `--force` ni el perfil emulado. Espressif documenta qué sectores se borran en [esptool](https://docs.espressif.com/projects/esptool/en/latest/esp32c6/esptool/basic-commands.html#erasing-flash-before-write).

Si la S no arranca o pierde su identidad, detener el ensayo. Con una autorización de restauración separada, volver al firmware original con su imagen verificada, sin tocar NVS si sigue íntegra. Solo contemplar restaurar los datos persistentes desde la copia privada en **la misma placa**, tras verificar compatibilidad y obtener aprobación para ese alcance. Nunca escribir ambos rangos por comodidad.

**Retorno tras el diagnóstico de solo lectura:** reiniciar al firmware que ya estaba en flash, sin reescribirlo. Verificar el banner de S y el estado del sensor y Thread con `health`, que solo consulta estado. El perfil original se compila con `CONFIG_OPENTHREAD_MANUAL_START=y`. Si Thread queda en `disabled`, no declarar conectividad ni ejecutar `ot thread start` bajo una prohibición de escrituras: la conexión normal puede persistir contadores de red. No exportar, restablecer ni reemplazar el dataset.

**Validación de la red original (2026-12-08):** en la única apertura autorizada se observó el arranque de S; no se envió un reinicio por comando. `ot dataset active -ns` comprobó los componentes del dataset con claves redactadas. Luego se ejecutaron `ot ifconfig up` y `ot thread start`. S pasó de `detached` a `leader`, con cuatro IPv6 (una link-local y tres mesh-local), pero la tabla no mostró vecinos durante ~95 s. Los campos no sensibles se mantuvieron y el MAX6675 siguió `ok`, sin fallos. Esto prueba arranque local, **no conectividad con la malla original**. No se ejecutó ping, se dejó Thread activo y los respaldos siguieron intactos.

Para continuar, encender el **nodo C** con su alimentación habitual y su configuración original, sin programarlo, y mantener S alimentada y conectada. En la próxima verificación, mantener una sola sesión serial sobre S; consultar `ot state`, `ot ipaddr`, `ot neighbor table` y `health`. Si la tabla muestra un vecino real, comprobar comunicación con hasta dos pings unicast a su RLOC observado. Sin esa evidencia, no dar por terminada la puerta previa al flasheo.

### Si C está encendido pero no aparece como vecino

**Resultado tras encender C:** 24 consultas de la tabla de S durante ~2 min devolvieron cero vecinos. S quedó `leader`, con RSSI no disponible, cuatro IPv6 y MAX6675 `ok` (0 fallos). No se envió ping y aún no se conoce el estado actual de Thread en C. El dataset de S no se cambió.

El perfil cliente también tiene `CONFIG_OPENTHREAD_MANUAL_START=y`; la [consola histórica de C](../docs/ESTADO.md#c-de-reemplazo-de-8-mb) reportó `disabled` después del arranque. No asumir ese estado en la placa actual sin consultar su consola.

1. **No desconectar S** ni compartir de nuevo su BUSID `1-2`. En PowerShell de Windows, comparar `usbipd list` antes y después de conectar el cable de datos del puerto UART de **C**. Identificar solo la fila nueva.
2. Si C figura como **Not shared**, ejecutar en PowerShell como administrador `usbipd bind --busid <BUSID-DE-C>`. Con Ubuntu abierta, hacer `usbipd attach --wsl --busid <BUSID-DE-C>` y verificar **Attached** tanto para C como para S, sin tocar otras filas.
3. En WSL, enumerar `/dev/serial/by-id/` o el nuevo `/dev/ttyUSB*`/`/dev/ttyACM*`. Reportar solo la fila nueva de C y la ruta de su puerto. El puerto de S debe seguir siendo `/dev/ttyACM0`; no deducir el de C del historial.
4. Una vez identificado C, mantener abierta su consola a 115200 y verificar el perfil cliente, el estado y `ot dataset active -ns`, sin extraer ni publicar valores. Si falta un dataset válido o no corresponde a la misma malla, detenerse. Solo con el dataset existente y si el estado lo requiere, usar `ot ifconfig up` y `ot thread start`. No ejecutar el script de incorporación: sirve para aprovisionamiento y puede reemplazar el dataset. Correlacionar el RLOC o la ML-EID actual de C con el vecino que vea S y comprobar la comunicación IPv6.

### Propuesta P0 de flasheo (no autorizada)

El enlace original pasó el 2026-12-09: C vio a S en la misma partición (RSSI −32 dBm), obtuvo 3/3 pings y el GET CoAP devolvió 24,25 °C (secuencia 26). Para el LED, desconectar **toda** la alimentación de S, incluido el USB. Sin mover el MAX6675 ni el LED original, conectar `GPIO10 → 330 Ω → ánodo del LED` y `cátodo → GND de S`. Revisar polaridad y ausencia de cortos antes de volver a alimentar S. No conectar el LED a 5 V.

Con el cableado confirmado, reidentificar **S**, ESP32-C6 rev. v0.2 de 16 MiB, CH343 `1a86:55d3`, último puerto `/dev/ttyACM0`; C queda fuera de la operación. Usar el binario ya compilado, SHA-256 `cf11ddc03924f4bc8ff3b75bb1b8d6c70bf5adcb707157926fe8bbdde9ef6db1`. La imagen escribe `[0x0, 0x97480)` y requiere borrar únicamente los sectores de `[0x0, 0x98000)`; no toca NVS `[0x3b0000, 0x3e0000)`.

Desde la raíz del repositorio, **solo tras autorización de escritura** y si S sigue identificada en el mismo puerto:

```bash
"$HOME/zephyrproject/.venv/bin/esptool" --chip esp32c6 --port /dev/ttyACM0 \
  --baud 460800 --before default-reset --after hard-reset write-flash \
  --flash-mode keep --flash-freq keep --flash-size keep \
  0x0 proyecto_final/build/str-s-gpio10.0zQuZm/zephyr/zephyr.bin
```

Verificar el resultado del programador y el arranque antes de probar la alarma. Si falla, no repetir automáticamente: existe un respaldo original verificado del intervalo completo `[0x0, 0x98000)` para revertir solo S con autorización separada, preservando NVS. No usar `erase-flash` ni el perfil emulado.

## 3. Primeros ensayos, después de programar

| Paso | Acción | Resultado esperado |
|---|---|---|
| Arranque | Abrir el monitor del puerto verificado a 115200. Consultar `rt_alarm_stats`. | Sin reinicios ni errores GPIO. LED externo apagado al inicio; el LED original sigue siendo independiente. |
| Normal | Tomar una instantánea de contadores, mantener 10 min de carga habitual y tomar otra. Registrar duración. | Contadores coherentes y sin errores GPIO. Registrar incumplimientos observados, no suponer cero. |
| Histéresis | Usar un estímulo térmico suave y seco; comparar las lecturas del sensor con el flanco del LED. Evitar calor fuerte y no sumergir la electrónica. | Enciende a ≥35 °C, permanece en la banda, apaga a ≤28 °C. Anotar las repeticiones conseguidas en ambos sentidos. |
| Fuera de red | Solo en un ensayo autorizado, retirar la conectividad de forma reversible y mantener S alimentada. Repetir ambas transiciones y luego restaurar el enlace. | La salida local sigue operando sin enlace. El nodo conserva el estado Thread. |
| Regresión | Con la conectividad restablecida, comprobar lecturas y salida remota en la instalación autorizada existente. No generar carga sin acordar su tasa. | El control remoto no conmuta el LED STR y la alarma no altera la salida remota. |

No se requieren GPIO extra para estos ensayos ni para observar el flanco físico de GPIO10 con un analizador y GND común. Para medir jitter y percentiles por trabajo, los máximos de `rt_alarm_stats` no alcanzan: la siguiente opción es una traza acotada en RAM con reloj común y contador de registros perdidos, exportada al terminar. Solo considerar GPIO0/1 para correlación externa si se verifica que la placa no usa su función `XTAL_32K` y no hay otro consumidor. El perfil actual no los configura ni hace operaciones GPIO desde la ISR.

Comparar dos snapshots del mismo arranque y registrar pendientes y trabajos en curso en ambos extremos. Restar contadores, no máximos acumulados. El total de incumplimientos es `coalesced + late_jobs`; no contar como tardío un trabajo que no se ejecutó. Para un flanco físico correlacionado con un timestamp interno, verificar una base de tiempo común o documentar la incertidumbre. Más detalles en [RET](RET.md).

## 4. Captura por activación y sobrecarga

**Diseño de medición; la traza por activación todavía no está implementada.** Los contadores de `rt_alarm_stats` no sustituyen los datos crudos. No se asignan GPIO nuevos.

| Registro | Campos | Cupo inicial |
|---|---|---:|
| Liberación (ISR) | ID de liberación y ciclo `r`, dos enteros de 64 bits. Conservar también IDs de liberaciones luego coalescidas. | 256 × 16 B |
| Trabajo (hilo) | ID de la liberación atendida, ciclos `s` y `f`, cantidad coalescida y banderas (tardanza/error). | 256 × hasta 40 B |

Usar dos buffers preasignados de un productor cada uno: **14 336 B** de registros más metadatos, sujeto a confirmar tamaños en el build. A 10 Hz, una ventana dura alrededor de 25,6 s. No bloquear ni sobrescribir; al llenar un buffer dejar de registrar y contar intentos perdidos si el cierre aún está pendiente. La ISR no imprime. El hilo registra datos sin I/O ni formateo. Congelar y exportar fuera del camino crítico, permitiendo completar el último trabajo o marcándolo pendiente. Registrar inicio/fin de ventana, tasa real del reloj, pendientes, IDs contiguos y pérdidas de traza. Cualquier pérdida se reporta y no permite certificar cero incumplimientos.

Convertir diferencias de ciclos del mismo reloj a tiempo usando la tasa de la captura. Por ID, calcular jitter de liberación `(rᵢ−rᵢ₋₁)−100 ms` solo para IDs consecutivos, y desviación respecto de la grilla ideal `rᵢ−(r₀+i·100 ms)`; despacho `s−r`; duración transcurrida `f−s`; respuesta `f−r`. Un trabajo cuenta tardío si supera 100 ms, y una liberación coalescida cuenta una vez como incumplida. Separar pendientes, pérdidas de registro y coalescencia; reportar cantidad, p50/p95/p99 y máximo, con el tamaño de muestra.

Comparar **GPIO10 normal (alarma ON, diagnóstico OFF)** contra **GPIO10 diagnóstico ON**, no contra firmware sin alarma. Usar la misma placa, capacidad, revisión, versión de red, carga y tiempo de calentamiento; alternar el orden de al menos tres pares de ventanas y exportar entre ventanas. Medir primero delta de FLASH/RAM del enlazador. Para delta temporal, ambos perfiles necesitan el **mismo** trazador experimental, reloj y exportación; comparar distribuciones, liberaciones, misses, errores GPIO y pérdidas sin consultas seriales durante las ventanas. Si se quiere aislar el costo del trazador, medirlo en una prueba aparte o comparar flancos físicos comunes de GPIO10 sin traza. El tiempo transcurrido de trabajo no es tiempo de CPU.

**Comparación estática de los dos candidatos históricos de 16 MiB:** con DTS idéntico y solo el diagnóstico diferente, el enlazador reportó **+368 B de FLASH y +0 B de RAM principal**. El tamaño de archivo aumentó 640 B; ambos ocupan el mismo intervalo de sectores. La latencia, la pila y el costo del trazador aún no se midieron. Estos binarios no se programan hasta verificar la unidad física.
