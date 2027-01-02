"""Extraction des embeddings : enregistrements → grille → encodeur → stock Parquet (§4).

Reprenable : un enregistrement déjà présent dans sa partition est sauté ; le stock est écrit
tous les `flush_every` enregistrements, la base après chaque enregistrement (le verrou
d'écriture n'est pas gardé, le poste d'annotation écrit pendant un encodage). L'audio lu sert
aussi au contrôle qualité (drapeaux audio) des enregistrements qui ne l'ont pas encore eu :
un enregistrement silencieux ou au son étouffé est alors écarté avant d'être encodé. Le débit
mesuré (fenêtres/s, facteur temps réel) est enregistré dans la table models : c'est la colonne
« vitesse » du benchmark (§2).

La lecture, le rééchantillonnage et la découpe de l'enregistrement suivant se font dans un fil
à part pendant que l'encodeur traite le courant (`core.ahead`). `kit … qc` fait le contrôle
audio d'avance, pour tout le corpus (`inputs.qc.check_recordings`) : il ne reste alors ici
que la lecture et l'encodeur. Les débuts de notes ne se calculent pas ici : c'est du traitement
du signal (`kit … onsets`, `heads/signal_processing.py`, DECISIONS n° 178).
"""

from __future__ import annotations

import json
import sqlite3
import sys
import unicodedata
from collections.abc import Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from time import perf_counter
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf

from kit.core.ahead import ahead as read_ahead
from kit.core.audio import (
    MissingTrack,
    cut_windows,
    invalid_fraction,
    load_audio,
    load_slice,
    resample,
)
from kit.core.db import utc_now, window_id_for
from kit.core.heures import in_hours, local_hours, row_offsets, whole_day  # noqa: F401
from kit.core.locate import RecordingFinder
from kit.embedding.channels import (
    MUFFLED_0_CHANNEL,
    annotation_channels,
    channel_key,
    channel_rules,
    check_stock_channels,
    recording_channel,
)
from kit.embedding.encoders.base import Encoder, stock_id
from kit.embedding.grid import hop_for_overlap, overlap_of, window_grid
from kit.embedding.store import GATED, PART_MARK, EmbeddingStore, stock_lock
from kit.heads.signal_processing import (
    Upstream,
    gate_values,
    load_onsets,
    recording_onsets,
)
from kit.inputs.qc import (
    EXCLUDING_FLAGS,
    apply_audio_flags,
    audio_qc,
    excluding_flags,
    is_excluded,
    merge_audio_flags,
    muffled_hf_hz,
    parse_flags,
    positive_recordings,
    qc_flags,
    qc_indices,
    stream_indices,
)


@dataclass
class EmbedReport:
    encoder_id: str
    recordings: int = 0
    skipped: int = 0
    windows: int = 0
    audio_s: float = 0.0
    encode_s: float = 0.0
    errors: int = 0  # fichiers non lus : introuvables (`not_found`) et illisibles
    # Parmi `errors`, les fichiers introuvables : ni sous paths.raw ni sur un autre disque
    not_found: int = 0
    # S67 : piste réglée (règle, `audio.channel`, piste écoutée) que le fichier n'a pas : ni
    # illisible ni encodé, compté à part ; `kit … embed` sort alors en erreur
    missing_track: int = 0
    missing_examples: list[str] = field(default_factory=list)
    # B37 : passe-bande en amont impossible à la f_e du fichier (borne basse au-dessus de
    # f_e / 2) : le fichier ne contient pas la bande ; écarté et compté, pas une erreur
    beyond_band: int = 0
    beyond_examples: list[str] = field(default_factory=list)
    # S71 : sans jeu ou sans site (inventoriés à plat avant le lot 8) : le groupement par (jeu,
    # site, mois) les écarterait sans le dire ; comptés, jamais encodés
    no_site: int = 0
    no_site_examples: list[str] = field(default_factory=list)
    # B9 : mémoire insuffisante pour lire ou découper un enregistrement (fichier très long) :
    # ni illisible ni encodé, compté à part ; `kit … embed` sort alors en erreur
    memory: int = 0
    memory_examples: list[str] = field(default_factory=list)
    ahead: int = 0  # enregistrements lus d'avance, réduit pour les longs fichiers (B9)
    # S112 : enregistrements déjà dans le stock sans les logits des `logit_classes` demandées
    # (classes ajoutées après leur encodage) : la reprise ne les réencode pas
    logits_missing: dict[str, int] = field(default_factory=dict)
    # S112 : enregistrements du stock dont ce passage a rangé les logits seuls (`logits_only`)
    logits_filled: int = 0
    qc_checked: int = 0  # contrôle audio fait pendant ce passage
    qc_excluded: int = 0  # écartés par ce contrôle (silencieux ; son étouffé : voir plus bas)
    # S92 : déjà encodés dans une autre partition du stock (mois ou site changé depuis, ex.
    # filename_utc_offset_h corrigé puis `ingest --force`) : ni réencodés ni comptés deux fois
    elsewhere: int = 0
    elsewhere_examples: list[str] = field(default_factory=list)
    # S95 : lus hors de paths.raw (copie sur un autre disque, contrôlée : f_e et durée)
    outside_raw: int = 0
    gated: int = 0  # fenêtres arrêtées par les portes du seuillage en amont (non encodées)
    wall_s: float = 0.0  # durée réelle du passage, lecture et écriture comprises

    @property
    def windows_per_s(self) -> float:
        return self.windows / self.encode_s if self.encode_s else float("nan")

    @property
    def realtime_factor(self) -> float:
        return self.audio_s / self.encode_s if self.encode_s else float("nan")


def select_recordings(
    con: sqlite3.Connection,
    dataset: str | None = None,
    site: str | None = None,
    peak_hours: list[list[int]] | None = None,
    utc_offset_h: float | None = None,
    exclude_flags: tuple[str, ...] = EXCLUDING_FLAGS,
    dataset_offsets: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Enregistrements à encoder, filtrés par jeu, site, heures de pic locales et drapeaux QC.

    Un enregistrement signalé (`exclude_flags` : `qc.excluding_flags(cfg)` du détecteur, défaut
    `EXCLUDING_FLAGS`, ceux d'A. blanci) n'est jamais encodé : il ne peut donc devenir ni
    candidat de file de vérification, ni score. Le fichier, lui, n'est pas
    touché. Exception : un enregistrement où une cible a été entendue est toujours gardé.
    `utc_offset_h` (`recorder.filename_utc_offset_h`) : obligatoire avec `peak_hours`.
    Des heures de pic qui couvrent toute la journée ([[0, 24]], le défaut) ne filtrent rien :
    un enregistrement sans heure (`start_utc` vide, clip d'un jeu public) est gardé. Avec de
    vraies plages, il est écarté (son heure est inconnue) : `undated_count` les compte.
    Plages : `core.heures.in_hours` (une plage `[19, 5]` passe minuit, bornes décimales).
    `dataset_offsets` (`recorder.dataset_utc_offset_h`) : décalage du site par jeu, qui
    l'emporte sur `utc_offset_h` pour les enregistrements de ces jeux.
    """
    df = pd.read_sql_query("SELECT * FROM recordings ORDER BY path", con)
    if dataset:  # S106 : comparés en Unicode NFC (dossier créé sous macOS en NFD)
        df = df[df["dataset"].map(_nfc) == _nfc(dataset)]
    if site:
        df = df[df["site"].map(lambda s: _nfc(s).lower()) == _nfc(site).lower()]
    if peak_hours and not whole_day(peak_hours):
        if utc_offset_h is None:
            raise ValueError("heures de pic sans décalage horaire (recorder.filename_utc_offset_h)")
        offsets = row_offsets(df["dataset"], utc_offset_h, dataset_offsets)
        df = df[in_hours(local_hours(df["start_utc"], offsets), peak_hours)]
    bad = df["qc_flags"].map(lambda q: is_excluded(q, exclude_flags))
    bad &= ~df["recording_id"].isin(positive_recordings(con, heard_only=True))
    return df[~bad].reset_index(drop=True)


def _nfc(value: Any) -> str:
    """`str(value)` en Unicode NFC (vide pour None)."""
    return unicodedata.normalize("NFC", "" if value is None else str(value))


def undated_count(con: sqlite3.Connection, sites: list[str] | None = None) -> int:
    """Enregistrements sans heure (`start_utc` vide) de la base, ou de ces `sites` : ceux
    qu'écarte un filtre d'heures de pic qui ne couvre pas toute la journée."""
    rows = con.execute("SELECT site FROM recordings WHERE start_utc IS NULL OR start_utc = ''")
    wanted = {s.lower() for s in sites} if sites else None
    return sum(1 for (site,) in rows if wanted is None or str(site).lower() in wanted)


def month_of(start_utc: str | None) -> str:
    return start_utc[:7].replace("-", "") if start_utc else "unknown"


@dataclass
class _Audio:
    """Ce qu'un enregistrement donne avant l'encodeur, calculé dans le fil de lecture."""

    wav: np.ndarray | None = None
    sr: int = 0
    failed: bool = False  # fichier illisible
    absent: bool = False  # fichier introuvable, sur tous les disques (`failed` aussi)
    memory: bool = False  # mémoire insuffisante pour le lire ou le découper (B9)
    missing: bool = False  # piste lue absente du fichier (S67)
    beyond: int = 0  # f_e du fichier trop basse pour le passe-bande en amont (B37), sinon 0
    flags: dict[str, Any] | None = None  # drapeaux audio, si le contrôle restait à faire
    windows: list | None = None  # grille de l'enregistrement
    cut: np.ndarray | None = None  # ses fenêtres, prêtes pour l'encodeur...
    rate: int = 0  # ...et leur fréquence d'échantillonnage
    channel: int | str = 0  # piste lue (`recording_channel`)
    path: Path | None = None  # très long fichier, lu et encodé par tranches (`LONG_BYTES`)
    duration_s: float = 0.0  # sa durée (`wav` reste vide)


def _on_disk(path: Path | None) -> bool:
    """Le fichier existe-t-il ? Non pour un disque ou un partage qui ne répond pas."""
    try:
        return path is not None and path.is_file()
    except OSError:
        return False


RESAMPLE_MODES = ("recording", "window")
# B9 : mémoire que la lecture d'avance peut tenir (octets), et ce qu'un enregistrement y coûte
# par seconde d'audio et par Hz : piste en float32, son rééchantillonné et fenêtres découpées
# (chevauchement de 50 %), soit environ 4 fois la piste.
AHEAD_BUDGET = 3 * 1024**3
AHEAD_BYTES_PER_SAMPLE = 16


# B9 : au-delà (même coût par échantillon), l'enregistrement est lu, rééchantillonné et encodé
# par tranches de `SLICE_SAMPLES` échantillons au plus (≈ 0,5 Gio) : 70 min à 48 kHz, 35 min à
# 96 kHz. En dessous, lecture entière comme avant (tous les fichiers des détecteurs du dépôt).
# La fréquence comptée est la plus haute des deux, fichier ou encodeur : 24 h à 1 kHz (hydrophone)
# tiennent en 0,3 Gio et en demandent 31 une fois rééchantillonnées à 32 kHz et découpées.
LONG_BYTES = AHEAD_BUDGET
SLICE_SAMPLES = 1 << 25
SLICE_MARGIN_S = 1  # de part et d'autre : le filtre du rééchantillonnage y tient largement


def _is_long(rec: Any, target: int = 0) -> bool:
    """L'enregistrement (durée × la plus haute de sa f_e à l'inventaire et de `target`, celle de
    l'encodeur) dépasse-t-il `LONG_BYTES` ?"""
    try:
        rate = max(float(rec.sample_rate), target)
        size = float(rec.duration_s) * rate * AHEAD_BYTES_PER_SAMPLE
    except (TypeError, ValueError, AttributeError):  # durée ou f_e inconnue : lecture entière
        return False
    return size > LONG_BYTES


def sliced_windows(
    path: Path, sr: int, channel: int | str, windows: list, target: int, mode: str
) -> Iterator[tuple[slice, np.ndarray, int]]:
    """(rangs des fenêtres, fenêtres découpées, leur f_e), tranche par tranche, d'un fichier trop
    long pour tenir en mémoire (B9 de l'audit de portabilité). Mêmes valeurs que
    `encoder_windows` sur l'enregistrement entier : chaque tranche commence à une seconde
    entière (le rééchantillonnage polyphase y retombe sur les mêmes instants) et déborde de
    `SLICE_MARGIN_S` de chaque côté. Tranche mesurée à la plus haute des deux fréquences, fichier
    ou encodeur : sinon une tranche à 1 kHz grossit 32 fois au rééchantillonnage."""
    rate = target if mode == "recording" else sr
    dur = windows[0][1]
    n = round(dur * rate)
    span = max(SLICE_SAMPLES / max(sr, target), dur)
    first = 0
    while first < len(windows):
        last = first + 1
        while last < len(windows) and windows[last][0] + dur - windows[first][0] <= span:
            last += 1
        begin = max(0, int(windows[first][0]) - SLICE_MARGIN_S)
        end = int(np.ceil(windows[last - 1][0] + dur)) + SLICE_MARGIN_S
        wav = load_slice(path, begin * sr, end * sr, channel)
        if rate != sr:
            wav = resample(wav, sr, rate)
        cut = np.zeros((last - first, n), dtype=np.float32)
        for i, (offset, _) in enumerate(windows[first:last]):
            start = round(offset * rate) - begin * rate
            chunk = wav[start : start + n]
            cut[i, : len(chunk)] = chunk
        del wav
        yield slice(first, last), cut, rate
        first = last


def ahead_for(
    recordings: pd.DataFrame, ahead: int, budget: int = AHEAD_BUDGET, rate: int = 0
) -> int:
    """Lecture d'avance (`ahead`) ramenée à ce que `budget` tient pour le plus long des
    enregistrements (durée × f_e, `AHEAD_BYTES_PER_SAMPLE` octets par échantillon) : 2 pour
    des fichiers d'une minute (A. blanci, inchangé), 0 pour un hydrophone à 96 kHz en fichiers
    d'1 h (B9 de l'audit de portabilité : 3 enregistrements tenus à la fois). `rate` : f_e de
    l'encodeur, qui compte si elle dépasse celle du fichier (`_is_long`)."""
    if ahead <= 0 or recordings.empty or "sample_rate" not in recordings:
        return max(ahead, 0)
    samples = pd.to_numeric(recordings["duration_s"], errors="coerce") * pd.to_numeric(
        recordings["sample_rate"], errors="coerce"
    ).clip(lower=rate)
    largest = float(samples.max()) if samples.notna().any() else 0.0
    if not largest:
        return ahead
    return int(max(0, min(ahead, budget // (largest * AHEAD_BYTES_PER_SAMPLE) - 1)))


def resample_mode(encoder: Encoder, mode: str = "recording") -> str:
    """Où se fait le rééchantillonnage vers la fréquence de l'encodeur (`encoders.resample`) :
    « recording », sur l'enregistrement entier avant la découpe (chaque seconde une seule fois,
    et le filtre voit le vrai son de part et d'autre de chaque fenêtre) ; « window », fenêtre
    par fenêtre dans l'encodeur (stocks d'avant le n° 176). Un encodeur enveloppé (passe-bas,
    transformations en amont) transforme le son à sa fréquence d'origine : il reste à « window »."""
    if mode not in RESAMPLE_MODES:
        raise ValueError(f"encoders.resample : {mode!r} inconnu (attendu : {RESAMPLE_MODES})")
    return "window" if hasattr(encoder, "inner") else mode


def encoder_windows(
    encoder: Encoder, wav: np.ndarray, sr: int, windows: list, mode: str
) -> tuple[np.ndarray, int]:
    """Fenêtres à donner à `encoder.embed`, et leur fréquence d'échantillonnage."""
    target = int(encoder.sample_rate)
    if mode == "recording" and sr != target:
        return cut_windows(resample(wav, sr, target), target, windows), target
    return cut_windows(wav, sr, windows), sr


def _flush(
    store: EmbeddingStore,
    con: sqlite3.Connection,
    metas: list[pd.DataFrame],
    embs: list[np.ndarray],
    dataset: str,
    site: str,
    month: str,
) -> None:
    """Écrit le tampon dans sa partition puis le vide. Sans effet si le tampon est vide."""
    if not metas:
        return
    store.append(pd.concat(metas, ignore_index=True), np.concatenate(embs), dataset, site, month)
    con.commit()
    metas.clear()
    embs.clear()


def _store_logits(
    con: sqlite3.Connection, encoder: Encoder, encoder_id: str, window_ids: list[str]
) -> None:
    """Logits de classes gardés par l'encodeur pendant `embed` (`logit_classes` : birdnet_v3
    sur AnuraSet), rangés dans `scores` sous `<encodeur>:logit:<classe>`. Sans effet pour les
    autres."""
    pop = getattr(encoder, "pop_logits", None)
    logits = pop() if pop else None
    if logits is None or len(logits) != len(window_ids):
        return
    rows = [
        (wid, f"{encoder_id}:logit:{name}", float(value))
        for j, name in enumerate(encoder.logit_names)
        for wid, value in zip(window_ids, logits[:, j], strict=True)
    ]
    con.executemany(
        "INSERT OR REPLACE INTO scores (window_id, model_id, score) VALUES (?, ?, ?)", rows
    )


_WITHOUT_LOGIT = (
    "FROM stock_channels s WHERE s.encoder_id = ? AND NOT EXISTS (SELECT 1 FROM windows w "
    "JOIN scores c ON c.window_id = w.window_id "
    "WHERE w.recording_id = s.recording_id AND c.model_id = ?)"
)


def without_logits(con: sqlite3.Connection, encoder: Encoder, eid: str) -> set[str]:
    """Enregistrements du stock à qui manque le logit d'au moins une classe de `logit_classes`
    (S112) : ceux que complète `embed_recordings(logits_only=True)`."""
    return {
        rid
        for name in getattr(encoder, "logit_names", None) or []
        for (rid,) in con.execute(
            "SELECT s.recording_id " + _WITHOUT_LOGIT, (eid, f"{eid}:logit:{name}")
        )
    }


def missing_logits(con: sqlite3.Connection, encoder: Encoder, eid: str) -> dict[str, int]:
    """S112 de l'audit de portabilité : pour chaque classe de `logit_classes`, enregistrements
    déjà dans le stock (`stock_channels`) qui n'en ont aucun logit (`scores`, `<stock>:logit:
    <classe>`) : encodés avant qu'on ajoute la classe, la reprise d'`embed` les saute. {} sans
    `logit_classes` ou si rien ne manque."""
    out = {}
    for name in getattr(encoder, "logit_names", None) or []:
        (n,) = con.execute(
            "SELECT COUNT(*) " + _WITHOUT_LOGIT, (eid, f"{eid}:logit:{name}")
        ).fetchone()
        if n:
            out[name] = int(n)
    return out


class PartitionPathError(ValueError):
    """Un dossier du stock ne pourrait pas être créé : nom de jeu ou de site impossible (B32),
    chemin trop long sous Windows sans LongPathsEnabled (B33)."""


def long_paths_enabled() -> bool:
    """Windows lit-il les chemins de plus de 259 caractères (`LongPathsEnabled`) ? Toujours
    vrai hors Windows."""
    if sys.platform != "win32":
        return True
    try:
        import winreg

        key = r"SYSTEM\CurrentControlSet\Control\FileSystem"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key) as handle:
            return bool(winreg.QueryValueEx(handle, "LongPathsEnabled")[0])
    except OSError:
        return False


def check_partitions(store: EmbeddingStore, groups: list[tuple[str, str, str]]) -> None:
    """`PartitionPathError` avant le premier enregistrement encodé (au lieu d'un échec au
    premier groupe, ou d'un site qui disparaît du stock) : un jeu ou un site qui ne peut pas
    nommer un dossier (`ingest.folder_name_problem`, B32 : « / », « : », point ou espace
    final…), ou, sous Windows sans LongPathsEnabled, un morceau de partition
    (`<stock>/<jeu>/<site>/<mois>.part-000001.parquet.tmp`) de plus de 259 caractères (B33)."""
    from kit.inputs.ingest import WINDOWS_MAX_PATH, folder_name_problem

    bad = []
    for dataset, site, _ in groups:
        for what, name in (("jeu", dataset), ("site", site)):
            problem = folder_name_problem(str(name))
            if problem:
                bad.append(f"{what} {name!r} : {problem}")
    if bad:
        raise PartitionPathError(
            "noms qui ne peuvent pas nommer un dossier du stock : "
            + " ; ".join(sorted(set(bad)))
            + ". Renommer le dossier audio, puis kit <détecteur> ingest --force"
        )
    if long_paths_enabled() or not groups:
        return

    def longest(group: tuple[str, str, str]) -> Path:
        dataset, site, month = group
        part = f"{month}{PART_MARK}000001.parquet.tmp"
        return store.partition_path(dataset, site, month).with_name(part)

    worst = max((longest(g) for g in groups), key=lambda p: len(str(p.absolute())))
    n = len(str(worst.absolute()))
    if n > WINDOWS_MAX_PATH:
        raise PartitionPathError(
            f"le stock écrirait {worst.absolute()} ({n} caractères), au-delà des "
            f"{WINDOWS_MAX_PATH} que Windows accepte sans LongPathsEnabled. Donner un dossier "
            "court à paths.embeddings dans le local.yaml du détecteur (ex. D:/emb), ou "
            "activer LongPathsEnabled (administrateur)"
        )


def embed_recordings(
    con: sqlite3.Connection,
    encoder: Encoder,
    recordings: pd.DataFrame,
    raw_root: Path,
    store_root: Path,
    overlap: float = 0.5,
    flush_every: int = 50,
    progress_every: int = 100,
    channel: int | str = "mean",
    qc_thresholds: dict | None = None,
    gates: Upstream | None = None,
    ahead: int = 2,
    resample: str = "recording",
    renamed: dict[str, str] | None = None,
    rules: list[dict[str, Any]] | None = None,
    channel_thresholds: dict | None = None,
    logits_only: bool = False,
) -> EmbedReport:
    """Encode les enregistrements. Avec `qc_thresholds`, l'audio lu sert aussi au contrôle
    audio de chaque enregistrement qui ne l'a pas encore eu (`kit … qc` le fait d'avance) ;
    s'il lève un drapeau d'exclusion (silencieux), l'enregistrement n'est pas encodé, sauf si
    A. blanci y a été entendu. Son étouffé : jugé sur les deux pistes et par suites
    (`qc.apply_audio_flags`, n° 194 et 203), donc pas pendant l'encodage. Pour ne pas encoder
    les suites de sons étouffés, lancer `kit … qc` d'abord.

    `overlap` : chevauchement des fenêtres (0 à 0,99) ; hors 50 %, le stock porte le
    chevauchement dans son nom (`stock_id`).

    `gates` (traitement du signal en amont, portes actives seulement) : une fenêtre arrêtée n'est
    pas encodée ; elle est rangée avec un embedding nul et `gated` vrai, pour que l'agrégation
    la compte (score le plus bas) et que l'entraînement l'ignore. Stock `<id>+g-…`.

    Un stock déjà encodé avec un autre checkpoint, un autre réglage de l'encodeur ou d'autres
    transformations en amont est refusé (`check_stock_identity`) : la reprise y ajouterait des
    embeddings qui ne se comparent pas aux siens (DECISIONS n° 143). Le canal est jugé
    enregistrement par enregistrement (ci-dessous) : un stock de fichiers mono se complète
    après un changement de `audio.channel`, leur piste reste la même.

    Piste lue : celle qu'on a écoutée pour un enregistrement annoté (`annotation_channels`),
    sinon `rules` (`audio.channel_rules`) : piste lue par micro et par période, puis le repli du
    son étouffé (`recording_channel`). Elle est rangée pour chaque enregistrement encodé (table
    `stock_channels`). Un stock qui contient des enregistrements encodés sur une autre piste que
    celle de la règle est refusé (`channels.check_stock_channels`) : la reprise les sauterait ;
    `kit … pistes` les retire. Une annotation sur l'autre piste d'un enregistrement déjà encodé
    le rend donc à retirer.

    Contrôle au passage : contrôles et drapeaux écartants du détecteur lus dans
    `qc_thresholds` (`qc.checks`, `qc.exclude`, `qc.muffled_hf_hz` : section `qc` de la config).

    `ahead` : enregistrements lus et contrôlés d'avance par le fil de lecture (0 : aucun).
    `resample` : voir `resample_mode` ; rangé avec le stock, qui refuse d'en changer.
    `renamed` (`audio.renamed`) : l'audio est cherché sous `raw_root` puis sur les disques branchés,
    sous son chemin d'origine ou le nom que lui a donné la copie sur un disque du stage.

    `channel_thresholds` : seuils (`qc` du détecteur) qui choisissent la piste (repli du son
    étouffé, piste écoutée cassée), donnés même quand le contrôle ne se fait pas pendant
    l'encodage (F62, S66) ; à défaut `qc_thresholds`, puis `channels.DEFAULT_QC`. Une piste
    réglée que le fichier n'a pas (parc mixte, S67) n'est ni lue ni comptée illisible :
    `missing_track`. Contrôle au passage (S68) : seulement quand la piste lue est la 0 (les
    indices rangés sont ceux de la piste 0) ; sinon `kit … qc` le fera. Une piste 0 muette y
    écarte l'enregistrement (`silent`) jusqu'à ce que `kit … qc` ait mesuré ses autres pistes :
    une piste morte n'est jamais encodée sans avoir regardé l'autre.

    `logits_only` (S112) : ne passe dans l'encodeur que les enregistrements déjà dans le stock à
    qui manque le logit d'une classe de `logit_classes`, et ne range que ces logits ; ni le
    stock, ni sa piste, ni son débit mesuré ne changent.

    Fichier introuvable (`not_found`, compris dans `errors`) ou illisible : compté, le passage
    continue. `RuntimeError` en fin de passage si aucun fichier n'a été trouvé et que l'audio
    entier semble absent (`_check_audio_there` : disque débranché, dossier renommé)."""
    if logits_only and not getattr(encoder, "logit_names", None):
        raise ValueError(f"{encoder.name} n'a pas de logit_classes : aucun logit à compléter")
    eid = stock_id(encoder, overlap)
    if gates is not None and gates.gates:
        if not gates.signals:
            raise ValueError("portes sans réglages du signal (`labels.signals_of`)")
        eid = f"{eid}+{gates.gate_tag()}"
    else:
        gates = None
    mode = resample_mode(encoder, resample)
    rules = channel_rules(rules)
    identity = stock_identity(encoder, channel, mode, gates, rules)
    check_stock_identity(con, eid, identity)
    store = EmbeddingStore(store_root, eid)
    months = recordings["start_utc"].map(month_of) if len(recordings) else pd.Series(dtype=str)
    groups = sorted(
        {
            (str(d), str(s), str(m))
            for d, s, m in zip(recordings["dataset"], recordings["site"], months, strict=True)
            if d == d and s == s and d is not None and s is not None and s != ""
        }
    )
    check_partitions(store, groups)  # B32, B33 : avant tout encodage
    with stock_lock(store.directory):  # S96 : un seul encodage à la fois par stock
        return _embed(
            con, encoder, recordings, raw_root, store, eid, overlap, flush_every, progress_every,
            channel, qc_thresholds, gates, ahead, mode, renamed, rules, identity,
            channel_thresholds, logits_only,
        )


def _embed(
    con: sqlite3.Connection,
    encoder: Encoder,
    recordings: pd.DataFrame,
    raw_root: Path,
    store: EmbeddingStore,
    eid: str,
    overlap: float,
    flush_every: int,
    progress_every: int,
    channel: int | str,
    qc_thresholds: dict | None,
    gates: Upstream | None,
    ahead: int,
    mode: str,
    renamed: dict[str, str] | None,
    rules: list[dict[str, Any]],
    identity: dict[str, Any],
    channel_thresholds: dict | None,
    logits_only: bool = False,
) -> EmbedReport:
    """Corps d'`embed_recordings`, sous le verrou du stock."""
    # Piste écoutée des enregistrements annotés : elle passe avant la règle et le repli.
    track_th = channel_thresholds or qc_thresholds
    listened = annotation_channels(con, track_th)
    check_stock_channels(con, store, channel, rules, thresholds=track_th, listened=listened)
    if logits_only:
        qc_thresholds = None  # déjà jugés à leur encodage
        incomplete = without_logits(con, encoder, eid)
        recordings = recordings[recordings["recording_id"].isin(incomplete)]
    protected = (
        positive_recordings(con, heard_only=True) if qc_thresholds is not None else set()
    )
    keys = excluding_flags({"qc": qc_thresholds}) if qc_thresholds is not None else EXCLUDING_FLAGS
    window_s = round(encoder.window_s, 2)
    hop_s = hop_for_overlap(window_s, overlap)
    report = EmbedReport(eid)
    # Identité rangée avant le premier lot : un premier passage interrompu ne laisse pas un
    # stock sans identité, qu'une reprise avec d'autres réglages compléterait sans refus.
    _register_identity(con, encoder, hop_s, identity, gates, eid)
    began = perf_counter()
    recordings = recordings.assign(month=recordings["start_utc"].map(month_of))

    # Disques listés une fois pour toutes : `locate` les reparcourt à chaque fichier absent
    # (disque non branché), ce qui arrête l'encodage.
    finder = RecordingFinder(raw_root, renamed)
    upstream = getattr(encoder, "upstream", None)

    def find(rec: Any) -> Path:
        """S95 : `paths.raw` d'abord, puis une copie de même f_e et de même durée sur un autre
        disque, comptée (`outside_raw`)."""
        rate, duration = getattr(rec, "sample_rate", None), getattr(rec, "duration_s", None)
        path = finder(rec.path, rate, duration)
        report.outside_raw = finder.outside
        return path

    def prepare(rec: Any) -> _Audio:
        """Fil de lecture ; une mémoire insuffisante n'est pas un fichier illisible (B9)."""
        try:
            return read(rec)
        except MemoryError:
            return _Audio(failed=True, memory=True)

    def read(rec: Any) -> _Audio:
        """Ce qui se calcule sur le signal sans la base ni l'encodeur."""
        known = parse_flags(rec.qc_flags)
        read = recording_channel(
            known,
            channel,
            rec._asdict(),
            rules,
            thresholds=track_th,
            listened=listened.get(rec.recording_id),
        )
        try:
            width = int(getattr(rec, "channels", 0) or 0)
        except (TypeError, ValueError):
            width = 0
        if isinstance(read, int) and width > 1 and read >= width:  # parc mixte (S67)
            return _Audio(failed=True, missing=True, channel=read)
        rate = getattr(rec, "sample_rate", None)
        if upstream is not None and pd.notna(rate) and upstream.beyond(int(rate)):
            return _Audio(failed=True, beyond=int(rate), channel=read)  # B37 : fichier pas relu
        path, found = None, None
        try:
            path = find(rec)
            if (
                qc_thresholds is not None
                and "indices" not in known
                and read != 0
                and invalid_fraction(path, read)
            ):
                # Piste lue (ou moyenne) abîmée et jamais mesurée : toutes les pistes le sont
                # maintenant, comme par `kit … qc`, et la piste à lire se choisit à nouveau.
                found = audio_qc(path, qc_thresholds)
                found = {k: v for k, v in found.items() if not k.startswith("muffled_")}
                known = known | found
                read = recording_channel(
                    known,
                    channel,
                    rec._asdict(),
                    rules,
                    thresholds=track_th,
                    listened=listened.get(rec.recording_id),
                )
            if gates is None and _is_long(rec, int(encoder.sample_rate)):
                return read_long(rec, path, read, known, found)
            wav, sr = load_audio(path, read)
        except MissingTrack:
            return _Audio(failed=True, missing=True, channel=read)
        except MemoryError:  # B9 : pas un fichier illisible (`prepare`)
            raise
        except Exception:  # illisible (déjà signalé à l'inventaire), ou introuvable
            return _Audio(failed=True, absent=not _on_disk(path))
        if upstream is not None and upstream.beyond(sr):  # B37 : la bande n'y tient pas
            return _Audio(failed=True, beyond=sr, channel=read)
        audio = _Audio(wav, sr, channel=read, flags=found)
        # S68 : indices de la piste lue rangés sous `indices` (piste 0) seulement si c'est elle
        if qc_thresholds is not None and "indices" not in known and (read == 0 or width == 1):
            # `muffled_0` n'est qu'un candidat ici, sur la seule piste encodée : le son étouffé
            # est jugé par `kit … qc` (deux pistes, règle des suites), pas pendant l'encodage.
            # `wav` a déjà ses échantillons impossibles à zéro : leur part se relit du fichier.
            measured = qc_indices(
                wav, sr, muffled_hf_hz(qc_thresholds), invalid=invalid_fraction(path)
            )
            fresh = qc_flags(measured, qc_thresholds)
            # Piste 0 muette d'un fichier à plusieurs pistes : `silent` gardé (S64, S68, reprise
            # du lot 5), ses autres pistes ne sont pas lues ici ; `kit … qc` les mesure (il
            # relit ces enregistrements) et ne le garde que si toutes sont muettes, puis le
            # repli lit l'autre piste à l'encodage suivant.
            audio.flags = {k: v for k, v in fresh.items() if k != "muffled_0"}
            if is_excluded(known | audio.flags, keys) and rec.recording_id not in protected:
                return audio  # sera écarté : rien à découper
        audio.windows = window_grid(len(wav) / sr, window_s, hop_s)
        audio.cut, audio.rate = encoder_windows(encoder, wav, sr, audio.windows, mode)
        return audio

    def read_long(
        rec: Any, path: Path, track: Any, known: dict[str, Any], found: dict[str, Any] | None
    ) -> _Audio:
        """B9 : enregistrement trop long pour la mémoire. Rien n'est lu d'avance que ses indices
        (contrôle audio, par blocs) ; ses fenêtres sont lues tranche par tranche à l'encodage
        (`sliced_windows`). Avec des portes (`gates`), qui demandent les débuts de notes de tout
        l'enregistrement, il est lu en entier comme avant. `found` : drapeaux audio déjà
        mesurés par `read`, à ranger."""
        info = sf.info(str(path))
        sr, width = info.samplerate, info.channels
        if width > 1 and track != "mean" and not 0 <= int(track) < width:
            raise MissingTrack(f"canal {track!r} absent : le fichier en a {width}")
        if upstream is not None and upstream.beyond(sr):
            return _Audio(failed=True, beyond=sr, channel=track)
        audio = _Audio(
            None, sr, channel=track, path=path, duration_s=info.frames / sr, flags=found
        )
        if qc_thresholds is not None and "indices" not in known and (track == 0 or width == 1):
            measured = stream_indices(str(path), muffled_hf_hz(qc_thresholds), tracks=[0])
            fresh = qc_flags(measured[0], qc_thresholds)
            audio.flags = {k: v for k, v in fresh.items() if k != "muffled_0"}
        audio.windows = window_grid(audio.duration_s, window_s, hop_s)
        return audio

    def encode_long(audio: _Audio) -> np.ndarray:
        """Embeddings d'un très long enregistrement, tranche par tranche (B9)."""
        emb = np.zeros((len(audio.windows), encoder.dim), dtype=np.float32)
        parts = sliced_windows(
            audio.path, audio.sr, audio.channel, audio.windows, int(encoder.sample_rate), mode
        )
        for rows, cut, rate in parts:
            start = perf_counter()
            emb[rows] = encoder.embed(cut, rate)
            report.encode_s += perf_counter() - start
        return emb

    def check_disk() -> None:
        root = finder.last_root
        if root is not None and not root.exists():  # disque débranché en route
            raise RuntimeError(f"{root} n'est plus accessible ; relancer")

    def too_big(rec: Any) -> None:
        report.memory += 1
        if len(report.memory_examples) < 5:
            report.memory_examples.append(f"{rec.path} ({rec.duration_s:g} s)")

    blank = recordings[["dataset", "site"]].isna().any(axis=1) | recordings["site"].eq("")
    report.no_site = int(blank.sum())
    report.no_site_examples = recordings.loc[blank, "path"].astype(str).head(5).tolist()
    report.ahead = ahead_for(recordings, ahead, rate=int(encoder.sample_rate))
    report.logits_missing = missing_logits(con, encoder, eid)
    placed = store.placed_recordings()  # S92 : partition de chaque enregistrement déjà fait
    for (dataset, site, month), group in recordings.groupby(["dataset", "site", "month"]):
        path = store.consolidate(dataset, site, month)  # morceaux d'un passage interrompu
        done = set(store.read_meta(path)["recording_id"]) if path.exists() else set()
        if logits_only:  # ceux du stock, à leur place seulement
            group, done = group[group["recording_id"].isin(done)], set()
        metas: list[pd.DataFrame] = []
        embs: list[np.ndarray] = []
        todo = [rec for rec in group.itertuples() if rec.recording_id not in done]
        report.skipped += len(group) - len(todo)
        here = (str(dataset), str(site), str(month))
        moved = [rec for rec in todo if placed.get(rec.recording_id, here) != here]
        if moved:  # S92 : encodés sous un autre mois ou site ; pas deux fois dans le stock
            report.elsewhere += len(moved)
            for rec in moved[: max(0, 5 - len(report.elsewhere_examples))]:
                report.elsewhere_examples.append(
                    f"{rec.path} (rangé sous {'/'.join(placed[rec.recording_id])})"
                )
            gone = {rec.recording_id for rec in moved}
            todo = [rec for rec in todo if rec.recording_id not in gone]

        for rec, audio in read_ahead(todo, prepare, report.ahead):
            if audio.memory:
                too_big(rec)
                continue
            if audio.missing:
                report.missing_track += 1
                if len(report.missing_examples) < 5:
                    report.missing_examples.append(f"{rec.path} (piste {audio.channel})")
                continue
            if audio.beyond:
                report.beyond_band += 1
                if len(report.beyond_examples) < 5:
                    report.beyond_examples.append(f"{rec.path} ({audio.beyond} Hz)")
                continue
            if audio.failed:
                check_disk()
                report.errors += 1
                report.not_found += int(audio.absent)
                continue
            wav, sr = audio.wav, audio.sr
            long = audio.path is not None
            if audio.flags is not None:
                merged = merge_audio_flags(con, rec.recording_id, audio.flags)
                report.qc_checked += 1
                if is_excluded(merged, keys) and rec.recording_id not in protected:
                    report.qc_excluded += 1
                    continue
            if audio.cut is None and not long:  # contrôle audio prévu écartant, démenti par la base
                audio.windows = window_grid(len(wav) / sr, window_s, hop_s)
                audio.cut, audio.rate = encoder_windows(encoder, wav, sr, audio.windows, mode)
            windows, cut, rate = audio.windows, audio.cut, audio.rate
            passed = np.ones(len(windows), dtype=bool)
            if gates is not None:  # notes et rythme : débuts de notes rangés (`kit … onsets`)
                native = cut if rate == sr else cut_windows(wav, sr, windows)  # f_e d'origine
                passed = np.zeros(len(windows), dtype=bool)
                # débuts de notes rangés sur la piste lue seulement (S60, reprise du lot 5)
                track = channel_key(audio.channel, getattr(rec, "channels", 2))
                on_track = {rec.recording_id: track}
                for target, signal in gates.signals.items():  # stock commun : une cible suffit
                    found = load_onsets(con, set(on_track), target, on_track)
                    found = found.get(rec.recording_id)
                    if found is None:  # sinon calculés pour la porte, sans être rangés
                        found = recording_onsets(wav, sr, signal)
                    values = gate_values(
                        native,
                        sr,
                        signal,
                        offsets_s=np.array([o for o, _ in windows]),
                        onsets=found,
                        dur_s=window_s,
                    )
                    passed |= gates.passes(values)
                report.gated += int((~passed).sum())
            if long:
                try:
                    emb = encode_long(audio)
                except (MemoryError, sf.SoundFileError) as error:
                    getattr(encoder, "pop_logits", lambda: None)()  # ceux des tranches faites
                    if isinstance(error, MemoryError):
                        too_big(rec)
                    else:  # illisible au milieu, ou disque débranché
                        check_disk()
                        report.errors += 1
                        report.not_found += int(not _on_disk(audio.path))
                    continue
            else:
                start = perf_counter()
                emb = np.zeros((len(windows), encoder.dim), dtype=np.float32)
                if passed.any():
                    emb[passed] = encoder.embed(cut[passed], rate)
                report.encode_s += perf_counter() - start
            ids = [window_id_for(rec.recording_id, offset, dur) for offset, dur in windows]
            con.executemany(
                "INSERT OR IGNORE INTO windows (window_id, recording_id, offset_s, dur_s) "
                "VALUES (?, ?, ?, ?)",
                [
                    (wid, rec.recording_id, offset, dur)
                    for wid, (offset, dur) in zip(ids, windows, strict=True)
                ],
            )
            _store_logits(
                con, encoder, report.encoder_id, [i for i, p in zip(ids, passed, strict=True) if p]
            )
            if logits_only:
                con.commit()
                report.logits_filled += 1
                continue
            con.execute(  # piste lue, jugée à la reprise contre la règle (`check_stock_channels`)
                "INSERT OR REPLACE INTO stock_channels (encoder_id, recording_id, channel) "
                "VALUES (?, ?, ?)",
                (eid, rec.recording_id, channel_key(audio.channel, getattr(rec, "channels", 2))),
            )
            # Commit tout de suite : le verrou d'écriture n'est gardé que le temps des insertions,
            # le poste d'annotation peut écrire pendant un encodage. Sans risque à la reprise,
            # guidée par le stock, et les insertions sont idempotentes.
            con.commit()
            meta = pd.DataFrame(
                {
                    "window_id": ids,
                    "recording_id": rec.recording_id,
                    "offset_s": [o for o, _ in windows],
                }
            )
            if gates is not None:
                meta[GATED] = ~passed
            metas.append(meta)
            embs.append(emb)
            report.recordings += 1
            report.windows += len(windows)
            report.audio_s += audio.duration_s if long else len(wav) / sr
            if report.recordings % flush_every == 0:
                _flush(store, con, metas, embs, dataset, site, month)
            if report.recordings % progress_every == 0:
                print(
                    f"  {report.recordings} enregistrements, {report.windows_per_s:.1f} fenêtres/s",
                    flush=True,
                )
        _flush(store, con, metas, embs, dataset, site, month)
        store.consolidate(dataset, site, month)

    if report.not_found and finder.last_root is None:  # rien trouvé : disque débranché ?
        redone = set(recordings["recording_id"]) if logits_only else set()
        _check_audio_there(con, finder, set(placed) - redone, report.not_found)
    if report.qc_checked:  # son étouffé : candidats rangés, jugés par suites (n° 194, 203)
        apply_audio_flags(con, qc_thresholds)
    report.wall_s = perf_counter() - began
    if logits_only:  # le débit et les cumuls restent ceux de l'encodage
        _register_logit_classes(con, encoder, eid)
        report.logits_missing = missing_logits(con, encoder, eid)  # ce qui manque encore
        return report
    register_encoder(con, encoder, hop_s, report, channel, gates, mode, rules)
    return report


AUDIO_PROBES = 5  # enregistrements déjà encodés recherchés par `_check_audio_there`


def _check_audio_there(
    con: sqlite3.Connection, finder: RecordingFinder, encoded: set[str], lost: int
) -> None:
    """Aucun des `lost` fichiers cherchés pendant le passage n'a été trouvé : `RuntimeError` si
    c'est l'audio entier qui manque, sinon rien (fichiers effacés, un seul suffit à revenir à
    chaque reprise : ils ne doivent pas arrêter la chaîne). L'audio entier manque si
    `AUDIO_PROBES` enregistrements déjà encodés (`encoded`), répartis dans le stock, sont
    introuvables eux aussi, sous `paths.raw` et sur les autres disques (stock vide compris).
    `paths.raw` absent ne suffit pas : l'audio peut être lu sur un autre disque."""
    begin = f"aucun des {lost} enregistrements à encoder n'a été trouvé"
    known = sorted(encoded)
    ranks = np.unique(np.linspace(0, len(known) - 1, AUDIO_PROBES).astype(int)) if known else []
    for i in ranks:
        row = con.execute(
            "SELECT path, sample_rate, duration_s FROM recordings WHERE recording_id = ?",
            (known[i],),
        ).fetchone()
        try:
            if row is not None and _on_disk(finder(*row)):
                return
        except OSError:  # lecteur ou partage qui ne répond pas
            continue
    try:
        there = finder.raw.exists()
    except OSError:
        there = False
    if not there:
        raise RuntimeError(f"{begin}, {finder.raw} est inaccessible : disque branché ? Relancer")
    also = ", ni aucun de ceux déjà encodés qu'on a recherchés" if known else ""
    raise RuntimeError(
        f"{begin} sous {finder.raw} ni sur un autre disque{also} : disque branché ? Relancer "
        "(dossier renommé depuis l'inventaire : le déclarer dans audio.renamed)"
    )


# Réglage d'un stock rangé avant que ce réglage n'existe : la valeur d'alors.
LEGACY_IDENTITY = {"resample": "window", "openvino_precision": "f32"}
# Réglages de piste jugés enregistrement par enregistrement (`channels.check_stock_channels`) :
# un canal ou une règle changés ne comptent que pour les enregistrements qu'ils touchent, et
# `kit … pistes --apply` puis la reprise suffisent à les réencoder.
PER_RECORDING_KEYS = ("channel", "muffled_0_channel", "channel_rules")
# Réglages rangés seulement s'ils existent, et dont l'absence dans le passage est un réglage
# différent. Pas `weights_revision` : absente, elle est inconnue (`_weights_revision`).
REFUSED_IF_ABSENT = ("checkpoint",)
# Réglages que l'encodeur ne sait pas toujours dire : inconnus d'un passage, ceux déjà rangés avec
# le stock sont gardés, pour que le passage suivant y soit encore comparé.
KEPT_IF_ABSENT = ("weights_revision", "model")


def stock_identity(
    encoder: Encoder,
    channel: int | str,
    resample: str = "window",
    gates: Upstream | None = None,
    rules: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Réglages qui font qu'un embedding se compare aux autres de son stock sans être dans son
    nom : le canal lu (et la piste de repli des enregistrements à la piste 0 étouffée, n° 203,
    et les règles de piste par micro et par période, `channels.channel_rules`),
    la durée de fenêtre (`window_s`, réglable pour avex), le checkpoint
    (bacpipe `birdmae_base`), la révision des poids chargés de Hugging Face
    (`weights_revision`, S111 de l'audit de portabilité ; empreinte du fichier pour un paquet
    ONNX), le modèle chargé (`model`, bacpipe et avex : une entrée peut en changer sans changer
    de nom), la coupure du passe-bas (`lowpass_hz`, 0 sans passe-bas), la précision OpenVINO
    (f32 sans OpenVINO), les transformations en amont avec tous leurs réglages, le
    rééchantillonnage (`resample_mode`), les réglages `signal` des portes actives (ils décident
    des fenêtres encodées). Rangés avec l'encodeur (`register_encoder`). `window_s` est rangé
    depuis toujours dans les paramètres de l'encodeur. `lowpass_hz` et `openvino_precision` sont
    toujours rangés : retirer le réglage se voit comme le changer."""
    identity: dict[str, Any] = {
        "channel": channel,
        "muffled_0_channel": MUFFLED_0_CHANNEL,
        "channel_rules": channel_rules(rules),
        "resample": resample,
        "window_s": encoder.window_s,
        "lowpass_hz": _attr(encoder, "cutoff_hz") or 0,
        "openvino_precision": (_attr(encoder, "openvino") or {}).get("precision", "f32"),
    }
    model = _attr(encoder, "model_name")  # bacpipe, avex
    if model:
        identity["model"] = model
    checkpoint = _attr(encoder, "checkpoint")
    if checkpoint:
        identity["checkpoint"] = checkpoint
    revision = _attr(encoder, "weights_revision")  # S111 : poids de Hugging Face
    if revision:
        identity["weights_revision"] = revision
    upstream = getattr(encoder, "upstream", None)
    if upstream is not None and upstream.transforms:
        identity["transforms"] = upstream.transforms
    if gates is not None and gates.gates:
        identity["gate_signal"] = gates.gate_signal()
    return json.loads(json.dumps(identity))  # comme relu de la base (listes, pas tuples)


def _attr(encoder: Encoder, key: str) -> Any:
    """Attribut de l'encodeur ou de l'encodeur qu'il enveloppe (passe-bas, traitement en
    amont, l'un dans l'autre), None s'il n'y en a pas."""
    while encoder is not None:
        value = getattr(encoder, key, None)
        if value:
            return value
        encoder = getattr(encoder, "inner", None)
    return None


def check_stock_identity(con: sqlite3.Connection, eid: str, identity: dict[str, Any]) -> None:
    """ValueError si le stock `eid` a été encodé avec d'autres réglages (`stock_identity`). Un
    réglage absent de la base (stock d'avant ce contrôle) vaut `LEGACY_IDENTITY`, sinon n'est
    pas comparé. Un réglage de `REFUSED_IF_ABSENT` rangé et absent du passage est refusé. Les
    réglages de piste (`PER_RECORDING_KEYS`) ne sont pas comparés ici, mais pour chaque
    enregistrement du stock (`channels.check_stock_channels`)."""
    row = con.execute(
        "SELECT params_json FROM models WHERE model_id = ? AND kind = 'encoder'", (eid,)
    ).fetchone()
    if row is None:
        return
    stored = json.loads(row[0] or "{}")
    gone = {k: None for k in REFUSED_IF_ABSENT if k not in identity}
    for key, value in (identity | gone).items():
        if key in PER_RECORDING_KEYS:
            continue
        known = stored.get(key, LEGACY_IDENTITY.get(key))
        if known is not None and known != value:
            raise ValueError(
                f"le stock {eid} a été encodé avec {key} = {known!r}, pas {value!r} : "
                "les embeddings ne se comparent pas ; reprendre avec le même réglage, ou "
                "encoder sous un autre nom d'entrée de encoders.models (même `model`), dont le "
                "stock porte le nom (B8)"
            )


def _static_params(
    encoder: Encoder, hop_s: float, identity: dict[str, Any], gates: Upstream | None
) -> dict[str, Any]:
    """Paramètres de l'encodeur connus avant tout encodage (sans débit ni cumul)."""
    return {
        "sample_rate": encoder.sample_rate,
        "window_s": encoder.window_s,
        "hop_s": hop_s,
        "overlap": round(overlap_of(encoder.window_s, hop_s), 4),
        **identity,  # canal, checkpoint… (n° 143)
        "dim": encoder.dim,
        "has_tokens": encoder.has_tokens,
        # S112 : classes dont les logits sont rangés (`scores`), pas dans l'identité
        "logit_classes": list(getattr(encoder, "logit_names", None) or []),
        "gates": {"thresholds": gates.gates, "combine": gates.combine} if gates else None,
    }


def _register_identity(
    con: sqlite3.Connection,
    encoder: Encoder,
    hop_s: float,
    identity: dict[str, Any],
    gates: Upstream | None,
    eid: str,
) -> None:
    """Range l'identité d'un stock nouveau dès le début de son premier passage ; sans effet
    sur un stock déjà rangé (`check_stock_identity` l'a déjà comparé)."""
    con.execute(
        "INSERT INTO models (model_id, kind, name, version, params_json, created_at) "
        "VALUES (?, 'encoder', ?, ?, ?, ?) ON CONFLICT(model_id) DO NOTHING",
        (
            eid,
            encoder.name,
            encoder.version,
            json.dumps(_static_params(encoder, hop_s, identity, gates)),
            utc_now(),
        ),
    )
    con.commit()


def _register_logit_classes(con: sqlite3.Connection, encoder: Encoder, eid: str) -> None:
    """Après un passage `logits_only` : les classes complétées, ajoutées aux paramètres du stock."""
    (text,) = con.execute("SELECT params_json FROM models WHERE model_id = ?", (eid,)).fetchone()
    params = json.loads(text or "{}")
    params["logit_classes"] = list(getattr(encoder, "logit_names", None) or [])
    con.execute(
        "UPDATE models SET params_json = ? WHERE model_id = ?", (json.dumps(params), eid)
    )
    con.commit()


def _stored_params(con: sqlite3.Connection, eid: str) -> dict[str, Any]:
    """Paramètres rangés avec le stock `eid`, vides s'il est nouveau."""
    row = con.execute("SELECT params_json FROM models WHERE model_id = ?", (eid,)).fetchone()
    return json.loads(row[0]) if row and row[0] else {}


def _add_totals(con: sqlite3.Connection, report: EmbedReport) -> dict[str, float]:
    """Cumul de tous les passages sur ce stock (durée réelle, enregistrements, fenêtres) :
    `last_run` ne garde que le dernier, et un encodage du corpus se fait en plusieurs passages.
    Sert au temps d'encodage du corpus affiché par le tableau de bord."""
    old = _stored_params(con, report.encoder_id).get("totals", {})
    return {
        "wall_s": round(old.get("wall_s", 0.0) + report.wall_s, 1),
        "recordings": int(old.get("recordings", 0) + report.recordings),
        "windows": int(old.get("windows", 0) + report.windows),
        "runs": int(old.get("runs", 0) + 1),
    }


def register_encoder(
    con: sqlite3.Connection,
    encoder: Encoder,
    hop_s: float,
    report: EmbedReport,
    channel: int | str = "mean",
    gates: Upstream | None = None,
    resample: str = "window",
    rules: list[dict[str, Any]] | None = None,
) -> None:
    """Range avec le stock son identité, le débit du passage et les cumuls. Un réglage de
    `KEPT_IF_ABSENT` inconnu de ce passage garde sa valeur rangée."""
    stored = _stored_params(con, report.encoder_id)
    kept = {key: stored[key] for key in KEPT_IF_ABSENT if key in stored}
    identity = kept | stock_identity(encoder, channel, resample, gates, rules)
    params: dict[str, Any] = {
        **_static_params(encoder, hop_s, identity, gates),
        "last_run": asdict(report)
        | {"windows_per_s": report.windows_per_s, "realtime_factor": report.realtime_factor},
        "totals": _add_totals(con, report),
    }
    con.execute(
        "INSERT INTO models (model_id, kind, name, version, params_json, created_at) "
        "VALUES (?, 'encoder', ?, ?, ?, ?) "
        "ON CONFLICT(model_id) DO UPDATE SET params_json = excluded.params_json",
        (report.encoder_id, encoder.name, encoder.version, json.dumps(params), utc_now()),
    )
    con.commit()
