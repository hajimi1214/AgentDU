$ErrorActionPreference = "Stop"

$desktopRoot = Split-Path -Parent $PSScriptRoot
$repositoryRoot = Split-Path -Parent $desktopRoot
$buildRoot = Join-Path $desktopRoot "build"
$cacheRoot = Join-Path $buildRoot "cache"
$runtimeRoot = Join-Path $buildRoot "runtime"
$pythonRoot = Join-Path $runtimeRoot "python"
$archivePath = Join-Path $cacheRoot "python-3.14.10-embed-amd64.zip"
$pythonUrl = "https://www.python.org/ftp/python/3.14.10/python-3.14.10-embed-amd64.zip"
$expectedSha256 = "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"

function Get-ArchiveSha256([string]$path) {
    $hashAlgorithm = [System.Security.Cryptography.SHA256]::Create()
    $archiveStream = [System.IO.File]::OpenRead($path)
    try {
        return -join ($hashAlgorithm.ComputeHash($archiveStream) | ForEach-Object { $_.ToString("x2") })
    } finally {
        $archiveStream.Dispose()
        $hashAlgorithm.Dispose()
    }
}

New-Item -ItemType Directory -Path $cacheRoot -Force | Out-Null
$actualSha256 = $null
if (Test-Path -LiteralPath $archivePath -PathType Leaf) {
    $cachedSha256 = Get-ArchiveSha256 $archivePath
    if ($cachedSha256 -eq $expectedSha256) {
        $actualSha256 = $cachedSha256
    } else {
        Write-Output "Removing cached embedded Python Runtime package with unexpected SHA-256 $cachedSha256."
        Remove-Item -LiteralPath $archivePath -Force
    }
}

if ($null -eq $actualSha256) {
    $maximumDownloadAttempts = 3
    for ($attempt = 1; $attempt -le $maximumDownloadAttempts; $attempt++) {
        try {
            Write-Output "Downloading and validating the embedded Python Runtime package (attempt $attempt of $maximumDownloadAttempts)."
            Invoke-WebRequest -Uri $pythonUrl -OutFile $archivePath -TimeoutSec 120 -UseBasicParsing -ErrorAction Stop
            $actualSha256 = Get-ArchiveSha256 $archivePath
            if ($actualSha256 -ne $expectedSha256) {
                throw "Python embeddable package SHA-256 mismatch. Expected $expectedSha256, got $actualSha256."
            }
            break
        } catch {
            $attemptError = $_.Exception.Message
            Write-Output "Embedded Python Runtime attempt $attempt failed: $attemptError"
            if (Test-Path -LiteralPath $archivePath -PathType Leaf) {
                Remove-Item -LiteralPath $archivePath -Force
            }
            if ($attempt -eq $maximumDownloadAttempts) {
                throw "Could not download and validate the embedded Python Runtime package after $maximumDownloadAttempts attempts: $attemptError"
            }
            Start-Sleep -Seconds (3 * $attempt)
        }
    }
}

if (Test-Path -LiteralPath $runtimeRoot) {
    $resolvedBuildRoot = [System.IO.Path]::GetFullPath($buildRoot).TrimEnd([System.IO.Path]::DirectorySeparatorChar) + [System.IO.Path]::DirectorySeparatorChar
    $resolvedRuntimeRoot = [System.IO.Path]::GetFullPath($runtimeRoot)
    if (-not $resolvedRuntimeRoot.StartsWith($resolvedBuildRoot, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to replace a runtime directory outside the desktop build directory."
    }
    Remove-Item -LiteralPath $resolvedRuntimeRoot -Recurse -Force
}

New-Item -ItemType Directory -Path $pythonRoot -Force | Out-Null
Import-Module (Join-Path $PSScriptRoot "runtime-archive.psm1") -Force
Expand-AgentDuRuntimeArchive -ArchivePath $archivePath -DestinationPath $pythonRoot

$pythonPathFile = Join-Path $pythonRoot "python314._pth"
if (-not (Test-Path -LiteralPath $pythonPathFile -PathType Leaf)) {
    throw "Python embeddable package did not contain python314._pth."
}
$pythonPathLines = @(Get-Content -LiteralPath $pythonPathFile)
if ($pythonPathLines -notcontains ".") {
    throw "Python embeddable package does not include its isolated application directory."
}
$pythonPathLines = @($pythonPathLines | Where-Object { $_ -notmatch '^\s*#\s*import site\s*$' })
if ($pythonPathLines -notcontains "import site") {
    $pythonPathLines += "import site"
}
[System.IO.File]::WriteAllLines($pythonPathFile, $pythonPathLines, [System.Text.Encoding]::ASCII)

$agentduSource = Join-Path $repositoryRoot "src\agentdu"
if (-not (Test-Path -LiteralPath $agentduSource -PathType Container)) {
    throw "AgentDU Runtime package was not found at $agentduSource."
}
$agentduDestination = Join-Path $pythonRoot "agentdu"
New-Item -ItemType Directory -Path $agentduDestination -Force | Out-Null
foreach ($sourceItem in Get-ChildItem -LiteralPath $agentduSource -Force) {
    Copy-Item -LiteralPath $sourceItem.FullName -Destination $agentduDestination -Recurse -Force
}
Get-ChildItem -LiteralPath $agentduDestination -Directory -Filter "__pycache__" -Recurse |
    Remove-Item -Recurse -Force
$sitecustomizeSource = Join-Path $desktopRoot "runtime\sitecustomize.py"
if (-not (Test-Path -LiteralPath $sitecustomizeSource -PathType Leaf)) {
    throw "The isolated Python startup compatibility module was not found at $sitecustomizeSource."
}
$sitecustomizeDestination = Join-Path $pythonRoot "sitecustomize.py"
Copy-Item -LiteralPath $sitecustomizeSource -Destination $sitecustomizeDestination -Force

$pythonExecutable = Join-Path $pythonRoot "python.exe"
$probeOutput = & $pythonExecutable -B -c "import agentdu, sitecustomize, sys, tomllib; from agentdu.desktop_host import RuntimeHost; print(sys.version.split()[0]); print(agentdu.__file__); print(sys.flags.isolated); print(sitecustomize.__file__)"
if ($LASTEXITCODE -ne 0) {
    throw "The bundled Python Runtime could not import the AgentDU Runtime Host."
}
if ([System.IO.Path]::GetFullPath($probeOutput[1]) -ne [System.IO.Path]::GetFullPath((Join-Path $agentduDestination "__init__.py"))) {
    throw "The bundled Python Runtime loaded AgentDU from an unexpected path."
}
if ($probeOutput[2] -ne "1") {
    throw "The bundled Python Runtime did not start in isolated mode."
}
if ([System.IO.Path]::GetFullPath($probeOutput[3]) -ne [System.IO.Path]::GetFullPath($sitecustomizeDestination)) {
    throw "The bundled Python Runtime loaded AppContainer compatibility code from an unexpected path."
}

$manifest = [ordered]@{
    pythonVersion = "3.14.10"
    architecture = "amd64"
    source = $pythonUrl
    sha256 = $actualSha256
    isolatedPathConfiguration = $true
    runtimePackage = "agentdu"
    appContainerTempDirectoryCompatibility = $true
}
$manifest | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $runtimeRoot "runtime-manifest.json") -Encoding utf8
Write-Output "Prepared isolated AgentDU Runtime with Python $($probeOutput[0]) ($actualSha256)."
