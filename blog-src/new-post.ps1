<#
.SYNOPSIS
  Create a new blog post as a draft in blog-src\posts.

.EXAMPLE
  .\blog-src\new-post.ps1 -Title "Why MQTT retained messages bite" -Theme iiot -Type problem -Tags "MQTT, EMQX"

.EXAMPLE
  # schedule it: the post goes live on this date once its status line is removed
  .\blog-src\new-post.ps1 -Title "Agent evals that catch made-up numbers" -Theme ai -Type decision -Date 2026-12-14

  Themes: iiot, ai, robotics, arch   Types: problem, decision, teardown, lab, opinion
  (build.py checks these and lists the valid ones if a name is wrong)
#>
param(
    [Parameter(Mandatory = $true)][string]$Title,
    [Parameter(Mandatory = $true)][string]$Theme,
    [string]$Type = "problem",
    [string]$Date = (Get-Date -Format "yyyy-MM-dd"),
    [string]$Tags = "",
    [string]$Summary = "",
    [switch]$Open
)

$ErrorActionPreference = "Stop"
$sw = [System.Diagnostics.Stopwatch]::StartNew()
try {
    if ($Date -notmatch '^\d{4}-\d{2}-\d{2}$') { throw "Date must look like 2026-12-14, not '$Date'." }

    $slug = ($Title.ToLowerInvariant() -replace '[^a-z0-9]+', '-').Trim('-')
    if (-not $slug) { throw "The title has no letters or digits to make a file name from." }

    $postsDir = Join-Path $PSScriptRoot "posts"
    $path = Join-Path $postsDir "$slug.md"
    if (Test-Path $path) { throw "A post already exists at $path. Pick another title." }

    if (-not $Summary) { $Summary = "One or two plain sentences on the problem and what this post shows." }

    $lines = @(
        "---",
        "title: $Title",
        "theme: $Theme",
        "type: $Type",
        "date: $Date",
        "summary: $Summary",
        "tags: $Tags",
        "status: draft",
        "---",
        "Start with the real problem in one or two sentences.",
        "",
        "## The problem",
        "",
        "## What I tried",
        "",
        "## What worked",
        "",
        "## What I would do next time",
        ""
    )
    # UTF-8 without a BOM and with LF line endings, which the build script expects
    [System.IO.File]::WriteAllText($path, ($lines -join "`n"), (New-Object System.Text.UTF8Encoding $false))

    $sw.Stop()
    Write-Host "Created $path in $($sw.ElapsedMilliseconds) ms" -ForegroundColor Green
    Write-Host "It is a draft. Delete the 'status: draft' line when it is ready; it goes live on $Date."
    Write-Host "Preview it with:  .\blog-src\preview.ps1"
    if ($Open) { Invoke-Item $path }
}
catch {
    $sw.Stop()
    Write-Host "Could not create the post: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
