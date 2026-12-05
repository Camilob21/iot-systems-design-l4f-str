#ifndef L4F_APP_H_
#define L4F_APP_H_

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#include <zephyr/net/coap.h>

#define SENSOR_COAP_PORT 5683
#define SENSOR_MAX_AGE_MS 30000
#define L4F_VERSION "0.1.0"

int response_init(struct coap_packet *rsp, uint8_t *buf, size_t size,
                  const struct coap_packet *req, uint8_t code);
int reply_payload(struct coap_packet *packet, int observe, unsigned int format,
                  int max_age, const uint8_t *payload, size_t size);

#if defined(CONFIG_L4F_NODE_SERVER)
enum sensor_status {
    SENSOR_WARMING_UP,
    SENSOR_OK,
    SENSOR_OPEN_THERMOCOUPLE,
    SENSOR_SPI_ERROR,
    SENSOR_STALE,
    SENSOR_NOT_CONFIGURED,
};

struct reading {
    bool valid;
    float t;
    int64_t at_ms;
    uint32_t seq;
    uint32_t failures;
    enum sensor_status status;
};

struct reading reading_get(void);
const char *reading_status_name(enum sensor_status status);
int sensor_max6675_read(float *temperature);
int led_set(bool on);
#endif

#if defined(CONFIG_L4F_OBSERVE)
struct observation {
    struct net_sockaddr_storage addr;
    net_socklen_t len;
    uint8_t token[COAP_TOKEN_MAX_LEN];
    uint8_t token_len;
    int64_t expires_ms;
};

struct observe_group {
    uint32_t sequence;
    struct observation entries[CONFIG_COAP_SERVICE_OBSERVERS];
};

int observe_request(struct observe_group *group, const struct coap_packet *req,
                    const struct net_sockaddr *addr, net_socklen_t len, bool available);
void observe_publish(struct observe_group *group, struct coap_resource *resource,
                     uint8_t code, uint8_t type, unsigned int format, int max_age,
                     const uint8_t *payload, size_t size);
#endif

#endif
