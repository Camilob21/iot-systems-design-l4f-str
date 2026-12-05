/* Health derived from the course Lab 7 resource. */
#include <errno.h>
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/net/coap_service.h>
#include <zephyr/shell/shell.h>
#include <zcbor_encode.h>
#include <openthread.h>
#include <openthread/thread.h>

#include "app.h"

#define NO_LINK_DBM (-127)
#define SIMULATED_BATTERY_MV 3300

struct thread_health {
    otDeviceRole role;
    int8_t rssi;
};

#if defined(CONFIG_L4F_OBSERVE)
static struct observe_group health_observers;
#endif

static struct thread_health thread_snapshot(void)
{
    struct thread_health result = {
        .role = OT_DEVICE_ROLE_DISABLED,
        .rssi = NO_LINK_DBM,
    };
    otInstance *ot = openthread_get_default_instance();

    if (ot == NULL) {
        return result;
    }
    openthread_mutex_lock();
    result.role = otThreadGetDeviceRole(ot);
    if (result.role == OT_DEVICE_ROLE_CHILD) {
        int8_t parent_rssi;

        if (otThreadGetParentAverageRssi(ot, &parent_rssi) == OT_ERROR_NONE) {
            result.rssi = parent_rssi;
        }
    } else if (result.role == OT_DEVICE_ROLE_ROUTER || result.role == OT_DEVICE_ROLE_LEADER) {
        otNeighborInfoIterator iterator = OT_NEIGHBOR_INFO_ITERATOR_INIT;
        otNeighborInfo neighbor;

        while (otThreadGetNextNeighborInfo(ot, &iterator, &neighbor) == OT_ERROR_NONE) {
            if (!neighbor.mIsChild && neighbor.mAverageRssi > result.rssi) {
                result.rssi = neighbor.mAverageRssi;
            }
        }
    }
    openthread_mutex_unlock();
    return result;
}

static size_t encode_health(uint8_t *buffer, size_t size)
{
    struct thread_health health = thread_snapshot();
    const char *role = otThreadDeviceRoleToString(health.role);
    const char *sensor = "not_present";
    const size_t count = IS_ENABLED(CONFIG_L4F_NODE_SERVER) ? 9 : 8;

#if defined(CONFIG_L4F_NODE_SERVER)
    const struct reading reading = reading_get();

    sensor = reading_status_name(reading.status);
#endif

    ZCBOR_STATE_E(zs, 1, buffer, size, 1);

    if (!zcbor_map_start_encode(zs, count) ||
        !zcbor_tstr_put_lit(zs, "batt") || !zcbor_uint32_put(zs, SIMULATED_BATTERY_MV) ||
        !zcbor_tstr_put_lit(zs, "batt_sim") || !zcbor_uint32_put(zs, 1) ||
        !zcbor_tstr_put_lit(zs, "rssi") || !zcbor_int32_put(zs, health.rssi) ||
        !zcbor_tstr_put_lit(zs, "rssi_valid") || !zcbor_uint32_put(zs, health.rssi != NO_LINK_DBM) ||
        !zcbor_tstr_put_lit(zs, "up") || !zcbor_uint32_put(zs, k_uptime_get() / MSEC_PER_SEC) ||
        !zcbor_tstr_put_lit(zs, "role") || !zcbor_tstr_encode_ptr(zs, role, strlen(role)) ||
        !zcbor_tstr_put_lit(zs, "sensor") || !zcbor_tstr_encode_ptr(zs, sensor, strlen(sensor)) ||
        !zcbor_tstr_put_lit(zs, "ver") || !zcbor_tstr_put_lit(zs, L4F_VERSION)) {
        return 0;
    }
#if defined(CONFIG_L4F_NODE_SERVER)
    if (!zcbor_tstr_put_lit(zs, "read_fail") || !zcbor_uint32_put(zs, reading.failures)) {
        return 0;
    }
#endif
    if (!zcbor_map_end_encode(zs, count)) {
        return 0;
    }
    return zs->payload - buffer;
}

static int health_get(struct coap_resource *resource, struct coap_packet *req,
                      struct net_sockaddr *addr, net_socklen_t len)
{
    uint8_t buffer[CONFIG_COAP_SERVER_MESSAGE_SIZE];
    uint8_t cbor[128];
    size_t size = encode_health(cbor, sizeof(cbor));
    struct coap_packet reply;
    int observe = -1;
    int rc;

    if (size == 0) {
        return -ENOMEM;
    }
    rc = response_init(&reply, buffer, sizeof(buffer), req, COAP_RESPONSE_CODE_CONTENT);
#if defined(CONFIG_L4F_OBSERVE)
    if (rc == 0) {
        observe = observe_request(&health_observers, req, addr, len, true);
    }
#endif
    if (rc == 0) {
        rc = reply_payload(&reply, observe, COAP_CONTENT_FORMAT_APP_CBOR,
                           CONFIG_L4F_HEALTH_PERIOD_S, cbor, size);
    }
    return rc < 0 ? rc : coap_resource_send(resource, &reply, addr, len, NULL);
}

static const char *const health_path[] = { "sys", "health", NULL };
COAP_RESOURCE_DEFINE(health, soilsense, {
    .get = health_get,
    .path = health_path,
});

#if defined(CONFIG_L4F_OBSERVE)
static void health_report(struct k_work *work)
{
    uint8_t cbor[128];
    size_t size = encode_health(cbor, sizeof(cbor));

    if (size > 0) {
        observe_publish(&health_observers, &health, COAP_RESPONSE_CODE_CONTENT, COAP_TYPE_CON,
                        COAP_CONTENT_FORMAT_APP_CBOR, CONFIG_L4F_HEALTH_PERIOD_S, cbor, size);
    }
    k_work_schedule(k_work_delayable_from_work(work), K_SECONDS(CONFIG_L4F_HEALTH_PERIOD_S));
}

static K_WORK_DELAYABLE_DEFINE(health_work, health_report);

static int health_init(void)
{
    k_work_schedule(&health_work, K_SECONDS(CONFIG_L4F_HEALTH_PERIOD_S));
    return 0;
}

SYS_INIT(health_init, APPLICATION, CONFIG_APPLICATION_INIT_PRIORITY);
#endif

static int cmd_health(const struct shell *shell, size_t argc, char **argv)
{
    struct thread_health health = thread_snapshot();

    ARG_UNUSED(argc);
    ARG_UNUSED(argv);
    shell_print(shell, "role: %s", otThreadDeviceRoleToString(health.role));
    if (health.rssi == NO_LINK_DBM) {
        shell_print(shell, "rssi: unavailable");
    } else {
        shell_print(shell, "rssi: %d dBm", health.rssi);
    }
    shell_print(shell, "batt: %d mV (simulated)", SIMULATED_BATTERY_MV);
    shell_print(shell, "uptime: %lld s", k_uptime_get() / MSEC_PER_SEC);
#if defined(CONFIG_L4F_NODE_SERVER)
    const struct reading reading = reading_get();

    shell_print(shell, "sensor: %s", reading_status_name(reading.status));
    shell_print(shell, "read_fail: %u", reading.failures);
#endif
    return 0;
}

SHELL_CMD_REGISTER(health, NULL, "Show node health", cmd_health);
