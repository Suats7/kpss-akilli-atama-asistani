$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Write-Host "=== KPSS Akilli Atama Asistani — Tam Dogrulama Baslatiliyor ===" -ForegroundColor Cyan

Write-Host "[1/4] Backend Alembic & Pytest dogrulanıyor..." -ForegroundColor Yellow
Push-Location (Join-Path $Root "backend")
try {
    & .\.venv\Scripts\python.exe -m alembic current
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & .\.venv\Scripts\python.exe -m pytest -v
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host "[2/4] Frontend TypeScript & Vitest dogrulanıyor..." -ForegroundColor Yellow
Push-Location (Join-Path $Root "frontend")
try {
    & npm.cmd run typecheck
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    & npm.cmd test
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    Write-Host "[3/4] Frontend Vite uretim paketi derleniyor..." -ForegroundColor Yellow
    & npm.cmd run build
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}
finally {
    Pop-Location
}

Write-Host "[4/4] Depo gizlilik kontrolu..." -ForegroundColor Yellow
$GitDir = Join-Path $Root ".git"
if (Test-Path $GitDir) {
    Push-Location $Root
    try {
        $TrackedSensitive = git ls-files | Select-String -Pattern '(^\.env$|^\.env\..*|\.(db|sqlite|sqlite3)$)' | Where-Object { $_ -notmatch '^\.env\.example$' }
        if ($TrackedSensitive) {
            Write-Error "Takip edilen hassas dosya bulundu: $TrackedSensitive"
            exit 1
        }
    }
    finally {
        Pop-Location
    }
}

Write-Host "=== TUM KONTROLLER BASARIYLA TAMAMLANDI ===" -ForegroundColor Green
