"""Create Pebble Store screenshots from isolated, fixed-data emulator builds.

Run: python3 tools/store_screenshots.py
The normal release build and its settings are not modified.
"""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parent.parent
VARIANTS = {
    'orange': (8, 'CLOCK_34_SEGMENTS'),
    'white': (12, 'CLOCK_17_SEGMENTS_ROUNDED'),
    'dots': (2, 'CLOCK_DOTS'),
}
DEVICES = {'pebble-time-2': 'emery', 'pebble-round-2': 'gabbro', 'pebble-time': 'basalt',
           'pebble-time-round': 'chalk', 'pebble-2': 'diorite', 'pebble-2-duo': 'flint'}


def run(args, cwd=ROOT, env=None, timeout=180):
    result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{' '.join(args)} failed:\n{(result.stdout + result.stderr)[-3000:]}")
    return result


def main():
    with tempfile.TemporaryDirectory(prefix='segmento-store-') as tmp:
        for name, (theme, font) in VARIANTS.items():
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
                                                f'.theme = {theme},\n  .clock_font = {font},')
            settings.write_text(text)
            run(['pebble', 'build'], cwd=work, env={**os.environ, 'SEGMENTO_DEMO': '1'}, timeout=600)
            pbw = next((work / 'build').glob('*.pbw'))
            for device, platform in DEVICES.items():
                print(f'Capturing {device}/{name}.png', flush=True)
                run(['pebble', 'install', '--emulator', platform, str(pbw)], timeout=180)
                time.sleep(5)
                out = ROOT / 'store' / device / (name + '.png')
                out.parent.mkdir(exist_ok=True)
                run(['pebble', 'screenshot', '--emulator', platform, '--no-open', str(out)], timeout=90)


if __name__ == '__main__':
    main()
