#!/bin/zsh
# GPT（Codex の組み込み image_gen）で画像を1枚生成し、指定パスに保存する。
# 使い方: generate.sh <出力パス.png> <プロンプト> [landscape|portrait|square] [参照画像...]
set -e

if [[ $# -lt 2 ]]; then
  echo "使い方: $0 <出力パス.png> <プロンプト> [landscape|portrait|square] [参照画像...]" >&2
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

SCRIPT_DIR="${0:A:h}"
CODEX_SH="$SCRIPT_DIR/codex.sh"

mkdir -p "${OUT:h}"
OUT_ABS="${OUT:A}"
LOG_DIR="$(mktemp -d)"

case "$ASPECT" in
  portrait) ASPECT_TEXT="縦長（1024x1536）" ;;
  square)   ASPECT_TEXT="正方形（1024x1024）" ;;
  *)        ASPECT_TEXT="横長（1536x1024）" ;;
esac

IMAGE_ARGS=()
for r in "${REFS[@]}"; do IMAGE_ARGS+=(-i "${r:A}"); done

# 消費を抑えるため、Codex には生成だけをさせる（説明書きの読み込み・コピー・サイズ確認などの手順を省く）。
# 保存はこのスクリプトが ~/.codex/generated_images/<thread_id>/ から回収して行う。
INSTRUCTION="スキルの説明書き（SKILL.md など）は読まずに、組み込みの画像生成ツールを今すぐ1回だけ呼んで画像を1枚生成してください。
API キーやスクリプトは使わず、シェルコマンドも実行しないこと。生成後のファイル操作も不要です。
画像の比率: ${ASPECT_TEXT}
画像の内容: ${PROMPT}
生成が終わったら「完了」とだけ答えてください。"

zsh "$CODEX_SH" exec --skip-git-repo-check --ephemeral -s read-only \
  -c model_reasoning_effort=low -C "$LOG_DIR" "${IMAGE_ARGS[@]}" \
  --json "$INSTRUCTION" </dev/null >"$LOG_DIR/events.jsonl" 2>"$LOG_DIR/stderr.txt" || {
  echo "codex exec が失敗しました。ログ: $LOG_DIR" >&2
  tail -20 "$LOG_DIR/stderr.txt" "$LOG_DIR/events.jsonl" >&2
  exit 1
}

THREAD_ID="$(sed -n 's/.*"thread_id":"\([^"]*\)".*/\1/p' "$LOG_DIR/events.jsonl" | head -1)"
IMGS=("$HOME/.codex/generated_images/$THREAD_ID"/*.(png|jpg|jpeg|webp)(N.om))
if [[ -z "$THREAD_ID" || -z "${IMGS[1]}" ]]; then
  echo "画像が生成されませんでした（thread: ${THREAD_ID:-不明}）。ログ: $LOG_DIR/events.jsonl" >&2
  grep '"agent_message"' "$LOG_DIR/events.jsonl" | tail -3 >&2
  exit 1
fi
IMG="${IMGS[1]}"

# 出力拡張子に合わせて保存（png 以外が来たら変換する）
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

# 消費の目安（入力・キャッシュ・出力トークン）を記録のため出す
USAGE="$(grep '"turn.completed"' "$LOG_DIR/events.jsonl" | tail -1 | sed -n 's/.*"usage":\({[^}]*}\).*/\1/p')"
rm -rf "$LOG_DIR"
echo "$OUT_ABS"
file "$OUT_ABS"
[[ -n "$USAGE" ]] && echo "usage: $USAGE"
true
