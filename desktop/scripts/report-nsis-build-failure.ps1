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
Write-Output '::group::NSIS build output (last 200 lines)'

$commandStopToken = 'AGENTDU_RESUME_' + [Guid]::NewGuid().ToString('N')
Write-Output "::stop-commands::$commandStopToken"
$buildLogTail | ForEach-Object { Write-Output $_ }
Write-Output "::$commandStopToken::"

Write-Output '::endgroup::'

Add-Content -LiteralPath $SummaryPath -Value '## NSIS build diagnostics'
Add-Content -LiteralPath $SummaryPath -Value ''
Add-Content -LiteralPath $SummaryPath -Value "The electron-builder command exited with code $BuildExitCode. The final 80 output lines follow."
Add-Content -LiteralPath $SummaryPath -Value ''
Add-Content -LiteralPath $SummaryPath -Value '````text'
$buildLogTail | Select-Object -Last 80 | Add-Content -LiteralPath $SummaryPath
Add-Content -LiteralPath $SummaryPath -Value '````'
