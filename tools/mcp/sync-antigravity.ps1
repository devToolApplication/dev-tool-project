# Sync MCP servers from the project's .mcp.json into Antigravity's user-level MCP configs.
# Antigravity has no project-scoped MCP config, so .mcp.json stays the single source of truth.
#
# Usage:
#   powershell -File tools/mcp/sync-antigravity.ps1            # write both configs (timestamped *.bak when content changes)
#   powershell -File tools/mcp/sync-antigravity.ps1 -DryRun    # print the result, write nothing
#   powershell -File tools/mcp/sync-antigravity.ps1 -Remove codegraph,mongodb-mcp-server
#
#   powershell -File tools/mcp/sync-antigravity.ps1 -Exclude @()   # also sync `figma`
#
# - Servers with the same name are replaced; servers only Antigravity uses are kept.
# - -Exclude (default: figma) lists .mcp.json servers NOT synced: Antigravity's `figma` is a different
#   server (@yhy2001/figma-mcp-server with FIGMA_API_KEY) than the project's claude-talk-to-figma.
# - `${VAR}` in values is expanded from the environment (Antigravity does not expand it).
# - `npx` is wrapped as `cmd /c npx` on Windows.
# - Files are written as UTF-8 without BOM (a BOM makes the agy CLI fail to load the file).
param(
    [switch]$DryRun,
    [string[]]$Remove = @(),
    [string[]]$Exclude = @('figma'),
    [string[]]$Targets = @(
        (Join-Path $env:USERPROFILE '.gemini\antigravity\mcp_config.json'),  # Antigravity app
        (Join-Path $env:USERPROFILE '.gemini\config\mcp_config.json')        # agy CLI
    )
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$source = Join-Path $repo '.mcp.json'
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

function Read-Json([string]$path) {
    $text = [IO.File]::ReadAllText($path).TrimStart([char]0xFEFF)
    if (-not $text.Trim()) { return [pscustomobject]@{} }
    return $text | ConvertFrom-Json
}

$script:missingVars = @()
function Expand-Value([string]$value) {
    return [regex]::Replace($value, '\$\{([A-Za-z_][A-Za-z0-9_]*)\}', {
        param($m)
        $v = [Environment]::GetEnvironmentVariable($m.Groups[1].Value)
        if ($null -eq $v) { $script:missingVars += $m.Groups[1].Value; return $m.Value }
        return $v
    })
}

function Convert-Server($srv) {
    $out = [ordered]@{}
    if ($srv.url) {
        # Remote server: Antigravity uses `serverUrl`.
        $out.serverUrl = Expand-Value $srv.url
        if ($srv.headers) {
            $h = [ordered]@{}
            $srv.headers.PSObject.Properties | ForEach-Object { $h[$_.Name] = Expand-Value $_.Value }
            $out.headers = $h
        }
        return $out
    }
    $command = $srv.command
    $argList = @($srv.args | ForEach-Object { Expand-Value $_ })
    if ($command -eq 'npx') { $argList = @("/c", "npx") + $argList; $command = 'cmd' }
    $out.command = $command
    $out.args = $argList
    if ($srv.env) {
        $e = [ordered]@{}
        $srv.env.PSObject.Properties | ForEach-Object { $e[$_.Name] = Expand-Value $_.Value }
        $out.env = $e
    }
    return $out
}

$src = (Read-Json $source).mcpServers
$converted = [ordered]@{}
$src.PSObject.Properties | Where-Object { $Exclude -notcontains $_.Name } | ForEach-Object { $converted[$_.Name] = Convert-Server $_.Value }
if ($script:missingVars) { Write-Warning ("Env vars not set, left as `${...}: " + (($script:missingVars | Sort-Object -Unique) -join ', ')) }

foreach ($target in $Targets) {
    $existing = if (Test-Path $target) { (Read-Json $target).mcpServers } else { $null }
    $merged = [ordered]@{}
    $kept = @()
    if ($existing) {
        $existing.PSObject.Properties | ForEach-Object {
            if ($converted.Contains($_.Name) -or $Remove -contains $_.Name) { return }
            $merged[$_.Name] = $_.Value; $kept += $_.Name
        }
    }
    foreach ($k in $converted.Keys) { $merged[$k] = $converted[$k] }
    $json = ([ordered]@{ mcpServers = $merged } | ConvertTo-Json -Depth 20)

    Write-Host "== $target"
    Write-Host ("   from .mcp.json: " + ($converted.Keys -join ', '))
    Write-Host ("   kept (Antigravity-only): " + ($(if ($kept) { $kept -join ', ' } else { '-' })))
    if ($Remove) { Write-Host ("   removed: " + ($Remove -join ', ')) }
    if ($DryRun) { continue }

    $dir = Split-Path $target -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
    $current = if (Test-Path $target) { [IO.File]::ReadAllText($target) } else { $null }
    if ($current -eq $json) { Write-Host '   unchanged'; continue }
    $backup = '-'
    if ($null -ne $current) { $backup = "$target.$(Get-Date -Format yyyyMMdd-HHmmss).bak"; Copy-Item $target $backup }
    [IO.File]::WriteAllText($target, $json, $utf8NoBom)
    Write-Host "   written (backup: $backup)"
}
if ($DryRun) { Write-Host 'Dry run: nothing written.' } else { Write-Host 'Restart Antigravity / agy to load the new MCP config.' }
