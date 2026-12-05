#include <errno.h>
#include <zephyr/drivers/sensor.h>
#include <zephyr/sys/util.h>

#include "app.h"

#define THERMOCOUPLE DT_ALIAS(temp_sensor)

BUILD_ASSERT(DT_NODE_HAS_STATUS_OKAY(THERMOCOUPLE) &&
             DT_NODE_HAS_COMPAT(THERMOCOUPLE, maxim_max6675),
             "S requires the active MAX6675 overlay");

static const struct device *const converter = DEVICE_DT_GET(THERMOCOUPLE);

int sensor_max6675_read(float *temperature)
{
    struct sensor_value value;
    int rc;

    if (!device_is_ready(converter)) {
        return -ENODEV;
    }
    rc = sensor_sample_fetch(converter);
    if (rc == 0) {
        rc = sensor_channel_get(converter, SENSOR_CHAN_AMBIENT_TEMP, &value);
    }
    if (rc == 0) {
        *temperature = sensor_value_to_float(&value);
    }
    return rc;
}
