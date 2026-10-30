"""Ensure AM and PM use the correct halves of the shared clock glyph cell."""
from pathlib import Path
import struct

for path in sorted(Path('resources/fonts').glob('clock*.bin')):
    data = path.read_bytes()
    height, count, width, atlas_height, _ = struct.unpack_from('<BBHHH', data)
    glyphs = {}
    for i in range(count):
        cp, x, y, w, h, xo, yo, advance, _ = struct.unpack_from('<HHHBBbbBB', data, 8 + i * 12)
        glyphs[chr(cp)] = (x, y, w, h, xo, yo, advance)
    am, both, pm = (glyphs[c] for c in 'ABP')
    assert am[0] == both[0] == pm[0], path
    assert am[1] == both[1] == 0 and pm[1] == am[3], path
    assert am[3] + pm[3] == both[3] == height == atlas_height, path
    assert am[5] == both[5] == 0 and pm[5] == am[3], path
    assert am[2] == both[2] == pm[2] and am[6] == both[6] == pm[6], path
    assert pm[1] + pm[3] <= atlas_height and pm[0] + pm[2] <= width, path
    print(path.name, 'OK')
