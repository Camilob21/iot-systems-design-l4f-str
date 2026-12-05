# Estado del proyecto

## Punto de reanudación · 4 de diciembre de 2026

**Integración de Nivel 1 en pausa.** Los cuatro firmwares quedaron grabados y verificados. El enlace Spinel BR–RCP, una partición Thread común, CoAP de C a S y el acceso IPv6 OMR desde el Mac pasaron. El MAX6675 entregó 10/10 lecturas ambientales de 23,75–24,25 °C y `read_fail=0`. El bridge llevó telemetría real a MQTT, InfluxDB y los cinco paneles de Grafana. Telegram mostró los avisos automáticos de temperatura alta a 35,00 °C y de recuperación a 28,00 °C. [Pruebas y evidencia](PRUEBAS.md)

El bot quedó con reintentos para las respuestas a consultas. Pasaron 40 pruebas de host con transporte Telegram simulado y queda pendiente repetir los comandos con el bot reiniciado y datos reales. El prototipo usa CoAP sin DTLS, muestreo GET periódico y batería etiquetada como simulada. El LED es el actuador demostrativo. [Contratos](API.md)

**Orden para retomar antes de la presentación**

1. Levantar el montaje y el stack del Mac. Confirmar Spinel, partición común, OMR vigentes y datos recientes en Grafana con fuente `real`. [Guía de reanudación](RUNBOOK.md#retomar-la-integración)
2. Iniciar el bot corregido y comprobar `/temperatura` y `/estado` en el chat privado. Registrar la lectura, la hora y el tiempo de respuesta. **H08b**.
3. Desde C, confirmar el PUT de encendido y apagado del LED de S con observación física y GET. Documentar un cambio térmico controlado y su respuesta con una captura de Grafana. **H06 y H04b**.
4. Desconectar y reconectar S y luego C, uno a la vez. Medir la detección y comprobar la recuperación en Grafana y Telegram. **H09**. La matriz lista las mediciones y demás ensayos pendientes.
5. Preparar el guion con evidencia de la cadena real, consulta y alertas en Telegram y actuación del LED. Para la entrega académica queda por confirmar con el profesor el alcance de Lab 6, del Golden Master de Lab 8 y del Construction Viewpoint. [Requisitos de la entrega](../README.md)

El clon de trabajo es `/Users/nicocasper/iot-systems-design-l4f/proyecto_final`. En ese Mac están `.env`, `config/nodes.local.yaml`, `config/ports.local.yaml` y los respaldos privados de Thread en `.host-data/thread/`. Git los ignora. Para volver a montar, usa el [inventario de hardware](HARDWARE.md) y la [hoja de build](BUILD_PENDIENTE.md).

## Bitácora de implementación

Las entradas siguientes conservan el estado que tenía cada prueba en el momento de registrarse. El punto de reanudación y la matriz de pruebas reúnen el estado vigente.

### A · Fase 0

**3 de diciembre de 2026, America/Bogota**  
**Fase 0 · VALIDADO_HOST para el inventario.** La validación de la malla y del prototipo de Nivel 1 queda pendiente.

Se leyeron completos [AGENTS.md](../AGENTS.md) y [SPEC.md](SPEC.md). La base Git es `1acfbbd6adc7257411796dcabcd2ad4d846e5d54` en `main`, con referencia local `origin/main`. Al inicio Git solo reportó los dos documentos de entrada como no rastreados. El repositorio contiene `proyecto_final/README.md` como archivo rastreado. Los resultados de esta sesión están en este archivo, [PROVENANCE.md](PROVENANCE.md) y [HARDWARE.md](HARDWARE.md).

### Alcance vigente

Nivel 1 (D9) es la prioridad. S con MAX6675 real, C↔S por Thread, control de LED por CoAP, BR/RCP de Lab 5, bridge nativo del Mac, Mosquitto, Telegraf, InfluxDB, Grafana con datos reales y Telegram para temperatura, estado y alerta térmica, incluida la detección de nodo desconectado. El diseño técnico usa CoAP sin DTLS según AGENTS/SPEC. La autorización académica para omitir Lab 6 y el Golden Master de Lab 8 sigue `PENDIENTE`.

### Inventario verificado

| Elemento | Resultado observado |
|---|---|
| Host | macOS 27.2.1 (26B131), arm64. Python 3.12.12, CMake 4.4.3, Ninja 1.13.2, Git 2.55.0, ripgrep 15.2.0. |
| Repositorio del equipo | `/Users/nicocasper/iot-systems-design-l4f`. Destino de implementación `proyecto_final/`. |
| Workspace West | `/Users/nicocasper/IoT_Development_Systems`, West 1.5.0 en `.venv/bin/west`. Su manifiesto activo es `manifest/west.yml`, idéntico al del equipo en `firmware/manifest/west.yml`. `west manifest --resolve` obtuvo 14 proyectos y los 14 HEAD coincidieron con el manifiesto. |
| CWD de West | `west topdir` funciona desde el workspace anterior. Desde `proyecto_final/` devuelve que no hay workspace West. Para los builds futuros, ejecutar West desde el workspace activo y apuntar a las aplicaciones con rutas absolutas y a directorios de build dentro de `proyecto_final/`. |
| SDK y radio | SDK 1.0.1 en `/Users/nicocasper/zephyr-sdk-1.0.1`. Ambos compiladores esperados respondieron a `--version` con GCC 14.3.0. Se encontraron 9 de 9 blobs declarados para cada chip ESP32-C6 y ESP32-S3 por nombre y ruta. No se verificaron sus hashes. |
| Variables Zephyr | `ZEPHYR_BASE`, `ZEPHYR_SDK_INSTALL_DIR` y `ZEPHYR_TOOLCHAIN_VARIANT` sin definir en la shell auditada. La base Zephyr figura como `deps/zephyr` en `.west/config`. |
| Python del workspace | West 1.5.0, esptool 5.4.0, pyserial 3.5, aiocoap 0.4.17, cbor2 6.1.4, PyYAML 6.0.3, python-dotenv 1.2.3, pytest 9.1.1, ruff 0.14.2 y Flask 3.1.3. Paho, python-telegram-bot y pytest-asyncio no están instalados en esa `.venv`. El entorno independiente del proyecto y su lock están `PENDIENTE`. |
| Docker y MQTT | `docker` no figura en el PATH ni en las ubicaciones habituales comprobadas. Compose y el arranque de servicios quedan `PENDIENTE`. El cliente `mosquitto_sub` 2.1.2 está disponible. El estado de un broker local está por comprobar. |

### Diagnóstico de compatibilidad y ruta de migración

| Componente Nivel 1 | Base de trabajo comprobada | Riesgo o validación pendiente |
|---|---|---|
| S y C | `firmware/lab4_5_sensors` del equipo como base, con linker, LED, consola y SLAAC. El pinout MAX6675 está documentado y Zephyr ya tiene driver y binding nativos. | Código previo funcional del equipo sin localizar. Validar variante, overlay, mapa SPI y muestras del termopar en el montaje real. |
| CoAP de C y S | `COAP_SERVICE_DEFINE` de la revisión fijada acepta un puntero al puerto. Es compatible en la API con el diseño D1 de un servicio de salud de C en UDP 5690 y la CLI OpenThread como cliente. S usa 5683. | Verificar enlace del servicio, puerto y ausencia de conflicto en el build y la prueba posteriores. Mantener D8 (`seq`) y distinguir LED físico del nombre `/act/valve`. |
| BR y RCP | Fuentes enteras del Lab 5 del equipo con los tres parches del BR y UART1 Spinel. Workspace, SDK y HAL locales coinciden con el manifiesto. | Revalidar radio y malla única con el RCP elegido, el dataset vigente y las cuatro placas. |
| Bridge e infraestructura | El curso aporta contrato, telemetría y Compose con tags fijos. Preparar el bridge Python nativo a partir del cliente CoAP plano. D2 fija GET periódico 5 s para temperatura y 30 s para salud y D11 fija `env`, `health` y `status`. | Acceso IPv6 OMR desde el Mac, dependencia Paho, Docker Compose y stack completo pendientes. Resolver dependencias y lock en su sesión autorizada. |
| Telegram | Priorizar consultas de temperatura y estado, alerta térmica con histéresis y detección de nodo desconectado. | Prueba futura con transporte falso y después validación real autorizada. Credenciales y allowlist se gestionan localmente. |

### Decisiones y datos pendientes

| Prioridad | Dato que hace falta | Qué debe aportar Nicolás |
|---|---|---|
| Nivel 1 · S físico | Fuente previa del MAX6675 o evidencia de lectura | Ruta exacta del sketch o código que ya funcionó, si existe. El diagrama resuelve el pinout. Si no se localiza, la ruta propuesta es el driver de Zephyr. |
| Nivel 1 · Placas y consola | Variante comercial de S/C y RCP, puerto físico y LED | Serigrafía o foto de cada C6, qué RCP se usará (4 MB o 16 MB), tipo de conexión USB-UART o USB nativo y qué LED se usa en S. La asignación de puertos se hará con las placas identificadas en su fase. |
| Nivel 1 · Malla y OMR | Una partición y acceso desde el Mac | En la validación manual, confirmar las cuatro placas juntas, si se conservará el dataset del BR y los resultados sanitizados de `ot rcp version`, `Partition ID`, OMR y ping/CoAP. Mantener el contenido del dataset en el equipo. |
| Nivel 1 · Host | Docker y entorno independiente | Confirmar que el Mac será el host final y autorizar en la fase correspondiente la preparación del entorno y Docker, o indicar un host del equipo que ya tenga Compose. |
| Entrega | Criterios de Lab 6 y Lab 8 | Compartir la respuesta del curso cuando exista, por separado para DTLS, Golden Master y Construction Viewpoint. |

### Comandos y límites de la sesión

- `wc`, `sed` y `shasum` para lectura y control de integridad de las entradas. `GIT_OPTIONAL_LOCKS=0 git status`, `rev-parse` y `ls-files` para inspección del repositorio y módulos.
- `rg -il` y búsqueda por nombre, sin builds, dependencias ni secretos en la búsqueda del código propio del MAX6675. Coincidieron documentos, sin una implementación de equipo dentro de las carpetas leídas. La inspección separada de dependencias fijadas sí encontró el driver oficial.
- `west topdir`, `west list`, `west manifest --resolve`, `west sdk list`, versiones de herramientas, metadatos de paquetes Python y comprobación de rutas `/dev/cu.*` sin abrir dispositivos.
- `PENDIENTE` la validación de hardware y del recorrido de Nivel 1. La sesión se limitó a diagnóstico de solo lectura y a los tres documentos indicados.

**Próxima acción con autorización para B1.** Preparar los contratos, los perfiles C/S y el overlay de S a partir del pinout y el driver comprobados. Mantener D1–D11 como decisiones vigentes. Las fases siguientes conservan el gate de la malla y la validación por separado.

### B1 · Fase 1

IMPLEMENTADO el scaffold, los contratos CoAP/MQTT, los perfiles de configuración de ejemplo, las decisiones D1–D11 y los scripts de preparación en `proyecto_final/`. El lock y la venv de host quedan PENDIENTE de resolución autorizada. El equipo confirmó Thread como red de campo y el hotspot como enlace al Mac. La guía histórica del Lab 6 se consultó para el montaje, sin reutilizar sus direcciones o credenciales.

### B1 · Fase 2

**IMPLEMENTADO** el firmware fuente de C y S en `firmware/node/`. S usa el driver Zephyr MAX6675 con SCK GPIO19, CS GPIO20, SO GPIO21 y el LED del overlay de referencia. Publica `t` y `seq` en UDP 5683, invalida la lectura por 3 fallos o 30 s y conserva el estado de la válvula demostrativa. El perfil de C se define sin sensor ni actuador. Sirve salud en UDP 5690 por defecto y mantiene la CLI OpenThread para comunicarse con S. Ambos conservan Thread 1.4 y SLAAC. Observe es un perfil optativo. La frecuencia por defecto del bridge futuro es GET de 5 s y 30 s.

**VALIDADO_HOST** 14 pruebas pytest de contratos, CBOR, salud, LED y configuración de nodos. Pasaron Ruff sin caché, sintaxis `bash -n` en los cuatro scripts, `make -n help validate`, parseo YAML/TOML, referencias de CMake, revisión de 11 ADR y búsqueda de referencias operativas al transporte excluido. La revisión estática usó el workspace fijado y los resultados no equivalen a un build.

**PENDIENTE** Compilación Zephyr, programación, cableado real, variante comercial y consola de cada C6, lectura del termopar, LED físico, partición común y OMR verificadas en hardware. La malla es Thread. El hotspot es el enlace Wi-Fi entre BR y Mac. El código previo del MAX6675 se confirmó ausente en el Mac. BR/RCP pertenecen a B2. Bridge, infraestructura Docker y Telegram corresponden a C.

### B2 · Fase 3

**IMPLEMENTADO.** Se copiaron `firmware/lab5_border_router` y `firmware/lab5_rcp` del equipo a [firmware/border_router](../firmware/border_router/) y [firmware/rcp](../firmware/rcp/). Los perfiles `br` y `rcp` de [build.sh](../scripts/build.sh) apuntan a aplicaciones y directorios de build separados. El perfil base del BR conserva el inicio manual y los ajustes de Thread en RAM. Se documentaron el cableado y el orden de arranque en [HARDWARE.md](HARDWARE.md#br-y-rcp--montaje-del-lab-5).

**VALIDADO_HOST.** `git ls-files` y la comparación SHA-256 con Python confirmaron 10 archivos del BR y 4 del RCP idénticos a su origen. La revisión de CMake confirmó que sus fuentes se resuelven dentro de cada aplicación y que se conservan `rcp_tx_security.c`, `forward_nd.c`, `omr_guard.c` y sus tres opciones de enlace. La revisión estática con `rg` y Python contra Zephyr fijado comprobó los boards ESP32-S3 `procpu` y ESP32-C6 `hpcore`, ambos overlays UART1 a 460800 baudios, Thread 1.4 en ambas configuraciones y PSRAM octal de 8 MB declarada para el BR. `bash -n` validó la sintaxis del script de build. PyYAML comprobó los 16 campos `null` de la plantilla de puertos.

**PENDIENTE.** Confirmar la variante y la capacidad de flash del RCP elegido, asociar puertos físicos a cada rol y verificar el build, la PSRAM en arranque, Spinel y la malla común en sus fases autorizadas. La próxima sesión de implementación es C (Fases 4–6), cuando el usuario la indique.

### C · Fase 4

**IMPLEMENTADO.** Compose y provisioning adaptados del Lab 7. El bridge consulta CoAP por OMR, publica `env`, `health` y `status` y usa GET periódico por recurso. El simulador publica en `soilsense-sim` con `source=simulated`. El diagnóstico CoAP funciona como comando independiente del broker.

**PENDIENTE.** Docker Compose y el recorrido MQTT→InfluxDB→Grafana en ejecución. El ejecutable Docker no figura en el PATH ni en las rutas habituales verificadas del Mac.

### C · Fase 5

**IMPLEMENTADO.** Motor de eventos con dos muestras distintas e histéresis, detección de nodo sin salud, cache con vencimiento y bot con comandos privados autorizados. El transporte real se activa localmente. La cola de alertas es acotada y los mensajes vencen. El estado térmico y la deduplicación del bot viven en memoria.

**PENDIENTE.** BotFather, validación con servicio MQTT en ejecución y prueba posterior en celular. La sesión usa un transporte falso para verificar los comandos y alertas.

### C · Fase 6

**VALIDADO_HOST · 4 de diciembre de 2026.** Se ejecutaron `python -B -m pytest -p no:cacheprovider -q tests` con `PYTHONPATH=host/src` (37 PASS), `ruff check --no-cache host/src tests` y `make validate` (cuatro scripts válidos). Se analizaron nueve configuraciones con PyYAML, `json` y `tomllib`, y se revisaron los campos desde CBOR hasta las consultas. `rg -il` devolvió cero coincidencias de CoAPS, puerto excluido y contador de handshakes en código operativo. El fake verificó los cuatro comandos, la histéresis, el dedup y la detección de desconexión.

**PENDIENTE.** Docker y Compose ausentes. Paho y python-telegram-bot no están en el entorno auditado. `curl -IsS --max-time 8 https://pypi.org/simple/paho-mqtt/` devolvió error DNS. Quedan la instalación de dependencias (requiere red), validación del Compose con su CLI, ejecución de Flux, MQTT/InfluxDB/Grafana con el simulador y el recorrido de hardware y Telegram real. El Nivel 2 queda sujeto al gate de Nivel 1.

La operación, los resultados y los builds por rol están en [RUNBOOK.md](RUNBOOK.md), [PRUEBAS.md](PRUEBAS.md) y [BUILD_PENDIENTE.md](BUILD_PENDIENTE.md).

### Seguimiento del entorno de host

**VALIDADO_HOST.** El usuario ejecutó `docker --version`, `docker compose version` y `docker version`. Reportó Docker Engine 29.10.1, Docker Desktop 4.101.0 con servidor `linux/arm64` y Compose v5.8.1. Se creó la `.venv` de `proyecto_final` con Python 3.12.12 y se verificó pip 26.0.

**VALIDADO_HOST.** Nicolás instaló el paquete editable y sus dependencias en la `.venv` del proyecto. `pip check` pasó y `pytest` reportó 37 PASS (1,78 s en su Terminal, 0,86 s en la repetición). Se verificaron los imports de Paho MQTT 2.2.0 y python-telegram-bot 22.8. El lock registra 20 paquetes resueltos. La advertencia de pytest-asyncio sobre el alcance por defecto del bucle de fixtures no afectó el resultado. Ruff 0.17.6 reportó nueve observaciones con su selección por defecto. La selección usada en C (`E4,E7,E9,F`) y `make validate` pasaron.

**VALIDADO_HOST.** `docker compose config --quiet` aceptó el archivo con valores de prueba y `--env-file /dev/null`. **PENDIENTE.** Descargar las imágenes y verificar el ensayo simulado con los servicios en ejecución. [Instalación y ensayo](RUNBOOK.md)

### Ensayo del stack local

**VALIDADO_HOST.** `docker compose up -d --wait --wait-timeout 120` descargó y arrancó Mosquitto, InfluxDB, Telegraf y Grafana en Docker Desktop. Se confirmaron cuatro volúmenes locales, las publicaciones de puertos en loopback y las cuatro imágenes `linux/arm64`. [Digests observados](PROVENANCE.md#imágenes-del-stack-local)

**PASS simulado.** Paho publicó 10 mensajes recibidos en MQTT. InfluxDB devolvió un punto por cada par `env/s`, `health/s`, `health/c`, `status/s` y `status/c` con `source=simulated`. Grafana 11.4.0 provisionó el dashboard y su API devolvió filas para los cinco paneles. El ensayo terminó el simulador y dejó los servicios en ejecución.

**PENDIENTE.** Integración con las cuatro placas, firmware y malla, y prueba real de Telegram. [Pruebas](PRUEBAS.md)

### Prueba inicial de Telegram

**PASS.** El 4 de diciembre de 2026 Nicolás verificó `/start`, `/estado` y `/temperatura` en el chat privado configurado. El bot devolvió la ayuda, el estado desconocido de S y C y el aviso de temperatura sin dato vigente. Falta validar las consultas y la alerta con datos de las placas. [Pruebas](PRUEBAS.md)

### Build y flasheo del RCP de 16 MB

**PASS de build y escritura.** Se identificó el RCP ESP32-C6 en el hub y `esptool flash-id` detectó 16 MB. Build con Zephyr fijado, SDK 1.0.1 y base del equipo `1acfbbd6adc7257411796dcabcd2ad4d846e5d54`. El binario `build/rcp/zephyr/zephyr.bin` tiene SHA-256 `9e7b090d6cb7339f6df70c7336039304d0beee1e3c1d66051b5384131be13315`. El runner lo grabó en `/dev/cu.usbmodem5B140623681` y verificó el hash. El overlay de 16 MB mantiene el UART1 a 460800 y Thread 1.4. [Hoja de build](BUILD_PENDIENTE.md)

**PENDIENTE.** Confirmar el enlace Spinel con el BR. Las consolas del BR y de los nodos de aplicación se prueban en sus pasos de integración.

### Verificación del enlace BR–RCP

**PASS parcial.** Se identificó la consola directa de la S3 `/dev/cu.usbmodem5C850666851` a 115200 baudios. El arranque informó `Found 8MB PSRAM device` para su PSRAM octal.

**FAIL · H02 Spinel.** La consulta `ot rcp version` recibió eco, pero el BR registró `Wait for response timeout` y `Init() at spinel_driver.cpp:87: Failure`. La revisión de la revisión fijada de OpenThread confirmó que `co-processor self reset successfully` también aparece en la ruta de recuperación cuando el método de reinicio físico no está disponible. La versión del RCP queda sin confirmar. Revisar primero alimentación independiente, GND y las dos conexiones UART1 antes de cambiar firmware. [Cableado](HARDWARE.md#br-y-rcp--montaje-del-lab-5)

**Repetición tras reconectar el UART.** Con el RCP alimentado aparte, el BR repitió los timeouts y el fallo de inicialización de Spinel. El control pendiente es alimentar temporalmente el RCP desde el hub con el cable USB de datos usado para flashearlo, conservar los tres puentes y probar de nuevo. Esto permite comprobar también si el Mac detecta por USB el RCP durante el ensayo.

### BR del proyecto y Spinel verificado

**Control de alimentación.** Con el RCP conectado al hub, el Mac detectó ambas placas. La ROM del C6 arrancó desde flash y saltó a `0x40800294`, el entry point de su imagen verificada. El BR anterior seguía reportando timeout de Spinel.

**PASS de build y escritura del BR.** `esptool flash-id` confirmó ESP32-S3 v0.2 con flash de 16 MB y PSRAM de 8 MB. Se aplicó `br-flash-16mb.overlay` y se compiló desde la copia del Lab 5 con Zephyr y SDK fijados. Se confirmaron Thread 1.4, arranque manual, PSRAM octal de 8 MB y UART1 a 460800 baudios. El SHA-256 de `build/br/zephyr/zephyr.bin` es `cb55f2623a27ac1603893d31ebd1a452568768bd818d757896ace5b73ba66d7f`. Con autorización del usuario, se grabó únicamente la S3 en `/dev/cu.usbmodem5C850666851`. El runner escribió 1418324 bytes y verificó su hash.

**PASS · H02.** El nuevo BR arrancó y reportó 8 MB de PSRAM. La CLI por UART0 a 115200 devolvió `OPENTHREAD/e4d97681c; Zephyr` y `Done` para `ot rcp version`. `ot state` devolvió `disabled`, que corresponde al arranque manual antes de inicializar la red.

### Build del nodo C de 4 MB

**PASS de identificación y build.** El nodo C en el hub es ESP32-C6 v0.2 con flash de 4 MB detectada por `esptool flash-id`. El puerto verificado es `/dev/cu.usbmodem5CBC0027821`, puente USB–UART. Se compiló `firmware/node` con `profiles/client.conf`, `node-flash-4mb.overlay` y el SDK Zephyr 1.0.1. El runner y el header coinciden en 4 MB. Se verificaron Thread 1.4, consola UART0 a 115200, rol cliente y compilación de `/sys/health` en UDP 5690. El SHA-256 de `build/c/zephyr/zephyr.bin` es `0dd723c5c0fd673c3ed6b929737737ee632a53f8dd05f9c4290f28fe64aecea9`.

**Histórico.** Esa placa fue retirada antes de la escritura. El inventario vigente corresponde al C de reemplazo.

### C de reemplazo de 8 MB

**PASS de identificación, build, escritura y arranque.** El nuevo C en el mismo puerto físico del hub es ESP32-C6 v0.1, flash medida de 8 MB y puente USB–UART CP2102N en `/dev/cu.usbserial-1230`. Se recompiló el perfil cliente con SDK 1.0.1 y el board base de 8 MB. El binario actual tiene SHA-256 `6eaba627883e9ba8afd4ba067372731b5e268b6905e663a38ce158c24ed7bea7`. Se grabó solo esta placa y el runner verificó la escritura.

En el arranque, C inicializó la radio 802.15.4 y mostró `SoilSense C health, UDP 5690`. Su UART0 a 115200 devolvió `OPENTHREAD/e4d97681c` y `ot state` mostró `disabled` antes del inicio manual. Falta preparar S y verificar ambas placas en la misma malla.

### Identificación y arranque de S

**PASS de identificación, build, escritura y arranque.** El nodo S de 16 MB apareció en `/dev/cu.usbmodem5B140624081` al ocupar el puerto liberado por C. Se compiló el perfil servidor con MAX6675 y el overlay de 16 MB. SHA-256 `0cc71446dd79fbfcf221ad08d176835b8a0db17d6b2089c515481c8b24c8eea0`. Se grabó solo S y se verificó el hash.

S arrancó con `SoilSense S, UDP 5683`. El comando `health` devolvió `sensor: ok` y `read_fail: 0`. `ot version` devolvió `OPENTHREAD/e4d97681c` y `ot state` mostró `disabled` antes de iniciar Thread. H01 completo. Quedan la prueba de C, S y RCP simultáneos en el hub, la malla común y la lectura térmica por CoAP.

### Comprobación de las cuatro placas conectadas

**PASS inicial.** El Mac enumeró simultáneamente C, RCP y S en el hub y el BR en su puerto directo. C pasó de `/dev/cu.usbserial-1230` a `/dev/cu.usbserial-1210` al cambiar de puerto físico. Se cotejó el mismo número de serie del puente CP2102N y se actualizó el inventario local.

Con los cuatro dispositivos conectados, el BR devolvió la versión del RCP y `Done`. C respondió a `health` después del arranque como servidor de salud en UDP 5690. S respondió a `health` con `sensor: ok` y `read_fail: 0`. Los cuatro puertos siguieron presentes al terminar las consultas. C y S reportaron `disabled` antes de iniciar Thread. Pendiente formar una malla compartida y probar la telemetría.

### Preparación de la malla

**VERIFICADO.** El BR tiene `SoilSense-L4F` en canal 25 y PAN ID `0x6017`. C tiene canal 13 y PAN ID `0x0a8d`. S tiene canal 25 y PAN ID `0xdaa4`. Se seleccionó conservar el dataset del BR. El BR aceptó `ot ifconfig up` y `ot thread start`. Al volver a abrir la consola se observó `POWERON` y Thread volvió a `disabled`. Spinel siguió comprobado con `ot rcp version`.

**PENDIENTE.** Ejecutar localmente `scripts/join_thread.py` para respaldar las tres configuraciones en privado, incorporar C y S a la red del BR y comprobar una sola partición con los puertos abiertos. [Incorporación privada a Thread](RUNBOOK.md#incorporación-privada-a-thread)

### Partición Thread compartida

**PASS de incorporación.** La ejecución local de `join_thread.py` reportó el mismo `Partition ID 211512829` en BR, C y S. C quedó `leader` y BR y S quedaron `child`. La ML-EID informada para S fue `fd62:5888:d43a:90e7:de6c:2c69:e2b6:c767`. Se guardaron respaldos privados en el directorio local ignorado.

**PENDIENTE.** La salida compartida llega hasta la ML-EID de S. Queda verificar el ping C→S y luego CoAP, la temperatura y el LED.

### Ping y CoAP dentro de Thread

**PASS · H03b.** El ping original quedó sin confirmación final en la consola. La repetición asíncrona C→S reportó 3/3 respuestas en la partición 1010606698. Se ajustó `join_thread.py` para esperar el resumen aunque el prompt UART quede intercalado. El parser corregido pasó el fixture simulado correspondiente.

En la prueba CoAP posterior se observó la partición común 817487664. C obtuvo 10/10 respuestas CBOR a `/env/temp`, con cuatro secuencias distintas (106–109). La mediana capturada por la consola fue 69 ms, rango 69–2868 ms. Las diez respuestas reportaron 0.0 °C. `GET /act/valve` devolvió `v=0`.

**PENDIENTE.** Contrastar la lectura del MAX6675 con un cambio térmico real, confirmar el LED mediante PUT y verificar el acceso del Mac por OMR. [Cableado del MAX6675](HARDWARE.md#max6675-de-s)

### Repetición de las lecturas del MAX6675

**PASS de lectura ambiental por CoAP.** C y S compartieron la partición 817487664 y C obtuvo 10/10 muestras de `/env/temp`. Las diez secuencias distintas (2–11) devolvieron 23.75–24.25 °C. El `GET /sys/health` de S reportó `sensor=ok` y `read_fail=0`.

**PENDIENTE.** Documentar la respuesta a un cambio térmico controlado y verificar el acceso del Mac por OMR.

### Wi-Fi del BR y acceso del Mac por OMR

**PASS · H05a.** El BR se asoció al hotspot de la prueba en 2.4 GHz y confirmó Border Routing en `running`. BR, C y S compartían la partición 506112769 durante la comprobación. Se obtuvieron las OMR de S y C bajo `fd9d:99c2:4e23:1::/64` y se actualizaron en `config/nodes.local.yaml`. El Mac mostró ruta por `en0` vía la dirección local de enlace Wi-Fi del BR. Se verificó ICMPv6 2/2 a ambos nodos.

Tras dos timeouts iniciales en S, el Mac recibió CoAP 2.05 en 5/5 GET de temperatura de S, 3/3 GET de salud de S y 2/2 GET de salud de C. La temperatura reportada fue 24.25 °C en la secuencia 34. S reportó `sensor=ok` y `read_fail=0`. [Pruebas](PRUEBAS.md)

### Telemetría real en Grafana

**PASS · H07.** Se inició `l4f-iot bridge` contra las OMR verificadas. MQTT recibió 17 publicaciones reales durante la observación, con cinco secuencias distintas de temperatura y los pares `env/s`, `health/c`, `health/s`, `status/c` y `status/s`. C y S reportaron `online`. La muestra de S observada fue 24.25 °C, secuencia 154.

InfluxDB devolvió datos de los cinco pares con `source=real`. Las consultas de los cinco paneles de Grafana devolvieron filas para la fuente `real`. Durante el seguimiento se observó un timeout de temperatura en S y el bridge siguió publicando muestras posteriores.

### Telegram con telemetría real

**PASS · H08c.** El usuario compartió el chat privado con los avisos automáticos de S. La alerta de temperatura alta reportó 35.00 °C a las 11:35:13 y la recuperación reportó 28.00 °C a las 11:41:04 (UTC−05). Los tiempos incluidos en los avisos corresponden a la recepción de las muestras.

**VALIDADO_HOST.** La consola reportó `RetryDelivery` durante la prueba. El código de los comandos dejaba salir esa excepción y perdía la respuesta. Ahora los comandos reintentan fallos temporales hasta tres intentos dentro de 15 s desde que el bot procesa la consulta. El bot actualiza la lectura antes de reintentar y registra el tipo de fallo y el tiempo hasta la aceptación por Telegram. `.venv/bin/python -B -m pytest -p no:cacheprovider -q tests` reportó 40 PASS y Ruff pasó. Las pruebas de envío usaron un transporte simulado.

**PENDIENTE · H08b.** Reiniciar el bot local y comprobar `/estado` y `/temperatura` en el chat privado con telemetría real. Registrar la hora de envío y de respuesta de las consultas. [Pruebas](PRUEBAS.md)
