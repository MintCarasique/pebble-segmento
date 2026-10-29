#pragma once

#include <pebble.h>

// The original's MIP color themes: Garmin's MIP screens have the same 64 colors as Pebble

typedef enum {
  COLOR_BG,
  COLOR_CLOCK,
  COLOR_CLOCK_BG,   // unlit clock segments
  COLOR_OUTLINE,
  COLOR_DATA,       // values
  COLOR_FIELD_BG,   // unlit data segments, and inactive icons
  COLOR_FIELD_LABEL,
  COLOR_DATE,
  COLOR_DATE_DIM,
  COLOR_NOTIF,
  COLOR_BAR_LEFT,   // the original's stress bar
  COLOR_BAR_RIGHT,  // the original's body battery bar
  COLOR_MOON,
  THEME_COLOR_COUNT,
} ThemeColor;

#define THEME_COUNT 24
#define THEME_DEFAULT 8  // Orange on teal, the original's default

GColor theme_color(uint8_t theme, ThemeColor color);
