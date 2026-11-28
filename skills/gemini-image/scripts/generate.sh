#!/bin/zsh
# Gemini（Antigravity CLI の image-generator サブエージェント）で画像を1枚生成し、指定パスに保存する。
# 使い方: generate.sh <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square] [参照画像...]
set -e

if [[ $# -lt 2 ]]; then
  echo "使い方: $0 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square] [参照画像...]" >&2
  exit 2
fi

OUT="$1"; PROMPT="$2"; ASPECT=landscape
shift 2
if [[ "$1" == (landscape|portrait|square) ]]; then
  ASPECT="$1"; shift
fi
REFS=("$@")

# 既存ファイルがあると生成失敗でも成功と誤判定するので、上書きは拒否する
if [[ -e "$OUT" ]]; then
  echo "出力先が既に存在します: $OUT（別名を指定してください）" >&2
  exit 2
fi

if command -v agy >/dev/null 2>&1; then
  AGY="$(command -v agy)"
elif [[ -x "$HOME/.local/bin/agy" ]]; then
  AGY="$HOME/.local/bin/agy"
else
  echo "agy（Antigravity CLI）が見つかりません。curl -fsSL https://antigravity.google/cli/install.sh | bash で導入してください" >&2
  exit 127
fi

mkdir -p "${OUT:h}"
OUT_ABS="${OUT:A}"
LOG_DIR="$(mktemp -d)"
BRAIN="$HOME/.gemini/antigravity-cli/brain"

case "$ASPECT" in
  portrait) ASPECT_TEXT="縦長（9:16 程度）" ;;
  square)   ASPECT_TEXT="正方形（1:1）" ;;
  *)        ASPECT_TEXT="横長（16:9 程度）" ;;
esac

# 参照画像は一時ディレクトリにコピーし、そこだけを agy に見せる（元のフォルダ全体を渡さない）
REF_TEXT=""
ADD_DIRS=()
if (( ${#REFS} )); then
  mkdir -p "$LOG_DIR/refs"
  for r in "${REFS[@]}"; do
    [[ -f "$r" ]] || { echo "参照画像が見つかりません: $r" >&2; exit 2; }
    cp "$r" "$LOG_DIR/refs/"
    REF_TEXT+=$'\n'"参照画像: $LOG_DIR/refs/${r:t}"
  done
  ADD_DIRS=(--add-dir "$LOG_DIR/refs")
fi

INSTRUCTION="image-generator サブエージェントを使って画像を1枚生成してください。
画像の比率: ${ASPECT_TEXT}
画像の内容: ${PROMPT}${REF_TEXT}
生成した画像のコピーや移動などのファイル操作はしないでください（呼び出し側で回収します）。"

"$AGY" -p "$INSTRUCTION" --output-format json "${ADD_DIRS[@]}" >"$LOG_DIR/result.json" 2>"$LOG_DIR/stderr.txt" || {
  echo "agy が失敗しました。ログ: $LOG_DIR" >&2
  cat "$LOG_DIR/stderr.txt" "$LOG_DIR/result.json" >&2
  exit 1
}

CONV_ID="$(plutil -extract conversation_id raw -o - "$LOG_DIR/result.json" 2>/dev/null || true)"
if [[ -z "$CONV_ID" ]]; then
  echo "会話 ID を取得できませんでした。agy の出力:" >&2
  cat "$LOG_DIR/result.json" >&2
  exit 1
fi

# -p はサブエージェントの完了前に戻ることがあるので、画像が書き出されるまで待つ（最大5分）
IMG=""
for _ in {1..100}; do
  IMGS=("$BRAIN/$CONV_ID"/*.(png|jpg|jpeg|webp)(N.om))
  if [[ -n "${IMGS[1]}" ]]; then
    SIZE1=$(stat -f %z "${IMGS[1]}"); sleep 2; SIZE2=$(stat -f %z "${IMGS[1]}")
    if [[ "$SIZE1" == "$SIZE2" && "$SIZE1" -gt 0 ]]; then
      IMG="${IMGS[1]}"; break
    fi
  fi
  sleep 3
done

# 書き込み途中や 0 バイトのまま時間切れになった場合も失敗扱いにする
if [[ -z "$IMG" ]]; then
  echo "画像が生成されませんでした（会話 ID: $CONV_ID）。agy の回答:" >&2
  plutil -extract response raw -o - "$LOG_DIR/result.json" >&2 2>/dev/null || cat "$LOG_DIR/result.json" >&2
  exit 1
fi

# 出力拡張子に合わせて保存（png 指定で jpg が来たら変換する）
SRC_EXT="${IMG:e:l}"; DST_EXT="${OUT_ABS:e:l}"
[[ "$SRC_EXT" == jpeg ]] && SRC_EXT=jpg
[[ "$DST_EXT" == jpeg ]] && DST_EXT=jpg
if [[ "$SRC_EXT" == "$DST_EXT" ]]; then
  cp "$IMG" "$OUT_ABS"
else
  case "$DST_EXT" in
    png) sips -s format png "$IMG" --out "$OUT_ABS" >/dev/null ;;
    jpg) sips -s format jpeg "$IMG" --out "$OUT_ABS" >/dev/null ;;
    *)   cp "$IMG" "$OUT_ABS" ;;
  esac
fi

rm -rf "$LOG_DIR"
echo "$OUT_ABS"
file "$OUT_ABS"
