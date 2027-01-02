# Claude Skills

Claude で使うスキルとサブエージェントを自分用に雑多にまとめたリポジトリです。
自動更新のためにパブリックにしていますが完全に自分用のため特になるものはありません。

## 入れ方（Claude Code のプラグイン）

使う端末ごとに、Claude Code で次を実行します。

```
/plugin marketplace add SYM380/ClaudeSkills
/plugin install sym-ui@sym-claude-skills
/plugin install sym-image@sym-claude-skills
/plugin install sym-agent@sym-claude-skills
/plugin install sym-3d@sym-claude-skills
```

プラグインは用途ごとに4つあり、入れる・無効にするのはこの単位です。必要なものだけ入れられます。

| プラグイン | 中身 | 呼び出し名 |
|---|---|---|
| `sym-ui` | ui-subtraction, design-system-from-site, tuning-panel, code-explainer | `/sym-ui:ui-subtraction` など |
| `sym-image` | gpt-image, gemini-image, seedream-image | `/sym-image:gpt-image` など |
| `sym-agent` | codex, gemini（サブエージェント） | `@sym-agent:codex` など |
| `sym-3d` | 3d-reference, 3d-model, 3d-motion, 3d-viewer | `/sym-3d:3d-reference` など |

呼び出し名は「プラグイン名:スキル名」です。`/sym` と打つとこのリポジトリの候補が出て、`/sym-ui` のようにプラグイン名まで打つとその中のスキルが全部並びます。サブエージェントは `@sym` で出ます。頼み方に合わせて Claude が自分で使うこともあります。

アカウント設定からも入れられます（[そのほかの入れ方](#そのほかの入れ方)）。重ならないよう、どちらか一方にしてください。

## 中身

### sym-ui: UIデザイン

AI にUIを作らせるときの、デザインのためのスキルです。

| スキル | 役割 | 使う範囲 |
|---|---|---|
| [ui-subtraction](plugins/sym-ui/skills/ui-subtraction/SKILL.md) | 何を見せて何を削るか。補足を足す前に「削れないか・後回しにできないか・形や操作への反応で伝えられないか」を順に検討する。操作への応答は削らず、因果が分かり触って気持ちいい動きで応える | すべてのプロジェクト共通 |
| [design-system-from-site](plugins/sym-ui/skills/design-system-from-site/SKILL.md) | 参考サイトやコードから見た目と動きの決まりを取り出してデザインシステムにまとめ、部品をトレースし、元にない部分を同じ考え方で補う | プロジェクトごと |
| [tuning-panel](plugins/sym-ui/skills/tuning-panel/SKILL.md) | 「調整メニューを作って」と頼まれたときに、開発中のアプリへ、見た目や動きの値をその場で動かしてプレビューできる調整メニューを入れる。変えた値は差分か全部をコピーしてエージェントに渡す。プラットフォームを問わない決まりだけを定め、実装はプロジェクトごとに作る | 開発中だけ |
| [code-explainer](plugins/sym-ui/skills/code-explainer/SKILL.md) | 作品やコードの仕組みを、処理の順に、動く図と短い文で解説するページを作る。図は作品と同じコードで動かし、載せる数値は今のコードで確かめる | 仕組みの解説を頼まれたとき |

見た目（書体・色・形・動きの値）はプロジェクトごとのデザインシステムで決め、`ui-subtraction` はその範囲の中で情報の絞り方だけを決めます。

### sym-image: 画像生成

ほかのモデルの CLI や API を呼び出して画像を作ります。

| スキル | 役割 |
|---|---|
| [gpt-image](plugins/sym-image/skills/gpt-image/SKILL.md) | Codex CLI 経由で GPT の画像生成を使う。画像生成を頼まれたときの既定 |
| [gemini-image](plugins/sym-image/skills/gemini-image/SKILL.md) | Antigravity CLI 経由で Gemini の画像生成を使う。画像内の日本語や和風・イラスト調を重視したいとき |
| [seedream-image](plugins/sym-image/skills/seedream-image/SKILL.md) | BytePlus ModelArk の API 経由で Seedream を使う。4K などの高解像度、写真のようなリアルさ、複数の参照画像を組み合わせた編集を重視したいとき。API キーが要り、1枚ごとに課金される |

Mac では `generate.sh`（zsh・`sips`・`plutil`）、Windows では `generate.ps1`（Windows PowerShell 5.1 以上）を使います。

### sym-agent: ほかのモデルに任せる

ほかのモデルの CLI に作業を任せ、セカンドオピニオンを返すサブエージェントです。

| サブエージェント | 役割 |
|---|---|
| [codex](plugins/sym-agent/agents/codex.md) | Codex（GPT）にコードレビューや調査を任せる。既定は読み取り専用 |
| [gemini](plugins/sym-agent/agents/gemini.md) | Gemini にコードレビューや調査を任せる。シェルコマンドは使わせず、ファイルを読んで調べる |

Mac・Windows とも Bash ツール（Windows では Git Bash）で CLI を動かします。

### sym-3d: 3Dモデル制作

イラスト・写真・キーワードから、映像などに使える3Dモデル（GLB / FBX / .blend）を作り、動きまで付けます。4つは工程順に並んでいて、`3d-reference` から始めます。画像・動画・造形の各段階で確認を挟みます。

| スキル | 役割 |
|---|---|
| [3d-reference](plugins/sym-3d/skills/3d-reference/SKILL.md) | 用途・ポリゴン数・動きを決め、寸法のそろった三面図を作る |
| [3d-model](plugins/sym-3d/skills/3d-model/SKILL.md) | Tripo で形の元を作り、部品ごとに四角形の面を張り直す。硬い製品は寸法から組む |
| [3d-motion](plugins/sym-3d/skills/3d-motion/SKILL.md) | 骨を入れ、関節を曲げて崩れないかを検査してから、生成した動画を参考に歩き・走り・開閉などを付け、全コマでめり込みとねじれを検査する。腕を上げた形は体の寸法から整え、言葉で決まらない見た目は、目標の絵を選んでもらって合わせる |
| [3d-viewer](plugins/sym-3d/skills/3d-viewer/SKILL.md) | ブラウザで回して確認できるビューアを作る。ワイヤーフレーム、ボーン、部品の表示、参考動画との並列再生 |

### sym-image・sym-agent に必要なもの

`seedream-image` 以外はアカウントのログインで動くので、API キーは要りません。CLI のインストールとログインは、使う端末ごとに必要です。

- 端末: **Mac または Windows の Claude Code**。claude.ai のアプリ（Web・スマホ）ではローカルの CLI を動かせないので使えません。
- `gpt-image` / `codex`: Codex CLI。PATH に `codex` が無ければ、Mac は ChatGPT.app 同梱版、Windows は Codex アプリ同梱版（`~/.codex` の中）を使います。初回はターミナルで `codex login`（Windows は Codex アプリでログインしてもよい）。
- `gemini-image` / `gemini`: Antigravity CLI（`agy`）。Mac は `curl -fsSL https://antigravity.google/cli/install.sh | bash`、Windows は PowerShell で `irm https://antigravity.google/cli/install.ps1 | iex` で入れ、初回は `agy` を対話モードで起動して Google アカウントでサインイン。
- `seedream-image`: CLI は要らず、BytePlus ModelArk の API キーが要る（従量課金）。コンソールでキーを作り、使うモデルを開通してから、環境変数 `ARK_API_KEY` か `~/.config/sym-image/ark_api_key` に置く。Claude Code のクラウド環境で使うときは、クラウド環境のネットワークシークレットにも保存する。保存の手順は [SKILL.md](plugins/sym-image/skills/seedream-image/SKILL.md#api-キーの準備) に。

### sym-3d に必要なもの

動作を確かめたのは Windows の Claude Code（Git Bash）だけです。Mac 用の場所も探しますが、試していません。

- Blender 5.1 と、numpy・Pillow・scipy の入った Python（動画を扱う工程では `av` も）。場所は `~/.config/sym-3d/env.sh` に書く。なければよくある場所を探す

  ```
  BLENDER="/c/Program Files/Blender Foundation/Blender 5.1/blender.exe"
  PY="/c/path/to/python.exe"
  ```
- `3d-reference`: Codex へのログイン（`gpt-image` と同じ）
- `3d-model`: Tripo の CLI とログイン。1回の生成ごとに課金される（始める前に金額を確認する）。寸法から組む製品だけなら要らない
- `3d-motion`: 参考動画に MiniMax H3 を使う。**使えるのは `local-comfyui` スキルが入っている環境だけ**で、このリポジトリには含まない。見当たらなければ、スキルが止まって確認する

`3d-model/references/flow_reference.png` は Blender Studio の Human Base Meshes（CC0）を撮ったものです。ビューアは three.js（MIT）を CDN から読み込みます。

## そのほかの入れ方

### スキル: Claude のアカウント設定から入れる（端末をまたいで使う）

claude.ai・デスクトップ・スマホでもスキルを使いたいときの入れ方です。同じアカウントでサインインした Claude と Claude Code に同期されます。プラグインの段がないので、`/ui-subtraction` のようにスキル名だけで呼び出します。

1. スキルのフォルダを、フォルダごと ZIP にする。

   ```
   for d in plugins/*/skills/*/; do s=$(basename "$d"); (cd "$(dirname "$d")" && zip -qr "$OLDPWD/$s.zip" "$s" -x '*.DS_Store' '*__pycache__*'); done
   ```

   リポジトリの直下に `ui-subtraction.zip` などができ、その中に `ui-subtraction/SKILL.md` が入る形になります。
2. Claude の設定のスキルの画面から、ZIP をアップロードする。

### サブエージェント: 端末ごとにコピーする

サブエージェントはアカウント設定からは入れられないので、プラグインを使わない場合は、使う端末ごとに `~/.claude/agents/` にコピーします。

```
# Mac
cp plugins/sym-agent/agents/*.md ~/.claude/agents/
```

```powershell
# Windows
New-Item -ItemType Directory -Force "$env:USERPROFILE\.claude\agents" | Out-Null
Copy-Item plugins\sym-agent\agents\*.md "$env:USERPROFILE\.claude\agents\"
```

### ほかのエージェント（Codex、Cursor など）にスキルを入れる

```
npx skills add SYM380/ClaudeSkills
```

## 構成

```
.claude-plugin/marketplace.json   マーケットプレイス sym-claude-skills（プラグインの一覧）
plugins/
  sym-ui/.claude-plugin/plugin.json      プラグインの名前と説明
  sym-ui/skills/<スキル>/SKILL.md
  sym-image/.claude-plugin/plugin.json
  sym-image/skills/<スキル>/SKILL.md
  sym-agent/.claude-plugin/plugin.json
  sym-agent/agents/<サブエージェント>.md
  sym-3d/.claude-plugin/plugin.json
  sym-3d/skills/<スキル>/SKILL.md
```

フォルダの分け方が、そのままプラグインの分け方です。スキルを足すときは、入れたいプラグインの `skills/` にフォルダを置くだけで読み込まれます。新しいプラグインを作るときは、`plugins/` にフォルダと `.claude-plugin/plugin.json` を作り、`marketplace.json` に1件足します。

`plugin.json` には `version` を書いていません。書かないとコミットごとに新しい版として扱われ、`main` に入れた変更がそのまま更新として届きます。

## 更新するとき

このリポジトリを正本にします。スキルやサブエージェントを直したら、ここにコミットしてから入れ直してください。

- プラグイン: `/plugin marketplace update sym-claude-skills` のあと、`/plugin` の画面で更新するか、`claude plugin update sym-ui@sym-claude-skills` のように更新して、Claude Code を再起動する
- アカウント設定のスキル: ZIP を作り直して、Claude の設定からアップロードし直す
- コピーしたサブエージェント: 各端末で `~/.claude/agents/` にコピーし直す
