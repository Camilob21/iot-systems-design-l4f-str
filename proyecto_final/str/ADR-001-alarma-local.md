# ADR-001 — Alarma térmica local e independiente

**Estado al cierre:** GPIO10 y la alarma se validaron físicamente; el [informe final](INFORME_FINAL_STR.md) y el [RET](RET.md) recogen las mediciones y sus límites.

1. **Problema.** S debe señalizar temperatura alta aunque la red Thread, el BR o el host no estén disponibles. El LED remoto y la alarma de Telegram conservan su comportamiento.
2. **Diseño.** Perfil optativo de S, deshabilitado por defecto. `k_timer` de 100 ms → ISR registra una liberación → semáforo binario → hilo preventivo evalúa la instantánea más reciente. Una sección breve con spinlock protege liberación, consumo y contadores. Prioridad inicial 8, igual a OpenThread y por debajo del muestreador (7); pila inicial 2048 B, pendiente de medición.
3. **Lecturas y salida.** Consumir solo `reading_get()`. Una lectura nueva sana y finita enciende a ≥35 °C, apaga a ≤28 °C y conserva el estado en la banda. Inicio apagado; un fallo no equivale a recuperación ni cambia la última salida válida. LED externo dedicado en GPIO10, sin `led_set()`; asignación comprobada en DTS y en la placa S.
4. **Alternativas descartadas para esta propuesta.** Una espera de 100 ms después de cada evaluación sumaría el tiempo de trabajo al período. Leer SPI desde el hilo nuevo duplicaría adquisiciones; actuar desde la ISR o atar la decisión a CoAP o al host contradiría el aislamiento.
5. **Límites.** El mutex de lectura permite espera indefinida; no se presume WCET ni garantía de tiempo real duro. En fallo GPIO conservar el último nivel confirmado y revalidarlo con la siguiente muestra sana nueva. Ver medición, identidad de contadores y pendientes en [RET](RET.md).
