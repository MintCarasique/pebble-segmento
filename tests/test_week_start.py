"""Test the production week_start() around both Warsaw DST changes."""
from pathlib import Path
import os
import subprocess
import tempfile

source = Path('src/c/values.c').read_text()
start = source.index('static time_t week_start(')
end = source.index('\n}\n', start) + 2
function = source[start:end]
harness = r'''
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include <assert.h>
#define SECONDS_PER_HOUR 3600
#define SECONDS_PER_DAY 86400
FUNCTION
static time_t date(int year, int month, int day) {
  struct tm t = {0}; t.tm_year = year - 1900; t.tm_mon = month - 1;
  t.tm_mday = day; t.tm_isdst = -1; return mktime(&t);
}
int main(void) {
  setenv("TZ", "Europe/Warsaw", 1); tzset();
  assert(week_start(date(2026, 3, 31)) == date(2026, 3, 25));
  assert(week_start(date(2026, 10, 27)) == date(2026, 10, 21));
  assert(week_start(date(2027, 1, 2)) == date(2026, 12, 27));
  puts("calendar week tests passed");
}
'''.replace('FUNCTION', function)
with tempfile.TemporaryDirectory() as tmp:
    src = Path(tmp) / 'test.c'
    src.write_text(harness)
    executable = Path(tmp) / 'test'
    subprocess.run(['cc', '-std=c11', '-D_POSIX_C_SOURCE=200809L', '-Wall', '-Wextra', '-Werror', str(src), '-o', str(executable)], check=True)
    subprocess.run([str(executable)], check=True, env=os.environ)
