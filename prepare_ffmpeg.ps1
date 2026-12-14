$ErrorActionPreference = 'Stop'

$project = Split-Path -Parent $MyInvocation.MyCommand.Path
$ffmpegDir = Join-Path $project 'ffmpeg\bin'
New-Item -ItemType Directory -Force -Path $ffmpegDir | Out-Null

$tempRoot = Join-Path $env:TEMP ('VendettaEditor-FFmpeg-' + [guid]::NewGuid().ToString('N'))
$zipPath = Join-Path $tempRoot 'ffmpeg.zip'
$extractPath = Join-Path $tempRoot 'extracted'
$url = 'https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip'

New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
New-Item -ItemType Directory -Force -Path $extractPath | Out-Null

try {
    $downloaded = $false
    for ($attempt = 1; $attempt -le 4; $attempt++) {
        try {
            Write-Host "Downloading FFmpeg from GitHub Releases (attempt $attempt of 4)..."
            Invoke-WebRequest -Uri $url -OutFile $zipPath -TimeoutSec 300 `
                -Headers @{ 'User-Agent' = 'VendettaEditor-Windows-Build' }
            if ((Get-Item $zipPath).Length -lt 1MB) {
                throw 'Downloaded FFmpeg archive is unexpectedly small.'
            }
            $downloaded = $true
            break
        }
        catch {
            Write-Warning "FFmpeg download attempt $attempt failed: $($_.Exception.Message)"
            if ($attempt -lt 4) {
                Start-Sleep -Seconds (5 * $attempt)
            }
        }
    }

    if (-not $downloaded) {
        throw 'FFmpeg could not be downloaded after four attempts.'
    }

    Write-Host 'Extracting FFmpeg archive...'
    Expand-Archive -LiteralPath $zipPath -DestinationPath $extractPath -Force

    $bin = Get-ChildItem -Path $extractPath -Directory -Recurse |
        Where-Object {
            (Test-Path (Join-Path $_.FullName 'ffmpeg.exe')) -and
            (Test-Path (Join-Path $_.FullName 'ffprobe.exe'))
        } |
        Select-Object -First 1

    if (-not $bin) {
        throw 'The FFmpeg archive did not contain ffmpeg.exe and ffprobe.exe in the same folder.'
    }

    Copy-Item (Join-Path $bin.FullName '*') $ffmpegDir -Recurse -Force

    if (-not (Test-Path (Join-Path $ffmpegDir 'ffmpeg.exe')) -or
        -not (Test-Path (Join-Path $ffmpegDir 'ffprobe.exe'))) {
        throw 'FFmpeg setup verification failed: executable files are missing.'
    }

    Write-Host 'Checking FFmpeg version...'
    & (Join-Path $ffmpegDir 'ffmpeg.exe') -version
    if ($LASTEXITCODE -ne 0) { throw 'FFmpeg executable verification failed.' }

    Write-Host 'Checking FFprobe version...'
    & (Join-Path $ffmpegDir 'ffprobe.exe') -version
    if ($LASTEXITCODE -ne 0) { throw 'FFprobe executable verification failed.' }

    Write-Host "FFmpeg successfully prepared in: $ffmpegDir"
}
finally {
    if (Test-Path $tempRoot) {
        Remove-Item $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
