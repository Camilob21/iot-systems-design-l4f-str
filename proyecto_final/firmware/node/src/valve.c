/* LED CoAP resource adapted from L4F lab4_5_sensors /act/valve. */
#include <errno.h>
#include <zephyr/net/coap_service.h>
#include <zcbor_decode.h>

#include "app.h"

static bool valve_open;

static int decode_command(const struct coap_packet *req, bool *open)
{
    uint16_t len;
    const uint8_t *payload = coap_packet_get_payload(req, &len);
    int format = coap_get_option_int(req, COAP_OPTION_CONTENT_FORMAT);

    if (payload == NULL || len == 0) {
        return -EINVAL;
    }
    if (format == COAP_CONTENT_FORMAT_APP_CBOR) {
        ZCBOR_STATE_D(zs, 1, payload, len, 1, 0);
        uint32_t value;

        if (!zcbor_map_start_decode(zs) || !zcbor_tstr_expect_lit(zs, "v") ||
            !zcbor_uint32_decode(zs, &value) || !zcbor_map_end_decode(zs) ||
            !zcbor_payload_at_end(zs) || value > 1) {
            return -EINVAL;
        }
        *open = value != 0;
        return 0;
    }
    if ((format < 0 || format == COAP_CONTENT_FORMAT_TEXT_PLAIN) &&
        len == 1 && (payload[0] == '0' || payload[0] == '1')) {
        *open = payload[0] == '1';
        return 0;
    }
    return -EINVAL;
}

static int reply_state(struct coap_resource *resource, const struct coap_packet *req,
                       struct net_sockaddr *addr, net_socklen_t len, uint8_t code)
{
    /* Definite-length CBOR map {"v": 0|1}. */
    const uint8_t payload[] = { 0xa1, 0x61, 'v', valve_open };
    uint8_t data[CONFIG_COAP_SERVER_MESSAGE_SIZE];
    struct coap_packet reply;
    int rc = response_init(&reply, data, sizeof(data), req, code);

    if (rc == 0 && (code == COAP_RESPONSE_CODE_CONTENT || code == COAP_RESPONSE_CODE_CHANGED)) {
        rc = reply_payload(&reply, -1, COAP_CONTENT_FORMAT_APP_CBOR, 0,
                           payload, sizeof(payload));
    }
    return rc < 0 ? rc : coap_resource_send(resource, &reply, addr, len, NULL);
}

static int valve_get(struct coap_resource *resource, struct coap_packet *req,
                     struct net_sockaddr *addr, net_socklen_t len)
{
    return reply_state(resource, req, addr, len, COAP_RESPONSE_CODE_CONTENT);
}

static int valve_put(struct coap_resource *resource, struct coap_packet *req,
                     struct net_sockaddr *addr, net_socklen_t len)
{
    bool open;

    if (decode_command(req, &open) < 0) {
        return reply_state(resource, req, addr, len, COAP_RESPONSE_CODE_BAD_REQUEST);
    }
    if (led_set(open) < 0) {
        return reply_state(resource, req, addr, len, COAP_RESPONSE_CODE_SERVICE_UNAVAILABLE);
    }
    valve_open = open;
    return reply_state(resource, req, addr, len, COAP_RESPONSE_CODE_CHANGED);
}

static const char *const valve_path[] = { "act", "valve", NULL };
COAP_RESOURCE_DEFINE(valve, soilsense, {
    .get = valve_get,
    .put = valve_put,
    .path = valve_path,
});
