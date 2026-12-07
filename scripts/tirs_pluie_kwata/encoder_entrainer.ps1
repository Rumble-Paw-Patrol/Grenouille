# Encodage et entraînement d'un projet tirs, pluie ou kwata sur ses jeux annotés (à lancer à la main) : 1) le clic 2 du détecteur, `kit <Projet> pipeline encodage tetes` (encodage des fichiers annotés par les encodeurs de pipeline.encoders, benchmark des têtes, entraînement de la logistique) ; 2) les logits de Perch 2.0 sur toutes les fenêtres de son stock Perch (logits_perch_v2.py --pas 2.5), le concurrent sans entraînement. Empêche la mise en veille. Ensuite, Claude lance la comparaison (comparer.py).
# Usage, depuis la racine du dépôt :
#   powershell -ExecutionPolicy Bypass -File scripts\tirs_pluie_kwata\encoder_entrainer.ps1 -Projet Rain
#   -Projet : Rain, Gunshot, Kwata, ou Tous (les trois, dans cet ordre) ; -Appareil : ov-gpu (défaut, Iris Xe) ou ort-cpu pour les logits
# Journal : <données du projet>\data\reports\pipeline.md (clic 2) et logits_perch_v2.log ; résumé dans rapports\tirs_pluie_kwata.log
# Sortie : 0 si tout est passé, 1 sinon (une étape qui échoue n'arrête pas les suivantes).
param([Parameter(Mandatory = $true)][ValidateSet('Rain', 'Gunshot', 'Kwata', 'Tous')][string]$Projet, [string]$Appareil = 'ov-gpu')
Add-Type -Namespace Win -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win.Power]::SetThreadExecutionState([uint32]2147483651)  # 0x80000003 : système + écran
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
Set-Location $repo
$log = Join-Path $repo 'rapports\tirs_pluie_kwata.log'
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null
function Note($m) { $l = "{0:yyyy-MM-dd HH:mm} {1}" -f (Get-Date), $m; Write-Host $l; $l | Add-Content $log -Encoding utf8 }
$projets = if ($Projet -eq 'Tous') { @('Rain', 'Gunshot', 'Kwata') } else { @($Projet) }
$echec = $false
foreach ($p in $projets) {
  Note "$p : clic 2 (encodage, benchmark et entraînement des têtes)"
  & uv run kit $p pipeline encodage tetes
  if ($LASTEXITCODE -ne 0) { $echec = $true; Note "$p : clic 2 en échec (code $LASTEXITCODE), voir data\reports\pipeline.md du projet" }
  else { Note "$p : clic 2 terminé" }
  Note "$p : logits de Perch 2.0 sur toutes les fenêtres du stock ($Appareil)"
  & uv run python scripts\encodage\logits_perch_v2.py --detecteur $p --pas 2.5 --appareil $Appareil
  if ($LASTEXITCODE -ne 0) { $echec = $true; Note "$p : logits en échec (code $LASTEXITCODE)" }
  else { Note "$p : logits terminés" }
}
Note "fin ($Projet) : $(if ($echec) { 'avec des échecs' } else { 'tout est passé' })"
if ($echec) { exit 1 } else { exit 0 }
