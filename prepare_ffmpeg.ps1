$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $MyInvocation.MyCommand.Path
$ffmpegDir = Join-Path $project 'ffmpeg\bin'
New-Item -ItemType Directory -Force -Path $ffmpegDir | Out-Null
$zip = Join-Path $env:TEMP 'vendettaeditor-ffmpeg-essentials.zip'
$url = 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip'
Write-Host 'Downloading FFmpeg essentials from gyan.dev...'
Invoke-WebRequest -Uri $url -OutFile $zip
$extract = Join-Path $env:TEMP ('vendettaeditor-ffmpeg-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $extract | Out-Null
try {
    Expand-Archive -LiteralPath $zip -DestinationPath $extract -Force
    $bin = Get-ChildItem -Path $extract -Directory -Recurse | Where-Object { (Test-Path (Join-Path $_.FullName 'ffmpeg.exe')) -and (Test-Path (Join-Path $_.FullName 'ffprobe.exe')) } | Select-Object -First 1
    if (-not $bin) { throw 'The downloaded archive did not contain ffmpeg.exe and ffprobe.exe in the same bin folder.' }
    Copy-Item (Join-Path $bin.FullName 'ffmpeg.exe') $ffmpegDir -Force
    Copy-Item (Join-Path $bin.FullName 'ffprobe.exe') $ffmpegDir -Force
    # Gyan essentials builds may rely on DLLs beside the executables. Bundle all of them.
    Get-ChildItem -Path $bin.FullName -Filter '*.dll' -File | Copy-Item -Destination $ffmpegDir -Force
    Write-Host "FFmpeg tools copied. DLL count: $((Get-ChildItem $ffmpegDir -Filter '*.dll' -File).Count)"
}
finally {
    if (Test-Path $extract) { Remove-Item $extract -Recurse -Force }
    if (Test-Path $zip) { Remove-Item $zip -Force }
}
