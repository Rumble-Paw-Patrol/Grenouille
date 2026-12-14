"""Sons d'A. blanci déposés sur faune-guyane.fr par des collègues : téléchargement, conversion en
WAV sous la racine audio de Blanci, fiche des observations.

Le site ne propose pas de bouton de téléchargement : le lecteur d'une observation appelle
`index.php?m_id=1351&content=waveform&…`, qui renvoie le fichier audio lui-même (MP3). Les
trois paramètres se lisent dans l'adresse du sonagramme
(`…/<site_name>/<date_path>/vsound/<fichier>.png`).
Recherche d'origine (11/12/2026) : espèce 16028, Guyane, observations « avec sons » ; 10 sons.
Accord des auteurs donné à Léonard le 11/12/2026.

L'inventaire du kit ne lit que le WAV et le FLAC (`kit/inputs/ingest.AUDIO_SUFFIXES`) : chaque
MP3 passe par le convertisseur du kit (`kit/inputs/convertir.py`), qui écrit un WAV 16 bits,
même fréquence, mêmes pistes, avec l'origine du son dans son en-tête ; l'inventaire pose alors
le drapeau `lossy_source`. Ici plutôt que `kit blanci convertir`, parce que les WAV sont rangés
par site et pas à plat comme les MP3. La conversion ne perd rien de plus, mais ne rend pas ce
que le MP3 a retiré (surtout au-dessus de 16 kHz ; le chant est vers 4,4–5,5 kHz). Les sons
n'ont pas d'heure : `start_utc` reste vide.

    KIT_DETECTEUR=blanci uv run python scripts/faune_guyane/recuperer.py \
        --mp3 data/faune-guyane/blanci --raw E:/

Puis, site par site (le site ne se lit pas dans l'arborescence hors de <racine>/<jeu>), dans
le jeu `reference` (inventoriés le 11/12/2026 sous `faune_guyane`, puis versés dans `reference`
le même jour, à la demande de Léonard ; `--force` pour un WAV déjà inventorié et refait) :

    uv run kit blanci ingest --dataset reference --site Molokoi \
        E:/audio/reference/faune_guyane/Molokoi
"""

from __future__ import annotations

import argparse
import csv
import urllib.request
from pathlib import Path

import soundfile as sf

PLAYER = (
    "https://www.faune-guyane.fr/index.php?m_id=1351&content=waveform&site_name={site_name}"
    "&date_path={date_path}&file_no_extension={file}&backlink=skip"
)
FOLDER = "reference/faune_guyane"  # dossier des WAV sous <racine>/audio/

# (n° d'observation, auteur, date, site du projet, lieu, remarque, site_name, date_path, fichier)
OBSERVATIONS = [
    ("166369", "Sophie Mear", "2025-10-07", "Mataroni",
     "Riv. Mataroni - confluence Crique Trou Cochon / Régina",
     "suivi ONF / transect 2 / crique 1D / ab05 / mâle chantant plus éloigné de la crique",
     "data.biolovision.net", "2025-10", "13-1759847908995-10155853-1008"),
    ("166217", "Romane Leseur", "2025-10-06", "Mataroni",
     "Riv. Mataroni - confluence Crique Trou Cochon / Régina",
     "suivi ONF / transect 1 / crique 1D / ab02 / mâle chantant 2 m au-dessus de la crique",
     "data.biolovision.net", "2025-10", "12-1759770930996-08151035-3321"),
    ("166218", "Romane Leseur", "2025-10-06", "Mataroni",
     "Riv. Mataroni - confluence Crique Trou Cochon / Régina",
     "suivi ONF / transect 1 / crique 1D / ab02 / mâle chantant 2 m au-dessus de la crique",
     "data.biolovision.net", "2025-10", "12-1759771198499-08151039-4184"),
    ("152643", "Elodie Courtois", "2025-03-07", "Molokoi",
     "Molokoï - confluence deux criques / Roura", "2 mâles adultes entendus",
     "www.faune-guyane.fr", "2025-03", "306-09153541-1816"),
    ("119884", "Elodie Courtois", "2023-11-15", "Molokoi",
     "Molokoï - carbets / Roura", "2 mâles adultes entendus",
     "www.faune-guyane.fr", "2023-11", "306-17072339-1974"),
    ("96757", "Augustin Bussac", "2023-01-01", "Molokoi",
     "Molokoï - croisement sentier X piste de secours / Roura", "1 entendu",
     "www.faune-guyane.fr", "2023-01", "1095-1167313-8523"),
    ("96756", "Augustin Bussac", "2022-12-31", "Molokoi",
     "Molokoï - confluence deux criques / Roura",
     "dans un cours d'eau annexe de la crique principale",
     "www.faune-guyane.fr", "2023-01", "1095-1167490-1405"),
    ("96297", "Augustin Bussac", "2022-11-19", "Molokoi",
     "Molokoï - confluence deux criques / Roura", "5 individus, 1 entendu",
     "www.faune-guyane.fr", "2022-12", "1095-1141960-1723"),
    ("89963", "Hugo Reizine", "2022-03-12", "Molokoi",
     "Molokoï - confluence deux criques / Roura", "3 mâles chanteurs",
     "www.faune-guyane.fr", "2022-09", "51-998206-6786"),
    ("28646", "Christian Marty", "2018-06-15", "Kaw",
     "Marais de Kaw - crique Patawa / Régina", "environ 5 individus",
     "www.faune-guyane.fr", "2018-06", "56-524688-8464"),
]


def stem(obs: tuple) -> str:
    """`<date>_<Auteur>_<n° d'observation>` : sans heure, le nom ne suit pas le motif Song Meter."""
    return f"{obs[2]}_{obs[1].replace(' ', '')}_{obs[0]}"


def download(obs: tuple, folder: Path) -> Path:
    """MP3 de l'observation dans `folder`, téléchargé s'il n'y est pas déjà."""
    out = folder / f"{stem(obs)}.mp3"
    if not out.exists():
        url = PLAYER.format(site_name=obs[6], date_path=obs[7], file=obs[8])
        request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(request, timeout=60) as response:
            out.write_bytes(response.read())
    return out


def to_wav(mp3: Path, wav: Path, force: bool = False) -> sf._SoundFileInfo:
    """WAV du convertisseur du kit (`kit.inputs.convertir.convert_file` : 16 bits, même
    fréquence et mêmes pistes, origine dans l'en-tête, drapeau `lossy_source` à l'inventaire) ;
    un WAV déjà converti n'est pas refait, sauf `force`. Un WAV sans l'en-tête du convertisseur
    (écrit avant le 11/12/2026, sans lui) est refait."""
    from kit.inputs.convertir import convert_file, parse_conversion
    from kit.inputs.ingest import read_wav_comment

    if force or not wav.exists() or parse_conversion(read_wav_comment(wav)) is None:
        convert_file(mp3, wav)
    return sf.info(wav)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--mp3", type=Path, required=True, help="dossier des MP3 téléchargés")
    parser.add_argument("--raw", type=Path, required=True, help="racine audio (paths.raw)")
    args = parser.parse_args()
    args.mp3.mkdir(parents=True, exist_ok=True)
    rows = []
    for obs in OBSERVATIONS:
        mp3 = download(obs, args.mp3)
        rel = Path("audio") / FOLDER / obs[3] / f"{stem(obs)}.wav"
        info = to_wav(mp3, args.raw / rel)
        rows.append({
            "fichier": rel.as_posix(), "observation": obs[0], "auteur": obs[1],
            "date": obs[2], "site": obs[3], "lieu": obs[4], "remarque": obs[5],
            "duree_s": round(info.duration, 2), "frequence_hz": info.samplerate,
            "pistes": info.channels, "source": PLAYER.format(
                site_name=obs[6], date_path=obs[7], file=obs[8]),
        })
        print(f"{rel.as_posix()} : {info.duration:.1f} s, {info.samplerate} Hz, "
              f"{info.channels} piste(s)")
    for folder in (args.mp3, args.raw / "audio" / FOLDER):
        with (folder / "observations.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
