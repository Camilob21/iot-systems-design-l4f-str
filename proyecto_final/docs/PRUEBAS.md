# Pruebas · Host e integración SoilSense L4F

**4 de diciembre de 2026, America/Bogota.** Las pruebas de host usaron Python 3.12, aiocoap 0.4.17 y fixtures. El contexto CoAP, el transporte MQTT y el envío de Telegram estuvieron simulados donde se indica. `PASS` significa que se observó el resultado de ese caso.

| ID | Caso ejecutado o previsto | Resultado | Evidencia |
|---|---|---|---|
| U01 | Decodificación unitaria de un driver MAX6675 propio | N/A | El firmware usa el driver nativo de Zephyr. H04 verifica la lectura física con ese driver. |
| U02 | Contrato CBOR y JSON, puerto de C, Content-Format, 5.03, timeout y datos inválidos | PASS | `tests/test_contracts.py` y `tests/test_session_c.py`; se rechaza la entrada inválida y cada recurso vuelve a consultarse. |
| U03 | Alerta alta, duplicado, histéresis y recuperación | PASS | Dos secuencias distintas disparan una alerta. Una lectura de 29 °C conserva una alerta activa y 28 °C la despeja con la configuración de ejemplo. |
| U04, U09 | Edad, sample_seq, boot_id, caída de uptime y MQTT retained | PASS | Una pareja repetida no publica ni renueva frescura. Se ejercitaron dos arranques y muestras vencidas con reloj de prueba. |
| U05 | Independencia de salud y temperatura | PASS | S conserva estado en línea con termopar abierto. C reporta `not_present`. |
| U06 | Observe del bridge, renovación y fallback | PENDIENTE | Nivel 2, sujeto a la validación completa de Nivel 1. |
| U07 | Telegram falso, cuatro comandos, allowlist, backoff y bot deshabilitado | PASS | Un fake recibe la alerta térmica y respuestas. Se simularon espera por límite de API y fallo de envío. |
| U08 | Nodo desconectado, recuperación, pérdida de broker y cola acotada | PASS | Reloj y MQTT falsos. Un estado retenido antiguo o pérdida del servicio no produce una alerta de nodo. |
| I01 | Compose, servicios listos y volúmenes | PASS | Compose aceptó la configuración local. Los cuatro servicios arrancaron y se confirmaron cuatro volúmenes. La recuperación tras reinicio queda pendiente. |
| I02 | Simulador → MQTT → Telegraf → InfluxDB → Grafana | PASS | 10 mensajes MQTT. InfluxDB contó un punto por cada uno de los cinco pares medición/nodo. La API de Grafana devolvió filas en los cinco paneles. Fuente `simulated`. |
| I03 | Loopback, variables locales y ausencia de CoAPS en código operativo | PASS | Revisión estática de puertos, plantillas y búsqueda con `rg -il` sin coincidencias. |
| H01 | Cuatro builds | PASS | BR, RCP, C y S compilaron y se programaron con hash verificado. [Hoja de build](BUILD_PENDIENTE.md). |
| H02 | PSRAM y enlace Spinel BR–RCP | PASS | El BR reportó 8 MB de PSRAM y devolvió la versión del RCP con `Done` en consola a 115200. |
| H03a | Partición común de BR, C y S | PASS | La ejecución local reportó `211512829` en los tres. C quedó leader. |
| H03b | Ping y CoAP local C→S | PASS | Ping asíncrono 3/3. La serie inicial de diez GET a `/env/temp` devolvió CBOR con `t` y `seq` y cuatro secuencias distintas. Las lecturas ambientales válidas se obtuvieron en la repetición H04a. |
| H04a | Lectura ambiental del MAX6675 | PASS | 10/10 lecturas de 23.75–24.25 °C con secuencias 2–11. Salud reportó `sensor=ok` y `read_fail=0`. |
| H04b | Respuesta a un cambio térmico controlado | PENDIENTE | Grafana y Telegram mostraron variación real. Queda registrar el estímulo térmico aplicado, la lectura inicial y la evolución hasta la recuperación. |
| H05a | CoAP Mac→S/C por OMR | PASS | ICMPv6 2/2 a cada nodo. Tras dos timeouts iniciales de S, se verificaron 5/5 GET de temperatura y 3/3 GET de salud en S y 2/2 GET de salud en C. Respuestas CoAP 2.05. |
| H05b | RTT de CoAP Mac→S/C por OMR | PENDIENTE | Guardar total, éxitos, mínimo, mediana y máximo por recurso con `l4f-iot coap get --count`. |
| H06 | LED por CoAP | PENDIENTE | `GET /act/valve` devolvió `v=0`. Probar desde C los PUT con `1` y `0`, observar el LED físico y confirmar cada estado por GET. Comprobar que un valor inválido recibe `4.00`. |
| H07 | Recorrido real de la telemetría | PASS | MQTT recibió cinco pares medición/nodo y cinco secuencias distintas de S. InfluxDB guardó los cinco pares con `source=real`. Las consultas de los cinco paneles del dashboard devolvieron datos reales. |
| H08a | Respuestas reales sin telemetría en chat privado | PASS | El 4 de diciembre de 2026 el usuario verificó `/start`, `/estado` y `/temperatura`. El bot devolvió la ayuda, el estado desconocido de S y C y el aviso de temperatura sin dato vigente. |
| H08b | `/estado` y `/temperatura` con datos reales | PENDIENTE | El usuario informó demora. La captura muestra los comandos de las 11:34 y 11:35 y los avisos automáticos. Pendiente repetir con el bot corregido y registrar las respuestas directas y su latencia. |
| H08c | Alerta térmica y recuperación con el nodo S | PASS | El usuario recibió en Telegram los avisos automáticos de temperatura alta (35.00 °C) a las 11:35 y temperatura normal (28.00 °C) a las 11:41 del 4 de diciembre de 2026. Los avisos incluyen los timestamps de recepción de las muestras, 11:35:13 y 11:41:04 (UTC−05). |
| H09 | Detección de nodo desconectado en menos de 180 s | PENDIENTE | Probar S y C por separado. Cronometrar desde cada desconexión hasta el estado offline y comprobar el retorno a online con telemetría y aviso. |
| H10 | Termopar abierto y recuperación | PENDIENTE | Comprobar que S mantiene salud, invalida la lectura térmica y vuelve a publicar temperatura al reconectar el termopar. |
| H11 | Batería simulada, reinicio y RSSI | PENDIENTE | Grafana ya muestra la batería etiquetada como simulada. Validar el cambio de uptime y el reporte de RSSI. Las alertas adicionales son de Nivel 2. |
| H12 | Caída y recuperación de Internet o del broker | PENDIENTE | Verificar el funcionamiento local sin Internet y observar los estados y la recuperación al volver el enlace o el broker. |
| H13 | Autonomía de C y S sin BR | PENDIENTE | Probar CoAP C→S con la ML-EID de S durante un corte controlado del BR y verificar la recuperación de OMR. |
| H14 | Estabilidad de la cadena real | PENDIENTE | Registrar un ensayo de al menos 30 min con estados de ambos nodos, muestras, huecos y fallos observados. |
| NA01 | Handshake DTLS | N/A | Fuera del alcance vigente. |

`pytest` reportó **40 PASS** tras añadir tres casos de reintento de respuestas con transporte Telegram simulado. Se verificó que el reintento usa la lectura vigente, que el envío tiene un límite de intentos y que se respeta el plazo ante una espera larga. `ruff check --no-cache --select E4,E7,E9,F host/src tests` pasó. `make validate` pasó en la validación anterior, con nueve configuraciones YAML, JSON y TOML, incluida la configuración Telegraf. Las consultas Flux se ejecutaron sobre datos simulados en el stack local y la validación con datos reales quedó registrada en H07.

La detección lógica vence a 150 s del último reporte válido. El bridge publica estado cada 5 s. La confirmación térmica con GET cada 5 s puede tomar alrededor de 10 s desde el cruce, según cuándo se lea la primera muestra distinta. Son valores de diseño. Para medirlos, registra inicio/fin, n, éxito/total, mediana y mínimo/máximo de RTT con la CLI. Para Telegram registra por separado aceptación de la API y observación en el celular.
