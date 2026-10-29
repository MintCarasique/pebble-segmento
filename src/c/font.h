#pragma once

#include <pebble.h>

// Bitmap fonts converted from the original Segment34 Mk3 fonts by tools/gen_fonts.py:
// a glyph table and a 2-bit coverage atlas (0 = empty .. 3 = full) in one raw resource

typedef struct __attribute__((packed)) {
  uint16_t code;
  uint16_t x, y;  // in the atlas
  uint8_t w, h;
  int8_t x_offset, y_offset;
  uint8_t advance;
  uint8_t reserved;
} Glyph;

typedef struct {
  uint8_t *data;  // the whole resource
  const Glyph *glyphs;
  const uint8_t *atlas;
  uint16_t stride;  // bytes per atlas row
  uint8_t line_height;
  uint8_t count;
} Font;

void font_load(Font *font, uint32_t resource_id);
void font_unload(Font *font);
const Glyph *font_glyph(const Font *font, uint32_t code);

static inline uint8_t font_coverage(const Font *font, int x, int y) {
  return (font->atlas[y * font->stride + x / 4] >> (6 - 2 * (x % 4))) & 3;
}
