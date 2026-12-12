<#
.SYNOPSIS
  Lance le tableau de bord de l'étude v2 en une commande : met à jour les données,
  démarre le serveur local et ouvre le navigateur.

.EXAMPLE
  .\lancer_dashboard.ps1                 # analyse complète + données + serveur (port 8050)
  .\lancer_dashboard.ps1 -Rapide         # données sans relancer l'analyse (quelques secondes)
  .\lancer_dashboard.ps1 -SansMaj        # serveur seul, données telles quelles
  .\lancer_dashboard.ps1 -Port 8060      # autre port
  .\lancer_dashboard.ps1 -SansNavigateur # ne pas ouvrir le navigateur
  Arrêt du serveur : Ctrl+C dans cette fenêtre.
#>
param(
    [int]$Port = 8050,
    [switch]$Rapide,
    [switch]$SansMaj,
    [switch]$SansNavigateur
)

$ErrorActionPreference = 'Stop'
$dashboard = $PSScriptRoot
$v2 = Split-Path $dashboard -Parent
$env:PYTHONUTF8 = '1'

# Interpréteur : l'environnement .venv du projet (python sur le PATH est souvent l'alias du Store)
$py = Join-Path $dashboard '..\..\..\..\..\.venv\Scripts\python.exe'
if (Test-Path $py) {
    $py = (Resolve-Path $py).Path
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $py = 'py'
} else {
    $py = 'python'
}

$url = "http://localhost:$Port/"

# Mise à jour des données
if (-not $SansMaj) {
    Write-Host "Mise à jour des données du tableau de bord..." -ForegroundColor Cyan
    $args_build = @((Join-Path $dashboard 'build_data.py'))
    if ($Rapide) { $args_build += '--no-analyze' }
    Push-Location $v2
    try {
        & $py @args_build
        if ($LASTEXITCODE -ne 0) { Write-Warning "La mise à jour a échoué : les données précédentes sont conservées." }
    } finally {
        Pop-Location
    }
}

if (-not (Test-Path (Join-Path $dashboard 'data.js'))) {
    Write-Error "dashboard\data.js est absent : relancez sans -SansMaj pour le générer."
}

# Serveur déjà actif sur ce port : on ouvre seulement le navigateur
$enCours = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($enCours) {
    Write-Host "Un serveur écoute déjà sur le port $Port : ouverture de $url" -ForegroundColor Yellow
    if (-not $SansNavigateur) { Start-Process $url }
    return
}

# Ouverture du navigateur une seconde après le démarrage du serveur
if (-not $SansNavigateur) {
    Start-Job -ScriptBlock { param($u) Start-Sleep -Seconds 1; Start-Process $u } -ArgumentList $url | Out-Null
}

Write-Host "Tableau de bord sur $url   (Ctrl+C pour arrêter)" -ForegroundColor Green
& $py -m http.server $Port --bind 127.0.0.1 --directory $dashboard
