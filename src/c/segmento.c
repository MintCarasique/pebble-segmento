#include <pebble.h>

#include "face.h"
#include "live.h"
#include "settings.h"
#include "values.h"
#include "weather.h"

static Window *s_window;
static Layer *s_canvas;

static void canvas_update_proc(Layer *layer, GContext *ctx) {
  face_draw(ctx);
}

static void redraw(void) {
  layer_mark_dirty(s_canvas);
}

static void update_time(struct tm *t) {
  values_update_time(shown_time(t));
}

static void refresh_all(void) {
  time_t now = time(NULL);
  update_time(localtime(&now));
  values_update_health();
  values_update_weather();
  values_update_status();
}

// Quiet Time and alarms have no events, so they're checked with the clock
static void tick_handler(struct tm *tick_time, TimeUnits units_changed) {
  update_time(tick_time);
  values_update_weather();
  values_update_status();
  if (units_changed & (HOUR_UNIT | DAY_UNIT)) {
    values_update_health();  // expire old sleep data and reset today's sums
  }
  weather_maybe_request();
  redraw();
}

static void battery_handler(BatteryChargeState charge) {
  values_update_status();
  redraw();
}

static void connection_handler(bool connected) {
  values_update_status();
  if (connected) {
    weather_connection_restored();
  }
  redraw();
}

static void health_handler(HealthEventType event, void *context) {
  if (event == HealthEventMovementUpdate || event == HealthEventSignificantUpdate ||
      event == HealthEventSleepUpdate || event == HealthEventHeartRateUpdate) {
    values_update_health();
    redraw();
  }
}

static void inbox_received_handler(DictionaryIterator *iter, void *context) {
  const bool weather_was_enabled = g_settings.weather_enabled;
  if (settings_apply(iter)) {
    face_load_fonts();  // the clock font may have changed
    if (g_settings.weather_enabled && !weather_was_enabled) {
      // The phone refreshes after saving; don't ask again right away
      weather_mark_requested();
    }
    refresh_all();
    redraw();
  }
  if (weather_receive(iter)) {
    values_update_weather();
    redraw();
  }
}

static void window_load(Window *window) {
  Layer *root = window_get_root_layer(window);
  s_canvas = layer_create(layer_get_bounds(root));
  layer_set_update_proc(s_canvas, canvas_update_proc);
  layer_add_child(root, s_canvas);
}

static void window_unload(Window *window) {
  layer_destroy(s_canvas);
}

static void init(void) {
  settings_load();
  weather_load();
  face_load_fonts();
  refresh_all();

  s_window = window_create();
  window_set_window_handlers(s_window, (WindowHandlers) {
    .load = window_load,
    .unload = window_unload,
  });
  window_stack_push(s_window, true);

  tick_timer_service_subscribe(MINUTE_UNIT, tick_handler);
  battery_state_service_subscribe(battery_handler);
  connection_service_subscribe((ConnectionHandlers) {
    .pebble_app_connection_handler = connection_handler,
  });
  health_service_events_subscribe(health_handler, NULL);

  // The phone fetches weather on its own when the face starts
  weather_mark_requested();
  app_message_register_inbox_received(inbox_received_handler);
#if !defined(SEGMENTO_DEMO)  // screenshots get no live weather or settings
  app_message_open(256, 64);
#endif
}

static void deinit(void) {
  tick_timer_service_unsubscribe();
  battery_state_service_unsubscribe();
  connection_service_unsubscribe();
  health_service_events_unsubscribe();
  app_message_deregister_callbacks();
  window_destroy(s_window);
  face_unload_fonts();
}

int main(void) {
  init();
  app_event_loop();
  deinit();
}
