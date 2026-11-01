// Clay settings page. Selects send their value as a string; the watch maps them in settings.c.

var THEMES = [
  'Yellow on turquoise', 'Hot pink', 'Blueish green', 'Very green', 'White on turquoise',
  'Peachy orange', 'Red and white', 'White on blue', 'Orange on teal', 'White and orange',
  'Blue', 'Orange', 'White on black', 'Black on white', 'Red on white', 'Blue on white',
  'Green on white', 'Orange on white', 'Green and orange', 'Green camo', 'Red on black',
  'Purple on white', 'Purple on black', 'Amber'
];

var FIELDS = [
  { label: 'Distance today', value: 'distance' },
  { label: 'Steps today', value: 'steps' },
  { label: 'Active minutes today', value: 'active' },
  { label: 'Active minutes, last 7 days', value: 'active_week' },
  { label: 'Last sleep (hours)', value: 'sleep' },
  { label: 'Heart rate (watches with a sensor)', value: 'heart' },
  { label: 'Calories today', value: 'calories' },
  { label: 'Nothing', value: 'none' }
];

function field(messageKey, label, defaultValue) {
  return { type: 'select', messageKey: messageKey, label: label, defaultValue: defaultValue, options: FIELDS };
}

module.exports = [
  {
    type: 'heading',
    defaultValue: 'Segmento'
  },
  {
    type: 'text',
    defaultValue: 'Based on <a href="https://github.com/ludw/Segment34mk3">Segment34 Mk3</a> by Ludvig Wadenstein. ' +
      'If you like it, consider <a href="https://ko-fi.com/M4M51A1RGV">supporting the original author</a>.'
  },
  {
    type: 'section',
    items: [
      { type: 'heading', defaultValue: 'Look' },
      {
        type: 'select',
        messageKey: 'THEME',
        label: 'Color theme',
        defaultValue: '8',
        capabilities: ['COLOR'],
        options: THEMES.map(function(name, i) { return { label: name, value: String(i) }; })
      },
      {
        type: 'select',
        messageKey: 'THEME',
        label: 'Theme',
        defaultValue: '12',
        capabilities: ['BW'],
        options: [
          { label: 'White on black', value: '12' },
          { label: 'Black on white', value: '13' }
        ]
      },
      {
        type: 'select',
        messageKey: 'CLOCK_FONT',
        label: 'Clock font',
        defaultValue: '0',
        options: [
          { label: '34 segments', value: '0' },
          { label: '17 segments', value: '1' },
          { label: '17 segments, rounded', value: '4' },
          { label: '7 segments', value: '2' },
          { label: 'Dots', value: '3' }
        ]
      },
      {
        type: 'toggle',
        messageKey: 'UNLIT_SEGMENTS',
        label: 'Show unlit segments',
        defaultValue: true
      },
      {
        type: 'radiogroup',
        messageKey: 'TIME_FORMAT',
        label: 'Time format',
        defaultValue: 'auto',
        options: [
          { label: 'Same as watch', value: 'auto' },
          { label: '24-hour', value: '24' },
          { label: '12-hour', value: '12' }
        ]
      }
    ]
  },
  {
    type: 'section',
    items: [
      { type: 'heading', defaultValue: 'Data fields' },
      // The defaults differ per watch (few have a heart rate sensor), so the watch keeps its
      // own until a field is changed here
      field('FIELD_1', 'Left field', 'distance'),
      field('FIELD_2', 'Second field', 'heart'),
      field('FIELD_3', 'Third field', 'active_week'),
      field('FIELD_4', 'Fourth field (Pebble Time 2 only)', 'sleep'),
      field('FIELD_BOTTOM', 'Bottom field', 'steps'),
      {
        type: 'toggle',
        messageKey: 'GOAL_BARS',
        label: 'Goal bars beside the clock',
        description: 'Steps on the left, active minutes on the right.',
        defaultValue: true
      },
      { type: 'input', messageKey: 'STEP_GOAL', label: 'Daily step goal', defaultValue: '10000',
        attributes: { type: 'number', min: 1, max: 60000 } },
      { type: 'input', messageKey: 'ACTIVE_GOAL', label: 'Daily active minutes goal', defaultValue: '30',
        attributes: { type: 'number', min: 1, max: 1440 } },
      {
        type: 'radiogroup',
        messageKey: 'DISTANCE_UNIT',
        label: 'Distance',
        defaultValue: 'auto',
        options: [
          { label: 'As in Pebble Health', value: 'auto' },
          { label: 'Kilometers', value: 'km' },
          { label: 'Miles', value: 'mi' }
        ]
      },
      {
        type: 'radiogroup',
        messageKey: 'HEMISPHERE',
        label: 'Moon phase',
        defaultValue: 'north',
        options: [
          { label: 'Northern hemisphere', value: 'north' },
          { label: 'Southern hemisphere', value: 'south' }
        ]
      }
    ]
  },
  {
    type: 'section',
    items: [
      { type: 'heading', defaultValue: 'Weather' },
      {
        type: 'toggle',
        messageKey: 'WEATHER_ENABLED',
        label: 'Show weather',
        description: 'From Open-Meteo, with sunrise and sunset.',
        defaultValue: true
      },
      {
        type: 'radiogroup',
        messageKey: 'TEMP_UNIT',
        label: 'Temperature',
        defaultValue: 'c',
        options: [
          { label: 'Celsius', value: 'c' },
          { label: 'Fahrenheit', value: 'f' }
        ]
      },
      {
        type: 'select',
        messageKey: 'WIND_UNIT',
        label: 'Wind speed',
        defaultValue: 'ms',
        options: [
          { label: 'm/s', value: 'ms' },
          { label: 'km/h', value: 'kmh' },
          { label: 'mph', value: 'mph' },
          { label: 'Knots', value: 'kn' },
          { label: 'Beaufort', value: 'bft' }
        ]
      },
      {
        type: 'radiogroup',
        messageKey: 'LOCATION_MODE',
        label: 'Location',
        defaultValue: 'gps',
        options: [
          { label: 'Current location', value: 'gps' },
          { label: 'A fixed city', value: 'manual' }
        ]
      },
      { type: 'input', messageKey: 'CITY_NAME', label: 'City', defaultValue: '',
        attributes: { placeholder: 'London' } },
      {
        type: 'select',
        messageKey: 'REFRESH_MINUTES',
        label: 'Update every',
        defaultValue: '30',
        options: [
          { label: '15 minutes', value: '15' },
          { label: '30 minutes', value: '30' },
          { label: '1 hour', value: '60' },
          { label: '2 hours', value: '120' }
        ]
      }
    ]
  },
  {
    type: 'submit',
    defaultValue: 'Save'
  }
];
