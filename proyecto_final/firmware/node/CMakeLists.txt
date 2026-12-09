cmake_minimum_required(VERSION 3.20.0)
find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(l4f_node)

target_sources(app PRIVATE src/main.c src/health.c)
target_sources_ifdef(CONFIG_L4F_NODE_SERVER app PRIVATE
    src/reading.c src/sensor_max6675.c src/env_temp.c src/valve.c)
target_sources_ifdef(CONFIG_L4F_OBSERVE app PRIVATE src/observe.c)
target_sources_ifdef(CONFIG_L4F_RT_ALARM app PRIVATE src/rt_alarm.c src/rt_alarm_logic.c)

zephyr_linker_sources(DATA_SECTIONS sections-ram.ld)
zephyr_iterable_section(NAME coap_resource_soilsense GROUP DATA_REGION ${XIP_ALIGN_WITH_INPUT})
