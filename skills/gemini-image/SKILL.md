---
name: gemini-image
description: Antigravity CLI（agy）経由で Gemini の画像生成を使い、画像ファイルを作る。ユーザーが「Geminiで画像」「gemini-image」と頼んだとき、または画像内の日本語テキストや和風・イラスト調を重視したいときに使う。GPT で作りたい場合や指定が無い一般的な画像生成は gpt-image スキルを使う。参照画像を渡した編集・バリエーション生成にも使える。
---

# Gemini 画像生成（Antigravity CLI 経由）

Antigravity CLI の `image-generator` サブエージェントで画像を生成する。Google アカウントのログインで動くので API キーは不要。1枚あたり 50〜90 秒ほどかかる。

## 手順

1. ユーザーの依頼から次を決める。足りなければ妥当な既定値で進める（質問で止めない）。
   - **プロンプト**: 被写体・構図・画風・色・光・雰囲気を具体的に書く。日本語でよい。画像内に文字を入れたい場合は文字列を「」で明示する。
   - **比率**: `landscape`（既定・16:9 程度）/ `portrait`（9:16 程度）/ `square`（1:1）
   - **出力パス**: 指定がなければ現在の作業ディレクトリの `out/<内容を表す英語スラッグ>.png`。既存ファイルを上書きしないよう、同名があれば `-2` などを付ける。拡張子が `.png` なら PNG に、`.jpg` なら JPEG に変換して保存される。
   - **参照画像**: 既存画像の編集やスタイル参照なら、そのパスを渡す。

2. このスキルのフォルダ（この SKILL.md がある場所）にあるスクリプトを、OS に合わせて実行する（timeout は 600000 を指定）。フォルダの場所は入れ方によって違うので、決め打ちせずに確認する。分からなければ `find ~/.claude -path '*/gemini-image/scripts/*'` などで探す。複数枚なら `run_in_background` で並列に走らせてよい。

   **Mac**（Bash ツールで `scripts/generate.sh`）:

   ```bash
   zsh <スキルのフォルダ>/scripts/generate.sh <出力パス.png> "<プロンプト>" [landscape|portrait|square] [参照画像...]
   ```

   **Windows**（PowerShell ツールで `scripts/generate.ps1`。引数は Mac 版と同じ並び）:

   ```powershell
   & '<スキルのフォルダ>\scripts\generate.ps1' '<出力パス.png>' '<プロンプト>' [landscape|portrait|square] [参照画像...]
   ```

   PowerShell では、プロンプトに `'` を含めるときは `''` と2つ重ねる。

3. 成功すると保存先の絶対パスと解像度が出力される。**必ず Read で画像を開いて中身を確認する。**
   - Gemini は依頼していない文字（看板・落款・タイトルなど）を画像に描き込みやすい。不要なら「画像内に文字を入れない」とプロンプトに明記して作り直す。
   - 依頼と明らかに違うなら、プロンプトを具体化して1回だけ作り直す。それでもだめなら現状を見せてユーザーに判断を仰ぐ。

4. **生成した画像をチャットに表示する（必須）。** `SendUserFile` ツールが使える環境なら、確認を終えた最終画像を `display: "render"`、`status: "normal"` で送る（複数枚なら1回の呼び出しでまとめて送る。作り直す前の失敗作は送らない）。ツールが無い環境では、画像パスをリンクで示す。

5. ユーザーには保存先をリンク付きで伝え、どんな画像になったかを1〜2文で説明する。

## 失敗したとき

- **前提**: Mac・Windows の Claude Code など、ローカルのシェルで agy を動かせる環境が必要。claude.ai のアプリ（Web・スマホ）のようにローカルの CLI を動かせない環境では使えないので、その旨をユーザーに伝え、PC の Claude Code で頼むよう案内する。
- `agy（Antigravity CLI）が見つかりません`: ユーザーにターミナルでインストールしてもらう（スクリプトのダウンロードと実行になるので、ユーザー自身に実行してもらう）。
  - Mac: `curl -fsSL https://antigravity.google/cli/install.sh | bash`
  - Windows（PowerShell）: `irm https://antigravity.google/cli/install.ps1 | iex`
- `authentication required`: ユーザーにターミナルで `agy` を一度対話モードで起動し、Google アカウントでサインインしてもらう（PATH に無い場合、Mac は `~/.local/bin/agy`、Windows は `%LOCALAPPDATA%\agy\bin\agy.exe`）。
- `画像が生成されませんでした`: 表示された agy の回答を読む。画像は `~/.gemini/antigravity-cli/brain/<会話ID>/` に遅れて出ることがあるので、そこを確認して手動でコピーして救済してよい。
