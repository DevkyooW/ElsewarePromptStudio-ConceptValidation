param(
    [string]$RouterEndpoint = "http://127.0.0.1:20128/v1"
)

$ErrorActionPreference = "Continue"
$Root = Resolve-Path "$PSScriptRoot\.."
Set-Location $Root

function Write-Check($Name, $Ok, $Detail = "") {
    $status = if ($Ok) { "OK" } else { "MISSING" }
    $color = if ($Ok) { "Green" } else { "Yellow" }
    Write-Host ("[{0}] {1} {2}" -f $status, $Name, $Detail) -ForegroundColor $color
}

$python = Join-Path $Root ".venv\Scripts\python.exe"
Write-Check "Python virtualenv" (Test-Path $python) ".venv"

if (Test-Path $python) {
    & $python -m pip check | Out-Host
    $imports = "fastapi,sqlalchemy,asyncpg,redis,anthropic,openai,httpx,jose,passlib,yaml,slowapi"
    & $python -c "import $imports; print('core python imports ok')" | Out-Host

    & $python -c "import claude_agent_sdk; print('claude-agent-sdk import ok')" 2>$null
    Write-Check "claude-agent-sdk" ($LASTEXITCODE -eq 0) "required only when AGENT_SDK_ENABLED=true"
}

$npm = Get-Command npm.cmd -ErrorAction SilentlyContinue
Write-Check "npm" ($null -ne $npm) $(if ($npm) { $npm.Source } else { "" })
if ($npm) {
    Push-Location "frontend"
    npm.cmd ls --depth=0 | Out-Host
    Pop-Location
}

$docker = Get-Command docker -ErrorAction SilentlyContinue
Write-Check "Docker CLI" ($null -ne $docker) "needed for PostgreSQL/Redis/9router compose stack"
if ($docker) {
    docker --version | Out-Host
    docker compose version | Out-Host
}

try {
    $resp = Invoke-WebRequest -Uri "$RouterEndpoint/models" -UseBasicParsing -TimeoutSec 5
    Write-Check "9router endpoint" ($resp.StatusCode -eq 200) $RouterEndpoint
} catch {
    Write-Check "9router endpoint" $false "$RouterEndpoint is not reachable"
}
