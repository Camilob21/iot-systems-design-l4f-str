# L4F — SoilSense Smart Alert | Especificación completa (SPEC) para Codex

**Versión:** 2.2 · 3 de diciembre de 2026 (incorpora las auditorías v2.1 y v2.2, ver §0.1)  
**Estado:** diseño autorizado; implementación y pruebas por ejecutar en el Mac del equipo.  
**Destino exclusivo de los archivos nuevos:** `/Users/nicocasper/iot-systems-design-l4f/proyecto_final`  
**Alcance:** Labs 1–5 + capacidades del Lab 7 adaptadas a CoAP sin DTLS + Telegram.  
**Ubicación de este documento:** `proyecto_final/docs/SPEC.md`. Las reglas duras y el protocolo de trabajo están en `proyecto_final/AGENTS.md` (corto). Este SPEC es la referencia detallada; ante cualquier conflicto prevalece `AGENTS.md` y, sobre ambos, las instrucciones actuales del usuario. Registrar en `docs/ESTADO.md` cualquier cambio a este documento.

> Esta es una instrucción de ingeniería para un agente de código, no un reporte de resultados ni una implementación ya validada. La prioridad es compatibilidad real, reproducibilidad y una demostración que funcione. No inventar archivos existentes, versiones, pines, mediciones ni resultados de pruebas. No afirmar que el Lab 6 se completó.

## 0. Mandato inmediato para Codex

**Modo de ejecución: por sesiones, con parada al final de cada una.** Sesión A = Fase 0. Sesión B1 = Fases 1–2. Sesión B2 = Fase 3. Sesión C = Fases 4–6. Al terminar la sesión indicada por el usuario en su prompt, escribe el resumen, actualiza `docs/ESTADO.md` y **detente**; no continúes a la sesión siguiente hasta recibir una instrucción nueva. Si el prompt no indica sesión, ejecuta solo la Fase 0.

Actúa como ingeniero senior de firmware Zephyr/OpenThread y sistemas IoT, trabajando conjuntamente con estudiantes. Construye una aplicación final nueva y limpia dentro de `proyecto_final`, usando los laboratorios comprobados como referencia técnica. No reescribas componentes que ya funcionan únicamente por hacer un proyecto nuevo. Se permite trasladar y adaptar código del curso y del equipo respetando sus licencias, conservando atribuciones y documentando diferencias.

**En esta primera etapa debes inspeccionar, diseñar y crear los archivos de firmware, servicios, configuración, dependencias y pruebas sin hardware. No compiles firmware ni flashees placas.** El usuario quiere coordinar esas actividades posteriormente. Se permite ejecutar validaciones estáticas y pruebas unitarias de host que no accedan a las placas. Antes de instalar dependencias globales o descargar un SDK grande, muestra el diagnóstico y solicita autorización si implica modificar el entorno fuera del destino. No abras puertos serie ni envíes comandos a las placas en esta etapa.

Trabaja de forma incremental en el sistema de archivos real, no te limites a proponer fragmentos en el chat. Al inicio indica qué fuentes están disponibles, riesgos y plan. Tras cada fase actualiza `docs/ESTADO.md` y entrega un resumen de archivos creados, cambios, comandos ejecutados, resultados, pendientes y siguiente fase. Si faltan datos físicos, crea configuración explícitamente pendiente, sin valores inventados, y continúa en los módulos que no dependan de ellos. No declares terminada la fase de hardware hasta medirla. Nunca borres trabajo del usuario, hagas `git reset --hard`, `git clean -fd`, sobreescribas firmware existente ni publiques secretos. No hagas commits, push ni inicialices un repo anidado sin acordarlo.

## 0.1 Decisiones de las auditorías v2.1/v2.2 y datos que aporta el usuario

Las siguientes decisiones **reemplazan** cualquier texto contrario más abajo. Fueron propuestas en las auditorías del 3-dic-2026; el usuario puede revocarlas por escrito. Registrar cada una como ADR breve (máximo 10 líneas) en `docs/ADR/`.

| # | Decisión | Detalle |
|---|---|---|
| D1 | Puerto de salud y cliente de C | C sirve `/sys/health` en UDP `health_port = 5690` (configurable; **nunca 5684**). El cliente local de C es la CLI OpenThread (`ot coap`), que puede usar 5683 sin colisión; **no se desarrolla un cliente CoAP propio en C**. Verificar contra la API de la revisión fijada que el servidor Zephyr acepte puerto configurable; si no, documentar el hallazgo y proponer alternativa sin inventar. `nodes.yaml` lleva `port: 5690` para C. |
| D2 | Modo de lectura y tiempos | Modo por defecto `poll`: el bridge hace GET de `/env/temp` cada 5 s y de `/sys/health` cada 30 s. Observe queda implementado (firmware y bridge) y se activa con `mode: observe`; es capacidad del Lab 3, no ruta crítica. Firmware: muestreo cada 2 s; invalida el dato tras 3 fallos consecutivos o 30 s de edad. Bridge: `stale_after_s` 30 en `poll` y 90 en `observe` (heartbeat 30 s, salud notificada cada 60 s); `offline_after_s` 150. Motivo: Observe ya dejó sin temperatura al dashboard y sus márgenes eran demasiado ajustados. |
| D3 | Alerta de temperatura | `consecutive_samples: 2`, contadas por **`sample_seq` distinto** y no por mensajes MQTT. En `poll` (5 s) la confirmación tarda ~10 s; en `observe` puede tardar hasta ~60 s si la temperatura cruza el umbral por menos de 0,5 °C. Documentar el retardo en `API.md` y `PRUEBAS.md`. |
| D4 | Nomenclatura del actuador | El recurso se llama `/act/valve` por compatibilidad con el contrato del curso, pero es **un LED demostrativo**. En `API.md` se documenta así; en Telegram, Grafana y mensajes de usuario se llama "LED". No hay válvula real. |
| D5 | Línea base Lab 5 | La valida el usuario a mano, en paralelo, con las cuatro placas. Codex no la ejecuta ni abre puertos serie. |
| D6 | Red de laboratorio | Preferir router propio o hotspot del celular (las redes institucionales suelen aislar clientes). Verificar aislamiento antes de culpar al firmware. |
| D7 | Red del agente | Si el sandbox de Codex no tiene red, no insistir ni evadirlo: dejar los comandos exactos en `docs/RUNBOOK.md`, marcar la tarea `PENDIENTE (requiere red)` y continuar con lo que no dependa de ella. |
| D8 | Identificador de muestra | `/env/temp` devuelve CBOR `{"t": <°C>, "seq": <uint32>}`; `seq` lo incrementa el firmware en cada lectura válida nueva y reinicia al arrancar. `"bid"` (uint16 aleatorio por arranque) es opcional; si no se genera, detectar reinicios por caída de `up` en salud. El bridge propaga `sample_seq` (y `boot_id` si existe) a MQTT, **no publica ni refresca frescura si la pareja (boot_id, sample_seq) no cambió**, y el motor de eventos cuenta muestras por `sample_seq` distinto. Las claves extra son aditivas: el contrato del curso `{"t": …}` queda como subconjunto; verificar que Telegraf y los parsers del curso las toleran. |
| D9 | Prioridad de entrega (plazo ajustado) | **Plazo: lo antes posible.** **Nivel 1 (obligatorio):** MAX6675 real, C↔S por Thread, LED por CoAP, BR y RCP del Lab 5, bridge CoAP→MQTT, Mosquitto+Telegraf+InfluxDB, Grafana con datos reales, Telegram `/temperatura`, `/estado` y alerta térmica con histéresis básica, detección de nodo desconectado. **Nivel 2 (solo cuando el Nivel 1 pase sus pruebas):** Observe con recuperación, alertas de RSSI/uptime/batería simulada, detección de sensor desconectado, historial de eventos, recordatorios, recuperación ante caída de servicios, `/salud` y `/alertas`. **Nivel 3 (no implementar salvo orden expresa):** control del LED desde Telegram, SQLite del bot, detección de anomalías, arranque automático, control térmico. El firmware de salud se mantiene (hace falta para detectar nodo desconectado). Documentación mínima: ADR breves y `ESTADO.md` conciso; no redactar DDR ni Business Case. |
| D10 | Secretos | Prohibido solo el PSK **de DTLS** y cualquier CoAPS; se mantienen las credenciales de Thread (dataset) y Wi-Fi, guardadas en archivos locales ignorados por Git. Los programas del proyecto pueden cargar `.env` al ejecutarse con autorización; Codex no abre, imprime, copia ni publica los valores de `.env`, token, dataset ni contraseñas, y al buscar secretos usa solo listados de archivos (`rg -l`), nunca las líneas coincidentes. |
| D11 | Persistencia MQTT | Obligatoria: `soilsense/+/env`, `+/health` y `+/status`. `+/events` es obligatoria si el dashboard muestra historial de eventos. `+/actuator` es opcional. |

**Datos que debe aportar el usuario** (llegan en el prompt de la Sesión B1; si vienen vacíos o `null`, aplicar §4.1: overlay bloqueado, sin inventar):

| Dato | Valor |
|---|---|
| MAX6675: GPIO de SCK / CS / SO (y alimentación usada) | PENDIENTE (usuario) |
| Modelo exacto de cada placa (C, S, BR, RCP) y tipo de USB | PENDIENTE (usuario) |
| Workspace Zephyr existente (ruta) | PENDIENTE (usuario) |
| ¿La rúbrica del profesor acepta omitir Lab 6 (DTLS) y Lab 8? | PENDIENTE (usuario; no asumir) |

## 1. Contexto y decisiones confirmadas

Equipo L4F (Los4Fantasticos), curso 4201327 IoT Systems Design de la Universidad Nacional de Colombia, sede Manizales. Los laboratorios previos establecieron comunicación IEEE 802.15.4, Thread/IPv6, CoAP/CBOR, sensado real, actuación mediante LED y acceso desde Wi-Fi a través de un Border Router.

| Tema | Estado y evidencia |
|---|---|
| Lab 1–5 | Implementaciones y DDR en el repositorio del equipo; Lab 5 constituye la base de red y aplicación. Las limitaciones experimentales previas no se convierten en garantías del nuevo sistema. |
| Sensor | El usuario confirma haber solucionado los problemas de lectura usando un módulo MAX6675 con termopar tipo K en lugar del DHT. El ZIP anterior no contiene su código ni su cableado; verificar el árbol local actualizado antes de reutilizarlo. |
| Lab 6 | Se intentó, pero hubo problemas de incorporación a la malla. Se excluye por instrucción explícita del usuario; no se conoce la causa raíz del problema. |
| Lab 7 | Implementar salud de nodos, bridge, broker, persistencia y visualización. El Lab 7 oficial deriva del Lab 6; esta versión lo adapta a UDP 5683 sin DTLS. |
| Telegram | Extensión elegida: alertas y consultas útiles desde el celular. |
| Lab 8 | Fuera de alcance mínimo; no implementar Golden Master, OTA, watchdog avanzado ni control automático como requisito. |
| Placas | C, S, BR y RCP conectadas al mismo computador durante la integración. Los enlaces de aplicación siguen siendo inalámbricos; USB sirve para alimentación, consola y programación. |
| Host | Ruta local del usuario en macOS. Confirmar versión, arquitectura y entorno instalado. |

Nombre provisional: **SoilSense Smart Alert / L4F**. Propuesta de valor: convertir mediciones térmicas y señales operativas en información accionable, sin exigir que el usuario mire constantemente una gráfica. No afirmar que se mide humedad de suelo ni que existe una válvula hidráulica real. El MAX6675 mide la temperatura en la unión del termopar; la interpretación (superficie, líquido, aire u otro medio) depende del montaje. LED = actuador demostrativo. Los límites térmicos de demostración no son límites agronómicos o industriales validados.

## 2. Fuentes de verdad y orden de precedencia

1. Instrucciones explícitas actuales del usuario (MAX6675, cuatro placas, sin Lab 6, no build/flash aún).
2. Código local del equipo que ya funcionó, incluido cualquier cambio reciente del MAX6675.
3. Guías y código original del profesor, particularmente Labs 3, 4, 5 y 7.
4. Este documento: propuesta de diseño y contratos nuevos. Ante incompatibilidad con la API real de Zephyr, ajustar el diseño documentando la razón, no actualizar Zephyr silenciosamente.

Ruta padre del equipo: `/Users/nicocasper/iot-systems-design-l4f`. Referencia docente: `https://github.com/saacifuentesmu/4201327-iot_systems_design.git`. Buscar primero una copia local o el ZIP que el usuario ya tiene, sin descargar ni sobrescribir fuentes por defecto. Si necesita descargar el repo, pedir/obtener autorización y registrar el commit; no reemplazar el material histórico con una rama cambiante.

Fuentes comprobadas en los ZIP históricos:

| Origen | Archivos/rutas | Uso |
|---|---|---|
| L4F | `firmware/manifest/west.yml` | Manifiesto del entorno de trabajo existente. |
| L4F | `firmware/lab4_5_sensors/` | Base de C y S, CoAP, lectura, linker, LED, consola, SLAAC y TX power. |
| L4F | `firmware/lab5_rcp/` | RCP funcional de referencia. |
| L4F | `firmware/lab5_border_router/` | BR, UART, PSRAM y correcciones de enrutamiento. |
| L4F | `firmware/tools/dashboard_coap.py`, `firmware/tools/requirements.txt` | Cliente/Observe existente; no necesariamente se conserva la interfaz. |
| L4F | `datos/lab5/avance.md`, `datos/lab5/flasheo_2026-11-13.md`, `ddr/` | Historial, montaje y evidencias. |
| Profesor | `west.yml`, `docs/setup.md`, `docs/api.md` | Revisión Zephyr y contrato CoAP. |
| Profesor | `labs/lab5.md`, `labs/sops/sop05_border_router.md` | Integración del BR, malla y ruta OMR. |
| Profesor | `labs/lab7.md`, `labs/sops/sop07_fleet.md` | Requisitos y pruebas de telemetría. |
| Profesor | `firmware/lab7_telemetry/src/health.c` | Base de salud; eliminar dependencia de contador DTLS. |
| Profesor | `tools/coap_client.py` | Rama `over_ip` usa aiocoap en CoAP no seguro. |
| Profesor | `tools/coap_mqtt_bridge.py` | Concepto y tópicos; NO copiar su dependencia `CoapsSession`. |
| Profesor | `tools/fleet/` | Docker Compose, Mosquitto, Telegraf, InfluxDB y Grafana. |
| Profesor | `docs/final_project.md`, `docs/iso_architecture.md`, `docs/ddr_template.md` | Entrega académica y arquitectura. |

No copiar credenciales históricas, datasets reales, `.west`, builds, entornos virtuales, artefactos macOS ni `.git`. Documentar origen y licencia de cada componente en `docs/PROVENANCE.md`. Las dos versiones del manifiesto difieren en organización y lista de módulos; elegir una sola estrategia compatible con el workspace real, no mezclarlas a ciegas.

## 3. Arquitectura objetivo

```mermaid
flowchart TD
    K[Termopar K + MAX6675] --> S[ESP32-C6 S: sensor + servidor CoAP + LED]
    C[ESP32-C6 C: cliente local + salud] <-->|Thread IPv6 / CoAP CBOR| S
    S <-->|IEEE 802.15.4 / Thread| R[ESP32-C6 RCP]
    C <-->|IEEE 802.15.4 / Thread| R
    R <-->|UART Spinel HDLC| B[ESP32-S3 BR]
    B <-->|Wi-Fi / IPv6 OMR| P[Mac: bridge aiocoap]
    P -->|JSON MQTT| M[Mosquitto]
    M --> T[Telegraf]
    T --> I[InfluxDB]
    I --> G[Grafana]
    M --> E[Motor de eventos Python]
    E <-->|HTTPS Bot API| TG[Telegram / celular]
    E -.->|Opcional: petición CoAP PUT mediante servicio local| P
```

**Cambio frente al diagrama anterior:** CoAP sin DTLS en puerto UDP 5683, y si se incluye el control, `CoAP PUT` en vez de `CoAPS PUT`. No eliminar la seguridad propia del enlace Thread, el dataset de red, ni las dependencias criptográficas internas requeridas por OpenThread. No implementar CoAPS, PSK DTLS, puerto 5684, handshake, pruebas de clave DTLS ni métricas falsas de `hsfail`. HTTPS hacia Telegram permanece obligatorio y no equivale a seguridad extremo a extremo en la malla.

Los cuatro dispositivos no son cuatro sensores. S y C son nodos de aplicación; BR y RCP son infraestructura. Grafana debe distinguirlos. No usar USB como sustituto del camino Thread–BR–Wi-Fi. Los servicios de host correrán en el Mac: bridge y bot nativos en Python, persistencia y dashboard en Docker. El bridge nativo evita depender del enrutamiento IPv6 hacia la malla dentro de la VM de Docker Desktop en macOS. Telegram necesita Internet; la malla, el broker y Grafana deben poder operar localmente sin él.

### 3.1 Alcance obligatorio y opcional

**MVP obligatorio:** MAX6675 real en S, C cliente local, LED de demostración controlable por CoAP, BR/RCP de referencia, malla única estable, `/env/temp` en S, `/sys/health` en S y C, MQTT, histórico, Grafana, alertas Telegram de temperatura y salud, consultas desde Telegram, pruebas y documentación.

**Opcional posterior a la validación:** control LED desde Telegram, alertas de cambios bruscos, automatización con histéresis, página web adicional, arranque desatendido. No condicionar el MVP a estos puntos. No incorporar IA generativa, nube MQTT, app nativa, Node-RED, OTA ni otras dependencias sin una necesidad concreta.

## 4. Inventario físico y decisiones pendientes

| Rol | Hardware de referencia | Responsabilidad | Verificar antes de compilar |
|---|---|---|---|
| S | ESP32-C6 | MAX6675, servidor CoAP, LED, salud | Modelo de placa, LED, SPI/CS/pines reales, puerto USB |
| C | ESP32-C6 | Cliente local de S y servidor de salud | Modelo, consola y estrategia de puerto CoAP |
| BR | ESP32-S3 con PSRAM 8 MB | Host OpenThread, Wi-Fi, rutas IPv6 | Variante y PSRAM, consola, UART Spinel |
| RCP | ESP32-C6 | Radio 802.15.4 controlada por BR | Modelo exacto, UART y puerto de programación |
| PC | Mac | Servicios de aplicación y consolas | macOS, arquitectura, SDK, Python, Docker, interfaz Wi-Fi |

**Cableado BR–RCP documentado en los repositorios:** BR GPIO5 TX → RCP GPIO4 RX; BR GPIO4 RX ← RCP GPIO5 TX; GND común. UART1 460800 baudios en ambos, sin cambiar sin evidencia. Alimentar cada placa mediante su USB; no conectar 3V3 ni 5V entre placas. Cablear apagadas, conectar RCP primero o simultáneamente con BR. La consola USB no sustituye el UART Spinel. El RCP no ofrece shell normal.

Historial de puertos del 13/11: RCP `/dev/cu.usbmodem5B140623681`; BR `/dev/cu.usbmodem5C850330501`. Son identificadores históricos, **no usarlos automáticamente**. C y S pendientes de inventario. Registrar los cuatro puertos por número de serie USB/MAC si está disponible; verificar antes de flashear. No confundir dos conectores USB de la misma placa con dos dispositivos distintos. Usar una sesión exclusiva por puerto. Evitar desconectar/abrir puertos durante esta fase.

### 4.1 MAX6675 — diseño y verificación

El nombre MAX6675K del usuario se interpreta como módulo MAX6675 para termopar K; confirmar marcado y modelo. Buscar primero código existente: `rg -ni 'max6675|maxim,max6675|thermocouple'` en el árbol del equipo, excluyendo builds, dependencias y secretos. Inspeccionar `git status` y archivos no rastreados, sin revertirlos. Si el usuario tiene cambios locales fuera del repo o un sketch funcional, reutilizar la información comprobada.

- Confirmar conexiones VCC, GND, SCK, CS, SO/MISO y polaridad del termopar; no inferir GPIO. Preferir lógica y alimentación compatibles con 3,3 V según el módulo real. No introducir 5 V en las entradas del ESP32. Verificar datasheet y condiciones del módulo antes de cablear. No conectar MOSI si no es necesario. No colisionar con GPIO del LED, USB, pines de arranque u otros periféricos.
- El MAX6675 es de solo lectura, SPI, normalmente modo 0, 16 bits MSB primero; comprobar el datasheet/driver. Bits D14:D3 representan temperatura, resolución 0,25 °C; D2 indica termopar abierto; D15 no es una medición negativa. Rango nominal 0 a aproximadamente 1023,75 °C; resolución no es exactitud. Usar frecuencia SPI conservadora (p. ej. 1 MHz, propuesta), con CS alto entre lecturas y tiempo de conversión suficiente (usar 2 s de muestreo inicial, muy superior a ~220 ms). Verificar manejo de endianidad y temporización. No usar temperaturas negativas ni reglas de plausibilidad del DHT sin revisión.
- Inspeccionar el árbol de Zephyr fijado: `drivers/sensor`, `dts/bindings`, Kconfig y ejemplos. Si hay driver MAX6675 compatible, emplear el binding, canal de temperatura y API exactos de esa revisión. No inventar `compatible`, símbolos Kconfig o pinctrl. Si no hay driver usable, crear adaptador SPI mínimo mediante API Zephyr verificada, con decodificador puro comprobable por pruebas.
- Crear `sensor_max6675.c/.h` o adaptación equivalente y `max6675.overlay` solo con el pinout confirmado. Si no se conoce, crear `max6675.overlay.example` claramente no compilable hasta completar el mapeo; no activar un fallback simulado por omisión. Perfil `S_REAL` debe fallar con mensaje claro si falta configuración de sensor; un perfil `S_SIM` es opcional, separado y visible en toda la cadena.
- Estados: `warming_up`, `ok`, `open_thermocouple`, `spi_error`, `stale`, `not_configured`. Nunca convertir un fallo a 0 °C ni presentar la última lectura como nueva. Última lectura válida con timestamp monotónico local, edad, secuencia y contadores; invalidar tras 3 fallos consecutivos o edad máxima configurada (90 s, ver D2), lo primero que ocurra, y recuperar en una nueva lectura válida. Un fallo aislado permite conservar la última lectura dentro de su ventana de frescura, sin actualizar su edad. Registrar errores sin inundar consola. No hacer SPI ni trabajo bloqueante dentro de callbacks CoAP.
- Rango de operación física y umbrales de aplicación son distintos. No aplicar el filtro antiguo de salto máximo 5 °C/2 s ni el límite 85 °C como rechazo universal; un termopar puede calentarse rápidamente. Si se añade regla de tasa de cambio, será aviso de diagnóstico configurable, no descarte silencioso. Validar finitud y rango del conversor.
- Pruebas del decodificador (si se implementa propio): `0x0000` → 0 °C, `0x0320` → 25 °C, `0x0328` → 25,25 °C, `0x0C80` → 100 °C, `0x0004` → termopar abierto, `0x7FF8` → 1023,75 °C. Confirmar que las lecturas inválidas no se publican como temperaturas. Estos son vectores sintéticos, no mediciones.

## 5. Plantilla del repositorio

Estructura propuesta, adaptar solo si hay una razón técnica y dejarla registrada. Crear los archivos reales, no directorios vacíos sin explicación. Mantener una sola fuente de firmware de nodo con perfiles C/S separados, no duplicar lógica.

```text
proyecto_final/
├── AGENTS.md                       # reglas duras y protocolo (corto)
├── README.md                       # arquitectura, requisitos, arranque y demo
├── .gitignore
├── .env.example                    # solo placeholders; nunca token real
├── Makefile                        # ayuda, validación, test, build/flash futuros separados
├── firmware/
│   ├── manifest/west.yml            # revisión fijada; si aplica al workspace
│   ├── node/
│   │   ├── CMakeLists.txt
│   │   ├── Kconfig
│   │   ├── prj.conf
│   │   ├── sections-ram.ld
│   │   ├── boards/
│   │   ├── profiles/{server.conf,client.conf}
│   │   ├── sensors/max6675.overlay.example
│   │   └── src/{main.c,app.h,reading.c,env_temp.c,valve.c,health.c,sensor_max6675.c,sensor_max6675.h}
│   ├── border_router/              # copia íntegra adaptada del Lab 5
│   └── rcp/                        # copia íntegra adaptada del Lab 5
├── host/
│   ├── pyproject.toml               # dependencias y entrypoints
│   ├── requirements.lock           # resolver en Mac, con versiones verificadas
│   └── src/l4f_iot/
│       ├── __init__.py
│       ├── config.py
│       ├── coap_client.py
│       ├── bridge.py
│       ├── models.py
│       ├── event_engine.py
│       ├── telegram_bot.py
│       ├── simulator.py
│       └── cli.py
├── infra/
│   ├── compose.yaml
│   ├── mosquitto/mosquitto.conf
│   ├── telegraf/telegraf.conf
│   └── grafana/{provisioning/,dashboards/}
├── config/
│   ├── nodes.example.yaml
│   ├── ports.example.yaml
│   └── thresholds.example.yaml
├── scripts/
│   ├── doctor.sh                   # diagnóstico no destructivo
│   ├── setup_host.sh               # solo entorno local, previa autorización
│   ├── build.sh                    # preparar, NO ejecutar todavía
│   └── flash.sh                    # preparar, NO ejecutar todavía
├── tests/{unit/,integration/,fixtures/}
├── docs/
│   ├── SPEC.md                     # especificación completa (este documento)
│   ├── ESTADO.md
│   ├── PROVENANCE.md
│   ├── ARQUITECTURA.md
│   ├── HARDWARE.md
│   ├── API.md
│   ├── RUNBOOK.md
│   ├── PRUEBAS.md
│   ├── ADR/
│   └── BUSINESS_CASE.md
└── evidence/README.md              # protocolos, evidencias reales sanitizadas
```

Las llaves del árbol son abreviaturas de archivos separados, no nombres literales. Si se confirma pinout, crear overlay definitivo. Agregar `.gitignore` para `.env`, archivos locales con credenciales/puertos/dataset, `.venv`, `.west`, `build/`, caches, `__pycache__`, datos de Docker, `.DS_Store`, logs con secretos y directorios de SDK. No ignorar manifiestos, configs de ejemplo, locks, código, documentación o evidencias sanitizadas. No usar git submodules por defecto. Si `proyecto_final` está dentro del repo L4F, mantenerlo como subcarpeta del mismo repositorio salvo instrucción de crear repo independiente.

## 6. Entorno y dependencias reproducibles

### 6.1 Diagnóstico previo (solo lectura)

En la terminal local de Codex:

```bash
ROOT='/Users/nicocasper/iot-systems-design-l4f'
DEST="$ROOT/proyecto_final"
printf 'Host:\n'; sw_vers; uname -m
printf 'Repo:\n'; git -C "$ROOT" status --short; git -C "$ROOT" rev-parse HEAD
printf 'Herramientas:\n'
for t in python3 west cmake ninja git docker rg; do command -v "$t" || true; done
python3 --version
west --version  # si disponible
cmake --version
ninja --version
docker compose version  # si disponible
```

Inspeccionar `west topdir`, `west list`, `west manifest --resolve`, `west sdk list` y `git -C <ZEPHYR_BASE> rev-parse HEAD` desde el workspace activo si existen. No ejecutar `west update` antes de saber dónde se encuentra. Verificar variables `ZEPHYR_BASE`, `ZEPHYR_SDK_INSTALL_DIR`, `ZEPHYR_TOOLCHAIN_VARIANT`, Python y PATH; no volcar variables que contengan secretos. Si falta herramienta, documentar instalación macOS/arm64 correspondiente, no ejecutar `apt`, `usermod dialout`, comandos WSL o comandos Linux a ciegas.

### 6.2 Zephyr fijado por el curso

- Revisión exacta: `2f0bc11264a8e72e214f3db0a3fa221eb022453a`.
- SDK referenciado: `1.0.1`. Confirmar instalación real y compatibilidad de host.
- C6: `esp32c6_devkitc/esp32c6/hpcore`, toolchain `riscv64-zephyr-elf`.
- S3: `esp32s3_devkitc/esp32s3/procpu`, toolchain `xtensa-espressif_esp32s3_zephyr-elf`.
- Mantener HAL Espressif y blobs de radio, OpenThread, zcbor y módulos de seguridad que requiera el manifiesto. No eliminar mbedtls solo porque no se usará DTLS de aplicación.
- El manifiesto L4F importa dependencias con `path-prefix: deps`, mientras el del profesor usa otra disposición. Reutilizar el workspace que ya funcionó si coincide; si no, proponer un workspace aislado (fuera del árbol versionado o ignorado) y usar el manifiesto fijado. Verificar permisos antes de crear/modificar ese workspace. No hacer checkout destructivo de un workspace que el usuario esté utilizando.
- Preparar el procedimiento `west update`, `west packages pip --install`, `west zephyr-export`, `west blobs fetch hal_espressif` y `west sdk install -t ...` para cuando sea autorizado. Confirmar opciones con `--help` de la versión instalada. No usar la última revisión de Zephyr como atajo para arreglar Kconfig, no mezclar Arduino/ESP-IDF como framework independiente.
- Conservar `sections-ram.ld`, iterable section de `coap_resource_soilsense`, overlays del LED, `usb_console.conf` y `usb_console.overlay` del equipo si corresponden a la placa. Revisar sus rutas y aplicarlos de forma explícita en la futura build.

### 6.3 Python y Docker

Preferir entorno separado de Zephyr: `proyecto_final/.venv`. Usar una versión de Python soportada por todas las dependencias; 3.11/3.12 son candidatos, no imposición sobre el entorno instalado. Declarar en `pyproject.toml` las versiones compatibles verificadas, resolver y fijar un lock real (no inventar números de versión ni hashes). Dependencias mínimas: `aiocoap`, `cbor2`, `paho-mqtt` (API callbacks VERSION2), `python-telegram-bot` (async), `PyYAML` o equivalente para configs, `python-dotenv` si hace falta; desarrollo: `pytest`, `pytest-asyncio` y linter. `pyserial` solo para herramienta futura de consola/inventario si se necesita. No `coaps.py`, no extras DTLS de aiocoap ni API de IA.

Docker base del curso (tags históricos verificados en sus archivos):

| Servicio | Imagen |
|---|---|
| Mosquitto | `eclipse-mosquitto:2.0.20` |
| InfluxDB | `influxdb:2.7.11` |
| Telegraf | `telegraf:1.33.0` |
| Grafana | `grafana/grafana:11.4.0` |

Comprobar disponibilidad y arquitectura arm64 cuando se permitan pulls. Si alguna imagen no está disponible o solo existe amd64, documentar y resolver conscientemente; no cambiar InfluxDB 2.x por 3.x (rompe consultas Flux y provisioning). No usar tags `latest`. Registrar digest real al verificar. Host bridge y bot se conectan a `127.0.0.1:1883`; Telegraf utiliza `mosquitto:1883` dentro de Compose. Grafana utiliza `http://influxdb:8086` dentro de Compose, nunca localhost de su contenedor. Publicar puertos por defecto en loopback: MQTT 1883, InfluxDB 8086, Grafana 3000. Si puerto ocupado, parametrizarlo sin detener otros servicios. No abrir hacia Internet. Volúmenes persistentes y healthchecks razonables; `depends_on` no asegura disponibilidad, implementar reintento de conexión.

## 7. Firmware de los cuatro roles

### 7.1 Nodo común C/S

Partir de `firmware/lab4_5_sensors` del equipo, mantener nombre del servicio y contrato, luego incorporar salud del Lab 7. `prj.conf` original contiene `CONFIG_NET_L2_OPENTHREAD=y`, `CONFIG_OPENTHREAD_MANUAL_START=y`, `CONFIG_OPENTHREAD_SLAAC=y`, `CONFIG_OPENTHREAD_DEFAULT_TX_POWER=20`, shell OpenThread, buffers de consola de 512 bytes para dataset, NVS, `CONFIG_COAP_SERVER=y`, `CONFIG_ZCBOR=y` y `CONFIG_ZCBOR_CANONICAL=y`. Preservar configuraciones comprobadas donde apliquen. El TX power 20 dBm es una configuración del curso, no garantía de potencia real ni recomendación universal: revisar hardware/regulación y no subirla a ciegas. Confirmar flags efectivos contra Kconfig del commit fijado. No copiar `prj.conf` de Lab 7 completo, pues hereda Lab 6.

**Perfil S:** (D8) `/env/temp` incluye `seq`, incremental por lectura válida nueva. Habilitar SPI y driver de MAX6675, tareas de lectura independientes de red, LED y endpoints `/env/temp`, `/act/valve`, `/sys/health`. Servicio Zephyr CoAP en UDP 5683. `GET` y Observe; notificación al cambiar más de 0,5 °C (o valor justificado) y heartbeat máximo cada 30 s (ver D2); muestrear cada 2 s inicialmente. Manejar `5.03` cuando no haya medición fresca, con reintento posterior. Mantener sincronización de lectura y de LED, no bloquear stack OpenThread. Si se usa float16 CBOR, cuantización adicional a altas temperaturas es posible; no afirmar que conserva resolución 0,25 °C en todo el rango. Mantener float16 si se demuestra exactitud requerida en el rango de demo o documentar evolución a float32 (sin cambiar la clave `t`) y prueba de interoperabilidad. No confundir bytes del payload con longitud total de datagrama.

**Perfil C:** cliente local y servidor de salud (decisión D1). No ofrecer `/env/temp` ficticio ni indicar que tiene sensor si no lo tiene. C sirve `/sys/health` en `health_port = 5690` (configurable, nunca 5684) y usa la CLI OpenThread (`ot coap`) como cliente local de S (GET de `/env/temp`, GET/PUT de `/act/valve`), para evitar la colisión conocida entre `ot coap start` y el servidor Zephyr en el puerto 5683. No se desarrolla un cliente CoAP propio en C. Si la revisión fijada de Zephyr no permite configurar el puerto del servidor, documentar el hallazgo, registrar un ADR y proponer una alternativa sin inventar API. No fingir que C reporta salud si la CLI ocupó su puerto. No implementar reenvío de datos vía USB.

**Salud:** adaptar `health.c` del profesor eliminando `dtls_handshakes_failed()` y demás referencias a DTLS. Preservar RSSI de enlace y uptime; estado de rol y sensor, fallos de lectura reales. Batería simulada solo como ejercicio pedagógico, claramente etiquetada: placas alimentadas por USB. El RSSI -127 original significa sin enlace válido; no presentarlo como medición de señal real. Para C, el estado de sensor será `not_present` y no se tratará como error. Definir periodo inicial 60 s, cambio mediante shell opcional; `health batt <mV>` solo para simulación visible. Añadir `boot_id` si puede generarse apropiadamente o usar caída de uptime para detectar reinicio con su limitación (reinicios no observados entre reportes pueden pasar inadvertidos). Evitar JSON booleano/null incompatible con las consultas si se usa el parser JSON clásico de Telegraf; verificar tipos con fixtures reales.

### 7.2 Border Router y RCP

Copiar directorios completos `lab5_border_router` y `lab5_rcp` del equipo, incluyendo CMake, Kconfig, configuración, boards y todos los `.c` (incluidos `rcp_tx_security.c`, `forward_nd.c`, `omr_guard.c` del BR). Mantener correcciones de TX security de enlace, vecino y prefijos; no son Lab 6 DTLS. Mantener Thread 1.4 en el par BR/RCP, UART1 460800, configuración PSRAM 8 MB según hardware, y NVS. Mantener inicio manual y procedimiento conocido durante integración; no activar autostart de Lab 8 inicialmente. El BR histórico usa `CONFIG_OPENTHREAD_SETTINGS_RAM=y`: guardar dataset fuera del código y restaurarlo tras reinicio cuando proceda. No forzar persistencia distinta hasta que la red básica funcione.

## 8. Contrato API CoAP y MQTT (fuente única)

Crear `docs/API.md` antes de implementar. Los ejemplos a continuación son **fixtures de diseño**.

### 8.1 CoAP UDP 5683

| Recurso | Nodo | Operación | Payload | Respuestas |
|---|---|---|---|---|
| `/env/temp` | S | GET, Observe | CBOR `{ "t": 24.5, "seq": 145 }` (+ `"bid"` opcional, D8) | 2.05; 5.03 sin dato fresco |
| `/act/valve` | S | GET/PUT | CBOR `{ "v": 0 }` o 1; texto `0`/`1` para CLI | 2.05 GET; 2.04 PUT; 4.00 inválido |
| `/sys/health` | S/C | GET, Observe | mapa CBOR de salud | 2.05; errores explícitos |
| `/.well-known/core` | S/C | GET si soportado | link-format | descubrimiento |

**Nomenclatura (D4):** `/act/valve` es el nombre de contrato heredado del curso; físicamente es un LED demostrativo y así debe documentarse y mostrarse al usuario.

Content-Format 60 (`application/cbor`) en mensajes CBOR; Max-Age basado en edad de la medición para temperatura; heartbeat Observe. Validar tipo, tamaño y contenido. PUT idempotente, LED inicial apagado (estado de actuación cerrado; LED de rol puede seguir iluminado), confirmar por GET; no inferir que se accionó solo por haber enviado paquete. No exponer actuación física peligrosa. Para C, si se adopta puerto alternativo, documentarlo explícitamente en configuración.

Salud CBOR propuesta:

```json
{"batt":3300,"batt_sim":1,"rssi":-56,"rssi_valid":1,"up":3600,"role":"router","sensor":"ok","read_fail":0,"ver":"1.0.0"}
```

En C: `sensor="not_present"`; `read_fail` omitir o documentar no aplicable. Los campos son ampliación propuesta del Lab 7; no hay `hsfail`. `batt_sim=1` en toda medición sintética de batería; `rssi_valid=0` si no hay vecino válido. Ajustar buffers CBOR y tamaño de CoAP conforme a las claves nuevas; comprobar codificación/decodificación y evitar fragmentación innecesaria. Registrar semántica, unidades, nulabilidad y procedencia.

### 8.2 MQTT y contrato de datos

Conservar namespace del curso y nombres de medición `env`, `health`, tag `node`. IDs estables `s`, `c` (no IP como ID). Tópicos adicionales propuestos para operación:

| Tópico | Productor | Contenido | Retain/QoS propuesto |
|---|---|---|---|
| `soilsense/s/env` | Bridge | temperatura válida, metadatos | no / 1 |
| `soilsense/{s,c}/health` | Bridge | salud válida, metadatos | no / 1 |
| `soilsense/{s,c}/status` | Bridge | conectividad, estado sensor, edad | sí / 1 |
| `soilsense/s/actuator` | Bridge | último estado confirmado LED | sí / 1 |
| `soilsense/service/bridge` | Bridge | disponibilidad (LWT) | sí / 1 |
| `soilsense/service/bot` | Bot | disponibilidad opcional | sí / 1 |
| `soilsense/{s,c}/events` | Motor eventos | transiciones, errores, recuperación | no / 1 |

`{s,c}` es notación, no tópico literal; MQTT usa `+` y `#` para filtros. No suscribirse a un filtro que vuelva a procesar eventos propios como telemetría. QoS 1 puede duplicar mensajes; diseñar idempotencia. No retener lecturas de temperatura como si fueran frescas. Status retained no equivale a prueba de conectividad; usar timestamp y vencimiento.

Ejemplo de temperatura en MQTT:

```json
{"t":31.75,"sample_seq":145,"boot_id":"a81f","received_at":"2026-12-03T20:15:00Z","source":"real","sample_age_s":2,"schema_version":1}
```

`sample_seq` y `boot_id` provienen del firmware (D8); `boot_id` se omite si el firmware no lo genera. El timestamp UTC lo asigna el bridge al recibir un dato real. `sample_age_s` solo si derivable del contrato (Max-Age y ventana conocida); si no, omitirlo y no inventar fecha de medición del nodo. `received_at` no equivale al instante de adquisición. En simulación usar `source="simulated"`, mismo esquema, IDs o ejecución segregados para no contaminar la base real. Para salud añadir `received_at`, `source` apropiado a salud real con batería simulada, y `schema_version`. Validar JSON estricto (sin NaN/Infinity). Configurar Telegraf explícitamente para `role`, `sensor`, `ver`, `source`, `received_at` y campos string que se decidan persistir, y mantener campos numéricos con tipo consistente. Probar si se usa tiempo de ingesta o timestamp de mensaje; documentarlo. No refrescar last_seen por duplicado, por republish de cache o por mensaje retenido antiguo.

## 9. Implementación del bridge (Mac, sin DTLS)

Crear servicio Python nativo, no copiar la implementación segura original. Usar `aiocoap.Context.create_client_context`, mensajes GET/PUT y cancelación de Observe de la API instalada, `cbor2` para CBOR y Paho para MQTT. Configuración por archivo local de nodos: ID, rol, OMR, puerto, capacidades. No hardcodear direcciones históricas; configurar OMR después de integrar mesh. URI con corchetes para IPv6 (`coap://[<OMR>]:5683/env/temp`). Usar OMR alcanzable desde Mac, no ML-EID ni RLOC ni link-local de nodo Thread para acceso off-mesh. Mantener ML-EID para cliente C dentro de mesh.

```yaml
# config/nodes.example.yaml — copiar a nodes.local.yaml tras conocer IPs
nodes:
  - id: s
    role: sensor_server
    host: null  # reemplazar con IPv6 OMR verificada
    port: 5683
    resources: [env/temp, sys/health, act/valve]
  - id: c
    role: mesh_client
    host: null
    port: 5690  # health_port alterno (decisión D1); nunca 5684
    resources: [sys/health]
```

El modo real debe rechazar `null` y mostrar diagnóstico, nunca generar direcciones. Implementar tareas independientes por nodo y recurso: Observe de temperatura, Observe salud; cada tarea mantiene último mensaje válido, timeout y backoff (p. ej. 2–30 s con jitter) propio. El bridge original re-registra por silencio de sesión general; eso puede dejar `/env/temp` sin observación cuando `/sys/health` sigue llegando. Corregirlo explícitamente: tras 5.03, timeout, cancelación, expiración, error de CBOR, reinicio o pérdida de contexto, reintentar el recurso afectado; no reiniciar toda la red. Si Observe no funciona, usar el GET periódico de la decisión D2 (visible en logs y estado); no usar polling agresivo ni abrir infinitos observers. **Decisión D2: el modo por defecto es GET periódico** (env cada 5 s, salud cada 30 s); Observe se conserva implementado y activable por configuración como capacidad del Lab 3.

Separar estado `node_online` y `sensor_valid`: una salud reciente no implica temperatura válida. Detectar nodo offline tras 150 s de ausencia de salud válida (objetivo Lab 7 <180 s), sensor stale tras 90 s sin temperatura válida o error 5.03 explícito. Estado inicial desconocido hasta primera respuesta; tras periodo de gracia, alertar si sigue sin llegar. El detector usa reloj monotónico, añade timestamp UTC para presentación. No declarar offline por caída del broker/bridge sin distinguir causa: publicar estado servicio/LWT, marcar telemetría no disponible y recuperar tras nuevos datos. Limitar memoria y colas, definir estrategia para broker caído (descartar muestras antiguas con contador antes que fabricar backlog fresco), manejar reconnect, SIGINT/SIGTERM, liberar tasks y contextos. Paho callback thread → asyncio mediante `call_soon_threadsafe` o cola segura. Logs estructurados con `node`, `resource`, `coap_code`, `age`, `retries`; no secretos. Separar `coap_client.py` como CLI de diagnóstico independiente del broker. PUT opcional desde host, siempre validar valor, respuesta y GET posterior.

## 10. Infraestructura del Lab 7 y dashboard

Tomar Compose y provisioning del profesor como base, no construir un stack diferente. En `compose.yaml` conservar Mosquitto, InfluxDB 2.x, Telegraf y Grafana; parametrizar `MQTT_PORT`, credenciales, org `greenfield`, bucket `soilsense`, retención 30 días propuesta. Usar `.env` local; no usar credenciales públicas del lab. Idealmente tokens con mínimo privilegio para ingesta/lectura de InfluxDB; MVP puede usar token de setup solo local si se documenta. Si MQTT permite anónimo por simplicidad inicial, mantener únicamente bind loopback y red Docker privada, no acceso WAN, documentar limitación. Preferir usuario/clave local si se configura de forma reproducible. Grafana sin acceso anónimo por defecto, con login local. No almacenar tokens reales en JSON provisionado; verificar sustitución de variables y permisos.

Telegraf escucha `soilsense/+/env`, `soilsense/+/health` y `soilsense/+/status` (obligatorios, D11) y `soilsense/+/events` (obligatorio si el dashboard muestra historial de eventos); `actuator` es opcional. Cada uno con parser compatible y pruebas. Parsear tópico en measurement y tag `node` según original. No usar `soilsense/service/...` como nodos. En dashboard usar nodos esperados de config o tabla auxiliar para mostrar estado aunque nunca hayan reportado; no depender exclusivamente de que InfluxDB ya tenga datos históricos. Consultas Flux verificadas con datos sintéticos y reales posteriormente. No usar `fill(previous)` para aparentar vida, mostrar `No data` y antigüedad. Evitar mezcla de tipos y gráficos de prueba con datos reales.

Paneles mínimos:

| Panel | Objetivo |
|---|---|
| Última temperatura real | Valor °C, hora, edad, estado del sensor |
| Histórico térmico | Curva con puntos faltantes explícitos, filtro temporal y nodo S |
| Estado de flota | S y C online/offline/desconocido, último reporte |
| RSSI | dBm solo cuando válido; sin enlace como estado |
| Uptime | Detección visual de reinicios |
| Batería simulada | Etiqueta SIMULADA y umbral configurable |
| Salud del sensor | ok/falla/stale, errores, C no aplica |
| Eventos | Temperatura alta, recuperación, offline, reinicio, etc. |

Infraestructura BR/RCP documentada, no mostrar RSSI/batería inventados de ellos. Grafana se conserva para requisitos técnicos; Telegram es la interfaz orientada a la acción. Acceso móvil a Grafana opcional en LAN con autenticación y exposición explícitamente autorizada; por defecto localhost. No repetir dependencia de CDN externa de Chart.js. Pruebas: MQTT suscriptor muestra JSON, Influx query devuelve punto, Grafana carga panel y tiempo, dejar el sensor constante no deja la interfaz aparentando caída si heartbeat funciona.

## 11. Telegram — capa diferenciadora

Crear un bot con BotFather por parte del usuario, guardar token localmente en `.env`, no pedir que lo pegue en chats, logs o Git. Usuario inicia conversación con `/start`; obtener chat ID mediante herramienta local controlada y configurar allowlist (`TELEGRAM_ALLOWED_CHAT_IDS`, opcional `TELEGRAM_ALLOWED_USER_IDS`). Rechazar chats no autorizados; por defecto chats privados, sin auto-inscripción pública. Token ausente: bot deshabilitado y mensaje de diagnóstico, el resto de stack funciona. Mantener HTTPS validado; no deshabilitar certificados ni exponer endpoint público. Long polling (sin webhook ni túnel), un único consumidor de updates por token.

**Comandos MVP:** `/start` y `/ayuda` (lista); `/estado` (S/C, estado de servicio y antigüedad), `/temperatura` (última medición válida y hora o mensaje sin datos), `/salud` (RSSI válido, uptime, estado sensor, batería SIMULADA), `/alertas` (estado/últimos eventos disponibles). Responder sin consultar directamente al ESP32 en cada comando; usar cache validada por timestamps. Si el bot arranca con cache vacía, esperar datos o responder «aún sin datos». No afirmar que un comando acciona LED en MVP. Opcional `/activar` `/desactivar` solo tras autorizarlo, validar chat/usuario, responder con confirmación real, no reintentar PUT indefinidamente. Actuación remota sobre CoAP no autenticado en mesh sigue siendo riesgo; no habilitar para control físico real.

### 11.1 Motor de reglas

Config inicial de demo, ajustar con usuario y pruebas:

```yaml
# config/thresholds.example.yaml
temperature:
  high_c: 30.0
  clear_c: 28.0
  consecutive_samples: 2   # muestras con sample_seq distinto (D3)
  stale_after_s: 30        # modo poll; usar 90 si se activa observe (D2)
health:
  expected_period_s: 60
  offline_after_s: 150
  battery_low_mv: 3000
  battery_clear_mv: 3100
  rssi_weak_dbm: -85
  rssi_clear_dbm: -80
notifications:
  reminder_s: 900
  enabled: true
polling:
  mode: poll        # poll | observe (D2)
  env_s: 5
  health_s: 30
```

Las dos muestras consecutivas son **muestras con `sample_seq` distinto y temperatura válida**, no dos lecturas duplicadas del broker. Con Observe, una temperatura alta estable podría esperar heartbeat para confirmar; si se quiere respuesta rápida, definir ventana/GET de confirmación o cambiar a una sola muestra validada y documentar. Histéresis, alertar por transición, recuperación una vez, recordatorio configurable, no spam. Eventos: temperatura alta/normal, sensor abierto/stale/recuperado, nodo offline/online, batería simulada baja/normal, RSSI débil/normal, reinicio (caída de uptime), servicio bridge no disponible/recuperado. Sin alerta de DTLS. Si servicio caído, evitar tormenta de múltiples offline inferidos. No alertar C por falta de sensor. No permitir que mensajes MQTT falsos de simulador parezcan real en demo.

Implementar `event_engine.py` como lógica pura y testeable, `telegram_bot.py` como transporte async separado. Cache por nodo con hora de recepción, estado y última medición válida; persistir estado mínimo de deduplicación/eventos en SQLite local si se justifica, o documentar pérdida de estado al reiniciar. Envíos asíncronos con cola acotada, timeout, backoff, respeto de HTTP 429/retry_after si disponible, sin bloquear bridge. Registrar evento aunque Telegram no esté disponible; aclarar que éxito de API significa aceptado por Telegram, no entrega leída en el teléfono. Al reconectar, enviar resumen de estado actual o eventos con timestamp; no mandar cientos de alertas antiguas.

Ejemplo de mensaje (solo ilustrativo):

```text
⚠️ L4F · Temperatura elevada
Nodo S · Termopar K / MAX6675
Medición: 31,75 °C · Umbral de demo: 30 °C
Estado: dato válido · 20:15 UTC
Consulta /estado para conocer la salud del sistema.
```

No incluir humedad ni agricultura validada sin sensores/ensayos correspondientes. Si batería simulada, indicarlo en cada alerta relevante. Mostrar hora local configurable (America/Bogota) y almacenar UTC. Registrar latencias de evento → aceptación API y, por separado, observación en celular, cuando se mida.

## 12. Seguridad mínima y honestidad del alcance

No implementar Lab 6. Thread mantiene su protección de enlace, pero CoAP sin DTLS no aporta confidencialidad/autenticación de aplicación extremo a extremo. Cualquier participante con acceso de red suficiente podría leer o enviar comandos. Red de laboratorio aislada, sin port forwarding público, broker local y allowlist Telegram. No presentar estas medidas como equivalentes a DTLS. Evitar puertos expuestos, datasets y Wi-Fi PSK en Git, capturas con token o chat ID, credenciales en historial, secretos en CLI/logs. Configurar `.env.example` sin valores reales:

```dotenv
MQTT_HOST=127.0.0.1
MQTT_PORT=1883
MQTT_USERNAME=
MQTT_PASSWORD=
INFLUX_ORG=greenfield
INFLUX_BUCKET=soilsense
INFLUX_ADMIN_PASSWORD=
INFLUX_TOKEN=
GRAFANA_ADMIN_PASSWORD=
TELEGRAM_BOT_TOKEN=
TELEGRAM_ALLOWED_CHAT_IDS=
TELEGRAM_ENABLED=false
APP_MODE=real
APP_TIMEZONE=America/Bogota
```

Los nombres definitivos deben coincidir con Compose y código; mapear `INFLUX_TOKEN` a las variables de inicialización y provisioning correspondientes, validar no vacíos antes de lanzar servicios que los necesiten. No imprimir `docker compose config` con valores secretos; usar modo validación silenciosa si la versión lo soporta. Documentar riesgo residual, futuro trabajo de seguridad y adaptación académica del Lab 7. El usuario indicó que no requiere Lab 6; no asumir autorización formal del docente para omitir criterios de seguridad, confirmar si la rúbrica lo exige.

## 13. Ruta paso a paso — ejecución obligatoria por fases

Usar estados `PENDIENTE`, `BLOQUEADO`, `IMPLEMENTADO`, `VALIDADO_HOST`, `VALIDADO_HW`. Un archivo creado no equivale a prueba superada. Las fases 0–6 constituyen la primera etapa autorizada; 7–11 son el plan posterior, **no ejecutarlas todavía**. Las fases 0–6 se ejecutan en tres sesiones separadas (A: Fase 0; B1: Fases 1–2; B2: Fase 3; C: Fases 4–6) con parada obligatoria al terminar cada una (ver §0). No detenerse por un GPIO o dirección pendiente si puede avanzarse en otros módulos; sí bloquear la build real de S sin pinout confirmado.

### Fase 0 — Diagnóstico y preparación

1. Confirmar que la ruta padre existe y que el destino es el solicitado; si contiene archivos, inventariarlos y preservar cambios. Crear destino si no existe.
2. Revisar estado de Git sin modificarlo, encontrar repositorio docente y buscar código del MAX6675 funcional. Inventariar configuraciones Zephyr, manifest y dependencias; identificar fuente que realmente corresponde a placas actuales.
3. Verificar que `AGENTS.md` y `docs/SPEC.md` ya existen (**no sobrescribirlos**); crear `docs/ESTADO.md`, `docs/PROVENANCE.md`, `docs/HARDWARE.md`. Registrar versiones detectadas, no supuestas. Registrar decisiones pendientes: GPIO MAX6675, variantes C6 y tipo de USB, disposición workspace, ruta OMR, puertos serie.
4. Definir matriz de compatibilidad, ruta de migración y lista de archivos de origen. Si la copia original del profesor no está disponible, continuar con el código del equipo y el contrato aquí descrito; indicar los componentes que requieren fuente adicional.

**Salida:** diagnóstico reproducible y plan, sin modificar laboratorios ni hardware. No inferir que Zephyr está listo solo porque existe `west`.

### Fase 1 — Scaffold, contratos y entorno

1. Crear estructura del §5, README inicial, `.gitignore`, `.env.example`, configs de ejemplo y ADR de alcance sin DTLS.
2. Definir `API.md`, esquemas, tipos y validadores comunes. Configurar Python y lock de dependencias verificado; si no hay autorización para instalar/descargar, dejar comandos y el lock pendiente, no fabricarlo. Preparar doctor y setup idempotentes; rutas relativas al repo, comillas y `set -euo pipefail` en shell bash.
3. Copiar manifiesto del entorno correcto. Preparar scripts de build/flash y Makefile con `help`, `doctor`, `test`, `validate` como objetivos seguros. Los objetivos de build y flash deben tener barrera de autorización/configuración; por defecto `flash.sh` imprime plan, exige rol, puerto confirmado y `--execute` explícito, no usa autodetección para flashear. No ejecutarlos en esta etapa.
4. Añadir `config/ports.example.yaml` con `null` para todos los puertos, modelos y tipo de consola pendientes. No fijar puertos históricos.

**Salida:** arquitectura documentada, árbol trazable, dependencias declaradas y configuración centralizada.

### Fase 2 — Firmware de S y C

1. Trasladar base Lab 4/5 incluyendo linker, overlay LED y configuración de consola; registrar procedencia.
2. Implementar perfiles exclusivos S real y C cliente, con capacidades explícitas. S: driver MAX6675 y validador, muestreo, CoAP temp, actuación; C: servidor de salud en `health_port` 5690 y cliente local vía CLI OpenThread (D1).
3. Incorporar salud del Lab 7 a ambos, sin `hsfail` ni DTLS. Ajustar tamaños CBOR y notificaciones.
4. Implementar manejo de errores, estados, shell de diagnóstico, reglas de frescura y pruebas puras de decodificación. Actualizar API y ejemplos.
5. Revisar todas las referencias `#include`, CMake, Kconfig, devicetree, linker, símbolos y API contra fuente local fijada. Si no hay SDK, describir qué queda por verificar en build. No afirmar que compila.

**Salida:** fuentes completas y revisión estática; S real puede quedar bloqueado por overlay si el pinout no se conoce. Nada de flash ni build de firmware.

### Fase 3 — Firmware BR y RCP

1. Trasladar directorios completos del Lab 5 del equipo, sin simplificar sus parches.
2. Comprobar coherencia de board, UART1, PSRAM, Thread versión y archivos de soporte. Crear documentación de cableado y arranque. Revisar `CMakeLists.txt` y referencias relativas tras reubicación.
3. Preparar perfiles de build separados y plantillas de inventario. No conectarse a puerto ni enviar comandos de shell de placa.

**Salida:** código listo para revisión de build posterior, conserva configuración probada del Lab 5.

### Fase 4 — Servicios y persistencia del Lab 7

1. Crear Compose y configuración de Mosquitto, Telegraf, InfluxDB y Grafana (reutilizar provisionamiento docente), cambiar credenciales y exposición local.
2. Desarrollar bridge CoAP/CBOR→MQTT y CLI independiente. Probar con mocks de aiocoap y CBOR, recuperación por recurso, broker caído y reinicios.
3. Crear simulador explícito, separado del modo real. Publicar fixtures `env`, `health`, `status` para S y C, incluido nodo silencioso, sensor inválido, batería simulada baja, RSSI inválido, reinicio, JSON inválido. No confundir fixtures con evidencias del proyecto.
4. Validar sintaxis Compose/YAML/JSON, consultas Flux y tipos de campos. Si Docker ya está disponible y el usuario autoriza ejecutar/pullar servicios, levantar stack local y verificar recorrido MQTT→InfluxDB→Grafana con simulación. Si no, dejar instrucciones exactas y pruebas pendientes. No exigir Docker para pruebas unitarias.

**Salida:** servicios implementados y pruebas de host verificadas donde el entorno lo permita; no se necesita placa para esta fase.

### Fase 5 — Telegram y motor de eventos

1. Implementar reglas, histéresis, estado offline, cache, deduplicación, handling de datos stale y fallo de servicios.
2. Implementar bot asíncrono con long polling, comandos, allowlist, secretos y logging redactado. Desacoplar del bridge y del dashboard.
3. Probar mediante fake del transporte Telegram, sin token real. Validar alta/normal, sensor fallido/recuperado, nodo offline/online, RSSI débil, batería simulada, reinicio, duplicados, reinicio de bot, error de envío y comandos no autorizados.
4. Preparar instrucciones BotFather y configuración local. No enviar mensajes reales ni registrar token en archivos versionados. Probar bot real solo cuando el usuario lo configure y autorice.

**Salida:** extensión Telegram implementada, verificable sin hardware ni Internet con mocks; operación real pendiente.

### Fase 6 — Revisión de preparación y punto de parada

1. Revisar compatibilidad de todos los contratos: CBOR→JSON→Telegraf→Flux→Grafana→reglas. Revisar configuración de IDs, recursos, puerto y flags de roles.
2. Ejecutar pruebas unitarias de host disponibles, validación estática Python, shell y configs; documentar dependencias faltantes. Revisar que no se introdujo `CoapsSession`, `coaps://`, 5684 ni dependencia del contador de handshake en código operativo. No rechazar referencias documentales que expliquen exclusión de DTLS.
3. Revisar secrets, rutas, permisos, manejo de fallos, docs de instalación y scripts. Crear `docs/PRUEBAS.md`, `RUNBOOK.md`, `ESTADO.md`, matriz de evidencias y hoja de build pendiente con prerequisitos.
4. Entregar resumen de archivos, comandos, tests reales, limitaciones y decisiones. **PARAR y esperar coordinación del usuario para fases 7–11.** No arrancar compilaciones o flash por iniciativa propia. No prometer funcionalidad completa antes de validar placas.

**Salida:** un repo nuevo autocontenido, con firmware y servicios implementados o bloqueos explícitos, apto para revisión técnica antes de compilar.

---

## 14. Etapa posterior — build, flasheo e integración (plan, no autorización)

### Fase 7 — Build reproducible, aún no flashear

Cuando el usuario autorice, confirmar board exacto, GPIO, consola USB y toolchains. Reutilizar workspace verificado y versión fijada. Compilar por rol en directorios independientes dentro de `proyecto_final/build`. Los siguientes comandos son plantillas: adaptar sintaxis de overlays/perfiles al CMake y `west --help` reales, ejecutar desde entorno Zephyr activo. No aplicar el overlay MAX6675 al cliente C.

```bash
cd /Users/nicocasper/iot-systems-design-l4f/proyecto_final
# Fuente de entorno Zephyr: ruta confirmada en fase 0.
west build -p always -b esp32c6_devkitc/esp32c6/hpcore -d build/rcp firmware/rcp
west build -p always -b esp32s3_devkitc/esp32s3/procpu -d build/br firmware/border_router
west build -p always -b esp32c6_devkitc/esp32c6/hpcore -d build/s firmware/node -- \
  -DEXTRA_CONF_FILE=profiles/server.conf -DEXTRA_DTC_OVERLAY_FILE=sensors/max6675.overlay
west build -p always -b esp32c6_devkitc/esp32c6/hpcore -d build/c firmware/node -- \
  -DEXTRA_CONF_FILE=profiles/client.conf
```

Si C/S necesitan USB CDC/JTAG, combinar perfiles y overlays adicionales apropiadamente (listas CMake y rutas verificadas), no reemplazar sin querer overlay del sensor o perfil. Comprobar `zephyr/.config`, devicetree generado, memoria, warnings, símbolos de driver y recursos, binarios y hashes. Confirmar que C no habilita sensor real, S sí, BR/RCP compatibles, y puerto real. Registrar comando exacto, commit, SDK, imagen y SHA256 de cada build. No cambiar pinout ni Kconfig a ciegas por error de compilación. Corregir uno a uno y volver a compilar solo rol necesario.

**Gate:** cuatro builds exitosas y artefactos identificados; no equivale a funcionamiento en placas.

### Fase 8 — Inventario USB y flash controlado

Cuatro placas pueden estar conectadas a la vez. Verificar alimentación suficiente, hub alimentado si hace falta, cables de datos y etiquetas físicas. En macOS, `ls /dev/cu.*`, `system_profiler SPUSBDataType` y `python -m serial.tools.list_ports -v` (si pyserial está instalado) ayudan a identificar; cruzar por desconexión individual controlada antes de tocar firmware. No usar `/dev/ttyUSB0` de Linux ni tomar el primer puerto encontrado. Identificar doble puerto UART/USB de una misma placa. Registrar tabla real:

| Rol | Modelo | Puerto flash | Puerto consola | MAC/serie | Build/hash | Verificado |
|---|---|---|---|---|---|---|
| RCP | pendiente | pendiente | no normal | pendiente | pendiente | no |
| BR | pendiente | pendiente | pendiente | pendiente | pendiente | no |
| S | pendiente | pendiente | pendiente | pendiente | pendiente | no |
| C | pendiente | pendiente | pendiente | pendiente | pendiente | no |

Cerrar monitores del puerto que se programará, confirmar físicamente rol y archivo, programar una placa cada vez. Plantilla `west flash -d build/<rol> --esp-device <puerto-confirmado>`; validar sintaxis del runner fijado. No reutilizar binarios históricos. No usar `esptool write_flash 0x0` por reflejo: el runner conoce offsets, bootloader y particiones, inspeccionar su configuración si se necesita flasheo manual. No borrar flash/NVS salvo diagnóstico y consentimiento. Verificar escritura y posteriormente boot log, no solo hash. Orden propuesto RCP, BR, S, C; RCP y BR cableados según §4 con alimentación segura. RCP no tiene consola normal: su aceptación se hace desde BR mediante `ot rcp version`.

### Fase 9 — Formar malla única y recuperar Lab 5

No confundir falla de unión a Thread con DTLS; DTLS se ha excluido, pero la unión depende de canal, dataset y stack. Ejecutar diagnóstico en capas. Cada comando siguiente es para la shell del dispositivo indicado, no para el shell de macOS. Confirmar sintaxis con `ot help` y `wifi help` de esa build.

1. BR/RCP: verificar boot, PSRAM, `ot rcp version`, `ot version`, ausencia de `Wait for response timeout` y errores `tx-security tx-timing`. No continuar hasta resolver Spinel. RCP no tiene dataset propio ni ejecuta comandos `ot thread start`; lo controla el BR.
2. Wi-Fi: conectar Mac y BR a la misma red de 2,4 GHz WPA2 compatible; preferir router propio o hotspot del celular (D6) y comprobar que no haya aislamiento de clientes. El SSID y contraseña los proporciona el usuario de forma local; `wifi connect -s <SSID> -p <password> -k 1` es el ejemplo histórico. Verificar `wifi status`, DHCPv4, dirección Wi-Fi link-local, sin aislamiento de clientes. No copiar contraseña en evidencia.
3. Elegir **un único dataset Thread**. Si se recupera dataset histórico, verificar que es el correcto y usarlo en los tres dispositivos de aplicación Thread (BR, S, C). Si se crea nuevo, generar solo en BR, con canal permitido y poco interferido (canal 25 histórico, no obligatorio), PAN ID y nombre únicos. Comandos históricos:

   ```text
   ot dataset init new
   ot dataset channel <canal-validado>
   ot dataset panid <panid-elegido>
   ot dataset networkname SoilSense-L4F
   ot dataset commit active
   ot ifconfig up
   ot thread start
   ot state
   ot dataset active -x
   ```

   Guardar hex en archivo local ignorado; contiene material sensible. No ejecutar `init new` individualmente en S o C. Asegurar estado `leader`/red operativa en BR cuando se crea red nueva. Los roles pueden cambiar tras formar la malla; no exigir que todos sean routers ni que el BR permanezca leader siempre.
4. Incorporar S y C uno a uno. Si están en red antigua, primero intentar parada y cambio de dataset controlado: `ot thread stop`, `ot ifconfig down`, `ot dataset set active <HEX-BR>`, `ot ifconfig up`, `ot thread start`. Si dataset persistente conflictivo, verificar y autorizar `ot factoryreset` (reinicia y puede cambiar puerto) como recuperación, no como primer paso automático. Comprobar canal, PAN ID, nombre, dataset y partición; nunca loguear la clave.
5. `ot state`, `ot child table`, `ot router table`, `ot neighbor table`, `ot ipaddr`, `ot ipaddr mleid`, `ot netdata show`, `ot br state`, `ot br omrprefix` según rol y soporte. Comprobar S y C comparten partición y prefijo, tienen ML-EID y OMR válidas. Si están detached o forman redes separadas, revisar dataset completo, buffers de consola, potencia legal, distancia/antena, canal/interferencia, versión firmware, logs. No recrear dataset cada vez. Empezar con placas a distancia corta y estable.
6. Desde C a S: `ot ping <S-mleid>` y CLI OpenThread (`ot coap`) como cliente (D1). Hacer 10 GETs, PUT 1/0 y GET confirmatorio. Comprobar lectura MAX6675 plausible y cambio del LED. Validar salud en ambos desde el Mac luego del siguiente paso.
7. BR debe estar `running`, OMR anunciado con SLAAC y NAT64 si disponible. NAT64 permite tráfico IPv6→IPv4 y no reemplaza la ruta IPv6 entrante Mac→OMR. En macOS obtener interfaz real con `networksetup -listallhardwareports`, `netstat -rn -f inet6`, `ifconfig`, `route -n get -inet6 <S-OMR>`. Si no aparece ruta OMR por RA/RIO, considerar ruta manual según SOP:

   ```bash
   # Ejemplo condicionado a prefijo, interfaz y link-local reales; requiere autorización sudo.
   sudo route -n add -inet6 <omr-prefix>/64 <br-wifi-link-local>%<wifi-interface>
   # Verificar con route -n get -inet6 <S-OMR> y ping6 / ping según versión macOS.
   ```

   No usar literalmente `en0` ni OMR históricos. Registrar ruta añadida y cómo retirarla (`route -n delete -inet6` con argumentos apropiados) sin tocar rutas ajenas. Si falla, distinguir Wi-Fi, alcance del siguiente salto, RA, firewall, aislamiento AP, OMR de nodo y transporte aiocoap en macOS. No recurrir a puente serie como camino principal. `wifi ps off` solo si diagnosticar latencia alta y previa comparación.
8. Mac→S/C: probar CoAP GETs por OMR mediante CLI propia (p. ej. `l4f-iot coap get --host <S-OMR> --path /env/temp`, ajustar al entrypoint real); decodificar CBOR y medir RTT. Probar `/sys/health` de S y C. Registrar direcciones en `nodes.local.yaml`. Solo ahora iniciar bridge real.
9. Prueba autonomía local: cortar BR de forma controlada, mantener alimentación de S y C y UART físicamente seguro (no dejar S3 alimentando RCP apagado). Confirmar C→S por ML-EID y LED; luego restaurar BR con dataset guardado, Wi-Fi y ruta. Registrar recuperación, no garantizar que partición sobreviva si no se probó.

**Gate:** red única comprobada, S→lectura real, C→S, Mac→S/C. Si un gate falla, solucionar esa capa antes de pasar al dashboard.

### Fase 10 — End-to-end Lab 7 adaptado y Telegram real

1. Completar `.env` local y configs, validar Compose sin mostrar secretos. Levantar stack (comando ejemplo `docker compose --env-file .env -f infra/compose.yaml up -d` desde raíz, ajustar mounts) y verificar estado/healthchecks.
2. Iniciar suscriptor local (`mosquitto_sub` instalado o ejecutado en contenedor, con credenciales si procede), bridge nativo configurado y confirmar `soilsense/s/env`, `soilsense/s/health`, `soilsense/c/health`. Cada valor debe coincidir con datos de consola/CoAP; no solo verificar que llegan mensajes.
3. Confirmar InfluxDB con consulta y paneles Grafana, incluidos timestamps, estados y diferencia entre temperatura y salud. Probar temperatura constante, sensor abierto y reconexión sin reiniciar bridge; observar re-registro independiente.
4. Crear bot BotFather y config allowlist, iniciar bot en Mac. Enviar `/start` y probar `/estado`, `/temperatura`, `/salud`, `/alertas`. Producir alerta de forma segura, con termopar calentado moderadamente (no llama, no tocar superficies calientes ni electrónica), o usar fixture claramente marcado en prueba separada. Comprobar histéresis y ausencia de spam. Registrar tiempo de envío/aceptación y recepción observada en celular.
5. Desconectar S, probar detección <180 s, volver a conectar y verificar recuperación. Repetir con C. Simular batería baja via shell, comprobar que se etiqueta simulada. Reiniciar nodo, comparar uptime. Desconectar solo sensor (con montaje seguro, según módulo), verificar que nodo online y sensor inválido no se confunden. Probar broker detenido/reinicio y ausencia de Internet sin caída de malla ni histórico local. No ejecutar prueba de clave DTLS; documentar `N/A: fuera del alcance`.
6. Si y solo si MVP funciona, considerar control Telegram opcional. No cambiar alcance antes de completar pruebas principales.

**Gate:** cadena real de datos completa, consultas y notificaciones reales, evidencias registradas. Los tests sintéticos no sustituyen este gate.

### Fase 11 — Entrega y sustentación

Actualizar DDR con arquitectura y mediciones; incluir ADR por elección de MAX6675, conservación Lab 5, adaptación Lab 7 sin DTLS, Observe/fallback, telemetría, infraestructura local y Telegram. Leer rúbrica y guía `docs/final_project.md` de la copia docente (confirmar alcance/track con profesor). Preparar Business Case según guía: cliente, problema, value path dato→información→acción→valor, modelo de negocio, service blueprint, características→consecuencias, Construction Viewpoint / IoT System Pattern. No inventar ingresos, exactitud ni métricas de mercado. Diferenciar prototipo de producto listo para industria.

## 15. Matriz de pruebas y Definition of Done

Crear casos numerados y conservar estado inicial `PENDIENTE`, entradas, resultado esperado, real, método, timestamp y evidencia. Los tiempos propuestos son objetivos, no mediciones. Los tests de host pueden ejecutarse ya si el entorno lo permite; los demás requieren autorización posterior.

| ID | Caso | Criterio de aceptación | Fase |
|---|---|---|---|
| U01 | MAX6675 decode | vectores §4 correctos; open no retorna 0 °C | host/estática si driver propio |
| U02 | CBOR y JSON | schemas, Content-Format, rechazo inválidos/NaN, unidades | host |
| U03 | Regla temperatura | alta una vez, sin repetición, clear por histéresis | host |
| U04 | TTL y dedup | duplicado o retained viejo no reinicia frescura; reloj simulado | host |
| U05 | Salud y sensor | C not_present no alerta; S inválido con salud reciente no es offline | host |
| U06 | Recuperación Observe | 5.03 y salud viva → reintento env; fallback y cancelación | host |
| U07 | Telegram | fake API, allowlist, error/429 y no token no bloquean bridge | host |
| U08 | Broker/servicios | reconexión, estado desconocido y colas limitadas | host |
| U09 | Identificador de muestra | misma pareja (boot_id, sample_seq) no refresca frescura ni cuenta como segunda muestra; `seq` nueva sí | host |
| I01 | Compose | configuración válida, servicios listos y persistentes | host autorizado |
| I02 | Simulación E2E | fixture MQTT→Influx→Grafana, source=simulated | host autorizado |
| I03 | Seguridad mínima | secretos no versionados, puertos localhost, no endpoint DTLS | host |
| H01 | Cuatro builds | board correcto, configs verificadas, imágenes y hashes | 7 |
| H02 | RCP/BR | `ot rcp version` funciona y PSRAM válida | 8–9 |
| H03 | Thread | S y C juntos, ping y CoAP local, 10 intentos registrados | 9 |
| H04 | MAX6675 real | lectura responde a cambio físico, sin dato falso en fallo | 9–10 |
| H05 | CoAP Mac→S/C | OMR alcanzable; GET válidos, RTT medido | 9 |
| H06 | LED | PUT válido cambia estado, GET confirma; inválido rechazado | 9 |
| H07 | Ruta real | sensor→CoAP→MQTT→InfluxDB→Grafana sin datos sintéticos | 10 |
| H08 | Telegram | consultas y alerta verificadas en celular | 10 |
| H09 | Nodo offline | detección <180 s desde desconexión, recuperación | 10 |
| H10 | Sensor falla/recupera | env inválido; salud sigue; env retorna automáticamente | 10 |
| H11 | Batería/reinicio/RSSI | batería simulada alerta; uptime detecta reinicio observado; RSSI inválido marcado | 10 |
| H12 | Internet/broker | Telegram falla sin impedir sistema local; recuperación y estados honestos | 10 |
| H13 | BR offline | C→S funciona o se registra limitación experimental | 9–10 |
| H14 | Estabilidad | observar al menos 30 min (objetivo propuesto); sin fallas no registradas | 10 |
| NA01 | Handshake DTLS | N/A, explícitamente excluido | — |

Medir RTT CoAP con `perf_counter`, reportar n, éxito/total, mediana y rango; detectar offline desde desconexión real hasta indicador; medir tiempo Telegram de evento al API y al celular por separado. Calcular bytes CoAP salud del log o captura y número de reportes/día (`86400 / periodo`; a 60 s = 1440 reportes por nodo al día, sin contar reintentos); radio-on time solo si hay medición o hipótesis explícita de tiempo por reporte. No presentar cálculos teóricos como consumo real.

Definition of Done de etapa 1: árbol nuevo, contratos consistentes, firmware fuente y configs, scripts preparados, stack y bot, pruebas de host con evidencia, limitaciones pendientes, sin flash ni builds. Definition of Done final: H01–H14 probados (limitaciones explicitadas), funcionalidad física, trazabilidad y entrega académica; no declarar compatibilidad completa hasta ello.

## 16. Mapeo ISO/IEC 30141 y relato de valor

Mapeo conceptual inicial, verificar terminología del documento del curso:

| Dominio | Elementos |
|---|---|
| PED | Medio físico cuya temperatura se mide |
| SCD | MAX6675, termopar, C6 S y LED |
| ASD | Servicio CoAP, procesamiento de datos, reglas y alertas |
| OMD | `/sys/health`, diagnóstico, operación de flota |
| RAID | Thread/BR y bridge como intercambio de información hacia consumidores; justificar límites de cada dominio |
| UD | Operador/usuario que consulta Grafana o Telegram |

Viewpoints: Foundational (comunicación y sensado); Business (acción y valor); Usage (consulta, alerta y respuesta del usuario); Functional (interfaces y flujos); Trustworthiness (frescura, recuperación y limitación de seguridad sin DTLS); Construction (implementación y despliegue). El proyecto no es una validación industrial ni un sistema de seguridad térmica certificado. No atribuir conformidad formal con ISO por usar esta correspondencia.

Guion de demo propuesto: lectura física → MQTT y Grafana → consulta Telegram → cambio térmico/alerta → recuperación normal → desconectar sensor o nodo y distinguir fallas → C controla LED por mesh. Usar evidencia si un escenario requiere más tiempo que el pitch; no simular en secreto. Business Case y decisiones comerciales deben fundamentarse en la aplicación finalmente acordada con el equipo.

## 17. Plantillas de memoria y forma de trabajar con Codex

### docs/ESTADO.md

```markdown
# Estado del proyecto
Fecha / commit base:
Fase actual:
Alcance vigente: Lab 1–5 + Lab 7 adaptado sin DTLS + Telegram
## Hecho (archivos y evidencia)
## En progreso
## Bloqueado (motivo y dato necesario)
## Versiones y hardware confirmado
## Decisiones y ADR
## Comandos ejecutados / resultados reales
## Pruebas pendientes
## Próxima acción exacta
```

### docs/ADR/NNN-titulo.md

```markdown
# ADR-NNN — título
Estado: propuesto / aceptado / sustituido
Contexto y necesidad:
Alternativas:
Decisión y justificación:
Consecuencias positivas y negativas:
Evidencia / prueba para verificar:
```

### Registro de prueba

```markdown
ID:
Fecha:
Modo: real / simulado / mock
Versión y rol:
Configuración (sin secretos):
Pasos y entradas:
Esperado:
Resultado real:
PASS / FAIL / PENDIENTE / N/A:
Evidencia:
Limitación / siguiente acción:
```

### Disciplina de ejecución

Antes de cada cambio, leer el código local relevante; explicar qué componente se modifica y por qué. Preferir parches mínimos basados en código funcional, módulos pequeños, interfaces y tipos claros, errores accionables. No dejar TODOs en funciones requeridas salvo bloqueo explícito documentado. No instalar frameworks redundantes. Revisar diferencias y probar en el nivel más bajo disponible. No saltar capas al diagnosticar. Si se modifica un contrato, cambiar firmware, host, Telegraf, dashboard, pruebas y documentación juntos. Mantener la fuente real, simulación y mocks separados. Si una limitación de permisos de Codex impide escribir o usar terminal, indicarlo y pedir solo el permiso necesario, sin intentar evadirla.

## 18. Prompts de trabajo

Los prompts por sesión (A, B1, B2 y C), la checklist previa y la checklist entre sesiones están en `PROMPTS_POR_SESION.md`, que el usuario mantiene fuera del repositorio o en `docs/`. Codex no debe inventar ni modificar esos prompts; solo seguir el que reciba.

**Primer mensaje esperado de Codex en cada sesión:** qué fuentes leyó (AGENTS.md y este SPEC), qué sesión va a ejecutar, riesgos y plan breve. **Último mensaje esperado:** archivos creados, validaciones realmente ejecutadas, bloqueos, y la frase exacta de parada: "Sesión <X> terminada; espero instrucciones.". Sin afirmar que se compiló, flasheó o probó hardware.
