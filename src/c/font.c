#include "font.h"

#define HEADER_SIZE 8

void font_load(Font *font, uint32_t resource_id) {
  const ResHandle handle = resource_get_handle(resource_id);
  const size_t size = resource_size(handle);
  font->data = malloc(size);
  resource_load(handle, font->data, size);
  font->line_height = font->data[0];
  font->count = font->data[1];
  const uint16_t atlas_w = font->data[2] | font->data[3] << 8;
  font->stride = (atlas_w + 3) / 4;
  font->glyphs = (const Glyph *)(font->data + HEADER_SIZE);
  font->atlas = font->data + HEADER_SIZE + font->count * sizeof(Glyph);
}

void font_unload(Font *font) {
  free(font->data);
  font->data = NULL;
}

// The glyphs are sorted by code point
const Glyph *font_glyph(const Font *font, uint32_t code) {
  int lo = 0, hi = font->count - 1;
  while (lo <= hi) {
    const int mid = (lo + hi) / 2;
    const uint16_t c = font->glyphs[mid].code;
    if (c == code) {
      return &font->glyphs[mid];
    }
    if (c < code) {
      lo = mid + 1;
    } else {
      hi = mid - 1;
    }
  }
  return NULL;
}
