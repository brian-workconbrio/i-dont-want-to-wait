<#
.SYNOPSIS
    Serve a local directory via Python's built-in HTTP server.

.DESCRIPTION
    Thin wrapper around `python -m http.server`. Defaults match this
    project (port 8000, "docs" folder), but both can be overridden so
    the script is portable to other projects.

.PARAMETER Port
    Port to listen on. Default: 8000.

.PARAMETER Directory
    Directory to serve. Default: "docs" if it exists in the current
    folder, otherwise the current folder itself.

.EXAMPLE
    .\scripts\serve.ps1
    Serves .\docs on http://localhost:8000

.EXAMPLE
    .\scripts\serve.ps1 -Port 8080 -Directory public
    Serves .\public on http://localhost:8080

.NOTES
    Requires python on PATH. Press Ctrl+C to stop the server.

    First-time PowerShell users: if you see "running scripts is
    disabled on this system," run this once (per user):
        Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
#>

param(
    [int]$Port = 8000,
    [string]$Directory = ""
)

if (-not $Directory) {
    if (Test-Path -Path "docs" -PathType Container) {
        $Directory = "docs"
    } else {
        $Directory = "."
    }
}

if (-not (Test-Path -Path $Directory -PathType Container)) {
    Write-Host "Directory not found: $Directory" -ForegroundColor Red
    exit 1
}

if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "python not found on PATH. Activate your venv first," -ForegroundColor Red
    Write-Host "or install Python from https://www.python.org/." -ForegroundColor Red
    exit 1
}

$resolved = (Resolve-Path $Directory).Path
$url = "http://localhost:$Port"

Write-Host ""
Write-Host "  Serving: $resolved" -ForegroundColor Cyan
Write-Host "  At:      $url" -ForegroundColor Cyan
Write-Host "  Stop:    Ctrl+C" -ForegroundColor DarkGray
Write-Host ""

python -m http.server $Port --directory $Directory
