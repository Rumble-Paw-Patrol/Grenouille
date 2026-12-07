# Logits de Perch 2.0 pour les cibles tirs, pluie et kwata (logits_perch_v2.py) sur tout le corpus du stock perch_v2, dans un ordre aléatoire figé : relance le calcul jusqu'à la fin, ce qui est fait est sauté. Empêche la mise en veille ; priorité basse, pour que l'encodage BirdNET passe d'abord.
# Usage : logits_perch_v2.ps1 [-Code <copie figée du dépôt>] [-Appareil ov-gpu|ort-cpu|ov-cpu] [-Fils 4]
#   -Code : copie figée (git archive <commit> plus detecteurs\Blanci\local.yaml), pour qu'un calcul de plusieurs jours ne change pas avec le dossier de travail ; sorties toujours dans le dépôt : data\logits\perch_v2-bacpipe1.3.5\, rapports\logits_perch_v2.log
# Sortie : code 0 si le calcul est allé au bout, 1 après 3 échecs rapides (dont un disque débranché : le script s'arrête plutôt que de trouer l'échantillon).
param([string]$Code, [string]$Appareil = 'ov-gpu', [int]$Fils = 4)
Add-Type -Namespace Win -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint f);'
[void][Win.Power]::SetThreadExecutionState([uint32]2147483651)  # 0x80000003 : système + écran, contre la veille moderne
(Get-Process -Id $PID).PriorityClass = 'BelowNormal'  # hérité par python
$repo = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$src = if ($Code) { $Code } else { $repo }
$python = Join-Path $repo '.venv\Scripts\python.exe'
$env:PYTHONPATH = $src
$log = Join-Path $repo 'rapports\encodage.log'
function Note($m) { "{0:yyyy-MM-dd HH:mm} {1}" -f (Get-Date), $m | Add-Content $log -Encoding utf8 }
$options = @(
  (Join-Path $src 'scripts\encodage\logits_perch_v2.py'),
  '--config', (Join-Path $src 'detecteurs\Blanci\local.yaml'),
  '--cache', (Join-Path $repo 'data\models\perch_v2_logits'),
  '--sortie', (Join-Path $repo 'data\logits\perch_v2-bacpipe1.3.5'),
  '--journal', (Join-Path $repo 'rapports\logits_perch_v2.log'),
  '--appareil', $Appareil, '--fils', $Fils
)
$echecs = 0
while ($true) {
  $debut = Get-Date
  Note "logits perch_v2 : début ($Appareil, $Fils fils)"
  & $python @options *>> (Join-Path $repo 'rapports\logits_perch_v2.sortie.log')
  $code = $LASTEXITCODE
  Note "logits perch_v2 : fin (code $code)"
  if ($code -eq 0) { exit 0 }
  if (((Get-Date) - $debut).TotalMinutes -lt 10) { $echecs++ } else { $echecs = 0 }
  if ($echecs -ge 3) { Note "logits perch_v2 : abandon (3 échecs rapides)"; exit 1 }
  Start-Sleep 30
}
