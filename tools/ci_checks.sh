#!/usr/bin/env bash
# Everything CI checks before packaging: generated skins match their generators, every skin
# carries the shared menu, the bridge compiles, and the unit tests pass. Used by check.yml,
# release-please.yml and release.yml so they can't drift apart.
set -euo pipefail
cd "$(dirname "$0")/.."

for g in visualizer:Visualizer/Visualizer.ini nowplaying:NowPlaying/NowPlaying.ini settings:Settings/Settings.ini; do
  name="${g%%:*}"; skin="Skins/MascotClock/${g#*:}"
  python "tools/gen_${name}.py" "/tmp/${name}.ini" > /dev/null
  diff <(tr -d '\r' < "/tmp/${name}.ini") <(tr -d '\r' < "$skin") > /dev/null \
    || { echo "::error::$skin is out of date: run tools/gen_${name}.py"; exit 1; }
done

python -m py_compile Skins/MascotClock/@Resources/NowPlaying/*.py tools/*.py

python tools/menu_keys.py
for f in Skins/MascotClock/Clock.ini Skins/MascotClock/NowPlaying/NowPlaying.ini Skins/MascotClock/Visualizer/Visualizer.ini; do
  grep -q '@Include2=#@#Menu.inc' "$f" || { echo "::error::$f does not include Menu.inc"; exit 1; }
done

pip install --quiet Pillow
python tools/test_sites.py
python tools/test_npdata.py
python tools/test_clock.py
echo "ci checks passed"
