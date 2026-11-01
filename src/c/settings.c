#include "settings.h"

#include "config.h"
#include "theme.h"

Settings g_settings = {
  .theme = THEME_DEFAULT,
#if FIELD_COUNT == 3  // and mostly no heart rate sensor
  .fields = { FIELD_DISTANCE, FIELD_SLEEP, FIELD_ACTIVE_MIN_WEEK, FIELD_NONE },
#else
  .fields = { FIELD_DISTANCE, FIELD_HEART_RATE, FIELD_ACTIVE_MIN_WEEK, FIELD_SLEEP },
#endif
  .bottom_field = FIELD_STEPS,
  .step_goal = 10000,
  .active_goal = 30,
  .weather_enabled = true,
  .refresh_minutes = 30,
};

void settings_load(void) {
#if !defined(SEGMENTO_DEMO)  // screenshots always use the defaults
  // Settings saved by an older version are shorter; fields they lack keep their defaults
  const int size = persist_get_size(SETTINGS_PERSIST_KEY);
  if (size > 0 && size <= (int)sizeof(g_settings)) {
    persist_read_data(SETTINGS_PERSIST_KEY, &g_settings, size);
  }
#endif
}

bool use_24h_clock(void) {
  return g_settings.time_format ? g_settings.time_format == 24 : clock_is_24h_style();
}

bool use_miles(void) {
  if (g_settings.distance_unit != DISTANCE_AUTO) {
    return g_settings.distance_unit == DISTANCE_MI;
  }
  return health_service_get_measurement_system_for_display(HealthMetricWalkedDistanceMeters) ==
         MeasurementSystemImperial;
}

int32_t tuple_int(const Tuple *t) {
  if (t->type == TUPLE_CSTRING) {
    return atoi(t->value->cstring);
  }
  const bool is_signed = t->type == TUPLE_INT;
  switch (t->length) {
    case 1: return is_signed ? t->value->int8 : t->value->uint8;
    case 2: return is_signed ? t->value->int16 : t->value->uint16;
    default: return t->value->int32;
  }
}

// Selects that Clay sends as one of a few strings. Each is stored as the position of its code
// in a one-byte field of Settings; an unknown code becomes the first one.
typedef struct {
  const uint32_t *key;  // message keys are variables, so the table holds their addresses
  size_t offset;
  const char *codes[8];
} Choice;

#define FIELD_CODES { [FIELD_NONE] = "none", [FIELD_STEPS] = "steps", [FIELD_DISTANCE] = "distance", \
  [FIELD_ACTIVE_MIN] = "active", [FIELD_ACTIVE_MIN_WEEK] = "active_week", [FIELD_SLEEP] = "sleep", \
  [FIELD_HEART_RATE] = "heart", [FIELD_CALORIES] = "calories" }

static const Choice CHOICES[] = {
  { &MESSAGE_KEY_FIELD_1, offsetof(Settings, fields[0]), FIELD_CODES },
  { &MESSAGE_KEY_FIELD_2, offsetof(Settings, fields[1]), FIELD_CODES },
  { &MESSAGE_KEY_FIELD_3, offsetof(Settings, fields[2]), FIELD_CODES },
  { &MESSAGE_KEY_FIELD_4, offsetof(Settings, fields[3]), FIELD_CODES },
  { &MESSAGE_KEY_FIELD_BOTTOM, offsetof(Settings, bottom_field), FIELD_CODES },
  { &MESSAGE_KEY_WIND_UNIT, offsetof(Settings, wind_unit),
    { [WIND_MS] = "ms", [WIND_KMH] = "kmh", [WIND_MPH] = "mph", [WIND_KNOTS] = "kn", [WIND_BEAUFORT] = "bft" } },
  { &MESSAGE_KEY_DISTANCE_UNIT, offsetof(Settings, distance_unit),
    { [DISTANCE_AUTO] = "auto", [DISTANCE_KM] = "km", [DISTANCE_MI] = "mi" } },
  { &MESSAGE_KEY_TEMP_UNIT, offsetof(Settings, fahrenheit), { [false] = "c", [true] = "f" } },
  { &MESSAGE_KEY_HEMISPHERE, offsetof(Settings, southern), { [false] = "north", [true] = "south" } },
};
_Static_assert(sizeof(bool) == 1, "bool settings are written as single bytes");

static uint8_t code_index(const char *code, const char *const *codes, unsigned count) {
  for (unsigned i = 0; i < count && codes[i]; i++) {
    if (strcmp(code, codes[i]) == 0) {
      return i;
    }
  }
  return 0;
}

bool settings_apply(DictionaryIterator *iter) {
  bool found = false;
  Tuple *t;
  for (unsigned i = 0; i < ARRAY_LENGTH(CHOICES); i++) {
    const Choice *choice = &CHOICES[i];
    if ((t = dict_find(iter, *choice->key))) {
      ((uint8_t *)&g_settings)[choice->offset] =
        code_index(t->value->cstring, choice->codes, ARRAY_LENGTH(choice->codes));
      found = true;
    }
  }
  if ((t = dict_find(iter, MESSAGE_KEY_THEME))) {
    g_settings.theme = MIN(tuple_int(t), THEME_COUNT - 1);
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_CLOCK_FONT))) {
    g_settings.clock_font = MIN(tuple_int(t), CLOCK_17_SEGMENTS_ROUNDED);
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_TIME_FORMAT))) {
    g_settings.time_format = t->type == TUPLE_CSTRING && strcmp(t->value->cstring, "auto") == 0 ? 0 : tuple_int(t);
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_UNLIT_SEGMENTS))) {
    g_settings.hide_unlit = tuple_int(t) == 0;
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_GOAL_BARS))) {
    g_settings.hide_goal_bars = tuple_int(t) == 0;
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_STEP_GOAL))) {
    g_settings.step_goal = MAX(1, MIN(tuple_int(t), 60000));
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_ACTIVE_GOAL))) {
    g_settings.active_goal = MAX(1, MIN(tuple_int(t), 1440));
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_WEATHER_ENABLED))) {
    g_settings.weather_enabled = tuple_int(t) != 0;
    found = true;
  }
  if ((t = dict_find(iter, MESSAGE_KEY_REFRESH_MINUTES))) {
    g_settings.refresh_minutes = MAX(15, tuple_int(t));
    found = true;
  }
  if (!found) {
    return false;
  }
  persist_write_data(SETTINGS_PERSIST_KEY, &g_settings, sizeof(g_settings));
  return true;
}
