
$ErrorActionPreference = "Stop"

Write-Host "Preparing FFmpeg for VendettaEditor..."

$repoRoot = $PSScriptRoot

$downloadUrl = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"

$tempDir = Join-Path $env:TEMP ("VendettaEditor-FFmpeg-" + [guid]::NewGuid().ToString("N"))
$zipPath = Join-Path $tempDir "ffmpeg.zip"
$extractDir = Join-Path $tempDir "extracted"

New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
New-Item -ItemType Directory -Path $extractDir -Force | Out-Null

try {
    # Download with retries
    $downloaded = $false

    for ($attempt = 1; $attempt -le 4; $attempt++) {
        try {
            Write-Host "Downloading FFmpeg (attempt $attempt of 4)..."

            Invoke-WebRequest `
                -Uri $downloadUrl `
                -OutFile $zipPath `
                -Headers @{ "User-Agent" = "VendettaEditor-Build" }

            $downloaded = $true
            break
        }
        catch {
            Write-Warning "Download failed: $($_.Exception.Message)"

            if ($attempt -lt 4) {
                Write-Host "Retrying in 10 seconds..."
                Start-Sleep -Seconds 10
            }
        }
    }

    if (-not $downloaded) {
        throw "Could not download FFmpeg after 4 attempts."
    }

    Write-Host "Extracting FFmpeg..."

    Expand-Archive -Path $zipPath -DestinationPath $extractDir -Force

    # Locate the executable files inside the archive
    $ffmpeg = Get-ChildItem -Path $extractDir -Filter "ffmpeg.exe" -Recurse |
        Select-Object -First 1

    $ffprobe = Get-ChildItem -Path $extractDir -Filter "ffprobe.exe" -Recurse |
        Select-Object -First 1

    if (-not $ffmpeg -or -not $ffprobe) {
        throw "FFmpeg or FFprobe executable was not found in the downloaded archive."
    }

    # Copy both tools into the project root
    Copy-Item $ffmpeg.FullName (Join-Path $repoRoot "ffmpeg.exe") -Force
    Copy-Item $ffprobe.FullName (Join-Path $repoRoot "ffprobe.exe") -Force

    # Verify executables
    Write-Host "Verifying FFmpeg..."
    & (Join-Path $repoRoot "ffmpeg.exe") -version

    if ($LASTEXITCODE -ne 0) {
        throw "FFmpeg verification failed."
    }

    Write-Host "Verifying FFprobe..."
    & (Join-Path $repoRoot "ffprobe.exe") -version

    if ($LASTEXITCODE -ne 0) {
        throw "FFprobe verification failed."
    }

    Write-Host "FFmpeg and FFprobe successfully installed!"
}
finally {
    Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue
}
