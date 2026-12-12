# Multivers pe Windows: instalează ce lipsește și pornește Redis și API-ul.
# Fișierele stau pe disc, în data\obiecte (MULTIVERS_STORAGE=local), fără alt server.
# Se poate rula de oricâte ori: ce e deja instalat sau pornit e sărit.
# Pornire: dublu-click pe scripts\windows\porneste.cmd

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Root = $PSScriptRoot
while ($Root -and -not (Test-Path (Join-Path $Root "AGENTS.md"))) { $Root = Split-Path $Root -Parent }
if (-not $Root) { throw "Nu găsesc rădăcina repo-ului Multivers (folderul cu AGENTS.md)." }
$Tools = Join-Path $Root ".tools"
$Data = Join-Path $Root "data"
Set-Location $Root
# jurnalul: dacă o fereastră veche îl ține deschis, scriem în altul
try { Start-Transcript -Path (Join-Path $PSScriptRoot "porneste.log") -Force | Out-Null }
catch { Start-Transcript -Path (Join-Path $PSScriptRoot ("porneste-{0:HHmmss}.log" -f (Get-Date))) -Force | Out-Null }

function Pas($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "    $text" -ForegroundColor Green }
function Atentie($text) { Write-Host "    $text" -ForegroundColor Yellow }
# rulează o comandă externă fără ca mesajele ei pe stderr (git, pytest) să oprească scriptul
function Extern([scriptblock]$comanda) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { $linii = & $comanda 2>&1 | ForEach-Object { "$_" } } finally { $ErrorActionPreference = $eap }
    return @{ Cod = $LASTEXITCODE; Linii = @($linii) }
}
function PortOcupat($port) {
    $c = New-Object Net.Sockets.TcpClient
    try { $c.Connect("127.0.0.1", $port); return $true } catch { return $false } finally { $c.Dispose() }
}

New-Item -ItemType Directory -Force -Path $Tools, $Data, (Join-Path $Data "obiecte"), (Join-Path $Data "keys") | Out-Null

# ----------------------------------------------------------------- 1. codul la zi
Pas "Iau ultima versiune din GitHub"
$pull = Extern { git pull --ff-only }
$pull.Linii | ForEach-Object { "    $_" }
if ($pull.Cod -eq 0) { Ok "Cod la zi." } else { Atentie "git pull n-a mers. Continui cu ce e local." }

# ----------------------------------------------------------------- 2. .env
Pas "Completez .env (cheia Claude rămâne cum ai pus-o)"
$envPath = Join-Path $Root ".env"
if (-not (Test-Path $envPath)) { Copy-Item (Join-Path $Root ".env.example") $envPath }
$valori = [ordered]@{
    "DATABASE_URL"              = "sqlite:///./data/multivers.db"
    "REDIS_URL"                 = "redis://localhost:6379/0"
    "MULTIVERS_STORAGE"         = "local"
    "MULTIVERS_STORAGE_DIR"     = "data/obiecte"
    "MINIO_BUCKET"              = "multivers"
    "MULTIVERS_MASTER_KEY_PATH" = "./data/keys/multivers_master_key"
    "NEXT_PUBLIC_API_URL"       = "http://localhost:8000"
}
$linii = [IO.File]::ReadAllLines($envPath)
$vazute = @{}
for ($i = 0; $i -lt $linii.Length; $i++) {
    $cheie = ($linii[$i] -split "=", 2)[0].Trim()
    if ($valori.Contains($cheie) -and -not $linii[$i].TrimStart().StartsWith("#")) {
        $linii[$i] = "$cheie=$($valori[$cheie])"; $vazute[$cheie] = $true
    }
}
$extra = foreach ($k in $valori.Keys) { if (-not $vazute[$k]) { "$k=$($valori[$k])" } }
[IO.File]::WriteAllLines($envPath, [string[]](@($linii) + @($extra)), (New-Object Text.UTF8Encoding $false))
$cheieClaude = (Select-String -Path $envPath -Pattern "^ANTHROPIC_API_KEY=sk-ant-" -Quiet)
if ($cheieClaude) { Ok "Cheia Claude e în .env." } else { Atentie "Nu găsesc cheia Claude în .env (ANTHROPIC_API_KEY=sk-ant-...). Hook-urile vor folosi textele de rezervă." }

# ----------------------------------------------------------------- 3. Redis
Pas "Redis (coada și progresul live)"
$redisDir = Join-Path $Tools "redis"
$redisExe = Join-Path $redisDir "redis-server.exe"
if (PortOcupat 6379) {
    Ok "Redis rulează deja pe portul 6379."
} else {
    if (-not (Test-Path $redisExe)) {
        Ok "Descarc Redis pentru Windows..."
        $zip = Join-Path $Tools "redis.zip"
        Invoke-WebRequest "https://github.com/tporadowski/redis/releases/download/v5.0.14.1/Redis-x64-5.0.14.1.zip" -OutFile $zip
        Expand-Archive $zip -DestinationPath $redisDir -Force
        Remove-Item $zip
    }
    Start-Process -FilePath $redisExe -ArgumentList "--port 6379 --bind 127.0.0.1 --save """"" -WorkingDirectory $redisDir -WindowStyle Minimized
    Start-Sleep -Seconds 2
    if (PortOcupat 6379) { Ok "Redis pornit." } else { throw "Redis nu a pornit. Uită-te în fereastra lui minimizată." }
}

# ----------------------------------------------------------------- 4. Stocarea
Pas "Stocarea fișierelor"
Ok ("Pe disc, în {0}" -f (Join-Path $Data "obiecte"))

# ----------------------------------------------------------------- 5. Python și pachetele
Pas "Python 3.12 și pachetele API-ului"
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Ok "Instalez uv (managerul de pachete Python)..."
    Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression
    $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
}
$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { uv venv -p 3.12 (Join-Path $Root ".venv") }
uv pip install --python $py -q -e packages/contracts -e "apps/api[dev]"
Ok "Pachetele sunt instalate."

Pas "Rulez testele"
Push-Location (Join-Path $Root "apps\api")
$teste = Extern { & $py -m pytest -q }
$teste.Linii | Select-Object -Last 2 | ForEach-Object { "    $_" }
Pop-Location

# ----------------------------------------------------------------- 6. API-ul
Pas "Pornesc API-ul pe http://localhost:8000"
if (PortOcupat 8000) {
    Ok "Ceva rulează deja pe portul 8000 (probabil API-ul)."
} else {
    $cmd = "Set-Location '$Root\apps\api'; `$host.UI.RawUI.WindowTitle = 'Multivers API'; & '$py' -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
}
$health = $null
for ($i = 0; $i -lt 40 -and -not $health; $i++) {
    Start-Sleep -Seconds 1
    try { $health = Invoke-RestMethod http://localhost:8000/health -TimeoutSec 2 } catch { }
}
if ($health) {
    Ok ("Redis: {0} · Claude: {1} · semnături ML-DSA: {2}" -f $health.redis, $health.claude, $health.semnaturi_ml_dsa)
    $piese = Invoke-RestMethod http://localhost:8000/tracks
    Ok ("Piese în catalog: {0}" -f $piese.Count)
    Start-Process "http://localhost:8000/docs"
    Write-Host ""
    Write-Host "Gata. API-ul rulează în fereastra „Multivers API”. Documentația s-a deschis în browser." -ForegroundColor Green
} else {
    Atentie "API-ul nu răspunde încă. Uită-te în fereastra „Multivers API” după eroare."
}
Stop-Transcript | Out-Null
