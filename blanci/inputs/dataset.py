"""Jeux d'apprentissage et d'évaluation.

Labels courants, transfert vers la grille, négatifs appariés.

- Transfert (DECISIONS n° 4) : une fenêtre de grille hérite du label d'une annotation si elle la
  contient (annotation courte, 3 s) ou si elle y est contenue (annotation d'enregistrement
  entier, §5). Les fenêtres qui ne font que chevaucher l'annotation sont écartées.
- Intervalles (§5.6, DECISIONS n° 182, 183, 201) : sur un extrait écouté (span), une fenêtre
  est **positive si sa durée commune avec un intervalle atteint le plus petit de : la moitié
  de l'intervalle (`MIN_INTERVAL_OVERLAP`), la moitié de la fenêtre, et un seuil de bord :
  le tampon de début de la cible de l'intervalle (0,07 s pour A. blanci, l'attaque) si elle
  coupe le début de l'intervalle, son tampon de fin (0,2 s) si elle en coupe la fin
  (`labels.edges_of`, `cibles.yaml` du détecteur)**. Un cri court doit donc être à moitié
  dans la fenêtre ; d'un long chant, la fenêtre doit tenir sa première note (le début, tracé
  au ras de l'attaque, est sûr) ou les 0,2 s de sa dernière (la fin, tracée dans la
  décroissance de la note, l'est bien moins). **« Bord »** si elle ne fait qu'effleurer
  un intervalle (durée commune non nulle sous ce seuil) : label `edge`, écartée de
  l'entraînement ; négative si elle est entièrement dans l'extrait sans toucher
  d'intervalle ; sans label sinon (pas entièrement écoutée). Des extraits qui se touchent
  (4 × 30 s d'un enregistrement de 2 min) comptent pour une seule plage : une fenêtre à cheval
  sur leur frontière est entièrement écoutée, elle prend la classe et le commentaire de
  l'extrait qui la couvre le plus. Avec des fenêtres glissantes à
  moitié recouvrantes (`encoders.overlap: 0.5`), chaque intervalle a au moins une fenêtre
  positive, quelle que soit sa durée : écarter les bords ne perd aucun chant. Un intervalle
  « A. blanci ? » rend incertaine toute fenêtre non positive qui le touche
  (`blanci_uncertain`, écartée). Un intervalle « faux ami » (un son qui ressemble à
  A. blanci, n° 186) donne `false_friend` (négatif dur) aux fenêtres qui le recouvrent au
  même seuil, si aucun intervalle d'A. blanci ne les touche ; une fenêtre qui ne fait que
  l'effleurer garde le label du reste de l'extrait. Valable pour toute grille (3, 5 s…).
- Négatifs appariés (§2) : fenêtres du même micro, dans des enregistrements sans label positif.
  Ce sont des négatifs *présumés* (colonne `presumed`) : jamais écrits dans la table labels.
  En saison, à l'heure de pic, une partie peut contenir A. blanci : bruit d'étiquette identique
  pour tous les encodeurs. Quatre stratégies (DECISIONS n° 88, 101, `benchmark.pairing`) :
  - `nearest` (défaut) : les fenêtres les plus proches dans le temps, même enregistrement
    compris — hors fenêtres qui chevauchent une annotation positive ou qui sont encadrées de
    positifs (faux négatifs suspects, n° 102) ; puis le même jour, puis un autre jour. Risque :
    si A. blanci chante tout l'enregistrement (H20), les voisines d'un positif en contiennent ;
  - `other_day` : même créneau horaire (± tolérance), un **autre** jour ;
  - `same_day` : même jour, les enregistrements les plus proches à au moins `min_gap_min`
    (jusqu'à `min_gap_min` + tolérance). Meilleur témoin du fond (même météo, même chœur),
    mais A. blanci chante par épisodes : le plus proche est aussi le plus exposé ;
  - `mixed` : moitié l'un, moitié l'autre (l'un complète l'autre s'il manque de fenêtres).
- Négatifs annotés : négatifs quel que soit le contexte ajouté par les encodeurs à fenêtre
  de 5–6 s (DECISIONS n° 85). Si A. blanci ne chante pas pendant les 3 s écoutées, qu'elle
  commence juste après est peu probable ; biais possible, gardé en tête.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Sequence

import numpy as np
import pandas as pd

from blanci.embedding.store import EmbeddingStore, gated_mask
from blanci.heads.signal_processing import GAP_RADIUS_S, surrounded_by_positives
from blanci.inputs.labels import (
    DEFAULT_EDGES_S,
    POSITIVE_LABELS,
    TARGET_CODES,
    UNCERTAIN_LABELS,
    edges_of,
    target_of,
)
from blanci.inputs.qc import EXCLUDING_FLAGS, excluding_flags, is_excluded

# « edge » : fenêtre qui ne fait qu'effleurer un intervalle annoté (jamais rangé dans labels).
EXCLUDED_LABELS = (*UNCERTAIN_LABELS, "uncertain", "edge")
# Recouvrement minimal d'un intervalle pour qu'une fenêtre soit positive : la moitié de
# l'intervalle ou de la fenêtre, plafonnée au seuil du bord coupé (n° 201). La moitié
# garantit, avec des fenêtres recouvrantes de moitié, au moins une fenêtre positive par
# intervalle ; les plafonds suivent la précision du tracé : le début d'un intervalle est posé
# sur l'attaque d'une note (0,07 s : l'attaque, qui porte l'essentiel), la fin dans sa
# décroissance, bien moins nette (0,2 s). Propres à chaque cible (`cibles.yaml` du détecteur,
# `labels.edges_of`) ; ceux-ci, par défaut, valent pour les étiquettes hors cibles.
MIN_INTERVAL_OVERLAP = 0.5
# Sources de labels qui sont le verdict d'un autre détecteur, pas une écoute du projet : les
# vérifications de BlanciNet (Biophonia) importées avec ses scores. Elles servent de vérité de
# comparaison, jamais d'exemples d'entraînement (sinon la tête apprend le jugement de BlanciNet).
DETECTOR_VERDICT_SOURCES = ("import",)
INTERVAL_START_S, INTERVAL_END_S = DEFAULT_EDGES_S
PAIRING_STRATEGIES = ("nearest", "other_day", "same_day", "mixed")


def target_y(data: pd.DataFrame, target: str) -> np.ndarray:
    """y d'une cible du détecteur (un contre les autres) : 1 pour les fenêtres positives dont le
    label dit cette cible (`labels.target_of`), 0 pour les autres, positives d'une autre cible
    comprises. Une seule cible : le `y` du jeu tel quel (un positif sans cible dite, ancien
    label de fenêtre, lui revient)."""
    y = data["y"].to_numpy().astype(int)
    if len(TARGET_CODES) == 1:
        return y
    targets = data["label"].map(target_of).to_numpy() if "label" in data else None
    if targets is None:
        raise ValueError("jeu sans label : impossible de séparer les cibles")
    return ((y == 1) & (targets == target)).astype(int)


def pairing_options(cfg: dict) -> dict:
    """Réglages des négatifs appariés lus dans la config, à passer tels quels (**) à
    `paired_negatives`, `training_set`, `embedded_training_set` et `benchmark_recordings`."""
    bench = cfg["benchmark"]
    return {
        "slot_tolerance_min": bench["slot_tolerance_min"],
        "utc_offset_h": cfg["recorder"]["filename_utc_offset_h"],
        "strategy": bench.get("pairing", "nearest"),
        "min_gap_min": bench.get("same_day_min_gap_min", 30),
        "gap_radius_s": cfg.get("signal_processing", {}).get("gap_radius_s", GAP_RADIUS_S),
    }


def _comment(conditions: str | None) -> str | None:
    if not conditions:
        return None
    return json.loads(conditions).get("comment") or None


def current_labels(con: sqlite3.Connection) -> pd.DataFrame:
    """Dernier label de chaque fenêtre annotée (une correction est une ligne plus récente),
    avec le commentaire de l'annotateur (`comment`, texte brut, vide s'il n'y en a pas)."""
    df = pd.read_sql_query(
        """SELECT l.label_id, l.window_id, l.label, l.quality, l.species, l.source,
                  l.conditions, w.recording_id, w.offset_s, w.dur_s
           FROM labels l JOIN windows w USING (window_id)
           WHERE l.label_id IN (SELECT MAX(label_id) FROM labels GROUP BY window_id)""",
        con,
    )
    df["comment"] = df["conditions"].map(_comment)
    return df.drop(columns="conditions")


def annotator_filter(
    annotator: str | Sequence[str | None] | None, column: str = "annotator"
) -> tuple[str, tuple]:
    """(condition SQL, paramètres) qui ne garde que ces annotateurs : un nom, ou une liste de
    noms tels qu'écrits dans la base (None dans la liste : les lignes sans annotateur, comme
    l'import de Biophonia). `annotator` None : pas de condition ("")."""
    if annotator is None:
        return "", ()
    names = [annotator] if isinstance(annotator, str) else list(annotator)
    given = tuple(n for n in names if n is not None)
    parts = [f"{column} IN ({', '.join('?' * len(given))})"] if given else []
    if len(given) < len(names):
        parts.append(f"{column} IS NULL")
    return f"({' OR '.join(parts)})" if parts else "0", given


def load_spans(
    con: sqlite3.Connection, annotator: str | Sequence[str | None] | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(extraits écoutés, intervalles) de l'annotation par intervalles. Les intervalles
    portent recording_id et `channel`, la piste écoutée quand ils ont été placés (celle de
    l'envoi, `conditions.channel_listened`, s'ils ne la disent pas ; vide si aucune), puis la
    bande de la fenêtre (`f_min_hz`, `f_max_hz`, vides en temps seulement), sa FME (`fme_hz`)
    et son commentaire ;
    `annotator` : seulement les extraits de cet annotateur, ou de ces
    annotateurs (`annotator_filter` ; masquage des autres dans le poste, §5)."""
    condition, params = annotator_filter(annotator)
    where = f"WHERE {condition}" if condition else ""
    where_joined = f"WHERE {annotator_filter(annotator, 's.annotator')[0]}" if condition else ""
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, other_label, quality, conditions "
        f"FROM spans {where} ORDER BY span_id",
        con,
        params=params,
    )
    spans["comment"] = spans["conditions"].map(_comment)
    spans = spans.drop(columns="conditions")
    intervals = pd.read_sql_query(
        "SELECT i.span_id, s.recording_id, i.start_s, i.end_s, i.label, i.quality, "
        "COALESCE(i.channel, json_extract(s.conditions, '$.channel_listened')) AS channel, "
        "i.f_min_hz, i.f_max_hz, i.fme_hz, i.comment "
        f"FROM intervals i JOIN spans s USING (span_id) {where_joined} "
        "ORDER BY i.interval_id",
        con,
        params=params,
    )
    return spans, intervals


def annotated_spans(con: sqlite3.Connection) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Export lisible de l'annotation par intervalles : (extraits, intervalles), avec le
    fichier, le site, le micro et l'heure de chaque enregistrement. Un extrait par ligne
    (intervalles résumés dans `intervalles`), un intervalle par ligne ; `valable` faux pour
    ceux qu'une réécoute plus récente a remplacés."""
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, other_label, classes, quality, species, "
        "conditions, annotator, source, created_at FROM spans ORDER BY span_id",
        con,
    )
    rec = recordings_info(con, spans["recording_id"])
    _, intervals = load_spans(con)
    valid = current_intervals(spans, intervals)
    intervals = intervals.merge(
        valid[["span_id", "start_s", "end_s", "label", "quality"]].assign(valable=True),
        on=["span_id", "start_s", "end_s", "label", "quality"],
        how="left",
    )
    intervals["valable"] = intervals["valable"].eq(True)
    conditions = spans["conditions"].map(lambda c: json.loads(c) if c else {})
    spans["comment"] = conditions.map(lambda c: c.get("comment"))
    spans["multiclass"] = conditions.map(lambda c: c.get("multiclass", True))
    spans["channel"] = pd.array(conditions.map(lambda c: c.get("channel_listened")), "Int64")
    intervals["channel"] = pd.array(intervals["channel"], "Int64")
    spans["classes"] = spans["classes"].map(lambda c: ", ".join(json.loads(c)) if c else "")
    quality = intervals["quality"].fillna("")
    text = (
        intervals["start_s"].map("{:.2f}".format)
        + "-"
        + intervals["end_s"].map("{:.2f}".format)
        + " "
        + intervals["label"]
        + quality.map(lambda q: f" ({q})" if q else "")
    )
    summary = text.groupby(intervals["span_id"]).agg("; ".join)
    # Une colonne par cible du détecteur (`n_blanci`…) : ses fenêtres tracées sur l'extrait,
    # douteuses comprises.
    target = intervals["label"].map(target_of)
    for code in TARGET_CODES:
        counts = intervals[target == code].groupby("span_id").size()
        spans[f"n_{code}"] = spans["span_id"].map(counts).fillna(0).astype(int)
    spans["intervalles"] = spans["span_id"].map(summary).fillna("")
    extracts = spans.drop(columns="conditions").merge(rec, on="recording_id", how="left")
    extracts = extracts[
        ["span_id", "path", "site", "mic_id", "start_utc", "start_s", "end_s",
         *(f"n_{code}" for code in TARGET_CODES), "intervalles", "other_label", "classes",
         "multiclass", "quality", "species", "comment", "annotator", "source", "created_at",
         "recording_id", "channel"]
    ]  # fmt: skip
    intervals = intervals.merge(rec, on="recording_id", how="left")[
        ["span_id", "path", "site", "mic_id", "start_utc", "start_s", "end_s", "label",
         "quality", "valable", "channel", "f_min_hz", "f_max_hz", "fme_hz", "comment"]
    ]  # fmt: skip
    return extracts, intervals


# Un extrait réécouté en recouvre un plus ancien d'au moins cette part du plus court des deux :
# même extrait, même avec d'autres bornes (une erreur corrigée). Deux extraits voisins qui se
# touchent à peine ne sont pas liés.
SAME_EXTRACT_OVERLAP = 0.5


def _last_version(i: int, replaced_by: dict[int, int]) -> int:
    while i in replaced_by:
        i = replaced_by[i]
    return i


def add_versions(extracts: pd.DataFrame) -> pd.DataFrame:
    """Versions successives d'un même extrait : même enregistrement, même annotateur (casse
    ignorée) et extraits qui se recouvrent d'au moins `SAME_EXTRACT_OVERLAP` du plus court,
    quelles que soient leurs bornes. Ajoute `version` (1 pour le premier envoi), `n_versions` et
    `remplace_par` (`span_id` de la dernière version, vide pour elle-même et pour un extrait
    jamais réécouté). `extracts` : `span_id`, `recording_id`, `start_s`, `end_s`, `annotator`,
    comme `annotated_spans`."""
    out = extracts.copy()
    out["version"], out["n_versions"] = 1, 1
    out["remplace_par"] = pd.array([pd.NA] * len(out), dtype="Int64")
    names = out["annotator"].fillna("").str.casefold()
    for _, group in out.groupby([out["recording_id"], names], sort=False):
        if len(group) < 2:
            continue
        group = group.sort_values("span_id")
        ids = group["span_id"].to_numpy()
        a, b = group["start_s"].to_numpy(float), group["end_s"].to_numpy(float)
        overlap = np.minimum(b[:, None], b[None, :]) - np.maximum(a[:, None], a[None, :])
        shortest = np.minimum((b - a)[:, None], (b - a)[None, :])
        same = overlap >= SAME_EXTRACT_OVERLAP * np.maximum(shortest, 1e-9)
        newer = np.triu(same, k=1)  # [i, j] : j (plus récent) recouvre i
        replaced_by = {
            i: int(np.flatnonzero(newer[i])[-1]) for i in range(len(ids)) if newer[i].any()
        }

        roots = np.array([_last_version(i, replaced_by) for i in range(len(ids))])
        for root in set(roots):
            members = np.flatnonzero(roots == root)
            rows = group.index[members]
            out.loc[rows, "n_versions"] = len(members)
            out.loc[rows, "version"] = np.arange(1, len(members) + 1)
            out.loc[group.index[members[members != root]], "remplace_par"] = int(ids[root])
    return out


def reannotations(extracts: pd.DataFrame) -> pd.DataFrame:
    """Un extrait réécouté par ligne : sa première et sa dernière version côte à côte (classes,
    intervalles, commentaire, date) et le nombre de versions. `extracts` : `annotated_spans`
    passé par `add_versions`."""
    columns = [
        "path", "site", "mic_id", "start_utc", "start_s", "end_s", "annotator", "n_versions",
        "span_avant", "span_apres", "date_avant", "date_apres", "classes_avant", "classes_apres",
        *(f"n_{c}_{w}" for c in TARGET_CODES for w in ("avant", "apres")),
        "intervalles_avant", "intervalles_apres",
        "commentaire_avant", "commentaire_apres", "recording_id",
    ]  # fmt: skip
    again = extracts[extracts["n_versions"] > 1].sort_values("span_id")
    if again.empty:
        return pd.DataFrame(columns=columns)
    rows = []
    final = again["remplace_par"].fillna(again["span_id"])  # la dernière version groupe les autres
    for _, group in again.groupby(final.astype("int64"), sort=False):
        first, last = group.iloc[0], group.iloc[-1]
        rows.append(
            {
                **{c: last[c] for c in ("path", "site", "mic_id", "start_utc", "start_s", "end_s")},
                "annotator": last["annotator"],
                "n_versions": len(group),
                "span_avant": first["span_id"],
                "span_apres": last["span_id"],
                "date_avant": first["created_at"],
                "date_apres": last["created_at"],
                "classes_avant": first["classes"],
                "classes_apres": last["classes"],
                **{f"n_{c}_avant": first[f"n_{c}"] for c in TARGET_CODES},
                **{f"n_{c}_apres": last[f"n_{c}"] for c in TARGET_CODES},
                "intervalles_avant": first["intervalles"],
                "intervalles_apres": last["intervalles"],
                "commentaire_avant": first["comment"],
                "commentaire_apres": last["comment"],
                "recording_id": last["recording_id"],
            }
        )
    return pd.DataFrame(rows, columns=columns).sort_values("date_apres").reset_index(drop=True)


def current_intervals(spans: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    """Intervalles encore valables : un extrait réécouté plus tard qui couvre entièrement un
    intervalle le remplace (correction en ajout seul, comme les labels). Un intervalle dont
    l'enregistrement n'a aucun extrait dans `spans` (filtré : jeu gelé) n'est pas corrigé."""
    if intervals.empty:
        return intervals
    keep = np.ones(len(intervals), dtype=bool)
    by_recording = {rid: g for rid, g in spans.groupby("recording_id")}
    span_id = intervals["span_id"].to_numpy()
    i0, i1 = intervals["start_s"].to_numpy(dtype=float), intervals["end_s"].to_numpy(dtype=float)
    for rid, at in intervals.groupby("recording_id", sort=False).indices.items():
        later = by_recording.get(rid)
        if later is None:
            continue
        covered = (
            (later["span_id"].to_numpy()[None, :] > span_id[at, None])
            & (later["start_s"].to_numpy(dtype=float)[None, :] <= i0[at, None] + 1e-6)
            & (later["end_s"].to_numpy(dtype=float)[None, :] >= i1[at, None] - 1e-6)
        )
        keep[at] = ~covered.any(axis=1)
    return intervals[keep].reset_index(drop=True)


ROUNDING_TOLERANCE_S = 0.006  # bornes d'extrait arrondies à 0,01 s : au plus 5 ms d'écart


def _within_union(
    w0: np.ndarray, w1: np.ndarray, s0: np.ndarray, s1: np.ndarray, eps: float = 1e-6
) -> np.ndarray:
    """Fenêtres [w0, w1] entièrement couvertes par la réunion des extraits [s0, s1], deux
    extraits qui se touchent ou se recouvrent (à 0,01 s près, les bornes sont arrondies) ne
    faisant qu'une plage."""
    order = np.argsort(s0)
    ranges: list[list[float]] = []
    for a, b in zip(s0[order], s1[order], strict=True):
        if ranges and a <= ranges[-1][1] + 0.01:
            ranges[-1][1] = max(ranges[-1][1], b)
        else:
            ranges.append([a, b])
    out = np.zeros(len(w0), dtype=bool)
    for a, b in ranges:
        out |= (w0 >= a - eps) & (w1 <= b + eps)
    return out


def _latest_index(mask: np.ndarray, ids: np.ndarray) -> int:
    """Rang du premier intervalle de l'extrait le plus récent parmi `mask`."""
    at = np.flatnonzero(mask)
    return int(at[ids[at] == ids[at].max()][0])


def interval_labels(
    spans: pd.DataFrame,
    intervals: pd.DataFrame,
    grid: pd.DataFrame,
    min_overlap: float = MIN_INTERVAL_OVERLAP,
    start_s: float | None = None,
    end_s: float | None = None,
    eps: float = 1e-6,
) -> pd.DataFrame:
    """Labels des fenêtres de grille déduits des intervalles (règle en tête du module).

    grid : window_id, recording_id, offset_s, dur_s. Renvoie window_id, recording_id,
    offset_s, label, y, quality, comment ; les fenêtres incertaines et les bords y sont
    (labels `<cible>_uncertain`, `edge`, y = 0) : à écarter pour l'entraînement
    (`EXCLUDED_LABELS`). Positive : une des cibles (`labels.TARGET_CODES`) y chante, label
    de la cible de l'intervalle le plus récent (`<cible>_chorus` si cette cible y est notée
    en chœur) ; une étiquette hors cibles (faux ami, autre taxon) ne la rend jamais positive
    et lui donne son label. Tampons : `start_s`, `end_s` pour tous les intervalles, sinon ceux
    de la cible de chacun (`labels.edges_of`)."""
    columns = ["window_id", "recording_id", "offset_s", "label", "y", "quality", "comment"]
    if spans.empty or grid.empty:
        return pd.DataFrame(columns=columns)
    # Seuls les enregistrements de la grille comptent (tout se joue enregistrement par
    # enregistrement) : le poste n'en demande que quelques centaines à chaque clic.
    wanted = set(grid["recording_id"])
    spans = spans[spans["recording_id"].isin(wanted)]
    intervals = intervals[intervals["recording_id"].isin(wanted)]
    if spans.empty:
        return pd.DataFrame(columns=columns)
    valid = current_intervals(spans, intervals)
    span_info = spans.set_index("span_id")
    rows = []
    grid = grid[grid["recording_id"].isin(set(spans["recording_id"]))]
    spans_of = dict(tuple(spans.groupby("recording_id")))
    valid_of = dict(tuple(valid.groupby("recording_id")))
    for rid, g in grid.groupby("recording_id"):
        w0 = g["offset_s"].to_numpy(dtype=float)
        w1 = w0 + g["dur_s"].to_numpy(dtype=float)
        sp = spans_of[rid]
        iv = valid_of.get(rid, valid.iloc[:0])
        s0, s1 = sp["start_s"].to_numpy(dtype=float), sp["end_s"].to_numpy(dtype=float)
        # Les bornes des extraits sont arrondies au centième : une fenêtre de la durée exacte du
        # fichier (52,653 s) dépasse de 3 ms l'extrait entier enregistré (0–52,65) et ne serait
        # plus « écoutée ». Tolérance d'arrondi, pas de chevauchement réel.
        tol = max(eps, ROUNDING_TOLERANCE_S)
        inside = (w0[:, None] >= s0[None, :] - tol) & (w1[:, None] <= s1[None, :] + tol)
        # Extraits voisins (30 s d'un enregistrement de 2 min) : une fenêtre à cheval sur leur
        # frontière est entièrement écoutée, elle n'est pas à écarter.
        covered = _within_union(w0, w1, s0, s1, tol)
        overlap_span = np.minimum(w1[:, None], s1[None, :]) - np.maximum(w0[:, None], s0[None, :])
        i0, i1 = iv["start_s"].to_numpy(dtype=float), iv["end_s"].to_numpy(dtype=float)
        common = np.minimum(w1[:, None], i1[None, :]) - np.maximum(w0[:, None], i0[None, :])
        touch = common > eps
        shorter = np.minimum((w1 - w0)[:, None], (i1 - i0)[None, :])
        # Seuil du bord coupé : le début de l'intervalle si la fenêtre commence avant lui, sa
        # fin sinon (une fenêtre qui contient l'intervalle ou y est contenue passe toujours).
        labels = iv["label"].to_numpy()
        edges = np.array([edges_of(lab) for lab in labels], dtype=float).reshape(-1, 2)
        first = edges[:, 0] if start_s is None else np.full(len(labels), start_s)
        last = edges[:, 1] if end_s is None else np.full(len(labels), end_s)
        cut = np.where(w0[:, None] <= i0[None, :] + eps, first[None, :], last[None, :])
        needed = np.minimum(min_overlap * shorter, cut)
        enough = touch & (common >= needed - eps)
        targets = np.array([target_of(lab) for lab in labels], dtype=object)
        # Hors cibles (faux amis, autres taxons) : jamais positifs, ils gardent leur label.
        friend = np.array([t is None for t in targets], dtype=bool)
        certain = ~friend & ~np.isin(labels, UNCERTAIN_LABELS)
        ids = iv["span_id"].to_numpy()
        own = iv["quality"].to_numpy(dtype=object) if "quality" in iv else np.full(len(iv), None)

        def latest(mask, ids=ids, own=own):
            """(infos de l'extrait, qualité) de l'intervalle le plus récent parmi `mask` : sa
            propre qualité, sinon celle de son extrait."""
            at = np.flatnonzero(mask)
            at = at[ids[at] == ids[at].max()]
            info = span_info.loc[ids[at[0]]]
            mine = [own[a] for a in at if own[a] is not None and own[a] == own[a]]
            return info, (mine[0] if mine else info["quality"])

        for j, (wid, off) in enumerate(zip(g["window_id"], g["offset_s"], strict=True)):
            hits = touch[j] & ~friend
            if (enough[j] & certain).any():
                k = enough[j] & certain
                code = targets[_latest_index(k, ids)]
                chorus = f"{code}_chorus"
                label = chorus if (labels[k] == chorus).any() else code
                (info, quality), y = latest(k), 1
            elif (hits & ~certain).any():
                code = targets[_latest_index(hits & ~certain, ids)]
                label, y = f"{code}_uncertain", 0
                info, quality = latest(hits & ~certain)
            elif hits.any():
                label, y = "edge", 0
                info, quality = latest(hits)
            elif (enough[j] & friend).any():
                label, y = labels[_latest_index(enough[j] & friend, ids)], 0
                info, quality = latest(enough[j] & friend)
            elif covered[j]:
                span_ids = sp["span_id"].to_numpy()
                if inside[j].any():  # un seul extrait la contient : le plus récent
                    chosen = span_ids[np.flatnonzero(inside[j])].max()
                else:  # à cheval : l'extrait qui en couvre le plus, le plus récent à égalité
                    top = overlap_span[j] >= overlap_span[j].max() - eps
                    chosen = span_ids[np.flatnonzero(top)].max()
                info = span_info.loc[chosen]
                label, y, quality = info["other_label"], 0, info["quality"]
            else:
                continue
            rows.append((wid, rid, off, label, y, quality, info["comment"]))
    return pd.DataFrame(rows, columns=columns)


def recordings_info(con: sqlite3.Connection, recording_ids: Iterable) -> pd.DataFrame:
    """(recording_id, path, site, mic_id, start_utc) des seuls `recording_ids` : lire toute la
    table `recordings` (près de 100 000 lignes) coûtait 0,7 s à chaque export du poste."""
    ids = json.dumps(sorted(set(recording_ids)))
    return pd.read_sql_query(
        "SELECT recording_id, path, site, mic_id, start_utc FROM recordings "
        "WHERE recording_id IN (SELECT value FROM json_each(?))",
        con,
        params=(ids,),
    )


def recordings_table(con: sqlite3.Connection) -> pd.DataFrame:
    df = pd.read_sql_query(
        "SELECT recording_id, path, dataset, site, mic_id, start_utc, duration_s, qc_flags "
        "FROM recordings",
        con,
    )
    df["point"] = df["site"].fillna("?") + "/" + df["mic_id"].fillna("?")  # groupe « micro »
    return df


def local_minutes(start_utc: pd.Series, utc_offset_h: float) -> pd.Series:
    """Minute du jour en heure locale."""
    t = pd.to_datetime(start_utc, utc=True) + pd.Timedelta(hours=utc_offset_h)
    return t.dt.hour * 60 + t.dt.minute


def local_days(start_utc: pd.Series, utc_offset_h: float) -> pd.Series:
    """Jour calendaire en heure locale (« même jour » des négatifs appariés)."""
    t = pd.to_datetime(start_utc, utc=True) + pd.Timedelta(hours=utc_offset_h)
    return t.dt.strftime("%Y-%m-%d")


def _pairing_pools(
    rec: pd.DataFrame,
    rid: str,
    strategy: str,
    slot_tolerance_min: float,
    min_gap_min: float,
    utc_offset_h: float,
) -> tuple[list[str], list[list[str]]]:
    """Enregistrements du même micro éligibles pour un positif : (autre jour, même jour).

    Le second est ordonné par proximité : une liste de rangs, chacun groupant les
    enregistrements à la même distance du positif (avant et après), du plus proche au plus loin.
    `rec` : indexé par recording_id, colonnes point, _minute, _day.
    """
    if strategy not in PAIRING_STRATEGIES:
        raise ValueError(f"stratégie inconnue : {strategy!r} (attendues : {PAIRING_STRATEGIES})")
    same_point = rec[(rec["point"] == rec.at[rid, "point"]) & (rec.index != rid)]
    minute, day = rec.at[rid, "_minute"], rec.at[rid, "_day"]
    other_day: list[str] = []
    same_day: list[list[str]] = []
    if strategy in ("other_day", "mixed", "nearest"):
        gap = (same_point["_minute"] - minute).abs()
        gap = np.minimum(gap, 24 * 60 - gap)
        other_day = same_point.index[(gap <= slot_tolerance_min) & (same_point["_day"] != day)]
        other_day = list(other_day)
    if strategy in ("same_day", "mixed", "nearest"):
        today = same_point[same_point["_day"] == day]
        gap = (today["_minute"] - minute).abs()
        kept = gap[(gap >= min_gap_min) & (gap <= min_gap_min + slot_tolerance_min)]
        same_day = [list(g.index) for _, g in kept.groupby(kept)]  # groupby trie les écarts
    return other_day, same_day


def transfer_labels(
    annotations: pd.DataFrame, grid: pd.DataFrame, eps: float = 1e-6
) -> pd.DataFrame:
    """Labels des fenêtres de grille. annotations : recording_id, offset_s, dur_s, label ;
    grid : window_id, recording_id, offset_s, dur_s (dur_s = fenêtre de l'encodeur)."""
    merged = grid.merge(annotations, on="recording_id", suffixes=("", "_ann"))
    g0, g1 = merged["offset_s"], merged["offset_s"] + merged["dur_s"]
    a0, a1 = merged["offset_s_ann"], merged["offset_s_ann"] + merged["dur_s_ann"]
    contains = (g0 <= a0 + eps) & (g1 >= a1 - eps)
    inside = (g0 >= a0 - eps) & (g1 <= a1 + eps)
    kept = merged[(contains | inside) & ~merged["label"].isin(EXCLUDED_LABELS)].copy()
    kept["y"] = kept["label"].isin(POSITIVE_LABELS).astype(int)
    conflicts = kept.groupby("window_id")["y"].nunique()
    kept = kept[~kept["window_id"].isin(conflicts[conflicts > 1].index)]
    kept = kept.sort_values("y", ascending=False).drop_duplicates("window_id")
    columns = ["window_id", "recording_id", "offset_s", "label", "y"]
    if "quality" in kept:  # qualité A/B/C de l'annotation : rappel par qualité (§6)
        columns.append("quality")
    if "comment" in kept:  # le commentaire de l'annotateur suit la fenêtre
        columns.append("comment")
    return kept[columns].reset_index(drop=True)


def paired_negatives(
    grid: pd.DataFrame,
    recordings: pd.DataFrame,
    positive_recording_ids: set[str],
    per_positive: int,
    slot_tolerance_min: float = 30,
    utc_offset_h: float = -3,
    seed: int = 0,
    strategy: str = "nearest",
    min_gap_min: float = 30,
    positive_windows: pd.DataFrame | None = None,
    gap_radius_s: float = GAP_RADIUS_S,
) -> pd.DataFrame:
    """`per_positive` fenêtres présumées négatives par enregistrement positif, du même micro,
    selon `strategy` (voir le module). Colonne `pairing` : same_recording, same_day ou
    other_day, pour comparer les sortes de négatifs.

    `nearest` a besoin de `positive_windows` (recording_id, offset_s, dur_s : les annotations
    positives) : dans l'enregistrement positif, une fenêtre qui chevauche une annotation
    positive n'est jamais tirée, ni une fenêtre encadrée d'annotations positives à moins de
    `gap_radius_s` (faux négatif suspect, DECISIONS n° 102). `grid` doit alors contenir les
    fenêtres des enregistrements positifs, avec `dur_s`.
    """
    rng = np.random.default_rng(seed)
    rec = recordings.set_index("recording_id").assign(
        _minute=lambda r: local_minutes(r["start_utc"], utc_offset_h),
        _day=lambda r: local_days(r["start_utc"], utc_offset_h),
    )
    rec = rec[~rec.index.duplicated()]
    candidates = grid[~grid["recording_id"].isin(positive_recording_ids)]
    by_recording = {rid: g.index.to_numpy() for rid, g in candidates.groupby("recording_id")}
    chosen: dict[int, str] = {}
    if strategy == "nearest":
        if positive_windows is None:
            raise ValueError("stratégie nearest : les annotations positives sont nécessaires")
        own = {
            rid: g
            for rid, g in grid[grid["recording_id"].isin(positive_recording_ids)].groupby(
                "recording_id"
            )
        }
        annotations = {rid: g for rid, g in positive_windows.groupby("recording_id")}

    def free(recording_ids: list[str]) -> list[int]:
        return [
            i
            for r in recording_ids
            if r in by_recording
            for i in by_recording[r]
            if i not in chosen
        ]

    def draw(pool: list[int], n: int, kind: str) -> int:
        if n <= 0 or not pool:
            return 0
        picked = rng.choice(pool, size=min(n, len(pool)), replace=False).tolist()
        chosen.update(dict.fromkeys(picked, kind))
        return len(picked)

    def draw_nearest(ranks: list[list[str]], n: int) -> int:
        taken = 0
        for rank in ranks:
            if taken >= n:
                break
            taken += draw(free(rank), n - taken, "same_day")
        return taken

    def draw_same_recording(rid: str, n: int) -> int:
        """Les fenêtres de l'enregistrement positif les plus proches d'une annotation positive,
        sans la chevaucher et sans être encadrées de positifs."""
        windows, positive = own.get(rid), annotations.get(rid)
        if windows is None or positive is None or n <= 0:
            return 0
        w0 = windows["offset_s"].to_numpy(dtype=float)
        w1 = w0 + windows["dur_s"].to_numpy(dtype=float)
        p0 = positive["offset_s"].to_numpy(dtype=float)
        p1 = p0 + positive["dur_s"].to_numpy(dtype=float)
        overlap = (w0[:, None] < p1[None, :] - 1e-6) & (w1[:, None] > p0[None, :] + 1e-6)
        gap = np.maximum(p0[None, :] - w1[:, None], w0[:, None] - p1[None, :]).clip(min=0)
        distance = gap.min(axis=1)
        suspect = surrounded_by_positives((w0 + w1) / 2, (p0 + p1) / 2, gap_radius_s)
        order = np.lexsort((w0, distance))
        picked = [
            windows.index[j]
            for j in order
            if not overlap[j].any() and not suspect[j] and windows.index[j] not in chosen
        ][:n]
        chosen.update(dict.fromkeys(picked, "same_recording"))
        return len(picked)

    for rid in sorted(positive_recording_ids):
        if rid not in rec.index:
            continue
        other_day, same_day = _pairing_pools(
            rec, rid, strategy, slot_tolerance_min, min_gap_min, utc_offset_h
        )
        if strategy == "nearest":  # même enregistrement, puis même jour, puis un autre jour
            taken = draw_same_recording(rid, per_positive)
            taken += draw_nearest(same_day, per_positive - taken)
            draw(free(other_day), per_positive - taken, "other_day")
        elif strategy == "other_day":
            draw(free(other_day), per_positive, "other_day")
        elif strategy == "same_day":
            draw_nearest(same_day, per_positive)
        else:  # mixed : moitié autre jour ; le même jour complète, puis l'autre jour
            taken = draw(free(other_day), (per_positive + 1) // 2, "other_day")
            taken += draw_nearest(same_day, per_positive - taken)
            draw(free(other_day), per_positive - taken, "other_day")
    rows = sorted(chosen)
    out = grid.loc[rows, ["window_id", "recording_id", "offset_s"]].copy()
    out["label"], out["y"] = "background_presumed", 0
    out["pairing"] = [chosen[i] for i in rows]
    return out.reset_index(drop=True)


def positive_annotations(
    labels: pd.DataFrame, exclude_recordings: set[str] | None = None
) -> pd.DataFrame:
    """Annotations positives courantes (recording_id, offset_s, dur_s), jeu gelé exclu."""
    positive = labels[labels["label"].isin(POSITIVE_LABELS)]
    if exclude_recordings:
        positive = positive[~positive["recording_id"].isin(exclude_recordings)]
    return positive[["recording_id", "offset_s", "dur_s"]].reset_index(drop=True)


def suspect_false_negatives(
    windows: pd.DataFrame,
    grid: pd.DataFrame,
    positive_windows: pd.DataFrame,
    radius: float = GAP_RADIUS_S,
) -> np.ndarray:
    """Pour chaque fenêtre négative de `windows` (window_id, recording_id, offset_s, y) : vrai
    si des annotations positives l'encadrent à moins de `radius` (même enregistrement)."""
    out = np.zeros(len(windows), dtype=bool)
    if windows.empty or positive_windows.empty:
        return out
    dur = grid.drop_duplicates("window_id").set_index("window_id")["dur_s"]
    half = dur.reindex(windows["window_id"]).fillna(0.0).to_numpy(dtype=float) / 2
    centers = windows["offset_s"].to_numpy(dtype=float) + half
    by_recording = {
        rid: (g["offset_s"] + g["dur_s"] / 2).to_numpy(dtype=float)
        for rid, g in positive_windows.groupby("recording_id")
    }
    negative = windows["y"].to_numpy() == 0
    rids = windows["recording_id"].to_numpy()
    for rid in set(rids[negative]) & set(by_recording):
        rows = np.flatnonzero(negative & (rids == rid))
        out[rows] = surrounded_by_positives(centers[rows], by_recording[rid], radius)
    return out


def _merge_labelled(*parts: pd.DataFrame) -> pd.DataFrame:
    """Fenêtres étiquetées par les annotations de fenêtres et par les intervalles : une
    fenêtre que les deux étiquettent en désaccord (positive / négative) est écartée."""
    parts = [p for p in parts if not p.empty]
    if not parts:
        return pd.DataFrame(columns=["window_id", "recording_id", "offset_s", "label", "y"])
    data = pd.concat(parts, ignore_index=True)
    conflicts = data.groupby("window_id")["y"].nunique()
    data = data[~data["window_id"].isin(conflicts[conflicts > 1].index)]
    return data.drop_duplicates("window_id", keep="last").reset_index(drop=True)


def _overlapping_windows(grid: pd.DataFrame, annotations: pd.DataFrame) -> set[str]:
    """Fenêtres de la grille qui chevauchent une de ces annotations (fenêtres de la base)."""
    if annotations.empty:
        return set()
    m = grid[["window_id", "recording_id", "offset_s", "dur_s"]].merge(
        annotations[["recording_id", "offset_s", "dur_s"]], on="recording_id", suffixes=("", "_a")
    )
    hit = (m["offset_s"] < m["offset_s_a"] + m["dur_s_a"] - 1e-6) & (
        m["offset_s"] + m["dur_s"] > m["offset_s_a"] + 1e-6
    )
    return set(m.loc[hit, "window_id"])


def _positive_intervals(spans: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    """Intervalles positifs valables, au format de `positive_annotations`."""
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    valid = valid[valid["label"].isin(POSITIVE_LABELS)]
    return pd.DataFrame(
        {
            "recording_id": valid["recording_id"],
            "offset_s": valid["start_s"],
            "dur_s": valid["end_s"] - valid["start_s"],
        }
    )


def training_set(
    con: sqlite3.Connection,
    grid: pd.DataFrame,
    per_positive: int = 0,
    slot_tolerance_min: float = 30,
    utc_offset_h: float = -3,
    seed: int = 0,
    exclude_recordings: set[str] | None = None,
    strategy: str = "nearest",
    min_gap_min: float = 30,
    gap_radius_s: float = GAP_RADIUS_S,
    detector_verdicts: bool = False,
) -> pd.DataFrame:
    """Fenêtres étiquetées de la grille (+ négatifs appariés présumés si per_positive > 0).

    `grid` = métadonnées du stock d'embeddings (window_id, recording_id, offset_s), avec dur_s.
    Renvoie aussi `row` (indice dans `grid`), `point` (groupe des folds) et `site`.
    `exclude_recordings` (le jeu gelé, §6) : ni leurs labels, ni leurs fenêtres comme
    négatifs appariés. `row` reste l'indice dans la grille complète.
    Colonne `suspect_fn` : négatif annoté encadré d'annotations positives à moins de
    `gap_radius_s` — faux négatif suspect, à réécouter ; il reste négatif (n° 85, 102).
    Une fenêtre écartée (« A. blanci ? », bord, incertaine : `EXCLUDED_LABELS`) n'est pas non
    plus tirée comme négatif présumé (n° 182).
    Les verdicts d'un autre détecteur (`DETECTOR_VERDICT_SOURCES` : vérifications de BlanciNet
    importées) ne sont pas des labels d'entraînement, sauf `detector_verdicts=True` (le jeu de
    Blancibird V0, qui les prenait). Leurs fenêtres ne sont ni visées ni évitées ; seuls les
    chants qu'ils valident restent à l'écart des négatifs présumés.
    """
    grid = grid.reset_index(drop=True)
    if exclude_recordings:
        grid = grid[~grid["recording_id"].isin(exclude_recordings)]
    every_label = current_labels(con)
    verdicts = every_label["source"].isin(DETECTOR_VERDICT_SOURCES)
    annotations = every_label if detector_verdicts else every_label[~verdicts]
    # Un chant validé par l'autre détecteur n'est pas un label, mais ce n'est pas non plus un
    # négatif présumé : ni sa fenêtre ni ses voisines ne sont tirées.
    validated = every_label[verdicts & every_label["label"].isin(POSITIVE_LABELS)]
    spans, intervals = load_spans(con)
    if exclude_recordings:
        spans = spans[~spans["recording_id"].isin(exclude_recordings)]
        intervals = intervals[intervals["span_id"].isin(spans["span_id"])]
    from_intervals = interval_labels(spans, intervals, grid)
    doubtful = from_intervals["label"].isin(EXCLUDED_LABELS)
    labeled = _merge_labelled(transfer_labels(annotations, grid), from_intervals[~doubtful])
    excluded_windows = (
        set(from_intervals.loc[doubtful, "window_id"])
        | set(annotations.loc[annotations["label"].isin(EXCLUDED_LABELS), "window_id"])
        | _overlapping_windows(grid, validated)
    )
    positive_parts = [
        positive_annotations(annotations, exclude_recordings),
        positive_annotations(validated, exclude_recordings),
        _positive_intervals(spans, intervals),
    ]
    positive_windows = pd.concat(
        [p for p in positive_parts if not p.empty] or positive_parts[:1], ignore_index=True
    )
    labeled["suspect_fn"] = suspect_false_negatives(labeled, grid, positive_windows, gap_radius_s)
    parts = [labeled.assign(presumed=False)]
    recordings = recordings_table(con)
    if per_positive > 0:
        positives = set(labeled.loc[labeled["y"] == 1, "recording_id"])
        negatives = paired_negatives(
            grid[~grid["window_id"].isin(set(labeled["window_id"]) | excluded_windows)],
            recordings,
            positives,
            per_positive,
            slot_tolerance_min,
            utc_offset_h,
            seed,
            strategy,
            min_gap_min,
            positive_windows,
            gap_radius_s,
        )
        parts.append(negatives.assign(presumed=True, suspect_fn=False))
    data = pd.concat(parts, ignore_index=True)
    row_of = pd.Series(grid.index.to_numpy(), index=grid["window_id"])
    data["row"] = row_of.loc[data["window_id"]].to_numpy()
    return data.merge(recordings[["recording_id", "point", "site"]], on="recording_id", how="left")


def embedded_training_set(
    con: sqlite3.Connection,
    store: EmbeddingStore,
    window_s: float,
    per_positive: int = 0,
    slot_tolerance_min: float = 30,
    utc_offset_h: float = -3,
    seed: int = 0,
    filters: dict | None = None,
    exclude_recordings: set[str] | None = None,
    strategy: str = "nearest",
    min_gap_min: float = 30,
    gap_radius_s: float = GAP_RADIUS_S,
    detector_verdicts: bool = False,
) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres étiquetées du stock d'un encodeur, avec leurs embeddings alignés.

    Point d'entrée commun du benchmark (§2) et de l'entraînement de la tête (§4) : les deux
    doivent voir exactement les mêmes labels et les mêmes négatifs appariés.
    """
    # Métadonnées d'abord, embeddings des seules fenêtres étiquetées ensuite : le stock entier
    # (plusieurs millions de fenêtres) ne tient pas en mémoire.
    paths, meta = store.load_meta(filters)
    if not len(meta):
        raise ValueError(f"aucun embedding pour {store.encoder_id} (filtres : {filters})")
    data = training_set(
        con,
        meta.assign(dur_s=window_s),
        per_positive=per_positive,
        slot_tolerance_min=slot_tolerance_min,
        utc_offset_h=utc_offset_h,
        seed=seed,
        exclude_recordings=exclude_recordings,
        strategy=strategy,
        min_gap_min=min_gap_min,
        gap_radius_s=gap_radius_s,
        detector_verdicts=detector_verdicts,
    )
    if data.empty:
        raise ValueError(f"aucune fenêtre étiquetée dans le stock de {store.encoder_id}")
    data["gated"] = gated_mask(meta)[data["row"].to_numpy()]  # seuillage en amont
    return data, store.load_rows(paths, data["row"].to_numpy())


def benchmark_recordings(
    con: sqlite3.Connection,
    slot_tolerance_min: float = 30,
    utc_offset_h: float = -3,
    exclude_flags: tuple[str, ...] = EXCLUDING_FLAGS,
    strategy: str = "nearest",
    min_gap_min: float = 30,
    gap_radius_s: float = GAP_RADIUS_S,
) -> pd.DataFrame:
    """Enregistrements dont le benchmark a besoin : les annotés, plus les candidats aux
    négatifs appariés de la stratégie `strategy` (même micro, sans positif).

    C'est tout ce que `paired_negatives` peut tirer : encoder ce sous-ensemble suffit au §2,
    sans passer les 29 000 enregistrements dans chaque encodeur. Colonne `role` ∈
    {labelled, paired_candidate}. Un candidat signalé (drapeaux QC) est écarté.
    """
    recordings = recordings_table(con)
    labels = current_labels(con)
    labels = labels[~labels["label"].isin(EXCLUDED_LABELS)]
    spans, intervals = load_spans(con)
    labelled = set(labels["recording_id"]) | set(spans["recording_id"])
    positives = set(labels.loc[labels["label"].isin(POSITIVE_LABELS), "recording_id"]) | set(
        _positive_intervals(spans, intervals)["recording_id"]
    )

    flagged = recordings["qc_flags"].map(lambda q: is_excluded(q, exclude_flags))
    rec = recordings.set_index("recording_id").assign(
        _minute=lambda r: local_minutes(r["start_utc"], utc_offset_h),
        _day=lambda r: local_days(r["start_utc"], utc_offset_h),
    )
    rec = rec[~rec.index.duplicated()]
    usable = set(recordings.loc[~flagged, "recording_id"])
    candidates: set[str] = set()
    for rid in positives:
        if rid not in rec.index:
            continue
        other_day, same_day = _pairing_pools(
            rec, rid, strategy, slot_tolerance_min, min_gap_min, utc_offset_h
        )
        candidates.update(r for r in other_day if r in usable)
        candidates.update(r for rank in same_day for r in rank if r in usable)
    candidates -= positives

    out = recordings[recordings["recording_id"].isin(labelled | candidates)].copy()
    out["role"] = np.where(out["recording_id"].isin(labelled), "labelled", "paired_candidate")
    return out.sort_values("path").reset_index(drop=True)


def benchmark_subset(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Enregistrements à encoder pour le benchmark : annotés + candidats des **deux**
    stratégies de négatifs appariés (autre jour et même jour). Changer `benchmark.pairing`
    ne demande alors pas de nouvel encodage. Candidats écartés selon les drapeaux du détecteur
    (`qc.excluding_flags`)."""
    return benchmark_recordings(
        con,
        **(pairing_options(cfg) | {"strategy": "mixed", "exclude_flags": excluding_flags(cfg)}),
    )


def benchmark_folds(
    con: sqlite3.Connection,
    n_splits: int = 5,
    seed: int = 0,
    exclude_recordings: set[str] | None = None,
    detector_verdicts: bool = False,
) -> dict[str, int]:
    """Fold de chaque point (micro), commun à tous les modèles (DECISIONS n° 91).

    Calculé sur les enregistrements annotés, par labels de fenêtres ou par intervalles (hors
    jeu gelé `exclude_recordings`), jamais sur les fenêtres d'un encodeur : deux encodeurs,
    une baseline ou une fusion voient exactement les mêmes micros tenus à l'écart dans chaque
    fold. Un enregistrement est positif s'il a un label positif ou un intervalle positif
    valable (n° 182). Les verdicts d'un autre détecteur ne comptent pas, comme dans
    `training_set` (sauf `detector_verdicts=True`).
    """
    from blanci.evaluation.evaluate import fold_assignment

    labels = current_labels(con)
    if not detector_verdicts:
        labels = labels[~labels["source"].isin(DETECTOR_VERDICT_SOURCES)]
    labels = labels[~labels["label"].isin(EXCLUDED_LABELS)]
    spans, intervals = load_spans(con)
    if exclude_recordings:
        labels = labels[~labels["recording_id"].isin(exclude_recordings)]
        spans = spans[~spans["recording_id"].isin(exclude_recordings)]
    positives = set(labels.loc[labels["label"].isin(POSITIVE_LABELS), "recording_id"]) | set(
        _positive_intervals(spans, intervals)["recording_id"]
    )
    annotated = sorted(set(labels["recording_id"]) | set(spans["recording_id"]))
    per_recording = pd.Series([rid in positives for rid in annotated], index=annotated)
    points = recordings_table(con).set_index("recording_id")["point"]
    points = points[~points.index.duplicated()]
    known = per_recording.index.intersection(points.index)
    return fold_assignment(
        points.loc[known].to_numpy(), per_recording.loc[known].to_numpy(), n_splits, seed
    )


def folds_for(
    con: sqlite3.Connection, cfg: dict, detector_verdicts: bool = False
) -> dict[str, int]:
    """`benchmark_folds` avec les réglages de la config (folds, graine, jeu gelé exclu)."""
    from blanci.inputs.frozen import frozen_recordings

    return benchmark_folds(
        con,
        cfg["head"]["n_splits"],
        cfg["head"]["seed"],
        frozen_recordings(cfg),
        detector_verdicts=detector_verdicts,
    )
