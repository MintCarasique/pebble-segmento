#pragma once

#include <pebble.h>

// What a data field shows; only what Pebble Health can tell
typedef enum {
  FIELD_NONE,
  FIELD_STEPS,
  FIELD_DISTANCE,
  FIELD_ACTIVE_MIN,       // today
  FIELD_ACTIVE_MIN_WEEK,  // the last 7 days
  FIELD_SLEEP,            // hours in the most recent completed night of sleep
  FIELD_HEART_RATE,       // Time 2 only, Round 2 has no sensor
  FIELD_CALORIES,         // active and resting, today
} FieldType;

// The original's clock fonts, in its settings order
typedef enum {
  CLOCK_34_SEGMENTS,
  CLOCK_17_SEGMENTS,
  CLOCK_7_SEGMENTS,
  CLOCK_DOTS,
  CLOCK_17_SEGMENTS_ROUNDED,
} ClockFont;

typedef enum {
  WIND_MS,
  WIND_KMH,
  WIND_MPH,
  WIND_KNOTS,
  WIND_BEAUFORT,
} WindUnit;

typedef enum {
  DISTANCE_AUTO,  // as Pebble Health shows it
  DISTANCE_KM,
  DISTANCE_MI,
} DistanceUnit;

// Time 2 has room for four fields under the date, the other watches for three
#if defined(PBL_PLATFORM_EMERY)
#define FIELD_COUNT 4
#else
#define FIELD_COUNT 3
#endif

typedef struct {
  uint8_t theme;
  uint8_t clock_font;     // ClockFont
  uint8_t time_format;    // 0 = same as watch, 12 or 24
  bool hide_unlit;        // the unlit segments behind the clock and the values
  uint8_t fields[4];      // FieldType, the fourth only on Time 2
  uint8_t bottom_field;   // FieldType
  bool hide_goal_bars;
  uint16_t step_goal;
  uint16_t active_goal;   // minutes a day
  bool fahrenheit;
  uint8_t wind_unit;      // WindUnit
  uint8_t distance_unit;  // DistanceUnit
  bool southern;          // the moon phase is mirrored
  bool weather_enabled;
  uint16_t refresh_minutes;  // new fields go last: older saved settings are shorter
} Settings;

extern Settings g_settings;

void settings_load(void);
// Takes whatever settings the phone sent and saves them; false if there were none
bool settings_apply(DictionaryIterator *iter);

bool use_24h_clock(void);
bool use_miles(void);

// The phone sends numbers in whatever width fits them, and Clay sends selects as strings
int32_t tuple_int(const Tuple *t);
