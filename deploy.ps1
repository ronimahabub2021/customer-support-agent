# deploy.ps1 - one command: check -> commit -> push to GitHub (Render then auto-deploys)
# Usage (PowerShell, in the project folder):
#   .\deploy.ps1 "what you changed"
#   .\deploy.ps1 "what you changed" -Test     # also runs the quick auth tests first
param(
    [string]$Message = "Update",
    [switch]$Test
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$gh   = "C:\Program Files\GitHub CLI\gh.exe"
$repo = "https://github.com/ronimahabub2021/customer-support-agent.git"
$py   = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

function Stop-Deploy($text) {
    Write-Host ""
    Write-Host "STOPPED: $text" -ForegroundColor Red
    exit 1
}

# 0. Must be on main
$branch = (git branch --show-current).Trim()
if ($branch -ne "main") { Stop-Deploy "You are on branch '$branch'. Switch to main first." }

# 1. Anything to deploy?
if (-not (git status --porcelain)) {
    Write-Host "Nothing to commit. Nothing to deploy." -ForegroundColor Yellow
    exit 0
}

# 2. Quick sanity check: the backend must at least import
Write-Host "Checking that the backend imports..." -ForegroundColor Cyan
& $py -c "import main" 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) { Stop-Deploy "Backend import failed. Run: .\.venv\Scripts\python.exe -c 'import main' to see the error." }

# 3. Optional quick tests
if ($Test) {
    Write-Host "Running quick auth tests..." -ForegroundColor Cyan
    & $py -m pytest tests/test_auth_api.py tests/test_admin_auth.py -q -x
    if ($LASTEXITCODE -ne 0) { Stop-Deploy "Tests failed. Nothing was pushed." }
}

# 4. Stage everything, then block secrets / data / junk
git add -A
$bad = git diff --cached --name-only | Where-Object {
    $_ -match '(^|/)\.env$' -or $_ -match '\.(db|sqlite|sqlite3|bak|backup)$' -or $_ -match '(^|/)(\.venv|myenv[^/]*|node_modules)/'
}
if ($bad) {
    git reset -q
    Write-Host "These files must never be pushed:" -ForegroundColor Red
    $bad | ForEach-Object { Write-Host "  $_" -ForegroundColor Red }
    Stop-Deploy "Add them to .gitignore, then run again. Nothing was committed."
}

# 5. Commit
git commit -m $Message | Out-Host
if ($LASTEXITCODE -ne 0) { Stop-Deploy "Commit failed." }

# 6. Push using the GitHub CLI login (avoids the VS Code / saved-credential problem)
Write-Host "Pushing to GitHub..." -ForegroundColor Cyan
$t = & $gh auth token
git -c credential.helper= push "https://ronimahabub2021:$t@github.com/ronimahabub2021/customer-support-agent.git" main
$code = $LASTEXITCODE
Remove-Variable t
if ($code -ne 0) { Stop-Deploy "Push failed. Your commit is saved locally; run the script again after fixing the error above." }

git update-ref refs/remotes/origin/main HEAD

Write-Host ""
Write-Host "DONE. Pushed to GitHub. Render will now build and deploy automatically (3-8 min)." -ForegroundColor Green
Write-Host "Watch it: Render dashboard -> shopbd-api / shopbd-frontend -> Events/Logs"
