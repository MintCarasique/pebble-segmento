#include "live.h"

#include "config.h"

struct tm *shown_time(struct tm *t) {
#if defined(SEGMENTO_DEMO)
  // 20:42 on Thursday, 29 October 2026, as in the original's screenshot and the mockup
  static struct tm demo;
  demo = *t;
  demo.tm_year = 2026 - 1900;
  demo.tm_mon = 9;
  demo.tm_mday = 29;
  demo.tm_wday = 4;
  demo.tm_hour = 20;
  demo.tm_min = 42;
  return &demo;
#else
  return t;
#endif
}

bool quiet_time(void) {
#if defined(SEGMENTO_DEMO)
  return true;
#else
  return quiet_time_is_active();
#endif
}

bool alarm_set(void) {
#if defined(SEGMENTO_DEMO)
  return true;
#elif !HAS_ALARM
  return false;
#else
  time_t next;
  return alarm_service_peek_next(&next);
#endif
}

bool phone_connected(void) {
#if defined(SEGMENTO_DEMO)
  return true;
#else
  return connection_service_peek_pebble_app_connection();
#endif
}

uint8_t battery_percent(void) {
#if defined(SEGMENTO_DEMO)
  return 70;
#else
  return battery_state_service_peek().charge_percent;
#endif
}

bool health_available(HealthMetric metric) {
  return health_available_since(metric, time(NULL) - SECONDS_PER_HOUR);
}

bool health_available_since(HealthMetric metric, time_t start) {
#if defined(SEGMENTO_DEMO)
  (void)start;
  // Of these watches only Time 2 has a heart rate sensor
#if defined(PBL_PLATFORM_EMERY)
  return true;
#else
  return metric != HealthMetricHeartRateBPM;
#endif
#else
  const time_t now = time(NULL);
  return health_service_metric_accessible(metric, start, now) &
         HealthServiceAccessibilityMaskAvailable;
#endif
}

int health_sum_since(HealthMetric metric, time_t start) {
#if defined(SEGMENTO_DEMO)
  const bool week = start < time_start_of_today();
  switch (metric) {
    case HealthMetricStepCount: return 12434;
    case HealthMetricWalkedDistanceMeters: return 8400;
    case HealthMetricActiveSeconds: return (week ? 190 : 14) * 60;
    case HealthMetricActiveKCalories: return 420;
    case HealthMetricRestingKCalories: return 1420;
    default: return 0;
  }
#else
  return (int)health_service_sum(metric, start, time(NULL));
#endif
}

#if !defined(SEGMENTO_DEMO)
// Sleep sessions less than this apart belong to the same night: Health splits a night where you
// woke up for a while into several sessions
#define SLEEP_GAP_S (2 * SECONDS_PER_HOUR)

typedef struct {
  time_t now;
  bool sleeping;
  bool skipping;     // still going through the night that hasn't ended yet
  bool found;
  time_t earliest;   // start of the earliest session counted or skipped so far
  int seconds;
} LastSleep;

// Backward iteration visits the most recently ended sessions first
static bool last_sleep_callback(HealthActivity activity, time_t start, time_t end, void *context) {
  LastSleep *sleep = context;
  if (activity != HealthActivitySleep || start >= end || end > sleep->now) {
    return true;
  }
  const bool same_night = end + SLEEP_GAP_S >= sleep->earliest;
  if (sleep->sleeping && end >= sleep->now) {
    sleep->skipping = true;
    sleep->earliest = start;
    return true;
  }
  if (sleep->skipping && same_night) {
    sleep->earliest = MIN(start, sleep->earliest);
    return true;
  }
  if (sleep->found && !same_night) {
    return false;
  }
  // Overlapping sessions count once
  const time_t counted_end = sleep->found ? MIN(end, sleep->earliest) : end;
  if (counted_end > start) {
    sleep->seconds += (int)(counted_end - start);
  }
  sleep->earliest = sleep->found ? MIN(start, sleep->earliest) : start;
  sleep->skipping = false;
  sleep->found = true;
  return true;
}
#endif

bool health_last_sleep_seconds(int *seconds) {
#if defined(SEGMENTO_DEMO)
  *seconds = 25920;  // 7.2 hours
  return true;
#else
  const time_t now = time(NULL);
  const time_t start = now - 36 * SECONDS_PER_HOUR;
  if (!(health_service_any_activity_accessible(HealthActivitySleep, start, now) &
        HealthServiceAccessibilityMaskAvailable)) {
    return false;
  }
  LastSleep sleep = {
    .now = now,
    .sleeping = (health_service_peek_current_activities() & HealthActivitySleep) != 0,
  };
  health_service_activities_iterate(HealthActivitySleep, start, now, HealthIterationDirectionPast,
                                    last_sleep_callback, &sleep);
  if (sleep.found) {
    *seconds = sleep.seconds;
  }
  return sleep.found;
#endif
}

int health_now(HealthMetric metric) {
#if defined(SEGMENTO_DEMO)
  return 62;
#else
  return (int)health_service_peek_current_value(metric);
#endif
}
