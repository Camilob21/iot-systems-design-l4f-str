# Informe final STR: alarma térmica local en SoilSense Smart Alert

**Proyecto L4F · Cierre técnico · 9 de diciembre de 2026**

**Rama:** `str/alarma-local` · **Línea base:** `iot-original-baseline` (`ca1f3b36`)

## 1. Contexto y objetivo

SoilSense Smart Alert es un sistema IoT que mide temperatura con un termopar tipo K y un MAX6675. El nodo **S** publica temperatura y salud por CoAP. El nodo **C** puede consultar S y accionar su LED demostrativo original. El Border Router (**BR**), acompañado de una radio (**RCP**), enlaza la malla Thread con el host. El bridge del host publica en MQTT; Telegraf e InfluxDB almacenan series y Grafana las presenta. El bot de Telegram forma parte del sistema original. El termopar mide temperatura, no humedad; `/act/valve` controla un LED, no una válvula real.

La ruta remota es útil para supervisar, pero necesita conectividad y servicios externos al nodo. La extensión de **Sistemas en Tiempo Real (STR)** añade una señal visual que toma la decisión en S, aunque Thread esté desactivado. Para ello separa **cuándo se libera** una evaluación, **cuándo la ejecuta** el hilo y **cuánto demora**. Su objetivo es evaluar nominalmente cada **100 ms**, medir la respuesta respecto de un plazo de **100 ms** y no confundir un trabajo tardío con una liberación sin evaluación.

**Resultado de cierre:** GPIO10 se encendió, sostuvo el estado al enfriar y se apagó tanto con Thread activo como desactivado, en dos ciclos observados físicamente. CoAP y el LED original siguieron operativos. **No se certifica tiempo real duro** y la nueva comprobación de la cadena completa hasta Grafana y Telegram quedó pendiente.

## 2. Arquitectura original y arquitectura modificada

### Original

```text
Termopar K → MAX6675 → SPI → S: muestreador → última lectura
                                       └── /env/temp y /sys/health
S: /act/valve ────────────────────────────────────────→ LED GPIO8

C: cliente CoAP ←───────── malla Thread ─────────→ S
                                ↕ 802.15.4
                               RCP
                                ↕ UART Spinel
                                BR ←→ Wi-Fi / IPv6 OMR ←→ host
                                                            │
                                                 bridge CoAP → MQTT
                                                            │
                                           Telegraf → InfluxDB → Grafana
                                    Telegram: bot y alertas del host
```

El host consulta por IPv6 a través del BR; el BR y la RCP no ejecutan la alarma ni llevan telemetría por la consola USB.

### Modificada: rama local en el nodo S

```text
                    S: muestreador existente (SPI MAX6675)
                                │ publicación protegida
                         instantánea de temperatura
                            ├──→ CoAP original → Thread → host
                            └──→ reading_get() → hilo STR (prioridad 8)
                                                        │
SYSTIMER → k_timer (100 ms) → callback/ISR              │
                                   └─ buzón + semáforo ─┘
                                                        │
                                            histéresis → GPIO10
/act/valve ────────────────────────────────→ GPIO8 (sin cambios)
```

| Alcance | Qué incluye |
|---|---|
| **Añadido** | Temporizador, callback, buzón, semáforo, hilo local, lógica de histéresis, salida GPIO10, diagnóstico local y pruebas de lógica. |
| **Modificado mínimamente** | La aplicación S obtiene una regla condicional de CMake y dos opciones Kconfig. El montaje físico se selecciona con un overlay separado. |
| **Intacto** | `reading.c`, driver MAX6675, endpoints CoAP, LED GPIO8, perfiles originales, C, BR, RCP, bridge, MQTT, dashboards y bot. El dataset de S no se reaprovisionó y su NVS no se incluyó en la escritura de firmware. |

## 3. Cambios reales respecto de la línea base

Base local verificada: `ca1f3b36e7b2eff317c04956de1f57c8096ae74e`. Antes del cierre la rama y `main` partían de ese mismo commit. El diff de los archivos ya rastreados contenía **solo dos modificaciones**, con 18 inserciones y sin eliminaciones. Los demás archivos de la siguiente tabla son incorporaciones. Las rutas se expresan desde `proyecto_final/`.

| Archivo | Cambio y justificación |
|---|---|
| `firmware/node/CMakeLists.txt` | Modificado: añade las dos unidades C solo si `CONFIG_L4F_RT_ALARM=y`. Así el build original no enlaza la alarma. |
| `firmware/node/Kconfig` | Modificado: alarma optativa para S con GPIO y logging diferido no bloqueante; diagnóstico optativo si existe shell. Ambos desactivados por defecto. |
| `firmware/node/profiles/rt_alarm.conf` | Nuevo: habilita la alarma como fragmento de S sin modificar `server.conf`. |
| `firmware/node/profiles/rt_alarm_diagnostics.conf` | Nuevo: habilita por separado los máximos y el comando local `rt_alarm_stats`. |
| `config/overlays/node-rt-alarm-gpio10.overlay` | Nuevo: alias `l4f-alarm-led`, GPIO10 y `GPIO_ACTIVE_HIGH` para la placa verificada. |
| `config/overlays/node-rt-alarm.overlay.example` | Nuevo: plantilla no destinada a despliegue; orienta la selección de un GPIO dedicado en otro montaje. |
| `firmware/node/src/rt_alarm.c` | Nuevo: integra Zephyr, GPIO, temporizador, IPC, hilo, comprobaciones de configuración y medición. |
| `firmware/node/src/rt_alarm_logic.c` | Nuevo: implementa histéresis, validación, coalescencia y comparación de plazo; no depende de Zephyr. |
| `firmware/node/src/rt_alarm_logic.h` | Nuevo: define las estructuras de muestra, estado, buzón y trabajo usadas por la lógica y su adaptador. |
| `str/tests/test_rt_alarm.c` | Nuevo: casos de histéresis, sensor, fallo GPIO, sobrecarga y límite del plazo. |
| `str/tests/check_rt_alarm_clock.sh` | Nuevo: comprobación estática, con objdump, del reloj realmente enlazado en el ELF. No cronometra la placa. |
| `str/tests/compile-only.overlay` | Nuevo: GPIO emulado para compilar y verificar el alias sin hardware. Nunca para flashear. |
| `str/ADR-001-alarma-local.md` | Nuevo: decisión de diseño, alternativas descartadas y límites. |
| `str/BUILD_Y_RECUPERACION.md` | Nuevo: receta de compilación, lectura del diagnóstico y límites de recuperación. |
| `str/HITO_D_INTEGRACION.md` | Nuevo: procedimiento histórico de preparación física y puerta de recuperación. |
| `str/PROGRESO.md` | Nuevo: cronología de validaciones, hallazgos e incidencias. Las entradas antiguas son históricas. |
| `str/RET.md` | Nuevo: registro técnico de resultados, método, alcance y pendientes. |
| `str/GUION_SUSTENTACION.md` | Nuevo: ejecución breve de la demostración, cifras y ruta de integración pendiente. |
| `str/INFORME_FINAL_STR.md` | Nuevo: informe técnico autocontenido y fuentes. |
| `str/INFORME_FINAL_STR.pdf` | Nuevo: versión de lectura e impresión del mismo texto. |
| `str/maximos-str.svg` | Nuevo: gráfica de máximos observados, no de distribuciones ni de jitter. |

El mandato local de trabajo, su metadato `Zone.Identifier`, los binarios de firmware y los respaldos quedan **fuera de la publicación**. La tabla no cuenta archivos ignorados como si fueran cambios de código.

## 4. Explicación del código

### 4.1. Temporizador, interrupción e IPC

En [`rt_alarm.c`](../firmware/node/src/rt_alarm.c), el hilo configura la salida inicialmente inactiva. Si la configuración del GPIO falla, incrementa el error y no arranca el temporizador. Si tiene éxito, ejecuta:

```c
k_timer_start(&alarm_timer, K_MSEC(ALARM_PERIOD_MS), K_MSEC(ALARM_PERIOD_MS));
```

El primer argumento de tiempo es el retardo inicial; el segundo, el período. Ambos valen 100 ms. El ciclo no se implementa como «ejecutar y luego dormir 100 ms», que añadiría el tiempo de trabajo al intervalo.

```c
K_SEM_DEFINE(alarm_ready, 0, 1);

/* Extracto de alarm_release(), callback del temporizador. */
const uint64_t release_cycles = k_cycle_get_64();
k_spinlock_key_t key = k_spin_lock(&alarm_lock);

rt_alarm_release(&mailbox, release_cycles);
stats.releases++;
k_spin_unlock(&alarm_lock, key);
k_sem_give(&alarm_ready);
```

El fragmento conserva las operaciones del código; el comentario introductorio solo identifica su origen. El callback se ejecuta en contexto de expiración del temporizador. No lee SPI, no toma el mutex de temperatura, no maneja GPIO y no imprime. El semáforo **binario** arranca en cero y solo avisa «hay trabajo». El número de liberaciones pendientes y la marca de la más reciente están en el buzón, no en el semáforo.

El spinlock protege la actualización y el reclamo del buzón, además de las instantáneas de contadores. El hilo usa `k_sem_take(&alarm_ready, K_FOREVER)`; si despierta con una señal residual y el buzón está vacío, vuelve a esperar. Si encuentra *n* liberaciones, atiende la más reciente y registra *n − 1* como coalescidas. Por ejemplo, tres expiraciones antes del reclamo dejan una evaluación y dos liberaciones sin evaluación propia. No se forma una cola histórica de muestras ni de trabajos atrasados.

### 4.2. Hilo, prioridad y lectura compartida

El hilo se crea con `K_THREAD_DEFINE`, pila reservada de **2048 B** y prioridad `K_PRIO_PREEMPT(8)`. En la configuración usada, el muestreador original tiene prioridad **7** y OpenThread **8**. Un número menor tiene prioridad mayor en ese rango. OpenThread y la alarma comparten prioridad nominal: eso no garantiza un orden ni una latencia fija entre iguales.

El muestreador realiza la transacción SPI y, tras adquirir, duerme aproximadamente **2 s**. No hay una adquisición física cada 100 ms. La alarma reutiliza [`reading_get()`](../firmware/node/src/reading.c), que copia la última estructura bajo el mutex existente, sin tomarlo durante SPI en el muestreador. Extracto:

```c
k_mutex_lock(&reading_lock, K_FOREVER);
snapshot = latest;
k_mutex_unlock(&reading_lock);

if (snapshot.valid && k_uptime_get() - snapshot.at_ms >= SENSOR_MAX_AGE_MS) {
    snapshot.valid = false;
    snapshot.status = SENSOR_STALE;
}
```

El límite de frescura es **30 s**. La publicación contiene temperatura, secuencia, validez, estado y `at_ms`. El módulo exige que la muestra sea válida, esté en estado `SENSOR_OK`, sea finita y pertenezca al rango admitido; un fallo puede descalificarla aunque `valid` aún no se haya limpiado. Las repeticiones de una misma secuencia no se vuelven a evaluar para actuar. El tiempo envolvente observado de `reading_get()` puede incluir espera, adquisición del mutex, copia y desplanificación; no es el tiempo puro del mutex.

### 4.3. Histéresis y política ante fallos

En [`rt_alarm_logic.c`](../firmware/node/src/rt_alarm_logic.c) se parte del estado confirmado anterior. Solo después de validar la muestra nueva se aplican estos límites:

```c
if (t >= 35.0f) {
    desired = true;
} else if (t <= 28.0f) {
    desired = false;
}
```

Por tanto, entre **28 °C y 35 °C sin incluir los extremos**, el estado no cambia. Esto evita parpadeos y conmutaciones repetidas cerca de un único umbral. Una muestra inválida, vencida, repetida o con fallo no equivale a enfriamiento y no cambia la última salida confirmada. Si falla una escritura GPIO, se marca incertidumbre y se vuelve a intentar con una muestra sana nueva, sin contabilizar como exitosa la escritura fallida.

El alias de devicetree selecciona GPIO10 activo en alto. El código rechaza un alias ausente, un LED activo en bajo y el uso del LED original o de los pines SPI del MAX6675 en `gpio0`. Para actuar usa `gpio_pin_set_dt()`, no `led_set()`. La respuesta correcta de esta función confirma la escritura por software, no el flanco eléctrico ni la visibilidad del LED.

### 4.4. Tiempos y contadores

Sea **r** la marca tomada en el callback; **s**, la marca tras reclamar el trabajo; **f**, la marca al terminar la evaluación y su posible escritura. Con el reloj de hardware SYSTIMER a **16 MHz**, un ciclo nominal equivale a **62,5 ns**. Se usa `k_cycle_get_64()`; el driver de Zephyr extiende el contador físico. Las diferencias usan el mismo reloj y aritmética sin signo. Se evita tomar la hora programada del timeout como si fuese la hora real del callback.

| Magnitud o campo | Interpretación |
|---|---|
| `max_dispatch_cycles` | Máximo de **s − r**: demora observada del callback al hilo, incluido el reclamo. |
| `max_job_cycles` | Máximo de **f − s**: duración transcurrida; no tiempo puro de CPU. |
| `max_response_cycles` | Máximo de **f − r** por trabajo. No se obtiene sumando máximos tomados en trabajos diferentes. |
| `max_reading_cycles` | Máximo de la envolvente de `reading_get()`, no solo la espera del mutex. |
| `max_sample_ms` | Máximo de `k_uptime_get() - reading.at_ms` en transiciones confirmadas. Excluye adquisición física y no mide un flanco. Cero sin transiciones no es una latencia medida. |
| `releases`, `completed` | Expiraciones observadas y evaluaciones terminadas; una evaluación no implica temperatura nueva ni cambio de LED. |
| `pending`, `in_flight` | Liberaciones aún en buzón y trabajo reclamado todavía no terminado. |
| `coalesced` | Liberaciones registradas sin evaluación propia. |
| `late_jobs` | Trabajos atendidos con respuesta **estrictamente mayor** de 100 ms (1 600 000 ciclos). Igualdad no es tardanza. |
| `total_misses`, `transitions`, `gpio_errors` | Suma de coalescidas más tardías; escrituras de cambio confirmadas; y errores GPIO, respectivamente. |

En una instantánea coherente: `releases = completed + coalesced + pending + in_flight`. El comando local `rt_alarm_stats` copia los contadores bajo spinlock y formatea fuera de él. Los máximos del perfil diagnóstico **se acumulan desde el arranque**, mientras que las cifras de ventana se obtienen restando contadores de dos instantáneas sin reinicio. No se restan máximos para estimar un máximo de ventana. No hay una traza por liberación o trabajo.

## 5. Relación con Sistemas en Tiempo Real

La práctica conecta los conceptos vistos hasta el Lab 6 con un problema real. La columna de alcance distingue lo construido de lo que solo se puede discutir.

| Concepto | Alcance en la extensión |
|---|---|
| Hilos y planificación preventiva | **Implementado:** hilo STR con prioridad 8 separado del muestreador 7; un hilo preventivo de prioridad mayor puede interrumpirlo. |
| Prioridades e interferencia | **Implementado:** elección explícita de prioridades. **Discutido:** el efecto aislado de radio, OpenThread, otras tareas e interrupciones no fue medido. |
| Temporizadores e interrupciones | **Implementado:** expiración periódica de 100 ms y callback corto. **Medido:** expiraciones observadas y cadencia media aproximada, no la grilla de expiración ideal. |
| IPC y semáforo | **Implementado:** señal binaria de ISR a hilo, con buzón separado para contabilizar acumulación. |
| Mutex y exclusión mutua | **Implementado:** mutex del productor/consumidor para la lectura y spinlock breve para estado compartido con la ISR. Sus dominios son distintos. |
| Latencia y respuesta | **Medido:** máximos acumulados de despacho, trabajo, respuesta y muestra→GPIO. **No medido:** flanco físico y tiempo real de adquisición a LED. |
| Jitter | **Discutido:** variación entre instantes de liberación o comienzo. Una media cercana a 100 ms no lo demuestra; faltan marcas consecutivas por activación. |
| Deadlines | **Implementado y medido:** comparación del plazo para trabajos atendidos y conteo distinto de trabajos sin atención. |
| Planificabilidad | **Teórico:** exigiría cotas justificadas de ejecución, bloqueo e interferencia y considerar la política del buzón. No se deduce de máximos empíricos ni de cero tardías en dos ventanas. |
| Inversión de prioridades | **Teórico en esta medición:** una sección con mutex puede bloquear a un hilo de mayor prioridad si otro lo posee; la herencia que ofrece Zephyr puede mitigar ciertos casos, no imponer un máximo. No se reprodujo ni cuantificó una inversión en la placa. |

En términos prácticos, importa qué sucede **si la evaluación no se ejecuta a tiempo**, no solo el valor que finalmente calcula. El diseño favorece la decisión más reciente en lugar de procesar una cola de liberaciones antiguas. Hace visible ese compromiso mediante los incumplimientos de servicio.

## 6. Montaje físico

| Placa | Hardware verificado y función |
|---|---|
| **S** | ESP32-C6 rev. 0.2, flash física **16 MiB**. Termopar K/MAX6675, CoAP UDP 5683, LED original en GPIO8 y LED STR en GPIO10. |
| **C** | ESP32-C6, placa histórica de reemplazo de **8 MiB**; cliente CoAP en la CLI y servidor de salud UDP 5690. |
| **BR** | ESP32-S3 DevKitC, flash de 16 MiB y PSRAM de 8 MiB; conecta Thread con Wi-Fi/IPv6. |
| **RCP** | ESP32-C6 de 16 MiB; radio 802.15.4 controlada por el BR mediante UART1 Spinel a 460 800 baudios. |

```text
GPIO10 ─── [ 330 Ω ] ─── ánodo ──|>|── cátodo ─── GND de S
                resistencia            LED externo
Nivel alto → LED encendido. Nivel bajo → LED apagado.
```

Con S sin alimentación, verificar polaridad y ausencia de cortos; no conectar el LED a 5 V. El MAX6675 permanece en sus conexiones originales: GPIO19 (SCK), GPIO20 (CS), GPIO21 (SO), 3V3 y GND. El DTS generado confirmó que el grupo SPI predeterminado que declaraba GPIO10 como CS no está aplicado en ese perfil. No se usaron GPIO8, GPIO4 ni GPIO5 para la alarma. El [montaje original](../docs/HARDWARE.md#br-y-rcp--montaje-del-lab-5) documenta alimentación separada, TX/RX cruzados y masa común del par BR/RCP.

## 7. Metodología experimental

| Etapa | Procedimiento y control |
|---|---|
| Regresión del host | Se usó el entorno aislado con `host/requirements.lock` y `make -C proyecto_final test`. Se verificó un bloqueo inicial también en la línea base, en el contexto de ejecución restringido; la corrida válida terminó con **40 aprobadas, 0 fallidas y 0 omitidas**. MQTT en la prueba es simulado, no sustituye a Grafana real. |
| Lógica y configuración | El arnés C con sanitizador probó histéresis, fallo de lectura/GPIO y sobrecarga; el build sin alias se rechazó como se esperaba. Se verificaron ELF, DTS y hashes sin usar el overlay emulado en la placa. |
| Línea base Thread/CoAP | Con firmware original y datasets existentes, se comprobó partición común, vecino y ping C→S **3/3**. GET `/env/temp` devolvió **24,25 °C**. MAX6675 sano. |
| Instalación STR | Solo S, tras verificar identidad, capacidad real, geometría y respaldo privado. El binario diagnóstico se escribió desde `0x0`, esptool confirmó su hash y no se incluyó NVS en el rango borrado. S reinició con el firmware IoT + STR. C no se programó. |
| Ciclo con Thread activo | El usuario calentó suavemente la punta, retiró la fuente al encender y observó enfriamiento. C sondeó temperatura por CoAP y S entregó instantáneas de contadores. Se cotejó una transición de encendido y una de apagado con la observación visual. |
| LED original e independencia | Después del ciclo: `GET 0 → PUT 1 → GET 1 → PUT 0 → GET 0` en `/act/valve`. No se agregó ninguna transición en GPIO10; se restauró el valor inicial. El GPIO8 se verificó por protocolo, no mediante observación visual adicional. |
| Ciclo con Thread desactivado | S siguió alimentado y `ot state` fue `disabled` al inicio, en ambas transiciones y al cierre de la ventana. El usuario observó las mismas fases. Sin tráfico CoAP de temperatura en esa ventana: prueba de independencia, no una nueva medición del umbral absoluto. |
| Recuperación | Se reactivó Thread con el dataset existente. En la verificación posterior C fue `leader`, S `child`, misma partición, RSSI de S visto por C **−36 dBm**; nuevo GET C→S **25,25 °C** (secuencia 17). Se cerraron las consolas. |

En el ciclo en red, **34,5 °C** precedió al primer cambio junto a **35,0 °C**. Ya enfriando, una lectura de **28,5 °C** aún tenía solo una transición; el segundo cambio fue anterior al GET de **28,0 °C**. Otro GET cercano seguía informando 28,5 °C. Las consultas y los contadores no son una captura atómica de la muestra procesada: la evidencia física acredita encendido, retención y apagado; el punto exacto **≤28 °C** lo comprueba el arnés, no ese GET cercano.

## 8. Resultados experimentales

| Ventana | Tiempo del host | Liberaciones / evaluaciones | Coalescidas / tardías nuevas | Cadencia media |
|---|---:|---:|---:|---:|
| Ciclo térmico, Thread activo | 291,053 s | **2 911 / 2 911** | 0 / 0 | 99,984 ms |
| Ciclo térmico, Thread desactivado | 303,067 s | **3 030 / 3 030** | 0 / 0 | 100,022 ms |

| Máximo acumulado del arranque | Thread activo | Thread desactivado |
|---|---:|---:|
| Despacho ISR→hilo | 69,454 ms | 122,250 µs |
| Duración del trabajo | 49,625 µs | 32,438 µs |
| Respuesta | 69,497 ms | 131,313 µs |
| Publicación de muestra→retorno de GPIO | 89 ms | 99 ms |

![Máximos observados de respuesta y de muestra a GPIO con Thread activo y desactivado, en milisegundos](maximos-str.svg)

La gráfica compara dos magnitudes con el mismo tipo de escala, no estima causalidad. Los dos ciclos se hicieron en arranques diferentes. En pruebas iniciales se contaron **59**, **68** y **90** evaluaciones en la ventana sin Thread, en régimen y bajo ráfaga ICMPv6, respectivamente; esta última logró **16/16** respuestas. El máximo acumulado del arranque inicial con Thread fue **77,232 ms** de despacho, **43,31 µs** de trabajo y **77,275 ms** de respuesta. No se puede atribuir ese máximo a la ráfaga. Sin transiciones en esas ventanas no se obtuvo latencia de muestra a GPIO.

**Incumplimientos observados, sin ocultarlos:**

- **4** liberaciones coalescidas entre la ventana inicial sin Thread y la de régimen. Fueron registradas, pero no tuvieron evaluación propia. No se conocen los grupos exactos ni la causa.
- **3** liberaciones coalescidas en el arranque del primer intento térmico interrumpido; el sondeo de temperatura no fue válido para umbrales, pero los contadores de la alarma sí registraron esas omisiones. En sus 814 evaluaciones posteriores no se sumaron incumplimientos ni hubo transiciones.
- **5** liberaciones coalescidas en otro arranque, antes de la ventana del ciclo térmico con Thread. La ventana concluyó con ese mismo acumulado. No son las cuatro iniciales ni las tres del intento interrumpido.
- **0 trabajos ejecutados tarde** en esos registros y cero nuevas omisiones en los dos ciclos satisfactorios. Esto no equivale a «cero incumplimientos de servicio en todos los arranques». El fallo de sondeo no se clasifica como pérdida de una liberación STR.

**Coste estático.** S diagnóstico respecto de S original: **+560 B** de FLASH y **+2656 B** de RAM principal según el enlazador. GPIO10 diagnóstico respecto de GPIO10 sin diagnóstico: **+368 B** de FLASH, **+0 B** de RAM principal y **+640 B** en el archivo binario. No se midieron utilización de CPU, máximo de uso de pila ni sobrecarga temporal aislada del diagnóstico.

**No disponible:** jitter por activación, dispersión y percentiles de latencia, flanco físico, WCET, planificabilidad garantizada o distribución de pérdidas. Se necesitan marcas por activación y, para validar el flanco, medición externa; los contadores acumulados y el muestreo del shell no permiten reconstruir esos datos. El retardo entre la aplicación del calor y la publicación de la lectura tampoco fue medido.

## 9. Reproducción

### 9.1. Obtener el código y preparar una salida aislada

```bash
git clone --branch str/alarma-local --single-branch \
  https://github.com/Camilob21/iot-systems-design-l4f-str.git
cd iot-systems-design-l4f-str
git branch --show-current
```

Usar un workspace West aislado con Zephyr fijado a `2f0bc11264a8e72e214f3db0a3fa221eb022453a`, módulos compatibles y blobs declarados del HAL disponibles, y Zephyr SDK **1.0.1** (GCC RISC-V 14.3.0 en la validación). El commit de Zephyr no es el de este fork; clonar este fork no instala el SDK. En el ensayo se consumieron módulos y SDK ya disponibles sin modificar el workspace compartido. Ver [preparación y comandos de la línea base](PROGRESO.md#cómo-volver-a-compilar-sin-sobrescribir-la-base). No reutilizar una salida previa como si fuera un build limpio.

Desde la raíz del fork y con `west` del entorno ya preparado, adaptar **solo las rutas locales** del workspace y SDK. Esta receta reproduce board, fragmentos y overlays del comando validado:

```bash
project="$PWD/proyecto_final"
: "${WEST_AISLADO:?Indica la ruta al workspace West aislado}"
sdk="$HOME/zephyr-sdk-1.0.1"
mkdir -p "$project/build"
output="$(mktemp -d "$project/build/str-s-gpio10.XXXXXX")"
conf="$project/firmware/node/profiles"
overlays="$project/config/overlays"
sensor="$project/firmware/node/sensors/max6675.overlay"
(
    cd "$WEST_AISLADO" || exit 1
    export CMAKE_BUILD_PARALLEL_LEVEL=1
    export ZEPHYR_TOOLCHAIN_VARIANT=zephyr
    west build -o=-j1 -p never -b esp32c6_devkitc/esp32c6/hpcore \
      -d "$output" "$project/firmware/node" -- \
      "-DZEPHYR_SDK_INSTALL_DIR=$sdk" \
      "-DUSER_CACHE_DIR=$output/cache/zephyr" -DUSE_CCACHE=0 \
      "-DEXTRA_CONF_FILE=$conf/server.conf;$conf/rt_alarm.conf;$conf/rt_alarm_diagnostics.conf" \
      "-DEXTRA_DTC_OVERLAY_FILE=$sensor;$overlays/node-flash-16mb.overlay;$overlays/node-rt-alarm-gpio10.overlay" \
      -DCONFIG_L4F_OBSERVE=n
)
```

En WSL con memoria limitada, compilar secuencialmente y mantener Ninja a un trabajo; el [control de compilación](BUILD_Y_RECUPERACION.md) describe el lanzador local también para las pruebas internas de CMake. Verificar `zephyr/.config`, `zephyr/zephyr.dts`, `zephyr/runners.yaml`, SHA-256 e `esptool image-info`. Al quitar solo `rt_alarm_diagnostics.conf` se obtiene GPIO10 normal, sin `rt_alarm_stats`. Al quitar tanto los fragmentos STR como el overlay GPIO10 se obtiene el perfil original S. Nunca escribir el binario del overlay emulado ni asumir que otra placa tiene 16 MiB.

### 9.2. Montar sin volver a programar y, solo si hace falta, flashear S

**La S de la demostración ya tiene IoT + STR. No hace falta volver a programarla para montarla.** Conservar su sensor, GPIO8 y LED externo tal como están. Si se reconstruye una imagen, su hash puede diferir por marcas de compilación: validar esa imagen concreta y su tamaño antes de considerar la escritura.

Solo ante una nueva necesidad de flasheo, identificar físicamente S y su puerto actual, comprobar su flash real de 16 MiB y seguridad, verificar imagen, mapa y respaldo privado, y obtener autorización. La consola no debe estar ocupada. Se escribió con esptool 5.4.0; el equivalente del comando ejecutado es:

```bash
: "${PUERTO_S:?Indica el puerto USB de S físicamente identificado}"
esptool --chip esp32c6 --port "$PUERTO_S" --baud 460800 \
  --before default-reset --after hard-reset \
  write-flash --flash-mode keep --flash-freq keep --flash-size keep \
  0x0 "$output/zephyr/zephyr.bin"
```

En la imagen instalada, `zephyr.bin` tenía **619 648 B**. El borrado se reportó como `0x00000000–0x00097fff` inclusivos, equivalente a `[0x0, 0x98000)`; no alcanza NVS `[0x3b0000, 0x3e0000)`. SHA-256 del binario diagnóstico histórico:

```text
cf11ddc03924f4bc8ff3b75bb1b8d6c70bf5adcb707157926fe8bbdde9ef6db1
```

No usar `erase-flash`, no borrar NVS, no escribir eFuses y no usar el comando sobre C, BR ni RCP. Si una unidad declara 8 MiB, su geometría difiere o falta un respaldo verificable, **detenerse**. Ante dudas seguir la [puerta de recuperación](HITO_D_INTEGRACION.md#2-puerta-de-recuperación-y-autorización).

### 9.3. Reutilizar la infraestructura IoT original

Mantener los firmwares originales de C, BR y RCP. Alimentar y verificar Spinel desde el BR con `ot rcp version`, luego malla, Wi-Fi y ruta IPv6 OMR. Usar los datasets existentes; no ejecutar un reprovisionamiento sobre S o C. Si el BR pierde su dataset volátil, restaurar únicamente su respaldo privado conforme al procedimiento original autorizado. Con las direcciones OMR actuales, seguir el [runbook original](../docs/RUNBOOK.md#retomar-la-integración) para el host y comprobar una muestra reciente con `source=real` en **SoilSense · Flota** y el flujo de Telegram. No recompilar S sin STR para incorporar la infraestructura: el mismo firmware conserva los endpoints originales.

## 10. Conclusiones y límites

- Se obtuvo una alarma térmica con período explícito, IPC desde evento de temporizador, exclusión mutua acotada en el buzón y una salida distinta del actuador remoto. La señalización se mantuvo con **Thread desactivado**, sin desconectar la alimentación.
- El perfil diagnóstico permitió separar servicio omitido y tardanza. Los resultados son favorables en las dos ventanas estabilizadas, pero el incumplimiento de servicio en otros intervalos es real. Tampoco se obtuvo una garantía de tiempo real duro sobre el ESP32-C6.
- El sensor y el servicio CoAP subsistieron, incluido el retorno de Thread y el LED original. No se afirma haber validado fallos físicos del sensor ni que un GPIO exitoso garantice un flanco visible; la verificación visual solo cubre los dos ciclos registrados.
- **Pendiente para este candidato:** validación completa con BR/RCP, bridge, MQTT, Grafana y Telegram. Corresponde al montaje posterior del IoT original; no es una brecha de la demostración local. Tampoco quedan autorizados nuevos flasheos o experimentos por este informe.

## 11. Preparación para la sustentación

**Explicación en 30 segundos.** «SoilSense ya medía temperatura y la enviaba por Thread. Añadimos a S un temporizador que despierta un hilo cada 100 ms para consultar la última muestra del MAX6675. El LED nuevo enciende a 35 °C y se apaga a 28 °C sin depender de Thread. Lo vimos funcionar con y sin la red, y el actuador CoAP original siguió funcionando. Medimos buena respuesta en los ensayos, pero también detectamos liberaciones no atendidas; no afirmamos tiempo real duro».

**Demostración breve, sin repetir ensayos:** mostrar el montaje GPIO10 y distinguir GPIO8; presentar las dos transiciones con Thread y luego las dos con `ot state = disabled`; mostrar el GET/PUT/GET del LED original y el GET después de recuperar Thread. Terminar con **2 911/2 911**, **3 030/3 030**, los máximos **89/99 ms** de muestra a GPIO, **cuatro** incumplimientos iniciales y sus otros registros separados. No presentar gráficas históricas de Grafana como datos de este candidato.

| Pregunta probable | Respuesta breve |
|---|---|
| ¿Por qué funciona sin Thread? | La adquisición SPI, la decisión y el GPIO viven en S; ninguna está condicionada a recibir un paquete. |
| ¿Por qué no decidir dentro de la ISR? | La ISR debe ser corta. El hilo puede esperar en un mutex y accionar GPIO sin llevar ese trabajo al contexto de interrupción. |
| ¿Para qué sirven semáforo y spinlock por separado? | El semáforo despierta; el spinlock hace coherentes el timestamp, el pendiente y los contadores compartidos. El mutex original protege otro objeto: la muestra. |
| ¿Cien milisegundos es el tiempo de adquisición? | No. Es período nominal y plazo para una evaluación; el muestreador existente adquiere aproximadamente cada dos segundos. |
| ¿Qué pasó con las cuatro liberaciones? | El temporizador sí las contó; al atenderse la más reciente de cada grupo, cuatro no tuvieron evaluación propia. No fueron cuatro jobs tardíos. |
| ¿Por qué un máximo menor que 100 ms no basta? | No prueba el peor caso ni incluye trabajos sin evaluación. Faltan cotas, trazas y análisis de interferencia. |
| ¿99 ms equivale al tiempo físico desde el calor? | No. Se mide desde la publicación de la lectura hasta el retorno de la escritura GPIO. Excluye la dinámica térmica y el flanco físico. |
| ¿Cómo comprobaron el apagado a 28 °C? | Con prueba de frontera en el arnés. En la placa se cruzó la observación visual con el conteo y GET cercanos, no con una muestra interna sincronizada. |
| ¿Por qué es STR si no se garantiza tiempo real duro? | Porque hay activaciones, prioridades, IPC, plazo explícito y medición de cuándo ocurre el trabajo, con pérdidas contabilizadas. Garantizar todos los plazos requiere un análisis adicional. |

### Fuentes y trazabilidad

- [Registro de progreso](PROGRESO.md), [evidencia temporal](RET.md), [decisión de arquitectura](ADR-001-alarma-local.md), [compilación y recuperación](BUILD_Y_RECUPERACION.md), [Hito D](HITO_D_INTEGRACION.md) y [guion](GUION_SUSTENTACION.md).
- [Lógica STR](../firmware/node/src/rt_alarm_logic.c), [integración Zephyr](../firmware/node/src/rt_alarm.c), [lectura original](../firmware/node/src/reading.c), [overlay GPIO10](../config/overlays/node-rt-alarm-gpio10.overlay) y [pruebas de lógica](tests/test_rt_alarm.c).
- Los resultados se contrastaron con los registros locales de regresión, esptool, ciclo en red, ciclo sin Thread y CoAP de retorno. El repositorio publica solo el resumen depurado, no las capturas, las configuraciones locales ni los respaldos privados.
