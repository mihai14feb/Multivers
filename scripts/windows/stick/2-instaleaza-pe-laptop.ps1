# Multivers: pe laptopul de demo, instalează fără internet ce e pe stick și pornește worker-ele reale.
param([string]$Repo = "C:\Users\DELL\Multivers")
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

if (-not (Test-Path (Join-Path $Repo "AGENTS.md"))) { throw "Nu găsesc repo-ul Multivers în $Repo." }
if (-not (Test-Path (Join-Path $Aici "roti"))) { throw "Lipsește folderul roti de pe stick. Rulează întâi 1-pregateste-acasa.cmd pe un calculator cu internet." }

Pas "Copiez modelul de separare în $Repo\data\modele"
$modele = Join-Path $Repo "data\modele"
New-Item -ItemType Directory -Force -Path $modele | Out-Null
Copy-Item (Join-Path $Aici "modele\*") $modele -Force
Ok "Gata."

Pas "Copiez Remotion și browserul lui (câteva minute: sunt multe fișiere mici)"
$cod = LaVedere { robocopy (Join-Path $Aici "remotion\node_modules") (Join-Path $Repo "workers\video\remotion\node_modules") /E /NFL /NDL /NJH /NP /R:2 /W:2 }
if ($cod -ge 8) { Atentie "Copierea Remotion a avut erori; clipurile pot rămâne pe worker-ul simulat." } else { Ok "Remotion e copiat." }
# worker-ul randează din rădăcina repo-ului, deci acolo își caută browserul (.remotion)
if (Test-Path (Join-Path $Aici "remotion\.remotion")) {
    $cod = LaVedere { robocopy (Join-Path $Aici "remotion\.remotion") (Join-Path $Repo ".remotion") /E /NFL /NDL /NJH /NP /R:2 /W:2 }
    if ($cod -ge 8) { Atentie "Copierea browserului Remotion a avut erori." } else { Ok "Browserul Remotion e copiat." }
}

Pas "Copiez pachetele Python pe laptop și pornesc instalarea fără internet"
$roti = Join-Path $Repo ".tools\roti"
$cod = LaVedere { robocopy (Join-Path $Aici "roti") $roti /E /NFL /NDL /NJH /NP /R:2 /W:2 }
if ($cod -ge 8) { throw "Copierea pachetelor Python a eșuat." }
& (Join-Path $Repo "scripts\windows\workere-reale.ps1") -Roti $roti
