"""Converts the original Segment34 Mk3 bitmap fonts into Segmento's raw font resources.

Reads the BMFont files (.fnt + .png) in mockup/fonts and writes resources/fonts/<name>.bin, one
per font and size the watch uses. The clock fonts are written in four sizes: at their own 80px
for Round 2, and shrunk by leaving out rows and columns (see decimate_font()) to 64px for Time 2
and 45px for Time Round and the 144 x 168 watches;
the 34-segment one is drawn again from its geometry instead (see redraw_segments()).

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
from collections import deque

from PIL import Image, ImageDraw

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
    "clock_34_tiny": ("segments80", True, 0.5625),
    "clock_17_tiny": ("segments80_2", True, 0.5625),
    "clock_7_tiny": ("segments80_3", True, 0.5625),
    "clock_dots_tiny": ("segments80_4", True, 0.5625),
    "clock_17r_tiny": ("segments80_2r", True, 0.5625),
    "led": ("led_lines", False, 1),
    "led_small": ("led_small_lines", False, 1),
    "led_small_fixed": ("led_small_lines_fixed", False, 1),
    "led_tiny": ("led_small_lines", False, 10 / 13),
    "led_tiny_fixed": ("led_small_lines_fixed", False, 10 / 13),
    "smol": ("smol", False, 1),
    "xsmol": ("xsmol", False, 1),
    "storre": ("storre", False, 1),
    "icons": ("icons", True, 1),
    "icons_small": ("icons", True, 0.7),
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


# Glyphs of the shrunk LED font drawn by hand: digits whose diagonal would get a kink where a
# left-out line hands its pixels on, and the percent sign, whose small rings would fill in
LED_TINY_GLYPHS = {
    "0": ["..###..", "##...##", "#....##", "#...#.#", "#..#..#",
          "#.#...#", "##....#", "#.....#", ".#...#.", "..###.."],
    "2": ["..###..", "##...##", "......#", "......#", ".....#.",
          "....#..", "...#...", "..#....", ".#.....", "#######"],
    "7": ["#######", "......#", "......#", ".....#.", "....#..",
          "...#...", "..#....", ".#.....", "#......", "#......"],
    "%": [".......", "###...#", "#.#..#.", "###.#..", "...#...",
          "..#.###", ".#..#.#", "#...###", ".......", "......."],
}


def shrink_led(font, w, h, cov, scale):
    """Shrinks the small LED font by leaving out the same rows from every glyph and the same
    columns from the full-width ones, as decimate_font() does for the clocks: the 1px lines stay
    sharp. The unlit "#" cell, a grid of dots, is drawn anew on the smaller cell, and a few
    glyphs by hand (LED_TINY_GLYPHS)."""
    solid = [[c >= 0.5 for c in row] for row in cov]
    ref = font["chars"][ord("#")]
    full = sorted({(g["x"], g["w"]) for c, g in font["chars"].items()
                   if g["w"] == ref["w"] and c != ord("#")})
    rows = pick_kept(line_costs([[solid[y][x0 + i] for x0, gw in full for i in range(gw)]
                                 for y in range(h)]), js_round(h * scale))
    cols = pick_kept(line_costs([[solid[y][x0 + i] for x0, _ in full for y in range(h)]
                                 for i in range(ref["w"])]), js_round(ref["w"] * scale))
    cells = {}
    for g in font["chars"].values():
        if g["w"]:
            cells[(g["x"], g["w"])] = cols if g["w"] == ref["w"] else list(range(g["w"]))
    by_hand = {(g["x"], g["w"]): LED_TINY_GLYPHS[chr(c)] for c, g in font["chars"].items()
               if chr(c) in LED_TINY_GLYPHS}
    # A left-out row or column hands its pixels to the one it joins, so diagonals don't break
    row_groups = merge_groups(rows, h)
    out_w = sum(len(c) for c in cells.values())
    out = [[0.0] * out_w for _ in rows]
    new_x = {}
    x = 0
    for (x0, gw), kept in sorted(cells.items()):
        new_x[(x0, gw)] = x
        col_groups = merge_groups(kept, gw)
        for ty in range(len(rows)):
            for tx in range(len(kept)):
                if x0 == ref["x"]:
                    out[ty][x + tx] = float(tx % 2 == 0 and ty % 2 == 0)
                elif (x0, gw) in by_hand:
                    out[ty][x + tx] = float(by_hand[(x0, gw)][ty][tx] == "#")
                else:
                    out[ty][x + tx] = max(cov[sy][x0 + sx] for sy in row_groups[ty] for sx in col_groups[tx])
        x += len(kept)
    r = lambda n: js_round(n * scale)
    font["lh"] = r(font["lh"])
    for g in font["chars"].values():
        key = (g["x"], g["w"])
        g.update(x=new_x.get(key, 0), y=0, w=len(cells[key]) if key in cells else 0,
                 h=len(rows) if key in cells else 0, yo=r(g["yo"]), xa=r(g["xa"]),
                 # the narrower glyphs keep their width, so "1" moves left to stay in the cell
                 xo=min(r(g["xo"]), len(cols) - len(cells[key])) if key in cells else r(g["xo"]))
    return out_w, len(rows), out


def shrink_icons(font, w, h, cov, scale):
    """Shrinks the icons glyph by glyph, leaving out rows and columns as shrink_led() does: the
    1px outlines of the battery and the alarm stay whole instead of turning grey."""
    cells = {}
    for g in font["chars"].values():
        key = (g["x"], g["y"], g["w"], g["h"])
        if g["w"] and key not in cells:
            x0, y0, gw, gh = key
            solid = [[cov[y0 + y][x0 + x] >= 0.5 for x in range(gw)] for y in range(gh)]
            rows = pick_kept(line_costs(solid), js_round(gh * scale))
            cols = pick_kept(line_costs([list(c) for c in zip(*solid)]), js_round(gw * scale))
            row_groups, col_groups = merge_groups(rows, gh), merge_groups(cols, gw)
            cells[key] = [[max(cov[y0 + sy][x0 + sx] for sy in row_groups[ty] for sx in col_groups[tx])
                           for tx in range(len(cols))] for ty in range(len(rows))]
    out_h = max(len(c) for c in cells.values())
    out_w = sum(len(c[0]) for c in cells.values())
    out = [[0.0] * out_w for _ in range(out_h)]
    new_x = {}
    x = 0
    for key, pixels in sorted(cells.items()):
        new_x[key] = x
        for ty, row in enumerate(pixels):
            out[ty][x:x + len(row)] = row
        x += len(pixels[0])
    r = lambda n: js_round(n * scale)
    font["lh"] = r(font["lh"])
    for g in font["chars"].values():
        key = (g["x"], g["y"], g["w"], g["h"])
        pixels = cells.get(key)
        g.update(x=new_x.get(key, 0), y=0, w=len(pixels[0]) if pixels else 0, h=len(pixels) if pixels else 0,
                 xo=r(g["xo"]), yo=r(g["yo"]), xa=r(g["xa"]))
    return out_w, out_h, out


def checker_mask(w, h, cov):
    """Pixels of the 1px checkerboard the clock fonts draw unlit segments with."""
    on = [[c >= 0.5 for c in row] for row in cov]
    mask = [[False] * w for _ in range(h)]
    for y in range(h - 1):
        for x in range(w - 1):
            a, b, c, d = on[y][x], on[y][x + 1], on[y + 1][x], on[y + 1][x + 1]
            if a == d and b == c and a != b:
                mask[y][x] = mask[y][x + 1] = mask[y + 1][x] = mask[y + 1][x + 1] = True
    return mask


def thin_lines(w, h, solid):
    """The 1px lines cut into the segments: gaps that a 3x3 closing fills in."""
    def grow(mask, value):
        return [[any(mask[y + dy][x + dx] == value
                     for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                     if 0 <= y + dy < h and 0 <= x + dx < w) == value
                 for x in range(w)] for y in range(h)]
    dilated = grow(solid, True)
    closed = grow(dilated, False)  # erode: set only where no neighbour is empty
    return [[closed[y][x] and not solid[y][x] for x in range(w)] for y in range(h)]


def merge_groups(kept, n):
    """Source lines behind each kept line: a dropped line joins the kept one before it."""
    groups = [[i] for i in kept]
    k = 0
    for i in range(n):
        if k + 1 < len(kept) and kept[k + 1] <= i:
            k += 1
        if i not in kept:
            groups[k if kept[k] < i else max(k - 1, 0)].append(i)
    return groups


def pick_kept(costs, keep):
    """Drops len(costs) - keep lines, one from each of that many equal windows: the one that
    changes the picture least, nearest the window's middle on a tie."""
    n = len(costs)
    drop = n - keep
    dropped = set()
    for k in range(drop):
        lo, hi = k * n // drop, (k + 1) * n // drop
        mid = (lo + hi - 1) / 2
        dropped.add(min(range(lo, hi), key=lambda i: (costs[i], abs(i - mid))))
    return [i for i in range(n) if i not in dropped]


def line_costs(lines):
    """How much the picture changes if a line goes: how many of its pixels differ from the
    lines next to it (the edges count as different)."""
    costs = []
    for i, line in enumerate(lines):
        cost = 0
        for j, here in enumerate(line):
            cost += (i == 0 or lines[i - 1][j] != here) + (i == len(lines) - 1 or lines[i + 1][j] != here)
        costs.append(cost)
    return costs


def decimate_font(font, w, h, cov, scale):
    """Shrinks a clock font by leaving out whole rows and columns instead of filtering it: a
    filter turns the 1px lines between segments into smudges and the checkerboard of the unlit
    segments into blotches. The same rows and columns go from every glyph, so a digit still
    lands exactly on the unlit "#" cell under it, and the checkerboard is drawn anew."""
    checker = checker_mask(w, h, cov)
    solid = [[cov[y][x] >= 0.5 or checker[y][x] for x in range(w)] for y in range(h)]
    lines = thin_lines(w, h, solid)
    target_h = js_round(h * scale)

    # Rows are shared by the whole atlas; judge them on the unlit cell, which has every segment
    ref = font["chars"][ord("#")]
    rows = pick_kept(line_costs([solid[y][ref["x"]:ref["x"] + ref["w"]] for y in range(h)]), target_h)

    # Columns per glyph shape, judged on "#" for the full-width glyphs
    cells = {}
    for g in font["chars"].values():
        if g["w"] == 0 or (g["x"], g["w"]) in cells:
            continue
        src = ref if g["w"] == ref["w"] else g
        columns = [[solid[y][src["x"] + i] for y in range(h)] for i in range(g["w"])]
        cells[(g["x"], g["w"])] = pick_kept(line_costs(columns), js_round(g["w"] * scale))

    # A thin line crossing a left-out row or column would break there, so the lines take the
    # left-out pixels along into the row or column they join
    row_groups = merge_groups(rows, h)
    out_w = sum(len(c) for c in cells.values())
    out = [[0.0] * out_w for _ in range(target_h)]
    new_x = {}
    x = 0
    for (x0, gw), cols in sorted(cells.items()):
        new_x[(x0, gw)] = x
        col_groups = merge_groups(cols, gw)
        for ty, sy in enumerate(rows):
            for tx, sx in enumerate(cols):
                if any(lines[gy][x0 + gx] for gy in row_groups[ty] for gx in col_groups[tx]):
                    out[ty][x + tx] = 0.0
                elif checker[sy][x0 + sx]:
                    out[ty][x + tx] = 1.0 if (tx + ty) % 2 == 0 else 0.0
                else:
                    out[ty][x + tx] = cov[sy][x0 + sx]
        x += len(cols)
    if font.get("redraw"):
        redraw_segments(font, w, h, cov, scale, out, new_x)
    if font.get("straighten_17") and target_h == 64:  # drawn for the Time 2 clock only
        straighten_17_segments(font, out, new_x)
    if font.get("redraw_dots"):
        redraw_dots(font, cov, out, new_x, target_h)

    r = lambda n: js_round(n * scale)
    font["lh"] = r(font["lh"])
    for g in font["chars"].values():
        key = (g["x"], g["w"])
        # AM and PM share one atlas cell, but each occupies only half its rows.
        # Preserve that source slice instead of making every glyph full-height.
        y0 = sum(row < g["y"] for row in rows)
        y1 = sum(row < g["y"] + g["h"] for row in rows)
        g.update(x=new_x.get(key, 0), y=y0, w=len(cells[key]) if key in cells else 0, h=y1 - y0 if key in cells else 0,
                 xo=r(g["xo"]), yo=sum(row < g["yo"] for row in rows), xa=r(g["xa"]))
    return out_w, target_h, out




# Dot size per clock height: the 5 x 9 grid has a 1px gap between dots
DOT_SIZES = {64: 5, 45: 3}
DOT_SHAPES = {
    5: ((0, 1, 1, 1, 0), (1, 1, 1, 1, 1), (1, 1, 1, 1, 1), (1, 1, 1, 1, 1), (0, 1, 1, 1, 0)),
    3: ((1, 1, 1), (1, 1, 1), (1, 1, 1)),
}


def redraw_dots(font, cov, out, new_x, th):
    """Build identical round dots on a 5 by 9 grid, centred in the cell, for the shrunk clocks."""
    size = DOT_SIZES[th]
    shape, pitch = DOT_SHAPES[size], size + 1
    for code in [ord("#"), *range(ord("0"), ord("9") + 1)]:
        g = font["chars"][code]
        ox = new_x[(g["x"], g["w"])]
        tw = js_round(g["w"] * th / 80)
        top, left = (th - (9 * pitch - 1)) // 2, (tw - (5 * pitch - 1)) // 2
        for y in range(th):
            for x in range(tw):
                out[y][ox + x] = 0.0
        for row in range(9):
            for col in range(5):
                src_x, src_y = 4 + 8 * col, 7 + 8 * row
                lit = code == ord("#") or sum(
                    cov[src_y + dy][g["x"] + src_x + dx] >= 0.5
                    for dy in range(-2, 3) for dx in range(-2, 3)) >= 13
                if not lit:
                    continue
                for dy in range(size):
                    for dx in range(size):
                        x, y = left + col * pitch + dx, top + row * pitch + dy
                        edge = any(not (0 <= dx + sx < size and 0 <= dy + sy < size)
                                   or not shape[dy + sy][dx + sx]
                                   for sx, sy in ((-1, 0), (1, 0), (0, -1), (0, 1)))
                        if shape[dy][dx] and (code != ord("#") or edge or (dx + dy) % 2 == 0):
                            out[y][ox + x] = 1.0


def straighten_17_segments(font, out, new_x):
    """Replace recognizable half-cells with straight pixel diagonals."""
    columns = ((0, 11), (11, 23), (23, 33))
    rows = ((0, 10), (10, 26), (26, 37), (37, 54), (54, 64))
    for code in range(ord("0"), ord("9") + 1):
        g = font["chars"][code]
        ox = new_x[(g["x"], g["w"])]
        for y0, y1 in rows:
            if code == ord("8") and (y0, y1) == (26, 37):
                continue  # The middle of 8 has crossed half-segments.
            for x0, x1 in columns:
                width, height = x1 - x0, y1 - y0
                pixels = [(x, y, out[y0 + y][ox + x0 + x] >= 0.5)
                          for y in range(height) for x in range(width)]
                def triangle(x, y, shape):
                    a, b = (x + 0.5) / width, (y + 0.5) / height
                    return (a + b >= 1, a + b <= 1, a >= b, a <= b)[shape]
                errors = [sum(triangle(x, y, shape) != value for x, y, value in pixels)
                          for shape in range(4)]
                shape = min(range(4), key=errors.__getitem__)
                full_error = min(sum(value for _, _, value in pixels),
                                 sum(not value for _, _, value in pixels))
                if errors[shape] > len(pixels) * 0.18 or errors[shape] >= full_error:
                    continue
                for x, y, _ in pixels:
                    out[y0 + y][ox + x0 + x] = float(triangle(x, y, shape))
        if code == ord("8"):
            # Rebuild the two crossed middle cells from straight diagonals;
            # this also removes isolated pixels from the scaled source.
            for y in range(26, 37):
                t = y - 26
                for x in range(33):
                    lit = True
                    if x < 11:
                        lit = x >= (t if t <= 5 else 10 - t)
                        if t > 5 and x == t - 1:
                            lit = False
                    elif x >= 23:
                        lit = x <= (32 - t if t <= 5 else 22 + t)
                        if t <= 5 and x == 23 + t:
                            lit = False
                    out[y][ox + x] = float(lit)
            # The crossed dividers are shaded, like the other segment
            # boundaries, rather than transparent black cuts.
            for t in range(11):
                x = 23 + t if t <= 5 else t - 1
                out[26 + t][ox + x] = 2 / 3
        # Restore vertical dividers wherever two lit cells meet. Rebuilding a
        # triangular cell can otherwise overwrite the original shaded pixel.
        for y in range(64):
            for x in (10, 22):
                if out[y][ox + x - 1] >= 0.5 and out[y][ox + x + 1] >= 0.5:
                    out[y][ox + x] = 2 / 3

NEIGHBOURS_8 = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


def thin(points):
    """Zhang-Suen thinning: lines one pixel wide that still connect what they connected."""
    points = set(points)
    changed = True
    while changed:
        changed = False
        for step in (0, 1):
            remove = []
            for x, y in points:
                n = [(x + dx, y + dy) in points for dx, dy in
                     ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))]
                count = sum(n)
                turns = sum(not n[i] and n[(i + 1) % 8] for i in range(8))
                p2, p4, p6, p8 = n[0], n[2], n[4], n[6]
                if step == 0:
                    ok = not (p2 and p4 and p6) and not (p4 and p6 and p8)
                else:
                    ok = not (p2 and p4 and p8) and not (p2 and p6 and p8)
                if 2 <= count <= 6 and turns == 1 and ok:
                    remove.append((x, y))
            if remove:
                points.difference_update(remove)
                changed = True
    return points


def grow(mask, w, h, value, times=1):
    """Dilates (value True) or erodes (value False) a mask by a pixel, times over."""
    for _ in range(times):
        mask = [[any(mask[y + dy][x + dx] == value for dx, dy in NEIGHBOURS_8 + [(0, 0)]
                     if 0 <= x + dx < w and 0 <= y + dy < h) == value
                 for x in range(w)] for y in range(h)]
    return mask


# Indicator geometry from indicator-exact-scheme.svg, in its 76 x 145 viewBox.
# The source bitmap occupies 41 of the 42 columns in the 80px glyph cell.
INDICATOR_WIDTH, INDICATOR_HEIGHT = 76, 145


def in_outline(x, y):
    return 0 <= x < 41 and 0 <= y < 80


def segment_line_points(step=0.1, ellipses=False):
    """Sample the SVG's dividers and complete ellipses in source-glyph coordinates."""
    points = []
    def line(x0, y0, x1, y1):
        n = max(1, math.ceil(math.hypot(x1 - x0, y1 - y0) / step))
        points.extend((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n)
                      for i in range(n + 1))

    for x in (24.5, 50.5):
        line(x, 0, x, 145)
    for y, x0, x1 in ((24.5, 0, 76), (109, 0, 24.5), (119.5, 24.5, 76)):
        line(x0, y, x1, y)
    for x0, x1 in ((33.603631, -23.160111), (59.150054, 2.386313),
                   (84.696478, 27.932737), (110.242902, 53.479160)):
        line(x0, 0, x1, 145)
    if not ellipses:
        return [(x * 41 / INDICATOR_WIDTH, y * 80 / INDICATOR_HEIGHT)
                for x, y in points if 0 <= x < INDICATOR_WIDTH and 0 <= y < INDICATOR_HEIGHT]
    points = []
    for cy in (40.390713, 103.609287):
        n = math.ceil(2 * math.pi * 46.273506 / step)
        points.extend((37.5 + 41.817567 * math.cos(2 * math.pi * i / n),
                       cy + 46.273506 * math.sin(2 * math.pi * i / n)) for i in range(n))
    return [(x * 41 / INDICATOR_WIDTH, y * 80 / INDICATOR_HEIGHT)
            for x, y in points if 0 <= x < INDICATOR_WIDTH and 0 <= y < INDICATOR_HEIGHT]


def indicator_regions(points, resolution=4):
    """Label the areas enclosed by the SVG grid at a higher resolution."""
    rw, rh = 41 * resolution, 80 * resolution
    walls = {(min(rw - 1, int(x * resolution)), min(rh - 1, int(y * resolution)))
             for x, y in points}
    # Diagonal pixels must also block four-connected flood filling.
    for x, y in list(walls):
        if (x + 1, y + 1) in walls:
            walls.add((x + 1, y))
        if (x - 1, y + 1) in walls:
            walls.add((x - 1, y))
    labels = [[-1] * rw for _ in range(rh)]
    for x, y in walls:
        labels[y][x] = -2
    count = 0
    for y in range(rh):
        for x in range(rw):
            if labels[y][x] != -1:
                continue
            labels[y][x] = count
            queue = deque([(x, y)])
            while queue:
                px, py = queue.popleft()
                for nx, ny in ((px - 1, py), (px + 1, py), (px, py - 1), (px, py + 1)):
                    if 0 <= nx < rw and 0 <= ny < rh and labels[ny][nx] == -1:
                        labels[ny][nx] = count
                        queue.append((nx, ny))
            count += 1
    return labels, count


def redraw_segments(font, w, h, cov, scale, out, new_x):
    """Use the SVG grid both to identify lit regions and to draw their boundaries."""
    ref = font["chars"][ord("#")]
    cell_w = ref["w"]
    tw, th = js_round(cell_w * scale), js_round(h * scale)
    sx, sy = tw / cell_w, th / h
    points = segment_line_points() + segment_line_points(ellipses=True)
    labels, count = indicator_regions(points)
    rw, rh = len(labels[0]), len(labels)
    # Rasterize curves separately, so intersections cannot bend the straight
    # lines. Process each curve row without erasing its endpoints.
    curve_points = segment_line_points(ellipses=True)
    curves = {(min(tw - 1, int(x * sx)), min(th - 1, int(y * sy))) for x, y in curve_points}
    # Connect successive points with a one-pixel stroke. Treat clipped arcs
    # and the two ellipses as separate paths instead of bridging their ends.
    curve_image = Image.new("1", (tw, th))
    draw = ImageDraw.Draw(curve_image)
    previous = None
    last_sample = None
    for x, y in curve_points:
        sample = (x * sx, y * sy)
        if previous is not None and math.dist(sample, previous) > 2:
            last_sample = None
        previous = sample
        if last_sample is not None and math.dist(sample, last_sample) < 0.8:
            continue
        point = (min(tw - 1, int(sample[0])), min(th - 1, int(sample[1])))
        if last_sample is not None:
            last_point = (min(tw - 1, int(last_sample[0])), min(th - 1, int(last_sample[1])))
            draw.line((last_point, point), fill=1, width=1)
        else:
            draw.point(point, fill=1)
        last_sample = sample
    # Use a single symmetric ellipse raster for the two top corners. Sampling
    # the left and right sides independently can make their steps uneven.
    upper = Image.new("1", (tw, th))
    upper_draw = ImageDraw.Draw(upper)
    xscale = 41 * sx / INDICATOR_WIDTH
    yscale = 80 * sy / INDICATOR_HEIGHT
    upper_draw.ellipse(tuple(round(v) for v in (
        (37.5 - 41.817567) * xscale, (40.390713 - 46.273506) * yscale,
        (37.5 + 41.817567) * xscale, (40.390713 + 46.273506) * yscale)),
        outline=1, width=1)
    top_band = int(24.5 * yscale)
    for y in range(top_band):
        for x in range(tw):
            curve_image.putpixel((x, y), upper.getpixel((x, y)))
    lines = {(x, y) for y in range(th) for x in range(tw) if curve_image.getpixel((x, y))}

    # One pixel per row for verticals and diagonals, sampled at the same row
    # centres throughout. The diagonals stay parallel even at crossings.
    xscale = 41 * sx / INDICATOR_WIDTH
    for y in range(th):
        svg_y = (y + 0.5) / (80 * sy) * INDICATOR_HEIGHT
        for svg_x in (24.5, 50.5):
            lines.add((int(svg_x * xscale), y))
        for x0, x1 in ((33.603631, -23.160111), (59.150054, 2.386313),
                       (84.696478, 27.932737), (110.242902, 53.479160)):
            svg_x = x0 + (x1 - x0) * svg_y / INDICATOR_HEIGHT
            if 0 <= svg_x < INDICATOR_WIDTH:
                lines.add((int(svg_x * xscale), y))
    for svg_y, x0, x1 in ((24.5, 0, 76), (109, 0, 24.5), (119.5, 24.5, 76)):
        y = int(svg_y * 80 * sy / INDICATOR_HEIGHT)
        for x in range(int(x0 * xscale), min(tw, int(x1 * xscale) + 1)):
            lines.add((x, y))

    def region(x, y):
        ix, iy = min(rw - 1, int(x * 4)), min(rh - 1, int(y * 4))
        label = labels[iy][ix]
        if label >= 0:
            return label
        # A sample may land on a high-resolution wall even when the final
        # one-pixel divider is elsewhere. Assign it to the nearest region.
        for radius in range(1, 5):
            for dy in range(-radius, radius + 1):
                for dx in range(-radius, radius + 1):
                    nx, ny = ix + dx, iy + dy
                    if 0 <= nx < rw and 0 <= ny < rh and labels[ny][nx] >= 0:
                        return labels[ny][nx]
        return -1

    # Choose each region's checker phase so that as many cells as possible
    # next to a divider are coloured. This makes the one-pixel line visible
    # without widening it or introducing solid patches in the checkerboard.
    phase_votes = [[0, 0] for _ in range(count)]
    for ty in range(th):
        for tx in range(tw):
            if (tx, ty) in lines or (tx + 0.5) / sx >= 41:
                continue
            r = region((tx + 0.5) / sx, (ty + 0.5) / sy)
            if r >= 0 and any((tx + dx, ty + dy) in lines
                              for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                phase_votes[r][(tx + ty) % 2] += 1
    phases = [0 if even >= odd else 1 for even, odd in phase_votes]
    # Keep the original checker phase in these small areas, where changing
    # phase makes adjacent dots touch across the curved divider.
    # (Pixels of the 64px Time 2 glyph, 34 of the 42 columns wide, in source coordinates.)
    for tx, ty in ((28, 3), (27, 29), (4, 59)):
        r = region((tx + 0.5) * 42 / 34, (ty + 0.5) / 0.8)
        if r >= 0:
            phases[r] = 0

    for code, g in font["chars"].items():
        if chr(code) not in "#:" and not ord("0") <= code <= ord("9"):
            continue  # AM/PM share a cell but are not 34-segment glyphs.
        key = (g["x"], g["w"])
        if g["w"] != cell_w or key not in new_x:
            continue
        ox = new_x[key]
        if g["x"] != ref["x"]:
            # Closing removes the original 1px separators before voting; each
            # area is then entirely lit or unlit, including its small corners.
            glyph = [[cov[y][g["x"] + x] >= 0.5 for x in range(cell_w)] for y in range(h)]
            closed = grow(grow(glyph, cell_w, h, True), cell_w, h, False)
            votes = [[0, 0] for _ in range(count)]
            for y in range(h):
                for x in range(41):
                    r = region(x + 0.5, y + 0.5)
                    if r >= 0:
                        votes[r][int(closed[y][x])] += 1
            lit = [on > off for off, on in votes]
            # In the original bitmap the tiny lower-left area is ambiguous at
            # this scale; segment 34 must remain unlit for the digit 7.
            if code == ord("7"):
                lit[region(2.55 * 41 / 76, 135.1 * 80 / 145)] = False
        for ty in range(th):
            for tx in range(tw):
                x, y = (tx + 0.5) / sx, (ty + 0.5) / sy
                r = region(x, y) if x < 41 else -1
                if (tx, ty) in lines or r < 0:
                    value = 0.0
                elif g["x"] == ref["x"]:
                    value = float((tx + ty) % 2 == phases[r])
                else:
                    value = float(lit[r])
                out[ty][ox + tx] = value
        if g["x"] == ref["x"]:
            # A change of checker phase across a small region can leave two
            # coloured pixels touching by an edge. Remove only the conflicting
            # odd-phase pixel, preserving the one-pixel divider and the rest
            # of the checkerboard.
            snapshot = [row[ox:ox + tw] for row in out]
            for ty in range(th):
                for tx in range(tw):
                    if (tx + ty) % 2 and snapshot[ty][tx] and any(
                        0 <= tx + dx < tw and 0 <= ty + dy < th and snapshot[ty + dy][tx + dx]
                        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1))):
                        out[ty][ox + tx] = 0.0


# Not in the original: a rain cloud in front of the chance of precipitation (a drop would read as
# humidity), drawn with the same 1px outline and corners as the digits next to it
RAIN_CLOUD_CHAR = "*"
RAIN_CLOUD = [
    "...###...",
    "..#...#..",
    ".#.....##",
    "#.......#",
    "#.......#",
    ".#######.",
    ".........",
    ".#..#..#.",
    ".#..#..#.",
    ".........",
    "#..#..#..",
    "#..#..#..",
    ".........",
]


def add_rain_cloud(font, w, h, cov):
    """Append the rain cloud to the atlas, one row of glyphs like led_small3.png. Returns the new width."""
    gw = len(RAIN_CLOUD[0])
    for y in range(h):
        cov[y] += [1.0 if y < len(RAIN_CLOUD) and RAIN_CLOUD[y][x] == "#" else 0.0 for x in range(gw)]
    digit = font["chars"][ord("0")]
    font["chars"][ord(RAIN_CLOUD_CHAR)] = {"x": w, "y": 0, "w": gw, "h": len(RAIN_CLOUD),
                                          "xo": 0, "yo": 0, "xa": digit["xa"]}
    return w + gw


def level(c, antialias):
    if not antialias:
        return 3 if c >= 0.5 else 0
    return min(3, js_round(c * 3))


def convert(source, antialias, scale):
    font = parse_fnt(os.path.join(SOURCE, source + ".fnt"))
    w, h, cov = coverage(Image.open(os.path.join(SOURCE, font["file"])))
    if source == "led_small_lines":
        w = add_rain_cloud(font, w, h, cov)
    font["redraw_dots"] = source == "segments80_4"
    font["straighten_17"] = source == "segments80_2"
    font["redraw"] = source == "segments80"  # the 34-segment font, see redraw_segments()
    if scale != 1:
        shrink = (decimate_font if source.startswith("segments") else
                  shrink_led if source.startswith("led_small_lines") else
                  shrink_icons if source == "icons" else scale_font)
        w, h, cov = shrink(font, w, h, cov, scale)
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
