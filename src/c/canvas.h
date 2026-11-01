#pragma once

#include <pebble.h>

#include "font.h"

// Drawing straight into the framebuffer, as the original does on Garmin's 64-color screens:
// glyph edges are blended with whatever is already there (so a digit's edge blends with the
// unlit segments under it) and rounded to the nearest color the screen has

typedef enum {
  ALIGN_LEFT,
  ALIGN_CENTER,
  ALIGN_RIGHT,
} Align;

// Everything else must be called between these two
void canvas_begin(GContext *ctx);
void canvas_end(GContext *ctx);

void canvas_fill(GColor color);
void canvas_rect(int x, int y, int w, int h, GColor color);

int canvas_text_width(const Font *font, const char *text);
// Garmin's drawText: y is the top of the line, or its middle with vcenter
void canvas_text(const Font *font, const char *text, int x, int y, Align align, bool vcenter, GColor color);
// Draws an icon so its visible pixels start at x (ALIGN_LEFT) or end at x (ALIGN_RIGHT) and
// are centred on y; returns the pen position it used
GPoint canvas_icon(const Font *font, char icon, int x, int y, Align align, GColor color);
// Size of an icon's visible pixels
GSize canvas_icon_size(const Font *font, char icon);
