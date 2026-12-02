@echo off & setlocal & set "BAT_FILE=%~f0" & powershell -NoProfile -ExecutionPolicy Bypass -Command "$raw=[IO.File]::ReadAllText($env:BAT_FILE,(New-Object System.Text.UTF8Encoding($false))); $m='#__PS_SCRIPT_BELOW__'; $i=$raw.LastIndexOf($m); if($i -lt 0){ Write-Host 'ERROR: PS marker not found'; exit 1 }; $ps=$raw.Substring($i+$m.Length); $sb=[scriptblock]::Create($ps); & $sb" & pause & exit /b

#__PS_SCRIPT_BELOW__

$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'

# Force the console code page and .NET encoding to UTF-8 without a BOM.
# This prevents garbled logs when winget outputs UTF-16LE/CP949 on Korean Windows.
try { chcp 65001 > $null } catch {}

try {
    [Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
    $OutputEncoding = [System.Text.UTF8Encoding]::new($false)
} catch {}

# Prevent the Restricted execution policy from blocking globally installed npm .ps1 scripts, such as claude.
try {
    Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force -ErrorAction SilentlyContinue
} catch {}

# Force TLS 1.2 for downloads from bun.sh and astral.sh. Older Windows versions default to TLS 1.0.
try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch {}

$LogFile = Join-Path $env:TEMP 'ax-edu-setup.log'
# Initialize LogFile as UTF-8 without a BOM to match the encoding of winget and native executable output.
$_utf8NoBom = [System.Text.UTF8Encoding]::new($false)
[System.IO.File]::WriteAllText($LogFile, "=== $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ===`r`n", $_utf8NoBom)

Write-Host ""
Write-Host "AX Edu - Windows Setup"
Write-Host ""

$Failed = @()

function Refresh-Path {
    # 1) Read the Machine and User PATH values from the registry again.
    $m = [Environment]::GetEnvironmentVariable('Path', 'Machine')
    $u = [Environment]::GetEnvironmentVariable('Path', 'User')
    $env:Path = "$m;$u"
    # 2) Prepend standard installation paths for Git, Python, and Node.
    #    This handles delays in winget/setx environment broadcasts or MSI installer PATH updates.
    $extra = @(
        'C:\Program Files\Git\cmd',
        'C:\Program Files\Git\bin',
        (Join-Path $env:LOCALAPPDATA 'Programs\Git\cmd'),
        'C:\Program Files\nodejs',
        (Join-Path $env:APPDATA 'npm'),
        'C:\Program Files\Python314',
        'C:\Program Files\Python313',
        'C:\Program Files\Python312',
        'C:\Program Files\Python311',
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python314'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312'),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links'),
        (Join-Path $env:ProgramFiles 'GitHub CLI'),
        (Join-Path $env:LOCALAPPDATA 'Programs\GitHub CLI')
    )
    foreach ($p in $extra) {
        if ($p -and (Test-Path $p) -and ($env:Path -notlike "*$p*")) {
            $env:Path = "$p;$env:Path"
        }
    }
}

function Has-Command {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

# Timeout wrapper: kill an external process and return -1 if it does not exit within N seconds.
# This lets setup continue if winget or an installer hangs on a UAC or Microsoft Store dialog.
# Return values: normal exit=ExitCode, timeout=-1, exception=-2, unknown ExitCode=-3.
# Start-Process with -PassThru and redirected output can return a null ExitCode even after WaitForExit.
# ProcessStartInfo retains the process handle directly. ReadToEndAsync collects both output streams to prevent deadlocks and null exit codes.
function Invoke-WithTimeout {
    param(
        [Parameter(Mandatory)][string]$FilePath,
        [string[]]$Arguments = @(),
        [int]$TimeoutSec = 180
    )
    $p = $null
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        # ProcessStartInfo with UseShellExecute=false calls Win32 CreateProcess directly.
        # It cannot directly run .cmd/.bat files or resolve extensionless commands such as 'npm' to npm.cmd.
        # Delegate these commands, including 'winget' and 'code.cmd', to cmd.exe /c for native command resolution.
        # Run commands with an explicit .exe extension directly.
        $exeToRun = $FilePath
        $argsToRun = $Arguments
        $ext = [System.IO.Path]::GetExtension($FilePath)
        if (-not $ext -or $ext -match '^\.(cmd|bat)$') {
            $exeToRun = $env:ComSpec
            $quotedFile = if ($FilePath -match '\s') { '"' + $FilePath + '"' } else { $FilePath }
            $argsToRun = @('/c', $quotedFile) + $Arguments
        }
        $psi.FileName = $exeToRun
        if ($argsToRun -and $argsToRun.Count -gt 0) {
            # Current callers pass arguments without spaces, so a simple join is sufficient.
            $psi.Arguments = ($argsToRun -join ' ')
        }
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $p = [System.Diagnostics.Process]::Start($psi)
        # Synchronous ReadToEnd can deadlock if either buffer fills. Read both streams with asynchronous tasks.
        $outTask = $p.StandardOutput.ReadToEndAsync()
        $errTask = $p.StandardError.ReadToEndAsync()
        if (-not $p.WaitForExit($TimeoutSec * 1000)) {
            try { $p.Kill() } catch {}
            "[timeout] $FilePath after $TimeoutSec s" | Add-Content -Path $LogFile -Encoding utf8
            return -1
        }
        # After the child exits, wait up to 5 seconds for the stream tasks to finish.
        try {
            $tasks = New-Object System.Threading.Tasks.Task[] 2
            $tasks[0] = $outTask
            $tasks[1] = $errTask
            [System.Threading.Tasks.Task]::WaitAll($tasks, 5000) | Out-Null
        } catch {}
        if ($outTask.IsCompleted -and -not $outTask.IsFaulted) {
            $outText = $outTask.Result
            if ($outText) { $outText | Add-Content -Path $LogFile -Encoding utf8 }
        }
        if ($errTask.IsCompleted -and -not $errTask.IsFaulted) {
            $errText = $errTask.Result
            if ($errText) { $errText | Add-Content -Path $LogFile -Encoding utf8 }
        }
        $code = $p.ExitCode
        if ($null -eq $code) {
            "[exitcode-null] $FilePath - HasExited=$($p.HasExited)" | Add-Content -Path $LogFile -Encoding utf8
            return -3
        }
        return $code
    } catch {
        $_ | Out-String | Add-Content -Path $LogFile
        return -2
    } finally {
        if ($p) { try { $p.Dispose() } catch {} }
    }
}

# python/python3 can be Microsoft Store App Execution Alias stubs.
# These stubs are 0-1 KB reparse points under %LOCALAPPDATA%\Microsoft\WindowsApps\.
# They open the Microsoft Store and can hang indefinitely. Return only real executable paths.
function Get-RealCommandPath {
    param([string]$Name)
    $candidates = & where.exe $Name 2>$null
    if (-not $candidates) { return $null }
    foreach ($c in $candidates) {
        if ($c -like '*\WindowsApps\*') { continue }
        try {
            $info = Get-Item $c -ErrorAction SilentlyContinue
            if ($info -and $info.Length -gt 4096) { return $c }
        } catch {}
    }
    return $null
}

function Read-JsonSettings {
    param([string]$Path)
    if (-not (Test-Path $Path)) { return [PSCustomObject]@{} }
    try {
        $raw = Get-Content $Path -Raw -Encoding UTF8
        if ([string]::IsNullOrWhiteSpace($raw)) { return [PSCustomObject]@{} }
        $raw = $raw -replace '(?ms)/\*.*?\*/', ''
        $raw = $raw -replace '(?m)^\s*//[^\r\n]*', ''
        if ([string]::IsNullOrWhiteSpace($raw)) { return [PSCustomObject]@{} }
        return $raw | ConvertFrom-Json
    } catch {
        Copy-Item $Path "$Path.bak" -Force -ErrorAction SilentlyContinue
        return [PSCustomObject]@{}
    }
}

function Format-Json {
    param([Parameter(Mandatory, ValueFromPipeline)][string]$Json)
    $indent = 0
    $lines = $Json -split "`r?`n"
    $out = foreach ($line in $lines) {
        $trimmed = $line.TrimStart()
        if ($trimmed -match '^[\}\]]') { $indent = [Math]::Max(0, $indent - 1) }
        $formatted = (' ' * ($indent * 2)) + ($trimmed -replace ':\s{2,}', ': ')
        if ($trimmed -match '[\{\[]\s*$') { $indent++ }
        $formatted
    }
    return ($out -join "`r`n")
}

function Write-JsonFile {
    param([string]$Path, $Object)
    if (Test-Path $Path) {
        Copy-Item $Path "$Path.bak" -Force -ErrorAction SilentlyContinue
    }
    $json = $Object | ConvertTo-Json -Depth 20
    $pretty = Format-Json -Json $json
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    [System.IO.File]::WriteAllText($Path, $pretty, $utf8)
}

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
$isAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) {
    Write-Host "  Requesting administrator privileges... When the UAC dialog appears, click 'Yes'."
    try {
        $batPath = $env:BAT_FILE
        if ($batPath -and (Test-Path $batPath)) {
            Start-Process cmd -Verb RunAs -ArgumentList ("/c `"`"" + $batPath + "`"`"")
            [Environment]::Exit(0)
        }
    } catch {}
    Write-Host "  Continuing without administrator privileges (some installations can fail)."
} else {
    Write-Host "  Running with administrator privileges."
}

if (-not (Has-Command 'winget')) {
    Write-Host "  WARN: winget is not available. Some automatic installations cannot proceed."
}

# 1. Node.js
Write-Host "[Node.js] Checking"
if (Has-Command 'node') {
    Write-Host "  OK: Node.js is already installed."
} else {
    Write-Host "  Installing Node.js... (up to 3 minutes)"
    "[winget] OpenJS.NodeJS.LTS install start" | Add-Content -Path $LogFile -Encoding utf8
    $nodeExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','OpenJS.NodeJS.LTS','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity','--scope','user') -TimeoutSec 180
    "[winget] OpenJS.NodeJS.LTS exit=$nodeExit" | Add-Content -Path $LogFile -Encoding utf8
    if ($nodeExit -eq -1) { Write-Host "  Node.js installation timed out - continuing to the next step." }
    Refresh-Path
    if (Has-Command 'node') {
        Write-Host "  OK: Node.js installation completed."
    } else {
        Write-Host "  WARN: Node.js installation failed. Install it manually from https://nodejs.org"
        $Failed += 'Node.js'
    }
}

# 2. Git (winget exit code check and direct download fallback from GitHub)
Write-Host "[Git] Checking"
function Test-GitInstalled {
    # Check PATH first.
    if (Has-Command 'git') { return $true }
    # Check standard installation paths directly to handle delayed PATH updates.
    $candidates = @(
        'C:\Program Files\Git\cmd\git.exe',
        'C:\Program Files (x86)\Git\cmd\git.exe',
        (Join-Path $env:LOCALAPPDATA 'Programs\Git\cmd\git.exe')
    )
    foreach ($c in $candidates) { if (Test-Path $c) { return $true } }
    return $false
}

if (Test-GitInstalled) {
    Refresh-Path
    Write-Host "  OK: Git is already installed."
} else {
    Write-Host "  Installing Git... (1-2 minutes)"
    $gitOk = $false

    # 1) Try winget with a 180-second timeout.
    if (Has-Command 'winget') {
        "[winget] Git.Git install start" | Add-Content -Path $LogFile -Encoding utf8
        $wingetExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','Git.Git','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity','--scope','user') -TimeoutSec 180
        "[winget] Git.Git exit=$wingetExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        # Exit codes can be unreliable. Use Test-GitInstalled to check the installation on disk.
        if (Test-GitInstalled) { $gitOk = $true }
        elseif ($wingetExit -eq -1) {
            Write-Host "  winget timed out. Attempting a direct download from GitHub..."
        } else {
            $exitDisplay = if ($null -eq $wingetExit -or "$wingetExit" -eq '') { 'unknown' } else { "$wingetExit" }
            Write-Host "  winget failed (exit=$exitDisplay). Attempting a direct download from GitHub..."
        }
    } else {
        Write-Host "  winget is not installed. Attempting a direct download from GitHub..."
    }

    # 2) Download an official Git for Windows release from GitHub as a fallback. The installer timeout is 240 seconds.
    if (-not $gitOk) {
        $gitInstaller = Join-Path $env:TEMP 'Git-installer.exe'
        try {
            $apiUrl = 'https://api.github.com/repos/git-for-windows/git/releases/latest'
            $rel = Invoke-RestMethod -UseBasicParsing -Uri $apiUrl -TimeoutSec 30 -Headers @{'User-Agent'='ax-edu-setup'}
            $asset = $rel.assets | Where-Object { $_.name -match '^Git-[\d.]+-64-bit\.exe$' } | Select-Object -First 1
            if (-not $asset) { throw 'Git for Windows 64-bit installer not found' }
            "[github] downloading $($asset.name)" | Add-Content -Path $LogFile -Encoding utf8
            Invoke-WebRequest -UseBasicParsing -Uri $asset.browser_download_url -OutFile $gitInstaller -TimeoutSec 180
            $instExit = Invoke-WithTimeout -FilePath $gitInstaller -Arguments @('/VERYSILENT','/NORESTART','/SUPPRESSMSGBOXES','/CURRENTUSER','/COMPONENTS=ext\reg\shellhere,ext\reg\guihere,gitlfs,assoc,assoc_sh') -TimeoutSec 240
            "[github] installer exit=$instExit" | Add-Content -Path $LogFile -Encoding utf8
            Remove-Item $gitInstaller -Force -ErrorAction SilentlyContinue
            Refresh-Path
            if (Test-GitInstalled) { $gitOk = $true }
        } catch {
            $_ | Out-String | Add-Content -Path $LogFile
        }
    }

    if ($gitOk) {
        Write-Host "  OK: Git installation completed."
    } else {
        Write-Host "  WARN: Git installation failed. Install it manually from https://git-scm.com"
        $Failed += 'Git'
    }
}

# 3. Python (skip Microsoft Store stubs, prefer 3.14, fall back to 3.13/3.12)
Write-Host "[Python] Checking"
function Test-PythonVersion {
    param([string]$MajorMinor)
    $escaped = [regex]::Escape($MajorMinor)
    # Prefer the py launcher (standard on Windows 10/11). It is most accurate when multiple Python versions coexist.
    $pyLauncher = Get-RealCommandPath 'py'
    if ($pyLauncher) {
        try {
            $ver = & $pyLauncher "-$MajorMinor" --version 2>&1
            if ($ver -match "Python $escaped\.") { return $true }
        } catch {}
    }
    # Call python.exe directly, excluding Microsoft Store stubs, if PATH points to the target version.
    $pyReal = Get-RealCommandPath 'python'
    if ($pyReal) {
        try {
            $ver = & $pyReal --version 2>&1
            if ($ver -match "Python $escaped\.") { return $true }
        } catch {}
    }
    return $false
}

$pythonCandidates = @(
    @{ Id = 'Python.Python.3.14'; Version = '3.14' },
    @{ Id = 'Python.Python.3.13'; Version = '3.13' },
    @{ Id = 'Python.Python.3.12'; Version = '3.12' }
)

if (Test-PythonVersion '3.14') {
    Write-Host "  OK: Python 3.14 is already installed."
} else {
    Write-Host "  Installing Python 3.14... (1-3 minutes)"
    $pyOk = $false
    $pyInstalledVersion = $null

    if (Has-Command 'winget') {
        foreach ($candidate in $pythonCandidates) {
            if ($pyOk) { break }
            $id = $candidate['Id']
            $version = $candidate['Version']
            "[winget] $id install start" | Add-Content -Path $LogFile -Encoding utf8
            $wingetExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install',$id,'--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity','--scope','user') -TimeoutSec 240
            "[winget] $id exit=$wingetExit" | Add-Content -Path $LogFile -Encoding utf8
            Refresh-Path
            # Exit codes can be unreliable. Use Test-PythonVersion to check the installed version.
            if (Test-PythonVersion $version) {
                $pyOk = $true
                $pyInstalledVersion = $version
                break
            }
            if ($wingetExit -eq -1) { Write-Host "  $id installation timed out - trying the next Python candidate." }
        }
    } else {
        Write-Host "  WARN: Skipping Python installation because winget is not available."
    }

    if ($pyOk) {
        if ($pyInstalledVersion) {
            Write-Host "  OK: Python $pyInstalledVersion installation completed."
        } else {
            Write-Host "  OK: Python installation completed."
        }
    } else {
        Write-Host "  WARN: Python installation failed. Install it manually from https://python.org"
        $Failed += 'Python'
    }
}

# 4. bun
Write-Host "[bun] Checking"
$bunPath = Join-Path $env:USERPROFILE '.bun\bin\bun.exe'
if ((Has-Command 'bun') -or (Test-Path $bunPath)) {
    Write-Host "  OK: bun is already installed."
} else {
    Write-Host "  Installing bun..."
    # Run install.ps1 in a child PowerShell process.
    # In the parent context, IEX with `*>>` redirection converts curl.exe progress output on stderr into NativeCommandError and stops installation.
    $bunInstaller = Join-Path $env:TEMP 'bun-install.ps1'
    try {
        Invoke-RestMethod https://bun.sh/install.ps1 -UseBasicParsing -OutFile $bunInstaller
        $output = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $bunInstaller 2>&1
        $output | Out-String | Add-Content -Path $LogFile
    } catch {
        $_ | Out-String | Add-Content -Path $LogFile
    }
    Refresh-Path
    if ((Has-Command 'bun') -or (Test-Path $bunPath)) {
        Write-Host "  OK: bun installation completed."
    } else {
        Write-Host "  WARN: bun installation failed. Install it manually from https://bun.sh"
        $Failed += 'bun'
    }
}

# 5. uv
Write-Host "[uv] Checking"
$uvPath = Join-Path $env:USERPROFILE '.local\bin\uv.exe'
if ((Has-Command 'uv') -or (Test-Path $uvPath)) {
    Write-Host "  OK: uv is already installed."
} else {
    Write-Host "  Installing uv..."
    # Run a separate child PowerShell process to prevent NativeCommandError, as with bun.
    $uvInstaller = Join-Path $env:TEMP 'uv-install.ps1'
    try {
        Invoke-RestMethod https://astral.sh/uv/install.ps1 -UseBasicParsing -OutFile $uvInstaller
        $output = & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $uvInstaller 2>&1
        $output | Out-String | Add-Content -Path $LogFile
    } catch {
        $_ | Out-String | Add-Content -Path $LogFile
    }
    Refresh-Path
    if ((Has-Command 'uv') -or (Test-Path $uvPath)) {
        Write-Host "  OK: uv installation completed."
    } else {
        Write-Host "  WARN: uv installation failed. Install it manually from https://docs.astral.sh/uv"
        $Failed += 'uv'
    }
}

# 6. Git config
Write-Host "[Git config] Checking"
$gitExe = $null
if (Has-Command 'git') {
    $gitExe = 'git'
} else {
    $gitCandidates = @(
        'C:\Program Files\Git\cmd\git.exe',
        'C:\Program Files (x86)\Git\cmd\git.exe',
        (Join-Path $env:LOCALAPPDATA 'Programs\Git\cmd\git.exe')
    )
    foreach ($c in $gitCandidates) {
        if (Test-Path $c) { $gitExe = $c; break }
    }
}

if ($gitExe) {
    $existingName = & $gitExe config --global user.name 2>$null
    $existingEmail = & $gitExe config --global user.email 2>$null
    if ($existingName -and $existingEmail) {
        Write-Host "  OK: Git config is already set ($existingName)."
    } else {
        & $gitExe config --global user.name 'Claude Code' 2>&1 | Out-Null
        & $gitExe config --global user.email 'noreply@anthropic.com' 2>&1 | Out-Null
        Write-Host "  OK: Git config completed (Claude Code)."
    }
} else {
    Write-Host "  WARN: Skipping Git config because Git is not available."
}

# 7. GitHub CLI (gh)
Write-Host "[GitHub CLI] Checking"
function Test-GitHubCliInstalled {
    if (Has-Command 'gh') { return $true }
    $candidates = @(
        (Join-Path $env:ProgramFiles 'GitHub CLI\gh.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\GitHub CLI\gh.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\gh.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) {
            $dir = Split-Path $c -Parent
            if ($env:Path -notlike "*$dir*") { $env:Path = "$dir;$env:Path" }
            return $true
        }
    }
    return $false
}

if (Test-GitHubCliInstalled) {
    Write-Host "  OK: GitHub CLI is already installed."
} else {
    if (Has-Command 'winget') {
        Write-Host "  Installing GitHub CLI... (up to 2 minutes)"
        "[winget] GitHub.cli install start" | Add-Content -Path $LogFile -Encoding utf8
        $ghExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','GitHub.cli','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity') -TimeoutSec 120
        "[winget] GitHub.cli exit=$ghExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        if ($ghExit -eq -1) { Write-Host "  GitHub CLI installation timed out - continuing to the next step." }
    } else {
        Write-Host "  WARN: Skipping GitHub CLI installation because winget is not available."
    }
    if (Test-GitHubCliInstalled) {
        Write-Host "  OK: GitHub CLI installation completed."
    } else {
        Write-Host "  WARN: GitHub CLI installation failed. Install it manually from https://cli.github.com"
        $Failed += 'GitHub CLI'
    }
}

# 8. GitLab CLI (glab)
Write-Host "[GitLab CLI] Checking"
function Test-GitLabCliInstalled {
    if (Has-Command 'glab') { return $true }
    $candidates = @(
        (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Links\glab.exe'),
        (Join-Path $env:ProgramFiles 'GitLab CLI\glab.exe'),
        (Join-Path $env:LOCALAPPDATA 'Programs\GitLab CLI\glab.exe')
    )
    foreach ($c in $candidates) {
        if (Test-Path $c) {
            $dir = Split-Path $c -Parent
            if ($env:Path -notlike "*$dir*") { $env:Path = "$dir;$env:Path" }
            return $true
        }
    }
    $packageRoot = Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages'
    if (Test-Path $packageRoot) {
        try {
            $found = Get-ChildItem -Path $packageRoot -Filter 'glab.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($found) {
                $dir = Split-Path $found.FullName -Parent
                if ($env:Path -notlike "*$dir*") { $env:Path = "$dir;$env:Path" }
                return $true
            }
        } catch {}
    }
    return $false
}

if (Test-GitLabCliInstalled) {
    Write-Host "  OK: GitLab CLI is already installed."
} else {
    if (Has-Command 'winget') {
        Write-Host "  Installing GitLab CLI... (up to 2 minutes)"
        "[winget] glab.glab install start" | Add-Content -Path $LogFile -Encoding utf8
        $glabExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','glab.glab','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity') -TimeoutSec 120
        "[winget] glab.glab exit=$glabExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        if ($glabExit -eq -1) { Write-Host "  GitLab CLI installation timed out - continuing to the next step." }
    } else {
        Write-Host "  WARN: Skipping GitLab CLI installation because winget is not available."
    }
    if (Test-GitLabCliInstalled) {
        Write-Host "  OK: GitLab CLI installation completed."
    } else {
        Write-Host "  WARN: GitLab CLI installation failed. Install it manually from https://docs.gitlab.com/cli/"
        $Failed += 'GitLab CLI'
    }
}

# 9. VS Code
Write-Host "[VS Code] Checking"
$vscodePaths = @(
    (Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code\bin\code.cmd'),
    (Join-Path $env:ProgramFiles 'Microsoft VS Code\bin\code.cmd')
)
$vscodeCmd = $null
if (Has-Command 'code') { $vscodeCmd = 'code' }
if (-not $vscodeCmd) {
    foreach ($p in $vscodePaths) {
        if (Test-Path $p) { $vscodeCmd = $p; break }
    }
}

if ($vscodeCmd) {
    Write-Host "  OK: VS Code is already installed."
} else {
    Write-Host "  Installing VS Code... (up to 3 minutes)"
    "[winget] Microsoft.VisualStudioCode install start" | Add-Content -Path $LogFile -Encoding utf8
    $vscExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','Microsoft.VisualStudioCode','--scope','user','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity') -TimeoutSec 180
    "[winget] Microsoft.VisualStudioCode exit=$vscExit" | Add-Content -Path $LogFile -Encoding utf8
    $wingetOk = ($vscExit -eq 0)

    if (-not $wingetOk) {
        Write-Host "  winget failed or timed out. Downloading directly..."
        $installer = Join-Path $env:TEMP 'VSCodeSetup.exe'
        try {
            Invoke-WebRequest -UseBasicParsing -Uri 'https://update.code.visualstudio.com/latest/win32-x64-user/stable' -OutFile $installer -TimeoutSec 180
            $instExit = Invoke-WithTimeout -FilePath $installer -Arguments @('/VERYSILENT','/NORESTART','/MERGETASKS=!runcode,addcontextmenufiles,addcontextmenufolders,addtopath') -TimeoutSec 240
            Remove-Item $installer -Force -ErrorAction SilentlyContinue
            if ($instExit -ne 0) { throw "installer exit $instExit" }
        } catch {
            Write-Host "  FAIL: VS Code installation failed - continuing to the next step."
            $Failed += 'VS Code'
        }
    }
    Refresh-Path
    foreach ($p in $vscodePaths) {
        if (Test-Path $p) { $vscodeCmd = $p; break }
    }
    if (-not $vscodeCmd -and (Has-Command 'code')) { $vscodeCmd = 'code' }
    if ($vscodeCmd) { Write-Host "  OK: VS Code installation completed." }
}

# 10. Claude Desktop
Write-Host "[Claude Desktop] Checking"
$claudeDesktopPaths = @(
    (Join-Path $env:LOCALAPPDATA 'AnthropicClaude\claude.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\claude-desktop\Claude.exe'),
    (Join-Path $env:ProgramFiles 'Claude\Claude.exe')
)
function Test-ClaudeDesktop {
    foreach ($p in $claudeDesktopPaths) {
        if (Test-Path $p) { return $true }
    }
    # MSIX installations from the Microsoft Store or winget use C:\Program Files\WindowsApps\Claude_* instead of the standard paths.
    # Check these installations with Get-AppxPackage.
    try {
        if (Get-AppxPackage -Name 'Claude' -ErrorAction SilentlyContinue) { return $true }
        if (Get-AppxPackage -Name 'AnthropicClaude' -ErrorAction SilentlyContinue) { return $true }
    } catch {}
    return $false
}
if (Test-ClaudeDesktop) {
    Write-Host "  OK: Claude Desktop is already installed."
} else {
    Write-Host "  Installing Claude Desktop... (up to 3 minutes)"
    "[winget] Anthropic.Claude install start" | Add-Content -Path $LogFile -Encoding utf8
    $cdExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','Anthropic.Claude','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity','--scope','user') -TimeoutSec 180
    "[winget] Anthropic.Claude exit=$cdExit" | Add-Content -Path $LogFile -Encoding utf8
    # Exit codes can be unreliable. Use Test-ClaudeDesktop to check the installation on disk.
    # claude.exe can appear several seconds after winget exits successfully. A single check can falsely report failure (2026-05-07 regression).
    # Retry up to 6 times at 5-second intervals, with a maximum wait of 30 seconds for disk updates.
    $cdInstalled = $false
    foreach ($i in 1..6) {
        if (Test-ClaudeDesktop) { $cdInstalled = $true; break }
        Start-Sleep -Seconds 5
    }
    if ($cdInstalled) {
        Write-Host "  OK: Claude Desktop installation completed."
    } else {
        if ($cdExit -eq -1) { Write-Host "  WARN: Claude Desktop installation timed out. Install it manually from https://claude.ai/download" }
        else { Write-Host "  WARN: Claude Desktop installation failed. Install it manually from https://claude.ai/download" }
        $Failed += 'Claude Desktop'
    }
}

# 11. Claude Code CLI
Write-Host "[Claude Code CLI] Checking"
if (Has-Command 'claude') {
    Write-Host "  OK: Claude Code is already installed."
} else {
    Write-Host "  Installing Claude Code... (up to 3 minutes)"
    $claudeWingetExit = $null
    if (Has-Command 'winget') {
        "[winget] Anthropic.ClaudeCode install start" | Add-Content -Path $LogFile -Encoding utf8
        $claudeWingetExit = Invoke-WithTimeout -FilePath 'winget' -Arguments @('install','Anthropic.ClaudeCode','--accept-source-agreements','--accept-package-agreements','--silent','--disable-interactivity') -TimeoutSec 180
        "[winget] Anthropic.ClaudeCode exit=$claudeWingetExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        if ($claudeWingetExit -eq -1) { Write-Host "  Claude Code installation with winget timed out - trying the npm fallback." }
    } else {
        Write-Host "  winget is not available - trying the npm fallback."
    }

    if (-not (Has-Command 'claude')) {
        # After a new Node installation, Defender real-time scans or similar activity can crash npm child processes with 0xC0000409 (STACK_BUFFER_OVERRUN).
        # Retry once (2026-05-08 regression).
        $npmExit = $null
        foreach ($attempt in 1..2) {
            "[npm] @anthropic-ai/claude-code install attempt=$attempt" | Add-Content -Path $LogFile -Encoding utf8
            $npmExit = Invoke-WithTimeout -FilePath 'npm' -Arguments @('install','-g','@anthropic-ai/claude-code') -TimeoutSec 180
            "[npm] attempt=$attempt exit=$npmExit" | Add-Content -Path $LogFile -Encoding utf8
            Refresh-Path
            # Add the global npm path directly in case Refresh-Path misses it.
            $npmPrefix = & npm prefix -g 2>$null
            if ($npmPrefix) {
                if ($env:Path -notlike "*$npmPrefix*") { $env:Path = "$npmPrefix;$env:Path" }
            }
            if (Has-Command 'claude') { break }
            if ($attempt -lt 2) { Start-Sleep -Seconds 3 }
        }
        if ($npmExit -eq -1) { Write-Host "  Claude Code installation with npm timed out - continuing to the next step." }
    }

    if (Has-Command 'claude') {
        Write-Host "  OK: Claude Code installation completed."
    } else {
        Write-Host "  WARN: Claude Code CLI installation failed."
        $Failed += 'Claude Code CLI'
    }
}

# 12. Vercel CLI
Write-Host "[Vercel CLI] Checking"
if (Has-Command 'vercel') {
    Write-Host "  OK: Vercel CLI is already installed."
} else {
    Write-Host "  Installing Vercel CLI... (up to 3 minutes)"
    # After a new Node installation, Defender real-time scans or similar activity can crash npm child processes with 0xC0000409 (STACK_BUFFER_OVERRUN).
    # Retry once (2026-05-08 regression).
    $vercelExit = $null
    foreach ($attempt in 1..2) {
        "[npm] vercel install attempt=$attempt" | Add-Content -Path $LogFile -Encoding utf8
        $vercelExit = Invoke-WithTimeout -FilePath 'npm' -Arguments @('install','-g','vercel') -TimeoutSec 180
        "[npm] vercel attempt=$attempt exit=$vercelExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        $npmPrefix = & npm prefix -g 2>$null
        if ($npmPrefix) {
            if ($env:Path -notlike "*$npmPrefix*") { $env:Path = "$npmPrefix;$env:Path" }
        }
        if (Has-Command 'vercel') { break }
        if ($attempt -lt 2) { Start-Sleep -Seconds 3 }
    }
    if ($vercelExit -eq -1) { Write-Host "  Vercel CLI installation timed out - continuing to the next step." }
    if (Has-Command 'vercel') {
        Write-Host "  OK: Vercel CLI installation completed."
    } else {
        Write-Host "  WARN: Vercel CLI installation failed."
        $Failed += 'Vercel CLI'
    }
}

# 13. Codex CLI
Write-Host "[Codex CLI] Checking"
if (Has-Command 'codex') {
    Write-Host "  OK: Codex CLI is already installed."
} else {
    Write-Host "  Installing Codex CLI... (up to 3 minutes)"
    # After a new Node installation, Defender real-time scans or similar activity can crash npm child processes with 0xC0000409 (STACK_BUFFER_OVERRUN).
    # Retry once (2026-05-08 regression).
    $codexExit = $null
    foreach ($attempt in 1..2) {
        "[npm] @openai/codex install attempt=$attempt" | Add-Content -Path $LogFile -Encoding utf8
        $codexExit = Invoke-WithTimeout -FilePath 'npm' -Arguments @('install','-g','@openai/codex') -TimeoutSec 180
        "[npm] codex attempt=$attempt exit=$codexExit" | Add-Content -Path $LogFile -Encoding utf8
        Refresh-Path
        $npmPrefix = & npm prefix -g 2>$null
        if ($npmPrefix) {
            if ($env:Path -notlike "*$npmPrefix*") { $env:Path = "$npmPrefix;$env:Path" }
        }
        if (Has-Command 'codex') { break }
        if ($attempt -lt 2) { Start-Sleep -Seconds 3 }
    }
    if ($codexExit -eq -1) { Write-Host "  Codex CLI installation timed out - continuing to the next step." }
    if (Has-Command 'codex') {
        Write-Host "  OK: Codex CLI installation completed."
    } else {
        Write-Host "  WARN: Codex CLI installation failed."
        $Failed += 'Codex CLI'
    }
}

# 14. Claude Code extension
Write-Host "[Claude Code extension] Checking"
if (-not $vscodeCmd) {
    Write-Host "  WARN: Skipping extension installation because VS Code was not found."
} else {
    $exts = & $vscodeCmd --list-extensions 2>$null
    if ($exts -match '(?i)anthropic\.claude-code') {
        Write-Host "  OK: Claude Code extension is already installed."
    } else {
        Write-Host "  Installing the extension... (up to 2 minutes)"
        "[code] --install-extension anthropic.claude-code start" | Add-Content -Path $LogFile -Encoding utf8
        $extExit = Invoke-WithTimeout -FilePath $vscodeCmd -Arguments @('--install-extension','anthropic.claude-code','--force') -TimeoutSec 120
        if ($extExit -eq 0) {
            Write-Host "  OK: Claude Code extension installation completed."
        } else {
            if ($extExit -eq -1) { Write-Host "  FAIL: Claude Code extension installation timed out - continuing to the next step." }
            else { Write-Host "  FAIL: Claude Code extension installation failed." }
            $Failed += 'Claude Code extension'
        }
    }
}

# 15. VS Code settings
Write-Host "[VS Code settings]"
$vsSettingsDir = Join-Path $env:APPDATA 'Code\User'
$vsSettingsPath = Join-Path $vsSettingsDir 'settings.json'
if (-not (Test-Path $vsSettingsDir)) { New-Item -ItemType Directory -Path $vsSettingsDir -Force | Out-Null }
try {
    $settings = Read-JsonSettings -Path $vsSettingsPath
    if ($null -eq $settings) { $settings = [PSCustomObject]@{} }
    $settings | Add-Member -NotePropertyName 'claudeCode.disableLoginPrompt' -NotePropertyValue $true -Force
    Write-JsonFile -Path $vsSettingsPath -Object $settings
    Write-Host "  OK: VS Code settings completed."
} catch {
    Write-Host "  WARN: VS Code settings failed."
}

Write-Host ""
if ($Failed.Count -eq 0) {
    Write-Host "All setup steps completed!"
} else {
    Write-Host ("Some items encountered problems: {0}" -f ($Failed -join ', '))
    Write-Host "Log: $LogFile"
    Write-Host "Contact your instructor."
}
Write-Host ""
