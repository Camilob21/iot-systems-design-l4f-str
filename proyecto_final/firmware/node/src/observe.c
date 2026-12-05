/* Application-owned snapshot avoids sharing the server's observer list across threads. */
#include <string.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/net/coap_service.h>

#include "app.h"

LOG_MODULE_REGISTER(l4f_observe, LOG_LEVEL_INF);

#define OBSERVE_MASK 0xffffffU
#define OBSERVE_LEASE_MS 300000

K_MUTEX_DEFINE(observe_lock);

static bool same_observer(const struct observation *entry, const struct net_sockaddr *addr,
                          const uint8_t *token, uint8_t token_len)
{
    const struct net_sockaddr_in6 *existing = net_sin6(net_sad(&entry->addr));
    const struct net_sockaddr_in6 *current = net_sin6(addr);

    return net_sockaddr_cmp(net_sad(&entry->addr), addr) &&
           existing->sin6_scope_id == current->sin6_scope_id &&
           entry->token_len == token_len && memcmp(entry->token, token, token_len) == 0;
}

int observe_request(struct observe_group *group, const struct coap_packet *req,
                    const struct net_sockaddr *addr, net_socklen_t len, bool available)
{
    const int option = coap_get_option_int(req, COAP_OPTION_OBSERVE);
    uint8_t token[COAP_TOKEN_MAX_LEN];
    uint8_t token_len;
    struct observation *candidate = NULL;
    const int64_t now = k_uptime_get();
    int sequence = -1;

    if ((option != 0 && option != 1) || addr->sa_family != NET_AF_INET6 ||
        len != sizeof(struct net_sockaddr_in6)) {
        return -1;
    }
    token_len = coap_header_get_token(req, token);
    k_mutex_lock(&observe_lock, K_FOREVER);
    for (size_t i = 0; i < ARRAY_SIZE(group->entries); ++i) {
        struct observation *entry = &group->entries[i];

        if (entry->expires_ms <= now) {
            if (candidate == NULL) {
                candidate = entry;
            }
        } else if (same_observer(entry, addr, token, token_len)) {
            candidate = entry;
            break;
        }
    }
    if (candidate != NULL) {
        if (option == 0 && available) {
            memcpy(&candidate->addr, addr, len);
            candidate->len = len;
            memcpy(candidate->token, token, token_len);
            candidate->token_len = token_len;
            candidate->expires_ms = now + OBSERVE_LEASE_MS;
            sequence = (int)group->sequence;
        } else if (candidate->expires_ms > now) {
            candidate->expires_ms = 0;
        }
    }
    k_mutex_unlock(&observe_lock);
    return sequence;
}

void observe_publish(struct observe_group *group, struct coap_resource *resource,
                     uint8_t code, uint8_t type, unsigned int format, int max_age,
                     const uint8_t *payload, size_t size)
{
    struct observation active[CONFIG_COAP_SERVICE_OBSERVERS];
    size_t count = 0;
    const int64_t now = k_uptime_get();
    const bool terminal = code != COAP_RESPONSE_CODE_CONTENT;
    int sequence;

    k_mutex_lock(&observe_lock, K_FOREVER);
    group->sequence = (group->sequence + 1U) & OBSERVE_MASK;
    sequence = terminal ? -1 : (int)group->sequence;
    for (size_t i = 0; i < ARRAY_SIZE(group->entries); ++i) {
        struct observation *entry = &group->entries[i];

        if (entry->expires_ms > now) {
            active[count++] = *entry;
            if (terminal) {
                entry->expires_ms = 0;
            }
        }
    }
    k_mutex_unlock(&observe_lock);

    for (size_t i = 0; i < count; ++i) {
        uint8_t buffer[CONFIG_COAP_SERVER_MESSAGE_SIZE];
        struct coap_packet packet;
        const struct observation *entry = &active[i];
        int rc = coap_packet_init(&packet, buffer, sizeof(buffer), COAP_VERSION_1,
                                  type, entry->token_len, entry->token, code, coap_next_id());

        if (rc == 0) {
            rc = reply_payload(&packet, sequence, format, max_age, payload, size);
        }
        if (rc == 0) {
            rc = coap_resource_send(resource, &packet, net_sad(&entry->addr), entry->len,
                                    NULL);
        }
        if (rc < 0) {
            LOG_WRN("Observe notification failed (%d)", rc);
        }
    }
}
