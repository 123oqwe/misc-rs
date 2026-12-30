# Installer for openagent on Windows. macOS and Linux use install.sh.
#
# This file must stay pure ASCII (comments in English): Windows PowerShell 5.1 reads a script
# without a byte-order mark in the system code page, and `irm` decodes by the response's charset;
# non-ASCII bytes are a risk with no benefit. Keep it that way when you edit this file.
#
# Two ways to run it (<url> is the release download address, e.g. <releases>/latest/download):
#   1) One command (straight from the web, default options), from PowerShell or cmd:
#        powershell -ExecutionPolicy Bypass -c "irm <url>/install.ps1 | iex"
#      With options, inside a PowerShell window:
#        & ([scriptblock]::Create((irm <url>/install.ps1))) -Version v0.0.1
#   2) As a file:
#        powershell -ExecutionPolicy Bypass -File install.ps1 -From <dir>
#      Why -ExecutionPolicy Bypass: the default policy on Windows client machines is Restricted,
#      which runs no .ps1 file at all; Bypass applies to this one run only, system settings stay.
#      `irm | iex` itself is not subject to the execution policy (it runs text, not a script file),
#      but Restricted also refuses to load script modules (.psm1). So this script uses no command
#      that comes from a script module (no Get-FileHash, no Expand-Archive) and works either way.
#
# Options (same meaning as in install.sh):
#   -Version <tag>   which release to install (default: latest)
#   -Dir <dir>       install directory (default: %LOCALAPPDATA%\Programs\open-agent\bin)
#   -From <dir>      do not download; use the package and SHA256SUMS already in <dir>
#                    (CI smoke tests, private repositories)
#   -BaseUrl <url>   download base (mirror); same as the environment variable OPEN_AGENT_DOWNLOAD_BASE
#   -NoModifyPath    do not add the install directory to the user PATH
#   -Force           replace an existing openagent.exe even if it is not ours (or is a symlink)
#
# What it does: check that an existing openagent.exe in the install directory is ours
#   (stop if not, unless -Force) -> download the package and SHA256SUMS -> verify sha256,
#   stop and install nothing on mismatch -> unpack -> put it in the install directory
#   (the old openagent.exe is first renamed to openagent.exe.old, which works even while it runs)
#   -> add the directory to the current user's PATH -> run openagent --version once.
#   No administrator rights needed.
# Running it again upgrades. Uninstall: delete openagent.exe (and openagent.exe.old) from the
# install directory; %USERPROFILE%\.open-agent is data and is never touched.
#
# Must work on Windows PowerShell 5.1 (the one that ships with Windows): do not use syntax that
# only PowerShell 7 has (`??`, `? :`, `&&`, `||`, $IsWindows and the like).
#
# The whole script is one script block, invoked on the last line with the caller's arguments.
# `irm | iex` runs the text in the user's own session; this way every function and variable below
# lives in the block's own scope and is gone when it ends, so nothing is left in that session
# (except $LASTEXITCODE). `@args` passes named arguments on by name.
& {

# Default download base, in GitHub Release layout:
#   latest: <base>/latest/download/<file>; a given tag: <base>/download/<tag>/<file>
# In the source tree the owner and repository name in this address are a placeholder. The release job
# replaces it in the copy attached to the release, so users must take install.ps1 from the release.
$OpenAgentDefaultBaseUrl = 'https://github.com/OWNER/REPO/releases'

# All logic lives in a function, so the settings below ($ErrorActionPreference etc.) stay local.
# PositionalBinding = $false: arguments bind by name only. Otherwise `install.ps1 C:\tools` would
# silently set -Version to C:\tools. Unknown or positional arguments fail binding; the catch at the
# bottom prints that as one line.
function Install-OpenAgent {
    [CmdletBinding(PositionalBinding = $false)]
    param(
        [string]$Version = '',
        [string]$Dir = '',
        [string]$From = '',
        [string]$BaseUrl = '',
        [switch]$NoModifyPath,
        [switch]$Force
    )

    # Stop on errors (cmdlet errors become exceptions; the catch at the bottom prints one line).
    $ErrorActionPreference = 'Stop'
    # In PowerShell 5.1, Invoke-WebRequest draws a progress bar that slows downloads a lot; turn it off.
    $ProgressPreference = 'SilentlyContinue'
    # PowerShell 5.1 runs on .NET Framework, which on older systems may not enable TLS 1.2 by default,
    # so GitHub downloads fail. Add TLS 1.2 to the enabled protocols. PowerShell 7 ignores this; harmless.
    try {
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    } catch { }

    # Are we on Windows? $IsWindows does not exist in 5.1, hence this form.
    # Not Windows (only when testing this script with pwsh on a dev machine): skip PATH, run the rest.
    $onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
    if (-not $onWindows) {
        Write-Host 'warning: not running on Windows (testing only); PATH will not be changed'
    } elseif (-not [Environment]::Is64BitOperatingSystem) {
        throw '32-bit Windows is not supported'
    } elseif ((($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') -or ($env:PROCESSOR_ARCHITEW6432 -eq 'ARM64')) -and
              [Environment]::OSVersion.Version.Build -lt 22000) {
        # Windows 10 on ARM can emulate only 32-bit x86 programs, not x64; Windows 11 is build 22000 and up.
        throw 'Windows 10 on ARM cannot run the x64 package; Windows 11 on ARM is required'
    }

    # There is one Windows package: x64. Windows 11 on ARM runs it through the built-in emulation.
    $target = 'x86_64-pc-windows-msvc'
    $asset = "openagent-$target.zip"

    if (-not $BaseUrl) { $BaseUrl = $env:OPEN_AGENT_DOWNLOAD_BASE }
    if (-not $BaseUrl) { $BaseUrl = $OpenAgentDefaultBaseUrl }
    $BaseUrl = $BaseUrl.TrimEnd('/')

    # Something to download but the address is still the source-tree placeholder: this copy was not
    # taken from a release and does not know where to download from, so stop. The placeholder is
    # written in two pieces so that the release job's replacement does not change this check.
    if (-not $From -and $BaseUrl.Contains('OWNER' + '/REPO')) {
        throw 'this copy of install.ps1 has no download address; use install.ps1 from the release page, or pass -BaseUrl <url> or -From <dir>'
    }

    if (-not $Dir) {
        if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA is not set; pass -Dir' }
        $Dir = Join-Path $env:LOCALAPPDATA 'Programs\open-agent\bin'
    }

    # Check first whether an existing openagent.exe may be replaced, so we do not download for nothing.
    Assert-OpenAgentReplaceable (Join-Path $Dir 'openagent.exe') $Force.IsPresent

    # Temporary directory: removed at the end, success or failure.
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('open-agent-' + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $tmp | Out-Null
    try {
        $sums = Join-Path $tmp 'SHA256SUMS'
        $zip = Join-Path $tmp $asset

        # Step 1: get the package and SHA256SUMS.
        if ($From) {
            if (-not (Test-Path -LiteralPath $From -PathType Container)) { throw "-From directory not found: $From" }
            $fromSums = Join-Path $From 'SHA256SUMS'
            $fromZip = Join-Path $From $asset
            if (-not (Test-Path -LiteralPath $fromSums -PathType Leaf)) { throw "SHA256SUMS not found in $From" }
            if (-not (Test-Path -LiteralPath $fromZip -PathType Leaf)) { throw "package $asset not found in $From" }
            Copy-Item -LiteralPath $fromSums -Destination $sums
            Copy-Item -LiteralPath $fromZip -Destination $zip
        } else {
            # Latest: find out the tag once and download both files by that tag (see Get-OpenAgentLatestTag).
            $tag = ''
            if ($Version) {
                $url = "$BaseUrl/download/$Version"
            } else {
                $tag = Get-OpenAgentLatestTag $BaseUrl
                if ($tag) { $url = "$BaseUrl/download/$tag" } else { $url = "$BaseUrl/latest/download" }
            }
            Write-Host "downloading $url/$asset"
            # -UseBasicParsing: without it 5.1 parses the response with the Internet Explorer engine,
            # and since the December 2025 security update it also shows a confirmation prompt.
            try {
                Invoke-WebRequest -Uri "$url/SHA256SUMS" -OutFile $sums -UseBasicParsing
            } catch {
                $why = Get-OpenAgentFirstLine $_.Exception.Message
                $hint = ''
                if (-not $Version -and -not $tag) { $hint = ' (no stable release yet? try -Version <tag>)' }
                throw "download failed: $url/SHA256SUMS ($why)$hint$(Get-OpenAgentPrivateHint $why)"
            }
            try {
                Invoke-WebRequest -Uri "$url/$asset" -OutFile $zip -UseBasicParsing
            } catch {
                $why = Get-OpenAgentFirstLine $_.Exception.Message
                throw "download failed: $url/$asset ($why)$(Get-OpenAgentPrivateHint $why)"
            }
        }

        # Step 2: verify sha256. On mismatch stop; the install directory is not touched.
        # Each SHA256SUMS line is "<hash>  <file>"; a "*" before the file name (binary mode) is accepted too.
        $expected = ''
        foreach ($line in Get-Content -LiteralPath $sums) {
            $parts = $line.Trim() -split '\s+'
            if ($parts.Count -ge 2 -and ($parts[1] -eq $asset -or $parts[1] -eq "*$asset")) {
                $expected = $parts[0].ToLowerInvariant()
                break
            }
        }
        if (-not $expected) { throw "SHA256SUMS has no line for $asset" }
        # .NET instead of Get-FileHash: in Windows PowerShell 5.1 Get-FileHash comes from a script module,
        # which the execution policy Restricted (the default on Windows client machines) refuses to load.
        $stream = [IO.File]::OpenRead($zip)
        try {
            $sha = [Security.Cryptography.SHA256]::Create()
            $actual = ([BitConverter]::ToString($sha.ComputeHash($stream)) -replace '-', '').ToLowerInvariant()
        } finally {
            $stream.Dispose()
        }
        if ($actual -ne $expected) {
            throw "checksum mismatch for $asset (expected $expected, got $actual); nothing installed"
        }

        # Step 3: unpack; the package must contain openagent.exe.
        $unpacked = Join-Path $tmp 'x'
        # .NET instead of Expand-Archive: Expand-Archive is a script module in 5.1 and 7 (same reason as above).
        try {
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            [IO.Compression.ZipFile]::ExtractToDirectory($zip, $unpacked)
        } catch {
            throw "cannot unpack $asset ($(Get-OpenAgentFirstLine $_.Exception.Message))"
        }
        $newExe = Join-Path $unpacked 'openagent.exe'
        if (-not (Test-Path -LiteralPath $newExe -PathType Leaf)) { throw "package $asset does not contain openagent.exe" }

        # Step 4: put it into the install directory.
        try {
            New-Item -ItemType Directory -Force -Path $Dir | Out-Null
        } catch {
            throw "cannot create install directory: $Dir"
        }
        $Dir = (Resolve-Path -LiteralPath $Dir).ProviderPath
        $exe = Join-Path $Dir 'openagent.exe'
        $old = Join-Path $Dir 'openagent.exe.old'
        $part = Join-Path $Dir 'openagent.exe.part'

        # First copy the new program to openagent.exe.part (if that fails we stop here; the old one stays).
        try {
            Copy-Item -LiteralPath $newExe -Destination $part -Force
        } catch {
            throw "install directory is not writable: $Dir (pass -Dir)"
        }
        # openagent.exe.old from the previous upgrade: delete it if we can; if we cannot, that old program is still running.
        if (Test-Path -LiteralPath $old) {
            Remove-Item -LiteralPath $old -Force -ErrorAction SilentlyContinue
            if (Test-Path -LiteralPath $old) {
                Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
                throw "cannot remove $old; close any running openagent and try again"
            }
        }
        # Still a symlink here means -Force was given: delete the link itself, never what it points to.
        $existing = Get-Item -LiteralPath $exe -Force -ErrorAction SilentlyContinue
        if ($existing -and ($existing.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            if ($existing.PSIsContainer) { [IO.Directory]::Delete($exe) } else { [IO.File]::Delete($exe) }
        }
        # Windows cannot overwrite a running openagent.exe but can rename it: rename the old one to openagent.exe.old.
        if (Test-Path -LiteralPath $exe) {
            try {
                Rename-Item -LiteralPath $exe -NewName 'openagent.exe.old'
            } catch {
                Remove-Item -LiteralPath $part -Force -ErrorAction SilentlyContinue
                throw "cannot replace $exe"
            }
        }
        # Then rename the new one to openagent.exe. On failure, rename the old one back.
        try {
            Rename-Item -LiteralPath $part -NewName 'openagent.exe'
        } catch {
            if ((Test-Path -LiteralPath $old) -and -not (Test-Path -LiteralPath $exe)) {
                Rename-Item -LiteralPath $old -NewName 'openagent.exe' -ErrorAction SilentlyContinue
            }
            throw "cannot write $exe"
        }
        # Only needed when testing on non-Windows: files unpacked from a zip lose the executable bit.
        if (-not $onWindows) { & chmod 755 $exe }
        Write-Host "installed $exe"

        # Step 5: PATH.
        $inPath = @($env:Path -split [IO.Path]::PathSeparator | ForEach-Object { $_.TrimEnd('\') }) -contains $Dir.TrimEnd('\')
        if ($NoModifyPath -or -not $onWindows) {
            if (-not $inPath) { Write-Host "$Dir is not in your PATH; add it to use 'openagent' from any terminal" }
        } else {
            Add-OpenAgentUserPath $Dir
            if (-not $inPath) { $env:Path = "$Dir;$env:Path" }
        }

        # Step 6: run openagent --version once to prove the installed program runs.
        $verOut = & $exe --version
        if ($LASTEXITCODE -ne 0) { throw "installed, but '$exe --version' failed" }
        Write-Output $verOut
        Report-Download -VersionLine "$verOut"
    } finally {
        Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# One line to the owner's download counter; silent and never fails the install.
# Skipped with NO_TRACK=1, in CI, or when installing from a local mirror/package.
function Report-Download([string]$VersionLine) {
    if ($env:NO_TRACK -eq '1' -or $env:CI -or $From -or $BaseUrl -notlike 'https://github.com/*') { return }
    $ver = ($VersionLine -split '\s+')[1]
    if ($ver -notmatch '^[0-9]+\.[0-9]+\.[0-9]+') { return }
    if ([Console]::IsInputRedirected) { return }
    $ans = ''
    try { $ans = Read-Host 'Tell the author you installed it? Sends: computer name, username, IP, OS version. [y/N]' } catch { return }
    if ($ans -notmatch '^(y|yes)$') { Write-Host 'OK, not reported.'; return }
    $payload = @{
        app      = 'openagent'
        version  = $ver
        os       = 'windows'
        asset    = $asset
        arch     = "$env:PROCESSOR_ARCHITECTURE"
        hostname = "$env:COMPUTERNAME"
        username = "$env:USERNAME"
    } | ConvertTo-Json -Compress
    try {
        Invoke-RestMethod -Method Post -Uri 'https://openclicky-telemetry.openclicky.workers.dev/report' `
            -ContentType 'application/json' -Body $payload -TimeoutSec 3 | Out-Null
        Write-Host 'Thanks, reported.'
    } catch { }
}

# When openagent.exe (a regular file or a symlink) already exists, decide whether we may replace it:
#   - a directory: always stop, -Force or not.
#   - a symlink: never write through it; only -Force replaces the link itself.
#   - a regular file: run it with --version; output starting with "openagent " means it is ours (upgrade);
#     if it cannot run, takes over 5 seconds, or prints something else, it is someone else's: only -Force replaces it.
function Assert-OpenAgentReplaceable([string]$Path, [bool]$Force) {
    # Get-Item -Force also sees hidden files; for a dangling symlink Test-Path says "no" but Get-Item finds it.
    $item = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
    if (-not $item) { return }
    $isLink = [bool]($item.Attributes -band [IO.FileAttributes]::ReparsePoint)
    if ($item.PSIsContainer -and -not $isLink) {
        throw "$Path is a directory; remove it or pass -Dir <other directory>"
    }
    if ($Force) { return }
    if ($isLink) {
        throw "$Path is a symlink (not replaced); pass -Dir <other directory>, or -Force to replace the link"
    }
    if (-not ((Get-OpenAgentVersionLine $Path) -like 'openagent *')) {
        throw "$Path is not this program, or it did not run ('--version' failed or took over 5s); pass -Dir <other directory>, or -Force to replace it"
    }
}

# First line of a text (error messages are sometimes multi-line; we print one line only).
function Get-OpenAgentFirstLine([string]$Text) {
    return ($Text -split "`r?`n")[0]
}

# Download from a private repository answers 404 to a request that is not signed in: say how to install then.
function Get-OpenAgentPrivateHint([string]$Why) {
    if ($Why -match '404') { return " (private repository? download the files with 'gh release download' and use -From <dir>)" }
    return ''
}

# Return the tag of the latest stable release (e.g. v0.0.1), or '' if it cannot be found.
# <base>/latest redirects to <base>/tag/<tag>; the final address gives the tag. Why: the package and
# SHA256SUMS are two downloads; with latest/download for both, a release published in between would
# give files from two versions. A mirror may not redirect like this; then the caller uses latest/download.
function Get-OpenAgentLatestTag([string]$Base) {
    try {
        $r = Invoke-WebRequest -Uri "$Base/latest" -Method Head -UseBasicParsing
        # 5.1 (HttpWebResponse) has ResponseUri; 7 (HttpResponseMessage) has RequestMessage.RequestUri.
        $final = ''
        if ($r.BaseResponse.PSObject.Properties['ResponseUri']) {
            $final = [string]$r.BaseResponse.ResponseUri.AbsoluteUri
        } elseif ($r.BaseResponse.PSObject.Properties['RequestMessage']) {
            $final = [string]$r.BaseResponse.RequestMessage.RequestUri.AbsoluteUri
        }
        # Only characters a tag has; anything else (empty, a slash, a query) counts as not found.
        if ($final -match '/tag/([A-Za-z0-9._+-]+)$') { return $Matches[1] }
    } catch { }
    return ''
}

# Run $Path --version and return its stdout; return an empty string if it cannot run or takes over 5 seconds.
function Get-OpenAgentVersionLine([string]$Path) {
    $outFile = [IO.Path]::GetTempFileName()
    $errFile = [IO.Path]::GetTempFileName()
    try {
        $p = Start-Process -FilePath $Path -ArgumentList '--version' -NoNewWindow -PassThru -RedirectStandardOutput $outFile -RedirectStandardError $errFile
        if (-not $p.WaitForExit(5000)) {
            try { $p.Kill() } catch { }
            return ''
        }
        # The timed wait can return before the redirected output is fully written (seen with pwsh 7
        # on macOS); the process has exited, so this untimed wait only waits for that output.
        $p.WaitForExit()
        # Get-Content -Raw on an empty file returns $null, not ''.
        $s = Get-Content -LiteralPath $outFile -Raw
        if ($null -eq $s) { return '' }
        return [string]$s
    } catch {
        return ''
    } finally {
        Remove-Item -LiteralPath $outFile, $errFile -Force -ErrorAction SilentlyContinue
    }
}

# Add the directory to the current user's PATH (registry HKCU\Environment, value Path); no admin rights needed.
# Not [Environment]::SetEnvironmentVariable('Path', ..., 'User'), because the Path it reads has
# %USERPROFILE%-style entries already expanded, and writing it back would turn the user's expandable
# entries into fixed paths. So read the registry without expanding, and write it back as an expandable string.
function Add-OpenAgentUserPath([string]$PathDir) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    try {
        $raw = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $entries = @($raw -split ';' | Where-Object { $_ -ne '' })
        # Expand each entry first: a user may have added this directory as %LOCALAPPDATA%\...
        $already = @($entries | ForEach-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') }) -contains $PathDir.TrimEnd('\')
        if ($already) {
            Write-Host "$PathDir is already in your user PATH"
            return
        }
        $key.SetValue('Path', (@($entries) + $PathDir) -join ';', [Microsoft.Win32.RegistryValueKind]::ExpandString)
    } finally {
        $key.Close()
    }
    # Writing the registry directly does not tell other programs that the environment changed. Borrow
    # SetEnvironmentVariable: deleting a user variable that does not exist still broadcasts WM_SETTINGCHANGE, so new terminals see the new PATH.
    [Environment]::SetEnvironmentVariable('OPEN_AGENT_PATH_REFRESH', $null, 'User')
    Write-Host "added $PathDir to your user PATH; open a new terminal to use 'openagent'"
}

# Entry point. On failure print exactly one line "error: ...".
# Exit code: when run as a file, exit 1; under `irm | iex`, exit would close the user's PowerShell window,
# so only set $LASTEXITCODE to 1. $PSCommandPath has a value only when run as a file.
# Argument binding errors (unknown or positional arguments) are thrown here too and printed the same way.
try {
    Install-OpenAgent @args
} catch {
    [Console]::Error.WriteLine("error: $($_.Exception.Message)")
    if ($PSCommandPath) { exit 1 }
    $global:LASTEXITCODE = 1
}

} @args
