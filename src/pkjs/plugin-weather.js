// Weather from the user's weather plugin (Pebble app 2.0+, source weather/location), from the
// watchface template (Watchfaces/Template: snippets/plugin-weather.js, docs/plugins.md).
// Checked without a phone by tests/test_plugin_weather.js.
//
// The plugin's answer comes back as one neutral reading in metric units (see toReading()), and
// the face turns it into its own AppMessage keys, the same ones its Open-Meteo path fills, so
// the watch can't tell the sources apart. ES5 on purpose, like the rest of PKJS.

// How long to wait for the plugin before giving up (and asking Open-Meteo)
var PLUGIN_TIMEOUT_MS = 20000;

// A saved place this close to the phone counts as where the user is: its weather still fits
var NEAR_KM = 50;

// The plugin's coarse conditions -> WMO codes, which Open-Meteo uses too, so one icon table on
// the watch serves both. Plugins have no fog, drizzle, showers or thunderstorm.
var WMO_FOR_CONDITION = {
  sun: 0,
  partly_cloudy: 2,
  cloudy: 3,
  light_rain: 61,
  heavy_rain: 65,
  light_snow: 71,
  heavy_snow: 75,
  rain_and_snow: 73,  // WMO has no sleet; the snow icon is the closer one
  unknown: -1
};

var KMH_PER = { 'm/s': 3.6, 'km/h': 1, 'mph': 1.609344, 'knots': 1.852 };

function available() {
  return typeof Pebble !== 'undefined' && typeof Pebble.subscribeToSource === 'function';
}

// --- reading the shapes ---------------------------------------------------------------------

// { value, unit, min?, max? } or null
function numeric(properties, name) {
  var shape = properties[name] && properties[name].numericValue;
  return shape && typeof shape.value === 'number' ? shape : null;
}

// A text property in whichever text shape it comes: the built-in plugin gives condition_code
// as longText only, though the docs list shortText
function text(properties, name) {
  var property = properties[name];
  var shape = property && (property.shortText || property.longText);
  return shape && typeof shape.text === 'string' ? shape.text : null;
}

// Epoch seconds (UTC) or null
function timestamp(properties, name) {
  var shape = properties[name] && properties[name].timestamp;
  return shape && typeof shape.value === 'number' ? shape.value : null;
}

// Today's point of a daily_* series (it starts at the place's local midnight, step 86400 s)
function seriesToday(properties, name, nowSec) {
  var series = properties[name] && properties[name].series;
  var shape = series && series.numericValue;
  if (!shape || !shape.values || !series.stepSec) {
    return null;
  }
  var index = Math.max(0, Math.floor((nowSec - series.start) / series.stepSec));
  var value = shape.values[index];
  return value === null || value === undefined ? null : { value: value, unit: shape.unit };
}

// Temperatures come in °C or °F, whichever the user picked in the Pebble app
function celsius(reading) {
  return reading.unit === '°F' ? (reading.value - 32) * 5 / 9 : reading.value;
}

// Wind comes in the user's unit too
function kmh(reading) {
  return reading.value * (KMH_PER[reading.unit] || 1);
}

// Epoch seconds -> minutes after midnight in the place's own time, -1 if unknown
function minutesOfDay(epochSec, utcOffsetMin) {
  if (epochSec === null) {
    return -1;
  }
  if (utcOffsetMin === null) {
    var local = new Date(epochSec * 1000);  // no offset given: the phone's time zone
    return local.getHours() * 60 + local.getMinutes();
  }
  var minutes = Math.floor(epochSec / 60) + utcOffsetMin;
  return ((minutes % 1440) + 1440) % 1440;
}

function round1(x) {
  return Math.round(x * 10) / 10;
}

// One weather/location instance's properties -> a neutral reading, or null without the
// essentials (temperature and condition), when Open-Meteo should be asked instead:
//   city                     place name as the user saved it ('' if none)
//   tempC, feelsC, highC, lowC   °C, one decimal; feels/high/low fall back to tempC
//   condition                the plugin's code ('cloudy'...), wmo: its WMO code (-1 unknown)
//   sunriseMin, sunsetMin    minutes after the place's midnight, -1 if unknown
//   isDay                    from the sun times; true when they're missing
//   precipPct                today's chance of precipitation, %, or null
//   windKmh, windFromDeg     km/h (one decimal) and degrees the wind blows from, or null
//   humidityPct, uvIndex     or null
function toReading(properties, nowSec) {
  var temp = numeric(properties, 'temperature');
  var condition = text(properties, 'condition_code');
  if (!temp || !condition) {
    return null;
  }
  var feels = numeric(properties, 'feels_like');
  var high = numeric(properties, 'high') || seriesToday(properties, 'daily_high', nowSec);
  var low = numeric(properties, 'low') || seriesToday(properties, 'daily_low', nowSec);
  var precip = seriesToday(properties, 'daily_precipitation', nowSec) ||
    numeric(properties, 'precipitation');
  var wind = numeric(properties, 'wind_speed');
  var windFrom = numeric(properties, 'wind_direction');
  var humidity = numeric(properties, 'humidity');
  var uv = numeric(properties, 'uv_index');
  var offset = numeric(properties, 'utc_offset');
  var offsetMin = offset ? offset.value : null;
  var sunrise = timestamp(properties, 'sunrise');
  var sunset = timestamp(properties, 'sunset');
  return {
    city: text(properties, 'name') || '',
    tempC: round1(celsius(temp)),
    feelsC: round1(celsius(feels || temp)),
    highC: round1(celsius(high || temp)),
    lowC: round1(celsius(low || temp)),
    condition: condition,
    wmo: WMO_FOR_CONDITION.hasOwnProperty(condition) ? WMO_FOR_CONDITION[condition] : -1,
    sunriseMin: minutesOfDay(sunrise, offsetMin),
    sunsetMin: minutesOfDay(sunset, offsetMin),
    isDay: sunrise !== null && sunset !== null ? nowSec >= sunrise && nowSec < sunset : true,
    precipPct: precip ? Math.round(precip.value) : null,
    windKmh: wind ? round1(kmh(wind)) : null,
    windFromDeg: windFrom ? Math.round(windFrom.value) : null,
    humidityPct: humidity ? Math.round(humidity.value) : null,
    uvIndex: uv ? uv.value : null
  };
}

// --- choosing the place ---------------------------------------------------------------------

function distanceKm(lat1, lon1, lat2, lon2) {
  var rad = Math.PI / 180;
  var a = Math.pow(Math.sin((lat2 - lat1) * rad / 2), 2) +
    Math.cos(lat1 * rad) * Math.cos(lat2 * rad) * Math.pow(Math.sin((lon2 - lon1) * rad / 2), 2);
  return 12742 * Math.asin(Math.sqrt(a));
}

// weather/location answers for every place saved in the Pebble app, in no documented order (on
// a real phone: the order they were added), and preferences/weather_location's current flag was
// false for all of them. So with the phone's position the nearest saved place is taken, and
// none if they're all far away (the user is travelling: Open-Meteo knows the weather here).
// Without the position, or the places' coordinates, the one marked current is taken, else the
// first. places are preferences/weather_location instances; they share the instanceIds.
function pickInstance(instances, places, position) {
  var byId = {};
  (places || []).forEach(function(place) {
    byId[place.instanceId] = place.properties || {};
  });
  if (position) {
    var nearest = null;
    var nearestKm = Infinity;
    instances.forEach(function(instance) {
      var place = byId[instance.instanceId];
      var lat = place && numeric(place, 'latitude');
      var lon = place && numeric(place, 'longitude');
      if (lat && lon) {
        var km = distanceKm(position.lat, position.lon, lat.value, lon.value);
        if (km < nearestKm) {
          nearest = instance;
          nearestKm = km;
        }
      }
    });
    if (nearest) {
      return nearestKm <= NEAR_KM ? nearest : null;
    }
  }
  for (var i = 0; i < instances.length; i++) {
    var saved = byId[instances[i].instanceId];
    if (saved && saved.current && saved.current.boolean && saved.current.boolean.value) {
      return instances[i];
    }
  }
  return instances[0] || null;
}

// --- asking ---------------------------------------------------------------------------------

// Reads a source once: the first answer or error goes to callback(error, envelope), and the
// subscription is dropped then, since a live one has the plugin called every minute or so.
// Returns a function that drops it early. Unsubscribes at most once.
function readOnce(category, item, callback) {
  var done = false;
  var subscription = null;
  var dropped = false;
  function drop() {
    if (subscription && !dropped) {
      dropped = true;
      subscription.unsubscribe();
    }
  }
  function finish(error, envelope) {
    if (done) {
      return;
    }
    done = true;
    drop();
    callback(error, envelope);
  }
  try {
    subscription = Pebble.subscribeToSource({
      category: category,
      item: item,
      onData: function(envelope) {
        finish(null, envelope || {});
      },
      onError: function(error) {
        finish((error && error.code) || 'unknown error');
      }
    });
  } catch (e) {
    finish(e.message);
  }
  if (done) {
    drop();  // answered before subscribeToSource returned
  }
  return function() {
    done = true;
    drop();
  };
}

// Asks the weather plugin once for the weather at position ({ lat, lon }, or null if unknown).
// onReading(reading) gets toReading()'s result; onFail(reason) is called instead when there's
// no plugin support, permission, answer in time, saved place nearby or usable data. Exactly one
// of them is called, once. The watch asks on its own schedule, so nothing stays subscribed.
function request(position, onReading, onFail) {
  if (!available()) {
    onFail('no plugin support in this Pebble app');
    return;
  }
  var done = false;
  var weather = null;
  var places = null;  // stays null if the places can't be read: then the weather alone decides
  var pending = 2;
  var cancels = [];
  var timer = null;
  function finish(callback, value) {
    if (done) {
      return;
    }
    done = true;
    clearTimeout(timer);
    cancels.forEach(function(cancel) {
      cancel();
    });
    callback(value);
  }
  function settled() {
    if (--pending > 0 || done) {
      return;
    }
    var instance = pickInstance(weather.instances || [], places, position);
    var reading = instance && toReading(instance.properties || {}, Date.now() / 1000);
    if (reading) {
      console.log('Weather from plugin ' + weather.pluginUuid + ' for ' + reading.city);
      finish(onReading, reading);
    } else {
      finish(onFail, instance ? 'no temperature or condition from plugin' : 'no saved place nearby');
    }
  }
  timer = setTimeout(function() {
    finish(onFail, 'no answer in ' + PLUGIN_TIMEOUT_MS / 1000 + ' s');
  }, PLUGIN_TIMEOUT_MS);
  cancels.push(readOnce('weather', 'location', function(error, envelope) {
    if (error) {
      finish(onFail, error);
      return;
    }
    weather = envelope;
    settled();
  }));
  cancels.push(readOnce('preferences', 'weather_location', function(error, envelope) {
    if (error) {
      console.log('Saved weather places unavailable: ' + error);
    } else {
      places = envelope.instances || [];
    }
    settled();
  }));
}

module.exports = {
  available: available,
  request: request,
  pickInstance: pickInstance,
  toReading: toReading,
  WMO_FOR_CONDITION: WMO_FOR_CONDITION
};
