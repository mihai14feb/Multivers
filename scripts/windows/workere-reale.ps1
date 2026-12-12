# Multivers pe Windows: instalează și pornește worker-ele reale (video, radar, audio).
# Worker-ul audio alege singur placa video sau procesorul; dacă nu se instalează, cozile lui rămân la cel simulat.
# Pornire: dublu-click pe scripts\windows\workere-reale.cmd, după porneste.cmd.
# Cu -Roti <folder>, pachetele Python se iau doar din acel folder, fără internet (vezi scripts\windows\stick).
# Cu -DoarPornire, nu descarcă nimic mare (Remotion, PyTorch): pornește worker-ele cu ce e deja instalat.
param([string]$Roti = "", [switch]$DoarPornire)


$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Root = $PSScriptRoot
while ($Root -and -not (Test-Path (Join-Path $Root "AGENTS.md"))) { $Root = Split-Path $Root -Parent }
if (-not $Root) { throw "Nu găsesc rădăcina repo-ului Multivers (folderul cu AGENTS.md)." }
Set-Location $Root
$Tools = Join-Path $Root ".tools"
New-Item -ItemType Directory -Force -Path $Tools | Out-Null
try { Start-Transcript -Path (Join-Path $Tools "workere-reale.log") -Force | Out-Null }
catch { Start-Transcript -Path (Join-Path $Tools ("workere-reale-{0:HHmmss}.log" -f (Get-Date))) -Force | Out-Null }

function Pas($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "    $text" -ForegroundColor Green }
function Atentie($text) { Write-Host "    $text" -ForegroundColor Yellow }
function Extern([scriptblock]$comanda) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try {
        $linii = & $comanda 2>&1 | ForEach-Object {
            if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" }
        }
    } finally { $ErrorActionPreference = $eap }
    return @{ Cod = $LASTEXITCODE; Linii = @($linii) }
}
# rulează o comandă lungă cu ieșirea la vedere (descărcări cu progres); întoarce codul ei
function LaVedere([scriptblock]$comanda) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $comanda | Out-Host } finally { $ErrorActionPreference = $eap }
    return $LASTEXITCODE
}

$py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "Lipsește .venv. Rulează întâi scripts\windows\porneste.cmd." }
$ffmpegBin = Join-Path $Tools "ffmpeg\bin"
if (Test-Path $ffmpegBin) { $env:Path = "$ffmpegBin;$env:Path" }

# ----------------------------------------------------------------- 1. ce trebuie să existe deja
Pas "Verific Node și ffmpeg"
$lipsa = @()
$node = Get-Command node -ErrorAction SilentlyContinue
if (-not $node) { $lipsa += "Node 22 (https://nodejs.org)" }
else {
    $v = (Extern { node --version }).Linii | Select-Object -First 1
    $major = [int](($v -replace "^v", "").Split(".")[0])
    if ($major -lt 22) { $lipsa += "Node 22 sau mai nou (acum e $v)" } else { Ok "Node $v" }
}
foreach ($exe in "ffmpeg", "ffprobe") {
    if (Get-Command $exe -ErrorAction SilentlyContinue) { Ok "$exe găsit" } else { $lipsa += "$exe (îl pune porneste.cmd în .tools\ffmpeg)" }
}
if ($lipsa) {
    Atentie "Lipsesc: $($lipsa -join '; ')."
    Atentie "Worker-ul video are nevoie de ele. Instalează-le și rulează din nou scriptul."
    Stop-Transcript | Out-Null
    exit 1
}

# ----------------------------------------------------------------- mediul și pornirea worker-elor
# cheile din .env (Claude, YouTube) le citesc worker-ele din mediu
foreach ($line in [IO.File]::ReadAllLines((Join-Path $Root ".env"))) {
    $l = $line.Trim()
    if ($l -and -not $l.StartsWith("#") -and $l.Contains("=")) {
        $k, $v = $l.Split("=", 2)
        if ($v.Trim()) { Set-Item -Path "Env:$($k.Trim())" -Value $v.Trim() }
    }
}
if (-not $env:REDIS_URL) { $env:REDIS_URL = "redis://127.0.0.1:6379/0" }
$env:REDIS_URL = $env:REDIS_URL.Replace("//localhost", "//127.0.0.1")
$env:PYTHONUTF8 = "1"
$rq = Join-Path $Root ".venv\Scripts\rq.exe"

# Oprește worker-ele pornite mai devreme (simulate sau reale, cu ferestrele lor) și pornește setul cerut.
# Ce nu e real merge pe worker-ul simulat, ca drumul demo să meargă la orice pas al instalării.
function PornesteWorkere([bool]$audio, [bool]$video, [string]$separare) {
    $vechi = Get-CimInstance Win32_Process | Where-Object {
        $_.Name -in @("python.exe", "rq.exe", "powershell.exe") -and (
            $_.CommandLine -like "*worker_demo.py*" -or $_.CommandLine -like "*worker -w rq.worker.SimpleWorker*" -or
            $_.CommandLine -like "*multivers_audio worker*")
    }
    foreach ($p in $vechi) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    $simulate = @()
    $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker radar'; & '$rq' worker -w rq.worker.SimpleWorker radar --url $($env:REDIS_URL)"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
    $pornite = @("radar")
    if ($video) {
        $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker video'; & '$rq' worker -w rq.worker.SimpleWorker video --url $($env:REDIS_URL)"
        Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
        $pornite += "video"
    } else { $simulate += "video" }
    if ($audio) {
        # un proces pentru separare (ține modelul încărcat) și două pentru analiză și variante, ca să meargă în paralel
        foreach ($w in @(@{ Titlu = "audio separare"; Cozi = "gpu" }, @{ Titlu = "audio 1"; Cozi = "audio" }, @{ Titlu = "audio 2"; Cozi = "audio" })) {
            $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker $($w.Titlu)'; `$env:MULTIVERS_SEPARARE = '$separare'; & '$py' -m multivers_audio worker --cozi $($w.Cozi)"
            Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
        }
        $pornite += "audio (separare: $separare)"
    } else { $simulate += @("gpu", "audio") }
    if ($simulate) {
        $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker simulat ($($simulate -join ', '))'; & '$py' scripts\worker_demo.py --cozi $($simulate -join ',')"
        Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
    }
    Ok "Worker-e reale: $($pornite -join ', ')$(if ($simulate) { ' · simulat: ' + ($simulate -join ', ') })"
}

# ----------------------------------------------------------------- 2. pachetele Python, cu audio fără model (puțini MB)
Pas "Instalez worker-ele reale în .venv"
$pachete = @("-e", "packages/contracts")
foreach ($d in "packages/pqcrypto", "workers/radar", "workers/video/clips", "workers/video/render", "workers/audio") {
    if (Test-Path (Join-Path $Root "$d\pyproject.toml")) { $pachete += @("-e", $d) }
}
$uvSursa = @()
if ($Roti) { $uvSursa = @("--no-index", "--find-links", $Roti); Ok "Fără internet: pachetele vin din $Roti" }
$cod = LaVedere { uv pip install --python $py @uvSursa @pachete }
if ($cod -ne 0) {
    Atentie "Instalarea pachetelor Python a eșuat (de obicei rețeaua). Rulează din nou scriptul: ce s-a descărcat nu se mai descarcă."
    Stop-Transcript | Out-Null
    exit 1
}
Ok "Python: $((($pachete | Where-Object { $_ -ne '-e' }) -join ', '))"
# Detectorul de fețe pentru încadrarea 9:16 (onnxruntime, ~15 MB). Opțional: fără el, încadrarea merge pe mișcare.
$cod = LaVedere { uv pip install --python $py @uvSursa -e "workers/video/clips[fete]" }
if ($cod -eq 0) { Ok "Încadrarea 9:16: cu detectorul de fețe" } else { Atentie "onnxruntime nu s-a instalat; încadrarea 9:16 merge doar pe mișcare." }
$audioReal = Test-Path (Join-Path $Root "workers\audio\pyproject.toml")
$videoReal = $false
if (-not $env:YOUTUBE_API_KEY) { Atentie "Fără YOUTUBE_API_KEY în .env, radarul real merge doar pe piesele cu rezultate salvate (trk_noapte, trk_neon, trk_lipscani)." }

Pas "Pornesc worker-ele de pe acum (audio real fără model; clipurile simulate până vine Remotion)"
PornesteWorkere $audioReal $false "simplu"

# ----------------------------------------------------------------- 3. Remotion (clipurile reale, ~250 MB)
Pas "Instalez Remotion (npm ci și browserul lui, ~250 MB)"
$remotion = Join-Path $Root "workers\video\remotion"
# npm scrie node_modules\.package-lock.json abia la final: fără el, instalarea a fost întreruptă
$npmOk = Test-Path (Join-Path $remotion "node_modules\.package-lock.json")
if (-not $npmOk -and $DoarPornire) { Atentie "Remotion nu e instalat complet; clipurile rămân pe worker-ul simulat." }
elseif (-not $npmOk) {
    Push-Location $remotion
    $npm = Extern { npm ci --no-audit --no-fund --loglevel=error }
    Pop-Location
    $npmOk = $npm.Cod -eq 0
    if (-not $npmOk) { $npm.Linii | Select-Object -Last 5 | ForEach-Object { "    $_" }; Atentie "npm ci a eșuat. Clipurile rămân pe worker-ul simulat; rulează scriptul din nou mai târziu." }
}
if ($npmOk) {
    $pf = Extern { & $py -m multivers_render.preflight --pregateste --randare }
    $pf.Linii | ForEach-Object { "    $_" }
    # contează randarea de probă. „Coada video” se plânge și de worker-ul simulat pornit de acest script sau de
    # înregistrări rămase în Redis de la worker-e oprite; la repornirea de mai jos rămâne un singur worker video
    if ($pf.Linii -match "OK\s+Randarea") {
        $videoReal = $true
        Ok "Worker-ul video poate randa pe acest calculator."
        PornesteWorkere $audioReal $true "simplu"
    } else { Atentie "Verificarea video a găsit probleme (liniile de mai sus). Clipurile rămân pe worker-ul simulat." }
}

# ----------------------------------------------------------------- 4. separarea pistelor cu model (PyTorch și modelul)
$separare = "simplu"
if ($audioReal -and $DoarPornire) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    & $py -c "import audio_separator, torch" 2>$null | Out-Null
    $areModel = $LASTEXITCODE -eq 0
    $ErrorActionPreference = $eap
    if ($areModel) { $separare = "auto" } else { Atentie "Separarea cu model nu e instalată: acapella și karaoke folosesc separarea simplă." }
    PornesteWorkere $true $videoReal $separare
} elseif ($audioReal) {
    Pas "Instalez separarea pistelor cu model (PyTorch și modelul de separare)"
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        Ok "Placă NVIDIA găsită. PyTorch cu CUDA are vreo 2,5 GB: prima instalare durează, lasă fereastra deschisă."
    } else {
        Ok "Fără placă NVIDIA: PyTorch pentru procesor și modelul mic (64 MB)."
    }
    # cât se instalează, audio trece pe worker-ul simulat: pachetele încărcate de un worker pornit nu se pot înlocui pe Windows
    PornesteWorkere $false $videoReal ""
    if ($Roti) { $cod = LaVedere { uv pip install --python $py @uvSursa -e "workers/audio[sep]" } }
    # fără placă NVIDIA: varianta pentru procesor. „auto” ar alege pe un laptop cu placă Intel varianta XPU, de câteva ori mai mare
    elseif (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { $cod = LaVedere { uv pip install --python $py --torch-backend auto -e "workers/audio[sep]" } }
    else { $cod = LaVedere { uv pip install --python $py --torch-backend cpu -e "workers/audio[sep]" } }
    if ($cod -ne 0 -and -not $Roti) {
        Atentie "Instalarea cu alegerea automată a PyTorch a eșuat. Încerc varianta simplă (PyTorch pentru procesor)."
        $cod = LaVedere { uv pip install --python $py -e "workers/audio[sep]" }
    }
    if ($cod -eq 0) {
        $cod = LaVedere { & $py -m multivers_audio modele }
        if ($cod -ne 0) { Atentie "Modelul nu s-a descărcat acum. Rulează scriptul din nou mai târziu; până atunci separarea e cea simplă." }
        Pas "Verific separarea pe acest calculator (cam un minut)"
        $v = Extern { & $py -m multivers_audio verifica }
        $v.Linii | Where-Object { $_ -and $_ -notmatch "Warning|warn\(|autocast\(enabled" } | ForEach-Object { "    $_" }
        $v.Linii | Set-Content -Path (Join-Path $Tools "verifica-audio.log") -Encoding UTF8
        if ($v.Cod -eq 0) { $separare = "auto" }
        else { Atentie "Separarea cu model nu a pornit. Drumul merge, dar acapella și karaoke nu vor fi curate." }
    } else {
        Atentie "Separarea cu model nu s-a instalat. Audio rămâne real, cu separarea simplă."
    }
    Pas "Repornesc worker-ele"
    PornesteWorkere $true $videoReal $separare
}

# ----------------------------------------------------------------- 5. testele (nu opresc nimic dacă pică)
if ($DoarPornire) { Write-Host ""; Write-Host "Gata: worker-ele merg cu ce e instalat." -ForegroundColor Green; Stop-Transcript | Out-Null; exit 0 }
Pas "Rulez testele worker-elor"
foreach ($d in "workers/audio", "workers/radar", "workers/video/clips", "workers/video/render") {
    if (-not (Test-Path (Join-Path $Root "$d\pyproject.toml"))) { continue }
    Push-Location (Join-Path $Root $d)
    $t = Extern { & $py -m pytest -q -p no:cacheprovider }
    Pop-Location
    $ultima = $t.Linii | Select-Object -Last 1
    if ($t.Cod -eq 0) { Ok "${d}: $ultima" } else { Atentie "${d}: $ultima" }
}

Write-Host ""
Write-Host "Gata. Testul mare: dublu-click pe scripts\windows\verifica-reale.cmd (nu atinge catalogul)." -ForegroundColor Green
Stop-Transcript | Out-Null
