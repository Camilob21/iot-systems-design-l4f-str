# Informe de evidencia temporal (RET)

**Estado:** S ejecuta el candidato diagnóstico GPIO10. Se validaron visualmente dos ciclos térmicos, uno con Thread activo y otro desactivado. El LED original respondió por CoAP y recuperó su estado. Aún no se midió el flanco eléctrico u óptico del LED. El registro está en [PROGRESO](PROGRESO.md).

## Medidas iniciales de S — 2026-12-09

| Ventana | Intervalo host / evaluaciones | Incumplimientos en la ventana | Máx. acumulado ISR→hilo / trabajo / respuesta |
|---|---:|---:|---:|
| Thread desactivado | 5,872 s / 59 | 0 | 21,63 µs / 32,44 µs / 54,06 µs |
| Thread activo, régimen | 6,873 s / 68 | 0 | 77,232 ms / 43,31 µs / 77,275 ms |
| Ráfaga ICMPv6, 16/16 respuestas | 9,007 s / 90 | 0 | 77,232 ms / 43,31 µs / 77,275 ms |

Los intervalos del host dan una cadencia media aproximada de **100 ms**, no jitter por activación. El máximo acumulado se tomó a 16 MHz: no se atribuye a la ráfaga ni es una garantía. Entre la ventana sin Thread y la de régimen, **4 liberaciones del temporizador fueron registradas, pero no tuvieron evaluación propia**: si se acumulan `n` liberaciones antes de que el hilo atienda el buzón, evalúa la más reciente y suma `n−1` a `coalesced`. No se conoce cuántos grupos hubo ni su causa. El diagnóstico cuenta las 4 en `total_misses`; `late_jobs=0` significa que ningún trabajo ejecutado medido desde su propia liberación excedió 100 ms, no que todas las liberaciones fueran atendidas. En estas ventanas no se registraron transiciones, por lo que no hay latencia de actuación válida. Fuente: `build/str-p0-flash.cv0LlP/result.json`.

## Ciclo térmico con Thread activo — 2026-12-09

**Satisfactorio.** El usuario observó el LED GPIO10 apagado al inicio, encendido al calentar, encendido durante el enfriamiento y finalmente apagado. La captura registró dos escrituras GPIO de transición sin errores.

| Etapa | Evidencia registrada |
|---|---|
| Encendido | 34,5 °C (secuencia 68), sin transición; primer cambio junto al GET de **35,0 °C** (secuencia 70). |
| Histéresis | Durante el enfriamiento permaneció en el estado encendido dentro de la banda, incluido un GET de **28,5 °C** (secuencia 161) con solo una transición. |
| Apagado | Segunda transición durante el enfriamiento, antes del GET de **28,0 °C** (secuencia 165). Un GET cercano aún mostraba 28,5 °C: el sondeo CoAP y el conteo GPIO no son atómicos y omiten muestras intermedias. El corte exacto **≤28,0 °C** se verifica en el arnés C, no mediante ese GET cercano. |
| LED original | `GET 0 → PUT 1 → GET 1 → PUT 0 → GET 0` en `/act/valve`; el contador de GPIO10 no cambió durante la secuencia. Se verificó el estado por CoAP, no por observación visual del LED original. |

**Temporización:** en 291,053 s, el hilo completó **2 911 de 2 911** liberaciones, sin coalescencias nuevas ni trabajos tardíos. Antes de esa ventana, el mismo arranque ya había acumulado **5 coalescencias** (otro arranque, distinto de las cuatro iniciales). Máximos acumulados a 16 MHz: despacho **69,454 ms**, trabajo **49,625 µs**, respuesta **69,497 ms** y publicación de muestra→retorno de la escritura GPIO **89 ms** para las dos transiciones. No son una distribución de jitter ni una cota de peor caso. Registro: `build/str-demo.UKzTdq/trace.jsonl`.

## Ciclo térmico sin Thread — 2026-12-09

**Satisfactorio.** El usuario vio encenderse el LED GPIO10 al calentar, permanecer encendido durante parte del enfriamiento y apagarse solo. S seguía alimentado, con el MAX6675 sano, y `ot state` devolvió **`disabled` al inicio, en ambas transiciones y al cerrar la ventana**. No hubo GET de temperatura por radio en ese modo: esta prueba acredita independencia de Thread, no vuelve a medir los umbrales absolutos.

| Ventana | Liberaciones / evaluaciones | Coalescidas / tardías (delta) | Máx. acumulado: despacho / trabajo / respuesta | Máx. muestra→GPIO |
|---|---:|---:|---|---:|
| Thread activo, 291,053 s | 2 911 / 2 911 | 0 / 0 | 69,454 ms / 49,625 µs / 69,497 ms | 89 ms |
| Thread desactivado, 303,067 s | 3 030 / 3 030 | 0 / 0 | 122,250 µs / 32,438 µs / 131,313 µs | 99 ms |

Las cadencias medias calculadas con el reloj del host son **99,984 ms** con Thread y **100,022 ms** sin Thread; no son medidas de dispersión por liberación. El máximo acumulado de `reading_get()` fue **17,125 µs** con Thread; la captura sin Thread no guardó ese campo, por lo que no hay comparación. Los máximos provienen de arranques separados, no de un ensayo que aísle el costo de Thread. En el arranque sin Thread no se registraron coalescencias ni tardanzas; las **cuatro liberaciones sin evaluación propia** del primer ensayo siguen siendo incumplimientos de servicio (no tardanzas), y el arranque del ciclo con Thread registró otras cinco antes de su ventana. La sesión reactivó Thread: S volvió a `leader`, detectó un vecino con **−44 dBm** y el resumen del ping al RLOC reportó **3/3**. Registro: `build/str-offline.8X4Hln/trace.jsonl`.

Con el firmware actual no se puede reconstruir **jitter por liberación, percentiles por trabajo, WCET ni el costo dinámico del diagnóstico**: no conserva marcas individuales y los máximos no se pueden restar. Un analizador externo en GPIO10 permitiría medir el flanco eléctrico, pero no las liberaciones internas sin una señal de referencia adicional. No se amplió la instrumentación para esta demostración.

**Verificación de retorno:** después de cerrar la captura y comprobar las consolas de ambas placas, C (`leader`) y S (`child`) volvieron a la misma partición con sus datasets existentes. C vio a S a **−36 dBm** y obtuvo **25,25 °C** (secuencia 17) en `/env/temp`. Evidencia: `build/str-coap-restored.aLnbL9/trace.jsonl`. No da por validada la cadena BR/RCP→bridge→Grafana.

## Matriz de requisitos

| ID | Criterio para aprobar | Evidencia y estado |
|---|---|---|
| F1 | Consumir `reading_get()` sin acceder a SPI ni al mutex privado; prueba de instantánea. | PASS de revisión y de integración con MAX6675 real. |
| F2 | LED nuevo, sin tocar `led_set()` ni `/act/valve`; dos salidas verificadas por separado. | PASS de GPIO10 visual y GPIO8 por CoAP, sin transiciones de alarma durante el PUT. |
| F3 | Encendido y recuperación local con S alimentado y el enlace o host desconectado en forma reversible. | PASS visual y dos transiciones registradas con `ot state = disabled`; Thread restaurado después. |
| F4 | Encender a 35 °C, apagar a 28 °C, conservar en la banda; procesar una sola vez una muestra sana nueva. | PASS funcional visual y de transiciones; umbrales exactos comprobados con muestras del arnés C. |
| F5 | Inicio sin datos; fallo, lectura vencida o no finita no cambian la última salida válida; probar recuperación. | PASS en el arnés C con fallos, datos inválidos y recuperación simulados; fallos físicos pendientes. |
| T1 | Liberación periódica nominal cada 100 ms con `k_timer`; cuantificar dispersión. | Cadencia media ≈100 ms; dispersión por liberación no observable con este perfil. |
| T2 | Respuesta liberación→fin de evaluación ≤100 ms; incluir la operación GPIO si corresponde. | Ningún trabajo ejecutado fue tardío en las ventanas medidas; no certifica las liberaciones sin evaluación. |
| T3 | Objetivo ≤150 ms desde `at_ms` hasta actuación cuando una muestra nueva cambia la salida. | 89 ms con Thread activo y 99 ms desactivado; flanco físico sin medir. |
| T4 | Contabilizar activaciones coalescidas, jobs tardíos y registros perdidos; objetivo 0 incumplimientos en los ensayos. | **Objetivo global de 0 no satisfecho:** cuatro liberaciones coalescidas en el ensayo inicial, tres en el arranque del primer intento térmico interrumpido y cinco en el arranque del ciclo válido con Thread. Cero trabajos ejecutados tardíos registrados en esas capturas. No hay traza individual para evaluar pérdidas de registro. |
| R1 | Perfil OFF contra línea base; con alarma ON preservar API, muestreo, LED remoto, malla y host; comparar tiempos y memoria. | PASS de compilación OFF: devicetree y memoria estática iguales a la base de S. Con ON: MAX6675, malla y CoAP verificados; dashboard nuevo y sobrecarga dinámica pendientes. |

## Escenarios comparables

| ID | Ensayo | Evidencia y estado |
|---|---|---|
| A0 | Perfil original: build, memoria, comportamiento físico y pruebas de IoT autorizadas. | PASS build y memoria estática; PENDIENTE pruebas físicas y de IoT en esta sesión |
| A1 | Alarma activa con carga habitual de red; objetivo inicial: 10 min de captura. | Ventana de 291,053 s validada; no se alcanzaron los 10 min. |
| A2 | Alarma activa con tráfico CoAP adicional controlado y autorizado. | PENDIENTE |
| A3 | Comprobar independencia sin desconectar la alimentación de S. | PASS: ciclo completo con Thread desactivado y S alimentado. |
| A4 | Estímulo térmico seguro y fallos del sensor; registrar transiciones reales por sentido. | Dos transiciones térmicas validadas con Thread; fallos físicos del sensor pendientes. |
| A5 | Regresión de CoAP, LED remoto, MQTT, dashboard y Telegram con alarma activa. | CoAP de temperatura y LED original verificados; recorrido nuevo hasta MQTT, dashboard y Telegram pendiente. |
| A6 | Comparar costo de observabilidad activada/desactivada y contabilizar pérdidas. | PENDIENTE |

Con alarma, diagnóstico y GPIO10, el enlazador reportó **+560 B de FLASH y +2656 B de RAM principal** respecto de S OFF. Con GPIO emulado y diagnóstico, reportó **+768 B y +2720 B**. Ninguna comparación mide el costo aislado del diagnóstico, la utilización de CPU o el uso real de pila.

## Qué se medirá

- Mismo reloj o sincronización demostrada para `r` (liberación), `s` (inicio), `f` (fin), `a` (actuación) y `at_ms` (publicación). Separar la confirmación física por flanco del retorno de la API GPIO. Registrar resolución, rollover, frecuencia, carga y costo de instrumentación.
- Jitter de liberación/inicio y latencia de despacho `s−r`; tiempo transcurrido de job `f−s` y respuesta `f−r`; `a−at_ms` no incluye el tiempo desde el cambio físico de temperatura hasta la publicación de la muestra. La duración de `reading_get()` incluye posible espera y preemption, no es el bloqueo puro del mutex.
- Reportar cantidad, mínimo, media, mediana, p95/p99 y máximo observado, además de pérdidas y tardanzas. No contar dos veces una liberación omitida como un job tardío; no declarar cero incumplimientos si faltan registros. Un máximo observado no es WCET garantizado.
- El árbol fijado contiene opciones de Thread Analyzer y tracing CTF con posibles backends UART/RAM. Su presencia no confirma compatibilidad operativa ni costo en la ESP32-C6. Para análisis de respuesta de prioridades fijas hacen falta cotas justificadas de ejecución, bloqueo e interferencia, incluida la radio; sin ellas el resultado será experimental.

## Instrumentación implementada y límites

El timer cuenta **callbacks de expiración observados**, no ticks ideales de una captura externa. El consumidor toma el timestamp más reciente del buzón y contabiliza como coalescidas las liberaciones anteriores de ese grupo. La identidad en una instantánea coherente es `releases = completed + coalesced + pending + in_flight`. `total_misses = coalesced + late_jobs`; un trabajo atendido es tardío si su respuesta supera 100 ms. Un token residual sin liberaciones pendientes no es un trabajo. Si al cerrar una captura siguen existiendo pendientes o un trabajo abierto, identificarlos por separado; no calificarlos como completados ni declarar cero incumplimientos con evidencia incompleta.

El callback toma la liberación del reloj de hardware de Zephyr con `k_cycle_get_64()`. En la revisión fijada, `k_uptime_ticks()` dentro de un timeout representaría el instante **programado**, no el de ejecución. El perfil de diagnóstico reporta máximos en ciclos del temporizador para despacho, duración de trabajo, respuesta y envolvente de `reading_get()`. En el build de ESP32-C6, SYSTIMER opera a **16 MHz**: 1 ciclo nominal equivale a 62,5 ns y 100 ms equivalen a 1 600 000 ciclos. Esa escala no demuestra precisión de medida ni equivale a ciclos de CPU. El controlador de Zephyr extiende la lectura del contador nativo de 52 a 64 bits; el costo de cada lectura queda pendiente de medición.

`max_sample_ms` compara `reading.at_ms` con uptime tomado en contexto de hilo justo después de la evaluación que confirmó el cambio lógico. Conserva unidades de milisegundos, no mezcla las épocas de ambos relojes y no representa el flanco físico. Las muestras no se guardan en un buffer; medianas y percentiles quedan pendientes de una captura apropiada. El jitter respecto de una grilla ideal requiere observar las liberaciones individuales; los máximos del shell no lo demuestran.

### Revisión del protocolo, antes de medir en S

- El callback lee SYSTIMER antes de tomar el spinlock de la alarma, registra un timestamp y una liberación y entrega el semáforo fuera del lock. No adquiere el mutex de la lectura, no hace GPIO ni imprime. El hilo reclama los pendientes bajo el mismo lock y ejecuta evaluación y GPIO fuera de él. Un token residual con el buzón vacío no crea trabajo. Si llegan tres liberaciones antes del reclamo, se evalúa la más reciente y se cuentan dos omitidas.
- La resta en ciclos es sin signo: una transición del contador extendido a cero no cambia el intervalo módulo 2⁶⁴, siempre que el intervalo sea menor que una vuelta completa. A 16 MHz esa vuelta supera 36 000 años; el contador físico de 52 bits sí se extiende en el driver. Los contadores de eventos también son de 64 bits; en mediciones normales el riesgo práctico para la comparación es reiniciar el nodo entre snapshots. No mezclar arranques.
- A 16 MHz, un trabajo atendido es tardío si `f − r > 1 600 000` ciclos. La igualdad no es una tardanza. Se cuenta cada liberación omitida como un incumplimiento separado. El conteo mide callbacks efectivamente observados; por sí solo no demuestra que haya existido un callback por cada período de la grilla ideal. Comparar también contra la duración real y, si hace falta, capturar la secuencia por trabajo.
- Los máximos se acumulan desde el arranque y no se pueden restar para obtener un máximo de ventana. El resultado no prueba WCET, jitter físico, costo de la instrumentación ni cumplimiento de los plazos.

| Tarea | T / D | Prioridad | C, B y R |
|---|---|---|---|
| Evaluación local | 100 ms / 100 ms | preventiva 8; pila inicial 2048 B | C y R pendientes; B depende, entre otros, de `reading_get()` con `K_FOREVER`. |
| Muestreador MAX6675 | adquisición + espera de 2 s / no especificado | preventiva 7; pila 2048 B | Sin cotas verificadas; mide SPI fuera del mutex y publica la instantánea bajo el mutex. |
| OpenThread | activaciones por eventos / no especificado | preventiva 8 en el baseline | Empata con la alarma; considerar radio e ISR para análisis de interferencia. |
| Cola de trabajo de sistema | activaciones por eventos / no especificado | cooperativa −1 en el baseline | Puede retrasar al consumidor; sin cota verificada. |

La revisión de Labs 2–6 se usó para separar período y jitter (Lab 2), precedencia de hilos (Lab 3), sincronización y medición de pila (Lab 4), evidencia de GPIO frente a tracing (Lab 5) y condiciones para RTA de prioridades fijas (Lab 6). Con tareas de eventos sin cotas y muestreo no estrictamente periódico, no se puede afirmar planificabilidad formal a partir de esta tabla.
