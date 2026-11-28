#!/bin/zsh
# Codex CLI を探して実行するラッパー。PATH に codex が無ければ ChatGPT.app 同梱版を使う。
set -e

if command -v codex >/dev/null 2>&1; then
  CODEX="$(command -v codex)"
elif [[ -x /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex ]]; then
  CODEX=/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex
else
  echo "codex CLI が見つかりません（PATH にも ChatGPT.app 内にもありません）" >&2
  exit 127
fi

exec "$CODEX" "$@"
