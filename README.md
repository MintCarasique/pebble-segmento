# Segmento

A Pebble port of [Segment34 Mk3](https://github.com/ludw/Segment34mk3), the 34-segment Garmin
watchface by [Ludvig Wadenstein (ludw)](https://github.com/ludw), for Pebble Time 2 (emery),
Pebble Round 2 (gabbro), Pebble Time and Time Steel (basalt), Pebble Time Round (chalk), Pebble 2
SE and HR (diorite) and Pebble 2 Duo (flint).

The face draws the original bitmap fonts straight into the framebuffer, blending glyph edges in
the Pebble 64-color palette the way the original does on Garmin's 64-color MIP screens.

## Layout

- Round 2 (260×260) follows the original's Round260 geometry (fenix 7) pixel for pixel
- Time 2 (200×228) uses the original's small font set, a 64px clock and the corners of the
  rectangular screen
- Time and Time Steel (144×168) use the Time 2 layout with a 45px clock, the small LED font
  shrunk from 9×13 to 7×10, three data fields, and the status icons shrunk to 0.7 and set 4 px
  from the edges of the screen
- Time Round (180×180) packs the Round 2 rows into the smaller circle with the same fonts and
  icons as Time; sunrise and sunset go without their labels
- Pebble 2 and 2 Duo (144×168, black and white) use the layout of Time; the 24 themes become white
  on black and black on white, with no unlit segments and no inactive icons, which one bit can't
  dim legibly
- Long condition names get shorter ones where they don't fit ("SHOWERS"), and the first weather
  line drops its spaces
- Top: sunrise ("RISE:"), moon phase and sunset ("SET:"); two weather lines (temperature,
  wind, chance of precipitation; condition)
- Clock with unlit segments behind it, side bars for step and active-minute goals
- Date, then data fields: distance, heart rate (Time 2 and Pebble 2 HR; Time 2 has room for a fourth field),
  weekly active minutes, sleep
- Bottom: steps and battery level
- Status icons for Bluetooth, alarm and Quiet Time, drawn unlit when inactive
- The 24 MIP color themes of the original, which already use the Pebble palette

Only data that Pebble actually provides is shown: no stress, body battery, recovery time, VO2 max
or notification count, and no heart rate on the watches without the sensor.

Settings page: color theme, clock font (34, 17 or 7 segments, 17 rounded, dots), unlit
segments, 12/24-hour time, the data fields, step and active-minute goals, units, hemisphere for
the moon, and weather for the current location or a fixed city.

Weather: on the Pebble app 2.0 and newer it comes from the user's weather plugin (source
`weather/location`, the saved place nearest to the phone, see `src/pkjs/plugin-weather.js`);
without one, for a place far from the saved ones, or for a fixed city it comes from Open-Meteo.
The manifest declares `usesPermissions` (Location, Internet for open-meteo.com, Health), which
manifest version 2 needs since SDK 4.44.

## Build

```bash
pebble build
pebble install --emulator gabbro
pebble install --emulator emery
pebble install --emulator basalt
pebble install --emulator chalk
pebble install --emulator diorite
pebble install --emulator flint
```

`SEGMENTO_DEMO=1 pebble build` builds the face with the mockup's sample data (20:42 on Thursday,
29 October 2026, light snow, 12,434 steps) for screenshots; see `src/c/live.c`.

Store screenshots and artwork can be regenerated with:

```bash
python3 tools/store_screenshots.py
uv run --with pillow python tools/gen_store_art.py
```

The screenshot script uses isolated demo builds and the Pebble emulators. The artwork script
uses the macOS Arial fonts and the Time 2 screenshot to create the banner and icons in `store/`.

The fonts in `resources/fonts` are generated from the originals in `mockup/fonts`:

```bash
uv run --with pillow python3 tools/gen_fonts.py
```

## Mockup

```bash
python3 -m http.server 8734 --directory mockup
```

Then open http://localhost:8734 for theme, clock font, battery and status icon controls.

## Credits

Based on [Segment34 Mk3](https://github.com/ludw/Segment34mk3) by
[Ludvig Wadenstein](https://github.com/ludw). The design, color themes, moon phase calculation and
the bitmap fonts (the originals in `mockup/fonts`, converted for Pebble in `resources/fonts`)
come from that project and are used under its MIT license, kept next to them in both folders
(`LICENSE-Segment34mk3`). If you like the watchface, consider
[supporting the original author](https://ko-fi.com/M4M51A1RGV).
