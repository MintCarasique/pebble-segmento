#include "values.h"

#include "config.h"
#include "live.h"
#include "weather.h"

Values g_values;

static const char *const DAYS[] = { "SUN", "MON", "TUE", "WED", "THU", "FRI", "SAT" };
static const char *const MONTHS[] = {
  "JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC",
};

static int display_hour(int hour) {
  if (use_24h_clock()) {
    return hour;
  }
  return hour % 12 ? hour % 12 : 12;
}

// The original's moonPhaseIndex(): days since a known new moon in eighths of the synodic month
// (29.53059 days), from the UTC date; 8 is its May 4th easter egg
static char moon_phase(const struct tm *shown) {
#if defined(SEGMENTO_DEMO)
  const struct tm *utc = shown;  // the demo date, not today
#else
  const time_t now = time(NULL);
  const struct tm *utc = gmtime(&now);
#endif
  const int year = utc->tm_year + 1900, month = utc->tm_mon + 1, day = utc->tm_mday;
  if (month == 5 && day == 4) {
    return '8';
  }
  const int a = (14 - month) / 12, y = year + 4800 - a, m = month + 12 * a - 3;
  const int32_t jd = day + (153 * m + 2) / 5 + 365 * y + y / 4 - y / 100 + y / 400 - 32045;
  const int32_t cycle = 2953059;  // the synodic month in 1/100000 days
  int32_t into = (int32_t)(((int64_t)(jd - 2459966) * 100000) % cycle);
  if (into < 0) {
    into += cycle;
  }
  int index = (int)(((int64_t)into * 16 + cycle) / (2 * cycle)) % 8;
  if (g_settings.southern) {
    index = (8 - index) % 8;
  }
  return '0' + index;
}

void values_update_time(struct tm *t) {
  const int hour = display_hour(t->tm_hour);
  if (use_24h_clock()) {
    snprintf(g_values.clock, sizeof(g_values.clock), "%02d:%02d", hour, t->tm_min);
    g_values.clock_bg = g_settings.clock_font == CLOCK_7_SEGMENTS ? "## ##" : "#####";
  } else {
    // The clock font has A and P for the cell after the minutes; B is its unlit cell
    snprintf(g_values.clock, sizeof(g_values.clock), "%02d%02d%c", hour, t->tm_min, t->tm_hour < 12 ? 'A' : 'P');
    g_values.clock_bg = "####B";
  }
  // "THU, 29 OCT 2026" is 16 characters; the narrower screens leave out the year
  if (LINE_CHARS >= 16) {
    snprintf(g_values.date, sizeof(g_values.date), "%s, %d %s %d",
             DAYS[t->tm_wday], t->tm_mday, MONTHS[t->tm_mon], t->tm_year + 1900);
  } else {
    snprintf(g_values.date, sizeof(g_values.date), "%s, %d %s", DAYS[t->tm_wday], t->tm_mday, MONTHS[t->tm_mon]);
  }
  g_values.moon[0] = moon_phase(t);
  g_values.moon[1] = '\0';
}

// One decimal while it fits, as the original's formatDistanceByWidth
static void format_tenths(char *buf, size_t size, int tenths, int width) {
  if (tenths < 100 || width >= 5) {
    snprintf(buf, size, "%d.%d", tenths / 10, tenths % 10);
  } else {
    snprintf(buf, size, "%d", (tenths + 5) / 10);
  }
}

// Find local midnight six calendar dates ago, including days with DST changes.
static time_t week_start(time_t today) {
  const time_t probe = today - 6 * SECONDS_PER_DAY + 12 * SECONDS_PER_HOUR;
  const struct tm target = *localtime(&probe);
  time_t lo = probe - 18 * SECONDS_PER_HOUR, hi = probe;
  while (lo < hi) {
    const time_t mid = lo + (hi - lo) / 2;
    const struct tm *date = localtime(&mid);
    if (date->tm_year < target.tm_year ||
        (date->tm_year == target.tm_year && date->tm_yday < target.tm_yday)) {
      lo = mid + 1;
    } else {
      hi = mid;
    }
  }
  return lo;
}

// value is left empty when Pebble Health has nothing for it
static void format_field(FieldType type, int width, int sleep_seconds, FieldText *out) {
  out->label[0] = out->value[0] = '\0';
  const time_t today = time_start_of_today();
  switch (type) {
    case FIELD_STEPS: {
      strcpy(out->label, "STEPS");
      if (!health_available_since(HealthMetricStepCount, today)) {
        return;
      }
      const int steps = health_sum_since(HealthMetricStepCount, today);
      if (width >= 5 || (width == 4 && steps < 10000) || steps < 1000) {
        snprintf(out->value, sizeof(out->value), "%d", steps);
      } else {
        snprintf(out->value, sizeof(out->value), "%dK", steps / 1000);
      }
      return;
    }
    case FIELD_DISTANCE: {
      const bool miles = use_miles();
      strcpy(out->label, miles ? "D MI:" : "D KM:");
      if (health_available_since(HealthMetricWalkedDistanceMeters, today)) {
        const int meters = health_sum_since(HealthMetricWalkedDistanceMeters, today);
        format_tenths(out->value, sizeof(out->value), miles ? meters * 10 / 1609 : meters / 100, width);
      }
      return;
    }
    case FIELD_ACTIVE_MIN:
    case FIELD_ACTIVE_MIN_WEEK: {
      const bool week = type == FIELD_ACTIVE_MIN_WEEK;
      strcpy(out->label, week ? "W MIN:" : "D MIN:");
      const time_t start = week ? week_start(today) : today;
      if (health_available_since(HealthMetricActiveSeconds, start)) {
        snprintf(out->value, sizeof(out->value), "%d", health_sum_since(HealthMetricActiveSeconds, start) / 60);
      }
      return;
    }
    case FIELD_SLEEP: {
      strcpy(out->label, "SLEEP:");
      if (sleep_seconds >= 0) {
        format_tenths(out->value, sizeof(out->value), sleep_seconds / 360, width);
      }
      return;
    }
    case FIELD_HEART_RATE:
      strcpy(out->label, "HR");
      if (health_available(HealthMetricHeartRateBPM)) {
        const int bpm = health_now(HealthMetricHeartRateBPM);
        if (bpm > 0) {
          snprintf(out->value, sizeof(out->value), "%d", bpm);
        }
      }
      return;
    case FIELD_CALORIES:
      strcpy(out->label, "CAL:");
      if (health_available_since(HealthMetricActiveKCalories, today) &&
          health_available_since(HealthMetricRestingKCalories, today)) {
        const int kcal = health_sum_since(HealthMetricActiveKCalories, today) +
                         health_sum_since(HealthMetricRestingKCalories, today);
        if (width >= 4 || kcal < 1000) {
          snprintf(out->value, sizeof(out->value), "%d", kcal);
        } else {
          snprintf(out->value, sizeof(out->value), "%dK", kcal / 1000);
        }
      }
      return;
    case FIELD_NONE:
      return;
  }
}

static int8_t goal_percent(int value, int goal) {
  return (int8_t)MIN(100, value * 100 / MAX(goal, 1));
}

void values_update_health(void) {
  bool needs_sleep = g_settings.bottom_field == FIELD_SLEEP;
  for (int i = 0; i < FIELD_COUNT; i++) {
    needs_sleep |= g_settings.fields[i] == FIELD_SLEEP;
  }
  int sleep_seconds = -1;
  if (needs_sleep && !health_last_sleep_seconds(&sleep_seconds)) {
    sleep_seconds = -1;
  }
  for (int i = 0; i < FIELD_COUNT; i++) {
    format_field(g_settings.fields[i], 3, sleep_seconds, &g_values.fields[i]);
  }
  FieldText bottom;
  format_field(g_settings.bottom_field, 5, sleep_seconds, &bottom);
  strcpy(g_values.bottom, bottom.value);

  g_values.bar_left = g_values.bar_right = -1;
  if (!g_settings.hide_goal_bars) {
    const time_t today = time_start_of_today();
    if (health_available_since(HealthMetricStepCount, today)) {
      g_values.bar_left = goal_percent(health_sum_since(HealthMetricStepCount, today), g_settings.step_goal);
    }
    if (health_available_since(HealthMetricActiveSeconds, today)) {
      g_values.bar_right = goal_percent(health_sum_since(HealthMetricActiveSeconds, today) / 60, g_settings.active_goal);
    }
  }
}

static void format_sun_time(int16_t minutes, char *buf, size_t size) {
  if (minutes < 0) {
    snprintf(buf, size, "--:--");
    return;
  }
  snprintf(buf, size, "%02d:%02d", display_hour(minutes / 60), minutes % 60);
}

void values_update_weather(void) {
  weather_format_lines(g_values.weather1, sizeof(g_values.weather1), g_values.weather2, sizeof(g_values.weather2));
  int16_t sunrise, sunset;
  weather_sun_times(&sunrise, &sunset);
  format_sun_time(sunrise, g_values.sunrise, sizeof(g_values.sunrise));
  format_sun_time(sunset, g_values.sunset, sizeof(g_values.sunset));
}

void values_update_status(void) {
  g_values.battery = battery_percent();
  g_values.alarm = alarm_set();
  g_values.quiet = quiet_time();
  g_values.connected = phone_connected();
}
