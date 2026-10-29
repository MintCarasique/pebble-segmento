#include "live.h"

struct tm *shown_time(struct tm *t) {
#if defined(SEGMINT_DEMO)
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
#if defined(SEGMINT_DEMO)
  return true;
#else
  return quiet_time_is_active();
#endif
}

bool alarm_set(void) {
#if defined(SEGMINT_DEMO)
  return true;
#else
  time_t next;
  return alarm_service_peek_next(&next);
#endif
}

bool phone_connected(void) {
#if defined(SEGMINT_DEMO)
  return true;
#else
  return connection_service_peek_pebble_app_connection();
#endif
}

uint8_t battery_percent(void) {
#if defined(SEGMINT_DEMO)
  return 70;
#else
  return battery_state_service_peek().charge_percent;
#endif
}

bool health_available(HealthMetric metric) {
#if defined(SEGMINT_DEMO)
  // Round 2 has no heart rate sensor
  return metric != HealthMetricHeartRateBPM || PBL_IF_ROUND_ELSE(false, true);
#else
  const time_t now = time(NULL);
  return health_service_metric_accessible(metric, now - SECONDS_PER_HOUR, now) &
         HealthServiceAccessibilityMaskAvailable;
#endif
}

int health_sum_since(HealthMetric metric, time_t start) {
#if defined(SEGMINT_DEMO)
  const bool week = start < time_start_of_today();
  switch (metric) {
    case HealthMetricStepCount: return 12434;
    case HealthMetricWalkedDistanceMeters: return 8400;
    case HealthMetricActiveSeconds: return (week ? 190 : 14) * 60;
    case HealthMetricSleepSeconds: return 25920;  // 7.2 hours
    case HealthMetricActiveKCalories: return 420;
    case HealthMetricRestingKCalories: return 1420;
    default: return 0;
  }
#else
  return (int)health_service_sum(metric, start, time(NULL));
#endif
}

int health_now(HealthMetric metric) {
#if defined(SEGMINT_DEMO)
  return 62;
#else
  return (int)health_service_peek_current_value(metric);
#endif
}
