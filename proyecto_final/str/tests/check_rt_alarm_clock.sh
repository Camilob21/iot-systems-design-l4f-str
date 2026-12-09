#!/usr/bin/env bash
set -eu

if [ "$#" -ne 2 ]; then
    printf 'Usage: %s <RISC-V objdump> <Zephyr ELF>\n' "$0" >&2
    exit 2
fi

release=$("$1" -d --disassemble=alarm_release "$2")
worker=$("$1" -d --disassemble=alarm_thread "$2")
if ! grep -Fq '<sys_clock_cycle_get_64>' <<< "$release" ||
   grep -Eq '<[^>]*(uptime|sys_clock_tick_get)' <<< "$release" ||
   ! grep -Fq '<sys_clock_cycle_get_64>' <<< "$worker"; then
    printf 'FAIL: the timer callback and alarm worker must measure elapsed time with the hardware clock\n' >&2
    exit 1
fi
printf 'PASS: the timer callback and alarm worker use the hardware clock\n'
