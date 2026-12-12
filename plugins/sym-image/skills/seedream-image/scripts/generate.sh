#!/bin/zsh
# Seedream（BytePlus ModelArk の画像生成 API）で画像を1枚生成し、指定パスに保存する。
# 使い方: generate.sh <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]
# API キーは環境変数 ARK_API_KEY か ~/.config/sym-image/ark_api_key から読む。
# Claude Code のクラウド環境では、キーはネットワークシークレットに保存し、通信の途中でプロキシが付け足す。
# モデルは環境変数 SEEDREAM_MODEL で変えられる（既定: dola-seedream-5-5-261028）。
set -e

if [[ $# -lt 2 ]]; then
  echo "使い方: $0 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]" >&2
  exit 2
fi

OUT="$1"; PROMPT="$2"; SIZE_ARG=landscape
shift 2
if [[ "$1" =~ '^(landscape|portrait|square|[1-4]K|[0-9]+x[0-9]+)$' ]]; then
  SIZE_ARG="$1"; shift
fi
REFS=("$@")

# 既存ファイルがあると生成失敗でも成功と誤判定するので、上書きは拒否する
if [[ -e "$OUT" ]]; then
  echo "出力先が既に存在します: $OUT（別名を指定してください）" >&2
  exit 2
fi

KEY="${ARK_API_KEY:-}"
KEY_FILE="$HOME/.config/sym-image/ark_api_key"
if [[ -z "$KEY" && -r "$KEY_FILE" ]]; then
  KEY="$(<"$KEY_FILE")"; KEY="${KEY//[[:space:]]/}"
fi
# クラウド環境ではキーがコンテナの中に無いので、仮の値で送ってプロキシに本物と差し替えてもらう
if [[ -z "$KEY" && "${CLAUDE_CODE_REMOTE:-}" == true ]]; then
  KEY=injected-by-proxy
fi
if [[ -z "$KEY" ]]; then
  echo "API キーがありません。環境変数 ARK_API_KEY を設定するか、$KEY_FILE にキーを保存してください" >&2
  exit 3
fi

MODEL="${SEEDREAM_MODEL:-dola-seedream-5-5-261028}"
BASE_URL="${SEEDREAM_BASE_URL:-https://ark.ap-southeast.bytepluses.com/api/v3}"

# 比率の名前は 2K 相当の画素数に置き換える。2K・4K などはそのまま渡す（比率はモデルがプロンプトから決める）
case "$SIZE_ARG" in
  landscape) SIZE=2560x1440 ;;
  portrait)  SIZE=1440x2560 ;;
  square)    SIZE=2048x2048 ;;
  *)         SIZE="$SIZE_ARG" ;;
esac

DST_EXT="${OUT:e:l}"
[[ "$DST_EXT" == jpeg ]] && DST_EXT=jpg
case "$DST_EXT" in
  png) FORMAT=png ;;
  jpg) FORMAT=jpeg ;;
  *)   echo "出力パスの拡張子は .png か .jpg にしてください: $OUT" >&2; exit 2 ;;
esac

for r in "${REFS[@]}"; do
  [[ -f "$r" ]] || { echo "参照画像が見つかりません: $r" >&2; exit 2; }
done

mkdir -p "${OUT:h}"
OUT_ABS="${OUT:A}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

json_str() {
  local s="$1"
  s="${s//\\/\\\\}"; s="${s//\"/\\\"}"
  s="${s//$'\n'/\\n}"; s="${s//$'\r'/\\r}"; s="${s//$'\t'/\\t}"
  s="${s//[[:cntrl:]]/}"
  print -rn -- "\"$s\""
}

# JSON から値を1つ取り出す（例: data.0.url）。Mac は plutil、無ければ jq か python3 を使う
json_get() {
  if command -v plutil >/dev/null 2>&1; then
    plutil -extract "$1" raw -o - "$2" 2>/dev/null || true
  elif command -v python3 >/dev/null 2>&1; then
    python3 -I -c 'import json,sys
v=json.load(open(sys.argv[2]))
try:
  for k in sys.argv[1].split("."): v=v[int(k)] if isinstance(v,list) else v[k]
  print(v if not isinstance(v,(dict,list)) else json.dumps(v,ensure_ascii=False))
except Exception: pass' "$1" "$2" 2>/dev/null || true
  elif command -v jq >/dev/null 2>&1; then
    jq -r --arg p "$1" 'getpath($p|split(".")|map(tonumber? // .)) // empty' "$2" 2>/dev/null || true
  fi
}

mime_of() {
  case "${1:e:l}" in
    png) echo png ;; jpg|jpeg) echo jpeg ;; webp) echo webp ;;
    bmp) echo bmp ;; tif|tiff) echo tiff ;; gif) echo gif ;;
    *) return 1 ;;
  esac
}

# リクエスト本文。参照画像は data URI にして埋め込む（大きくなるのでファイル経由で送る）
{
  print -rn -- '{"model":'; json_str "$MODEL"
  print -rn -- ',"prompt":'; json_str "$PROMPT"
  print -rn -- ',"size":'; json_str "$SIZE"
  print -rn -- ',"response_format":"b64_json","watermark":false,"sequential_image_generation":"disabled"'
  # output_format は Seedream 5 以降だけが受け付ける。4.x は JPEG で返るので保存時に変換する
  [[ "$MODEL" == *seedream-5* ]] && print -rn -- ",\"output_format\":\"$FORMAT\""
  if (( ${#REFS} )); then
    print -rn -- ',"image":['
    local_sep=""
    for r in "${REFS[@]}"; do
      m="$(mime_of "$r")" || { echo "参照画像の形式に対応していません（png・jpg・webp など）: $r" >&2; exit 2; }
      print -rn -- "$local_sep\"data:image/$m;base64,"
      base64 <"$r" | tr -d '\n'
      print -rn -- '"'
      local_sep=","
    done
    print -rn -- ']'
  fi
  print -rn -- '}'
} >"$WORK/body.json"

# キーをコマンドラインに出さないよう、ヘッダーはファイルから渡す
( umask 077; print -r -- "Authorization: Bearer $KEY" >"$WORK/auth" )

HTTP="$(curl -sS -o "$WORK/res.json" -w '%{http_code}' --max-time 300 \
  -H @"$WORK/auth" -H 'Content-Type: application/json' \
  --data-binary @"$WORK/body.json" "$BASE_URL/images/generations")" || {
  echo "Seedream API に接続できませんでした（$BASE_URL）" >&2
  exit 1
}

# 画像は応答の中に base64 で入れてもらう（別のホストから取りに行かずに済む）
json_get data.0.b64_json "$WORK/res.json" | tr -d '\n' >"$WORK/img.b64"
URL=""
[[ -s "$WORK/img.b64" ]] || URL="$(json_get data.0.url "$WORK/res.json")"
if [[ "$HTTP" != 200 || ( ! -s "$WORK/img.b64" && -z "$URL" ) ]]; then
  CODE="$(json_get error.code "$WORK/res.json")"; MSG="$(json_get error.message "$WORK/res.json")"
  [[ -z "$MSG" ]] && { CODE="$(json_get data.0.error.code "$WORK/res.json")"; MSG="$(json_get data.0.error.message "$WORK/res.json")"; }
  echo "画像が生成されませんでした（HTTP $HTTP, model: $MODEL, size: $SIZE）" >&2
  if [[ -n "$MSG" ]]; then echo "${CODE:+$CODE: }$MSG" >&2; else head -c 2000 "$WORK/res.json" >&2; echo >&2; fi
  exit 1
fi

if [[ -s "$WORK/img.b64" ]]; then
  base64 --decode <"$WORK/img.b64" >"$WORK/img" || { echo "画像データを読み取れませんでした" >&2; exit 1; }
else
  # base64 で返らなかったときは URL から取る（URL は期限付きなので、すぐに取得する）
  curl -sSf --max-time 120 -o "$WORK/img" "$URL" || { echo "画像のダウンロードに失敗しました: $URL" >&2; exit 1; }
fi

# 中身の形式を見て、出力拡張子と違えば変換する（Mac は sips）
case "$(file -b --mime-type "$WORK/img")" in
  image/png) SRC=png ;; image/jpeg) SRC=jpeg ;; image/webp) SRC=webp ;; *) SRC=other ;;
esac
if [[ "$SRC" == "$FORMAT" ]]; then
  cp "$WORK/img" "$OUT_ABS"
elif command -v sips >/dev/null 2>&1; then
  sips -s format "$FORMAT" "$WORK/img" --out "$OUT_ABS" >/dev/null
else
  cp "$WORK/img" "$OUT_ABS"
  echo "注意: 受け取った画像は $SRC 形式ですが、変換できないためそのまま保存しました" >&2
fi

echo "$OUT_ABS"
file "$OUT_ABS"
echo "model: $(json_get model "$WORK/res.json")  size: $(json_get data.0.size "$WORK/res.json")"
