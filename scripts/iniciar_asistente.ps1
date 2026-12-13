param([int]$Puerto=8501)
$ErrorActionPreference='Stop'
$raiz=Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $raiz
$python=Join-Path $raiz '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Primero crea .venv e instala requirements.txt (ver README).' }
$configRuta=Join-Path $raiz '.fintwin-local.json'
$motor=$null
if (Test-Path -LiteralPath $configRuta) {
    $config=Get-Content -LiteralPath $configRuta -Raw | ConvertFrom-Json
    $motor=$config.ollama_exe
    $env:OLLAMA_MODELS=$config.modelos_path
}
if (-not $motor) {
    $comando=Get-Command ollama -ErrorAction SilentlyContinue
    if ($comando) { $motor=$comando.Source }
}
$env:OLLAMA_HOST='127.0.0.1:11434'
$env:OLLAMA_NO_CLOUD='1'
$env:FINTWIN_OLLAMA_MODEL='qwen2.5:7b'
$activo=$false
try { $null=Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2; $activo=$true } catch {}
if (-not $activo -and $motor -and (Test-Path -LiteralPath $motor)) {
    $logs=Join-Path $raiz 'data\logs'
    New-Item -ItemType Directory -Path $logs -Force | Out-Null
    Start-Process -FilePath $motor -ArgumentList 'serve' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logs 'ollama-out.log') -RedirectStandardError (Join-Path $logs 'ollama-error.log')
    for ($intento=0;$intento -lt 20;$intento++) {
        try { $null=Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 1; $activo=$true; break } catch { Start-Sleep -Milliseconds 500 }
    }
}
if (-not $activo) { Write-Warning 'No hay motor local. Instala Ollama y descarga qwen2.5:7b; los formularios y simuladores seguirán disponibles.' }
Write-Host "Abre http://127.0.0.1:$Puerto y selecciona Asistente."
& $python -m streamlit run app.py --server.address 127.0.0.1 --server.port $Puerto --browser.gatherUsageStats false
