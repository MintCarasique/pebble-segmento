#pragma once

#include <pebble.h>

// Live data from the watch. Screenshot builds (SEGMENTO_DEMO) get the mockup's sample data
// instead, so every screenshot shows the same thing.

struct tm *shown_time(struct tm *t);
bool quiet_time(void);
bool alarm_set(void);
bool phone_connected(void);
uint8_t battery_percent(void);

bool health_available(HealthMetric metric);
bool health_available_since(HealthMetric metric, time_t start);
// Sum of a metric from start until now
int health_sum_since(HealthMetric metric, time_t start);
// Duration of the most recent completed sleep activity in the last 36 hours.
bool health_last_sleep_seconds(int *seconds);
int health_now(HealthMetric metric);
