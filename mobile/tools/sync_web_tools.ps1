<#
  Copies the website's interactive tools (3D skeleton + world map) into the app.

  Run from the mobile folder (again whenever the website's tools change):
      powershell -ExecutionPolicy Bypass -File tools\sync_web_tools.ps1
      powershell -ExecutionPolicy Bypass -File tools\sync_web_tools.ps1 -Source C:\path\to\masark.zip
      powershell -ExecutionPolicy Bypass -File tools\sync_web_tools.ps1 -Source C:\path\to\masark_web\frontend

  -Source can be the website's zip or any folder that contains it. Without -Source it tries
  Desktop\for_claudecode\masark.zip first, then Desktop\masark_web\frontend.

  The app serves these files to a WebView from its own localhost server, so the website code runs
  unchanged (lib/core/web/local_asset_server.dart). The app's own entry pages (assets\web\*.html,
  app-tool.js, app-tool.css) are NOT touched.
#>
param([string]$Source)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot      # ...\mobile
Set-Location $root

# If TEMP/TMP point to a drive that does not exist (e.g. an unplugged E:), use the normal Windows temp folder.
foreach ($name in @('TEMP', 'TMP')) {
    $cur = [Environment]::GetEnvironmentVariable($name)
    if (-not $cur -or -not (Test-Path -LiteralPath ([System.IO.Path]::GetPathRoot($cur)))) {
        $fallback = Join-Path $env:USERPROFILE 'AppData\Local\Temp'
        New-Item -ItemType Directory -Force -Path $fallback | Out-Null
        Set-Item -Path "env:$name" -Value $fallback
    }
}
$dest = Join-Path $root 'assets\web'

$candidates = @()
if ($Source) { $candidates += $Source } else {
    $candidates += (Join-Path $env:USERPROFILE 'Desktop\for_claudecode\masark.zip')
    $candidates += (Join-Path $env:USERPROFILE 'Desktop\masark_web\frontend')
}

$temp = $null
$front = $null
foreach ($c in $candidates) {
    if (-not (Test-Path $c)) { continue }
    $searchIn = $c
    if ($c.ToLower().EndsWith('.zip')) {
        # unzip next to the project, not in %TEMP% (TEMP can point to a drive that does not exist)
        $temp = Join-Path $root ('.web_sync_tmp_' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $temp | Out-Null
        Write-Host "Extracting $c ..."
        Expand-Archive -Path $c -DestinationPath $temp -Force
        $searchIn = $temp
    }
    $viewer = Get-ChildItem -Path $searchIn -Recurse -Filter 'skeleton-viewer.js' -ErrorAction SilentlyContinue |
        Where-Object { $_.FullName -match '\\assets\\js\\skeleton\\skeleton-viewer\.js$' -and $_.FullName -notmatch '\\mobile\\' } |
        Select-Object -First 1
    if ($viewer) {
        # ...\frontend\assets\js\skeleton\skeleton-viewer.js -> ...\frontend
        $front = $viewer.Directory.Parent.Parent.Parent.FullName
        Write-Host "Using the website at: $front  (from $c)"
        break
    }
    Write-Warning "No assets\js\skeleton\skeleton-viewer.js found in $c"
}
if (-not $front) { throw 'Could not find the website files. Pass -Source <zip or folder>.' }

$files = @(
    'assets\css\tokens.css', 'assets\css\base.css', 'assets\css\components.css', 'assets\css\animations.css',
    'assets\css\skeleton.css', 'assets\css\geomap.css',
    'assets\vendor\geo\geo-lib.js', 'assets\data\world.json'
)
$folders = @('assets\js\skeleton', 'assets\js\geo', 'assets\vendor\three')

$copied = 0
foreach ($f in $files) {
    $from = Join-Path $front $f
    if (-not (Test-Path $from)) { throw "Missing in the website: $f" }
    $to = Join-Path $dest $f
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $to) | Out-Null
    Copy-Item $from $to -Force
    $copied++
}
foreach ($d in $folders) {
    $from = Join-Path $front $d
    if (-not (Test-Path $from)) { throw "Missing in the website: $d" }
    Get-ChildItem -Path $from -Recurse -File | Where-Object { $_.Extension -ne '.mjs' } | ForEach-Object {
        $rel = $_.FullName.Substring($front.Length).TrimStart('\')
        $to = Join-Path $dest $rel
        # The app's map has a phone speed-up (marked "Smooth dragging on phones"). Keep it until the
        # website has it too, so a sync never makes the map heavy again.
        $marker = 'Smooth dragging on phones'
        if ((Test-Path $to) -and (Select-String -Path $to -SimpleMatch $marker -Quiet) -and
            -not (Select-String -Path $_.FullName -SimpleMatch $marker -Quiet)) {
            Write-Warning "Kept the app's $rel (it has the phone speed-up; copy it to the website too)"
            return
        }
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $to) | Out-Null
        Copy-Item $_.FullName $to -Force
        $copied++
    }
}
Write-Host "Copied $copied files into assets\web"

# Flutter does not include sub-folders automatically: every folder must be listed in pubspec.yaml.
$declared = @{}
Get-Content (Join-Path $root 'pubspec.yaml') | ForEach-Object {
    if ($_ -match '^\s*-\s*(assets/web/\S*)') { $declared[$Matches[1].TrimEnd('/') + '/'] = $true }
}
$missing = @()
Get-ChildItem -Path $dest -Recurse -File | ForEach-Object { $_.Directory.FullName } | Sort-Object -Unique | ForEach-Object {
    $rel = 'assets/web/' + ($_.Substring($dest.Length).TrimStart('\') -replace '\\', '/')
    $rel = $rel.TrimEnd('/') + '/'
    if ($rel -eq 'assets/web//') { $rel = 'assets/web/' }
    if (-not $declared.ContainsKey($rel)) { $missing += $rel }
}
if ($missing.Count -gt 0) {
    Write-Warning 'These folders are not listed under flutter: assets: in pubspec.yaml (add them, or the app will miss files):'
    $missing | ForEach-Object { Write-Warning "    - $_" }
} else {
    Write-Host 'pubspec.yaml lists every folder.'
}

if ($temp -and (Test-Path $temp)) { Remove-Item $temp -Recurse -Force }
Write-Host 'Done. Rebuild the app (flutter run) to include the files.'
