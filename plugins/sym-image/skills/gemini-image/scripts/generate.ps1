# Gemini（Antigravity CLI の image-generator サブエージェント）で画像を1枚生成し、指定パスに保存する。Windows 版（generate.sh と同じ動き）。
# 使い方: generate.ps1 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square] [参照画像...]
param(
  [Parameter(Position = 0)][string]$Out,
  [Parameter(Position = 1)][string]$Prompt,
  [Parameter(Position = 2, ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'

if (-not $Out -or -not $Prompt) {
  [Console]::Error.WriteLine('使い方: generate.ps1 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square] [参照画像...]')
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

$agy = $null
$cmd = Get-Command agy -ErrorAction SilentlyContinue
if ($cmd) { $agy = $cmd.Source }
elseif (Test-Path -LiteralPath (Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe')) { $agy = Join-Path $env:LOCALAPPDATA 'agy\bin\agy.exe' }
else {
  [Console]::Error.WriteLine('agy（Antigravity CLI）が見つかりません。PowerShell で irm https://antigravity.google/cli/install.ps1 | iex を実行して導入してください')
  exit 127
}

$outDir = Split-Path -Parent $Out
if ($outDir) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
$outAbs = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Out))
$logDir = Join-Path ([IO.Path]::GetTempPath()) ('gemini-image-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $logDir | Out-Null
$brain = Join-Path $env:USERPROFILE '.gemini\antigravity-cli\brain'

$aspectText = switch ($Aspect) {
  'portrait' { '縦長（9:16 程度）' }
  'square' { '正方形（1:1）' }
  default { '横長（16:9 程度）' }
}

# 参照画像は一時ディレクトリにコピーし、そこだけを agy に見せる（元のフォルダ全体を渡さない）
$refText = ''
$addDirs = @()
if ($Refs.Count -gt 0) {
  $refDir = Join-Path $logDir 'refs'
  New-Item -ItemType Directory -Path $refDir | Out-Null
  foreach ($r in $Refs) {
    if (-not (Test-Path -LiteralPath $r -PathType Leaf)) { [Console]::Error.WriteLine("参照画像が見つかりません: $r"); exit 2 }
    $dest = Join-Path $refDir (Split-Path $r -Leaf)
    Copy-Item -LiteralPath $r -Destination $dest
    $refText += "`n参照画像: $dest"
  }
  $addDirs = @('--add-dir', $refDir)
}

$instruction = @"
image-generator サブエージェントを使って画像を1枚生成してください。
画像の比率: $aspectText
画像の内容: $Prompt$refText
生成した画像のコピーや移動などのファイル操作はしないでください（呼び出し側で回収します）。
"@

function ConvertTo-CmdArg([string]$a) {
  if ($a -ne '' -and $a -notmatch '[\s"]') { return $a }
  return '"' + ($a -replace '(\\*)"', '$1$1\"' -replace '(\\+)$', '$1$1') + '"'
}

$cliArgs = @('-p', $instruction, '--output-format', 'json') + $addDirs

$utf8 = New-Object System.Text.UTF8Encoding $false
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $agy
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
$proc.StandardInput.Close()
$stdoutTask = $proc.StandardOutput.ReadToEndAsync()
$stderrTask = $proc.StandardError.ReadToEndAsync()
$proc.WaitForExit()
$resultText = $stdoutTask.Result
[IO.File]::WriteAllText((Join-Path $logDir 'result.json'), $resultText, $utf8)
[IO.File]::WriteAllText((Join-Path $logDir 'stderr.txt'), $stderrTask.Result, $utf8)

if ($proc.ExitCode -ne 0) {
  [Console]::Error.WriteLine("agy が失敗しました。ログ: $logDir")
  [Console]::Error.WriteLine($stderrTask.Result)
  [Console]::Error.WriteLine($resultText)
  exit 1
}

$result = $null
try { $result = $resultText | ConvertFrom-Json } catch {}
$convId = if ($result) { $result.conversation_id } else { $null }
if (-not $convId) {
  [Console]::Error.WriteLine('会話 ID を取得できませんでした。agy の出力:')
  [Console]::Error.WriteLine($resultText)
  exit 1
}

# -p はサブエージェントの完了前に戻ることがあるので、画像が書き出されるまで待つ（最大5分）
$img = $null
$convDir = Join-Path $brain $convId
for ($i = 0; $i -lt 100; $i++) {
  if (Test-Path -LiteralPath $convDir) {
    $newest = Get-ChildItem -LiteralPath $convDir -File |
      Where-Object { $_.Extension -match '^\.(png|jpe?g|webp)$' } |
      Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if ($newest) {
      $size1 = $newest.Length; Start-Sleep -Seconds 2; $size2 = (Get-Item -LiteralPath $newest.FullName).Length
      if ($size1 -eq $size2 -and $size1 -gt 0) { $img = Get-Item -LiteralPath $newest.FullName; break }
    }
  }
  Start-Sleep -Seconds 3
}

# 書き込み途中や 0 バイトのまま時間切れになった場合も失敗扱いにする
if (-not $img) {
  [Console]::Error.WriteLine("画像が生成されませんでした（会話 ID: $convId）。agy の回答:")
  [Console]::Error.WriteLine($(if ($result.response) { $result.response } else { $resultText }))
  exit 1
}

# 出力拡張子に合わせて保存（png 指定で jpg が来たら変換する）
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

Remove-Item -LiteralPath $logDir -Recurse -Force -ErrorAction SilentlyContinue
Write-Output $outAbs
try {
  $im = [System.Drawing.Image]::FromFile($outAbs)
  Write-Output ("{0}: {1}x{2}" -f ([IO.Path]::GetExtension($outAbs).TrimStart('.').ToUpper()), $im.Width, $im.Height)
  $im.Dispose()
} catch {}
exit 0
