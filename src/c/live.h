#pragma once

#include <pebble.h>

// Live data from the watch. Screenshot builds (SEGMINT_DEMO) get the mockup's sample data
// instead, so every screenshot shows the same thing.

struct tm *shown_time(struct tm *t);
bool quiet_time(void);
bool alarm_set(void);
bool phone_connected(void);
uint8_t battery_percent(void);

bool health_available(HealthMetric metric);
// Sum of a metric from start until now
int health_sum_since(HealthMetric metric, time_t start);
int health_now(HealthMetric metric);
