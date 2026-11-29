$ErrorActionPreference = "Stop"

$scriptsRoot = Split-Path -Parent $PSScriptRoot
Import-Module (Join-Path $scriptsRoot "runtime-archive.psm1") -Force

$temporaryRoot = [System.IO.Path]::GetFullPath([System.IO.Path]::GetTempPath())
$testRoot = Join-Path $temporaryRoot ("agentdu-runtime-archive-test-" + [Guid]::NewGuid().ToString("N"))
$resolvedTestRoot = [System.IO.Path]::GetFullPath($testRoot)
$temporaryPrefix = $temporaryRoot.TrimEnd(
    [System.IO.Path]::DirectorySeparatorChar,
    [System.IO.Path]::AltDirectorySeparatorChar
) + [System.IO.Path]::DirectorySeparatorChar
if (-not $resolvedTestRoot.StartsWith($temporaryPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "Refusing to create archive test data outside the temporary directory."
}

New-Item -ItemType Directory -Path $resolvedTestRoot -Force | Out-Null
try {
    $validArchivePath = Join-Path $resolvedTestRoot "valid.zip"
    $validArchiveStream = [System.IO.File]::Create($validArchivePath)
    try {
        $validArchive = [System.IO.Compression.ZipArchive]::new(
            $validArchiveStream,
            [System.IO.Compression.ZipArchiveMode]::Create
        )
        try {
            $entry = $validArchive.CreateEntry("nested/runtime.txt")
            $entryStream = $entry.Open()
            try {
                $writer = [System.IO.StreamWriter]::new($entryStream, [System.Text.Encoding]::UTF8)
                try {
                    $writer.Write("runtime archive extraction works")
                } finally {
                    $writer.Dispose()
                }
            } finally {
                $entryStream.Dispose()
            }
        } finally {
            $validArchive.Dispose()
        }
    } finally {
        $validArchiveStream.Dispose()
    }

    $validDestination = Join-Path $resolvedTestRoot "valid-output"
    Expand-AgentDuRuntimeArchive -ArchivePath $validArchivePath -DestinationPath $validDestination
    $extractedFile = Join-Path $validDestination "nested\runtime.txt"
    if (-not (Test-Path -LiteralPath $extractedFile -PathType Leaf)) {
        throw "The archive extractor did not create the nested file."
    }
    $extractedContent = [System.IO.File]::ReadAllText($extractedFile)
    if ($extractedContent -ne "runtime archive extraction works") {
        throw "The archive extractor changed the nested file contents."
    }

    $traversalArchivePath = Join-Path $resolvedTestRoot "traversal.zip"
    $traversalArchiveStream = [System.IO.File]::Create($traversalArchivePath)
    try {
        $traversalArchive = [System.IO.Compression.ZipArchive]::new(
            $traversalArchiveStream,
            [System.IO.Compression.ZipArchiveMode]::Create
        )
        try {
            $entry = $traversalArchive.CreateEntry("../escape.txt")
            $entryStream = $entry.Open()
            try {
                $writer = [System.IO.StreamWriter]::new($entryStream, [System.Text.Encoding]::UTF8)
                try {
                    $writer.Write("outside destination")
                } finally {
                    $writer.Dispose()
                }
            } finally {
                $entryStream.Dispose()
            }
        } finally {
            $traversalArchive.Dispose()
        }
    } finally {
        $traversalArchiveStream.Dispose()
    }

    $traversalDestination = Join-Path $resolvedTestRoot "traversal-output"
    $rejectedTraversal = $false
    try {
        Expand-AgentDuRuntimeArchive -ArchivePath $traversalArchivePath -DestinationPath $traversalDestination
    } catch {
        $rejectedTraversal = $true
    }
    if (-not $rejectedTraversal) {
        throw "The archive extractor accepted a path that escapes the destination."
    }
    if (Test-Path -LiteralPath (Join-Path $resolvedTestRoot "escape.txt")) {
        throw "The archive extractor wrote a file outside the destination directory."
    }

    Write-Output "PASS: nested archive entries extract correctly and path traversal is rejected."
} finally {
    if (Test-Path -LiteralPath $resolvedTestRoot) {
        $verifiedTestRoot = [System.IO.Path]::GetFullPath($resolvedTestRoot)
        if (-not $verifiedTestRoot.StartsWith($temporaryPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing to remove archive test data outside the temporary directory."
        }
        Remove-Item -LiteralPath $verifiedTestRoot -Recurse -Force
    }
}
