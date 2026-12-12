---
name: seedream-image
description: BytePlus ModelArk の API 経由で ByteDance の Seedream を使い、画像ファイルを作る。ユーザーが「Seedreamで画像」「seedream-image」と頼んだとき、または 4K などの高解像度、写真のようにリアルな画像、複数の参照画像を組み合わせた編集（人物や商品を保ったまま背景・服・構図を変えるなど）を重視したいときに使う。1枚ごとに料金がかかる。指定が無い一般的な画像生成は gpt-image スキルを使う。
---

# Seedream 画像生成（BytePlus ModelArk API 経由）

BytePlus ModelArk の画像生成 API で Seedream を呼ぶ。ほかの画像スキルと違って **API キーが必要で、1枚ごとに課金される**（数セント程度。正確な料金は BytePlus の料金ページで確認）。1枚あたり 10〜30 秒ほどかかる。

既定のモデルは `dola-seedream-5-5-261028`（Seedream 5.5）。環境変数 `SEEDREAM_MODEL` で別のモデル ID に変えられる（例: `dola-seedream-5-0-pro-260628`）。

## 手順

1. ユーザーの依頼から次を決める。足りなければ妥当な既定値で進める（質問で止めない）。
   - **プロンプト**: 被写体・構図・画風・色・光・雰囲気を具体的に書く。Seedream は英語と中国語のプロンプトが最も安定するので、日本語の依頼は英語に直して渡すとよい。画像内に文字を入れたい場合は文字列を引用符で明示する（英数字のほうが崩れにくい）。
   - **サイズ**: `landscape`（既定・2560x1440）/ `portrait`（1440x2560）/ `square`（2048x2048）。ほかに `<幅>x<高さ>`（例: `3840x2160`）や `2K`・`4K` をそのまま渡せる。`2K`・`4K` のときは比率をモデルがプロンプトから決めるので、比率もプロンプトに書く。
   - **出力パス**: 指定がなければ現在の作業ディレクトリの `out/<内容を表す英語スラッグ>.png`。既存ファイルを上書きしないよう、同名があれば `-2` などを付ける。拡張子は `.png` か `.jpg`。
   - **参照画像**: 既存画像の編集・スタイル参照・複数画像の合成なら、そのパスを渡す（複数可。10枚程度まで）。プロンプトでは渡した順に「image 1」「image 2」と呼んで指示する（例: `Put the person in image 1 into the scene of image 2`）。

2. このスキルのフォルダ（この SKILL.md がある場所）にあるスクリプトを、OS に合わせて実行する（timeout は 600000 を指定）。フォルダの場所は入れ方によって違うので、決め打ちせずに確認する。分からなければ `find ~/.claude -path '*/seedream-image/scripts/*'` などで探す。複数枚なら `run_in_background` で並列に走らせてよい。

   **Mac**（Bash ツールで `scripts/generate.sh`）:

   ```bash
   zsh <スキルのフォルダ>/scripts/generate.sh <出力パス.png> "<プロンプト>" [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]
   ```

   **Windows**（PowerShell ツールで `scripts/generate.ps1`。引数は Mac 版と同じ並び）:

   ```powershell
   & '<スキルのフォルダ>\scripts\generate.ps1' '<出力パス.png>' '<プロンプト>' [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]
   ```

   PowerShell では、プロンプトに `'` を含めるときは `''` と2つ重ねる。

3. 成功すると保存先の絶対パス、解像度、使ったモデルとサイズが出力される。**必ず Read で画像を開いて中身を確認する。**
   - 依頼と明らかに違う（要素の欠落、文字崩れ、比率違いなど）なら、プロンプトを具体化して1回だけ作り直す。課金されるので、それ以上は作り直さずに現状を見せてユーザーに判断を仰ぐ。

4. **生成した画像をチャットに表示する（必須）。** `SendUserFile` ツールが使える環境なら、確認を終えた最終画像を `display: "render"`、`status: "normal"` で送る（複数枚なら1回の呼び出しでまとめて送る。作り直す前の失敗作は送らない）。ツールが無い環境では、画像パスをリンクで示す。

5. ユーザーには保存先をリンク付きで伝え、どんな画像になったかを1〜2文で説明する。修正版を作る場合は前の画像を参照画像として渡すと一貫性が保てる。

## API キーの準備

スクリプトは環境変数 `ARK_API_KEY` を読み、無ければ `~/.config/sym-image/ark_api_key`（Windows は `%USERPROFILE%\.config\sym-image\ark_api_key`）を読む。デスクトップアプリから使う場合は環境変数が届かないことがあるので、ファイルに置くのが確実。

Claude Code のクラウド環境（claude.ai/code など）では、PC に置いたキーは見えない。キーはクラウド環境の**ネットワークシークレット**に、ホスト `ark.ap-southeast.bytepluses.com`・`Authorization: Bearer` で保存してもらう。`request_credential` ツールがあればそれで入力欄を出す。無ければ、セッションのタイトルバーにある環境メニューの「編集」から追加してもらう。保存したキーはコンテナの中には入らず、通信の途中でプロキシが付け足す。スクリプトはクラウド環境（`CLAUDE_CODE_REMOTE=true`）でキーが見つからないとき、仮の値で送ってプロキシに差し替えさせる。クラウド環境の普通の環境変数にはキーを入れない（平文で保存され、セッション内のどのコマンドからも読める）。

キーはユーザー自身に用意・保存してもらう。**チャットにキーを貼ってもらわない**（貼られたら、そのキーは無効にして作り直すよう勧める）。案内する手順:

1. BytePlus のコンソールで ModelArk を開き、API キーを作る。使うモデル（Seedream 5.5 など）が未開通なら、モデルの開通（Activate）もしておく。
2. ターミナルでキーを保存する（入力は画面に出ない）。

   Mac:

   ```bash
   mkdir -p ~/.config/sym-image && read -rs "k?ARK API Key: " && print -r -- "$k" > ~/.config/sym-image/ark_api_key && chmod 600 ~/.config/sym-image/ark_api_key && unset k
   ```

   Windows（PowerShell）:

   ```powershell
   New-Item -ItemType Directory -Force "$HOME\.config\sym-image" | Out-Null; $k = Read-Host 'ARK API Key' -AsSecureString; [Net.NetworkCredential]::new('', $k).Password | Set-Content -NoNewline "$HOME\.config\sym-image\ark_api_key"
   ```

## 失敗したとき

- **前提**: インターネットに出られるシェル（Mac・Linux は zsh と curl、Windows は PowerShell 5.1 以上）が必要。Claude Code のクラウド環境でも使える。claude.ai のチャット（Web・スマホ）のようにシェルを動かせない環境では使えないので、その旨をユーザーに伝え、Claude Code で頼むよう案内する。
- `API キーがありません`: 上の「API キーの準備」をユーザーに案内する。
- `AuthenticationError` など認証のエラー（HTTP 401）: キーが違うか無効。ユーザーにキーを作り直して保存し直してもらう。クラウド環境では、ネットワークシークレットが未保存か、保存した直後でまだ反映されていないこともある（1分ほど待って1回だけやり直す）。
- モデルが見つからない・未開通のエラー（HTTP 404 など）: BytePlus のコンソールでそのモデルを開通してもらうか、`SEEDREAM_MODEL` に使えるモデル ID を指定して作り直す。モデル ID は新しい版が出ると変わるので、コンソールのモデル一覧で確認する。
- `InvalidParameter`（HTTP 400）: メッセージを読んで直す。サイズが原因なら `landscape` などの既定か `2K` に戻す。参照画像が大きすぎるなら縮小してから渡す。
- 内容の審査で弾かれた（`SensitiveContent` など）: プロンプトの表現を変えて作り直すか、ユーザーに伝える。
- `受け取った画像は ... 形式ですが、変換できないため` と出た: 保存は済んでいるが、拡張子と中身の形式が違う。必要なら拡張子を中身に合わせて直す。
