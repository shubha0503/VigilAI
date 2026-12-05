$ErrorActionPreference = "Stop"
$repoRoot = $PSScriptRoot
$venvPath = Join-Path $repoRoot ".venv"
$venvPython = Join-Path $venvPath "Scripts\python.exe"
$lockPath = Join-Path $repoRoot "backend\requirements-lock.txt"
$demoPath = Join-Path $repoRoot "backend\demo_standalone.py"

function Get-NormalizedPackageName([string]$Name) {
    return ($Name.ToLowerInvariant() -replace "[-_.]", "")
}

try {
    Set-Location $repoRoot

    if (-not (Test-Path -LiteralPath $lockPath -PathType Leaf)) {
        throw "Dependency lockfile is missing: $lockPath"
    }
    if (-not (Test-Path -LiteralPath $demoPath -PathType Leaf)) {
        throw "Standalone demo is missing: $demoPath"
    }

    if (Test-Path -LiteralPath $venvPath) {
        if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
            throw "The existing .venv is incomplete. Repair or remove it, then rerun this command."
        }
    }
    else {
        $basePython = $null
        $basePythonArgs = @()
        $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
        if ($null -ne $pyLauncher) {
            & $pyLauncher.Source -3.12 -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $basePython = $pyLauncher.Source
                $basePythonArgs = @("-3.12")
            }
        }

        if ($null -eq $basePython) {
            $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
            if ($null -ne $pythonCommand) {
                & $pythonCommand.Source -c "import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)" 2>$null
                if ($LASTEXITCODE -eq 0) {
                    $basePython = $pythonCommand.Source
                }
            }
        }

        if ($null -eq $basePython) {
            throw "Python 3.12 was not found. Install Python 3.12 and rerun this command."
        }

        $venvArgs = @($basePythonArgs) + @("-m", "venv", $venvPath)
        & $basePython @venvArgs
        if ($LASTEXITCODE -ne 0) {
            throw "Could not create the project virtual environment (exit code $LASTEXITCODE)."
        }
    }

    $pythonVersion = & $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
    if ($LASTEXITCODE -ne 0) {
        throw "Could not run the Python interpreter in .venv."
    }
    if ($pythonVersion.Trim() -ne "3.12") {
        throw "The project .venv uses Python $($pythonVersion.Trim()); Python 3.12 is required."
    }

    $lockedPackages = @{}
    foreach ($line in Get-Content -LiteralPath $lockPath) {
        $entry = $line.Trim()
        if (-not $entry -or $entry.StartsWith("#")) {
            continue
        }
        if ($entry -notmatch "^([A-Za-z0-9_.-]+)==([^\s;]+)$") {
            throw "Lockfile entry is not pinned to an exact version: $entry"
        }
        $lockedPackages[(Get-NormalizedPackageName $Matches[1])] = $Matches[2]
    }
    if ($lockedPackages.Count -eq 0) {
        throw "The dependency lockfile contains no package pins."
    }

    $installedLines = & $venvPython -m pip freeze
    if ($LASTEXITCODE -ne 0) {
        throw "Could not inspect installed Python packages."
    }
    $installedPackages = @{}
    foreach ($line in $installedLines) {
        if ($line -match "^([A-Za-z0-9_.-]+)==([^\s;]+)$") {
            $installedPackages[(Get-NormalizedPackageName $Matches[1])] = $Matches[2]
        }
    }

    $dependenciesNeeded = $false
    foreach ($name in $lockedPackages.Keys) {
        if (-not $installedPackages.ContainsKey($name) -or $installedPackages[$name] -ne $lockedPackages[$name]) {
            $dependenciesNeeded = $true
            break
        }
    }
    if (-not $dependenciesNeeded) {
        & $venvPython -m pip check
        if ($LASTEXITCODE -ne 0) {
            $dependenciesNeeded = $true
        }
    }

    if ($dependenciesNeeded) {
        Write-Host "Installing the pinned VigilAI dependencies..."
        & $venvPython -m pip install --disable-pip-version-check --no-input -r $lockPath
        if ($LASTEXITCODE -ne 0) {
            throw "Dependency installation failed (exit code $LASTEXITCODE)."
        }
        & $venvPython -m pip check
        if ($LASTEXITCODE -ne 0) {
            throw "Installed dependencies do not satisfy their requirements."
        }
    }
    else {
        Write-Host "Pinned dependencies are already installed."
    }

    & $venvPython $demoPath
    $demoExitCode = $LASTEXITCODE
    if ($demoExitCode -ne 0) {
        throw "The standalone demo failed (exit code $demoExitCode)."
    }
}
catch {
    [Console]::Error.WriteLine("VigilAI standalone demo setup failed: $($_.Exception.Message)")
    exit 1
}
