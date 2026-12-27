#!/bin/bash
# sh motion.sh <造形.blend> <設定.json> <作業フォルダ>   骨入れ → 全コマ検査と撮影（同時）
D="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"; . "$D/env.sh"; [ -n "$BLENDER" ] && [ -n "$PY" ] || exit 1; O="${3:?作業フォルダを指定}"; mkdir -p "$O"; rm -f "${O:?}"/{side,front,q}_[0-9]*.png "${O:?}"/walk.{png,json} "${O:?}"/rig.{blend,glb,txt} # 自分が作る物だけを消す
B(){ "$BLENDER" -b "$@"; }; F="--factory-startup --python-exit-code 1 --python"
B "$1" $F "$D/rig.py" -- "$2" "$O" > "$O/rig.txt" 2>&1 || { tail -12 "$O/rig.txt"; exit 1; }; grep RESULT "$O/rig.txt"
B "$O/rig.blend" $F "$D/check.py" -- "$O" "$2" > "$O/check.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" side 90 8 > "$O/f1.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" front 0 8 > "$O/f2.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" q 35 8 > "$O/f3.txt" 2>&1 & wait
grep -E "RESULT|Error|line " "$O/check.txt"; grep -E "Error|line " "$O"/f?.txt; "$PY" "$D/film_sheet.py" "$O" walk 8 side front q
