# Contratos CoAP, MQTT y estados

El Mac usa IPv6 OMR por Wi-Fi y BR. C usa el ML-EID de S desde la CLI OpenThread. La red de campo es Thread sobre IEEE 802.15.4. La autenticación de aplicación no forma parte de CoAP plano. La protección de enlace pertenece a Thread. El recurso `/act/valve` representa un **LED**.

## CoAP de los nodos

| Nodo | UDP | Recurso | Payload y resultado |
|---|---:|---|---|
| S | 5683 | GET `/env/temp` | `2.05`, CBOR `{"t": 24.25, "seq": 42}`. Con dato inválido o vencido, `5.03` y Max-Age de reintento. |
| S | 5683 | GET/PUT `/act/valve` | `{"v":0}` o `{"v":1}`. GET `2.05`, PUT `2.04`. PUT también acepta texto ASCII `0` o `1` para la CLI. Entrada inválida `4.00`. |
| S y C | 5683 y 5690 por defecto | GET `/sys/health` | `2.05`, CBOR de salud. Puerto de C configurable por perfil. |

Los mapas CBOR usan Content-Format 60. La muestra térmica se codifica en float32 para representar los pasos de 0,25 °C de todo el rango positivo del MAX6675. `seq` es uint32 por arranque, avanza con cada lectura válida y puede desbordar. Un nuevo GET sobre la misma muestra devuelve la misma secuencia. `bid` es opcional y este firmware usa una caída de `up` como indicador de reinicio. Un reinicio breve no observado puede pasar inadvertido.

| Campo de salud | Semántica |
|---|---|
| `batt`, `batt_sim` | Milivoltios simulados, con `batt_sim=1`. |
| `rssi`, `rssi_valid` | dBm del padre o mejor router vecino. Sin enlace válido `rssi=-127`, `rssi_valid=0`. |
| `up`, `role`, `ver` | Segundos desde arranque, rol Thread y versión del firmware. |
| `sensor` | S informa `warming_up`, `ok`, `open_thermocouple`, `spi_error`, `stale` o `not_configured`. C informa `not_present`. |
| `read_fail` | Contador de fallos de lectura de S. C omite este campo. |

S muestrea cada 2 s. La muestra se invalida al superar 30 s o con tres fallos consecutivos. Tras un fallo aislado, la lectura previa puede seguir fresca sin cambiar edad ni secuencia. GET responde con Max-Age restante en segundos completos.

## Poll y Observe

El bridge empieza en `poll` con GET de temperatura cada 5 s y salud cada 30 s. La detección de nodo desconectado usa 150 s sin salud válida. El umbral de frescura en host es 30 s en poll y 90 s en Observe. La alerta térmica requiere dos muestras distintas. El retardo de confirmación puede alcanzar unos 10 s en poll y unos 60 s con Observe según la cadencia de notificaciones.

Observe de firmware se habilita con `CONFIG_L4F_OBSERVE=y` en un build explícito. Temperatura notifica cambios superiores a 0,5 °C o un heartbeat cada 30 s. Salud notifica cada 60 s. Si la temperatura vence, finaliza la observación con `5.03`. El cliente Observe debe volver a registrarla. El bridge de esta sesión ofrece el modo poll. S y C limitan las observaciones a cuatro entradas por recurso. Cada entrada vence tras 300 s. En el modo opcional, el bridge debe renovar el registro antes del vencimiento, por ejemplo al llegar a 240 s. El envío periódico continúa mientras la observación esté registrada.

## Contrato MQTT

| Tópico | Dato |
|---|---|
| `soilsense/s/env` | `t`, `sample_seq`, `received_at`, `source`, `schema_version` y `boot_id` si existe. |
| `soilsense/{s,c}/health` | Campos de salud con metadatos de recepción y procedencia. |
| `soilsense/{s,c}/status` | Estado de nodo, estado del sensor y antigüedad. |
| `soilsense/{s,c}/events` | Transiciones cuando se habilite historial. |
| `soilsense/s/actuator` | Estado del LED confirmado por GET. Opcional. |

Un par (boot_id, sample_seq) repetido no refresca la edad ni cuenta como segunda muestra. Las muestras simuladas se etiquetan `source=simulated`. El timestamp de recepción en UTC identifica el ingreso al bridge. Los ejemplos de este documento son fixtures.


## Publicación y frescura en el host

Cada mensaje de nodo lleva `source`, `schema_version` y `received_at` UTC. Telegraf usa `received_at` como timestamp, guarda `source` como tag y obtiene `namespace` y `node` del tópico. El parser conserva los números como campos flotantes en InfluxDB. `soilsense-sim` usa la misma forma de mensaje con `source=simulated` y una selección de fuente independiente en Grafana. [Parser JSON de Telegraf](https://docs.influxdata.com/telegraf/v1/data_formats/input/json/)

`env` y `health` se publican con QoS 1 sin retención. `status` usa QoS 1 retenido con `node_state` (`unknown`, `online`, `offline`), `sensor` y, desde la primera respuesta de salud, `health_age_s` y `last_health_at`. S incluye `sensor_valid` (0/1). La edad de la muestra en el momento de la recepción se estima con el Max-Age y la ventana del firmware de 30 s cuando la respuesta incluye esa opción. El bot suma el tiempo transcurrido desde la recepción. Un 5.03 invalida la lectura vigente de S y la salud mantiene su propio tiempo.

El bridge emite un heartbeat en `soilsense/service/bridge` cada 5 s y configura el LWT en el mismo tópico. El bot considera el heartbeat vigente durante 20 s. Cuando falta, los estados vuelven a desconocido y se suspenden alertas nuevas sobre los nodos. El bot usa el tiempo de recepción original y descarta los estados retenidos para calcular transiciones. La memoria térmica se pierde al reiniciar el bot.
