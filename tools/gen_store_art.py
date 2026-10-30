"""Generate the store banner and icons from the emulator screenshot.

Run: uv run --with pillow python tools/gen_store_art.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / 'store'
FONT_DIR = Path('/System/Library/Fonts/Supplemental')


def font(name, size):
    return ImageFont.truetype(str(FONT_DIR / name), size)


def main():
    shot = Image.open(STORE / 'pebble-time-2/orange.png').convert('RGBA')
    # Draw at double resolution for smooth typography, retaining crisp watch pixels.
    scale = 2
    banner = Image.new('RGB', (720 * scale, 320 * scale), '#091718')
    draw = ImageDraw.Draw(banner)
    def box(rect):
        return tuple(int(v * scale) for v in rect)

    # A quiet instrument-panel grid echoes the watchface's unlit segments.
    for x in range(0, 720, 24):
        draw.line((x * scale, 0, x * scale, 320 * scale), fill='#102322', width=1)
    for y in range(0, 320, 24):
        draw.line((0, y * scale, 720 * scale, y * scale), fill='#102322', width=1)
    draw.rectangle(box((0, 0, 7, 320)), fill='#e89d65')
    draw.text((40 * scale, 29 * scale), 'A PEBBLE WATCHFACE',
              font=font('DIN Alternate Bold.ttf', 13 * scale), fill='#80aaa7', spacing=2)
    draw.text((37 * scale, 71 * scale), 'Segmento',
              font=font('Arial Bold.ttf', 62 * scale), fill='#f4f1e8')
    draw.rectangle(box((41, 151, 93, 154)), fill='#e89d65')
    draw.text((40 * scale, 174 * scale), 'A classic display.\nA little more detail.',
              font=font('Arial.ttf', 22 * scale), fill='#bfcfca', spacing=8 * scale)
    draw.text((40 * scale, 267 * scale), '34 SEGMENTS   /   WEATHER   /   HEALTH',
              font=font('DIN Alternate Bold.ttf', 13 * scale), fill='#e9a371')

    # Show the exact Time 2 image in a restrained frame, with no decorative watch bezel.
    draw.rounded_rectangle(box((447, 15, 697, 305)), radius=12 * scale, fill='#162b2a',
                           outline='#38504c', width=2 * scale)
    draw.rounded_rectangle(box((456, 24, 688, 296)), radius=6 * scale, fill='#000000')
    face = shot.convert('RGB').resize((216 * scale, 246 * scale), Image.Resampling.NEAREST)
    banner.paste(face, (464 * scale, 37 * scale))
    banner.resize((720, 320), Image.Resampling.LANCZOS).save(STORE / 'banner.png')

    # Isolate the clock from the actual display for a readable icon at phone sizes.
    size = 576
    icon = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=110, fill='#111719')
    draw.rounded_rectangle((26, 26, size - 27, size - 27), radius=88, outline='#315b5a', width=5)
    clock = shot.crop((6, 78, 194, 142)).resize((492, 168), Image.Resampling.NEAREST)
    icon.alpha_composite(clock, ((size - clock.width) // 2, 188))
    draw.rounded_rectangle((208, 398, 368, 406), radius=4, fill='#55aaaa')
    for dimension in (80, 144):
        icon.resize((dimension, dimension), Image.Resampling.LANCZOS).save(STORE / f'icon-{dimension}.png')
    print('Created banner.png, icon-80.png and icon-144.png')


if __name__ == '__main__':
    main()
