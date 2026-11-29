# Claude Skills

Claude で使うスキルとサブエージェントを自分用に雑多にまとめたリポジトリです。
思いつくままに更新予定

## 中身

### UIデザイン

AI にUIを作らせるときの、デザインのためのスキルです。

| スキル | 役割 | 使う範囲 |
|---|---|---|
| [ui-subtraction](skills/ui-subtraction/SKILL.md) | 何を見せて何を削るか、動きをどこで使うか。補足を足す前に「削れないか・後回しにできないか・形や操作への反応で伝えられないか」を順に検討する | すべてのプロジェクト共通 |
| [design-system-from-site](skills/design-system-from-site/SKILL.md) | 参考サイトやコードから見た目と動きの決まりを取り出してデザインシステムにまとめ、部品をトレースし、元にない部分を同じ考え方で補う | プロジェクトごと |

見た目（書体・色・形・動きの値）はプロジェクトごとのデザインシステムで決め、`ui-subtraction` はその範囲の中で情報の絞り方だけを決めます。

### Codex・Gemini を使う

Claude Code から、ほかのモデルの CLI を呼び出して画像生成や作業の委譲をします。どちらもアカウントのログインで動くので、API キーは要りません。

| 名前 | 種類 | 役割 |
|---|---|---|
| [gpt-image](skills/gpt-image/SKILL.md) | スキル | Codex CLI 経由で GPT の画像生成を使う。画像生成を頼まれたときの既定 |
| [codex](agents/codex.md) | サブエージェント | Codex（GPT）にコードレビューや調査を任せ、セカンドオピニオンを返す。既定は読み取り専用 |
| [gemini-image](skills/gemini-image/SKILL.md) | スキル | Antigravity CLI 経由で Gemini の画像生成を使う。画像内の日本語や和風・イラスト調を重視したいとき |
| [gemini](agents/gemini.md) | サブエージェント | Gemini にコードレビューや調査を任せ、セカンドオピニオンを返す。シェルコマンドは使わせず、ファイルを読んで調べる |

必要なもの:

- スキルを使う端末: **Mac または Windows の Claude Code**。画像生成スキルは、Mac では `generate.sh`（zsh・`sips`・`plutil`）、Windows では `generate.ps1`（Windows PowerShell 5.1 以上）を使います。サブエージェント（`codex` / `gemini`）は Mac・Windows とも Bash ツール（Windows では Git Bash）で CLI を動かします。スキル自体はアカウントに入れておけばほかの端末にも同期されますが、claude.ai のアプリ（Web・スマホ）ではローカルの CLI を動かせないので、画像生成は使えません。
- `gpt-image` / `codex`: Codex CLI。PATH に `codex` が無ければ、Mac は ChatGPT.app 同梱版、Windows は Codex アプリ同梱版（`~/.codex` の中）を使います。初回はターミナルで `codex login`（Windows は Codex アプリでログインしてもよい）。
- `gemini-image` / `gemini`: Antigravity CLI（`agy`）。Mac は `curl -fsSL https://antigravity.google/cli/install.sh | bash`、Windows は PowerShell で `irm https://antigravity.google/cli/install.ps1 | iex` で入れ、初回は `agy` を対話モードで起動して Google アカウントでサインイン。

CLI のインストールとログインは、使う端末ごとに必要です。

## 入れ方

### スキル: Claude のアカウント設定から入れる（端末をまたいで使う）

1. スキルのフォルダを、フォルダごと ZIP にする。

   ```
   cd skills
   for s in */; do zip -qr "../${s%/}.zip" "$s" -x '*.DS_Store'; done
   ```

   `ui-subtraction.zip` の中に `ui-subtraction/SKILL.md` が入る形になります。
2. Claude の設定のスキルの画面から、ZIP をアップロードする。

同じアカウントでサインインした Claude（claude.ai・デスクトップ・スマホ）と Claude Code に同期されます。

### サブエージェント: 端末ごとにコピーする

サブエージェントはアカウント設定からは入れられないので、使う端末ごとに `agents/` の中のファイルを `~/.claude/agents/` にコピーします。

```
# Mac
cp agents/*.md ~/.claude/agents/
```

```powershell
# Windows
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\agents" | Out-Null
Copy-Item agents\*.md "$env:USERPROFILE\.claude\agents\"
```

### そのほかの入れ方

- Claude Code のプラグインとして入れる（入れるのは端末ごとです。アカウント設定で入れたスキルと重ならないよう、どちらか一方にしてください）:

  ```
  /plugin marketplace add SYM380/ClaudeSkills
  /plugin install sym-ui@sym-claude-skills
  /plugin install sym-image@sym-claude-skills
  /plugin install sym-agent@sym-claude-skills
  ```

  プラグインは分類ごとにまとめてあり、入れる・無効にするのはこの単位です。呼び出し名は「プラグイン名:スキル名」です。`/sym` と打つとこのリポジトリの候補が出て、`/sym-ui` のようにプラグイン名まで打つとその中のスキルが全部並びます。サブエージェントは `@sym` で出ます。

  | プラグイン | 中身 | 呼び出し名 |
  |---|---|---|
  | `sym-ui` | ui-subtraction, design-system-from-site | `/sym-ui:ui-subtraction` など |
  | `sym-image` | gpt-image, gemini-image | `/sym-image:gpt-image` など |
  | `sym-agent` | codex, gemini（サブエージェント） | `sym-agent:codex` など |

  アカウント設定から ZIP で入れた場合はプラグインの段がないので、`/ui-subtraction` のようにスキル名だけで呼び出します。

- ほかのエージェント（Codex、Cursor など）にスキルを入れる:

  ```
  npx skills add SYM380/ClaudeSkills
  ```

## 更新するとき

このリポジトリを正本にします。スキルやサブエージェントを直したら、ここにコミットしてから入れ直してください。

- スキル: ZIP を作り直して、Claude の設定からアップロードし直す
- サブエージェント: 各端末で `~/.claude/agents/` にコピーし直す
