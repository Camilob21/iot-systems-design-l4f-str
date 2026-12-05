# Procedencia · Sesión A

Inventario de fuentes al 3 de diciembre de 2026. `VALIDADO_HOST` significa que la ruta y su origen local se comprobaron. La reutilización, compilación y validación de las adaptaciones pertenecen a fases posteriores.

## Identidad de las fuentes

| Fuente | Ubicación verificada | Identidad |
|---|---|---|
| Clon del equipo L4F | `/Users/nicocasper/iot-systems-design-l4f` | Git `main` en `1acfbbd6adc7257411796dcabcd2ad4d846e5d54`. |
| Copia docente | `/Users/nicocasper/4201327-iot_systems_design-main` | Árbol local del curso. Carece de `.git`, así que su commit de origen queda `PENDIENTE`. Se usa como lectura de referencia. |
| Workspace West | `/Users/nicocasper/IoT_Development_Systems` | El manifiesto activo y `firmware/manifest/west.yml` del clon L4F coinciden byte a byte. El manifiesto docente tiene una disposición diferente. |
| ZIP históricos | `Downloads/4201327-iot_systems_design-main.zip` y `Downloads/iot-systems-design-l4f-main.zip` | Ausentes en esos paths al inspeccionar. La copia docente y el clon L4F sí están accesibles. Persiste una extracción temporal docente de una sesión anterior. |
| Código MAX6675 previo del equipo | Carpeta aún por confirmar | `PENDIENTE`. La búsqueda en las copias L4F, el workspace, la copia docente, Descargas y Documentos devuelve referencias documentales. El sistema denegó lectura de Escritorio. |

Repositorio docente de referencia indicado por el SPEC. [Curso 4201327](https://github.com/saacifuentesmu/4201327-iot_systems_design)

## Comprobación de rutas de SPEC §2

Las 23 rutas relativas listadas existen en las raíces locales correspondientes. Cada entrada de la tabla fue comprobada en el sistema de archivos.

| Origen | Ruta relativa | Uso en la migración |
|---|---|---|
| L4F | `firmware/manifest/west.yml` | Reutilizar la disposición del workspace activo con `path-prefix: deps`. |
| L4F | `firmware/lab4_5_sensors/` | Base común de C/S, LED, consola, linker y CoAP. Adaptar el sensado según el termopar. |
| L4F | `firmware/lab5_rcp/` | Fuente completa de RCP. Alinear el futuro header de flash con la variante física elegida. |
| L4F | `firmware/lab5_border_router/` | Fuente completa de BR. Conservar CMake y `rcp_tx_security.c`, `forward_nd.c`, `omr_guard.c`. |
| L4F | `firmware/tools/dashboard_coap.py`, `firmware/tools/requirements.txt` | Referencia histórica. |
| L4F | `datos/lab5/avance.md`, `datos/lab5/flasheo_2026-11-13.md`, `ddr/` | Evidencias históricas y montaje. Las IP, puertos y mediciones corresponden a sus sesiones. |
| Curso | `west.yml`, `docs/setup.md`, `docs/api.md` | Entorno y contrato de protocolo. |
| Curso | `labs/lab5.md`, `labs/sops/sop05_border_router.md` | Cableado, Spinel, malla, OMR y Wi-Fi. |
| Curso | `labs/lab7.md`, `labs/sops/sop07_fleet.md` | Requisitos de salud y telemetría. |
| Curso | `firmware/lab7_telemetry/src/health.c` | Referencia para salud. Adaptar al contrato del equipo según D1/D9 y retirar dependencias de DTLS de aplicación. |
| Curso | `tools/coap_client.py` | Usar la rama CoAP plana `over_ip` como referencia. |
| Curso | `tools/coap_mqtt_bridge.py` | Referencia de tópicos y flujo. El bridge del equipo se implementará con aiocoap y Paho. |
| Curso | `tools/fleet/` | Compose, Mosquitto, Telegraf, InfluxDB 2.x, Grafana y provisioning. |
| Curso | `docs/final_project.md`, `docs/iso_architecture.md`, `docs/ddr_template.md` | Criterios académicos y fuentes de arquitectura. |

## Fuente utilizable del MAX6675

En Zephyr `2f0bc11264a8e72e214f3db0a3fa221eb022453a` existen:

- `drivers/sensor/maxim/max6675/max6675.c` y su `Kconfig` (`CONFIG_MAX6675`).
- `dts/bindings/sensor/maxim,max6675.yaml`. El compatible es `maxim,max6675` y usa un nodo hijo SPI.
- `samples/sensor/max6675/`, con ejemplos de integración para otra placa. La asignación de GPIO de S proviene del diagrama de Nicolás.
- El driver devuelve `-ENOENT` en `sensor_sample_fetch()` al detectar termopar abierto. Consumir `SENSOR_CHAN_AMBIENT_TEMP` solo tras una lectura válida.

La ruta prioritaria en B1 será reaprovechar el código del equipo si se localiza y se puede verificar. El driver fijado ofrece una segunda ruta sin depender de código externo nuevo ni de otro framework.

## Licencias y atribución

| Componente | Evidencia local | Tratamiento |
|---|---|---|
| Zephyr y driver MAX6675 | `deps/zephyr/LICENSE` Apache-2.0. Los archivos del driver, Kconfig y binding atribuyen a Teslabs Engineering S.L. con SPDX Apache-2.0. | Mantener atribución. Preferir usar el driver a través de Zephyr. |
| OpenThread | `deps/modules/lib/openthread/LICENSE`, The OpenThread Authors, BSD de tres cláusulas. | Mantener avisos si se redistribuye. |
| HAL Espressif | `deps/modules/hal/espressif/LICENSE` Apache-2.0 en raíz. Los blobs tienen metadatos propios en `zephyr/module.yml`. | Conservar avisos por archivo y revisar condiciones de distribución de los blobs. |
| C/S, BR, RCP y herramientas del equipo | Se hallaron identificadores SPDX en archivos puntuales, como el overlay ESP32-C6 de `lab4_5_sensors`. Las raíces del equipo y del curso carecen de un LICENSE global identificado en el inventario. | Conservar avisos, referencias al equipo y al curso. Licencia explícita de archivos sin encabezado `PENDIENTE` antes de publicar una redistribución. |
| Salud, cliente y provisioning docente | Las rutas de la tabla son la fuente local. El inventario no encontró un LICENSE global ni SPDX en los archivos de salud y clientes examinados. | Atribuir al curso y registrar cualquier adaptación. Condiciones de publicación `PENDIENTE`. |

Los tags observados en el Compose docente son `eclipse-mosquitto:2.0.20`, `influxdb:2.7.11`, `telegraf:1.33.0` y `grafana/grafana:11.4.0`. Sus digests, arquitectura disponible, funcionamiento y avisos por imagen se verifican en la fase de infraestructura.

## Revisiones del workspace

Zephyr `2f0bc11264a8e72e214f3db0a3fa221eb022453a`, OpenThread `e4d97681c53ec1cc34af1404ad2960adda4ba691`, HAL Espressif `5e3b702250c3e05de5a4cb3a53f74fc3cd8094cf`, zcbor `9164bd18dcd88ff9d9ef98279501fc1093571017`, Mbed TLS `c43f34b93797e81fd0257c30004dcd0ae332ae51` y TF-PSA-Crypto `765af96a20a2b408474dcd950372ba9af4d26b62`. Los 14 proyectos del manifiesto resuelto se cotejaron con su HEAD local. Mantener las dependencias criptográficas de OpenThread según D10.

## Reutilización en B1

El usuario confirmó que el código anterior del MAX6675 no está en su Mac. S usa el driver nativo de Zephyr con el pinout aportado. Se copiaron del Lab 4/5 el linker, el overlay de LED y los archivos de consola USB. La lógica de CoAP y el sensor conserva los contratos del equipo con cambios para los dos perfiles. Salud se adaptó de la referencia del Lab 7. El manifiesto fijado se copió dentro de proyecto_final como referencia, mientras el build futuro reutilizará el workspace West existente.

## Reutilización en B2

Se copiaron íntegramente las fuentes del Lab 5 de L4F en la revisión del equipo indicada arriba. `firmware/lab5_border_router` aporta 10 archivos a `proyecto_final/firmware/border_router` y `firmware/lab5_rcp` aporta 4 a `proyecto_final/firmware/rcp`. La comparación SHA-256 de cada ruta relativa confirmó igualdad con el árbol de origen, incluidos los tres parches del BR, los overlays, Kconfig y la configuración optativa de Lab 8.


## Adaptación de servicios en C

El origen estructural de Compose, Telegraf y el provisioning de Grafana es `tools/fleet` del curso 4201327. La adaptación fija los cuatro tags existentes, lleva el acceso del host a loopback y usa variables locales para las credenciales. Los paneles y el bridge son implementaciones del proyecto final. El bridge usa las operaciones GET de aiocoap y los validadores CBOR del proyecto. [Referencia docente local](https://github.com/saacifuentesmu/4201327-iot_systems_design/tree/main/tools/fleet)

## Imágenes del stack local

Verificadas con Docker Desktop el 4 de diciembre de 2026.

| Imagen | Plataforma | Digest de repositorio |
|---|---|---|
| `eclipse-mosquitto:2.0.20` | `linux/arm64` | `eclipse-mosquitto@sha256:21421af7b32bf9ce508e9090c8eb13bb81f410ca778dc205506180a6f862d0eb` |
| `influxdb:2.7.11` | `linux/arm64` | `influxdb@sha256:d92a10e9e75aff18eca38ff3a8f0b4a800706a5dd44d1b0ece264af04458525b` |
| `telegraf:1.33.0` | `linux/arm64` | `telegraf@sha256:747cdcd15fce7acf93692d9394c31b0e2c812a9f2a770f8003428f4e6e81f5de` |
| `grafana/grafana:11.4.0` | `linux/arm64` | `grafana/grafana@sha256:d8ea37798ccc41061a62ab080f2676dda6bf7815558499f901bdb0f533a456fb` |
