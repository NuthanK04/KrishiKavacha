<#
.SYNOPSIS
  One-time local setup for KrishiKavach on Windows (PowerShell 5.1 or 7+).

.DESCRIPTION
  1. Checks Python, Node.js, Git and PostgreSQL.
  2. Creates backend\.venv and installs backend dependencies.
  3. Creates backend\.env from .env.example with a random JWT secret (if missing).
  4. Creates the krishikavach and krishikavach_test databases (asks for the postgres password).
  5. Runs migrations and seeds reference data.
  6. Installs frontend dependencies.

  Run from the project root:
    Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
    .\scripts\setup.ps1
#>
[CmdletBinding()]
param(
    [string]$PgUser = "postgres",
    [string]$PgHost = "localhost",
    [int]$PgPort = 5432,
    [switch]$WithDemoData
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"

function Step($text) { Write-Host "`n==> $text" -ForegroundColor Cyan }
function Need($cmd, $hint) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "Missing: $cmd. $hint" -ForegroundColor Red
        exit 1
    }
}

Step "Checking tools"
Need "py" "Install Python 3.12+ from https://www.python.org/downloads/ (tick 'Add python.exe to PATH')."
Need "node" "Install Node.js 22 LTS from https://nodejs.org/."
Need "git" "Install Git from https://git-scm.com/download/win."
Need "psql" "Install PostgreSQL 16+ from https://www.postgresql.org/download/windows/ and add its bin folder (e.g. C:\Program Files\PostgreSQL\17\bin) to PATH."
py -3 --version; node --version; git --version; psql --version

Step "Python virtual environment and backend dependencies"
Push-Location $Backend
if (-not (Test-Path ".venv")) { py -3 -m venv .venv }
$Py = Join-Path $Backend ".venv\Scripts\python.exe"
& $Py -m pip install --upgrade pip --quiet
& $Py -m pip install -r requirements-dev.txt --quiet
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

Step "backend\.env"
$PgPasswordSecure = Read-Host "PostgreSQL password for user '$PgUser'" -AsSecureString
$PgPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto(
    [Runtime.InteropServices.Marshal]::SecureStringToBSTR($PgPasswordSecure))
$EncodedPassword = [Uri]::EscapeDataString($PgPassword)
if (-not (Test-Path ".env")) {
    $secret = & $Py -c "import secrets; print(secrets.token_urlsafe(48))"
    $content = Get-Content ".env.example" -Raw
    $content = $content -replace "JWT_SECRET_KEY=REPLACE_WITH_SECURE_RANDOM_SECRET", "JWT_SECRET_KEY=$secret"
    $content = $content -replace "DATABASE_URL=.*", "DATABASE_URL=postgresql+psycopg://${PgUser}:${EncodedPassword}@${PgHost}:${PgPort}/krishikavach"
    # Write UTF-8 without BOM (PowerShell 5.1's -Encoding UTF8 adds a BOM).
    [IO.File]::WriteAllText((Join-Path $Backend ".env"), $content, (New-Object Text.UTF8Encoding $false))
    Write-Host "Created backend\.env (set ADMIN_EMAIL / ADMIN_PASSWORD / DATA_GOV_API_KEY in it later)."
} else {
    Write-Host "backend\.env already exists; leaving it unchanged."
}

Step "Databases"
$env:PGPASSWORD = $PgPassword
foreach ($db in @("krishikavach", "krishikavach_test")) {
    $exists = psql -h $PgHost -p $PgPort -U $PgUser -tAc "SELECT 1 FROM pg_database WHERE datname='$db'"
    if ($exists -ne "1") {
        psql -h $PgHost -p $PgPort -U $PgUser -c "CREATE DATABASE $db" | Out-Null
        Write-Host "Created database $db"
    } else { Write-Host "Database $db already exists" }
}
Remove-Item Env:\PGPASSWORD
$env:TEST_DATABASE_URL = "postgresql+psycopg://${PgUser}:${EncodedPassword}@${PgHost}:${PgPort}/krishikavach_test"
[Environment]::SetEnvironmentVariable("TEST_DATABASE_URL", $env:TEST_DATABASE_URL, "User")
Write-Host "Saved TEST_DATABASE_URL for your user (used by pytest)."

Step "Migrations and reference data"
& (Join-Path $Backend ".venv\Scripts\alembic.exe") upgrade head
& $Py -m app.cli seed
if ($WithDemoData) { & $Py -m app.cli demo load }
Pop-Location

Step "Frontend dependencies"
Push-Location $Frontend
npm install
Pop-Location

Write-Host "`nSetup complete." -ForegroundColor Green
Write-Host "Start everything with:  .\scripts\dev.ps1"
