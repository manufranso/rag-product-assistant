# Tanda diaria de evaluación (la lanza el Programador de tareas de Windows).
# Arranca PostgreSQL si está parado, comprueba que n8n responde y ejecuta run_evals en modo auto.
# Registro: evals\data\daily.log (carpeta ignorada por git).

$ErrorActionPreference = "Continue"
$Repo = Split-Path -Parent $PSScriptRoot
$Log  = Join-Path $Repo "evals\data\daily.log"
$Py   = Join-Path $Repo ".venv\Scripts\python.exe"
$Limit = 8   # deja ~2 preguntas de cuota libres para probar a mano (voz)

Set-Location $Repo
function Write-Log($msg) { "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  $msg" | Out-File $Log -Append -Encoding utf8 }

Write-Log "---- Inicio tanda diaria ----"

# 1. PostgreSQL (lo usa el juez para leer las fichas)
docker start postgres-rag 2>&1 | Out-Null
Start-Sleep -Seconds 5

# 2. n8n tiene que estar levantado y con "Asistente catalogo" publicado
try {
    Invoke-WebRequest -Uri "http://localhost:5679/healthz" -UseBasicParsing -TimeoutSec 15 | Out-Null
} catch {
    Write-Log "ERROR: n8n no responde en localhost:5679. No se evalúa hoy."
    exit 1
}

# 3. Evaluación (retoma donde lo dejó; se para sola si se agota la cuota)
$env:PYTHONIOENCODING = "utf-8"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8   # para que las tildes del log salgan bien
& $Py "evals\run_evals.py" --origen auto --limit $Limit *>&1 | ForEach-Object { Write-Log $_ }
Write-Log "---- Fin (código $LASTEXITCODE) ----"
