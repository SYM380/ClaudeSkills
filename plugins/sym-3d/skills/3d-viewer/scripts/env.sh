#!/bin/bash
# Blender と Python の場所を決める。 bash env.sh → 見つけた場所を表示。ほかのスクリプトからは . env.sh
# 正は ~/.config/sym-3d/env.sh（BLENDER=… PY=… を書く。PATH を足してもよい）。なければよくある場所を探す
[ -f "$HOME/.config/sym-3d/env.sh" ] && . "$HOME/.config/sym-3d/env.sh"
export PYTHONUTF8=1
if [ -z "$BLENDER" ]; then for f in "$(command -v blender)" /Applications/Blender.app/Contents/MacOS/Blender "/c/Program Files/Blender Foundation"/Blender*/blender.exe; do [ -x "$f" ] && BLENDER="$f"; done; fi
if [ -z "$PY" ]; then for f in python3 python; do "$f" -c 'import numpy,PIL,scipy' 2>/dev/null && PY="$f" && break; done; fi
[ -n "$BLENDER" ] || echo "Blender が見つからない。~/.config/sym-3d/env.sh に BLENDER=\"…\" を書く" >&2
[ -n "$PY" ] || echo "numpy・Pillow・scipy の入った Python が見つからない。~/.config/sym-3d/env.sh に PY=\"…\" を書く" >&2
[ "${BASH_SOURCE[0]}" != "$0" ] || { echo "BLENDER=$BLENDER"; echo "PY=$PY"; }
