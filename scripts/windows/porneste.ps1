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
    try {
        $linii = & $comanda 2>&1 | ForEach-Object {
            if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" }
        }
    } finally { $ErrorActionPreference = $eap }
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
if ($pull.Cod -ne 0) {
    # pe unele rețele, git pe HTTP/2 primește „Empty reply from server”; reîncercăm pe HTTP/1.1, doar pentru comanda asta
    $pull = Extern { git -c http.version=HTTP/1.1 pull --ff-only }
}
$pull.Linii | ForEach-Object { "    $_" }
if ($pull.Cod -eq 0) { Ok "Cod la zi." } else { Atentie "git pull n-a mers. Continui cu ce e local." }

# ----------------------------------------------------------------- 2. .env
Pas "Completez .env (cheia Claude rămâne cum ai pus-o)"
$envPath = Join-Path $Root ".env"
if (-not (Test-Path $envPath)) { Copy-Item (Join-Path $Root ".env.example") $envPath }
$valori = [ordered]@{
    "DATABASE_URL"              = "sqlite:///./data/multivers.db"
    "REDIS_URL"                 = "redis://127.0.0.1:6379/0"  # localhost pe Windows încearcă întâi ::1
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
# RQ are nevoie de Redis 6.2+ (LMOVE). Folosim build-ul redis-windows (Redis 8, msys2).
Pas "Redis (coada și progresul live)"
$redisVer = "8.12.2"
$redisDir = Join-Path $Tools "redis8"
$redisExe = Join-Path $redisDir "redis-server.exe"
$redisRepornit = $false
$vechi = Get-Process redis-server -ErrorAction SilentlyContinue | Where-Object { $_.Path -like (Join-Path $Tools "redis\*") }
foreach ($p in $vechi) {
    Atentie "Opresc Redis 5, pornit de scriptul vechi: e prea vechi pentru RQ."
    Stop-Process -Id $p.Id -Force
    $redisRepornit = $true
}
if ($vechi) { for ($i = 0; $i -lt 10 -and (PortOcupat 6379); $i++) { Start-Sleep -Milliseconds 500 } }
if (PortOcupat 6379) {
    Ok "Redis rulează deja pe portul 6379."
} else {
    if (-not (Test-Path $redisExe)) {
        Ok "Descarc Redis $redisVer pentru Windows (~16 MB)..."
        $nume = "Redis-$redisVer-Windows-x64-msys2"
        $zip = Join-Path $Tools "redis8.zip"
        Invoke-WebRequest "https://github.com/redis-windows/redis-windows/releases/download/$redisVer/$nume.zip" -OutFile $zip
        Expand-Archive $zip -DestinationPath $Tools -Force
        if (Test-Path $redisDir) { Remove-Item $redisDir -Recurse -Force }
        Rename-Item (Join-Path $Tools $nume) $redisDir
        Remove-Item $zip
    }
    Start-Process -FilePath $redisExe -ArgumentList "--port 6379 --bind 127.0.0.1 --save """" --appendonly no" -WorkingDirectory $redisDir -WindowStyle Minimized
    for ($i = 0; $i -lt 10 -and -not (PortOcupat 6379); $i++) { Start-Sleep -Milliseconds 500 }
    if (PortOcupat 6379) { Ok "Redis $redisVer pornit." } else { throw "Redis nu a pornit. Uită-te în fereastra lui minimizată." }
}
$cli = Join-Path $redisDir "redis-cli.exe"
if (Test-Path $cli) {
    $info = Extern { & $cli -p 6379 INFO server }
    $linie = $info.Linii | Where-Object { $_ -like "redis_version:*" } | Select-Object -First 1
    if ($linie) {
        $v = [version](($linie -split ":")[1].Trim())
        if ($v -lt [version]"6.2") { Atentie "Pe portul 6379 rulează Redis $v. RQ cere 6.2+: oprește-l și rulează din nou scriptul." }
        else { Ok "Versiunea Redis: $v" }
    }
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
$pachete = @("-e", "packages/contracts", "-e", "apps/api[dev]")
# criptarea și semnăturile ML-DSA (Ana), când sunt în repo
if (Test-Path (Join-Path $Root "packages\pqcrypto\pyproject.toml")) { $pachete += @("-e", "packages/pqcrypto") }
uv pip install --python $py -q @pachete
Ok "Pachetele sunt instalate."

Pas "Rulez testele"
Push-Location (Join-Path $Root "apps\api")
$teste = Extern { & $py -m pytest -q }
$teste.Linii | Select-Object -Last 2 | ForEach-Object { "    $_" }
Pop-Location

if (Test-Path (Join-Path $Root "packages\pqcrypto\pyproject.toml")) {
    Pas "Verific criptarea post-cuantică pe acest calculator"
    Push-Location (Join-Path $Root "packages\pqcrypto")
    $pq = Extern { & $py -m pytest -q -p no:cacheprovider }
    Pop-Location
    $pq.Linii | Select-Object -Last 1 | ForEach-Object { "    $_" }
    if ($pq.Cod -eq 0) {
        Ok "Fișierele noi se criptează (ML-KEM-768 + X25519), iar aprobările se semnează (ML-DSA-65)."
    } else {
        # fără ea, stocarea scrie în clar și aprobările rămân nesemnate, dar demo-ul merge
        Atentie "Criptarea nu merge pe acest calculator. O scot, ca încărcările să nu eșueze. Spune-i Anei ce scrie mai sus."
        Extern { uv pip uninstall --python $py multivers-pqcrypto } | Out-Null
    }
}

# ----------------------------------------------------------------- 6. API-ul
Pas "Pornesc API-ul pe http://localhost:8000"
if ($redisRepornit -and (PortOcupat 8000)) {
    Atentie "Repornesc API-ul, ca să se lege de noul Redis."
    # fereastra „Multivers API” cu tot ce a pornit ea (uvicorn și procesul lui de server)
    $pids = @(Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq "Multivers API" } | Select-Object -ExpandProperty Id)
    $pids += @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like "*uvicorn app.main:app*" } | Select-Object -ExpandProperty ProcessId)
    $pids += @(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess)
    foreach ($id in ($pids | Where-Object { $_ } | Sort-Object -Unique)) { Extern { taskkill /PID $id /T /F } | Out-Null }
    for ($i = 0; $i -lt 20 -and (PortOcupat 8000); $i++) { Start-Sleep -Milliseconds 500 }
}
if (PortOcupat 8000) {
    Ok "Ceva rulează deja pe portul 8000 (probabil API-ul)."
} else {
    $cmd = "Set-Location '$Root\apps\api'; `$host.UI.RawUI.WindowTitle = 'Multivers API'; & '$py' -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --timeout-keep-alive 75"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
}
# 127.0.0.1, nu localhost: pe Windows, localhost încearcă întâi ::1 și pierde câte 2 secunde
$health = $null
for ($i = 0; $i -lt 40 -and -not $health; $i++) {
    Start-Sleep -Seconds 1
    try { $health = Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 5 } catch { }
}
if ($health) {
    Ok ("Redis: {0} · Claude: {1} · semnături ML-DSA: {2}" -f $health.redis, $health.claude, $health.semnaturi_ml_dsa)
    $piese = Invoke-RestMethod http://127.0.0.1:8000/tracks
    Ok ("Piese în catalog: {0}" -f $piese.Count)
    Start-Process "http://localhost:8000/docs"
    Write-Host ""
    Write-Host "Gata. API-ul rulează în fereastra „Multivers API”. Documentația s-a deschis în browser." -ForegroundColor Green
} else {
    Atentie "API-ul nu răspunde încă. Uită-te în fereastra „Multivers API” după eroare."
}
# ----------------------------------------------------------------- 7. ffmpeg (opțional)
# Pentru clipurile worker-ului simulat (hook pe ecran și sunet) și pentru randarea video.
# Vine la final, ca API-ul să meargă deja cât se descarcă (~105 MB).
Pas "ffmpeg (clipuri cu sunet)"
$ffmpegDir = Join-Path $Tools "ffmpeg"
$ffmpegExe = Join-Path $ffmpegDir "bin\ffmpeg.exe"
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) {
    Ok "ffmpeg e deja instalat."
} elseif (Test-Path $ffmpegExe) {
    Ok "ffmpeg e în .tools\ffmpeg."
} else {
    $ffUrl = "https://github.com/GyanD/codexffmpeg/releases/download/8.1/ffmpeg-8.1-essentials_build.zip"
    $ffSize = 108771139
    $zip = Join-Path $Tools "ffmpeg-8.1.zip"
    function ZipComplet { (Test-Path $zip) -and ((Get-Item $zip).Length -eq $ffSize) }
    # resturi de la descărcări întrerupte cu versiunile vechi ale scriptului
    Get-ChildItem $Tools -Filter "ffmpeg*.zip" | Where-Object { $_.FullName -ne $zip } | Remove-Item -Force -ErrorAction SilentlyContinue
    try {
        Ok "Descarc ffmpeg (~105 MB). API-ul merge deja; poți folosi interfața între timp."
        $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
        if (ZipComplet) {
            Ok "Arhiva e deja descărcată."
        } elseif ($curl) {
            # curl continuă de unde a rămas (-C -), inclusiv la următoarea rulare a scriptului
            for ($i = 1; $i -le 6 -and -not (ZipComplet); $i++) {
                & $curl.Source -L --fail --silent --show-error --retry 3 --retry-delay 3 -C - -o $zip $ffUrl
                if (-not (ZipComplet)) { Atentie "Descărcarea s-a întrerupt (încercarea $i din 6). Continui de unde a rămas."; Start-Sleep -Seconds 3 }
            }
            if (-not (ZipComplet)) { throw "descărcarea nu s-a terminat" }
        } else {
            Invoke-WebRequest $ffUrl -OutFile $zip
        }
        $tmp = Join-Path $Tools "ffmpeg-tmp"
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        try { Expand-Archive $zip -DestinationPath $tmp -Force }
        catch { Remove-Item $zip -Force -ErrorAction SilentlyContinue; throw "arhiva e stricată; o descarc din nou la următoarea rulare" }
        $inner = Get-ChildItem $tmp -Directory | Select-Object -First 1
        if (Test-Path $ffmpegDir) { Remove-Item $ffmpegDir -Recurse -Force }
        Move-Item $inner.FullName $ffmpegDir
        Remove-Item $tmp -Recurse -Force
        Remove-Item $zip
        Ok "ffmpeg instalat în .tools\ffmpeg. worker-demo.cmd îl folosește de acolo."
    } catch {
        Atentie "ffmpeg nu s-a instalat ($_). Clipurile simulate ies fără sunet. Rulează scriptul din nou: descărcarea continuă de unde a rămas."
    }
}

Stop-Transcript | Out-Null
