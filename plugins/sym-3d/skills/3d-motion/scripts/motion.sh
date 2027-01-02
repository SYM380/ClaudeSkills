#!/bin/bash
# sh motion.sh <造形.blend> <設定.json> <作業フォルダ>   骨入れ → 可動域の検査（不合格ならここで止まる。RANGE=0 で先へ進む）→ 全コマ検査（部品の組、ねじれ・細り・脚のくねり、足の滑り）と撮影（同時）
D="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"; . "$D/env.sh"; [ -n "$BLENDER" ] && [ -n "$PY" ] || exit 1; O="${3:?作業フォルダを指定}"; mkdir -p "$O"; rm -f "${O:?}"/{side,front,q}_[0-9]*.png "${O:?}"/walk.{png,json} "${O:?}"/rig.{blend,glb,txt} "${O:?}"/range*.{png,json,txt} "${O:?}"/anim.txt "${O:?}"/mc.{txt,json} # 自分が作る物だけを消す
B(){ "$BLENDER" -b "$@"; }; F="--factory-startup --python-exit-code 1 --python"
B "$1" $F "$D/rig.py" -- "$2" "$O" > "$O/rig.txt" 2>&1 || { tail -12 "$O/rig.txt"; exit 1; }; grep RESULT "$O/rig.txt"
B "$O/rig.blend" $F "$D/range_check.py" -- "$O/range" cfg="$2" > "$O/range.txt" 2>&1; R=$?; grep -E "RESULT|Error|line " "$O/range.txt"; [ $R = 0 ] || [ "$RANGE" = 0 ] || { echo "可動域の検査が不合格。range_*.png の赤い所を見て直す。動きはまだ見ない"; exit 1; }
[ -f "$O/walk.json" ] || { echo "歩きの設定がないので、ここまで。腕の付け根とひねりは test_moves.py で見る"; exit 0; }
B "$O/rig.blend" $F "$D/range_check.py" -- "$O/anim" cfg="$2" anim=1 > "$O/anim.txt" 2>&1 & B $F "$D/motion_check.py" -- "$O/rig.glb" "$O/mc" strict=0 > "$O/mc.txt" 2>&1 & B "$O/rig.blend" $F "$D/check.py" -- "$O" "$2" > "$O/check.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" side 90 8 > "$O/f1.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" front 0 8 > "$O/f2.txt" 2>&1 & B "$O/rig.blend" $F "$D/film.py" -- "$O" q 35 8 > "$O/f3.txt" 2>&1 & wait
grep -E "動き|コマ：|Error|line " "$O/anim.txt"; grep -E "不合格|総合|Error|line " "$O/mc.txt"; grep -E "RESULT|Error|line " "$O/check.txt"; grep -E "Error|line " "$O"/f?.txt; "$PY" "$D/film_sheet.py" "$O" walk 8 side front q
