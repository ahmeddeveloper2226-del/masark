<#
  One-time Android setup for Masark (Windows PowerShell).

  Run from the project folder:
      powershell -ExecutionPolicy Bypass -File tools\setup_android.ps1

  What it does
    1. Creates the android/ folder with the package name com.masark.app
       (flutter create would otherwise name it com.masark.masark).
    2. Adds the INTERNET and POST_NOTIFICATIONS permissions, sets the app name to مسارك.
    3. Makes sure minSdk is at least 23 (needed by Firebase).
    4. Points the manifest at the network security config chosen by app/build.gradle.kts:
       http is allowed while the backend is http (development); a build for an https backend
       (--dart-define=API_BASE_URL=https://...) allows http only to the app's own 127.0.0.1 server.
  Every file it edits is first copied to <file>.bak. Safe to run again.
#>
param([switch]$AllowHttp)  # kept for old commands; no longer needed
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# If TEMP/TMP point to a drive that does not exist (e.g. an unplugged E:), flutter/gradle fail too.
# Use the normal Windows temp folder for this run.
foreach ($name in @('TEMP', 'TMP')) {
    $cur = [Environment]::GetEnvironmentVariable($name)
    if (-not $cur -or -not (Test-Path -LiteralPath ([System.IO.Path]::GetPathRoot($cur)))) {
        $fallback = Join-Path $env:USERPROFILE 'AppData\Local\Temp'
        New-Item -ItemType Directory -Force -Path $fallback | Out-Null
        Set-Item -Path "env:$name" -Value $fallback
        Write-Host "$name pointed to a missing drive; using $fallback for this run."
    }
}

function Write-Utf8NoBom($path, $text) {
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}
function Backup($path) {
    if (-not (Test-Path "$path.bak")) { Copy-Item $path "$path.bak" }
}

# 1) android/ folder with the right package name
if (-not (Test-Path 'android')) {
    $tmp = Join-Path $env:TEMP 'masark_android_tmp'
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Write-Host 'Creating the Android project (com.masark.app)...'
    flutter create --org com.masark --project-name app --platforms=android $tmp | Out-Null
    if (-not (Test-Path (Join-Path $tmp 'android'))) { throw 'flutter create failed: is Flutter on your PATH?' }
    Copy-Item (Join-Path $tmp 'android') -Destination 'android' -Recurse
    if (Test-Path (Join-Path $tmp '.metadata')) { Copy-Item (Join-Path $tmp '.metadata') '.metadata' -Force }
    Remove-Item $tmp -Recurse -Force
} else {
    Write-Host 'android/ already exists: only re-applying the edits.'
}

# 2) AndroidManifest.xml
$manifestPath = 'android\app\src\main\AndroidManifest.xml'
Backup $manifestPath
$m = [System.IO.File]::ReadAllText($manifestPath)

# app name "مسارك" written as XML character references (keeps the file pure ASCII)
$arabicName = '&#1605;&#1587;&#1575;&#1585;&#1603;'
$labelRx = New-Object System.Text.RegularExpressions.Regex('android:label="[^"]*"')
$m = $labelRx.Replace($m, "android:label=`"$arabicName`"", 1)

$perms = ''
if ($m -notmatch 'android\.permission\.INTERNET') {
    $perms += "`n    <uses-permission android:name=`"android.permission.INTERNET`"/>"
}
if ($m -notmatch 'android\.permission\.POST_NOTIFICATIONS') {
    $perms += "`n    <uses-permission android:name=`"android.permission.POST_NOTIFICATIONS`"/>"
}
if ($perms -ne '') {
    $manifestRx = New-Object System.Text.RegularExpressions.Regex('(<manifest[^>]*>)')
    $m = $manifestRx.Replace($m, ('$1' + $perms), 1)
}
# Network security: android/app/build.gradle.kts picks the file by the backend address
#   https backend (store builds)  -> res/xml/network_security_config.xml      (http only for 127.0.0.1)
#   http backend (development)    -> res/xml/network_security_config_dev.xml  (http allowed)
# Both files live in the repository; this script only makes sure the manifest points at the placeholder.
if ($m -notmatch 'networkSecurityConfig') {
    $m = $m.Replace('<application', '<application android:networkSecurityConfig="${networkConfig}"')
}
Write-Utf8NoBom $manifestPath $m

# 3) minSdk >= 23
$gradle = $null
foreach ($candidate in @('android\app\build.gradle.kts', 'android\app\build.gradle')) {
    if (Test-Path $candidate) { $gradle = $candidate; break }
}
if ($null -eq $gradle) { throw 'android/app/build.gradle(.kts) not found' }
Backup $gradle
$g = [System.IO.File]::ReadAllText($gradle)
if ($g -match 'minSdk(?:Version)?\s*=?\s*(?:maxOf|Math\.max)\(flutter\.minSdkVersion,\s*23\)') {
    Write-Host 'minSdk already patched.'
} else {
    $isKts = $gradle.EndsWith('.kts')
    $replacement = if ($isKts) { 'minSdk = maxOf(flutter.minSdkVersion, 23)' } else { 'minSdk = Math.max(flutter.minSdkVersion, 23)' }
    $new = [regex]::Replace($g, 'minSdk(?:Version)?\s*=?\s*flutter\.minSdkVersion', $replacement)
    if ($new -eq $g) {
        Write-Warning "Could not find 'minSdk = flutter.minSdkVersion' in $gradle. Open it and set minSdk to at least 23 by hand."
    } else {
        Write-Utf8NoBom $gradle $new
    }
}

Write-Host ''
Write-Host 'Done. Check the package name:'
Select-String -Path $gradle -Pattern 'applicationId|namespace' | ForEach-Object { '  ' + $_.Line.Trim() }
Write-Host ''
Write-Host 'Next:  tools\sync_web_tools.ps1   then   flutter pub get   then   dart run flutter_launcher_icons   then   flutter run'
