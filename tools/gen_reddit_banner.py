"""Generate a 1920x1080 Reddit image from the Pebble emulator screenshots.

Run: uv run --with pillow python tools/gen_reddit_banner.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = Path('/System/Library/Fonts/Supplemental')
W, H = 1920, 1080


def textfont(name, size):
    return ImageFont.truetype(str(FONT / name), size)


def main():
    image = Image.new('RGB', (W, H), '#091718')
    d = ImageDraw.Draw(image)
    for x in range(0, W, 48):
        d.line((x, 0, x, H), fill='#102322', width=1)
    for y in range(0, H, 48):
        d.line((0, y, W, y), fill='#102322', width=1)
    d.rectangle((0, 0, 14, H), fill='#e89d65')
    d.text((112, 93), 'A PEBBLE WATCHFACE', font=textfont('DIN Alternate Bold.ttf', 27), fill='#80aaa7')
    d.text((100, 145), 'Segmento', font=textfont('Arial Bold.ttf', 148), fill='#f4f1e8')
    d.rectangle((112, 347, 225, 354), fill='#e89d65')
    d.text((112, 405), 'A classic display.\nA little more detail.',
           font=textfont('Arial.ttf', 46), fill='#bfcfca', spacing=20)
    d.text((112, 660), '34 SEGMENTS  /  WEATHER  /  HEALTH',
           font=textfont('DIN Alternate Bold.ttf', 26), fill='#e9a371')
    d.text((112, 951), 'A PEBBLE PORT OF SEGMENT34 MK3',
           font=textfont('DIN Alternate Bold.ttf', 23), fill='#80aaa7')

    # Both images come from the real demo builds; their pixels are scaled evenly.
    rectangular = Image.open(ROOT / 'store/pebble-time-2/orange.png').convert('RGB')
    round_face = Image.open(ROOT / 'store/pebble-round-2/white.png').convert('RGB')
    rectangular = rectangular.resize((400, 456), Image.Resampling.NEAREST)
    round_face = round_face.resize((416, 416), Image.Resampling.NEAREST)
    d.rounded_rectangle((934, 304, 1382, 808), radius=36, fill='#162b2a', outline='#38504c', width=3)
    image.paste(rectangular, (958, 328))
    d.rounded_rectangle((1420, 332, 1868, 780), radius=224, fill='#162b2a', outline='#38504c', width=3)
    mask = Image.new('L', (416, 416), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 415, 415), fill=255)
    image.paste(round_face, (1436, 348), mask)
    out = ROOT / 'promo/reddit-banner.png'
    out.parent.mkdir(exist_ok=True)
    image.save(out)
    print(out)


if __name__ == '__main__':
    main()
