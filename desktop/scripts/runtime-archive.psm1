Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem

function Expand-AgentDuRuntimeArchive {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$ArchivePath,

        [Parameter(Mandatory = $true)]
        [ValidateNotNullOrEmpty()]
        [string]$DestinationPath
    )

    $resolvedArchivePath = [System.IO.Path]::GetFullPath($ArchivePath)
    $resolvedDestinationPath = [System.IO.Path]::GetFullPath($DestinationPath)
    $destinationRoot = $resolvedDestinationPath.TrimEnd(
        [System.IO.Path]::DirectorySeparatorChar,
        [System.IO.Path]::AltDirectorySeparatorChar
    )
    if ([string]::IsNullOrEmpty($destinationRoot)) {
        $destinationRoot = [System.IO.Path]::DirectorySeparatorChar.ToString()
    }
    $destinationPrefix = $destinationRoot + [System.IO.Path]::DirectorySeparatorChar

    New-Item -ItemType Directory -Path $resolvedDestinationPath -Force | Out-Null

    $archiveStream = [System.IO.File]::OpenRead($resolvedArchivePath)
    $archive = $null
    try {
        $archive = [System.IO.Compression.ZipArchive]::new(
            $archiveStream,
            [System.IO.Compression.ZipArchiveMode]::Read
        )

        foreach ($entry in $archive.Entries) {
            $entryName = $entry.FullName
            if ([string]::IsNullOrWhiteSpace($entryName)) {
                continue
            }
            if ($entryName.IndexOf([char]0) -ge 0 -or $entryName.Contains(':')) {
                throw "Archive entry contains an invalid path: $entryName"
            }
            if ([System.IO.Path]::IsPathRooted($entryName)) {
                throw "Archive entry uses a rooted path: $entryName"
            }

            $entryPath = [System.IO.Path]::GetFullPath(
                [System.IO.Path]::Combine($resolvedDestinationPath, $entryName)
            )
            if (-not $entryPath.StartsWith($destinationPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                throw "Archive entry escapes the destination directory: $entryName"
            }

            if ($entryName.EndsWith('/') -or $entryName.EndsWith('\')) {
                New-Item -ItemType Directory -Path $entryPath -Force | Out-Null
                continue
            }

            $parentPath = [System.IO.Path]::GetDirectoryName($entryPath)
            New-Item -ItemType Directory -Path $parentPath -Force | Out-Null
            $entryStream = $entry.Open()
            $destinationStream = $null
            try {
                $destinationStream = [System.IO.File]::Create($entryPath)
                $entryStream.CopyTo($destinationStream)
            } finally {
                $entryStream.Dispose()
                if ($null -ne $destinationStream) {
                    $destinationStream.Dispose()
                }
            }
        }
    } finally {
        if ($null -ne $archive) {
            $archive.Dispose()
        }
        $archiveStream.Dispose()
    }
}

Export-ModuleMember -Function Expand-AgentDuRuntimeArchive
