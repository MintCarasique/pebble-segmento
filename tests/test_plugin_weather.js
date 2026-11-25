// Checks src/pkjs/plugin-weather.js without a phone: node tests/test_plugin_weather.js
// The sample properties are shaped like the built-in weather plugin's answer on a real phone
// (Pebble app 2.0.0, November 2026): condition_code in longText, wind in mph, utc_offset.
var assert = require('assert');
var path = require('path');
var pw = require(path.join(__dirname, '..', 'src', 'pkjs', 'plugin-weather.js'));

var now = 1795510000;  // between sunrise and sunset below

function place(id, name, tempC, lat, lon) {
  return {
    weather: { instanceId: id, properties: {
      name: { shortText: { text: name } },
      temperature: { numericValue: { value: tempC, unit: '°C' } },
      condition_code: { longText: { text: 'cloudy' } }
    } },
    saved: { instanceId: id, properties: {
      name: { shortText: { text: name } },
      latitude: { numericValue: { value: lat } },
      longitude: { numericValue: { value: lon } },
      current: { boolean: { value: false } }
    } }
  };
}

// toReading: units, fallbacks, sun times
var full = {
  name: { shortText: { text: 'Kraków' } },
  temperature: { numericValue: { value: 32, unit: '°F' } },
  feels_like: { numericValue: { value: 23, unit: '°F' } },
  high: { numericValue: { value: 35.6, unit: '°F' } },
  condition_code: { longText: { text: 'light_rain' } },
  precipitation: { numericValue: { value: 99, unit: '%' } },
  wind_speed: { numericValue: { value: 13, unit: 'mph' } },
  wind_direction: { numericValue: { value: 268, unit: '°' } },
  humidity: { numericValue: { value: 85, unit: '%' } },
  utc_offset: { numericValue: { value: 60, unit: 'min' } },
  sunrise: { timestamp: { value: 1795500420 } },
  sunset: { timestamp: { value: 1795531560 } },
  daily_low: { series: { start: now - 40000, stepSec: 86400, numericValue: { values: [30.2, 28], unit: '°F' } } }
};
var r = pw.toReading(full, now);
assert.strictEqual(r.city, 'Kraków');
assert.strictEqual(r.tempC, 0);
assert.strictEqual(r.feelsC, -5);
assert.strictEqual(r.highC, 2);
assert.strictEqual(r.lowC, -1);
assert.strictEqual(r.condition, 'light_rain');
assert.strictEqual(r.wmo, 61);
assert.strictEqual(r.windKmh, 20.9);
assert.strictEqual(r.windFromDeg, 268);
assert.strictEqual(r.precipPct, 99);
assert.strictEqual(r.humidityPct, 85);
assert.strictEqual(r.sunriseMin, 7 * 60 + 7);
assert.strictEqual(r.sunsetMin, 15 * 60 + 46);
assert.strictEqual(r.isDay, true);
assert.strictEqual(pw.toReading({ temperature: full.temperature }, now), null);
var bare = pw.toReading({ temperature: { numericValue: { value: -3.44, unit: '°C' } },
  condition_code: { shortText: { text: 'new_kind' } } }, now);
assert.deepStrictEqual([bare.tempC, bare.highC, bare.wmo, bare.sunriseMin, bare.isDay, bare.windKmh],
  [-3.4, -3.4, -1, -1, true, null]);

// pickInstance: the nearest saved place, none far away, else current, else first
var krk = place('krk', 'Kraków', 1, 50.06, 19.94);
var waw = place('waw', 'Warsaw', 2, 52.24, 21.0);
var instances = [krk.weather, waw.weather];
var places = [krk.saved, waw.saved];
assert.strictEqual(pw.pickInstance(instances, places, { lat: 50.05, lon: 19.95 }).instanceId, 'krk');
assert.strictEqual(pw.pickInstance(instances, places, { lat: 52.23, lon: 21.01 }).instanceId, 'waw');
assert.strictEqual(pw.pickInstance(instances, places, { lat: 52.52, lon: 13.4 }), null);  // Berlin
assert.strictEqual(pw.pickInstance(instances, null, { lat: 52.23, lon: 21.01 }).instanceId, 'krk');
var current = JSON.parse(JSON.stringify(places));
current[1].properties.current.boolean.value = true;
assert.strictEqual(pw.pickInstance(instances, current, null).instanceId, 'waw');
assert.strictEqual(pw.pickInstance([], places, null), null);

// request: waits for both sources, falls back on errors, unsubscribes each source once
var subs = {};
var unsubscribed = 0;
var out = [];
function ask(position) {
  pw.request(position, function(reading) { out.push('ok:' + reading.city); },
    function(reason) { out.push('fail:' + reason); });
}
global.Pebble = {};
ask(null);
global.Pebble.subscribeToSource = function(options) {
  subs[options.category + '/' + options.item] = options;
  return { unsubscribe: function() { unsubscribed++; } };
};
ask({ lat: 52.23, lon: 21.01 });
subs['weather/location'].onData({ pluginUuid: 'p', instances: instances });
assert.strictEqual(out.length, 1);  // still waiting for the saved places
subs['preferences/weather_location'].onData({ instances: places });
ask({ lat: 52.52, lon: 13.4 });
subs['preferences/weather_location'].onData({ instances: places });
subs['weather/location'].onData({ pluginUuid: 'p', instances: instances });
ask({ lat: 50.05, lon: 19.95 });
subs['preferences/weather_location'].onError({ code: 'PERMISSION_DENIED' });
subs['weather/location'].onData({ pluginUuid: 'p', instances: instances });
ask(null);
subs['weather/location'].onError({ code: 'PLUGIN_UNAVAILABLE' });
subs['preferences/weather_location'].onData({ instances: places });
assert.deepStrictEqual(out, ['fail:no plugin support in this Pebble app', 'ok:Warsaw',
  'fail:no saved place nearby', 'ok:Kraków', 'fail:PLUGIN_UNAVAILABLE']);
assert.strictEqual(unsubscribed, 8);
console.log('plugin-weather: all checks passed');
process.exit(0);  // the requests' timeout timers would keep node waiting
