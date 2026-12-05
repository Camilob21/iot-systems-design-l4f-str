/* Based on the L4F lab4_5_sensors /env/temp resource. */
#include <errno.h>
#include <math.h>
#include <zephyr/kernel.h>
#include <zephyr/net/coap_service.h>
#include <zephyr/sys/util.h>
#include <zcbor_encode.h>

#include "app.h"

#define TEMPERATURE_HEARTBEAT_MS 30000
#define TEMPERATURE_THRESHOLD_C 0.5f
#define RETRY_SECONDS 5

static const uint8_t unavailable[] = "no fresh reading";

#if defined(CONFIG_L4F_OBSERVE)
static struct observe_group temperature_observers;
#endif

static unsigned int max_age(const struct reading *reading)
{
    int64_t age_ms = k_uptime_get() - reading->at_ms;

    return (unsigned int)MAX(SENSOR_MAX_AGE_MS - age_ms, 0) / MSEC_PER_SEC;
}

static size_t encode_reading(const struct reading *reading, uint8_t *buffer, size_t size)
{
    ZCBOR_STATE_E(zs, 1, buffer, size, 1);

    if (!zcbor_map_start_encode(zs, 2) ||
        !zcbor_tstr_put_lit(zs, "t") || !zcbor_float32_put(zs, reading->t) ||
        !zcbor_tstr_put_lit(zs, "seq") || !zcbor_uint32_put(zs, reading->seq) ||
        !zcbor_map_end_encode(zs, 2)) {
        return 0;
    }
    return zs->payload - buffer;
}

static int env_get(struct coap_resource *resource, struct coap_packet *req,
                   struct net_sockaddr *addr, net_socklen_t len)
{
    const struct reading reading = reading_get();
    uint8_t buffer[CONFIG_COAP_SERVER_MESSAGE_SIZE];
    uint8_t cbor[24];
    struct coap_packet reply;
    int observe = -1;
    uint8_t code = reading.valid ? COAP_RESPONSE_CODE_CONTENT
                                 : COAP_RESPONSE_CODE_SERVICE_UNAVAILABLE;
    int rc = response_init(&reply, buffer, sizeof(buffer), req, code);

#if defined(CONFIG_L4F_OBSERVE)
    if (rc == 0) {
        observe = observe_request(&temperature_observers, req, addr, len, reading.valid);
    }
#endif
    if (rc == 0 && reading.valid) {
        size_t size = encode_reading(&reading, cbor, sizeof(cbor));

        rc = size == 0 ? -ENOMEM : reply_payload(&reply, observe, COAP_CONTENT_FORMAT_APP_CBOR,
                                                max_age(&reading), cbor, size);
    } else if (rc == 0) {
        rc = reply_payload(&reply, -1, COAP_CONTENT_FORMAT_TEXT_PLAIN, RETRY_SECONDS,
                           unavailable, sizeof(unavailable) - 1);
    }
    return rc < 0 ? rc : coap_resource_send(resource, &reply, addr, len, NULL);
}

static const char *const env_path[] = { "env", "temp", NULL };
COAP_RESOURCE_DEFINE(env_temp, soilsense, {
    .get = env_get,
    .path = env_path,
});

#if defined(CONFIG_L4F_OBSERVE)
static void env_policy(struct k_work *work)
{
    static bool was_valid;
    static float last_temperature;
    static int64_t last_report_ms;

    const struct reading reading = reading_get();
    int64_t now = k_uptime_get();

    if (!reading.valid && was_valid) {
        observe_publish(&temperature_observers, &env_temp, COAP_RESPONSE_CODE_SERVICE_UNAVAILABLE,
                        COAP_TYPE_CON, COAP_CONTENT_FORMAT_TEXT_PLAIN, RETRY_SECONDS,
                        unavailable, sizeof(unavailable) - 1);
    }
    if (reading.valid && !was_valid) {
        last_temperature = reading.t;
        last_report_ms = now;
    } else if (reading.valid) {
        bool heartbeat = now - last_report_ms >= TEMPERATURE_HEARTBEAT_MS;
        bool changed = fabsf(reading.t - last_temperature) > TEMPERATURE_THRESHOLD_C;

        if (heartbeat || changed) {
            uint8_t cbor[24];
            size_t size = encode_reading(&reading, cbor, sizeof(cbor));

            if (size > 0) {
                observe_publish(&temperature_observers, &env_temp, COAP_RESPONSE_CODE_CONTENT,
                                heartbeat ? COAP_TYPE_CON : COAP_TYPE_NON_CON,
                                COAP_CONTENT_FORMAT_APP_CBOR, max_age(&reading), cbor, size);
                last_temperature = reading.t;
                last_report_ms = now;
            }
        }
    }
    was_valid = reading.valid;
    k_work_schedule(k_work_delayable_from_work(work), K_SECONDS(1));
}

static K_WORK_DELAYABLE_DEFINE(env_work, env_policy);

static int env_init(void)
{
    k_work_schedule(&env_work, K_SECONDS(1));
    return 0;
}

SYS_INIT(env_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
#endif
