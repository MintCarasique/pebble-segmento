#include "weather.h"

#include "config.h"
#include "settings.h"

typedef struct {
  int16_t temp;      // tenths of a degree Celsius
  int16_t wind;      // tenths of m/s
  int16_t wind_dir;  // degrees the wind comes from, -1 if unknown
  int16_t precip;    // chance of precipitation this hour, percent
  int16_t code;      // WMO weather interpretation code
  int16_t sunrise, sunset;  // minutes after midnight in the place's time zone, -1 if unknown
  time_t updated;
} Weather;

static Weather s_weather = { .sunrise = -1, .sunset = -1 };
static time_t s_weather_requested;

void weather_load(void) {
#if defined(SEGMENTO_DEMO)
  // The mockup's sample: -3°C, 12 m/s from the north-east, 65%, slight snow
  s_weather = (Weather) {
    .temp = -30, .wind = 120, .wind_dir = 45, .precip = 65, .code = 71,
    .sunrise = 7 * 60 + 42, .sunset = 16 * 60 + 51, .updated = time(NULL),
  };
#else
  if (persist_get_size(WEATHER_PERSIST_KEY) == (int)sizeof(s_weather)) {
    persist_read_data(WEATHER_PERSIST_KEY, &s_weather, sizeof(s_weather));
  }
#endif
}

void weather_mark_requested(void) {
  s_weather_requested = time(NULL);
}

static time_t weather_refresh_s(void) {
  return g_settings.refresh_minutes * 60;
}

bool weather_is_fresh(void) {
  const time_t stale = MAX(WEATHER_MIN_STALE_S, 3 * weather_refresh_s());
  return g_settings.weather_enabled && s_weather.updated > 0 && time(NULL) - s_weather.updated < stale;
}

// Sunrise and sunset move by a few minutes a day, so older weather still tells them well enough
#define SUN_TIMES_MAX_AGE_S (3 * SECONDS_PER_DAY)

void weather_sun_times(int16_t *sunrise, int16_t *sunset) {
  const bool known = s_weather.updated > 0 && time(NULL) - s_weather.updated <= SUN_TIMES_MAX_AGE_S;
  *sunrise = known ? s_weather.sunrise : -1;
  *sunset = known ? s_weather.sunset : -1;
}

// Rounds half away from zero, as Monkey C's Math.round does for the original's values
static int div_round(int value, int divisor) {
  return (value >= 0 ? value + divisor / 2 : value - divisor / 2) / divisor;
}

static int temperature(void) {
  return div_round(g_settings.fahrenheit ? s_weather.temp * 9 / 5 + 320 : s_weather.temp, 10);
}

// Upper limits of the Beaufort scale in tenths of m/s, as in the original's formatWindSpeed
static const int16_t BEAUFORT[] = { 5, 15, 33, 55, 79, 107, 138, 171, 207, 244, 284, 326 };

static int wind_speed(void) {
  const int tenths = s_weather.wind;
  switch (g_settings.wind_unit) {
    case WIND_KMH: return div_round(tenths * 36, 100);
    case WIND_MPH: return div_round(tenths * 2237, 10000);
    case WIND_KNOTS: return div_round(tenths * 1944, 10000);
    case WIND_BEAUFORT: {
      int force = 0;
      while (force < (int)ARRAY_LENGTH(BEAUFORT) && tenths >= BEAUFORT[force]) {
        force++;
      }
      return force;
    }
    default: return div_round(tenths, 10);
  }
}

// A shorter name where the original's doesn't fit on the line
static const char *fit(const char *name, const char *short_name) {
  return strlen(name) <= LINE_CHARS ? name : short_name;
}

// The original's condition names for the Garmin conditions it maps Open-Meteo's codes to
static const char *condition(int code) {
  switch (code) {
    case 0: return "CLEAR";
    case 1: case 2: return fit("PARTLY CLOUDY", "SOME CLOUDS");
    case 3: return "CLOUDY";
    case 45: case 48: return "FOG";
    case 51: case 53: case 61: return "LIGHT RAIN";
    case 55: case 63: return "RAIN";
    case 56: case 57: case 66: case 67: return fit("FREEZING RAIN", "ICY RAIN");
    case 65: case 82: return "HEAVY RAIN";
    case 71: case 77: return "LIGHT SNOW";
    case 73: return "SNOW";
    case 75: return "HEAVY SNOW";
    case 80: case 81: return fit("SCATTERED SHOWERS", "SHOWERS");
    case 85: case 86: return fit("HEAVY SHOWERS", "HVY SHOWERS");
    case 95: case 96: case 99: return fit("THUNDERSTORMS", "T-STORMS");
    default: return "UNKNOWN";
  }
}

void weather_format_lines(char *line1, size_t size1, char *line2, size_t size2) {
  line1[0] = line2[0] = '\0';
  if (!weather_is_fresh()) {
    return;
  }
  // The small LED font has arrows at 'a'..'h', pointing where the wind blows, and a rain cloud at
  // '*' (added in tools/gen_fonts.py)
  char bearing[2] = "";
  if (s_weather.wind_dir >= 0) {
    bearing[0] = 'a' + ((s_weather.wind_dir + 180) * 2 + 45) / 90 % 8;
  }
  char precip[8] = "";
  if (s_weather.precip >= 0) {
    snprintf(precip, sizeof(precip), " *%d%%", s_weather.precip);
  }
  const char unit = g_settings.fahrenheit ? 'F' : 'C';
  snprintf(line1, size1, "%d%c %s%d%s", temperature(), unit, bearing, wind_speed(), precip);
  if (strlen(line1) > WEATHER1_CHARS) {
    // The arrow and the rain cloud keep the values apart without the spaces
    snprintf(line1, size1, "%d%c%s%d%s", temperature(), unit, bearing, wind_speed(),
             precip[0] ? precip + 1 : precip);
  }
  snprintf(line2, size2, "%s", condition(s_weather.code));
}

static void request_weather(void) {
  DictionaryIterator *out;
  if (app_message_outbox_begin(&out) != APP_MSG_OK) {
    return;
  }
  dict_write_uint8(out, MESSAGE_KEY_REQUEST_WEATHER, 1);
  if (app_message_outbox_send() == APP_MSG_OK) {
    s_weather_requested = time(NULL);
  }
}

#define WEATHER_RETRY_S (5 * 60)
void weather_maybe_request(void) {
  const time_t now = time(NULL);
  if (g_settings.weather_enabled && now - s_weather.updated >= weather_refresh_s() &&
      now - s_weather_requested >= WEATHER_RETRY_S) {
    request_weather();
  }
}

void weather_connection_restored(void) {
  s_weather_requested = 0;
  weather_maybe_request();
}

static int16_t find_int(DictionaryIterator *iter, uint32_t key, int16_t fallback) {
  Tuple *t = dict_find(iter, key);
  return t ? tuple_int(t) : fallback;
}

bool weather_receive(DictionaryIterator *iter) {
  Tuple *temp = dict_find(iter, MESSAGE_KEY_TEMP);
  Tuple *code = dict_find(iter, MESSAGE_KEY_CODE);
  if (!temp || !code) {
    return false;
  }
  s_weather.temp = tuple_int(temp);
  s_weather.code = tuple_int(code);
  s_weather.wind = find_int(iter, MESSAGE_KEY_WIND, 0);
  s_weather.wind_dir = find_int(iter, MESSAGE_KEY_WIND_DIR, -1);
  s_weather.precip = find_int(iter, MESSAGE_KEY_PRECIP, -1);
  s_weather.sunrise = find_int(iter, MESSAGE_KEY_SUNRISE, -1);
  s_weather.sunset = find_int(iter, MESSAGE_KEY_SUNSET, -1);
  s_weather.updated = time(NULL);
  persist_write_data(WEATHER_PERSIST_KEY, &s_weather, sizeof(s_weather));
  return true;
}
