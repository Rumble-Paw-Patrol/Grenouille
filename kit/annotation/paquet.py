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
import secrets
import shutil
import sqlite3
from pathlib import Path

import pandas as pd
import soundfile as sf

from kit.core.locate import locate

PAGE = Path(__file__).with_name("web") / "poste.html"

# Taille d'un paquet, estimée avant de l'écrire (`estimated_size`) : le .zip pèse environ 1 octet
# par échantillon et par piste (FLAC 16 bits en base64, zippé ; mesuré : 0,995 sur le paquet
# « doutes » du 29/10/2026, 0,993 sur du bruit), le dossier laissé à côté 1,32 fois le .zip.
ZIP_BYTES_PER_SAMPLE = 1.0
FOLDER_RATIO = 1.32
# Plafond de cette estimation, en Mo (`selection.max_package_mb`, `paquet --taille-max`) : au-delà
# de toutes les files de Blanci (test_v1, 1 000 extraits de 30 s : 2 880 Mo), sous les 4 Go d'un
# .zip que tout ordinateur sait ouvrir.
MAX_PACKAGE_MB = 4000.0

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
   - pour juger sans les voir : les masquer (« Masquer les annotations de », à gauche). Ne rien
     tracer veut alors dire « rien entendu », et non que vous êtes d'accord avec moi ;
   - sinon, tracer ses propres intervalles (clic gauche + glisser) ;{cibles}
   - cliquer sur « Envoyer l'extrait » enregistre votre choix et passe à l'extrait suivant.
4. Au premier envoi, Chrome et Edge demandent le dossier où écrire vos réponses : choisir
   par exemple ce dossier-ci. Elles y sont réécrites après chaque extrait. Avec un autre
   navigateur, vos annotations et commentaires ne sont pas sauvegardés automatiquement :
   cliquez sur « Télécharger mes réponses » à la fin. Faites de même si la page dit que
   l'écriture dans le dossier est impossible.
5. À la fin, la page dit que c'est terminé et où est votre fichier (votre nom, le nom du
   détecteur, le nom du paquet, puis « _reponses.json ») : l'envoyer par mail à {author}.
"""


def listened_extracts(
    con: sqlite3.Connection,
    cfg: dict | None,
    queue: pd.DataFrame,
    files: dict[str, Path] | None = None,
) -> pd.DataFrame:
    """`queue` avec l'extrait écouté de chaque candidat (`workbench.listened_extent`, le même
    qu'au poste : S19 de l'audit de portabilité), colonnes `start_s` et `end_s`, un extrait
    par ligne (deux candidats d'un même enregistrement entier n'en font qu'un). Durée lue
    dans la base (`recordings.duration_s`), à défaut dans l'en-tête du fichier de `files`
    ({enregistrement : chemin}) ; une file sans colonne `source` est lue comme au poste
    (`workbench.DEFAULT_SOURCE`, « active » : l'enregistrement entier)."""
    from kit.annotation.workbench import (
        DEFAULT_SOURCE,
        audio_duration,
        listened_extent,
        max_extract_s,
    )

    if queue.empty:
        return queue.assign(start_s=pd.Series(dtype=float), end_s=pd.Series(dtype=float))
    ids = list(dict.fromkeys(queue["recording_id"]))
    durations = dict(
        con.execute(
            "SELECT recording_id, duration_s FROM recordings "
            f"WHERE recording_id IN ({', '.join('?' * len(ids))})",
            ids,
        ).fetchall()
    )
    for rid, path in (files or {}).items():
        if durations.get(rid) is None and path is not None:
            durations[rid] = audio_duration(path)
    longest = max_extract_s(cfg)
    extents = [
        listened_extent(
            getattr(row, "source", None) or DEFAULT_SOURCE,
            row.offset_s,
            row.dur_s,
            durations.get(row.recording_id),
            longest,
        )
        for row in queue.itertuples(index=False)
    ]
    out = queue.assign(start_s=[a for a, _ in extents], end_s=[b for _, b in extents])
    out = out[out["end_s"] > out["start_s"]]
    return out.drop_duplicates(["recording_id", "start_s", "end_s"]).reset_index(drop=True)


def max_package_mb(cfg: dict | None) -> float | None:
    """`selection.max_package_mb` du détecteur (défaut `MAX_PACKAGE_MB`), en Mo ; None : pas de
    plafond."""
    from kit.annotation.workbench import selection_limit

    return selection_limit(cfg, "max_package_mb", MAX_PACKAGE_MB)


def estimated_size(con: sqlite3.Connection, queue: pd.DataFrame) -> dict[str, float]:
    """Taille du paquet de `queue` (colonnes `start_s` et `end_s` de `listened_extracts`), d'après
    la base seule, sans lire l'audio : `audio_s` (secondes écoutées), `zip_mb` et `folder_mb`
    (Mo, `ZIP_BYTES_PER_SAMPLE` par échantillon et par piste, `FOLDER_RATIO`), `unknown`
    (extraits sans fréquence d'échantillonnage ou nombre de pistes en base : comptés dans
    `audio_s`, pas dans la taille)."""
    ids = list(dict.fromkeys(queue["recording_id"]))
    rates = {
        rid: (sample_rate or 0) * (channels or 0)
        for rid, sample_rate, channels in con.execute(
            "SELECT recording_id, sample_rate, channels FROM recordings "
            f"WHERE recording_id IN ({', '.join('?' * len(ids))})",
            ids,
        )
    }
    seconds = (queue["end_s"] - queue["start_s"]).astype(float)
    per_second = queue["recording_id"].map(rates).fillna(0).astype(float)
    zip_mb = float((seconds * per_second).sum()) * ZIP_BYTES_PER_SAMPLE / 1e6
    return {
        "audio_s": float(seconds.sum()),
        "zip_mb": zip_mb,
        "folder_mb": zip_mb * FOLDER_RATIO,
        "unknown": int((per_second == 0).sum()),
    }


def extracts_with_label(
    con: sqlite3.Connection,
    queue: pd.DataFrame,
    label: str,
    annotator: list[str] | None = None,
    cfg: dict | None = None,
) -> pd.DataFrame:
    """Candidats de `queue` dont le dernier envoi (de `annotator`, ou de n'importe qui) sur
    l'extrait écouté (`listened_extracts` : l'enregistrement entier hors file « plan », S19) a
    au moins un intervalle `label`."""
    from kit.annotation.workbench import extract_intervals

    if "start_s" not in queue or "end_s" not in queue:
        queue = listened_extracts(con, cfg, queue)
    keep = []
    for row in queue.itertuples(index=False):
        saved = extract_intervals(con, row.recording_id, row.start_s, row.end_s, annotator)
        keep.append(any(i[2] == label for ivs in saved.values() for i in ivs))
    return queue[keep].reset_index(drop=True)


def _flac(wav, sr: int) -> str:
    """Une piste en FLAC, en data: URL ; en WAV sous 3 kHz, que les navigateurs ne décodent pas
    et que la page lit elle-même (`viewer.py`, `LOW_RATE`, F67)."""
    out = io.BytesIO()
    if sr < 3000:
        sf.write(out, wav, sr, format="WAV", subtype="PCM_16")
        return "data:audio/wav;base64," + base64.b64encode(out.getvalue()).decode("ascii")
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
    labels_file: Path | None = None,
    targets: tuple[str, ...] | None = None,
) -> Path:
    """Écrit le paquet `out_root/<name>/` (voir le module) et `out_root/<name>.zip` ; renvoie
    le chemin du .zip. `queue` : recording_id, offset_s, dur_s (et source, reason ; start_s et
    end_s de `listened_extracts`, calculés s'ils manquent). `labels_file` : étiquettes et
    qualités du projet d'où vient la file (`projets.labels_file`, F53), celles du projet de
    départ par défaut. `targets` : cibles que cherche ce projet (`workbench.project_targets`) ;
    un sous-ensemble strict de celles du détecteur est rendu avec les réponses (colonne
    `searched`) et dit dans le LISEZ-MOI : ce que l'encadrant n'annote pas n'est pas un négatif
    des autres (S37). Refuse un paquet qui existe déjà et un enregistrement introuvable sur
    les disques branchés."""
    from kit.annotation.etiquettes import read_custom, read_set
    from kit.annotation.viewer import _page
    from kit.annotation.workbench import (
        CHANNELS,
        DEFAULT_SOURCE,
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
    from kit.core.heures import dataset_offsets, row_offsets
    from kit.inputs.labels import CONDITION_TAGS, TARGET_CODES, TARGET_INTERVAL_LABELS, target_of

    folder = out_root / name
    if folder.exists():
        raise FileExistsError(f"le paquet existe déjà : {folder}")
    ids = list(dict.fromkeys(queue["recording_id"]))
    recordings = pd.read_sql_query(
        "SELECT recording_id, path, site, mic_id, start_utc, dataset, sample_rate, duration_s "
        "FROM recordings "
        f"WHERE recording_id IN ({', '.join('?' * len(ids))})",
        con,
        params=ids,
    ).set_index("recording_id")
    renamed = cfg["audio"].get("renamed")
    raw = config_path(cfg, "raw")
    refused: list[Path] = []  # copies hors de paths.raw d'une autre f_e ou durée (S95)
    sources = {}
    for rid in ids:
        rec = recordings.loc[rid]
        known = tuple(None if pd.isna(rec[c]) else rec[c] for c in ("sample_rate", "duration_s"))
        sources[rid] = locate(str(rec["path"]), raw, [], renamed, known, refused)
    missing = [str(recordings.loc[r, "path"]) for r, s in sources.items() if s is None]
    if missing:
        raise FileNotFoundError(
            f"{len(missing)} enregistrements introuvables (disque débranché ?), dont {missing[0]}"
            + (
                f" ; {refused[0]} porte ce nom, sans la f_e ou la durée de l'inventaire : copie "
                "rééchantillonnée ou autre projet, pas envoyée"
                if refused
                else ""
            )
        )

    audio = folder / "donnees" / "audio"
    audio.mkdir(parents=True)
    # Heure locale au fuseau du jeu de chaque enregistrement (S53 de l'audit de portabilité).
    offsets = row_offsets(
        recordings["dataset"], cfg["recorder"]["filename_utc_offset_h"], dataset_offsets(cfg)
    )
    authors = ["Léonard", "L"] if author in ("Léonard", "L") else [author]
    band, bands = listening_band(cfg), label_bands(cfg)
    searched = [t for t in TARGET_CODES if t in set(targets or TARGET_CODES)]
    searched = searched if len(searched) < len(TARGET_CODES) else []
    items = []
    if "start_s" not in queue or "end_s" not in queue:
        queue = listened_extracts(con, cfg, queue, sources)
    for i, row in enumerate(queue.itertuples(index=False), start=1):
        # L'extrait écouté (`listened_extracts`), pas les seules secondes du candidat (S19) ;
        # borné à la durée du fichier (S22).
        rid, start, end = row.recording_id, float(row.start_s), float(row.end_s)
        dur = end - start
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
        proposed_by, proposal = next(((w, v) for w, v in mine.items() if v), (None, []))
        items.append(
            {
                "key": key,
                "audio": script,
                "recording_id": rid,
                "path": Path(str(rec["path"]).replace("\\", "/")).name,
                "site": rec["site"],
                "mic_id": rec["mic_id"],
                "start_utc": rec["start_utc"],
                "local_time": local_time(rec["start_utc"], offsets.loc[rid]),
                "offset_s": start,
                "dur_s": dur,
                # le candidat, repéré sous le spectrogramme
                "candidate": [float(row.offset_s), float(row.offset_s) + float(row.dur_s)],
                "channels": list(mic_names(str(sources[rid]))),  # gain de chaque micro
                "source": getattr(row, "source", None) or DEFAULT_SOURCE,
                "reason": getattr(row, "reason", None) or "",
                # intervalles de l'envoyeur, repris à l'envoi si rien n'est tracé (accord) ;
                # jamais affichés en plein : l'encadrant les voit en pointillés, sous le nom
                # `proposal_by` (clé de `others`) ; s'il masque ce nom, un envoi vide reste vide
                "proposal": [list(iv) for iv in proposal],
                "proposal_by": proposed_by,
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
        # Identité du paquet dans le navigateur de l'encadrant (S20, F54) : réponses, dossier
        # et intervalles en cours d'un autre paquet, ou d'un paquet refait sous ce nom, à part.
        "id": secrets.token_hex(6),
        "de": author,
        "message": message,
        "annotateurs": read_annotators(),
        "labels": [list(a) for a in INTERVAL_ANSWERS],
        # Plusieurs cibles : aucune étiquette implicite, tracer sans en avoir affiché une est
        # refusé (S33 ; sinon la fenêtre irait à la première cible de cibles.yaml).
        "choose_label": len(TARGET_CODES) > 1,
        "qualities": read_set(labels_file)["qualities"],
        # Cibles du détecteur : {étiquette : code de sa cible}, pour les colonnes n_<code>.
        "cibles": {label: target_of(label) for label in TARGET_INTERVAL_LABELS},
        # Cibles cherchées par le projet, vide : toutes (S37 ; colonne `searched`).
        "searched": searched,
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
        "custom": read_custom(labels_file),
        # Commentaire qui dit l'enregistrement inutilisable (S21) : le motif de l'import, sur
        # le texte de `labels.normalize`, pour que la page le dise avant l'envoi.
        "discard": CONDITION_TAGS["discard"].pattern,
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
            )
            + (
                f"\n   - cible(s) cherchée(s) dans ce paquet : {', '.join(searched)} seulement ;"
                if searched
                else ""
            ),
        ),
        encoding="utf-8",
    )
    return Path(shutil.make_archive(str(folder), "zip", out_root, name))
