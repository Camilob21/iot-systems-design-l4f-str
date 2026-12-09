#ifndef L4F_RT_ALARM_LOGIC_H
#define L4F_RT_ALARM_LOGIC_H

#include <stdbool.h>
#include <stdint.h>

enum rt_alarm_status {
    RT_ALARM_NO_DATA,
    RT_ALARM_HEALTHY,
    RT_ALARM_SENSOR_FAULT,
    RT_ALARM_GPIO_FAULT,
};

struct rt_alarm_state {
    enum rt_alarm_status status;
    uint32_t sequence;
    bool has_sequence;
    bool output_on;
    bool output_uncertain;
};

struct rt_alarm_sample {
    float temperature;
    uint32_t sequence;
    bool valid;
    bool healthy;
    bool warming_up;
};

/* Call after the GPIO is initialized inactive. Return true on a confirmed level change. */
bool rt_alarm_evaluate(struct rt_alarm_state *state, const struct rt_alarm_sample *sample,
                       int (*set_output)(bool on, void *context), void *context);

/* The producer and consumer must hold the same lock around these operations. */
struct rt_alarm_mailbox {
    uint64_t pending;
    uint64_t release_cycles;
};

struct rt_alarm_job {
    uint64_t coalesced;
    uint64_t release_cycles;
};

void rt_alarm_release(struct rt_alarm_mailbox *mailbox, uint64_t cycles);
bool rt_alarm_claim(struct rt_alarm_mailbox *mailbox, struct rt_alarm_job *job);
bool rt_alarm_late(uint64_t response_cycles, uint64_t deadline_cycles);

#endif
