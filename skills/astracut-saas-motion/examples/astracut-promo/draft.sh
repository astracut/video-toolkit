#!/bin/bash
# WORK=dir ./draft.sh NAME "x f0 f1 step [cols] [width]" ...   half-size export and one contact sheet x.png per range
here=$(cd "$(dirname "$0")" && pwd); W=${WORK:?set WORK to the work folder}; F=${FILM:-$here/promo.py}
export PYTHONIOENCODING=utf-8 DRAFT=${DRAFT:-0.5}; n=$1; shift
python -X utf8 "$F" "$n" x --root "$W" 2>&1 | tail -3 | cut -c1-300; ffprobe -v error -show_entries format=duration -of csv "$W/out/$n.mp4" || exit 1
for s in "$@"; do set -- $s; python -X utf8 "$here/../../scripts/view.py" "$W/out/$n.mp4" "$W/out/$1.png" $2 $3 $4 ${5:-6} ${6:-400}; done
