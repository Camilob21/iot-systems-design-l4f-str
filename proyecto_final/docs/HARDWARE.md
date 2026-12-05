# Hardware · Inventario y montaje

**Montaje verificado el 4 de diciembre de 2026, America/Bogota.** El Mac enumeró BR en un puerto directo y RCP, C y S en el hub. En ese montaje se verificaron Spinel, la malla Thread y la telemetría de S y C.

## Placas y puertos

| Rol | Unidad ensayada | Board Zephyr | Conexión en la prueba |
|---|---|---|---|
| S | ESP32-C6 v0.2, flash 16 MB. MAX6675 con termopar K y LED demostrativo. | `esp32c6_devkitc/esp32c6/hpcore` | USB al hub, consola a 115200. |
| C | ESP32-C6 v0.1 de reemplazo, flash 8 MB y puente CP2102N. Cliente CLI y servidor de salud. | `esp32c6_devkitc/esp32c6/hpcore` | USB al hub, UART0 a 115200. |
| BR | ESP32-S3 DevKitC, flash 16 MB y PSRAM de 8 MB. | `esp32s3_devkitc/esp32s3/procpu` | USB directo al Mac, consola a 115200. |
| RCP | ESP32-C6 v0.2, flash 16 MB. | `esp32c6_devkitc/esp32c6/hpcore` | USB al hub para alimentación, UART1 Spinel al BR. |

El inventario `config/ports.local.yaml` pertenece al Mac de la prueba. Confirma sus puertos al volver a conectar las placas, ya que el nombre del puerto de C cambió al moverlo de conector en el hub. Para comprobar el RCP, usa `ot rcp version` en la consola del BR. [Inventario histórico del equipo](../../ddr/labs5-8_equipo/DDR.md)

## MAX6675 de S

Pinout aportado por Nicolás mediante el diagrama y aplicado al overlay del nodo S.

| Borne del módulo | Conexión en ESP32-C6 | Función |
|---|---|---|
| VCC | 3V3 | Alimentación |
| GND | GND | Masa común |
| SCK | GPIO19 | Reloj SPI |
| CS | GPIO20 | Selección del módulo |
| SO | GPIO21 | Salida serial hacia MISO de S |
| `+` y `−` | Termopar tipo K, con su polaridad correspondiente | Entrada de medición |

La base del board usa `spi2` con SCK GPIO6, MISO GPIO2 y CS GPIO10 de fábrica. El overlay del build de S aplica el pinout del diagrama. En la revisión fijada existen los símbolos `SPIM2_SCLK_GPIO19`, `SPIM2_MISO_GPIO21` y `SPIM2_CSEL_GPIO20`, además de soporte de `cs-gpios`. El árbol generado del build habilita MAX6675, SPI2 y CS activo bajo en GPIO20. Tras una serie inicial de 0,0 °C, la repetición por Thread dio 10/10 lecturas de 23,75–24,25 °C y `sensor=ok`, `read_fail=0`. La telemetría real también mostró la subida térmica y su recuperación. Queda documentar el estímulo aplicado en una prueba controlada. El overlay histórico del DHT22 también usa GPIO19 y el alias `temp-sensor`. Para S, seleccionar exclusivamente el overlay del sensor que se esté ensayando. El overlay de LED de referencia usa GPIO8. Verificar el LED real de la variante elegida. [Procedencia del driver](PROVENANCE.md#fuente-utilizable-del-max6675)

Las pruebas físicas de Nivel 1 deben registrar una lectura válida que responda a un cambio térmico seguro y el comportamiento con termopar abierto. Conservar separado cualquier perfil simulado.

## BR y RCP · Montaje del Lab 5

| Rol | Aplicación | Board Zephyr | Directorio de build |
|---|---|---|---|
| BR · ESP32-S3 | `firmware/border_router` | `esp32s3_devkitc/esp32s3/procpu` | `build/br` |
| RCP · ESP32-C6 | `firmware/rcp` | `esp32c6_devkitc/esp32c6/hpcore` | `build/rcp` |

Ambos perfiles seleccionan Thread 1.4 y usan UART1 a 460800 baudios con Spinel HDLC. El overlay de la S3 declara 8 MB de PSRAM y su configuración de board habilita el modo octal, con un heap de 512 KiB y reubicación del BSS de OpenThread y su CLI. La consola del BR corresponde a UART0 a 115200 baudios. El RCP se verifica desde el BR.

| Pin BR ESP32-S3 | Pin RCP ESP32-C6 | Señal |
|---|---|---|
| GPIO5 (TX) | GPIO4 (RX) | BR → RCP |
| GPIO4 (RX) | GPIO5 (TX) | RCP → BR |
| GND | GND | Masa común |

1. Con ambas placas apagadas, cruzar TX y RX según la tabla y conectar GND. Conectar únicamente esos tres hilos entre placas.
2. Alimentar el RCP por su USB. Después, alimentar el BR por su propio USB.
3. En el arranque, comprobar la PSRAM en el registro de arranque del BR y el enlace Spinel desde su consola con `ot rcp version`. Luego iniciar Thread manualmente. Si se conserva la malla, restaurar el dataset privado del equipo cuando corresponda, ya que el perfil base del BR guarda los ajustes de Thread en RAM.

`autostart.conf` se conserva como configuración optativa del Lab 8. El perfil `br` arranca Thread manualmente. La unidad RCP ensayada tiene 16 MB de flash y usa `rcp-flash-16mb.overlay`. C usa el board base de 8 MB. [Builds verificados](BUILD_PENDIENTE.md)

Mac y BR compartieron un hotspot de 2,4 GHz con WPA2-PSK y el Mac aprendió automáticamente la ruta IPv6 OMR. Repite la comprobación si cambias de hotspot o router.

La plantilla mantiene `model`, `console_type`, `flash_port` y `console_port` en `null` para S, C, BR y RCP. Identificar cada placa y asociar sus conectores a los puertos antes de rellenarla. [Plantilla de inventario](../config/ports.example.yaml)

## Red y comprobaciones pendientes

La integración confirmó un `Partition ID` común a BR, C y S, ping C→S 3/3 y acceso CoAP desde el Mac a las OMR de ambos nodos. Tras un reinicio, comprueba de nuevo la partición y actualiza las OMR locales si cambian. Queda confirmar el LED físico mediante PUT desde C, la respuesta a un estímulo térmico controlado y el comportamiento con termopar abierto. [Pruebas](PRUEBAS.md)
