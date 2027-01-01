# Décode en WAV les sons M4A d'iNaturalist déjà téléchargés pour le kwata, avec le décodeur de
# Windows (Media Foundation) : ni ffmpeg ni téléchargement. Lecture seule de la source ; les WAV
# vont dans -Sortie (rapports/, jamais versionné). Un fichier déjà décodé est sauté.
#   powershell -File scripts/etude_kwata/decoder_m4a.ps1 -Source F:\data\external\kwata -Sortie <abs>
param([Parameter(Mandatory)][string]$Source, [Parameter(Mandatory)][string]$Sortie)
$ErrorActionPreference = 'Stop'
if (-not (Test-Path -LiteralPath $Sortie)) { throw "dossier de sortie absent : $Sortie" }
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$ext = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 }
$attendre = ($ext | Where-Object { $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
$progres = ($ext | Where-Object {
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncActionWithProgress`1' })[0]
function Wait-Operation($operation, $type) {
    $tache = $attendre.MakeGenericMethod($type).Invoke($null, @($operation))
    if (-not $tache.Wait(60000)) { throw 'délai dépassé' }
    $tache.Result
}
$fichier = [Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
$dossier = [Windows.Storage.StorageFolder, Windows.Storage, ContentType = WindowsRuntime]
$null = [Windows.Media.Transcoding.MediaTranscoder, Windows.Media.Transcoding, ContentType = WindowsRuntime]
$null = [Windows.Media.MediaProperties.MediaEncodingProfile, Windows.Media.MediaProperties, ContentType = WindowsRuntime]
$cible = Wait-Operation ($dossier::GetFolderFromPathAsync($Sortie)) $dossier
$faits = 0; $echecs = 0
foreach ($f in Get-ChildItem -LiteralPath $Source -Recurse -Filter *.m4a) {
    $nom = $f.BaseName + '.wav'
    if (Test-Path -LiteralPath (Join-Path $Sortie $nom)) { continue }
    try {
        $src = Wait-Operation ($fichier::GetFileFromPathAsync($f.FullName)) $fichier
        $dst = Wait-Operation ($cible.CreateFileAsync($nom + '.tmp',
            [Windows.Storage.CreationCollisionOption]::ReplaceExisting)) $fichier
        $profil = [Windows.Media.MediaProperties.MediaEncodingProfile]::CreateWav(
            [Windows.Media.MediaProperties.AudioEncodingQuality]::High)
        $t = New-Object Windows.Media.Transcoding.MediaTranscoder
        $p = Wait-Operation ($t.PrepareFileTranscodeAsync($src, $dst, $profil)) ([Windows.Media.Transcoding.PrepareTranscodeResult])
        if (-not $p.CanTranscode) { throw "illisible : $($p.FailureReason)" }
        $tache = $progres.MakeGenericMethod([double]).Invoke($null, @($p.TranscodeAsync()))
        if (-not $tache.Wait(120000)) { throw 'délai dépassé' }
        Rename-Item -LiteralPath (Join-Path $Sortie ($nom + '.tmp')) -NewName $nom
        $faits++
    } catch { $echecs++; Write-Output "échec : $($f.Name) ($($_.Exception.Message))" }
}
Write-Output "décodés : $faits ; échecs : $echecs"
