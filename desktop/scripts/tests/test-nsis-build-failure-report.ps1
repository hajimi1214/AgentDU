$ErrorActionPreference = 'Stop'

$scriptRoot = Split-Path -Parent $PSScriptRoot
$reportScriptPath = Join-Path $scriptRoot 'report-nsis-build-failure.ps1'
$writeLogScriptPath = Join-Path $scriptRoot 'write-nsis-build-log.ps1'
$tempRootPath = [IO.Path]::GetFullPath($env:TEMP).TrimEnd('\') + '\'
$testDirectory = [IO.Path]::GetFullPath((Join-Path $env:TEMP ('agentdu-nsis-diagnostics-' + [Guid]::NewGuid().ToString('N'))))

if (-not $testDirectory.StartsWith($tempRootPath, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The diagnostics test directory must remain under the system temporary directory.'
}

New-Item -ItemType Directory -Path $testDirectory | Out-Null

$logPath = Join-Path $testDirectory 'build.log'
$summaryPath = Join-Path $testDirectory 'summary.md'
$wrapperPath = Join-Path $testDirectory 'run-report.ps1'

try {
    $logLines = for ($lineNumber = 1; $lineNumber -le 300; $lineNumber++) {
        if ($lineNumber -eq 150) {
            '::error file=untrusted.txt,line=1::literal build output'
        } else {
            'line{0:D3}' -f $lineNumber
        }
    }

    Set-Content -LiteralPath $logPath -Value $logLines -Encoding utf8
    Set-Content -LiteralPath $wrapperPath -Value @'
& $env:AGENTDU_REPORT_SCRIPT -LogPath $env:AGENTDU_TEST_LOG -SummaryPath $env:AGENTDU_TEST_SUMMARY -BuildExitCode 23
exit 23
'@ -Encoding utf8

    $env:AGENTDU_REPORT_SCRIPT = $reportScriptPath
    $env:AGENTDU_TEST_LOG = $logPath
    $env:AGENTDU_TEST_SUMMARY = $summaryPath

    $output = @(& (Get-Process -Id $PID).Path -NoLogo -NoProfile -File $wrapperPath)
    $childExitCode = $LASTEXITCODE
    $outputLines = @($output | ForEach-Object { [string]$_ })
    $stdoutDataLines = @($outputLines | Where-Object { $_ -match '^line\d{3}$' -or $_ -eq '::error file=untrusted.txt,line=1::literal build output' })
    $summaryDataLines = @(Get-Content -LiteralPath $summaryPath | Where-Object { $_ -match '^line\d{3}$' })

    if ($childExitCode -ne 23) {
        throw "The original build exit code was not preserved. Expected 23, received $childExitCode."
    }

    if ($stdoutDataLines.Count -ne 200 -or $stdoutDataLines[0] -ne 'line101' -or $stdoutDataLines[-1] -ne 'line300') {
        throw 'The job-log output does not contain exactly the final 200 build-log lines.'
    }

    if ($stdoutDataLines[49] -ne '::error file=untrusted.txt,line=1::literal build output') {
        throw 'The literal build output line was not preserved.'
    }

    if ($summaryDataLines.Count -ne 80 -or $summaryDataLines[0] -ne 'line221' -or $summaryDataLines[-1] -ne 'line300') {
        throw 'The job summary does not contain exactly the final 80 build-log lines.'
    }

    $stopMarkerIndex = [Array]::FindIndex($outputLines, [Predicate[string]]{ param($line) $line.StartsWith('::stop-commands::') })
    $resumeMarkerIndex = [Array]::FindIndex($outputLines, [Predicate[string]]{ param($line) $line -match '^::AGENTDU_RESUME_[0-9a-f]{32}::$' })
    $injectedLineIndex = [Array]::FindIndex($outputLines, [Predicate[string]]{ param($line) $line -eq '::error file=untrusted.txt,line=1::literal build output' })

    if ($stopMarkerIndex -lt 0 -or $resumeMarkerIndex -le $injectedLineIndex -or $injectedLineIndex -le $stopMarkerIndex) {
        throw 'The workflow command stop/resume markers do not safely bracket untrusted build output.'
    }

    $successfulBuildOutput = @(& $writeLogScriptPath -LogPath $logPath)
    $successDataLines = @($successfulBuildOutput | Where-Object { [string]$_ -match '^line\d{3}$' -or [string]$_ -eq '::error file=untrusted.txt,line=1::literal build output' })
    $successStopMarkerIndex = [Array]::FindIndex($successfulBuildOutput, [Predicate[string]]{ param($line) ([string]$line).StartsWith('::stop-commands::') })
    $successResumeMarkerIndex = [Array]::FindIndex($successfulBuildOutput, [Predicate[string]]{ param($line) ([string]$line) -match '^::AGENTDU_RESUME_[0-9a-f]{32}::$' })
    $successInjectedLineIndex = [Array]::FindIndex($successfulBuildOutput, [Predicate[string]]{ param($line) ([string]$line) -eq '::error file=untrusted.txt,line=1::literal build output' })

    if ($successDataLines.Count -ne 300 -or $successInjectedLineIndex -le $successStopMarkerIndex -or $successResumeMarkerIndex -le $successInjectedLineIndex) {
        throw 'The successful-build log output does not preserve all lines inside the workflow-command stop/resume markers.'
    }

    $global:LASTEXITCODE = 0
    Write-Output 'PASS: exit code 23 preserved, 200 failure-log lines forwarded, 80 summary lines retained, all success-log lines protected from workflow-command parsing.'
}
finally {
    Remove-Item Env:AGENTDU_REPORT_SCRIPT, Env:AGENTDU_TEST_LOG, Env:AGENTDU_TEST_SUMMARY -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $wrapperPath, $logPath, $summaryPath -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $testDirectory -Force -ErrorAction SilentlyContinue
}
