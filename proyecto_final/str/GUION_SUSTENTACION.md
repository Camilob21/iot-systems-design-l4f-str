# Demostración STR: alarma local y convivencia con SoilSense

El LED externo de GPIO10 avisa por temperatura sin depender de CoAP. El LED original de GPIO8 sigue bajo control CoAP. Mostrar ambos resultados y separar los trabajos tardíos de las liberaciones sin atender.

## Secuencia de 3 minutos

| Paso | Mostrar | Qué acredita |
|---|---|---|
| 1. Montaje | S con MAX6675 intacto y LED externo en GPIO10 con 330 Ω. Distinguir LED original y LED STR. | Integración sin cambiar la ruta del sensor ni el actuador original. |
| 2. Umbrales | Mostrar [el ciclo validado](RET.md#ciclo-térmico-con-thread-activo--2026-12-09): apagado inicial, transición junto a 35,0 °C, retención durante el enfriamiento y apagado antes del GET de 28,0 °C. | Histéresis visual. El corte exacto de apagado se verifica en el arnés; el GET no identifica la muestra exacta procesada por el hilo. |
| 3. Independencia | Mostrar [el ciclo sin Thread](RET.md#ciclo-térmico-sin-thread--2026-12-09): `ot state = disabled` al inicio y en ambas transiciones; el usuario vio encendido, retención y apagado. | La alarma local no requiere Thread ni el host. No repetir el estímulo para este cierre. |
| 4. Convivencia | Mostrar `GET 0 → PUT 1 → GET 1 → PUT 0 → GET 0` de `/act/valve`; GPIO10 no cambió. Tras reactivar la malla, C leyó 25,25 °C de S. Mostrar Grafana con `source=real` solo si se dispone de una muestra nueva. | Actuador CoAP intacto y conectividad recuperada. Los datos históricos no acreditan el recorrido del candidato hasta el dashboard. |

## Cifras para la sustentación

- **100 ms** de período nominal. Con Thread: **2 911/2 911** evaluadas en 291,053 s; sin Thread: **3 030/3 030** en 303,067 s. En ambas ventanas: cero trabajos tardíos y cero coalescencias nuevas.
- Respuesta máxima acumulada: **69,497 ms** con Thread y **131,313 µs** sin Thread. Publicación de muestra→retorno de GPIO: **89 ms** y **99 ms**, respectivamente. Estas mediciones excluyen la adquisición y no representan el flanco físico. Son arranques distintos, no una medición aislada del costo de Thread.
- **Cuatro incumplimientos de servicio** en el intervalo inicial: cuatro liberaciones registradas sin evaluación propia. También hubo **tres** antes de la ventana del primer intento térmico interrumpido y **cinco** antes de la ventana del ciclo válido con Thread, en arranques distintos. No son trabajos ejecutados fuera del deadline, ni se conocen los grupos exactos.
- El perfil no conserva las marcas de cada liberación; no permite estimar jitter, percentiles, WCET ni costo dinámico del diagnóstico. No declarar tiempo real duro ni un objetivo de cero pérdidas global.

## Evidencia mínima que conviene mostrar

1. Tabla ya depurada del [RET](RET.md) y confirmación visual en [PROGRESO](PROGRESO.md). No mostrar registros privados de recuperación ni el dataset.
2. En el ensayo sin Thread: rol `disabled`, contadores antes/después y las dos transiciones, más la confirmación visual. Después, rol operativo y ping a un vecino.
3. Para el dashboard original: **SoilSense · Flota**, fuente **real**, fecha/hora reciente del panel de S y estado en línea; cotejar con la temperatura reciente de CoAP y la [ruta de integración del host](../docs/RUNBOOK.md#camino-real-y-telegram). Si la cadena no está disponible, mostrar CoAP y declarar Grafana pendiente para este candidato. No presentar datos históricos ni simulados como evidencia nueva.

## Referencia para el montaje IoT posterior

1. Mantener S y C alimentadas. Con el par BR/RCP apagado, conservar o verificar TX/RX cruzados y GND según el [montaje](../docs/HARDWARE.md#br-y-rcp--montaje-del-lab-5); no unir las líneas de alimentación. Alimentar primero el RCP, luego el BR por USB de datos. Identificar solo la consola del BR.
2. Confirmar `ot rcp version` en BR. Verificar su configuración existente, la misma partición que S/C, la red Wi-Fi del host y la ruta IPv6 OMR. Si falta el dataset volátil de BR, detenerse y recuperar únicamente el respaldo privado autorizado del BR; no incorporar de nuevo ni modificar S/C.
3. Recuperar el stack original en su host y seguir el [runbook de Grafana](../docs/RUNBOOK.md#retomar-la-integración). Antes de mostrar el dashboard, constatar una consulta CoAP por OMR y una muestra nueva con `source=real`. No habilitar servicios nuevos ni publicar credenciales.
