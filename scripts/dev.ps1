param(
    [Parameter(Position = 0)]
    [ValidateSet("check", "migrate", "makemigrations", "test", "typecheck", "up", "down")]
    [string]$Task = "check"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$PythonCmd = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

switch ($Task) {
    "migrate" {
        Push-Location $BackendDir
        try {
            & $PythonCmd manage.py migrate
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "makemigrations" {
        Push-Location $BackendDir
        try {
            & $PythonCmd manage.py makemigrations
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "test" {
        Push-Location $BackendDir
        try {
            & $PythonCmd -m pytest
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "typecheck" {
        Push-Location $FrontendDir
        try {
            npm run typecheck
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "up" {
        Push-Location $Root
        try {
            docker compose up -d --build
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "down" {
        Push-Location $Root
        try {
            docker compose down
            if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        } finally { Pop-Location }
    }
    "check" {
        & $PSCommandPath -Task test
        & $PSCommandPath -Task typecheck
    }
}
