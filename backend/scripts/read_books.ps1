# Windows's own text recognition for every PNG in a folder: name.png -> name.txt (called by read_books.py)
param([string]$Dir)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
[void][Windows.Storage.StorageFile,Windows.Storage,ContentType=WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder,Windows.Graphics,ContentType=WindowsRuntime]
$m = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op,$t){ $k=$m.MakeGenericMethod($t).Invoke($null,@($op)); $k.Wait(); $k.Result }
[void][Windows.Globalization.Language,Windows.Globalization,ContentType=WindowsRuntime]
$e=[Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage([Windows.Globalization.Language]::new('en-US'))
Get-ChildItem $Dir -Filter *.png | ForEach-Object {
  $o = $_.FullName -replace '\.png$','.txt'
  try {
    $f=Wait-Op ([Windows.Storage.StorageFile]::GetFileFromPathAsync($_.FullName)) ([Windows.Storage.StorageFile])
    $s=Wait-Op ($f.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
    $d=Wait-Op ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($s)) ([Windows.Graphics.Imaging.BitmapDecoder])
    $b=Wait-Op ($d.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
    $r=Wait-Op ($e.RecognizeAsync($b)) ([Windows.Media.Ocr.OcrResult])
    [IO.File]::WriteAllLines($o, [string[]]@($r.Lines | ForEach-Object { $_.Text }))
    $s.Dispose(); $b.Dispose(); Remove-Item -LiteralPath $_.FullName -Confirm:$false
  } catch { Write-Output ("FAIL " + $_.Name + " " + $_.Exception.Message) }
}
