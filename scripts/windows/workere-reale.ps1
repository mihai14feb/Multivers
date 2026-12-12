# Multivers pe Windows: instalează și pornește worker-ele reale (video, radar, audio).
# Worker-ul audio alege singur placa video sau procesorul; dacă nu se instalează, cozile lui rămân la cel simulat.
# Pornire: dublu-click pe scripts\windows\workere-reale.cmd, după porneste.cmd.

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

# ----------------------------------------------------------------- 2. pachetele
Pas "Instalez worker-ele reale în .venv"
$pachete = @("-e", "packages/contracts")
foreach ($d in "packages/pqcrypto", "workers/radar", "workers/video/clips", "workers/video/render") {
    if (Test-Path (Join-Path $Root "$d\pyproject.toml")) { $pachete += @("-e", $d) }
}
uv pip install --python $py -q @pachete
Ok "Python: $((($pachete | Where-Object { $_ -ne '-e' }) -join ', '))"

$remotion = Join-Path $Root "workers\video\remotion"
if (-not (Test-Path (Join-Path $remotion "node_modules"))) {
    Ok "Instalez Remotion (npm ci, ~150 MB)..."
    Push-Location $remotion
    $npm = Extern { npm ci --no-audit --no-fund --loglevel=error }
    Pop-Location
    if ($npm.Cod -ne 0) { $npm.Linii | Select-Object -Last 5 | ForEach-Object { "    $_" }; throw "npm ci a eșuat în workers\video\remotion." }
}
Ok "Remotion e instalat."

Pas "Verific laptopul pentru clipuri (browserul Remotion și un clip de probă de 2 s)"
$cod = LaVedere { & $py -m multivers_render.preflight --pregateste --randare }
if ($cod -eq 0) { Ok "Worker-ul video poate randa pe acest calculator." }
else { Atentie "Verificarea video a găsit probleme (liniile de mai sus). Worker-ul pornește oricum; clipurile pot eșua." }

# ----------------------------------------------------------------- 2b. worker-ul audio
Pas "Instalez worker-ul audio (analiză, variante, separarea pistelor)"
$audioReal = $false
if (Test-Path (Join-Path $Root "workers\audio\pyproject.toml")) {
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        Ok "Placă NVIDIA găsită. PyTorch cu CUDA are vreo 2,5 GB: prima instalare durează, lasă fereastra deschisă."
    } else {
        Atentie "Nu văd nvidia-smi, deci separarea pistelor va merge pe procesor (mai încet, dar merge)."
    }
    $cod = LaVedere { uv pip install --python $py --torch-backend auto -e "workers/audio[sep]" }
    if ($cod -ne 0) {
        Atentie "Instalarea cu alegerea automată a PyTorch a eșuat. Încerc varianta simplă (PyTorch pentru procesor)."
        $cod = LaVedere { uv pip install --python $py -e "workers/audio[sep]" }
    }
    if ($cod -eq 0) {
        $audioReal = $true
        Ok "workers/audio e instalat."
        Pas "Descarc modelul de separare (o singură dată; reia dacă pică rețeaua)"
        $cod = LaVedere { & $py -m multivers_audio modele }
        if ($cod -ne 0) { Atentie "Modelul nu s-a descărcat acum. Worker-ul mai încearcă la pornire; fără el, separarea e cea simplă." }
        Pas "Verific separarea pe acest calculator (cam un minut)"
        $v = Extern { & $py -m multivers_audio verifica }
        $v.Linii | Where-Object { $_ -and $_ -notmatch "Warning|warn\(|autocast\(enabled" } | ForEach-Object { "    $_" }
        $v.Linii | Set-Content -Path (Join-Path $Tools "verifica-audio.log") -Encoding UTF8
        if ($v.Cod -ne 0) { Atentie "Separarea cu model nu a pornit. Citește liniile de mai sus; drumul merge, dar acapella și karaoke nu vor fi curate." }
    } else {
        Atentie "workers/audio nu s-a instalat. Cozile gpu și audio rămân la worker-ul simulat."
    }
}

Pas "Rulez testele worker-elor"
foreach ($d in "workers/audio", "workers/radar", "workers/video/clips", "workers/video/render") {
    if ($d -eq "workers/audio" -and -not $audioReal) { continue }
    if (-not (Test-Path (Join-Path $Root "$d\pyproject.toml"))) { continue }
    Push-Location (Join-Path $Root $d)
    $t = Extern { & $py -m pytest -q -p no:cacheprovider }
    Pop-Location
    $ultima = $t.Linii | Select-Object -Last 1
    if ($t.Cod -eq 0) { Ok "${d}: $ultima" } else { Atentie "${d}: $ultima" }
}

# ----------------------------------------------------------------- 3. pornirea
Pas "Pornesc worker-ele"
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
if (-not $env:YOUTUBE_API_KEY) { Atentie "Fără YOUTUBE_API_KEY în .env, radarul real merge doar pe piesele cu rezultate salvate (trk_noapte, trk_neon, trk_lipscani)." }

# worker-ul simulat vechi ar lua și el job-uri video și radar: îl opresc
$vechi = Get-CimInstance Win32_Process | Where-Object { $_.Name -in @("python.exe", "rq.exe") -and ($_.CommandLine -like "*worker_demo.py*" -or $_.CommandLine -like "*worker -w rq.worker.SimpleWorker*" -or $_.CommandLine -like "*multivers_audio worker*") }
foreach ($p in $vechi) { Extern { taskkill /PID $p.ProcessId /T /F } | Out-Null }
if ($vechi) { Ok "Am oprit $(@($vechi).Count) worker-e pornite mai devreme." }

$rq = Join-Path $Root ".venv\Scripts\rq.exe"
foreach ($coada in "video", "radar") {
    $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker $coada'; & '$rq' worker -w rq.worker.SimpleWorker $coada --url $($env:REDIS_URL)"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
}
if ($audioReal) {
    # un proces pentru separare (ține modelul încărcat) și două pentru analiză și variante, ca să meargă în paralel
    foreach ($w in @(@{ Titlu = "audio separare"; Cozi = "gpu" }, @{ Titlu = "audio 1"; Cozi = "audio" }, @{ Titlu = "audio 2"; Cozi = "audio" })) {
        $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker $($w.Titlu)'; & '$py' -m multivers_audio worker --cozi $($w.Cozi)"
        Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
    }
    Ok "Pornite: worker video, worker radar și trei ferestre pentru audio (una de separare, două de variante)."
} else {
    $cmd = "Set-Location '$Root'; `$host.UI.RawUI.WindowTitle = 'Multivers worker simulat (gpu, audio)'; & '$py' scripts\worker_demo.py --cozi gpu,audio"
    Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd
    Ok "Pornite: worker video, worker radar și worker-ul simulat pe gpu și audio, fiecare în fereastra lui."
}

Write-Host ""
Write-Host "Gata. Testul mare: dublu-click pe scripts\windows\verifica-reale.cmd (nu atinge catalogul)." -ForegroundColor Green
Stop-Transcript | Out-Null
