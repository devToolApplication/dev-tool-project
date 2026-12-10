# Install basic-memory into a pip venv (uvx/uv tool fail on this machine: "failed to remove directory ... used by another process").
# Usage: powershell -File tools/basic-memory/setup.ps1   (idempotent; re-run to repair)
$ErrorActionPreference = 'Stop'
$version = '1.1.0'
$venv = Join-Path $env:USERPROFILE '.basic-memory-venv-py312'
$exe = Join-Path $venv 'Scripts\basic-memory.exe'

# Native commands do not honour $ErrorActionPreference in PowerShell 5.1: check the exit code.
function Assert-Exit([string]$step) { if ($LASTEXITCODE -ne 0) { throw "$step failed (exit $LASTEXITCODE)" } }

if (-not (Test-Path (Join-Path $venv 'Scripts\python.exe'))) {
    uv python install 3.12; Assert-Exit 'uv python install 3.12'
    $py = (uv python find 3.12); Assert-Exit 'uv python find 3.12'
    & $py -m venv $venv; Assert-Exit 'python -m venv'
}
& (Join-Path $venv 'Scripts\python.exe') -m pip install --quiet "basic-memory==$version"; Assert-Exit "pip install basic-memory==$version"
& $exe --version; Assert-Exit 'basic-memory --version'

# Register the team memory project `code` -> <repo>\docs\memory (path derived from this script's location).
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$memDir = Join-Path $repo 'docs\memory'
$cfgPath = Join-Path $env:USERPROFILE '.basic-memory\config.json'
$projects = @{}
if (Test-Path $cfgPath) { (Get-Content $cfgPath -Raw | ConvertFrom-Json).projects.PSObject.Properties | ForEach-Object { $projects[$_.Name] = $_.Value.path } }
if (-not $projects.ContainsKey('code')) { & $exe project add code $memDir; Assert-Exit 'basic-memory project add code' }
elseif ($projects['code'] -ne $memDir) { Write-Warning "Project 'code' points to $($projects['code']), expected $memDir" }
# 'dev-tool-web' pointed at the frontend source tree, not at notes.
if ($projects.ContainsKey('dev-tool-web')) { & $exe project remove dev-tool-web; Assert-Exit 'basic-memory project remove dev-tool-web' }
& $exe project list; Assert-Exit 'basic-memory project list'
Write-Host "OK: $exe (MCP: command=$exe args=[mcp])"
