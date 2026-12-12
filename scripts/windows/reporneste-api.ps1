# Repornește doar API-ul (fereastra „Multivers API”), de pildă după ce s-a instalat criptarea post-cuantică.
# Un API pornit înainte de instalare nu vede biblioteca nici după --reload: procesul nou moștenește căile vechi,
# deci aprobările rămân nesemnate („semnături ML-DSA: False”).
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$py = Join-Path $Root ".venv\Scripts\python.exe"

Write-Host "==> Opresc API-ul vechi" -ForegroundColor Cyan
$pids = @(Get-Process powershell -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -eq "Multivers API" } | Select-Object -ExpandProperty Id)
$pids += @(Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -like "*uvicorn app.main:app*" } | Select-Object -ExpandProperty ProcessId)
$pids += @(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess)
foreach ($id in ($pids | Where-Object { $_ } | Sort-Object -Unique)) { taskkill /PID $id /T /F 2>$null | Out-Null }
Start-Sleep -Seconds 2

Write-Host "==> Pornesc API-ul pe http://localhost:8000" -ForegroundColor Cyan
$cmd = "Set-Location '$Root\apps\api'; `$host.UI.RawUI.WindowTitle = 'Multivers API'; & '$py' -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000 --timeout-keep-alive 75"
Start-Process powershell -ArgumentList "-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $cmd

# 127.0.0.1, nu localhost: pe Windows, localhost încearcă întâi ::1 și pierde câte 2 secunde
$health = $null
for ($i = 0; $i -lt 60 -and -not $health; $i++) {
    Start-Sleep -Seconds 1
    try { $health = Invoke-RestMethod http://127.0.0.1:8000/health -TimeoutSec 5 } catch { }
}
if ($health) {
    Write-Host ("    Redis: {0} · Claude: {1} · semnături ML-DSA: {2}" -f $health.redis, $health.claude, $health.semnaturi_ml_dsa)
    if (-not $health.semnaturi_ml_dsa) { Write-Host "    Semnăturile tot nu merg: rulează workere-reale.cmd (instalează criptarea), apoi acest fișier." -ForegroundColor Yellow }
} else {
    Write-Host "    API-ul nu răspunde încă. Uită-te în fereastra „Multivers API” după eroare." -ForegroundColor Yellow
}
