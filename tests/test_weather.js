'use strict';
const assert = require('assert');
const fs = require('fs');
const vm = require('vm');
let settings = {}, requests = [], messages = [], events = {}, timers = [];
function XMLHttpRequest() { requests.push(this); }
XMLHttpRequest.prototype.open = function(method, url) { this.url = url; };
XMLHttpRequest.prototype.send = function() {};
function reply(req, data) { req.status = 200; req.responseText = JSON.stringify(data); req.onload(); }
const context = {
  require: name => name === '@rebble/clay' ? function() {} : {},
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
console.log('weather tests passed');
