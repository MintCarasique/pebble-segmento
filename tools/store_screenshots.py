"""Create Pebble Store screenshots from isolated, fixed-data emulator builds.

Run: python3 tools/store_screenshots.py [device ...]   (all devices when none are named)
The normal release build and its settings are not modified.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
# name: (theme, clock font, theme on black and white screens). Every dark theme turns into white
# on black there, so the white shot shows Black on white (13) instead
VARIANTS = {
    'orange': (8, 'CLOCK_34_SEGMENTS', 8),
    'white': (12, 'CLOCK_17_SEGMENTS_ROUNDED', 13),
    'dots': (2, 'CLOCK_DOTS', 2),
}
# Pebble 2 Duo (flint) has the same 144x168 black and white screen as Pebble 2, so pebble-2
# serves both
DEVICES = {'pebble-time-2': 'emery', 'pebble-round-2': 'gabbro', 'pebble-time': 'basalt',
           'pebble-time-round': 'chalk', 'pebble-2': 'diorite'}


def run(args, cwd=ROOT, env=None, timeout=180):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args)} failed:\n{(result.stdout + result.stderr)[-3000:]}")
    return result


def main():
    unknown = [name for name in sys.argv[1:] if name not in DEVICES]
    if unknown:
        sys.exit(f"Unknown device: {', '.join(unknown)}; known: {', '.join(DEVICES)}")
    devices = {name: DEVICES[name] for name in sys.argv[1:]} or DEVICES
    with tempfile.TemporaryDirectory(prefix='segmento-store-') as tmp:
        for name, (theme, font, bw_theme) in VARIANTS.items():
            print('Building', name, flush=True)
            work = Path(tmp) / name
            work.mkdir()
            for part in ('package.json', 'package-lock.json', 'wscript', 'resources', 'src'):
                source = ROOT / part
                if source.is_dir():
                    shutil.copytree(source, work / part)
                else:
                    shutil.copy2(source, work / part)
            settings = work / 'src/c/settings.c'
            text = settings.read_text().replace('.theme = THEME_DEFAULT,',
                                                f'.theme = PBL_IF_BW_ELSE({bw_theme}, {theme}),\n  .clock_font = {font},')
            settings.write_text(text)
            run(['pebble', 'build'], cwd=work, env={**os.environ, 'SEGMENTO_DEMO': '1'}, timeout=600)
            pbw = next((work / 'build').glob('*.pbw'))
            for device, platform in devices.items():
                print(f'Capturing {device}/{name}.png', flush=True)
                run(['pebble', 'install', '--emulator', platform, str(pbw)], timeout=180)
                time.sleep(5)
                out = ROOT / 'store' / device / (name + '.png')
                out.parent.mkdir(exist_ok=True)
                run(['pebble', 'screenshot', '--emulator', platform, '--no-open', str(out)], timeout=90)


if __name__ == '__main__':
    main()
