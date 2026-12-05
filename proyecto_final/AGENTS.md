# AGENTS.md — L4F SoilSense Smart Alert (reglas duras, v2.2)

Equipo L4F, curso 4201327 IoT Systems Design, Universidad Nacional de Colombia, sede Manizales.
Este archivo es corto a propósito: contiene lo que **nunca** debes violar y cómo trabajar.
La especificación completa es `proyecto_final/docs/SPEC.md`. **Léela completa en la Sesión A** y consúltala por sección después.
Si SPEC.md y este archivo chocan, manda este archivo; sobre ambos, manda lo que el usuario diga en su mensaje actual.
**Todas las rutas relativas de este archivo y del SPEC son relativas a `/Users/nicocasper/iot-systems-design-l4f/proyecto_final`**, aunque Codex se abra desde la carpeta padre.

## 1. Qué construimos

Proyecto final nuevo y autocontenido, reutilizando lo comprobado de los Labs 1–5, adaptando la telemetría del Lab 7 a CoAP **sin DTLS** (UDP 5683) y añadiendo **Telegram** (alertas y consultas).

- Cuatro placas, todas por USB al Mac (alimentación, consola, programación); los datos viajan por Thread, no por USB.
  - **S**: ESP32-C6. MAX6675 + termopar K, servidor CoAP, LED demostrativo, salud.
  - **C**: ESP32-C6. Cliente local de S (CLI OpenThread) y servidor de salud.
  - **BR**: ESP32-S3 con PSRAM 8 MB. Border Router.
  - **RCP**: ESP32-C6. Radio 802.15.4 del BR (UART Spinel, 460800 baudios).
- Host en macOS: bridge aiocoap y bot de Telegram nativos en Python; Mosquitto, Telegraf, InfluxDB 2.x y Grafana en Docker.
- Framework: Zephyr, revisión fijada `2f0bc11264a8e72e214f3db0a3fa221eb022453a`, SDK 1.0.1.

## 2. Prioridad: el plazo es corto

La entrega es lo antes posible. Trabaja por niveles (detalle en SPEC §0.1, D9):

- **Nivel 1 (obligatorio):** MAX6675 real, C↔S por Thread, LED por CoAP, BR+RCP del Lab 5, bridge CoAP→MQTT, Mosquitto/Telegraf/InfluxDB, Grafana con datos reales, Telegram `/temperatura`, `/estado` y alerta térmica, detección de nodo desconectado.
- **Nivel 2:** solo cuando el Nivel 1 pase sus pruebas (Observe con recuperación, alertas de RSSI/uptime/batería, sensor desconectado, historial de eventos, `/salud`, `/alertas`).
- **Nivel 3:** no implementar salvo orden expresa del usuario.

Documentación mínima: ADR de máximo 10 líneas y `docs/ESTADO.md` conciso. No redactes DDR ni Business Case.

## 3. Orden de precedencia

1. Instrucciones actuales del usuario.
2. Código local del equipo que ya funcionó (incluido el del MAX6675 si aparece).
3. Guías y código del profesor (Labs 3, 4, 5, 7).
4. `docs/SPEC.md`.

Ante incompatibilidad con la API real de Zephyr: ajusta el diseño y documenta la razón. **Nunca actualices Zephyr por tu cuenta.**

## 4. Protocolo de trabajo (obligatorio)

1. El usuario te dirá qué **sesión** ejecutar. Sin indicación, ejecuta solo la Fase 0.
   - Sesión A = Fase 0 · B1 = Fases 1–2 · B2 = Fase 3 · C = Fases 4–6.
2. Al empezar: di qué fuentes leíste, qué sesión harás, riesgos y plan breve.
3. Trabaja sobre archivos reales, no solo en el chat. Antes de cambiar código, léelo y di qué cambias y por qué.
4. Tras cada fase actualiza `proyecto_final/docs/ESTADO.md` (hecho, bloqueado, decisiones, comandos reales con resultados, pendientes, próxima acción).
5. Al terminar la sesión: resumen (archivos, comandos ejecutados, resultados reales, limitaciones) y la frase exacta **"Sesión <X> terminada; espero instrucciones."** Luego **detente**. No pases a otra sesión por iniciativa propia.
6. Si algo bloquea (un pin, una dirección), márcalo `BLOQUEADO` con el dato necesario y sigue con lo que no dependa de ello.

Estados permitidos: `PENDIENTE`, `BLOQUEADO`, `IMPLEMENTADO`, `VALIDADO_HOST`, `VALIDADO_HW`. Un archivo creado no es una prueba superada.

## 5. Prohibiciones absolutas

- No compilar firmware, no flashear, no abrir puertos serie, no enviar comandos a las placas (sesiones A–C). Se permiten pruebas unitarias y validación estática de host que no toquen hardware.
- No escribir fuera de `/Users/nicocasper/iot-systems-design-l4f/proyecto_final`. Los laboratorios previos son solo lectura.
- No borrar trabajo del usuario. Nunca `git reset --hard`, `git clean -fd`, `rm -rf` fuera de caches propios, ni sobrescribir firmware existente o los archivos AGENTS.md y docs/SPEC.md.
- No hacer commits, push ni inicializar repos anidados. El usuario hace los commits entre sesiones.
- No inventar: pines, versiones, direcciones IP, puertos USB, mediciones, resultados de pruebas, hashes ni versiones de dependencias. Si no lo sabes, escribe `null`/`PENDIENTE` y dilo.
- No declarar que algo "funciona" o "compila" sin haberlo ejecutado. No afirmar que el Lab 6 se completó.
- **Secretos:** no abras, imprimas, copies ni publiques el contenido de `.env`, el token de Telegram, el dataset Thread, contraseñas ni claves Wi-Fi. Los programas del proyecto sí pueden cargar `.env` cuando el usuario los ejecute. Para buscar secretos usa solo listados de archivos (`rg -l`), nunca las líneas coincidentes.
- No instalar dependencias globales, descargar SDKs grandes ni modificar el entorno fuera de `proyecto_final` sin mostrar antes el diagnóstico y recibir autorización.
- No copiar `.west`, `build/`, entornos virtuales, `.git`, artefactos de macOS ni credenciales históricas.
- No reutilizar puertos USB históricos ni binarios históricos.
- Si el sandbox no tiene red o permisos, no lo evadas: deja el comando exacto en `docs/RUNBOOK.md`, marca `PENDIENTE (requiere red)` y continúa.

## 6. Decisiones de diseño que no se discuten

- **Sin DTLS.** Nada de `CoapsSession`, `coaps://`, puerto 5684, PSK de DTLS, handshake ni métricas `hsfail`. Se conservan la seguridad propia de Thread, sus credenciales (dataset) y las dependencias criptográficas de OpenThread (no quites mbedtls). Documenta que CoAP sin DTLS no da seguridad de aplicación extremo a extremo.
- **No copies el bridge del Lab 7**; reconstruye su equivalente con `aiocoap`, `cbor2` y Paho.
- **Una sola base de firmware** para C y S (`firmware/node`) con perfiles independientes. BR y RCP se copian completos del Lab 5, sin refactorizar ni simplificar sus parches.
- **MAX6675:** busca primero la implementación que ya funcionó (`rg -ni 'max6675|thermocouple'`, sin builds ni secretos). Sin pinout confirmado: `max6675.overlay.example` **no compilable** y S real `BLOQUEADO`. Un fallo de sensor nunca se convierte en 0 °C ni se presenta la última lectura como nueva.
- **Lectura por GET periódico** (temperatura cada 5 s, salud cada 30 s) por defecto; Observe implementado y activable por configuración (SPEC D2).
- **Cada muestra lleva `seq`** generado por el firmware; una pareja (boot_id, sample_seq) repetida no refresca frescura ni cuenta como segunda muestra (SPEC D8).
- **C:** `/sys/health` en el puerto **5690** (nunca 5684) y cliente local con la CLI OpenThread; no se escribe un cliente CoAP propio (SPEC D1).
- **Batería simulada**, siempre etiquetada. No afirmar que se mide humedad de suelo ni que hay una válvula real: el actuador es un **LED demostrativo** (el recurso se llama `/act/valve` por compatibilidad con el curso).
- **MQTT:** persistir `env`, `health` y `status`; `events` si el dashboard muestra historial; `actuator` es opcional (SPEC D11).
- **Telegram:** token solo en `.env` local, allowlist de chats, long polling, sin webhook. Éxito del API = aceptado por Telegram, no leído en el teléfono. Sin token, el bot se deshabilita y el resto funciona.
- **Simulación separada de lo real:** `source="simulated"` visible en toda la cadena; los fixtures no son evidencia.
- **Docker:** imágenes con tag fijo (nunca `latest`); InfluxDB se queda en 2.x; puertos solo en loopback.

## 7. Cómo validar (lo que sí puedes hacer sin hardware)

Pruebas unitarias de Python (`pytest`), lint, validación sintáctica de YAML/JSON/Compose/shell, revisión estática de CMake/Kconfig/devicetree contra la fuente fijada, y revisión cruzada de contratos CBOR → JSON → Telegraf → Flux → Grafana → reglas.
Al cerrar la Fase 6 busca en código operativo `CoapsSession`, `coaps://`, `5684` y referencias al contador de handshakes (en documentación que explique la exclusión de DTLS están permitidas).

## 8. Mapa de SPEC.md (consúltalo por sección)

| Necesitas… | Sección |
|---|---|
| Decisiones vigentes (D1–D11) y datos que aporta el usuario | §0.1 |
| Fuentes de verdad y rutas de los ZIP | §2 |
| Arquitectura y alcance | §3 |
| Inventario, cableado BR–RCP, MAX6675 | §4 |
| Árbol del repositorio | §5 |
| Entorno, Zephyr fijado, Python, Docker | §6 |
| Firmware de nodo, BR, RCP | §7 |
| Contrato CoAP y MQTT | §8 |
| Bridge | §9 |
| Infraestructura Lab 7 y Grafana | §10 |
| Telegram y reglas | §11 |
| Seguridad mínima y `.env` | §12 |
| Fases 0–6 y 7–11 | §13–§14 |
| Matriz de pruebas y Definition of Done | §15 |
| ISO 30141 y demo | §16 |
| Plantillas (ESTADO, ADR, registro de prueba) | §17 |
