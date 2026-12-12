# Seedream（BytePlus ModelArk の画像生成 API）で画像を1枚生成し、指定パスに保存する。Windows 版（generate.sh と同じ動き）。
# 使い方: generate.ps1 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]
# API キーは環境変数 ARK_API_KEY か ~\.config\sym-image\ark_api_key から読む。
# モデルは環境変数 SEEDREAM_MODEL で変えられる（既定: dola-seedream-5-5-261028）。
param(
  [Parameter(Position = 0)][string]$Out,
  [Parameter(Position = 1)][string]$Prompt,
  [Parameter(Position = 2, ValueFromRemainingArguments = $true)][string[]]$Rest
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

if (-not $Out -or -not $Prompt) {
  [Console]::Error.WriteLine('使い方: generate.ps1 <出力パス.png|.jpg> <プロンプト> [landscape|portrait|square|2K|4K|<幅>x<高さ>] [参照画像...]')
  exit 2
}
$sizeArg = 'landscape'
$Refs = @($Rest | Where-Object { $_ })
if ($Refs.Count -gt 0 -and $Refs[0] -match '^(landscape|portrait|square|[1-4]K|[0-9]+x[0-9]+)$') {
  $sizeArg = $Refs[0]; $Refs = @($Refs | Select-Object -Skip 1)
}

# 既存ファイルがあると生成失敗でも成功と誤判定するので、上書きは拒否する
if (Test-Path -LiteralPath $Out) {
  [Console]::Error.WriteLine("出力先が既に存在します: $Out（別名を指定してください）")
  exit 2
}

$key = $env:ARK_API_KEY
$keyFile = Join-Path $HOME '.config\sym-image\ark_api_key'
if (-not $key -and (Test-Path -LiteralPath $keyFile)) {
  $key = ([IO.File]::ReadAllText($keyFile)) -replace '\s', ''
}
# クラウド環境ではキーがコンテナの中に無いので、仮の値で送ってプロキシに本物と差し替えてもらう
if (-not $key -and $env:CLAUDE_CODE_REMOTE -eq 'true') { $key = 'injected-by-proxy' }
if (-not $key) {
  [Console]::Error.WriteLine("API キーがありません。環境変数 ARK_API_KEY を設定するか、$keyFile にキーを保存してください")
  exit 3
}

$model = if ($env:SEEDREAM_MODEL) { $env:SEEDREAM_MODEL } else { 'dola-seedream-5-5-261028' }
$baseUrl = if ($env:SEEDREAM_BASE_URL) { $env:SEEDREAM_BASE_URL } else { 'https://ark.ap-southeast.bytepluses.com/api/v3' }

# 比率の名前は 2K 相当の画素数に置き換える。2K・4K などはそのまま渡す（比率はモデルがプロンプトから決める）
$size = switch ($sizeArg) {
  'landscape' { '2560x1440' }
  'portrait' { '1440x2560' }
  'square' { '2048x2048' }
  default { $sizeArg }
}

$dstExt = [IO.Path]::GetExtension($Out).TrimStart('.').ToLower() -replace '^jpeg$', 'jpg'
$format = switch ($dstExt) { 'png' { 'png' } 'jpg' { 'jpeg' } default { $null } }
if (-not $format) {
  [Console]::Error.WriteLine("出力パスの拡張子は .png か .jpg にしてください: $Out")
  exit 2
}

$mimes = @{ png = 'png'; jpg = 'jpeg'; jpeg = 'jpeg'; webp = 'webp'; bmp = 'bmp'; tif = 'tiff'; tiff = 'tiff'; gif = 'gif' }
$images = @()
foreach ($r in $Refs) {
  if (-not (Test-Path -LiteralPath $r -PathType Leaf)) { [Console]::Error.WriteLine("参照画像が見つかりません: $r"); exit 2 }
  $m = $mimes[[IO.Path]::GetExtension($r).TrimStart('.').ToLower()]
  if (-not $m) { [Console]::Error.WriteLine("参照画像の形式に対応していません（png・jpg・webp など）: $r"); exit 2 }
  $bytes = [IO.File]::ReadAllBytes((Resolve-Path -LiteralPath $r).Path)
  $images += "data:image/$m;base64," + [Convert]::ToBase64String($bytes)
}

$outDir = Split-Path -Parent $Out
if ($outDir) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
$outAbs = [IO.Path]::GetFullPath((Join-Path (Get-Location).Path $Out))

$body = [ordered]@{
  model = $model
  prompt = $Prompt
  size = $size
  response_format = 'b64_json'
  watermark = $false
  sequential_image_generation = 'disabled'
}
# output_format は Seedream 5 以降だけが受け付ける。4.x は JPEG で返るので保存時に変換する
if ($model -like '*seedream-5*') { $body.output_format = $format }
if ($images.Count -gt 0) { $body.image = $images }

$utf8 = New-Object System.Text.UTF8Encoding $false
$json = $body | ConvertTo-Json -Compress -Depth 5
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12

$status = 0
$resText = ''
try {
  $res = Invoke-WebRequest -Uri "$baseUrl/images/generations" -Method Post -UseBasicParsing -TimeoutSec 300 `
    -Headers @{ Authorization = "Bearer $key" } -ContentType 'application/json; charset=utf-8' -Body $utf8.GetBytes($json)
  $status = [int]$res.StatusCode
  $resText = $utf8.GetString($res.RawContentStream.ToArray())  # 文字コードの推測に任せず UTF-8 で読む
} catch {
  $resp = $_.Exception.Response
  if (-not $resp) {
    [Console]::Error.WriteLine("Seedream API に接続できませんでした（$baseUrl）: $($_.Exception.Message)")
    exit 1
  }
  $status = [int]$resp.StatusCode
  $resText = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
}

$result = $null
try { $result = $resText | ConvertFrom-Json } catch {}
# 画像は応答の中に base64 で入れてもらう（別のホストから取りに行かずに済む）
$first = if ($result -and $result.data) { @($result.data)[0] } else { $null }
$b64 = if ($first) { $first.b64_json } else { $null }
$url = if ($first -and -not $b64) { $first.url } else { $null }
if ($status -ne 200 -or (-not $b64 -and -not $url)) {
  [Console]::Error.WriteLine("画像が生成されませんでした（HTTP $status, model: $model, size: $size）")
  $err = if ($result -and $result.error) { $result.error } elseif ($result -and $result.data -and @($result.data)[0].error) { @($result.data)[0].error } else { $null }
  if ($err) {
    [Console]::Error.WriteLine($(if ($err.code) { "$($err.code): $($err.message)" } else { $err.message }))
  } else {
    [Console]::Error.WriteLine($resText.Substring(0, [Math]::Min(2000, $resText.Length)))
  }
  exit 1
}

$tmp = Join-Path ([IO.Path]::GetTempPath()) ('seedream-image-' + [guid]::NewGuid().ToString('N'))
try {
  if ($b64) {
    try { [IO.File]::WriteAllBytes($tmp, [Convert]::FromBase64String($b64)) } catch {
      [Console]::Error.WriteLine('画像データを読み取れませんでした')
      exit 1
    }
  } else {
    # base64 で返らなかったときは URL から取る（URL は期限付きなので、すぐに取得する）
    try {
      Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 120 -OutFile $tmp
    } catch {
      [Console]::Error.WriteLine("画像のダウンロードに失敗しました: $url")
      exit 1
    }
  }

  # 中身の形式を見て、出力拡張子と違えば変換する
  $head = New-Object byte[] 12
  $fs = [IO.File]::OpenRead($tmp)
  try { [void]$fs.Read($head, 0, 12) } finally { $fs.Dispose() }
  $src = if ($head[0] -eq 0x89 -and $head[1] -eq 0x50) { 'png' }
    elseif ($head[0] -eq 0xFF -and $head[1] -eq 0xD8) { 'jpeg' }
    elseif ([Text.Encoding]::ASCII.GetString($head, 8, 4) -eq 'WEBP') { 'webp' }
    else { 'other' }

  if ($src -eq $format) {
    Copy-Item -LiteralPath $tmp -Destination $outAbs
  } elseif ($src -in @('png', 'jpeg')) {
    Add-Type -AssemblyName System.Drawing
    $bmp = [System.Drawing.Image]::FromFile($tmp)
    try {
      $fmt = if ($format -eq 'png') { [System.Drawing.Imaging.ImageFormat]::Png } else { [System.Drawing.Imaging.ImageFormat]::Jpeg }
      $bmp.Save($outAbs, $fmt)
    } finally { $bmp.Dispose() }
  } else {
    Copy-Item -LiteralPath $tmp -Destination $outAbs
    [Console]::Error.WriteLine("注意: 受け取った画像は $src 形式ですが、変換できないためそのまま保存しました")
  }
} finally {
  Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue
}

Write-Output $outAbs
try {
  Add-Type -AssemblyName System.Drawing
  $im = [System.Drawing.Image]::FromFile($outAbs)
  Write-Output ("{0}: {1}x{2}" -f ([IO.Path]::GetExtension($outAbs).TrimStart('.').ToUpper()), $im.Width, $im.Height)
  $im.Dispose()
} catch {}
Write-Output ("model: {0}  size: {1}" -f $result.model, @($result.data)[0].size)
exit 0
