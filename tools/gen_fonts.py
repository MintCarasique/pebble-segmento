"""Converts the original Segment34 Mk3 bitmap fonts into Segmint's raw font resources.

Reads the BMFont files (.fnt + .png) in mockup/fonts and writes resources/fonts/<name>.bin, one
per font and size the watch uses. The clock fonts are written twice: at their own 80px for
Round 2 and shrunk to 64px for Time 2 by leaving out rows and columns (see decimate_font());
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

    r = lambda n: js_round(n * scale)
    font["lh"] = r(font["lh"])
    for g in font["chars"].values():
        key = (g["x"], g["w"])
        g.update(x=new_x.get(key, 0), y=0, w=len(cells[key]) if key in cells else 0, h=target_h if key in cells else 0,
                 xo=r(g["xo"]), yo=r(g["yo"]), xa=r(g["xa"]))
    return out_w, target_h, out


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


# The lines between the 34 segments, measured on the original 80px glyphs (a 42x80 cell whose
# last column is empty):
SEGMENT_COLUMNS = (13.5, 27.5)             # between the three columns, full height
# (y, from x, to x): under the top band; over the bottom band in the middle and right columns,
# which the left column has higher up instead
SEGMENT_ROWS = ((13.5, 0, 41), (66.5, 13.5, 41), (60.5, 0, 13.5))
DIAGONAL_NORMAL = (0.912, 0.410)           # four parallel diagonals: normal . (x, y) = offset
DIAGONAL_OFFSETS = (18.4, 31.8, 45.2, 58.6)
# Two circles centred on the cell, over its top and bottom parts, overlapping in the middle;
# they're wider than the cell and cut by the outline. (centre x, centre y, radius, from y, to y):
# the bottom one goes on down the sides into the bottom band, but not across its bottom
CIRCLES = ((20.5, 22.75, 24.25, 10, 80), (20.5, 54.0, 22.25, 0, 70))
# The cell is a full rectangle. Each corner has a quarter circle in it that cuts off a corner
# segment: a digit lighting that segment has a square corner with the arc as a line inside it,
# one that doesn't has a rounded corner.
OUTLINE = (0, 0, 41, 80)  # left, top, right, bottom
CORNER_RADIUS = 16.2


def in_outline(x, y):
    left, top, right, bottom = OUTLINE
    return left <= x <= right and top <= y <= bottom


def segment_line_points(step=0.1):
    """Points along every line of the 34-segment grid, in the 80px font's coordinates."""
    left, top, right, bottom = OUTLINE
    points = []
    for x in SEGMENT_COLUMNS:
        points += [(x, top + i * step) for i in range(int((bottom - top) / step))]
    for y, x0, x1 in SEGMENT_ROWS:
        points += [(x0 + i * step, y) for i in range(int((x1 - x0) / step))]
    nx, ny = DIAGONAL_NORMAL
    for c in DIAGONAL_OFFSETS:
        points += [((c - ny * y) / nx, y) for y in (top + i * step for i in range(int((bottom - top) / step)))]
    for cx, cy, r, y0, y1 in CIRCLES:
        n = int(2 * math.pi * r / step)
        arc = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
        points += [(x, y) for x, y in arc if y0 <= y <= y1]
    r = CORNER_RADIUS
    for cx, cy, start in ((left + r, top + r, 180), (right - r, top + r, 270),
                          (right - r, bottom - r, 0), (left + r, bottom - r, 90)):
        n = int(math.pi / 2 * r / step)
        points += [(cx + r * math.cos(math.radians(start + 90 * i / n)), cy + r * math.sin(math.radians(start + 90 * i / n)))
                   for i in range(n + 1)]
    return [(x, y) for x, y in points if in_outline(x, y)]


def redraw_segments(font, w, h, cov, scale, out, new_x):
    """Draws the full-width glyphs of the 34-segment font again at the smaller size. Leaving out
    rows and columns, as for the other clock fonts, breaks up its thin diagonals and arcs, so
    instead: each lit glyph, with its lines closed, is scaled with smooth edges, and the lines
    between the segments (SEGMENT_*, CIRCLES and the corner arcs above) are drawn again at the
    new size, unbroken and one pixel wide."""
    ref = font["chars"][ord("#")]
    cell_w = ref["w"]
    tw, th = js_round(cell_w * scale), js_round(h * scale)
    sx, sy = tw / cell_w, th / h
    samples = 4

    def scaled(test):
        return [[sum(test((tx + (i + 0.5) / samples) / sx, (ty + (j + 0.5) / samples) / sy)
                     for j in range(samples) for i in range(samples)) / samples ** 2
                 for tx in range(tw)] for ty in range(th)]

    strokes = {(min(tw - 1, math.floor(x * sx)), min(th - 1, math.floor(y * sy))) for x, y in segment_line_points()}
    lines = thin(strokes)
    outline = scaled(in_outline)
    # In the unlit cell's checkerboard a one-pixel line hardly shows, so the gap there is two
    # pixels wide, as the original's gaps between the dots are
    near_line = lines | {(x + 1, y) for x, y in lines}

    for g in font["chars"].values():
        key = (g["x"], g["w"])
        if g["w"] != cell_w or key not in new_x:
            continue
        ox = new_x[key]
        if g["x"] == ref["x"]:
            fill = [[1.0 if outline[ty][tx] >= 0.5 and (tx + ty) % 2 == 0 and (tx, ty) not in near_line else 0.0
                     for tx in range(tw)] for ty in range(th)]
        else:
            glyph = [[cov[y][g["x"] + x] >= 0.5 for x in range(cell_w)] for y in range(h)]
            closed = grow(grow(glyph, cell_w, h, True), cell_w, h, False)
            lit = scaled(lambda x, y: closed[min(h - 1, int(y))][min(cell_w - 1, int(x))])
            fill = [[lit[ty][tx] * outline[ty][tx] for tx in range(tw)] for ty in range(th)]
        for ty in range(th):
            for tx in range(tw):
                out[ty][ox + tx] = 0.0 if (tx, ty) in lines else fill[ty][tx]


def level(c, antialias):
    if not antialias:
        return 3 if c >= 0.5 else 0
    return min(3, js_round(c * 3))


def convert(source, antialias, scale):
    font = parse_fnt(os.path.join(SOURCE, source + ".fnt"))
    w, h, cov = coverage(Image.open(os.path.join(SOURCE, font["file"])))
    font["redraw"] = source == "segments80"  # the 34-segment font, see redraw_segments()
    if scale != 1:
        shrink = decimate_font if source.startswith("segments") else scale_font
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
