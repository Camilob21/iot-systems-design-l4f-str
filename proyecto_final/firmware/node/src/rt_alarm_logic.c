#include "rt_alarm_logic.h"

#include <math.h>

bool rt_alarm_evaluate(struct rt_alarm_state *state, const struct rt_alarm_sample *sample,
                       int (*set_output)(bool on, void *context), void *context)
{
    const float t = sample->temperature;
    bool desired = state->output_on;

    if (!sample->valid || !sample->healthy || !isfinite(t) || t < 0.0f || t > 1023.75f) {
        state->status = sample->warming_up && !state->has_sequence ? RT_ALARM_NO_DATA :
                                                                   RT_ALARM_SENSOR_FAULT;
        return false;
    }

    if (state->has_sequence && state->sequence == sample->sequence) {
        state->status = state->output_uncertain ? RT_ALARM_GPIO_FAULT : RT_ALARM_HEALTHY;
        return false;
    }

    state->has_sequence = true;
    state->sequence = sample->sequence;
    if (t >= 35.0f) {
        desired = true;
    } else if (t <= 28.0f) {
        desired = false;
    }

    const bool changed = desired != state->output_on;

    if ((changed || state->output_uncertain) && set_output(desired, context) < 0) {
        state->status = RT_ALARM_GPIO_FAULT;
        state->output_uncertain = true;
        return false;
    }

    state->output_on = desired;
    state->output_uncertain = false;
    state->status = RT_ALARM_HEALTHY;
    return changed;
}

void rt_alarm_release(struct rt_alarm_mailbox *mailbox, uint64_t cycles)
{
    mailbox->pending++;
    mailbox->release_cycles = cycles;
}

bool rt_alarm_claim(struct rt_alarm_mailbox *mailbox, struct rt_alarm_job *job)
{
    if (!mailbox->pending) {
        return false;
    }

    job->coalesced = mailbox->pending - 1;
    job->release_cycles = mailbox->release_cycles;
    mailbox->pending = 0;
    return true;
}

bool rt_alarm_late(uint64_t response_cycles, uint64_t deadline_cycles)
{
    return response_cycles > deadline_cycles;
}
