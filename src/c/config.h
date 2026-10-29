#pragma once

// Storage keys and limits

#define SETTINGS_PERSIST_KEY 1
#define WEATHER_PERSIST_KEY 2
#define WEATHER_MIN_STALE_S (3 * 60 * 60)  // older weather is hidden
#define LOW_BATTERY_PERCENT 15             // the battery level turns red, as in the original

#ifndef MAX
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#endif
#ifndef MIN
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#endif
