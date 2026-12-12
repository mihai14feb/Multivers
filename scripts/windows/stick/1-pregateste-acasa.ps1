# Multivers: pe un calculator Windows cu internet bun, descarcă pe stick tot ce îi lipsește laptopului de demo.
# Totul se pune lângă acest fișier. Se poate rula de mai multe ori: ce e gata nu se mai descarcă.
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$Aici = $PSScriptRoot
function Pas($text) { Write-Host ""; Write-Host "==> $text" -ForegroundColor Cyan }
function Ok($text) { Write-Host "    $text" -ForegroundColor Green }
function Atentie($text) { Write-Host "    $text" -ForegroundColor Yellow }
function LaVedere([scriptblock]$comanda) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $comanda | Out-Host } finally { $ErrorActionPreference = $eap }
    return $LASTEXITCODE
}

$jurnal = Join-Path $Aici "jurnal-acasa.txt"
try { Start-Transcript -Path $jurnal -Force | Out-Null } catch { }

# ----------------------------------------------------------------- 1. pachetele Python pentru Windows (~300 MB)
Pas "1/4 Pachetele Python (Windows, Python 3.12), ~300 MB"
$roti = Join-Path $Aici "roti"
$argsPip = @("download", "--no-deps", "-r", (Join-Path $Aici "cerinte-windows.txt"), "-d", $roti, "--only-binary=:all:",
             "--platform", "win_amd64", "--python-version", "3.12", "--implementation", "cp",
             "--extra-index-url", "https://download.pytorch.org/whl/cpu")
$cod = 1
if (Get-Command uvx -ErrorAction SilentlyContinue) { $cod = LaVedere { uvx --from pip pip @argsPip } }
if ($cod -ne 0 -and (Get-Command py -ErrorAction SilentlyContinue)) { $cod = LaVedere { py -m pip @argsPip } }
if ($cod -ne 0 -and (Get-Command python -ErrorAction SilentlyContinue)) { $cod = LaVedere { python -m pip @argsPip } }
if ($cod -ne 0) { throw "Pachetele nu s-au descărcat. Trebuie Python (cu pip) sau uv pe acest calculator." }
Ok "$(@(Get-ChildItem $roti -Filter *.whl).Count) pachete în roti (trebuie să fie 115)"

# ----------------------------------------------------------------- 2. modelul de separare pentru procesor (64 MB)
Pas "2/4 Modelul de separare (64 MB) și listele lui"
$modele = Join-Path $Aici "modele"
New-Item -ItemType Directory -Force -Path $modele | Out-Null
$fisiere = [ordered]@{
    "UVR-MDX-NET-Voc_FT.onnx" = "https://github.com/nomadkaraoke/python-audio-separator/releases/download/model-configs/UVR-MDX-NET-Voc_FT.onnx"
    "download_checks.json"    = "https://raw.githubusercontent.com/TRvlvr/application_data/main/filelists/download_checks.json"
    "vr_model_data.json"      = "https://raw.githubusercontent.com/TRvlvr/application_data/main/vr_model_data/model_data_new.json"
    "mdx_model_data.json"     = "https://raw.githubusercontent.com/TRvlvr/application_data/main/mdx_model_data/model_data_new.json"
}
foreach ($nume in $fisiere.Keys) {
    $tinta = Join-Path $modele $nume
    if ((Test-Path $tinta) -and ($nume -ne "UVR-MDX-NET-Voc_FT.onnx" -or (Get-Item $tinta).Length -eq 66762490)) { continue }
    $url = $fisiere[$nume]
    $cod = LaVedere { curl.exe -L --fail --retry 5 -o $tinta $url }
    if ($cod -ne 0) { throw "Nu s-a descărcat $nume." }
}
if ((Get-Item (Join-Path $modele "UVR-MDX-NET-Voc_FT.onnx")).Length -ne 66762490) { throw "Modelul are altă mărime decât trebuie. Rulează din nou." }
Ok "Modelul e întreg."

# ----------------------------------------------------------------- 3. Remotion și browserul lui (~700 MB, multe fișiere mici)
Pas "3/4 Remotion (npm ci) și browserul lui"
$remotion = Join-Path $Aici "remotion"
if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Trebuie Node 22 sau mai nou (https://nodejs.org)." }
if (-not (Test-Path (Join-Path $remotion "node_modules\@remotion\renderer"))) {
    Push-Location $remotion
    $cod = LaVedere { npm ci --no-audit --no-fund --loglevel=error }
    Pop-Location
    if ($cod -ne 0) { throw "npm ci a eșuat în remotion." }
}
Push-Location $remotion
$cod = LaVedere { node -e "require('@remotion/renderer').ensureBrowser().then(() => console.log('browserul Remotion e gata'), (e) => { console.error(e); process.exit(1) })" }
Pop-Location
if ($cod -ne 0) { throw "Browserul Remotion nu s-a descărcat." }
if (-not (Test-Path (Join-Path $remotion ".remotion"))) { Atentie "Nu văd remotion\.remotion: browserul s-a pus în altă parte. Spune-i lui Mihai." }

# ----------------------------------------------------------------- 4. ffmpeg „full” (cu Chromaprint, pentru amprenta audio a radarului)
Pas "4/4 ffmpeg cu Chromaprint (~250 MB)"
$ff = Join-Path $Aici "ffmpeg-full.zip"
if (-not ((Test-Path $ff) -and (Get-Item $ff).Length -eq 247913948)) {
    $cod = LaVedere { curl.exe -L --fail --retry 5 -C - -o $ff "https://github.com/GyanD/codexffmpeg/releases/download/8.1/ffmpeg-8.1-full_build.zip" }
    if ($cod -ne 0 -or (Get-Item $ff).Length -ne 247913948) { throw "ffmpeg nu s-a descărcat întreg. Rulează din nou: continuă de unde a rămas." }
}
Ok "ffmpeg cu Chromaprint e pe stick."

$marime = (Get-ChildItem $Aici -Recurse -File | Measure-Object Length -Sum).Sum / 1MB
Write-Host ""
Write-Host ("GATA. Pe stick sunt {0:N0} MB. Scoate stickul în siguranță și adu-l la laptop." -f $marime) -ForegroundColor Green
try { Stop-Transcript | Out-Null } catch { }
