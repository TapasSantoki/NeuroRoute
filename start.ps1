$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
Push-Location $root

function Assert-FreePort {
    param([int]$Port)
    $listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) {
        return
    }
    $owners = $listeners | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object {
        $process = Get-Process -Id $_ -ErrorAction SilentlyContinue
        if ($process) { "$($process.ProcessName) (PID $_)" } else { "PID $_" }
    }
    throw "Port $Port is already in use by $($owners -join ', '). No process was stopped. Stop the identified service yourself, then rerun .\start.ps1."
}

function Wait-ForService {
    param(
        [System.Diagnostics.Process]$Process,
        [string]$Uri,
        [int]$TimeoutSeconds,
        [string]$ServiceName
    )
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $Process.Refresh()
        if ($Process.HasExited) {
            throw "$ServiceName exited during startup. Check its service window for the error."
        }
        try {
            return Invoke-RestMethod -Uri $Uri -TimeoutSec 5
        } catch {
            Start-Sleep -Seconds 2
        }
    }
    throw "$ServiceName did not become ready within $TimeoutSeconds seconds. Check its service window and setup prerequisites."
}

try {
    if (-not (Test-Path -LiteralPath ".env" -PathType Leaf)) {
        throw "The root .env file is missing. Run .\setup.ps1 to copy the safe template, then set GROQ_API_KEY there if live model generation is needed."
    }

    $python = Join-Path $root ".venv\Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "The project virtual environment is missing. Run .\setup.ps1."
    }
    $dependencies = & $python -c "import fastapi, uvicorn, sklearn, joblib, sentence_transformers, faiss, dotenv, httpx, pypdf; import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Python dependencies are missing or broken. Run .\setup.ps1. $($dependencies | Select-Object -Last 1)"
    }
    if ($dependencies.Trim() -ne "3.12") {
        throw "The project environment must use Python 3.12; detected $($dependencies.Trim()). Recreate .venv with py -3.12 -m venv .venv."
    }

    $node = Get-Command node -ErrorAction SilentlyContinue
    $npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if (-not $node -or -not $npm) {
        throw "Node.js and npm are missing from PATH. Install Node.js 20.9 or later and rerun .\start.ps1."
    }
    $nodeVersion = [version]((& $node.Source --version).Trim() -replace "^v", "")
    if ($nodeVersion -lt [version]"20.9.0") {
        throw "Node.js 20.9 or later is required; detected $nodeVersion. Install a supported Node.js release."
    }
    if (-not (Test-Path -LiteralPath "frontend\node_modules\next\package.json" -PathType Leaf)) {
        throw "Frontend dependencies are missing. Run npm.cmd --prefix frontend ci."
    }

    foreach ($path in @(
        "artifacts\classifier.joblib",
        "artifacts\handbook.npz",
        "benchmarks\scoped-evidence-v6-final\summary.json",
        "benchmarks\scoped-evidence-v6-final\raw.jsonl",
        "benchmarks\scoped-evidence-v6-final\execution-ledger.json"
    )) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Required artifact is missing: $path. Run .\setup.ps1 for generated model/index files or restore the tracked benchmark archive."
        }
    }

    $revision = (& $python -c "from backend.app.retrieval import REVISION; print(REVISION)").Trim()
    if ($LASTEXITCODE -ne 0) {
        throw "Could not read the pinned encoder revision. Run .\setup.ps1."
    }
    $encoderDirectory = Join-Path $root ("artifacts\models\" + $revision)
    foreach ($path in @(
        (Join-Path $encoderDirectory "modules.json"),
        (Join-Path $encoderDirectory "model.safetensors"),
        (Join-Path $encoderDirectory "config.json"),
        (Join-Path $encoderDirectory "tokenizer.json"),
        (Join-Path $encoderDirectory "1_Pooling\config.json")
    )) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "Pinned encoder files are incomplete at $encoderDirectory. Run .\setup.ps1 with internet access."
        }
    }

    Assert-FreePort 8000
    Assert-FreePort 3000

    $pythonArgs = @("-m", "uvicorn", "backend.app.main:app", "--host", "127.0.0.1", "--port", "8000")
    $backend = Start-Process -FilePath $python -ArgumentList $pythonArgs -WorkingDirectory $root -PassThru
    Write-Host "Backend starting in its own window (PID $($backend.Id))."
    $system = Wait-ForService $backend "http://127.0.0.1:8000/system" 120 "Backend"
    if (-not $system.classifier_loaded -or -not $system.index_loaded) {
        throw "Backend started without the frozen classifier and retrieval index. Run .\setup.ps1 and inspect the backend window."
    }
    if ($system.settings.policy_version -ne "scoped-evidence-v6") {
        throw "Backend policy version is not scoped-evidence-v6. Check the checkout and restart."
    }

    $frontendArgs = @("/k", "npm.cmd --prefix frontend run dev -- --hostname 127.0.0.1 --port 3000")
    $frontend = Start-Process -FilePath $env:ComSpec -ArgumentList $frontendArgs -WorkingDirectory $root -PassThru
    Write-Host "Frontend starting in its own window (PID $($frontend.Id))."
    $report = Wait-ForService $frontend "http://127.0.0.1:3000/api/evaluation/latest" 120 "Frontend and benchmark proxy"
    if ($report.run -ne "scoped-evidence-v6-final") {
        throw "The dashboard did not serve the final scoped-evidence-v6 benchmark archive. Check the frontend and backend windows."
    }

    Write-Host "`nNeuroRoute is ready. Startup verified the archived report; it did not run inference or collect a benchmark." -ForegroundColor Green
    Write-Host "Dashboard: http://127.0.0.1:3000/"
    Write-Host "Playground: http://127.0.0.1:3000/playground"
    Write-Host "Benchmarks: http://127.0.0.1:3000/benchmark"
    Write-Host "API docs: http://127.0.0.1:8000/docs"
    Write-Host "For live model generation, configure GROQ_API_KEY in .env; never put credentials in the frontend."
    Write-Host "Stop each service with Ctrl+C in its own window."
} catch {
    Write-Host ("Startup failed: " + $_.Exception.Message) -ForegroundColor Red
    throw
} finally {
    Pop-Location
}
