"""Paquet d'écoute à envoyer à un encadrant qui n'a ni GitHub ni les disques (DECISIONS n° 205,
206) : une page web autonome, rien à installer.

    <nom>/
      Ouvrir le poste.html          double-clic : le poste s'ouvre dans le navigateur
      LISEZ-MOI.txt                 la marche à suivre, pour l'encadrant
      donnees/
        visualiseur.html            le visualiseur du poste (`viewer._page`), tel quel
        paquet.js                   la file, nos intervalles, les listes du poste
        audio/NNN.js                l'audio d'un extrait, une piste par micro, en FLAC

La page (`annotation/web/poste.html`) parle au visualiseur comme Streamlit. L'audio et les
données sont des scripts (`window.AUDIO`, `window.PAQUET`) : une page ouverte depuis le disque
ne peut pas lire un fichier par fetch, mais charge un script. L'audio est en data: URL, que le
visualiseur lit comme une adresse ordinaire.

Les réponses reviennent dans les CSV de `service.export_annotations` (mêmes colonnes, avec
`recording_id`), relus par `kit … import-labels`.
"""

from __future__ import annotations

import base64
import io
import json
import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import soundfile as sf

from kit.core.locate import locate

PAGE = Path(__file__).with_name("web") / "poste.html"

README = """Paquet d'écoute « {name} »
{line}

{message}

1. Dézipper le paquet (clic droit, « Extraire tout » : ne pas ouvrir la page depuis le zip,
   elle ne trouverait pas ses données), puis double-cliquer sur
   « Ouvrir le poste.html ». Il s'ouvre dans le navigateur : rien à installer et pas besoin
   d'internet. Chrome ou Edge de préférence (ils écrivent vos réponses directement dans un
   dossier).
2. En haut à gauche, « Annotateur » : s'identifier (ou « Ajouter quelqu'un… » si votre nom
   n'est pas dans la liste).
3. Il y a {n} extraits à écouter. Les intervalles que j'ai tracés sont en pointillés, à
   mon nom, en dessous du spectrogramme. Pour chaque extrait :
   - un avis : le champ « Commentaire » ;
   - si mes intervalles vous conviennent : ne rien tracer et cliquer sur « Envoyer l'extrait » ;
   - sinon, tracer ses propres intervalles (clic gauche + glisser) ;{cibles}
   - cliquer sur « Envoyer l'extrait » enregistre votre choix et passe à l'extrait suivant.
4. Au premier envoi, Chrome et Edge demandent le dossier où écrire vos réponses : choisir
   par exemple ce dossier-ci. Elles y sont réécrites après chaque extrait. Avec un autre
   navigateur, vos annotations et commentaires ne sont pas sauvegardés automatiquement :
   cliquez sur « Télécharger mes réponses » à la fin.
5. À la fin, la page dit que c'est terminé et où est votre fichier (votre nom suivi de
   « _reponses.json ») : l'envoyer par mail à {author}.
"""


def extracts_with_label(
    con: sqlite3.Connection, queue: pd.DataFrame, label: str, annotator: list[str] | None = None
) -> pd.DataFrame:
    """Candidats de `queue` dont le dernier envoi (de `annotator`, ou de n'importe qui) sur
    l'extrait [offset_s, offset_s + dur_s] a au moins un intervalle `label`."""
    from kit.annotation.workbench import extract_intervals

    keep = []
    for row in queue.itertuples(index=False):
        start, end = float(row.offset_s), float(row.offset_s) + float(row.dur_s)
        saved = extract_intervals(con, row.recording_id, start, end, annotator)
        keep.append(any(i[2] == label for ivs in saved.values() for i in ivs))
    return queue[keep].reset_index(drop=True)


def _flac(wav, sr: int) -> str:
    """Une piste en FLAC, en data: URL."""
    out = io.BytesIO()
    sf.write(out, wav, sr, format="FLAC", subtype="PCM_16")
    return "data:audio/flac;base64," + base64.b64encode(out.getvalue()).decode("ascii")


def _tracks(path: Path, start: float, dur: float) -> list[str]:
    """Une piste par micro de l'extrait [start, start + dur] : toutes celles du fichier (B28 :
    4 pistes d'une antenne d'hydrophones), une seule pour un mono, comme le poste."""
    with sf.SoundFile(path) as f:
        sr = f.samplerate
        f.seek(round(start * sr))
        wav = f.read(round(dur * sr), dtype="int16", always_2d=True)
    return [_flac(wav[:, c], sr) for c in range(wav.shape[1])]


def build_package(
    con: sqlite3.Connection,
    cfg: dict,
    queue: pd.DataFrame,
    name: str,
    author: str,
    out_root: Path,
    message: str = "",
) -> Path:
    """Écrit le paquet `out_root/<name>/` (voir le module) et `out_root/<name>.zip` ; renvoie
    le chemin du .zip. `queue` : recording_id, offset_s, dur_s (et source, reason). Refuse un
    paquet qui existe déjà et un enregistrement introuvable sur les disques branchés."""
    from kit.annotation.etiquettes import read_custom
    from kit.annotation.viewer import _page
    from kit.annotation.workbench import (
        CHANNELS,
        INTERVAL_ANSWERS,
        color_floor_hz,
        default_track,
        extract_comments,
        extract_intervals,
        label_bands,
        listening_band,
        local_time,
        mic_name,
        mic_names,
        read_annotators,
        view_top_hz,
    )
    from kit.core import detecteurs
    from kit.core.config import config_path
    from kit.inputs.labels import QUALITIES, TARGET_CODES, TARGET_INTERVAL_LABELS, target_of

    folder = out_root / name
    if folder.exists():
        raise FileExistsError(f"le paquet existe déjà : {folder}")
    ids = list(dict.fromkeys(queue["recording_id"]))
    recordings = pd.read_sql_query(
        "SELECT recording_id, path, site, mic_id, start_utc FROM recordings "
        f"WHERE recording_id IN ({', '.join('?' * len(ids))})",
        con,
        params=ids,
    ).set_index("recording_id")
    renamed = cfg["audio"].get("renamed")
    sources = {
        rid: locate(str(recordings.loc[rid, "path"]), config_path(cfg, "raw"), [], renamed)
        for rid in ids
    }
    missing = [str(recordings.loc[r, "path"]) for r, s in sources.items() if s is None]
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} enregistrements introuvables (disque débranché ?), dont {missing[0]}"
        )

    audio = folder / "donnees" / "audio"
    audio.mkdir(parents=True)
    offset_h = cfg["recorder"]["filename_utc_offset_h"]
    authors = ["Léonard", "L"] if author in ("Léonard", "L") else [author]
    band, bands = listening_band(cfg), label_bands(cfg)
    items = []
    for i, row in enumerate(queue.itertuples(index=False), start=1):
        rid, start, dur = row.recording_id, float(row.offset_s), float(row.dur_s)
        rec = recordings.loc[rid]
        key = f"{rid}:{start:.2f}:{start + dur:.2f}"
        script = f"{i:03d}.js"
        tracks = json.dumps(_tracks(sources[rid], start, dur))
        (audio / script).write_text(
            f"window.AUDIO = window.AUDIO || {{}};\nwindow.AUDIO[{json.dumps(key)}] = {tracks};\n",
            encoding="utf-8",
        )
        others = extract_intervals(con, rid, start, start + dur)
        mine = extract_intervals(con, rid, start, start + dur, authors)
        items.append(
            {
                "key": key,
                "audio": script,
                "recording_id": rid,
                "path": Path(str(rec["path"]).replace("\\", "/")).name,
                "site": rec["site"],
                "mic_id": rec["mic_id"],
                "start_utc": rec["start_utc"],
                "local_time": local_time(rec["start_utc"], offset_h),
                "offset_s": start,
                "dur_s": dur,
                "channels": list(mic_names(str(sources[rid]))),  # gain de chaque micro
                "source": getattr(row, "source", None) or "plan",
                "reason": getattr(row, "reason", None) or "",
                # intervalles de l'encadrant, repris à l'envoi si rien n'est tracé (accord) ;
                # jamais affichés en plein : l'encadrant les voit en pointillés
                "proposal": [list(iv) for iv in next((v for v in mine.values() if v), [])],
                "others": {
                    (who or "(sans nom)"): [list(iv) for iv in ivs] for who, ivs in others.items()
                },
                # commentaires déjà laissés, de tous : la page masque comme les intervalles
                "comments": [
                    dict(c, who=c["who"] or "(sans nom)")
                    for c in extract_comments(con, rid, start, start + dur)
                ],
            }
        )
    package = {
        "nom": name,
        "de": author,
        "message": message,
        "annotateurs": read_annotators(),
        "labels": [list(a) for a in INTERVAL_ANSWERS],
        # Plusieurs cibles : aucune étiquette implicite, tracer sans en avoir affiché une est
        # refusé (S33 ; sinon la fenêtre irait à la première cible de cibles.yaml).
        "choose_label": len(TARGET_CODES) > 1,
        "qualities": list(QUALITIES),
        # Cibles du détecteur : {étiquette : code de sa cible}, pour les colonnes n_<code>.
        "cibles": {label: target_of(label) for label in TARGET_INTERVAL_LABELS},
        # noms par défaut des micros (B28 : autant que le fichier qui en a le plus)
        "channels": [
            mic_name(c) for c in range(max([len(CHANNELS), *(len(i["channels"]) for i in items)]))
        ],
        # piste d'ouverture : `audio.channel` (B28, S61 : la piste 2 d'un 4 pistes)
        "channel": default_track(cfg["audio"]["channel"]),
        # Bandes des cibles du détecteur (`workbench.listening_band`, `label_bands`) : A. blanci,
        # 4,4–5,5 kHz et la vue 0–10 kHz d'avant le template ; une cible plus haute monte la vue,
        # une plus basse descend le calage des couleurs.
        "band": [float(f) for f in band],
        "bands": {k: [float(f) for f in v] for k, v in bands.items()},
        "fview": view_top_hz([band, *bands.values()]),
        "fcolor": color_floor_hz([band, *bands.values()]),
        # Le visualiseur retient le passe-bande réglé sous ce nom (`viewer_args`, `detector`).
        "detector": detecteurs.detector_name(),
        "custom": read_custom(),
        "items": items,
    }
    (folder / "donnees" / "paquet.js").write_text(
        "window.PAQUET = " + json.dumps(package, ensure_ascii=False, indent=1) + ";\n",
        encoding="utf-8",
    )
    (folder / "donnees" / "visualiseur.html").write_text(_page(), encoding="utf-8")
    shutil.copyfile(PAGE, folder / "Ouvrir le poste.html")
    (folder / "LISEZ-MOI.txt").write_text(
        README.format(
            name=name,
            author=author,
            line="=" * (len(name) + 20),
            message=message or "Merci pour votre écoute !",
            n=len(items),
            cibles=(
                f"\n   - plusieurs cibles ({', '.join(TARGET_CODES)}) : afficher d'abord "
                "l'étiquette de ce que vous entendez (crayon ✎ à côté de « Étiquette »), sinon "
                "la fenêtre est refusée ;"
                if len(TARGET_CODES) > 1
                else ""
            ),
        ),
        encoding="utf-8",
    )
    return Path(shutil.make_archive(str(folder), "zip", out_root, name))
