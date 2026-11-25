// Sends the watch the weather, which asks for a refresh on its own schedule. For the phone's
// location it comes from the user's weather plugin (Pebble app 2.0+), else from Open-Meteo (no
// API key needed); a fixed city from the settings always goes to Open-Meteo, since plugins only
// know the places saved in the Pebble app.

var Clay = require('@rebble/clay');
var clayConfig = require('./config');
var messageKeys = require('message_keys');
var pluginWeather = require('./plugin-weather');
var clay = null;
var weatherRequestId = 0;

// Where the weather comes from only matters here
var PHONE_ONLY_SETTINGS = ['LOCATION_MODE', 'CITY_NAME'];

function getSettings() {
  try {
    return JSON.parse(localStorage.getItem('clay-settings')) || {};
  } catch (e) {
    return {};
  }
}

function isRound2() {
  var info = Pebble.getActiveWatchInfo && Pebble.getActiveWatchInfo();
  return info && info.platform === 'gabbro';
}

// Round 2 has three fields and no heart rate sensor, so its page leaves those out
function configForWatch() {
  if (!isRound2()) {
    return clayConfig;
  }
  var config = JSON.parse(JSON.stringify(clayConfig));
  var defaults = { FIELD_2: 'sleep', FIELD_3: 'active_week' };
  config.forEach(function(section) {
    section.items = (section.items || []).filter(function(item) {
      return item.messageKey !== 'FIELD_4';
    });
    section.items.forEach(function(item) {
      if (/^FIELD_/.test(item.messageKey || '')) {
        item.options = item.options.filter(function(option) { return option.value !== 'heart'; });
        if (defaults[item.messageKey]) {
          item.defaultValue = defaults[item.messageKey];
        }
      }
    });
  });
  return config;
}

function getJson(url, onSuccess, onError) {
  var xhr = new XMLHttpRequest();
  xhr.onload = function() {
    if (xhr.status >= 200 && xhr.status < 300) {
      try {
        onSuccess(JSON.parse(xhr.responseText));
      } catch (e) {
        onError(e);
      }
    } else {
      onError(new Error('HTTP ' + xhr.status + ' for ' + url));
    }
  };
  xhr.onerror = function() {
    onError(new Error('Network error for ' + url));
  };
  xhr.ontimeout = function() {
    onError(new Error('Timed out: ' + url));
  };
  xhr.open('GET', url);
  xhr.timeout = 15000;  // the watch asks again on its next refresh
  xhr.send();
}

// "2026-10-28T06:41" in the place's own time zone -> minutes after midnight
function minutesOfDay(isoTime) {
  var time = (isoTime || '').split('T')[1] || '';
  var parts = time.split(':');
  return parts.length < 2 ? -1 : parseInt(parts[0], 10) * 60 + parseInt(parts[1], 10);
}

function sendWeather(weather) {
  var hourly = weather.hourly || {};
  var probability = (hourly.precipitation_probability || [])[0];
  var message = {
    TEMP: Math.round(weather.current.temperature_2m * 10),      // tenths of °C
    WIND: Math.round(weather.current.wind_speed_10m * 10),      // tenths of m/s
    WIND_DIR: Math.round(weather.current.wind_direction_10m),   // where it comes from
    PRECIP: typeof probability === 'number' && isFinite(probability) ? Math.round(probability) : -1,
    CODE: weather.current.weather_code,
    SUNRISE: minutesOfDay(weather.daily.sunrise[0]),
    SUNSET: minutesOfDay(weather.daily.sunset[0])
  };
  send(message);
}

function send(message) {
  Pebble.sendAppMessage(message, function() {
    console.log('Weather sent: ' + JSON.stringify(message));
  }, function(e) {
    console.log('Weather send failed: ' + JSON.stringify(e));
  });
}

// A plugin reading (metric, see plugin-weather.js) -> the keys Open-Meteo fills
function sendPluginWeather(reading) {
  var message = {
    TEMP: Math.round(reading.tempC * 10),
    CODE: reading.wmo,
    WIND: reading.windKmh === null ? 0 : Math.round(reading.windKmh / 3.6 * 10),
    WIND_DIR: reading.windFromDeg === null ? -1 : reading.windFromDeg,
    PRECIP: reading.precipPct === null ? -1 : reading.precipPct,
    SUNRISE: reading.sunriseMin,
    SUNSET: reading.sunsetMin
  };
  send(message);
}

// Asks the plugin for the weather at position ({ lat, lon } or null), then fallback() if it can't
function fetchWeatherFromPlugin(position, requestId, fallback) {
  pluginWeather.request(position, function(reading) {
    if (requestId === weatherRequestId) {
      sendPluginWeather(reading);
    }
  }, function(reason) {
    if (requestId === weatherRequestId) {
      console.log('Weather plugin unavailable: ' + reason);
      fallback();
    }
  });
}

function fetchWeatherAt(lat, lon, requestId) {
  var url = 'https://api.open-meteo.com/v1/forecast?latitude=' + lat + '&longitude=' + lon +
    '&current=temperature_2m,weather_code,wind_speed_10m,wind_direction_10m' +
    '&hourly=precipitation_probability&forecast_hours=1' +
    '&daily=sunrise,sunset&forecast_days=1&wind_speed_unit=ms&timezone=auto';
  getJson(url, function(weather) {
    if (requestId === weatherRequestId) {
      sendWeather(weather);
    }
  }, function(e) {
    console.log('Weather fetch failed: ' + e.message);
  });
}

function fetchWeatherForCity(name, requestId) {
  var url = 'https://geocoding-api.open-meteo.com/v1/search?count=1&name=' + encodeURIComponent(name);
  getJson(url, function(result) {
    if (requestId !== weatherRequestId) {
      return;
    }
    var place = result.results && result.results[0];
    if (!place) {
      console.log('City not found: ' + name);
      return;
    }
    fetchWeatherAt(place.latitude.toFixed(3), place.longitude.toFixed(3), requestId);
  }, function(e) {
    console.log('City search failed: ' + e.message);
  });
}

function fetchWeather() {
  var requestId = ++weatherRequestId;
  var settings = getSettings();
  if (settings.WEATHER_ENABLED === false) {
    return;
  }
  var city = (settings.CITY_NAME || '').trim();
  if (settings.LOCATION_MODE === 'manual' && city) {
    fetchWeatherForCity(city, requestId);
    return;
  }
  navigator.geolocation.getCurrentPosition(function(pos) {
    if (requestId !== weatherRequestId) {
      return;
    }
    var lat = pos.coords.latitude;
    var lon = pos.coords.longitude;
    fetchWeatherFromPlugin({ lat: lat, lon: lon }, requestId, function() {
      fetchWeatherAt(lat.toFixed(3), lon.toFixed(3), requestId);
    });
  }, function(e) {
    if (requestId !== weatherRequestId) {
      return;
    }
    // The plugin knows the places saved in the Pebble app even without the phone's position
    console.log('Location failed: ' + e.message);
    fetchWeatherFromPlugin(null, requestId, function() {});
  }, { timeout: 15000, maximumAge: 10 * 60 * 1000 });
}

Pebble.addEventListener('ready', fetchWeather);

Pebble.addEventListener('appmessage', function(e) {
  if (e.payload.REQUEST_WEATHER) {
    fetchWeather();
  }
});

// The page depends on the watch, so it's built when it opens
Pebble.addEventListener('showConfiguration', function() {
  clay = new Clay(configForWatch(), null, { autoHandleEvents: false });
  Pebble.openURL(clay.generateUrl());
});

// Saves the settings for getSettings() and sends the watch its part, then refreshes the
// weather, since the city or the weather switch may have changed
Pebble.addEventListener('webviewclosed', function(e) {
  if (!e || !e.response || !clay) {
    return;
  }
  var settings = clay.getSettings(e.response);
  // Invalidate in-flight weather immediately, including when it was just turned off.
  weatherRequestId++;
  PHONE_ONLY_SETTINGS.forEach(function(name) {
    delete settings[messageKeys[name]];
  });
  Pebble.sendAppMessage(settings, function() {
    console.log('Settings sent');
  }, function(error) {
    console.log('Settings send failed: ' + JSON.stringify(error));
  });
  setTimeout(fetchWeather, 500);
});
