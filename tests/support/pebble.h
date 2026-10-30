#pragma once
#include <stdbool.h>
#include <stdint.h>
#include <time.h>
#define SECONDS_PER_HOUR 3600
typedef int HealthMetric;
typedef int HealthActivity;
#define HealthActivitySleep 1
#define HealthServiceAccessibilityMaskAvailable 1
#define HealthIterationDirectionPast 0
bool quiet_time_is_active(void);
bool alarm_service_peek_next(time_t *);
bool connection_service_peek_pebble_app_connection(void);
typedef struct { uint8_t charge_percent; } BatteryChargeState;
BatteryChargeState battery_state_service_peek(void);
int health_service_metric_accessible(HealthMetric, time_t, time_t);
int health_service_sum(HealthMetric, time_t, time_t);
int health_service_peek_current_value(HealthMetric);
int health_service_any_activity_accessible(int, time_t, time_t);
int health_service_peek_current_activities(void);
void health_service_activities_iterate(int, time_t, time_t, int,
    bool (*)(HealthActivity, time_t, time_t, void *), void *);
