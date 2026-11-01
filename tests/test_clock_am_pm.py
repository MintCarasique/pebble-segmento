"""Check that scaled AM/PM glyphs retain the shapes in the original bitmap fonts.

Run with: uv run --with pillow python tests/test_clock_am_pm.py
"""
from pathlib import Path
import struct
from PIL import Image

# At 45px a stroke is one pixel either way, and the box-filtered reference smears it over two
MIN_OVERLAP = {'small': 0.7, 'tiny': 0.6}
sources = {'34': 'segments80', '17': 'segments80_2', '17r': 'segments80_2r',
           '7': 'segments80_3', 'dots': 'segments80_4'}
for size, (name, source) in [(size, font) for size in ('small', 'tiny') for font in sources.items()]:
    data = Path(f'resources/fonts/clock_{name}_{size}.bin').read_bytes()
    _, count, width, _, _ = struct.unpack_from('<BBHHH', data)
    glyphs = {}
    for i in range(count):
        cp, x, y, w, h, *_ = struct.unpack_from('<HHHBBbbBB', data, 8 + i * 12)
        glyphs[chr(cp)] = (x, y, w, h)
    stride, offset = (width + 3) // 4, 8 + count * 12
    with Image.open(f'mockup/fonts/{source}.png') as original:
        for char, source_y in [('A', 0), ('P', 40)]:
            x, y, w, h = glyphs[char]
            actual = [((data[offset + (y + row) * stride + (x + col) // 4] >>
                       (6 - 2 * ((x + col) % 4))) & 3) >= 2
                      for row in range(h) for col in range(w)]
            reference = original.crop((503, source_y, 545, source_y + 40)).resize((w, h), Image.Resampling.BOX).convert('L')
            expected = [reference.getpixel((col, row)) >= 128 for row in range(h) for col in range(w)]
            overlap = sum(a and b for a, b in zip(actual, expected)) / sum(a or b for a, b in zip(actual, expected))
            assert overlap > MIN_OVERLAP[size], f'{name}_{size} {char}: shape differs from original ({overlap:.2f})'
            print(f'{name}_{size} {char}: OK ({overlap:.2f})')
