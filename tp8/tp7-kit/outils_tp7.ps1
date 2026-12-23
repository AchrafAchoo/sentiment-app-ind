# Fonctions PowerShell du TP7.
# Chargement, depuis la racine du dépôt :  . .\outils_tp7.ps1   (un point, une espace, le chemin)
# À refaire dans chaque nouveau terminal.
#
# Ces fonctions envoient et lisent le JSON en UTF-8 : Invoke-RestMethod le fait mal sous
# Windows PowerShell 5.1 (accents affichés Ã©).

$script:Tp7Api = if ($env:TP7_API) { $env:TP7_API } else { "http://localhost:8000" }

function Send-Json {
    <# Envoie une requête HTTP avec un corps JSON en UTF-8 et renvoie le texte de la réponse. #>
    param(
        [Parameter(Mandatory = $true)][string]$Uri,
        [string]$Method = "GET",
        $Body = $null,
        [int]$TimeoutSec = 300
    )
    $params = @{ Uri = $Uri; Method = $Method; TimeoutSec = $TimeoutSec; UseBasicParsing = $true }
    if ($null -ne $Body) {
        if ($Body -is [string]) { $json = $Body } else { $json = $Body | ConvertTo-Json -Depth 10 -Compress }
        $params.Body = [System.Text.Encoding]::UTF8.GetBytes($json)
        $params.ContentType = "application/json; charset=utf-8"
    }
    $reponse = Invoke-WebRequest @params
    return [System.Text.Encoding]::UTF8.GetString($reponse.RawContentStream.ToArray())
}

function Get-Tp7Config {
    <# Lit LLM_BASE_URL et LLM_MODEL dans .env ; une variable de session l'emporte. #>
    $cfg = @{ LLM_BASE_URL = "http://localhost:11434/v1"; LLM_MODEL = "qwen2.5:3b" }
    if (Test-Path ".env") {
        foreach ($l in (Get-Content ".env" -Encoding UTF8)) {
            if ($l -match '^\s*(LLM_BASE_URL|LLM_MODEL)\s*=\s*(.+?)\s*$') { $cfg[$Matches[1]] = $Matches[2] }
        }
    }
    foreach ($nom in @("LLM_BASE_URL", "LLM_MODEL")) {
        $valeur = [Environment]::GetEnvironmentVariable($nom)
        if ($valeur) { $cfg[$nom] = $valeur }
    }
    return $cfg
}

function Test-Ollama {
    <# Liste les modèles présents sur le serveur Ollama. #>
    $cfg = Get-Tp7Config
    $r = Send-Json -Uri "$($cfg.LLM_BASE_URL.TrimEnd('/'))/models" | ConvertFrom-Json
    $r.data | Select-Object id
}

function Ask-Llm {
    <# Pose une question directement au modèle de langage (sans RAG). #>
    param(
        [Parameter(Mandatory = $true, Position = 0)][string]$Question,
        [string]$System = "Tu réponds en français, en une phrase."
    )
    $cfg = Get-Tp7Config
    $corps = @{
        model       = $cfg.LLM_MODEL
        temperature = 0
        messages    = @(@{ role = "system"; content = $System }, @{ role = "user"; content = $Question })
    }
    $debut = Get-Date
    $r = Send-Json -Uri "$($cfg.LLM_BASE_URL.TrimEnd('/'))/chat/completions" -Method POST -Body $corps | ConvertFrom-Json
    [pscustomobject]@{
        Reponse  = $r.choices[0].message.content
        Entree   = $r.usage.prompt_tokens
        Sortie   = $r.usage.completion_tokens
        Secondes = [math]::Round(((Get-Date) - $debut).TotalSeconds, 1)
    } | Format-List
}

function Get-RagStats {
    <# GET /v1/rag/stats : état de l'index vu par l'API. #>
    Send-Json -Uri "$script:Tp7Api/v1/rag/stats" | ConvertFrom-Json | Format-List
}

function Ask-Rag {
    <# POST /v1/rag/ask : réponse citée ou abstention. -Brut affiche le JSON complet. #>
    param(
        [Parameter(Mandatory = $true, Position = 0)][string]$Question,
        [string]$Tp,
        [int]$K = 4,
        [switch]$Brut
    )
    $corps = @{ question = $Question; k = $K }
    if ($Tp) { $corps.tp = $Tp }
    $texte = Send-Json -Uri "$script:Tp7Api/v1/rag/ask" -Method POST -Body $corps
    $r = $texte | ConvertFrom-Json
    if ($Brut) { return ($r | ConvertTo-Json -Depth 10) }
    Write-Host $r.answer.reponse
    $etat = "hors_corpus : {0}   confiance : {1}   llm_appele : {2}   latence : {3} s"
    Write-Host ($etat -f $r.answer.hors_corpus, $r.answer.confiance, $r.llm_appele, $r.latence_s)
    if ($r.citations_rejetees -gt 0) { Write-Host "citations rejetees : $($r.citations_rejetees)" }
    Write-Host "Citations :"
    foreach ($c in $r.answer.citations) { Write-Host ("  [{0} | {1}] {2}" -f $c.source, $c.section, $c.extrait) }
    Write-Host "Passages retrouves :"
    $r.sources | Select-Object source, section, score | Format-Table -AutoSize | Out-String -Width 200 | Write-Host
}

Write-Host "Fonctions du TP7 chargees : Ask-Llm, Ask-Rag, Get-RagStats, Test-Ollama, Send-Json"
