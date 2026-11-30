param(
    [Parameter(Mandatory)]
    [string]$LogPath,

    [Parameter(Mandatory)]
    [string]$SummaryPath,

    [Parameter(Mandatory)]
    [int]$BuildExitCode
)

$ErrorActionPreference = 'Stop'

$buildLogTail = @(Get-Content -LiteralPath $LogPath -Tail 200)
& (Join-Path $PSScriptRoot 'write-nsis-build-log.ps1') -LogPath $LogPath -TailLines 200

Add-Content -LiteralPath $SummaryPath -Value '## NSIS build diagnostics'
Add-Content -LiteralPath $SummaryPath -Value ''
Add-Content -LiteralPath $SummaryPath -Value "The electron-builder command exited with code $BuildExitCode. The final 80 output lines follow."
Add-Content -LiteralPath $SummaryPath -Value ''
Add-Content -LiteralPath $SummaryPath -Value '````text'
$buildLogTail | Select-Object -Last 80 | ForEach-Object {
    ([string]$_).Replace('`', '\`') | Add-Content -LiteralPath $SummaryPath
}
Add-Content -LiteralPath $SummaryPath -Value '````'
