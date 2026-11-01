#include <assert.h>
#include <stdio.h>
#include "../src/c/live.h"

static const time_t NOW = 200000;
static int accessible, current_sleep, count;
static struct { time_t start, end; } activities[4];
time_t fake_time(time_t *t) { if (t) *t = NOW; return NOW; }
bool quiet_time_is_active(void) { return false; }
bool alarm_service_peek_next(time_t *t) { (void)t; return false; }
bool connection_service_peek_pebble_app_connection(void) { return false; }
BatteryChargeState battery_state_service_peek(void) { return (BatteryChargeState){0}; }
int health_service_metric_accessible(HealthMetric m, time_t a, time_t b) { (void)m; (void)a; (void)b; return 0; }
int health_service_sum(HealthMetric m, time_t a, time_t b) { (void)m; (void)a; (void)b; return 0; }
int health_service_peek_current_value(HealthMetric m) { (void)m; return 0; }
int health_service_any_activity_accessible(int mask, time_t start, time_t end) {
  assert(mask == HealthActivitySleep && start == NOW - 36 * 3600 && end == NOW);
  return accessible;
}
int health_service_peek_current_activities(void) { return current_sleep; }
void health_service_activities_iterate(int mask, time_t start, time_t end, int direction,
    bool (*callback)(HealthActivity, time_t, time_t, void *), void *ctx) {
  assert(mask == HealthActivitySleep && direction == HealthIterationDirectionPast);
  (void)start; (void)end;
  for (int i = 0; i < count; i++)
    if (!callback(HealthActivitySleep, activities[i].start, activities[i].end, ctx)) break;
}
int main(void) {
  int result = -1;
  accessible = 0; assert(!health_last_sleep_seconds(&result) && result == -1);
  accessible = 1; count = 0; assert(!health_last_sleep_seconds(&result));
  count = 2; activities[0].start = NOW - 8 * 3600; activities[0].end = NOW;
  activities[1].start = NOW - 25 * 3600; activities[1].end = NOW - 17 * 3600;
  assert(health_last_sleep_seconds(&result) && result == 8 * 3600);
  current_sleep = 1; activities[0].start = NOW - 3600;
  assert(health_last_sleep_seconds(&result) && result == 8 * 3600);
  current_sleep = 0; activities[0].start = NOW - 3600; activities[0].end = NOW - 1800;
  assert(health_last_sleep_seconds(&result) && result == 1800);
  activities[0].start = activities[0].end;
  assert(health_last_sleep_seconds(&result) && result == 8 * 3600);
  // A night split by waking up counts whole, an earlier night doesn't
  current_sleep = 0; count = 3;
  activities[0].start = NOW - 4 * 3600; activities[0].end = NOW - 1 * 3600;
  activities[1].start = NOW - 9 * 3600; activities[1].end = NOW - 5 * 3600;
  activities[2].start = NOW - 30 * 3600; activities[2].end = NOW - 22 * 3600;
  assert(health_last_sleep_seconds(&result) && result == 7 * 3600);
  // A nap long after waking up is a night of its own
  activities[0].start = NOW - 2 * 3600; activities[0].end = NOW - 3600;
  activities[1].start = NOW - 14 * 3600; activities[1].end = NOW - 6 * 3600;
  assert(health_last_sleep_seconds(&result) && result == 3600);
  // Overlapping sessions count once
  activities[0].start = NOW - 6 * 3600; activities[0].end = NOW - 3600;
  activities[1].start = NOW - 8 * 3600; activities[1].end = NOW - 5 * 3600;
  assert(health_last_sleep_seconds(&result) && result == 7 * 3600);
  // While asleep, the night that hasn't ended yet is left out as a whole
  current_sleep = 1; count = 4;
  activities[0].start = NOW - 2 * 3600; activities[0].end = NOW;
  activities[1].start = NOW - 5 * 3600; activities[1].end = NOW - 3 * 3600;
  activities[2].start = NOW - 30 * 3600; activities[2].end = NOW - 26 * 3600;
  activities[3].start = NOW - 34 * 3600; activities[3].end = NOW - 31 * 3600;
  assert(health_last_sleep_seconds(&result) && result == 7 * 3600);
  puts("last sleep tests passed");
}
