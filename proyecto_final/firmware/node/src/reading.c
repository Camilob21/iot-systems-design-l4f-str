/* Sampling and freshness adapted from L4F lab4_5_sensors. */
#include <errno.h>
#include <math.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>

#include "app.h"

LOG_MODULE_REGISTER(l4f_reading, LOG_LEVEL_INF);

#define SAMPLE_PERIOD_S 2
#define MAX_CONSECUTIVE_FAILURES 3

K_MUTEX_DEFINE(reading_lock);
static struct reading latest = { .status = SENSOR_WARMING_UP };
static unsigned int consecutive_failures;

const char *reading_status_name(enum sensor_status status)
{
    static const char *const names[] = {
        [SENSOR_WARMING_UP] = "warming_up",
        [SENSOR_OK] = "ok",
        [SENSOR_OPEN_THERMOCOUPLE] = "open_thermocouple",
        [SENSOR_SPI_ERROR] = "spi_error",
        [SENSOR_STALE] = "stale",
        [SENSOR_NOT_CONFIGURED] = "not_configured",
    };

    return names[status];
}

struct reading reading_get(void)
{
    struct reading snapshot;

    k_mutex_lock(&reading_lock, K_FOREVER);
    snapshot = latest;
    k_mutex_unlock(&reading_lock);

    if (snapshot.valid && k_uptime_get() - snapshot.at_ms >= SENSOR_MAX_AGE_MS) {
        snapshot.valid = false;
        snapshot.status = SENSOR_STALE;
    }

    return snapshot;
}

static enum sensor_status failure_status(int error)
{
    switch (error) {
    case -ENOENT:
        return SENSOR_OPEN_THERMOCOUPLE;
    case -ENODEV:
        return SENSOR_NOT_CONFIGURED;
    default:
        return SENSOR_SPI_ERROR;
    }
}

static void read_sensor(void)
{
    float temperature;
    int rc = sensor_max6675_read(&temperature);
    enum sensor_status before, after;
    bool invalidated = false;

    if (rc == 0 && (!isfinite(temperature) || temperature < 0 || temperature > 1023.75f)) {
        rc = -ERANGE;
    }

    k_mutex_lock(&reading_lock, K_FOREVER);
    before = latest.status;
    if (rc == 0) {
        latest.t = temperature;
        latest.seq++;
        latest.at_ms = k_uptime_get();
        latest.valid = true;
        latest.status = SENSOR_OK;
        consecutive_failures = 0;
    } else {
        latest.status = failure_status(rc);
        if (latest.failures < UINT32_MAX) {
            latest.failures++;
        }
        if (consecutive_failures < MAX_CONSECUTIVE_FAILURES) {
            consecutive_failures++;
        }
        if (consecutive_failures >= MAX_CONSECUTIVE_FAILURES) {
            invalidated = latest.valid;
            latest.valid = false;
        }
    }
    after = latest.status;
    k_mutex_unlock(&reading_lock);

    if (after != before) {
        LOG_INF("MAX6675 state: %s, error %d", reading_status_name(after), rc);
    }
    if (invalidated) {
        LOG_WRN("MAX6675 reading invalidated");
    }
}

static void sample_thread(void *a, void *b, void *c)
{
    ARG_UNUSED(a);
    ARG_UNUSED(b);
    ARG_UNUSED(c);

    for (;;) {
        read_sensor();
        k_sleep(K_SECONDS(SAMPLE_PERIOD_S));
    }
}

K_THREAD_DEFINE(l4f_sample, 2048, sample_thread, NULL, NULL, NULL,
                K_PRIO_PREEMPT(7), 0, 250);
