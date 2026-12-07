$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Push-Location $root

function Invoke-CheckedStep {
    param([string]$Name, [scriptblock]$Command)
    Write-Host "`n== $Name ==" -ForegroundColor Cyan
    & $Command
    if ($LASTEXITCODE -ne 0) {
        throw "$Name failed with exit code $LASTEXITCODE."
    }
}

function Assert-Hash {
    param([string]$Path, [string]$Expected, [string]$Name)
    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "$Name is missing at $Path."
    }
    $actual = (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $Expected.ToLowerInvariant()) {
        throw "$Name does not match the final scoped-evidence-v6 manifest. It was preserved; inspect the local generated artifact before continuing."
    }
    Write-Host "$Name matches the frozen benchmark manifest."
}

function Assert-ExistingEnvironment {
    param([string]$PythonPath)

    $pythonInfo = & $PythonPath -c "import platform,sys; print(f'{sys.version_info.major}.{sys.version_info.minor}|{platform.architecture()[0]}')"
    if ($LASTEXITCODE -ne 0 -or $pythonInfo.Trim() -ne "3.12|64bit") {
        throw "The existing .venv was not changed, but must use 64-bit Python 3.12. Detected $($pythonInfo.Trim())."
    }

    $required = @{}
    foreach ($file in @("requirements.txt", "requirements-constraints.txt")) {
        foreach ($line in Get-Content -LiteralPath $file) {
            if ($line.Trim() -match "^([A-Za-z0-9_.-]+)==([^#;\s]+)") {
                $name = $Matches[1].ToLowerInvariant().Replace("_", "-")
                $required[$name] = $Matches[2]
            }
        }
    }

    $packageList = & $PythonPath -m pip list --format=json
    if ($LASTEXITCODE -ne 0) {
        throw "Could not inspect the existing .venv. It was preserved; verify it manually or use a clean checkout."
    }
    $installed = @{}
    foreach ($package in ($packageList | ConvertFrom-Json)) {
        $name = $package.name.ToLowerInvariant().Replace("_", "-")
        $installed[$name] = $package.version
    }

    $mismatches = @(
        foreach ($name in $required.Keys) {
            if ($installed[$name] -ne $required[$name]) {
                "$name expected $($required[$name]), found $(if ($installed.ContainsKey($name)) { $installed[$name] } else { 'missing' })"
            }
        }
    )
    if ($mismatches.Count -gt 0) {
        throw "The existing .venv was not changed, but does not match the pinned setup: $($mismatches -join '; '). Use a clean checkout or update this environment deliberately."
    }

    $check = & $PythonPath -m pip check 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "The existing .venv was not changed, but pip check failed: $($check -join ' ')"
    }
    Write-Host "Existing .venv already matches pinned dependencies; Python packages were not changed."
}

try {
    $pythonLauncher = Get-Command py -ErrorAction SilentlyContinue
    if (-not $pythonLauncher) {
        throw "Python Launcher was not found. Install 64-bit Python 3.12 and enable the Windows py launcher."
    }
    $pythonLauncherPath = $pythonLauncher.Source
    $pythonInfo = & $pythonLauncherPath -3.12 -c "import platform,sys; print(f'{sys.version_info.major}.{sys.version_info.minor}|{platform.architecture()[0]}')" 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "Python 3.12 was not found. Install 64-bit Python 3.12, then rerun .\setup.ps1."
    }
    $pythonParts = $pythonInfo.Trim().Split("|")
    if ($pythonParts[0] -ne "3.12" -or $pythonParts[1] -ne "64bit") {
        throw "NeuroRoute requires 64-bit Python 3.12; detected $($pythonInfo.Trim())."
    }

    $node = Get-Command node -ErrorAction SilentlyContinue
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $node -or -not $npm) {
        throw "Node.js and npm were not found. Install Node.js 20.9 or later (Node 24 recommended), then reopen PowerShell."
    }
    $nodeVersion = [version]((& $node.Source --version).Trim() -replace "^v", "")
    if ($nodeVersion -lt [version]"20.9.0") {
        throw "Node.js 20.9 or later is required; detected $nodeVersion."
    }
    $npmVersion = [version]((& $npm.Source --version).Trim())
    if ($npmVersion -lt [version]"9.0.0") {
        throw "npm 9 or later is required for the committed lockfile; detected $npmVersion."
    }
    Write-Host "Prerequisites: Python $($pythonInfo.Trim()), Node $nodeVersion, npm $npmVersion."

    foreach ($path in @("requirements.txt", "requirements-constraints.txt",
                         "frontend\package-lock.json", ".env.example",
                         "data\queries.csv", "artifacts\classifier.joblib",
                         "benchmarks\scoped-evidence-v6-final\manifest.json")) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Required tracked file is missing: $path. Re-clone the repository and retry."
        }
    }

    New-Item -ItemType Directory -Force -Path "artifacts", "artifacts\models" | Out-Null
    if (-not (Test-Path -LiteralPath ".env" -PathType Leaf)) {
        Copy-Item -LiteralPath ".env.example" -Destination ".env"
        Write-Host "Created .env from .env.example; any existing .env is never overwritten."
    } else {
        Write-Host "Preserving existing .env without displaying or changing its contents."
    }

    $venvPython = Join-Path $root ".venv\Scripts\python.exe"
    $managedEnvironment = $false
    $managedMarker = Join-Path $root ".venv\.neuroroute-managed"
    if (-not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
        Write-Host "`n== Create Python virtual environment ==" -ForegroundColor Cyan
        & $pythonLauncherPath -3.12 -m venv ".venv"
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython -PathType Leaf)) {
            throw "Virtual environment creation failed. Confirm Python 3.12 is installed and retry."
        }
        Set-Content -LiteralPath $managedMarker -Value "Created by NeuroRoute setup." -Encoding Ascii
        $managedEnvironment = $true
    } elseif (Test-Path -LiteralPath $managedMarker -PathType Leaf) {
        $managedEnvironment = $true
        Write-Host "Using the setup-managed .venv."
    } else {
        Write-Host "Using the existing project .venv without changing its Python packages."
    }

    if ($managedEnvironment) {
        Invoke-CheckedStep "Install pinned Python dependencies" {
            & $venvPython -m pip install -r requirements.txt -c requirements-constraints.txt
        }
        Assert-ExistingEnvironment $venvPython
    } else {
        Assert-ExistingEnvironment $venvPython
    }
    Invoke-CheckedStep "Install locked frontend dependencies" {
        & $npm.Source --prefix frontend ci
    }

    $manifest = Get-Content -LiteralPath "benchmarks/scoped-evidence-v6-final/manifest.json" -Raw |
        ConvertFrom-Json
    if ($manifest.settings.policy_version -ne "scoped-evidence-v6") {
        throw "The tracked final benchmark manifest is not scoped-evidence-v6."
    }
    Assert-Hash "data\queries.csv" $manifest.hashes."queries.csv" "Frozen question dataset"

    $classifierPath = "artifacts\classifier.joblib"
    Write-Host "Using the tracked frozen classifier; setup never retrains or replaces it."
    Assert-Hash $classifierPath $manifest.hashes."classifier.joblib" "Classifier artifact"

    $revision = (& $venvPython -c "from backend.app.retrieval import REVISION; print(REVISION)").Trim()
    if ($LASTEXITCODE -ne 0 -or -not $revision) {
        throw "Could not read the pinned retrieval model revision. Run .\setup.ps1 after installing dependencies."
    }
    $encoderDirectory = Join-Path $root ("artifacts\models\" + $revision)
    $encoderReady = (Test-Path (Join-Path $encoderDirectory "modules.json")) -and
                    (Test-Path (Join-Path $encoderDirectory "model.safetensors")) -and
                    (Test-Path (Join-Path $encoderDirectory "config.json")) -and
                    (Test-Path (Join-Path $encoderDirectory "tokenizer.json")) -and
                    (Test-Path (Join-Path $encoderDirectory "1_Pooling\config.json"))
    $indexPath = "artifacts\handbook.npz"
    if (-not (Test-Path -LiteralPath $indexPath -PathType Leaf)) {
        if ($encoderReady) {
            Invoke-CheckedStep "Build the frozen handbook index offline" {
                & $venvPython -m scripts.build_index --offline
            }
        } else {
            Invoke-CheckedStep "Download the pinned encoder and build the handbook index" {
                & $venvPython -m scripts.build_index
            }
        }
    } elseif (-not $encoderReady) {
        Invoke-CheckedStep "Download the pinned encoder without replacing the existing index" {
            & $venvPython -c "from backend.app.retrieval import load_encoder; load_encoder(offline=False)"
        }
    } else {
        Write-Host "Preserving the existing handbook index and encoder snapshot."
    }
    Assert-Hash $indexPath $manifest.hashes."handbook.npz" "Handbook retrieval index"

    Write-Host "`nSetup complete. Run .\start.ps1 to launch NeuroRoute." -ForegroundColor Green
    Write-Host "A Groq key is optional for setup, archived benchmark replay and calculator queries. Set GROQ_API_KEY in .env for live model generation."
} catch {
    Write-Host ("Setup failed: " + $_.Exception.Message) -ForegroundColor Red
    throw
} finally {
    Pop-Location
}
