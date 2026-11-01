#include "canvas.h"

#include "config.h"

static GBitmap *s_fb;
static int16_t s_height;

void canvas_begin(GContext *ctx) {
  s_fb = graphics_capture_frame_buffer(ctx);
  s_height = gbitmap_get_bounds(s_fb).size.h;
}

void canvas_end(GContext *ctx) {
  graphics_release_frame_buffer(ctx, s_fb);
  s_fb = NULL;
}

#if defined(PBL_BW)

// One bit per pixel, leftmost in the lowest bit, and no edges to blend
static inline void blend(const GBitmapDataRowInfo *row, int x, GColor color, uint8_t coverage) {
  if (x < row->min_x || x > row->max_x || coverage < 2) {
    return;
  }
  uint8_t *byte = &row->data[x / 8];
  const uint8_t bit = 1 << (x % 8);
  if (gcolor_equal(color, GColorWhite)) {
    *byte |= bit;
  } else {
    *byte &= ~bit;
  }
}

#else

// coverage: 1..3 of 3; each channel has 4 levels, so the blend is done in those
static inline void blend(const GBitmapDataRowInfo *row, int x, GColor color, uint8_t coverage) {
  if (x < row->min_x || x > row->max_x) {
    return;
  }
  GColor *dst = (GColor *)&row->data[x];
  if (coverage == 3) {
    *dst = color;
    return;
  }
  const uint8_t rest = 3 - coverage;
  GColor out = *dst;
  out.r = (out.r * rest + color.r * coverage + 1) / 3;
  out.g = (out.g * rest + color.g * coverage + 1) / 3;
  out.b = (out.b * rest + color.b * coverage + 1) / 3;
  out.a = 3;
  *dst = out;
}

#endif

void canvas_rect(int x, int y, int w, int h, GColor color) {
  for (int row_y = MAX(y, 0); row_y < MIN(y + h, s_height); row_y++) {
    const GBitmapDataRowInfo row = gbitmap_get_data_row_info(s_fb, row_y);
    for (int px = x; px < x + w; px++) {
      blend(&row, px, color, 3);
    }
  }
}

void canvas_fill(GColor color) {
  for (int y = 0; y < s_height; y++) {
    const GBitmapDataRowInfo row = gbitmap_get_data_row_info(s_fb, y);
#if defined(PBL_BW)
    memset(row.data, gcolor_equal(color, GColorWhite) ? 0xFF : 0x00, row.max_x / 8 + 1);
#else
    memset(row.data + row.min_x, color.argb, row.max_x - row.min_x + 1);
#endif
  }
}

// Reads one UTF-8 character; the fonts have a few accented Latin letters beyond ASCII
static uint32_t next_char(const char **text) {
  const uint8_t *s = (const uint8_t *)*text;
  uint32_t code = *s++;
  if (code >= 0xC0 && (*s & 0xC0) == 0x80) {
    code = (code & 0x1F) << 6 | (*s++ & 0x3F);
  }
  *text = (const char *)s;
  return code;
}

int canvas_text_width(const Font *font, const char *text) {
  int w = 0;
  while (*text) {
    const Glyph *g = font_glyph(font, next_char(&text));
    if (g) {
      w += g->advance;
    }
  }
  return w;
}

static void draw_glyph(const Font *font, const Glyph *g, int x, int y, GColor color) {
  for (int j = 0; j < g->h; j++) {
    const int row_y = y + g->y_offset + j;
    if (row_y < 0 || row_y >= s_height) {
      continue;
    }
    const GBitmapDataRowInfo row = gbitmap_get_data_row_info(s_fb, row_y);
    for (int i = 0; i < g->w; i++) {
      const uint8_t coverage = font_coverage(font, g->x + i, g->y + j);
      if (coverage) {
        blend(&row, x + g->x_offset + i, color, coverage);
      }
    }
  }
}

void canvas_text(const Font *font, const char *text, int x, int y, Align align, bool vcenter, GColor color) {
  if (align != ALIGN_LEFT) {
    const int w = canvas_text_width(font, text);
    x -= align == ALIGN_RIGHT ? w : w / 2;
  }
  if (vcenter) {
    y -= font->line_height / 2;
  }
  while (*text) {
    const Glyph *g = font_glyph(font, next_char(&text));
    if (g) {
      draw_glyph(font, g, x, y, color);
      x += g->advance;
    }
  }
}

// Bounds of the visible pixels; the cells have different empty margins
static void icon_bounds(const Font *font, const Glyph *g, int *x0, int *x1, int *y0, int *y1) {
  *x0 = g->w, *x1 = -1, *y0 = g->h, *y1 = -1;
  for (int j = 0; j < g->h; j++) {
    for (int i = 0; i < g->w; i++) {
      if (font_coverage(font, g->x + i, g->y + j)) {
        *x0 = MIN(*x0, i);
        *x1 = MAX(*x1, i);
        *y0 = MIN(*y0, j);
        *y1 = MAX(*y1, j);
      }
    }
  }
}

GSize canvas_icon_size(const Font *font, char icon) {
  const Glyph *g = font_glyph(font, (uint8_t)icon);
  if (!g) {
    return GSize(0, 0);
  }
  int x0, x1, y0, y1;
  icon_bounds(font, g, &x0, &x1, &y0, &y1);
  return GSize(x1 - x0 + 1, y1 - y0 + 1);
}

GPoint canvas_icon(const Font *font, char icon, int x, int y, Align align, GColor color) {
  const Glyph *g = font_glyph(font, (uint8_t)icon);
  if (!g) {
    return GPoint(x, y);
  }
  int x0, x1, y0, y1;
  icon_bounds(font, g, &x0, &x1, &y0, &y1);
  const GPoint pen = GPoint(x - g->x_offset - (align == ALIGN_RIGHT ? x1 : x0),
                            y - g->y_offset - (y0 + y1) / 2);
  draw_glyph(font, g, pen.x, pen.y, color);
  return pen;
}
