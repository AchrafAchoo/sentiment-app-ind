# =====================================================================
# Relance l'application : l'API (sentiment et RAG) puis le tableau de bord,
# chacun dans sa propre fenêtre PowerShell.
#
# À lancer depuis la racine du dépôt, par exemple C:\IA-DEV\TP6\sentiment-app :
#   .\lancer_tableau.ps1
#   .\lancer_tableau.ps1 -PortApi 8000 -PortTableau 8503
# Première utilisation d'un script téléchargé : Unblock-File .\lancer_tableau.ps1
# =====================================================================

param(
    [int]$PortApi = 8000,
    [int]$PortTableau = 8503
)

function Ok([string]$Texte) { Write-Host "OK : $Texte" -ForegroundColor Green }
function Alerte([string]$Texte) { Write-Host "ATTENTION : $Texte" -ForegroundColor Yellow }
function Erreur([string]$Texte) { Write-Host "ERREUR : $Texte" -ForegroundColor Red }

$racine = $PSScriptRoot
Set-Location $racine
$activation = Join-Path $racine '.venv\Scripts\Activate.ps1'
$application = Join-Path $racine 'dashboard\app.py'

# ---------------------------------------------------------------------
# 0. Le dépôt est-il complet ?
# ---------------------------------------------------------------------
if (-not (Test-Path $activation)) { Erreur "environnement virtuel introuvable : $activation"; exit 1 }
if (-not (Test-Path $application)) { Erreur "tableau de bord introuvable : $application"; exit 1 }
if (-not (Test-Path (Join-Path $racine 'models\model.joblib'))) {
    Alerte "models\model.joblib absent : la page Sentiment ne fonctionnera pas (dvc pull ou python -m src.train)."
}

# ---------------------------------------------------------------------
# 1. Ollama, nécessaire à l'assistant RAG
# ---------------------------------------------------------------------
try {
    $tags = Invoke-RestMethod -Uri 'http://localhost:11434/api/tags' -TimeoutSec 3
    Ok "Ollama répond ($(@($tags.models).Count) modèle(s) installé(s))."
} catch {
    Alerte "Ollama ne répond pas sur le port 11434. Lancez l'application Ollama (ou 'ollama serve' dans une autre fenêtre). La page Sentiment marchera, pas l'assistant RAG."
}

# ---------------------------------------------------------------------
# 2. L'API, dans une nouvelle fenêtre
# ---------------------------------------------------------------------
$occupe = Get-NetTCPConnection -LocalPort $PortApi -State Listen -ErrorAction SilentlyContinue
if ($occupe) {
    Alerte "le port $PortApi est déjà occupé : l'API tourne peut-être déjà. Si c'est la pile Docker du TP6, arrêtez-la (docker compose down) puis relancez ce script."
} else {
    $commandeApi = "Set-Location '$racine'; . '$activation'; uvicorn api.main:app --port $PortApi"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $commandeApi
    Write-Host "API : démarrage dans une nouvelle fenêtre (port $PortApi), jusqu'à 2 minutes..."
    $pret = $false
    for ($i = 0; $i -lt 60; $i++) {
        Start-Sleep -Seconds 2
        try {
            Invoke-RestMethod -Uri "http://localhost:$PortApi/health" -TimeoutSec 2 | Out-Null
            $pret = $true
            break
        } catch { }
    }
    if ($pret) { Ok "API prête sur http://localhost:$PortApi" }
    else { Alerte "l'API ne répond pas encore : regardez sa fenêtre (erreur au démarrage ?)." }
}

# ---------------------------------------------------------------------
# 3. Le tableau de bord, dans une nouvelle fenêtre
# ---------------------------------------------------------------------
$commandeTableau = "Set-Location '$racine'; . '$activation'; " +
    "`$env:SENTIMENT_API_URL = 'http://localhost:$PortApi'; `$env:RAG_API_URL = 'http://localhost:$PortApi'; " +
    "python -m streamlit run dashboard\app.py --server.port $PortTableau"
Start-Process powershell -ArgumentList '-NoExit', '-Command', $commandeTableau
Ok "Tableau de bord : http://localhost:$PortTableau (le navigateur s'ouvre seul)."
Write-Host "Pour tout arrêter : Ctrl+C dans chacune des deux fenêtres."
