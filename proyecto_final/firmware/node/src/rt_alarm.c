#include <errno.h>
#include <inttypes.h>
#include <zephyr/drivers/gpio.h>
#include <zephyr/kernel.h>
#include <zephyr/logging/log.h>
#include <zephyr/sys/util.h>

#if defined(CONFIG_L4F_RT_ALARM_DIAGNOSTICS)
#include <zephyr/shell/shell.h>
#endif

#include "app.h"
#include "rt_alarm_logic.h"

#define ALARM_PERIOD_MS 100
#define ALARM_PRIORITY K_PRIO_PREEMPT(8)
#define ALARM_STACK_SIZE 2048
#define ALARM_LED DT_ALIAS(l4f_alarm_led)

#if !DT_NODE_HAS_STATUS_OKAY(ALARM_LED) || !DT_NODE_HAS_PROP(ALARM_LED, gpios)
#error "L4F_RT_ALARM needs an enabled l4f-alarm-led alias with a dedicated GPIO"
#else

BUILD_ASSERT(ALARM_PRIORITY < CONFIG_NUM_PREEMPT_PRIORITIES,
             "L4F_RT_ALARM needs preemptive priority 8");
BUILD_ASSERT(IS_ENABLED(CONFIG_TIMER_HAS_64BIT_CYCLE_COUNTER),
             "L4F_RT_ALARM needs a 64-bit system hardware clock");
BUILD_ASSERT((DT_GPIO_FLAGS(ALARM_LED, gpios) & GPIO_ACTIVE_LOW) == 0,
             "L4F_RT_ALARM LED must be active high");
#if DT_NODE_EXISTS(DT_NODELABEL(gpio0))
BUILD_ASSERT(!DT_SAME_NODE(DT_GPIO_CTLR(ALARM_LED, gpios), DT_NODELABEL(gpio0)) ||
             (DT_GPIO_PIN(ALARM_LED, gpios) != 8 && DT_GPIO_PIN(ALARM_LED, gpios) != 19 &&
              DT_GPIO_PIN(ALARM_LED, gpios) != 20 && DT_GPIO_PIN(ALARM_LED, gpios) != 21),
             "L4F_RT_ALARM cannot use S's remote LED or MAX6675 pins");
#endif

LOG_MODULE_REGISTER(l4f_rt_alarm);
K_SEM_DEFINE(alarm_ready, 0, 1);

static const struct gpio_dt_spec alarm_led = GPIO_DT_SPEC_GET(ALARM_LED, gpios);
static struct k_spinlock alarm_lock;
static struct rt_alarm_mailbox mailbox;

struct alarm_metrics {
    uint64_t releases;
    uint64_t completed;
    uint64_t coalesced;
    uint64_t late;
    uint64_t gpio_errors;
    uint64_t max_dispatch_cycles;
    uint64_t max_job_cycles;
    uint64_t max_response_cycles;
    uint64_t max_reading_cycles;
    uint64_t max_sample_ms;
    uint64_t transitions;
    bool in_flight;
    enum rt_alarm_status status;
};

static struct alarm_metrics stats;

static void alarm_release(struct k_timer *timer)
{
    ARG_UNUSED(timer);
    /* Timeout callbacks see scheduled uptime. Sample the running clock instead. */
    const uint64_t release_cycles = k_cycle_get_64();
    k_spinlock_key_t key = k_spin_lock(&alarm_lock);

    rt_alarm_release(&mailbox, release_cycles);
    stats.releases++;
    k_spin_unlock(&alarm_lock, key);
    k_sem_give(&alarm_ready);
}

K_TIMER_DEFINE(alarm_timer, alarm_release, NULL);

static int alarm_gpio_write(bool on, void *context)
{
    int *error = context;

    *error = gpio_pin_set_dt(&alarm_led, on);
    return *error;
}

static bool alarm_take_job(struct rt_alarm_job *job)
{
    k_spinlock_key_t key = k_spin_lock(&alarm_lock);
    bool claimed = rt_alarm_claim(&mailbox, job);

    if (claimed) {
        stats.coalesced += job->coalesced;
        stats.in_flight = true;
    }
    k_spin_unlock(&alarm_lock, key);
    return claimed;
}

static void alarm_thread(void *a, void *b, void *c)
{
    ARG_UNUSED(a);
    ARG_UNUSED(b);
    ARG_UNUSED(c);
    struct rt_alarm_state alarm = {0};

    int rc = gpio_is_ready_dt(&alarm_led) ? gpio_pin_configure_dt(&alarm_led, GPIO_OUTPUT_INACTIVE)
                                         : -ENODEV;
    if (rc < 0) {
        k_spinlock_key_t key = k_spin_lock(&alarm_lock);

        stats.status = RT_ALARM_GPIO_FAULT;
        stats.gpio_errors++;
        k_spin_unlock(&alarm_lock, key);
        LOG_ERR("Alarm LED setup failed (%d); timer not started", rc);
        return;
    }

    k_timer_start(&alarm_timer, K_MSEC(ALARM_PERIOD_MS), K_MSEC(ALARM_PERIOD_MS));
    for (;;) {
        struct rt_alarm_job job;

        k_sem_take(&alarm_ready, K_FOREVER);
        /* A give can leave a token for a release already included in the last claim. */
        if (!alarm_take_job(&job)) {
            continue;
        }

        const uint64_t started = k_cycle_get_64();
        const struct reading reading = reading_get();
        const uint64_t read_done = IS_ENABLED(CONFIG_L4F_RT_ALARM_DIAGNOSTICS) ?
                                  k_cycle_get_64() : started;
        const struct rt_alarm_sample sample = {
            .temperature = reading.t,
            .sequence = reading.seq,
            .valid = reading.valid,
            .healthy = reading.status == SENSOR_OK,
            .warming_up = reading.status == SENSOR_WARMING_UP,
        };
        const enum rt_alarm_status before = alarm.status;
        int gpio_error = 0;
        const bool changed = rt_alarm_evaluate(&alarm, &sample, alarm_gpio_write, &gpio_error);
        const uint64_t finished = k_cycle_get_64();
        const uint64_t response = finished - job.release_cycles;
        const bool late = rt_alarm_late(response, k_ms_to_cyc_ceil64(ALARM_PERIOD_MS));
        /* reading.at_ms uses uptime in thread context, not the hardware-cycle epoch. */
        const uint64_t sample_ms = IS_ENABLED(CONFIG_L4F_RT_ALARM_DIAGNOSTICS) && changed ?
                                   (uint64_t)(k_uptime_get() - reading.at_ms) : 0;

        k_spinlock_key_t key = k_spin_lock(&alarm_lock);

        stats.in_flight = false;
        stats.completed++;
        stats.late += late;
        stats.gpio_errors += gpio_error < 0;
        stats.status = alarm.status;
        if (IS_ENABLED(CONFIG_L4F_RT_ALARM_DIAGNOSTICS)) {
            stats.max_dispatch_cycles = MAX(stats.max_dispatch_cycles, started - job.release_cycles);
            stats.max_job_cycles = MAX(stats.max_job_cycles, finished - started);
            stats.max_response_cycles = MAX(stats.max_response_cycles, response);
            stats.max_reading_cycles = MAX(stats.max_reading_cycles, read_done - started);
            if (changed) {
                stats.max_sample_ms = MAX(stats.max_sample_ms, sample_ms);
                stats.transitions++;
            }
        }
        k_spin_unlock(&alarm_lock, key);

        if (alarm.status != before) {
            LOG_INF("Alarm diagnostics: %d -> %d (GPIO error %d)", before, alarm.status, gpio_error);
        }
    }
}

K_THREAD_DEFINE(l4f_rt_alarm_thread, ALARM_STACK_SIZE, alarm_thread, NULL, NULL, NULL,
                ALARM_PRIORITY, 0, 0);

#if defined(CONFIG_L4F_RT_ALARM_DIAGNOSTICS)
static int alarm_stats_command(const struct shell *shell, size_t argc, char **argv)
{
    ARG_UNUSED(argc);
    ARG_UNUSED(argv);
    k_spinlock_key_t key = k_spin_lock(&alarm_lock);
    const uint64_t pending = mailbox.pending;
    const struct alarm_metrics snapshot = stats;

    k_spin_unlock(&alarm_lock, key);
    shell_print(shell, "releases=%" PRIu64 " completed=%" PRIu64 " coalesced=%" PRIu64
                " pending=%" PRIu64 " in_flight=%u", snapshot.releases, snapshot.completed,
                snapshot.coalesced, pending, (unsigned int)snapshot.in_flight);
    shell_print(shell, "late_jobs=%" PRIu64 " total_misses=%" PRIu64 " gpio_errors=%" PRIu64
                " status=%d transitions=%" PRIu64, snapshot.late, snapshot.late + snapshot.coalesced,
                snapshot.gpio_errors, snapshot.status, snapshot.transitions);
    shell_print(shell, "cycles_per_second=%u max_dispatch_cycles=%" PRIu64 " max_job_cycles=%" PRIu64
                " max_response_cycles=%" PRIu64 " max_reading_cycles=%" PRIu64 " max_sample_ms=%" PRIu64,
                (unsigned int)sys_clock_hw_cycles_per_sec(), snapshot.max_dispatch_cycles,
                snapshot.max_job_cycles, snapshot.max_response_cycles, snapshot.max_reading_cycles,
                snapshot.max_sample_ms);
    return 0;
}

SHELL_CMD_REGISTER(rt_alarm_stats, NULL, "Show local alarm status and timing counters",
                   alarm_stats_command);
#endif
#endif
