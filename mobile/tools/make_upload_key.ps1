<#
  Creates the Google Play UPLOAD KEY for Masark (once) and connects it to the build.

  Run from the mobile folder:
      powershell -ExecutionPolicy Bypass -File tools\make_upload_key.ps1

  It asks for a password (you choose it; at least 6 characters), then creates
      android\upload-keystore.jks     the key itself
      android\key.properties          where the build finds it (path, alias, password)
  Both are git-ignored. BACK THEM UP (and the password) somewhere safe: you need the same key for
  every update of the app. If you lose it, Google Play support can reset it, but it takes days.

  Google Play App Signing then keeps the real signing key; this one only proves uploads are yours.
#>
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot      # ...\mobile
$jks = Join-Path $root 'android\upload-keystore.jks'
$props = Join-Path $root 'android\key.properties'

if (Test-Path $jks) { throw "android\upload-keystore.jks already exists. Keep using it (or move it away first)." }

$keytool = (Get-Command keytool -ErrorAction SilentlyContinue).Source
if (-not $keytool -and $env:JAVA_HOME) { $keytool = Join-Path $env:JAVA_HOME 'bin\keytool.exe' }
if (-not $keytool -or -not (Test-Path $keytool)) { throw 'keytool not found: install a JDK (17) or add it to PATH.' }

$sec = Read-Host -AsSecureString 'Choose a password for the upload key (min 6 characters)'
$sec2 = Read-Host -AsSecureString 'Type it again'
$pw = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
$pw2 = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec2))
if ($pw -ne $pw2) { throw 'The two passwords are different.' }
if ($pw.Length -lt 6) { throw 'The password must be at least 6 characters.' }

& $keytool -genkeypair -v -keystore $jks -storetype JKS -keyalg RSA -keysize 2048 -validity 10000 `
    -alias upload -storepass $pw -keypass $pw -dname 'CN=Masark, O=Masark, C=EG'
if ($LASTEXITCODE -ne 0) { throw 'keytool failed.' }

@"
storeFile=../upload-keystore.jks
storePassword=$pw
keyAlias=upload
keyPassword=$pw
"@ | Set-Content -Encoding ascii $props

Write-Host ''
Write-Host 'Done: android\upload-keystore.jks + android\key.properties' -ForegroundColor Green
Write-Host 'Back up both files and the password now. Then build:'
Write-Host '  flutter build appbundle --release --dart-define=API_BASE_URL=https://YOUR-SERVER/api/v1'
