'use strict';
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
let settings = {}, requests = [], messages = [], events = {}, timers = [];
// Without a plugin answer the weather comes from Open-Meteo; pluginAnswers queues readings
let pluginAnswers = [], pluginPositions = [];
const pluginWeather = {request: (position, onReading, onFail) => {
  pluginPositions.push(position);
  const reading = pluginAnswers.shift();
  if (reading) onReading(reading); else onFail('no plugin in test');
}};
function XMLHttpRequest() { requests.push(this); }
XMLHttpRequest.prototype.open = function(method, url) { this.url = url; };
XMLHttpRequest.prototype.send = function() {};
function reply(req, data) { req.status = 200; req.responseText = JSON.stringify(data); req.onload(); }
const context = {
  require: name => name === '@rebble/clay' ? function() {} :
    name === './plugin-weather' ? pluginWeather : {},
  localStorage: {getItem: () => JSON.stringify(settings)},
  Pebble: {addEventListener: (name, fn) => events[name] = fn,
           sendAppMessage: (message, success) => { messages.push(message); if (success) success(); }},
  XMLHttpRequest, navigator: {geolocation: {getCurrentPosition: cb => cb({coords: {latitude: 1, longitude: 2}})}},
  setTimeout: fn => timers.push(fn), console, isFinite
};
vm.createContext(context);
vm.runInContext(fs.readFileSync('src/pkjs/index.js', 'utf8'), context);
const weather = (temp, probability) => ({current: {temperature_2m: temp, wind_speed_10m: 2,
 wind_direction_10m: 0, weather_code: 0}, hourly: {precipitation_probability: [probability]},
 daily: {sunrise: ['2026-01-01T07:00'], sunset: ['2026-01-01T16:00']}});
context.fetchWeather(); context.fetchWeather();
reply(requests[1], weather(8, null));
reply(requests[0], weather(2, 90));
assert.strictEqual(messages.length, 1);
assert.strictEqual(messages[0].TEMP, 80);
assert.strictEqual(messages[0].PRECIP, -1);
context.fetchWeather(); reply(requests[2], weather(3, 0));
assert.strictEqual(messages[1].PRECIP, 0);
context.fetchWeather(); settings.WEATHER_ENABLED = false; context.fetchWeather();
reply(requests[3], weather(4, 30)); assert.strictEqual(messages.length, 2);
settings = {LOCATION_MODE: 'manual', CITY_NAME: 'Warsaw'};
context.fetchWeather(); let city = requests[4];
settings.CITY_NAME = 'Berlin'; context.fetchWeather(); let city2 = requests[5];
reply(city, {results: [{latitude: 1, longitude: 2}]}); assert.strictEqual(requests.length, 6);
reply(city2, {results: [{latitude: 3, longitude: 4}]}); assert.strictEqual(requests.length, 7);
reply(requests[6], weather(5, 25)); assert.strictEqual(messages[2].TEMP, 50);
// The plugin answers for the phone's location, converted to the Open-Meteo keys
settings = {};
pluginAnswers.push({tempC: -2.5, wmo: 61, windKmh: 36, windFromDeg: 270, precipPct: null,
                    sunriseMin: 420, sunsetMin: 960});
context.fetchWeather();
assert.strictEqual(requests.length, 7);
assert.deepStrictEqual(Object.assign({}, pluginPositions[pluginPositions.length - 1]), {lat: 1, lon: 2});
assert.deepStrictEqual(Object.assign({}, messages[3]), {TEMP: -25, CODE: 61, WIND: 100,
  WIND_DIR: 270, PRECIP: -1, SUNRISE: 420, SUNSET: 960});
pluginAnswers.push({tempC: 1, wmo: -1, windKmh: null, windFromDeg: null, precipPct: 40,
                    sunriseMin: -1, sunsetMin: -1});
context.navigator.geolocation.getCurrentPosition = (ok, fail) => fail({message: 'denied'});
context.fetchWeather();
assert.strictEqual(pluginPositions[pluginPositions.length - 1], null);
assert.strictEqual(messages[4].WIND, 0); assert.strictEqual(messages[4].WIND_DIR, -1);
assert.strictEqual(messages[4].PRECIP, 40);
// A fixed city never asks the plugin
const asked = pluginPositions.length;
settings = {LOCATION_MODE: 'manual', CITY_NAME: 'Oslo'}; context.fetchWeather();
assert.strictEqual(pluginPositions.length, asked); assert.strictEqual(requests.length, 8);
console.log('weather tests passed');
