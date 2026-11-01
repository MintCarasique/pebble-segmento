#pragma once

// Storage keys and limits

#define SETTINGS_PERSIST_KEY 1
#define WEATHER_PERSIST_KEY 2
#define WEATHER_MIN_STALE_S (3 * 60 * 60)  // older weather is hidden
#define LOW_BATTERY_PERCENT 15             // the battery level turns red, as in the original

// Characters of the small LED font that fit across the screen: on the first weather line, which
// runs higher on the round watches, and on the second one and the date. Time and Time Round
// have the font shrunk from 12 px a character (a 3 px gap included) to 9 (2 px).
#if defined(PBL_PLATFORM_BASALT) || defined(PBL_PLATFORM_CHALK)
#define SMALL_ADVANCE 9
#define SMALL_GAP 2
#else
#define SMALL_ADVANCE 12
#define SMALL_GAP 3
#endif
#if defined(PBL_PLATFORM_GABBRO)
#define WEATHER1_WIDTH 189  // the chord of the circle at that line
#define LINE_WIDTH 217
#elif defined(PBL_PLATFORM_CHALK)
#define WEATHER1_WIDTH 132
#define LINE_WIDTH 150
#else
#define WEATHER1_WIDTH PBL_DISPLAY_WIDTH
#define LINE_WIDTH PBL_DISPLAY_WIDTH
#endif
#define WEATHER1_CHARS ((WEATHER1_WIDTH + SMALL_GAP) / SMALL_ADVANCE)
#define LINE_CHARS ((LINE_WIDTH + SMALL_GAP) / SMALL_ADVANCE)

#ifndef MAX
#define MAX(a, b) ((a) > (b) ? (a) : (b))
#endif
#ifndef MIN
#define MIN(a, b) ((a) < (b) ? (a) : (b))
#endif
