#pragma once

#include <pebble.h>

// The two layouts from mockup/index.html: Round 2 follows the original's Round260 geometry
// (fenix 7), Time 2 is laid out for its rectangular screen

void face_load_fonts(void);  // again after the clock font setting changes
void face_unload_fonts(void);
void face_draw(GContext *ctx);
