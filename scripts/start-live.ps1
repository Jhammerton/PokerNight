# Launch from a configured Windows checkout. Default to this computer only.
param(
    [string]$ListenAddress = "127.0.0.1",
    [ValidateRange(1024,65535)][int]$Port = 8000
)
$ErrorActionPreference = "Stop"
Push-Location (Split-Path -Parent $PSScriptRoot)
try {
    if (!(Test-Path -LiteralPath ".venv/Scripts/python.exe") -or
        !(Test-Path -LiteralPath "web/dist/index.html")) {
        throw "Install the Python live extra and build the client first. See docs/live.md."
    }
    if (!$env:POKERNIGHT_DATABASE_URL -and (Test-Path -LiteralPath "data/local/database.url")) {
        $env:POKERNIGHT_DATABASE_URL = (Get-Content -LiteralPath "data/local/database.url" -Raw).Trim()
        $control = ".venv/pg/node_modules/@embedded-postgres/windows-x64/native/bin/pg_ctl.exe"
        if ((Test-Path -LiteralPath $control) -and (Test-Path -LiteralPath "pgdata/PG_VERSION")) {
            & $control -D "$PWD/pgdata" status | Out-Null
            if ($LASTEXITCODE -eq 3) {
                & $control -D "$PWD/pgdata" -l "$PWD/pgdata/server.log" -o "-h 127.0.0.1 -p 55481" -w start
                if ($LASTEXITCODE) { throw "Could not start the local PostgreSQL instance" }
            }
        }
    }
    if (!$env:POKERNIGHT_DATABASE_URL) {
        throw "Set POKERNIGHT_DATABASE_URL to a PostgreSQL database. See docs/live.md."
    }
    & .\.venv\Scripts\python.exe -m uvicorn pokernight.api.main:app --host $ListenAddress --port $Port --no-access-log
} finally {
    Pop-Location
}
