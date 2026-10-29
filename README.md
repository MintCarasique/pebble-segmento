# Segmint

A Pebble port of [Segment34 Mk3](https://github.com/ludw/Segment34mk3), the 34-segment Garmin
watchface by [Ludvig Wadenstein (ludw)](https://github.com/ludw), for Pebble Time 2 (emery) and
Pebble Round 2 (gabbro).

The watchface itself is not written yet. So far there is a layout mockup that draws both screens
with the original bitmap fonts and the Pebble 64-color palette.

## Layout

- Round 2 (260×260) follows the original's Round260 geometry (fenix 7) pixel for pixel
- Time 2 (200×228) uses the original's small font set, a 64px clock and the corners of the
  rectangular screen
- Top: sunrise, moon phase and sunset; two weather lines (temperature, wind, chance of
  precipitation; condition)
- Clock with unlit segments behind it, side bars for step and active-minute goals
- Date, then data fields: distance, heart rate (Time 2 only), weekly active minutes, sleep
- Bottom: steps and battery level
- Status icons for Bluetooth, alarm and Quiet Time, drawn unlit when inactive
- The 24 MIP color themes of the original, which already use the Pebble palette

Only data that Pebble actually provides is shown: no stress, body battery, recovery time, VO2 max
or notification count, and no heart rate on Round 2.

## Mockup

```bash
python3 -m http.server 8734 --directory mockup
```

Then open http://localhost:8734 for theme, battery and status icon controls.

## Credits

Based on [Segment34 Mk3](https://github.com/ludw/Segment34mk3) by
[Ludvig Wadenstein](https://github.com/ludw). The design, color themes, moon phase calculation and
the bitmap fonts in `mockup/fonts` come from that project and are used under its MIT license
(`mockup/fonts/LICENSE-Segment34mk3`). If you like the watchface, consider
[supporting the original author](https://ko-fi.com/M4M51A1RGV).
