/* CoAP service and response setup adapted from L4F lab4_5_sensors. */
#include <errno.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/net/coap_service.h>
#include <zephyr/sys/util.h>

#include "app.h"

#if defined(CONFIG_L4F_NODE_SERVER)
#include <zephyr/drivers/led_strip.h>
#endif

LOG_MODULE_REGISTER(l4f_node, LOG_LEVEL_INF);

BUILD_ASSERT(!IS_ENABLED(CONFIG_L4F_NODE_CLIENT) ||
             CONFIG_L4F_HEALTH_PORT < SENSOR_COAP_PORT || CONFIG_L4F_HEALTH_PORT >= 5685,
             "C health needs a port separate from standard CoAP ports");

static uint16_t coap_port =
    IS_ENABLED(CONFIG_L4F_NODE_SERVER) ? SENSOR_COAP_PORT : CONFIG_L4F_HEALTH_PORT;

COAP_SERVICE_DEFINE(soilsense, NULL, &coap_port, COAP_SERVICE_AUTOSTART);

#if defined(CONFIG_L4F_NODE_SERVER)
BUILD_ASSERT(DT_NODE_HAS_STATUS_OKAY(DT_ALIAS(led_strip)), "S requires a led-strip alias");

static const struct device *const strip = DEVICE_DT_GET(DT_ALIAS(led_strip));

int led_set(bool on)
{
    struct led_rgb pixel = {
        .r = on ? 0x30 : 0,
        .g = on ? 0x30 : 0,
        .b = on ? 0x30 : 0,
    };

    if (!device_is_ready(strip)) {
        return -ENODEV;
    }
    return led_strip_update_rgb(strip, &pixel, 1);
}
#endif

int response_init(struct coap_packet *rsp, uint8_t *buf, size_t size,
                  const struct coap_packet *req, uint8_t code)
{
    uint8_t token[COAP_TOKEN_MAX_LEN];
    uint8_t token_len = coap_header_get_token(req, token);
    bool confirmable = coap_header_get_type(req) == COAP_TYPE_CON;

    return coap_packet_init(rsp, buf, size, COAP_VERSION_1,
                            confirmable ? COAP_TYPE_ACK : COAP_TYPE_NON_CON,
                            token_len, token, code,
                            confirmable ? coap_header_get_id(req) : coap_next_id());
}

int reply_payload(struct coap_packet *packet, int observe, unsigned int format,
                  int max_age, const uint8_t *payload, size_t size)
{
    int rc = 0;

    if (observe >= 0) {
        rc = coap_append_option_int(packet, COAP_OPTION_OBSERVE, observe);
    }
    if (rc == 0) {
        rc = coap_append_option_int(packet, COAP_OPTION_CONTENT_FORMAT, format);
    }
    if (rc == 0 && max_age >= 0) {
        rc = coap_append_option_int(packet, COAP_OPTION_MAX_AGE, max_age);
    }
    if (rc == 0) {
        rc = coap_packet_append_payload_marker(packet);
    }
    if (rc == 0) {
        rc = coap_packet_append_payload(packet, payload, size);
    }
    return rc;
}

int main(void)
{
#if defined(CONFIG_L4F_NODE_SERVER)
    if (led_set(false) < 0) {
        LOG_ERR("LED initialization failed");
    }
#endif
    LOG_INF("SoilSense %s, UDP %u",
            IS_ENABLED(CONFIG_L4F_NODE_SERVER) ? "S" : "C health", coap_port);
    return 0;
}
