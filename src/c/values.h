#pragma once

#include <pebble.h>

#include "settings.h"

// Everything the face shows, as text in the original's formats

typedef struct {
  char label[8];
  char value[12];
} FieldText;

typedef struct {
  char clock[8];
  const char *clock_bg;  // the unlit cells behind the clock
  char sunrise[8], sunset[8];
  char moon[2];          // a glyph of the moon font
  char weather1[24], weather2[24];
  char date[20];
  FieldText fields[4];
  char bottom[12];
  int8_t bar_left, bar_right;  // percent of the step and active-minute goals, -1 hidden
  uint8_t battery;
  bool alarm, quiet, connected;
} Values;

extern Values g_values;

void values_update_time(struct tm *t);  // clock, date and moon
void values_update_health(void);
void values_update_weather(void);
void values_update_status(void);
