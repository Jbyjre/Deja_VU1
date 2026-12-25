# Puts Deja Vu1 on a Windows 10 or 11 computer and starts it. In PowerShell:
#
#     irm https://deja-vu1.pages.dev/install.ps1 | iex
#
# Run it again to update or repair. It replaces the app's own files and leaves
# backend\data (settings, printers, files) alone. It needs no administrator.
#
# DEJAVU_HOME       the folder to use, instead of finding or choosing one
# DEJAVU_ZIP        a package to install (a file or an address), not checked
# DEJAVU_NO_START   1 = install without starting
# DEJAVU_OWN_PYTHON 1 = give Deja Vu1 its own Python even when there is one
#
# Only plain ASCII in this file: Windows PowerShell 5.1 guesses the encoding.

function Install-DejaVu1 {
    param([switch]$PythonOnly)

    $ErrorActionPreference = 'Stop'
    $ProgressPreference = 'SilentlyContinue'      # the progress bar slows 5.1 down a lot
    $repo = 'https://github.com/Jbyjre/Deja_VU1'
    $release = "$repo/releases/latest/download"
    $help = "$repo/blob/main/docs/getting-started.md"

    if ($IsLinux -or $IsMacOS) {
        Write-Host 'This line is for Windows. On a Mac or Linux, paste this into Terminal:'
        Write-Host '  curl -fsSL https://deja-vu1.pages.dev/install.sh | sh'
        return
    }
    if ([Environment]::OSVersion.Version.Major -lt 10) {
        Write-Host 'Deja Vu1 needs Windows 10 or 11.' -ForegroundColor Yellow
        return
    }
    if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
        Write-Host "This computer's rules (often a work or school computer) don't let PowerShell install programs." -ForegroundColor Yellow
        Write-Host "Download the zip instead: $release/Deja_VU1.zip"
        return
    }

    # GitHub needs TLS 1.2, which the first versions of Windows 10 leave off.
    $tls = [Net.ServicePointManager]::SecurityProtocol
    if ([int]$tls -ne 0) { [Net.ServicePointManager]::SecurityProtocol = [int]$tls -bor 3072 }

    # A computer without Python 3.8 or newer gets python.org's small package,
    # used by Deja Vu1 alone.
    $pyVersion = '3.14.11'
    $pyBuilds = @{
        AMD64 = 'amd64', '52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964'
        ARM64 = 'arm64', 'e3468b4af2bec7dd6390a271f347213b1a18658b0bf33a9d2b73554a2fba536e'
        x86   = 'win32', 'f1543601436a99754e06c366269424551fe78fd204a17d08b159ff6e64ac0128'
    }
    $pyFolder = Join-Path $env:LOCALAPPDATA 'DejaVu1\python'

    function Get-File($address, $file) {
        foreach ($try in 1..3) {
            try {
                Invoke-WebRequest $address -OutFile $file -UseBasicParsing
                return
            } catch {
                if ($try -eq 3) { throw }
                Start-Sleep (2 * $try)
            }
        }
    }

    # Get-FileHash is missing when 5.1 was opened from a PowerShell 7 window.
    function Get-Sum($file) {
        $sha = [Security.Cryptography.SHA256]::Create()
        $bytes = $sha.ComputeHash([IO.File]::ReadAllBytes($file))
        return [BitConverter]::ToString($bytes).Replace('-', '').ToLower()
    }

    function Expand-Zip($file, $folder) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [IO.Compression.ZipFile]::ExtractToDirectory($file, $folder)
    }

    # The full path of a Python that works, or nothing. Windows has a python.exe
    # that only opens the Store; it prints no path here. The path comes as hex,
    # because 5.1 garbles letters like u-umlaut in a program's output, and an
    # account name can have them.
    function Test-Python($command, $arguments = @()) {
        $ErrorActionPreference = 'Continue'       # 5.1 ends the script on any error text
        $code = 'import sys, ssl, ctypes, zlib, zipfile; ' +
            "sys.version_info >= (3, 8) and print(sys.executable.encode('utf-16-le').hex())"
        if ($command -like '*\python.exe' -and -not (Test-Path -LiteralPath $command)) { return }
        try {
            $hex = & $command @arguments -c $code 2>$null | Select-Object -Last 1
            if ($LASTEXITCODE -ne 0 -or $hex -notmatch '^[0-9a-f]+$') { return }
            $path = [Text.Encoding]::Unicode.GetString([byte[]]($hex -replace '..', '0x$& ' -split ' ' -ne ''))
            if (Test-Path -LiteralPath $path) { return $path }
        } catch { }
    }

    function Find-Python {
        # The py command of 2025 and later would start installing one by itself.
        $before = $env:PYTHON_MANAGER_AUTOMATIC_INSTALL
        $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = 'false'
        try {
            $own = Test-Python (Join-Path $pyFolder 'python.exe')
            if ($env:DEJAVU_OWN_PYTHON -eq '1') { return $own }
            foreach ($name in 'py', 'python', 'python3') {
                if (-not (Get-Command $name -CommandType Application -ErrorAction SilentlyContinue)) { continue }
                $found = if ($name -eq 'py') { Test-Python $name @('-3') } else { Test-Python $name }
                if ($found) { return $found }
            }
            $folders = "$env:LOCALAPPDATA\Programs\Python\Python3*", "$env:ProgramFiles\Python3*"
            foreach ($folder in Get-Item $folders -ErrorAction SilentlyContinue) {
                $found = Test-Python (Join-Path $folder.FullName 'python.exe')
                if ($found) { return $found }
            }
            return $own
        } finally {
            $env:PYTHON_MANAGER_AUTOMATIC_INSTALL = $before
        }
    }

    function Get-Python {
        $kind = $env:PROCESSOR_ARCHITEW6432
        if (-not $kind) { $kind = $env:PROCESSOR_ARCHITECTURE }
        $byHand = 'Install Python from https://www.python.org/downloads/ and paste the line again.'
        if (-not $pyBuilds.ContainsKey($kind)) { throw "It needs Python 3.8 or newer. $byHand" }
        $build, $sum = $pyBuilds[$kind]
        Write-Host 'This computer has no Python 3.8 or newer. Getting a copy just for Deja Vu1 (12 MB, from python.org)...'
        Write-Host "It goes in $pyFolder and changes nothing else."
        $zip = Join-Path $temp 'python.zip'
        try {
            Get-File "https://www.python.org/ftp/python/$pyVersion/python-$pyVersion-embed-$build.zip" $zip
        } catch {
            throw "Python couldn't be downloaded ($($_.Exception.Message)). $byHand"
        }
        if ((Get-Sum $zip) -ne $sum) { throw 'The Python download arrived damaged. Paste the line again in a minute.' }
        $new = Join-Path $temp 'python'
        Expand-Zip $zip $new
        # This file shuts out every folder but Python's own, the app's included.
        Remove-Item (Join-Path $new 'python*._pth')
        if (-not (Test-Python (Join-Path $new 'python.exe'))) {
            throw "The downloaded Python doesn't run on this computer. $byHand"
        }
        if (Test-Path $pyFolder) { Remove-Item $pyFolder -Recurse -Force }
        New-Item (Split-Path $pyFolder) -ItemType Directory -Force | Out-Null
        Copy-Item $new $pyFolder -Recurse
        return Join-Path $pyFolder 'python.exe'
    }

    # The folder of the copy that ran last. Every start writes it into the link
    # that the offline page's Start button uses.
    function Get-LastCopy {
        $key = 'HKCU:\Software\Classes\deja-vu1\shell\open\command'
        $command = (Get-ItemProperty $key -ErrorAction SilentlyContinue).'(default)'
        if ($command -match '"([^"]+)\\start\.py"') { return $Matches[1] }
    }

    # Whether Python may save there: Windows' ransomware protection can keep it
    # out of Documents while PowerShell gets in.
    function Test-Folder($python, $folder) {
        $ErrorActionPreference = 'Continue'
        $code = 'import os, sys; d = sys.argv[1]; os.makedirs(d, exist_ok=True); ' +
            'p = os.path.join(d, chr(46) + str(os.getpid())); open(p, chr(119)).close(); os.remove(p)'
        try { & $python -c $code $folder 2>$null | Out-Null } catch { return $false }
        return $LASTEXITCODE -eq 0
    }

    function Select-Folder($python) {
        if ($env:DEJAVU_HOME) { return $env:DEJAVU_HOME }
        $documents = [Environment]::GetFolderPath('MyDocuments')
        $homeCopy = Join-Path $env:USERPROFILE 'Deja_VU1'
        $documentsCopy = if ($documents) { Join-Path $documents 'Deja_VU1' }
        foreach ($folder in (Get-LastCopy), $documentsCopy, $homeCopy) {
            if ($folder -and (Test-Path -LiteralPath (Join-Path $folder 'start.py'))) { return $folder }
        }
        # A new copy goes in Documents, unless OneDrive syncs that folder: it
        # would upload every reading and can hold on to a file being saved.
        $synced = $documents -match '\\OneDrive( - [^\\]+)?(\\|$)' -or
            ($env:OneDrive -and "$documents\".StartsWith("$env:OneDrive\", 'OrdinalIgnoreCase'))
        if ($documentsCopy -and -not $synced -and (Test-Folder $python $documentsCopy)) { return $documentsCopy }
        return $homeCopy
    }

    function Get-App {
        $zip = Join-Path $temp 'app.zip'
        if ($env:DEJAVU_ZIP) {
            if (Test-Path -LiteralPath $env:DEJAVU_ZIP) { Copy-Item -LiteralPath $env:DEJAVU_ZIP $zip }
            else { Get-File $env:DEJAVU_ZIP $zip }
            return $zip
        }
        # Twice, because a release can come out between the two downloads.
        foreach ($try in 1..2) {
            Get-File "$release/Deja_VU1.zip" $zip
            $sums = Join-Path $temp 'sums.txt'
            Get-File "$release/SHA256SUMS.txt" $sums
            $line = Get-Content $sums | Where-Object { $_ -match '\sDeja_VU1\.zip$' }
            if ($line -and (Get-Sum $zip) -eq ($line -split '\s+')[0]) { return $zip }
        }
        throw 'the download arrived damaged'
    }

    # Ask the running copy to stop, then end what is left of it. A print goes on:
    # the printer runs its file by itself.
    function Stop-Running($folder) {
        $port = 8000
        $saved = Join-Path $folder 'backend\data\port.txt'
        try {
            if (Test-Path -LiteralPath $saved) { $port = [int](Get-Content -LiteralPath $saved -TotalCount 1) }
        } catch { }
        try {
            Invoke-RestMethod "http://127.0.0.1:$port/api/app/stop" -Method Post -Body '{"for_update":true}' `
                -ContentType 'application/json' -TimeoutSec 5 -UseBasicParsing | Out-Null
            Start-Sleep 3
        } catch { }
        try {
            Get-CimInstance Win32_Process -Filter "Name LIKE 'python%'" | Where-Object {
                $_.CommandLine -and ($_.CommandLine.Contains("$folder\start.py") -or
                    $_.CommandLine.Contains("$folder\backend\app.py"))
            } | Sort-Object { $_.CommandLine.Contains('app.py') } | ForEach-Object {
                Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
            }
        } catch { }
    }

    function Copy-App($from, $to) {
        New-Item $to -ItemType Directory -Force | Out-Null
        foreach ($try in 1..5) {
            try {
                Copy-Item (Join-Path $from '*') $to -Recurse -Force
                return
            } catch {
                # An antivirus or the search indexer can hold a file for a moment.
                if ($try -eq 5) {
                    throw "The files couldn't be copied to $to ($($_.Exception.Message)). Close Deja Vu1's window and paste the line again. Your settings are safe."
                }
                Start-Sleep 2
            }
        }
    }

    $temp = Join-Path ([IO.Path]::GetTempPath()) ('dejavu1-' + [Guid]::NewGuid().ToString('N').Substring(0, 8))
    try {
        New-Item $temp -ItemType Directory | Out-Null
        $python = Find-Python
        if (-not $python) { $python = Get-Python }
        if ($PythonOnly) { return }

        $folder = Select-Folder $python
        $mine = Test-Path -LiteralPath (Join-Path $folder 'start.py')
        if (Test-Path -LiteralPath (Join-Path $folder '.git')) {
            Write-Host "The copy in $folder came from GitHub Desktop or git, so it stays as it is."
            Write-Host 'Update it in the app: Settings, Updates.'
        } else {
            if ($mine) { Write-Host "Updating Deja Vu1 in $folder..." }
            else { Write-Host "Installing Deja Vu1 in $folder..." }
            $zip = $null
            try { $zip = Get-App } catch {
                if (-not $mine) {
                    throw "The download from GitHub didn't work ($($_.Exception.Message)). Check the internet connection and paste the line again."
                }
                Write-Host "The newest version couldn't be downloaded ($($_.Exception.Message)), so the copy you have starts instead."
            }
            if ($zip) {
                $new = Join-Path $temp 'app'
                Expand-Zip $zip $new
                if (-not (Test-Path (Join-Path $new 'backend\app.py'))) { throw 'The download is incomplete. Paste the line again in a minute.' }
                if ($mine) { Stop-Running $folder }
                Copy-App $new $folder
            }
        }
        if ($env:DEJAVU_NO_START -ne '1') {
            Push-Location -LiteralPath $folder
            try { & $python start.py --background } finally { Pop-Location }
        }
    } catch {
        Write-Host ''
        Write-Host "Deja Vu1 isn't installed yet: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "Every step, and what to do when one fails: $help"
        $global:LASTEXITCODE = 1
    } finally {
        Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# start-windows.bat runs this file with -PythonOnly to get Python first.
if ($args -contains '-PythonOnly') { Install-DejaVu1 -PythonOnly } else { Install-DejaVu1 }
