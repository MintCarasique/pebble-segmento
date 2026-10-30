"""Compose the Reddit banner from Pebble's product images and emulator screenshots.

Source images: user-provided Time 2 reference and
https://repebble.com/images/products/pr2-color-options.png
Run: uv run --with pillow python tools/gen_reddit_watch_banner.py
"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'promo/source'
FONT = Path('/System/Library/Fonts/Supplemental')


def cut_white(im):
    im = im.convert('RGBA')
    # Remove the pale background, then trim the edge to eliminate its white fringe.
    pix = im.load()
    for y in range(im.height):
        for x in range(im.width):
            r, g, b, a = pix[x, y]
            if min(r, g, b) > 180:
                pix[x, y] = (r, g, b, 0)
    im.putalpha(im.getchannel('A').filter(ImageFilter.MinFilter(3)))
    return im


def main():
    im = Image.new('RGB', (1920, 1080), '#091718')
    d = ImageDraw.Draw(im)
    for x in range(0, 1920, 48): d.line((x, 0, x, 1080), fill='#102322')
    for y in range(0, 1080, 48): d.line((0, y, 1920, y), fill='#102322')
    d.rectangle((0, 0, 14, 1080), fill='#e89d65')
    def font(name, size): return ImageFont.truetype(str(FONT / name), size)
    d.text((100, 100), 'A PEBBLE WATCHFACE', font=font('DIN Alternate Bold.ttf', 26), fill='#80aaa7')
    d.text((90, 155), 'Segmento', font=font('Arial Bold.ttf', 135), fill='#f4f1e8')
    d.rectangle((100, 340, 210, 347), fill='#e89d65')
    d.multiline_text((100, 405), 'A classic display.\nA little more detail.', font=font('Arial.ttf', 44), fill='#bfcfca', spacing=18)
    d.text((100, 655), '34 SEGMENTS  /  WEATHER  /  HEALTH', font=font('DIN Alternate Bold.ttf', 25), fill='#e9a371')
    d.text((100, 950), 'A PEBBLE PORT OF SEGMENT34 MK3', font=font('DIN Alternate Bold.ttf', 22), fill='#80aaa7')

    # Use the supplied Time 2 image; preserve its case and physical controls.
    watch = cut_white(Image.open(SRC / 'pebble-time-2-reference.png').crop((210, 115, 650, 740)))
    screen = Image.open(ROOT / 'store/pebble-time-2/orange.png').convert('RGBA')
    screen = screen.resize((268, 302), Image.Resampling.NEAREST)
    watch.alpha_composite(screen, (86, 163))
    watch = watch.resize((510, 724), Image.Resampling.LANCZOS)
    im.paste(watch, (800, 168), watch)

    # Use the matte-black Round 2 in Pebble's official color-options image.
    # Crop away the printed labels; retain its original case, buttons and strap.
    round_watch = cut_white(Image.open(SRC / 'round-options.png').crop((30, 446, 420, 902)))
    screen = Image.open(ROOT / 'store/pebble-round-2/white.png').convert('RGBA')
    screen = screen.resize((304, 304), Image.Resampling.NEAREST)
    mask = Image.new('L', screen.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 303, 303), fill=255)
    round_watch.paste(screen, (46, 83), mask)
    # The source cuts the band short; extend it with a sample of its own strap.
    full = Image.new('RGBA', (390, 850), (0, 0, 0, 0))
    band = round_watch.crop((110, 4, 286, 30)).resize((176, 850), Image.Resampling.BICUBIC)
    full.alpha_composite(band, (110, 0))
    full.alpha_composite(round_watch, (0, 197))
    full.save(ROOT / 'promo/pebble-round-2-segmento.png')
    full = full.resize((468, 1020), Image.Resampling.LANCZOS)
    im.paste(full, (1370, 30), full)
    out = ROOT / 'promo/reddit-banner-watches.png'
    im.save(out)
    print(out)


if __name__ == '__main__': main()
