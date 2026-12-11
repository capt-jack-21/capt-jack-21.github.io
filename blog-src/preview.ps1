<#
.SYNOPSIS
  Build the blog with drafts and scheduled posts into .preview\ and open it in your browser.
  Nothing in the live blog\ folder changes. Stop the preview with Ctrl+C.

.EXAMPLE
  .\blog-src\preview.ps1
  .\blog-src\preview.ps1 -Port 8080 -LiveOnly
#>
param(
    [int]$Port = 8000,
    [switch]$LiveOnly      # preview exactly what would go live today (no drafts)
)

$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
    $python = (Get-Command python -ErrorAction SilentlyContinue)
    if (-not $python) { $python = (Get-Command py -ErrorAction SilentlyContinue) }
    if (-not $python) { throw "Python was not found. Install it from python.org, then run: python -m pip install markdown pillow" }

    $buildArgs = @((Join-Path $PSScriptRoot "build.py"), "--out", (Join-Path $repo ".preview"))
    if (-not $LiveOnly) { $buildArgs += "--drafts" }
    & $python.Source @buildArgs
    if ($LASTEXITCODE -ne 0) { throw "The build failed (see the message above)." }

    $sw.Stop()
    Write-Host "Built the preview in $($sw.Elapsed.TotalSeconds.ToString('0.0')) s" -ForegroundColor Green
    $url = "http://localhost:$Port/blog/"
    Write-Host "Opening $url  (press Ctrl+C here to stop)"
    Start-Process $url
    & $python.Source -m http.server $Port --directory (Join-Path $repo ".preview")
}
catch {
    Write-Host "Preview failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
