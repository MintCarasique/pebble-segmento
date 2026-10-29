"""Converts the original Segment34 Mk3 bitmap fonts into Segmint's raw font resources.

Reads the BMFont files (.fnt + .png) in mockup/fonts and writes resources/fonts/<name>.bin, one
per font and size the watch uses. The clock fonts are written twice: at their own 80px for
Round 2 and scaled to 64px for Time 2, with the same box filter as the mockup.

Run after changing a source font:
  uv run --with pillow python3 tools/gen_fonts.py

Format, little-endian:
  u8 line height, u8 glyph count, u16 atlas width, u16 atlas height, u16 reserved
  glyph count x { u16 code point, u16 x, u16 y, u8 w, u8 h, s8 x offset, s8 y offset,
                  u8 x advance, u8 reserved }
  atlas: 2-bit coverage (0 = empty .. 3 = full), 4 pixels per byte, leftmost pixel in the
         high bits, rows padded to whole bytes
"""
import math
import os
import re
import struct

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "mockup", "fonts")
OUT = os.path.join(ROOT, "resources", "fonts")

# output name: (source font, antialiased, scale); antialias as in the original fonts.xml
FONTS = {
    "clock_34": ("segments80", True, 1),
    "clock_17": ("segments80_2", True, 1),
    "clock_7": ("segments80_3", True, 1),
    "clock_dots": ("segments80_4", True, 1),
    "clock_17r": ("segments80_2r", True, 1),
    "clock_34_small": ("segments80", True, 0.8),
    "clock_17_small": ("segments80_2", True, 0.8),
    "clock_7_small": ("segments80_3", True, 0.8),
    "clock_dots_small": ("segments80_4", True, 0.8),
    "clock_17r_small": ("segments80_2r", True, 0.8),
    "led": ("led_lines", False, 1),
    "led_small": ("led_small_lines", False, 1),
    "led_small_fixed": ("led_small_lines_fixed", False, 1),
    "smol": ("smol", False, 1),
    "xsmol": ("xsmol", False, 1),
    "storre": ("storre", False, 1),
    "icons": ("icons", True, 1),
    "moon": ("moon", True, 1),
}


def js_round(x):
    """Math.round from the mockup: halves go up, also for negative numbers."""
    return math.floor(x + 0.5)


def parse_fnt(path):
    font = {"chars": {}}
    with open(path, encoding="utf-8") as f:
        for line in f:
            kv = {k: v.strip('"') for k, v in re.findall(r'(\w+)=("[^"]*"|\S+)', line)}
            if line.startswith("common"):
                font["lh"] = int(kv["lineHeight"])
            elif line.startswith("page"):
                font["file"] = kv["file"]
            elif line.startswith("char "):
                font["chars"][int(kv["id"])] = {
                    "x": int(kv["x"]), "y": int(kv["y"]), "w": int(kv["width"]), "h": int(kv["height"]),
                    "xo": int(kv["xoffset"]), "yo": int(kv["yoffset"]), "xa": int(kv["xadvance"]),
                }
    return font


def coverage(image):
    """Glyph coverage 0..1 per pixel: brightness times alpha, as the mockup reads it."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    return w, h, [[px[x, y][0] / 255 * px[x, y][3] / 255 for x in range(w)] for y in range(h)]


def scale_font(font, w, h, cov, scale):
    """Box filter with 4x4 supersamples, the same as loadFont() in the mockup."""
    sw, sh = math.ceil(w * scale), math.ceil(h * scale)
    samples = 4
    out = []
    for y in range(sh):
        row = []
        for x in range(sw):
            total = 0
            for j in range(samples):
                for i in range(samples):
                    sx = math.floor((x + (i + 0.5) / samples) / scale)
                    sy = math.floor((y + (j + 0.5) / samples) / scale)
                    if sx < w and sy < h:
                        total += cov[sy][sx]
            row.append(total / samples ** 2)
        out.append(row)
    r = lambda n: js_round(n * scale)
    font["lh"] = r(font["lh"])
    for g in font["chars"].values():
        x0, y0 = r(g["x"]), r(g["y"])
        g.update(w=r(g["x"] + g["w"]) - x0, h=r(g["y"] + g["h"]) - y0, x=x0, y=y0,
                 xo=r(g["xo"]), yo=r(g["yo"]), xa=r(g["xa"]))
    return sw, sh, out


def level(c, antialias):
    if not antialias:
        return 3 if c >= 0.5 else 0
    return min(3, js_round(c * 3))


def convert(source, antialias, scale):
    font = parse_fnt(os.path.join(SOURCE, source + ".fnt"))
    w, h, cov = coverage(Image.open(os.path.join(SOURCE, font["file"])))
    if scale != 1:
        w, h, cov = scale_font(font, w, h, cov, scale)
    glyphs = sorted(font["chars"].items())
    data = struct.pack("<BBHHH", font["lh"], len(glyphs), w, h, 0)
    for cp, g in glyphs:
        data += struct.pack("<HHHBBbbBB", cp, g["x"], g["y"], g["w"], g["h"], g["xo"], g["yo"], g["xa"], 0)
    stride = (w + 3) // 4
    for y in range(h):
        row = bytearray(stride)
        for x in range(w):
            row[x // 4] |= level(cov[y][x], antialias) << (6 - 2 * (x % 4))
        data += bytes(row)
    return data


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, (source, antialias, scale) in FONTS.items():
        data = convert(source, antialias, scale)
        with open(os.path.join(OUT, name + ".bin"), "wb") as f:
            f.write(data)
        print(f"{name}.bin  {len(data):6d} bytes  (from {source}, scale {scale})")


if __name__ == "__main__":
    main()
