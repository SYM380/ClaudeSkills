# GPT（Codex の組み込み image_gen）で画像を1枚生成し、指定パスに保存する。Windows 版（generate.sh と同じ動き）。
# 使い方: generate.ps1 <出力パス.png> <プロンプト> [landscape|portrait|square] [参照画像...]
param(
  [Parameter(Position = 0)][string]$Out,
  [Parameter(Position = 1)][string]$Prompt,
  [Parameter(Position = 2, ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'

if (-not $Out -or -not $Prompt) {
  [Console]::Error.WriteLine('使い方: generate.ps1 <出力パス.png> <プロンプト> [landscape|portrait|square] [参照画像...]')
  exit 2
}
$Aspect = 'landscape'
$Refs = @($Rest | Where-Object { $_ })
if ($Refs.Count -gt 0 -and $Refs[0] -in @('landscape', 'portrait', 'square')) {
  $Aspect = $Refs[0]; $Refs = @($Refs | Select-Object -Skip 1)
}

# 既存ファイルがあると生成失敗でも成功と誤判定するので、上書きは拒否する
if (Test-Path -LiteralPath $Out) {
  [Console]::Error.WriteLine("出力先が既に存在します: $Out（別名を指定してください）")
  exit 2
}
foreach ($r in $Refs) {
  if (-not (Test-Path -LiteralPath $r -PathType Leaf)) { [Console]::Error.WriteLine("参照画像が見つかりません: $r"); exit 2 }
}

# Codex CLI を探す。PATH に無ければ Codex アプリ同梱版を使う。
# 同じフォルダに codex-code-mode-host.exe が無い codex.exe はツールが動かないので後回しにする。
$cands = @()
$cmd = Get-Command codex -ErrorAction SilentlyContinue
if ($cmd -and $cmd.Source -notmatch '\\WindowsApps\\') { $cands += $cmd.Source }
$cands += (Join-Path $env:USERPROFILE '.codex\plugins\.plugin-appserver\codex.exe')
$cands += (Join-Path $env:USERPROFILE '.codex\.sandbox-bin\codex.exe')
$found = @($cands | Where-Object { Test-Path -LiteralPath $_ })
$codex = $found | Where-Object { Test-Path -LiteralPath (Join-Path (Split-Path $_) 'codex-code-mode-host.exe') } | Select-Object -First 1
if (-not $codex -and $found.Count -gt 0) { $codex = $found[0] }
if (-not $codex) {
  [Console]::Error.WriteLine('codex CLI が見つかりません（PATH にも Codex アプリの中にもありません）')
  exit 127
}

$outDir = Split-Path -Parent $Out
if ($outDir) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
$outAbs = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Out))
$logDir = Join-Path ([IO.Path]::GetTempPath()) ('gpt-image-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $logDir | Out-Null

$aspectText = switch ($Aspect) {
  'portrait' { '縦長（1024x1536）' }
  'square' { '正方形（1024x1024）' }
  default { '横長（1536x1024）' }
}

# 消費を抑えるため、Codex には生成だけをさせる（説明書きの読み込み・コピー・サイズ確認などの手順を省く）。
# 保存はこのスクリプトが ~/.codex/generated_images/<thread_id>/ から回収して行う。
$instruction = @"
スキルの説明書き（SKILL.md など）は読まずに、組み込みの画像生成ツールを今すぐ1回だけ呼んで画像を1枚生成してください。
API キーやスクリプトは使わず、シェルコマンドも実行しないこと。生成後のファイル操作も不要です。
画像の比率: $aspectText
画像の内容: $Prompt
生成が終わったら「完了」とだけ答えてください。
"@

function ConvertTo-CmdArg([string]$a) {
  if ($a -ne '' -and $a -notmatch '[\s"]') { return $a }
  return '"' + ($a -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}

$cliArgs = @('exec', '--skip-git-repo-check', '--ephemeral', '-s', 'read-only',
  '-c', 'model_reasoning_effort=low', '-C', $logDir, '--json')
foreach ($r in $Refs) { $cliArgs += @('-i', (Resolve-Path -LiteralPath $r).Path) }
$cliArgs += @('--', '-')  # 指示は stdin から渡す（日本語や改行を崩さないため）

$utf8 = New-Object System.Text.UTF8Encoding $false
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $codex
$psi.Arguments = ($cliArgs | ForEach-Object { ConvertTo-CmdArg $_ }) -join ' '
$psi.WorkingDirectory = $logDir
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardInput = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = $utf8
$psi.StandardErrorEncoding = $utf8

$proc = [System.Diagnostics.Process]::Start($psi)
$stdoutTask = $proc.StandardOutput.ReadToEndAsync()
$stderrTask = $proc.StandardError.ReadToEndAsync()
$bytes = $utf8.GetBytes($instruction)
$proc.StandardInput.BaseStream.Write($bytes, 0, $bytes.Length)
$proc.StandardInput.Close()
$proc.WaitForExit()
$events = $stdoutTask.Result
[IO.File]::WriteAllText((Join-Path $logDir 'events.jsonl'), $events, $utf8)
[IO.File]::WriteAllText((Join-Path $logDir 'stderr.txt'), $stderrTask.Result, $utf8)

if ($proc.ExitCode -ne 0) {
  [Console]::Error.WriteLine("codex exec が失敗しました。ログ: $logDir")
  [Console]::Error.WriteLine((($stderrTask.Result -split "`r?`n" | Select-Object -Last 20) -join "`n"))
  [Console]::Error.WriteLine((($events -split "`r?`n" | Select-Object -Last 20) -join "`n"))
  exit 1
}

$threadId = ([regex]'"thread_id":"([^"]+)"').Match($events).Groups[1].Value
$img = $null
if ($threadId) {
  $genDir = Join-Path $env:USERPROFILE ".codex\generated_images\$threadId"
  if (Test-Path -LiteralPath $genDir) {
    $img = Get-ChildItem -LiteralPath $genDir -File |
      Where-Object { $_.Extension -match '^\.(png|jpe?g|webp)$' } |
      Sort-Object LastWriteTime -Descending | Select-Object -First 1
  }
}
if (-not $img) {
  $tid = if ($threadId) { $threadId } else { '不明' }
  [Console]::Error.WriteLine("画像が生成されませんでした（thread: $tid）。ログ: $logDir\events.jsonl")
  ($events -split "`r?`n" | Where-Object { $_ -match '"agent_message"' } | Select-Object -Last 3) |
    ForEach-Object { [Console]::Error.WriteLine($_) }
  exit 1
}

# 出力拡張子に合わせて保存（png 以外が来たら変換する）
Add-Type -AssemblyName System.Drawing
$srcExt = $img.Extension.TrimStart('.').ToLower() -replace '^jpeg$', 'jpg'
$dstExt = [IO.Path]::GetExtension($outAbs).TrimStart('.').ToLower() -replace '^jpeg$', 'jpg'
if ($srcExt -eq $dstExt -or $dstExt -notin @('png', 'jpg') -or $srcExt -eq 'webp') {
  Copy-Item -LiteralPath $img.FullName -Destination $outAbs
} else {
  $bmp = [System.Drawing.Image]::FromFile($img.FullName)
  try {
    $fmt = if ($dstExt -eq 'png') { [System.Drawing.Imaging.ImageFormat]::Png } else { [System.Drawing.Imaging.ImageFormat]::Jpeg }
    $bmp.Save($outAbs, $fmt)
  } finally { $bmp.Dispose() }
}

# 消費の目安（入力・キャッシュ・出力トークン）を記録のため出す
$usage = ([regex]'"type":"turn\.completed".*?"usage":(\{[^}]*\})').Matches($events) | Select-Object -Last 1
Remove-Item -LiteralPath $logDir -Recurse -Force -ErrorAction SilentlyContinue

Write-Output $outAbs
try {
  $im = [System.Drawing.Image]::FromFile($outAbs)
  Write-Output ("{0}: {1}x{2}" -f ([IO.Path]::GetExtension($outAbs).TrimStart('.').ToUpper()), $im.Width, $im.Height)
  $im.Dispose()
} catch {}
if ($usage) { Write-Output ("usage: " + $usage.Groups[1].Value) }
exit 0
