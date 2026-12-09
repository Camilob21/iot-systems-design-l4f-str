#include <assert.h>
#include <errno.h>
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "rt_alarm_logic.h"

struct fixture {
    struct rt_alarm_state alarm;
    unsigned int writes;
    bool output;
    bool fail;
};

static int set_output(bool on, void *context)
{
    struct fixture *f = context;
    f->writes++;
    if (f->fail) {
        return -EIO;
    }
    f->output = on;
    return 0;
}

static bool evaluate(struct fixture *f, float temperature, uint32_t seq,
                     bool valid, bool healthy, bool warming_up)
{
    const struct rt_alarm_sample sample = {
        .temperature = temperature, .sequence = seq, .valid = valid,
        .healthy = healthy, .warming_up = warming_up,
    };

    return rt_alarm_evaluate(&f->alarm, &sample, set_output, f);
}

static void test_hysteresis(void)
{
    struct fixture f = {0};

    assert(!evaluate(&f, 0, 0, false, false, true));
    assert(f.alarm.status == RT_ALARM_NO_DATA && f.writes == 0 && !f.output);
    assert(!evaluate(&f, 34.75f, 1, true, true, false));
    assert(f.alarm.status == RT_ALARM_HEALTHY && f.writes == 0 && !f.output);
    assert(evaluate(&f, 35, 2, true, true, false));
    assert(f.output && f.writes == 1);
    assert(!evaluate(&f, 28, 2, true, true, false));
    assert(f.output && f.writes == 1);
    assert(!evaluate(&f, 28.25f, 3, true, true, false));
    assert(f.output && f.writes == 1);
    assert(evaluate(&f, 28, 4, true, true, false));
    assert(!f.output && f.writes == 2);
}

static void test_sensor_fault_and_wraparound(void)
{
    struct fixture f = {0};

    assert(evaluate(&f, 40, UINT32_MAX, true, true, false));
    assert(!evaluate(&f, 26, UINT32_MAX, true, false, false));
    assert(f.alarm.status == RT_ALARM_SENSOR_FAULT && f.output && f.writes == 1);
    assert(!evaluate(&f, 26, UINT32_MAX, false, false, false));
    assert(f.alarm.status == RT_ALARM_SENSOR_FAULT && f.output && f.writes == 1);
    assert(!evaluate(&f, NAN, 0, true, true, false));
    assert(!evaluate(&f, INFINITY, 0, true, true, false));
    assert(!evaluate(&f, -1, 0, true, true, false));
    assert(!evaluate(&f, 1024, 0, true, true, false));
    assert(f.alarm.status == RT_ALARM_SENSOR_FAULT && f.output && f.writes == 1);
    assert(evaluate(&f, 25, 0, true, true, false));
    assert(f.alarm.status == RT_ALARM_HEALTHY && !f.output && f.writes == 2);
}

static void test_gpio_failure_and_retry(void)
{
    struct fixture f = {.fail = true};

    assert(!evaluate(&f, 40, 1, true, true, false));
    assert(f.alarm.status == RT_ALARM_GPIO_FAULT && f.alarm.output_uncertain);
    assert(!f.output && !f.alarm.output_on && f.writes == 1);
    f.fail = false;
    assert(!evaluate(&f, 40, 1, true, true, false));
    assert(f.alarm.status == RT_ALARM_GPIO_FAULT && !f.output && f.writes == 1);
    assert(!evaluate(&f, 33, 2, true, true, false));
    assert(f.alarm.status == RT_ALARM_HEALTHY && !f.alarm.output_uncertain);
    assert(!f.output && f.writes == 2);
    assert(evaluate(&f, 40, 3, true, true, false));
    assert(f.output && f.writes == 3);
}

static void test_coalescence_and_deadline(void)
{
    struct rt_alarm_mailbox mailbox = {0};
    struct rt_alarm_job job;

    assert(!rt_alarm_claim(&mailbox, &job));
    rt_alarm_release(&mailbox, 100);
    rt_alarm_release(&mailbox, 200);
    rt_alarm_release(&mailbox, 300);
    assert(rt_alarm_claim(&mailbox, &job));
    assert(job.coalesced == 2 && job.release_cycles == 300 && mailbox.pending == 0);
    assert(!rt_alarm_claim(&mailbox, &job));
    rt_alarm_release(&mailbox, 400);
    assert(rt_alarm_claim(&mailbox, &job));
    assert(job.coalesced == 0 && job.release_cycles == 400);
    assert(!rt_alarm_late(99, 100) && !rt_alarm_late(100, 100));
    assert(rt_alarm_late(101, 100));
}

int main(int argc, char **argv)
{
    static const struct {
        const char *name;
        void (*run)(void);
    } tests[] = {
        {"hysteresis", test_hysteresis},
        {"sensor", test_sensor_fault_and_wraparound},
        {"gpio", test_gpio_failure_and_retry},
        {"overload", test_coalescence_and_deadline},
    };
    unsigned int passed = 0;

    for (unsigned int i = 0; i < sizeof(tests) / sizeof(tests[0]); ++i) {
        if (argc == 1 || (argc == 2 && strcmp(argv[1], tests[i].name) == 0)) {
            tests[i].run();
            printf("PASS: %s\n", tests[i].name);
            passed++;
        }
    }
    return passed ? 0 : 2;
}
