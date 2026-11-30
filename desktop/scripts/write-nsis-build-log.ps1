param(
    [Parameter(Mandatory)]
    [string]$LogPath,

    [int]$TailLines = 0
)

$ErrorActionPreference = 'Stop'

$buildLogLines = if ($TailLines -gt 0) {
    @(Get-Content -LiteralPath $LogPath -Tail $TailLines)
} else {
    @(Get-Content -LiteralPath $LogPath)
}

Write-Output '::group::NSIS build output'

$commandStopToken = 'AGENTDU_RESUME_' + [Guid]::NewGuid().ToString('N')
Write-Output "::stop-commands::$commandStopToken"
$buildLogLines | ForEach-Object { Write-Output $_ }
Write-Output "::$commandStopToken::"

Write-Output '::endgroup::'
