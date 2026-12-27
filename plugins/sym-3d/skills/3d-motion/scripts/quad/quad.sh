#!/bin/bash
# 四つ足の動き。 sh quad.sh <造形.blend> <設定.json> <作業フォルダ C:/…> [動きの名前=参考動画,0 とするコマ,1周のコマ数 …]
# 骨入れ（全部の動き）→ 動きごとに、全コマ検査・2 方向の撮影・参考動画との比較。動きの名前だけ書けば比較なし
D="$(cd "$(dirname "$0")" && (pwd -W 2>/dev/null || pwd))"; . "$D/../env.sh"; [ -n "$BLENDER" ] && [ -n "$PY" ] || exit 1; M="$1"; J="$2"; O="${3:?作業フォルダを指定}"; shift 3; mkdir -p "$O"; rm -f "${O:?}"/{side,front,q}_*_[0-9]*.png "${O:?}"/{film,cmp}_*.png "${O:?}"/check_*.txt "${O:?}"/rig.{blend,glb,txt} "${O:?}"/gaits.json # 自分が作る物だけを消す
B(){ "$BLENDER" -b "$@"; }; F="--factory-startup --python-exit-code 1 --python"
B "$M" $F "$D/quad_rig.py" -- "$J" "$O" > "$O/rig.txt" 2>&1 || { tail -12 "$O/rig.txt"; exit 1; }; grep RESULT "$O/rig.txt"
for a in "$@"; do n=${a%%=*}; r=${a#*=}; v=${r%%,*}; z=$(echo "$r" | cut -d, -f2); p=$(echo "$r" | cut -d, -f3); [ "$r" = "$a" ] && p=8
 B "$O/rig.blend" $F "$D/quad_check.py" -- "$O" "$J" $n > "$O/check_$n.txt" 2>&1 & B "$O/rig.blend" $F "$D/quad_film.py" -- "$O" side_$n 90 $p .5 1.5 $n > "$O/f1.txt" 2>&1 & (B "$O/rig.blend" $F "$D/quad_film.py" -- "$O" front_$n 0 8 .5 1.4 $n > "$O/f2.txt" 2>&1; B "$O/rig.blend" $F "$D/quad_film.py" -- "$O" q_$n 40 8 .5 1.4 $n > "$O/f3.txt" 2>&1) & wait
 echo "── $n"; grep -E "RESULT|Error|line " "$O/check_$n.txt"; grep -E "Error|line " "$O"/f?.txt; "$PY" "$D/film_sheet.py" "$O" film_$n 8 front_$n q_$n; [ "$r" != "$a" ] && "$PY" -X utf8 "$D/compare.py" "$v" $z $p "$O/side_$n" $p "$O/cmp_$n.png"
done
