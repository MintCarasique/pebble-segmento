#pragma once

#include <pebble.h>

// Live data from the watch. Screenshot builds (SEGMENTO_DEMO) get the mockup's sample data
// instead, so every screenshot shows the same thing.

// The SDK of Time, Time Round and Pebble 2 has no alarm API, so their faces leave the alarm icon out
#if defined(_PBL_API_EXISTS_alarm_service_peek_next)
#define HAS_ALARM 1
#else
#define HAS_ALARM 0
#endif

struct tm *shown_time(struct tm *t);
bool quiet_time(void);
bool alarm_set(void);
bool phone_connected(void);
uint8_t battery_percent(void);

bool health_available(HealthMetric metric);
bool health_available_since(HealthMetric metric, time_t start);
// Sum of a metric from start until now
int health_sum_since(HealthMetric metric, time_t start);
// Sleep in the most recent completed night (sessions less than two hours apart) that ended in
// the last 36 hours
bool health_last_sleep_seconds(int *seconds);
int health_now(HealthMetric metric);
