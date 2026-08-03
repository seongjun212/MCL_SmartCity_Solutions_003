param(
  [ValidateRange(300, 600)][int]$DurationSeconds = 300
)

$ErrorActionPreference = 'Stop'

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker Desktop CLI is required.' }
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw 'Python Launcher with Python 3.11 is required.' }
& py -3.11 --version

node scripts/validate-schemas.mjs
node scripts/validate-profile-fixtures.mjs

Push-Location backend
try {
  if (-not (Test-Path '.venv\Scripts\python.exe')) { & py -3.11 -m venv .venv }
  & .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  & .\.venv\Scripts\python.exe -m pytest tests -q
} finally { Pop-Location }

npm.cmd run test
npm.cmd run build

Write-Host "Runtime smoke is intentionally bounded to $DurationSeconds seconds."
Write-Host 'Start Compose, Backend, and Frontend in separate terminals, then run the A-B-C requests in docs/SCENARIOS.md.'
Write-Host 'Record observed_at-to-rendered_at P95 and <=2 second ratio from the dashboard before declaring runtime acceptance.'
