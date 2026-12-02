# BirdNET+ V3.0.1 final (stock birdnet_v3_0-3.0.1), embeddings seulement : d'abord les enregistrements annotés (rapports\encodage_pistes\extraits_annotes.csv, écrit par file_pistes.py), puis tout le corpus gardé par les drapeaux ; chaque piste suit la règle (blanci/embedding/channels.py). Ce qui est fait est sauté.
# Disques BLANCI_2023-24 et BLANCI_2025-26 branchés. Usage : encode_birdnet_v3_0.ps1 [-Code <copie figée du dépôt>]
param([string]$Code)
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$modele = Join-Path $PSScriptRoot 'encode_modele.ps1'
$annotes = Join-Path $repo 'rapports\encodage_pistes\extraits_annotes.csv'
if (-not (Test-Path $annotes)) { throw "liste absente : $annotes (lancer file_pistes.py)" }
foreach ($liste in $annotes, $null) {
  $etape = @{ Encoder = 'birdnet_v3_0'; Code = $Code }
  if ($liste) { $etape.Recordings = $liste }
  & $modele @etape
  if ($LASTEXITCODE -ne 0) { throw "birdnet_v3_0 : abandon, voir rapports\embed_birdnet_v3_0.log" }
}
