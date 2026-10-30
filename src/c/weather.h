#pragma once

#include <pebble.h>

void weather_load(void);
// Takes the weather the phone sent; false if the message had none
bool weather_receive(DictionaryIterator *iter);
bool weather_is_fresh(void);  // shown at all: turned on and recent enough
void weather_maybe_request(void);
void weather_connection_restored(void);
void weather_mark_requested(void);  // the phone is fetching already, don't ask for a while

// The two lines above the clock, in the original's default formats: "t w p" (temperature,
// wind direction and speed, chance of precipitation) and "c" (condition)
void weather_format_lines(char *line1, size_t size1, char *line2, size_t size2);
// Today's sunrise and sunset in minutes after midnight, -1 if unknown
void weather_sun_times(int16_t *sunrise, int16_t *sunset);
