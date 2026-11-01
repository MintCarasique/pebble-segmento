#include "face.h"

#include "canvas.h"
#include "config.h"
#include "live.h"
#include "settings.h"
#include "theme.h"
#include "values.h"

// The fonts by role; package.json picks each role's font and size per platform
static Font s_clock, s_label, s_sun, s_small, s_field, s_icons, s_moon;
static uint8_t s_clock_font = 0xFF;

static const uint32_t CLOCK_FONTS[] = {
  [CLOCK_34_SEGMENTS] = RESOURCE_ID_FONT_CLOCK_34,
  [CLOCK_17_SEGMENTS] = RESOURCE_ID_FONT_CLOCK_17,
  [CLOCK_7_SEGMENTS] = RESOURCE_ID_FONT_CLOCK_7,
  [CLOCK_DOTS] = RESOURCE_ID_FONT_CLOCK_DOTS,
  [CLOCK_17_SEGMENTS_ROUNDED] = RESOURCE_ID_FONT_CLOCK_17R,
};

void face_load_fonts(void) {
  if (!s_label.data) {
    font_load(&s_label, RESOURCE_ID_FONT_LABEL);
    font_load(&s_sun, RESOURCE_ID_FONT_SUN);
    font_load(&s_small, RESOURCE_ID_FONT_SMALL);
    font_load(&s_field, RESOURCE_ID_FONT_FIELD);
    font_load(&s_icons, RESOURCE_ID_FONT_ICONS);
    font_load(&s_moon, RESOURCE_ID_FONT_MOON);
  }
  if (g_settings.clock_font != s_clock_font) {
    if (s_clock.data) {
      font_unload(&s_clock);
    }
    s_clock_font = MIN(g_settings.clock_font, CLOCK_17_SEGMENTS_ROUNDED);
    font_load(&s_clock, CLOCK_FONTS[s_clock_font]);
  }
}

void face_unload_fonts(void) {
  Font *fonts[] = { &s_clock, &s_label, &s_sun, &s_small, &s_field, &s_icons, &s_moon };
  for (unsigned i = 0; i < ARRAY_LENGTH(fonts); i++) {
    font_unload(fonts[i]);
  }
  s_clock_font = 0xFF;
}

static GColor color(ThemeColor c) {
  return theme_color(g_settings.theme, c);
}

static void draw_bar(int x, int bottom, int percent, int full_height, ThemeColor c) {
  if (percent < 0) {
    return;
  }
  const int h = (percent * full_height + 50) / 100;
  canvas_rect(x, bottom - h, 3, h, color(c));
}

// The battery level fills its icon in columns: 20 of 7 px, or 15 of 5 in the smaller icon of the
// smaller screens; x and y are its top left corner
#if PBL_DISPLAY_WIDTH < 200
#define BATTERY_COLUMNS 15
#define BATTERY_LEVEL_H 5
#else
#define BATTERY_COLUMNS 20
#define BATTERY_LEVEL_H 7
#endif
static void draw_battery_level(int x, int y) {
  const int lit = (g_values.battery * BATTERY_COLUMNS + 50) / 100;
  const GColor low = PBL_IF_COLOR_ELSE(GColorRed, color(COLOR_DATA));
  canvas_rect(x, y, lit, BATTERY_LEVEL_H, g_values.battery <= LOW_BATTERY_PERCENT ? low : color(COLOR_DATA));
}

static GColor battery_color(void) {
  return PBL_IF_COLOR_ELSE(GColorDarkGray, color(COLOR_DATA));
}

// The original's drawDataField(): label above, unlit "#" cells, the value right-aligned on them
static void draw_field(const FieldText *field, int x, int label_y, int value_y, int digits, int cell_w,
                       const Font *label_font, const Font *value_font) {
  if (!field->label[0] && !field->value[0]) {
    return;
  }
  const int half = (cell_w * digits + 1) / 2;
  if (label_font) {
    canvas_text(label_font, field->label, x - half + 3, label_y, ALIGN_LEFT, false, color(COLOR_FIELD_LABEL));
  }
  if (!g_settings.hide_unlit) {
    char cells[6] = "#####";
    cells[digits] = '\0';
    canvas_text(value_font, cells, x - half + 3, value_y, ALIGN_LEFT, false, color(COLOR_FIELD_BG));
  }
  canvas_text(value_font, field->value, x + half + 3, value_y, ALIGN_RIGHT, false, color(COLOR_DATA));
}

static void draw_clock(int x, int y) {
  if (!g_settings.hide_unlit) {
    canvas_text(&s_clock, g_values.clock_bg, x, y, ALIGN_CENTER, true, color(COLOR_CLOCK_BG));
  }
  canvas_text(&s_clock, g_values.clock, x, y, ALIGN_CENTER, true, color(COLOR_CLOCK));
}

static GColor icon_color(bool active) {
  return color(active ? COLOR_DATA : COLOR_FIELD_BG);
}

#if defined(PBL_PLATFORM_CHALK)

// Time Round: the rows of Round 2 with the smaller fonts and the 45px clock, packed into the
// 180 px circle; the sunrise and sunset go without their labels on either side of the moon
static void draw_layout(void) {
  const int cx = 90, bar_w = 3;
  const int clock_h = s_clock.line_height;
  const int half_clock_w = (canvas_text_width(&s_clock, "#####") + 1) / 2;
  const int cell_w = canvas_text_width(&s_field, "#"), half5 = 5 * cell_w / 2;

  const int moon_c = 16;
  canvas_text(&s_moon, g_values.moon, cx, moon_c, ALIGN_CENTER, true, color(COLOR_MOON));
  canvas_text(&s_sun, g_values.sunrise, cx - 13, moon_c, ALIGN_RIGHT, true, color(COLOR_DATA));
  canvas_text(&s_sun, g_values.sunset, cx + 13, moon_c, ALIGN_LEFT, true, color(COLOR_DATA));

  canvas_text(&s_small, g_values.weather1, cx, 29, ALIGN_CENTER, false, color(COLOR_DATA));
  canvas_text(&s_small, g_values.weather2, cx, 42, ALIGN_CENTER, false, color(COLOR_DATA));

  const int clock_y = 56;
  draw_clock(cx, clock_y + clock_h / 2);
  const int bar_bottom = clock_y + clock_h + 1;
  draw_bar(cx - half_clock_w - bar_w - bar_w, bar_bottom, g_values.bar_left, clock_h, COLOR_BAR_LEFT);
  draw_bar(cx + half_clock_w + bar_w, bar_bottom, g_values.bar_right, clock_h, COLOR_BAR_RIGHT);

  canvas_text(&s_small, g_values.date, cx, 105, ALIGN_CENTER, false, color(COLOR_DATE));

  const int fields_y = 119;
  for (int i = 0; i < 3; i++) {
    draw_field(&g_values.fields[i], cx + (i - 1) * 40, fields_y - 3, fields_y + 9, 3, cell_w, &s_label, &s_field);
  }

  // Steps between Quiet Time and the phone connection, as in the corners of Time 2 (there is no
  // alarm to show, see HAS_ALARM)
  const int steps_y = 145, icon_c = steps_y + s_field.line_height / 2;
  if (!g_settings.hide_unlit) {
    canvas_text(&s_field, "#####", cx - half5 + 3, steps_y, ALIGN_LEFT, false, color(COLOR_FIELD_BG));
  }
  canvas_text(&s_field, g_values.bottom, cx + half5 + 3, steps_y, ALIGN_RIGHT, false, color(COLOR_DATA));
  canvas_icon(&s_icons, 'D', cx - half5 - 3, icon_c, ALIGN_RIGHT, icon_color(g_values.quiet));
  canvas_icon(&s_icons, g_values.connected ? 'L' : 'M', cx + half5 + 5, icon_c, ALIGN_LEFT,
              icon_color(!g_values.connected));

  const int battery_w = canvas_icon_size(&s_icons, 'B').w;
  const GPoint battery = canvas_icon(&s_icons, 'B', cx - battery_w / 2, 167, ALIGN_LEFT, battery_color());
  draw_battery_level(battery.x + 2, battery.y + 4);
}

#elif defined(PBL_ROUND)

// Segment34View.mc with the Round260 constants and the default settings
static void draw_layout(void) {
  const int center_x = 130, center_y = 130, margin_y = 5, margin_x = 13, half_margin_y = 2;
  const int label_h = 8, tiny_h = 10, small_h = 13, above_line2_adj = 5;
  const int base_x = 131, base_y = center_y - small_h, half_clock_h = 40, half_clock_w = 115;
  const int label_margin = 6, large_h = 20, large_w = 18, bottom_w = 18, bar_w = 3;

  const int yn1 = base_y - half_clock_h - margin_y - small_h;
  const int yn2 = yn1 - margin_y - small_h;
  const int yn3 = yn2 - margin_y - label_h - tiny_h - half_margin_y - above_line2_adj;

  // Sunrise, moon, sunset
  const int offset = 20, top_h = label_h + half_margin_y;
  canvas_text(&s_label, "RISE:", center_x - offset, yn3, ALIGN_RIGHT, false, color(COLOR_FIELD_LABEL));
  canvas_text(&s_label, "SET:", center_x + offset, yn3, ALIGN_LEFT, false, color(COLOR_FIELD_LABEL));
  canvas_text(&s_sun, g_values.sunrise, center_x - offset, yn3 + top_h, ALIGN_RIGHT, false, color(COLOR_DATA));
  canvas_text(&s_sun, g_values.sunset, center_x + offset, yn3 + top_h, ALIGN_LEFT, false, color(COLOR_DATA));
  canvas_text(&s_moon, g_values.moon, center_x, yn3 + (top_h + tiny_h) / 2 + 2, ALIGN_CENTER, true, color(COLOR_MOON));

  canvas_text(&s_small, g_values.weather1, center_x, yn2, ALIGN_CENTER, false, color(COLOR_DATA));
  canvas_text(&s_small, g_values.weather2, center_x, yn1, ALIGN_CENTER, false, color(COLOR_DATA));

  draw_clock(base_x, base_y);
  const int bar_bottom = base_y + half_clock_h + 1;
  draw_bar(center_x - half_clock_w - bar_w - bar_w, bar_bottom, g_values.bar_left, 2 * half_clock_h, COLOR_BAR_LEFT);
  draw_bar(center_x + half_clock_w + bar_w, bar_bottom, g_values.bar_right, 2 * half_clock_h, COLOR_BAR_RIGHT);

  const int y1 = base_y + half_clock_h + margin_y;
  canvas_text(&s_small, g_values.date, base_x, y1, ALIGN_CENTER, false, color(COLOR_DATE));

  // Three fields spread over the chord of the circle at their bottom edge:
  // sqrt(130^2 - (214 - 130)^2) * 2 + 5 = 203.4 px from x = 28, split 3-3-3
  const int y2 = y1 + small_h + margin_y;
  const int y3 = y2 + label_h + label_margin + large_h;
  static const int16_t FIELD_X[] = { 62, 130, 198 };
  for (int i = 0; i < 3; i++) {
    draw_field(&g_values.fields[i], FIELD_X[i], y2, y2 + label_h + label_margin, 3, large_w, &s_label, &s_field);
  }

  // Steps with the alarm on the left; Quiet Time on the right, or a lost phone connection
  const int bottom_y = y3 + half_margin_y + 2, half5 = bottom_w * 5 / 2;
  if (!g_settings.hide_unlit) {
    canvas_text(&s_field, "#####", center_x - half5 + 3, bottom_y, ALIGN_LEFT, false, color(COLOR_FIELD_BG));
  }
  canvas_text(&s_field, g_values.bottom, center_x + half5 + 3, bottom_y, ALIGN_RIGHT, false, color(COLOR_DATA));
  const int icon_y = bottom_y + large_h / 2 + 3;
  canvas_text(&s_icons, "A", center_x - half5 - margin_x / 2, icon_y, ALIGN_RIGHT, true, icon_color(g_values.alarm));
  const int right_x = center_x + half5 + margin_x / 2 - 2;
  if (!g_values.connected) {
    canvas_text(&s_icons, "M", right_x, icon_y, ALIGN_LEFT, true, color(COLOR_DATA));
  } else {
    canvas_text(&s_icons, "D", right_x, icon_y, ALIGN_LEFT, true, icon_color(g_values.quiet));
  }

  const int battery_y = 260 - 20;
  canvas_text(&s_icons, "B", center_x, battery_y, ALIGN_CENTER, false, battery_color());
  draw_battery_level(center_x - 11, battery_y + 6);
}

#else

// An icon in a corner of the screen, its visible pixels 4 px from both edges
static GPoint corner_icon(char icon, bool right, bool bottom, GColor c) {
  const int inset = 4;
  const GSize size = canvas_icon_size(&s_icons, icon);
  const int top = bottom ? PBL_DISPLAY_HEIGHT - inset - size.h : inset;
  return canvas_icon(&s_icons, icon, right ? PBL_DISPLAY_WIDTH - 1 - inset : inset, top + (size.h - 1) / 2,
                     right ? ALIGN_RIGHT : ALIGN_LEFT, c);
}

// Time 2 and the 144 x 168 watches: the same rows spread over the screen with equal gaps, the
// sun and moon grouped as on the round face, status icons in the corners: on the top and bottom
// rows of Time 2, in the very corners of the smaller screen
static void draw_layout(void) {
  const int w = PBL_DISPLAY_WIDTH, h = PBL_DISPLAY_HEIGHT;
  const int cx = w / 2, bar_w = 3, edge = 5, inset = 4;
  const int small_h = s_small.line_height, field_h = s_field.line_height;
  const int cell_w = canvas_text_width(&s_field, "#"), half5 = 5 * cell_w / 2;
  const bool corners = w < 200;
  const int sun_offset = corners ? 14 : 16;
  const int clock_h = s_clock.line_height;
  const int half_clock_w = (canvas_text_width(&s_clock, "#####") + 1) / 2;

  // Row heights, and their tops with the 4 px margins and the leftover split into six gaps
  const int16_t rows[] = { 20, small_h, small_h, clock_h, small_h, 5 + 4 + field_h, 20 };
  int16_t top[ARRAY_LENGTH(rows)];
  int used = 0;
  for (unsigned i = 0; i < ARRAY_LENGTH(rows); i++) {
    used += rows[i];
  }
  const int spare = h - 2 * 4 - used, gaps = ARRAY_LENGTH(rows) - 1;
  int above = 0;
  for (unsigned i = 0; i < ARRAY_LENGTH(rows); i++) {
    top[i] = 4 + above + (2 * i * spare + gaps) / (2 * gaps);  // rounded share of the gaps
    above += rows[i];
  }

  // Sunrise, moon, sunset; Quiet Time and the phone connection in the corners
  const int top_c = top[0] + 10;
  canvas_text(&s_label, "RISE:", cx - sun_offset, top[0] - 1, ALIGN_RIGHT, false, color(COLOR_FIELD_LABEL));
  canvas_text(&s_sun, g_values.sunrise, cx - sun_offset, top[0] + 6, ALIGN_RIGHT, false, color(COLOR_DATA));
  canvas_text(&s_label, "SET:", cx + sun_offset, top[0] - 1, ALIGN_LEFT, false, color(COLOR_FIELD_LABEL));
  canvas_text(&s_sun, g_values.sunset, cx + sun_offset, top[0] + 6, ALIGN_LEFT, false, color(COLOR_DATA));
  canvas_text(&s_moon, g_values.moon, cx, top_c, ALIGN_CENTER, true, color(COLOR_MOON));
  const char phone = g_values.connected ? 'L' : 'M';
  if (corners) {
    corner_icon('D', false, false, icon_color(g_values.quiet));
    corner_icon(phone, true, false, icon_color(!g_values.connected));
  } else {
    canvas_icon(&s_icons, 'D', inset, top_c, ALIGN_LEFT, icon_color(g_values.quiet));
    canvas_icon(&s_icons, phone, w - 1 - inset, top_c, ALIGN_RIGHT, icon_color(!g_values.connected));
  }

  canvas_text(&s_small, g_values.weather1, cx, top[1], ALIGN_CENTER, false, color(COLOR_DATA));
  canvas_text(&s_small, g_values.weather2, cx, top[2], ALIGN_CENTER, false, color(COLOR_DATA));

  draw_clock(cx, top[3] + clock_h / 2);
  const int bar_bottom = top[3] + clock_h + 1;
  draw_bar(cx - half_clock_w - bar_w - bar_w, bar_bottom, g_values.bar_left, clock_h, COLOR_BAR_LEFT);
  draw_bar(cx + half_clock_w + bar_w, bar_bottom, g_values.bar_right, clock_h, COLOR_BAR_RIGHT);

  canvas_text(&s_small, g_values.date, cx, top[4], ALIGN_CENTER, false, color(COLOR_DATE));

  // The fields edge to edge, as the original's 3-3-3-3 layout on Time 2
  const int data_w = w - 2 * edge;
  for (int i = 0; i < FIELD_COUNT; i++) {
    const int x = edge + ((2 * i + 1) * data_w + FIELD_COUNT) / (2 * FIELD_COUNT);  // rounded middles
    draw_field(&g_values.fields[i], x, top[5] - 3, top[5] + 9, 3, cell_w, &s_label, &s_field);
  }

  // Battery, steps, alarm: on one centre line that mirrors the top one
  const int bottom_c = h - 1 - top_c, steps_y = bottom_c - field_h / 2;
  if (!g_settings.hide_unlit) {
    canvas_text(&s_field, "#####", cx - half5 + 3, steps_y, ALIGN_LEFT, false, color(COLOR_FIELD_BG));
  }
  canvas_text(&s_field, g_values.bottom, cx + half5 + 3, steps_y, ALIGN_RIGHT, false, color(COLOR_DATA));
  if (corners) {
    const GPoint battery = corner_icon('B', false, true, battery_color());
    draw_battery_level(battery.x + 2, battery.y + 4);
  } else {
    const GPoint battery = canvas_icon(&s_icons, 'B', inset, bottom_c, ALIGN_LEFT, battery_color());
    draw_battery_level(battery.x + 3, battery.y + 6);
  }
  if (HAS_ALARM && corners) {
    corner_icon('A', true, true, icon_color(g_values.alarm));
  } else if (HAS_ALARM) {
    canvas_icon(&s_icons, 'A', w - 1 - inset, bottom_c, ALIGN_RIGHT, icon_color(g_values.alarm));
  }
}

#endif

void face_draw(GContext *ctx) {
  canvas_begin(ctx);
  canvas_fill(color(COLOR_BG));
  draw_layout();
  canvas_end(ctx);
}
