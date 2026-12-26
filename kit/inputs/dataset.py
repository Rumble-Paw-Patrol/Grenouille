"""Jeux d'apprentissage et d'évaluation.

Labels courants, transfert vers la grille, jeu d'entraînement (fenêtres écoutées seulement).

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
- Seulement des fenêtres écoutées (DECISIONS n° 231) : un négatif est une fenêtre entièrement
  écoutée sans la cible. Plus aucun négatif *présumé* (fenêtre jamais écoutée, tirée près des
  positifs, ancien `benchmark.negatives_per_positive`) : il pouvait contenir un chant non
  annoté et l'apprendre comme du fond.
- Négatifs annotés : négatifs quel que soit le contexte ajouté par les encodeurs à fenêtre
  de 5–6 s (DECISIONS n° 85). Si A. blanci ne chante pas pendant les 3 s écoutées, qu'elle
  commence juste après est peu probable ; biais possible, gardé en tête.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

import numpy as np
import pandas as pd

from kit.core.heures import local_datetimes
from kit.embedding.store import EmbeddingStore, gated_mask
from kit.heads.signal_processing import GAP_RADIUS_S, surrounded_by_positives
from kit.inputs.labels import (
    DEFAULT_EDGES_S,
    POSITIVE_LABELS,
    TARGET_CODES,
    TARGET_SINCE,
    UNCERTAIN_LABELS,
    UNKNOWN_PREFIX,
    config_for,
    edges_of,
    is_unknown,
    searched_on,
    target_of,
)

# « edge » : fenêtre qui ne fait qu'effleurer un intervalle annoté (jamais rangé dans labels).
EXCLUDED_LABELS = (*UNCERTAIN_LABELS, "uncertain", "edge")
# Label des fenêtres qui touchent un intervalle reçu inconnu (`inconnu_…`, S99 de l'audit de
# portabilité) sans cible certaine : écartées, comme un doute sur toutes les cibles.
UNKNOWN_EXCLUDED = "uncertain"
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


# Plusieurs cibles (S37, S41 de l'audit de portabilité) : colonnes des fenêtres tirées des
# intervalles, cibles séparées par « | ». `targets_present` : cibles certaines dans la fenêtre
# (toutes, pas seulement celle du label) ; `targets_excluded` : cibles pour lesquelles la
# fenêtre ne juge rien (douteuse ou au bord d'un intervalle de cette cible, ou cible non
# cherchée dans l'extrait, `conditions.targets`, ou ce jour-là, `labels.searched_on`). Absentes à
# une cible ; pour les fenêtres étiquetées une à une, le label dit la cible présente, et la
# seconde n'existe que si une cible a une date (`cherchee_depuis` de `cibles.yaml`).
TARGETS_PRESENT, TARGETS_EXCLUDED = "targets_present", "targets_excluded"


def _has_target(values: pd.Series, target: str) -> np.ndarray:
    return values.fillna("").map(lambda s: target in str(s).split("|")).to_numpy(dtype=bool)


def target_y(data: pd.DataFrame, target: str) -> np.ndarray:
    """y d'une cible du détecteur (un contre les autres) : 1 pour les fenêtres positives où
    cette cible est certaine (`targets_present`, sinon le label : `labels.target_of`), 0 pour
    les autres, positives d'une autre cible comprises. Une fenêtre où chantent deux cibles est
    positive pour chacune (S41). Une seule cible : le `y` du jeu tel quel (un positif sans cible
    dite, ancien label de fenêtre, lui revient). Les fenêtres qui ne jugent pas la cible
    (`target_mask`) restent dans le résultat : `select_target` les retire."""
    y = data["y"].to_numpy().astype(int)
    if len(TARGET_CODES) == 1:
        return y
    targets = data["label"].map(target_of).to_numpy() if "label" in data else None
    if targets is None:
        raise ValueError("jeu sans label : impossible de séparer les cibles")
    out = (y == 1) & (targets == target)
    if TARGETS_PRESENT in data:
        present = data[TARGETS_PRESENT]
        known = present.notna().to_numpy()
        out = np.where(known, (y == 1) & _has_target(present, target), out)
    return out.astype(int)


def target_mask(data: pd.DataFrame, target: str) -> np.ndarray:
    """Fenêtres de `data` qui jugent la cible `target` : toutes, sauf celles douteuses ou au
    bord pour elle, ou prises dans un extrait où elle n'était pas cherchée (`targets_excluded`,
    S37 et S41). Une seule cible : toutes."""
    if len(TARGET_CODES) == 1 or TARGETS_EXCLUDED not in data:
        return np.ones(len(data), dtype=bool)
    return ~_has_target(data[TARGETS_EXCLUDED], target)


def select_target(
    data: pd.DataFrame, target: str, X: np.ndarray | None = None
) -> tuple[pd.DataFrame, np.ndarray | None]:
    """(fenêtres qui jugent `target`, leurs embeddings) avec `y` = celui de la cible
    (`target_y`, `target_mask`) : le jeu d'une cible, un contre les autres. Une seule cible :
    `data` et `X` tels quels (mêmes objets)."""
    if len(TARGET_CODES) == 1:
        return data, X
    keep = target_mask(data, target)
    y = target_y(data, target)
    out = data[keep].reset_index(drop=True).assign(y=y[keep])
    return out, (None if X is None else X[keep])


NO_LISTENED_NEGATIVE = (
    "aucun négatif écouté : seules les fenêtres écoutées comptent (DECISIONS n° 231), et un "
    "clip ou un enregistrement que les annotations ne listent pas ne donne plus aucun négatif. "
    "Déclarer les clips écoutés sans la cible (table « fond » de leurs bornes dans "
    "annotations_recues/, import complet au clic 1) ou écouter une file du poste (4_annoter)"
)


def single_class_error(encoder_id: str, y: np.ndarray, which: str = "") -> ValueError:
    """Erreur d'un jeu étiqueté à une seule classe, qui dit laquelle manque : sans négatif,
    la marche à suivre (`NO_LISTENED_NEGATIVE`) ; sans positif, « aucun positif ». Le texte
    garde « une seule classe » (`pipeline.explain`)."""
    values = set(np.unique(np.asarray(y)).tolist())
    cause = NO_LISTENED_NEGATIVE if values == {1} else "aucun positif annoté"
    return ValueError(f"{encoder_id}{which} : une seule classe dans le jeu étiqueté ({cause})")


def gap_radius_of(cfg: dict, target: str | None = None) -> float:
    """Rayon des faux négatifs suspects (n° 102) lu dans la config, pour `training_set` ; avec
    `target`, ou pour un détecteur à une cible, celui de la cible si elle en a un (bloc
    `ecologie`, `labels.config_for`, S44) : la persistance de sa fusion, ses trous à réécouter.
    Sans `target` à plusieurs cibles : celui du détecteur (`suspect_fn` de `training_set`, sur la
    réunion des positifs, qu'aucun apprentissage ne lit)."""
    if target is not None or len(TARGET_CODES) == 1:
        cfg = config_for(cfg, target)
    return cfg.get("signal_processing", {}).get("gap_radius_s", GAP_RADIUS_S)


def _comment(conditions: str | None) -> str | None:
    if not conditions:
        return None
    return json.loads(conditions).get("comment") or None


def _searched(conditions: str | None, created_at: Any) -> str | None:
    """Cibles cherchées dans un extrait (« strix|pulsatrix ») : `conditions.targets` ; si l'envoi
    ne les dit pas (envoi d'avant S37, import), celles qu'on cherchait ce jour-là
    (`labels.searched_on`). None : toutes."""
    targets = json.loads(conditions).get("targets") if conditions else None
    targets = targets or searched_on(created_at)
    return "|".join(targets) if targets else None


def current_labels(con: sqlite3.Connection) -> pd.DataFrame:
    """Dernier label de chaque fenêtre annotée (une correction est une ligne plus récente),
    avec le commentaire de l'annotateur (`comment`, texte brut, vide s'il n'y en a pas).
    Plusieurs cibles dont une ajoutée depuis (`cherchee_depuis`) : `targets_excluded`, les cibles
    que ce label ne juge pas, parce qu'on ne les cherchait pas encore."""
    df = pd.read_sql_query(
        """SELECT l.label_id, l.window_id, l.label, l.quality, l.species, l.source,
                  l.conditions, l.created_at, w.recording_id, w.offset_s, w.dur_s
           FROM labels l JOIN windows w USING (window_id)
           WHERE l.label_id IN (SELECT MAX(label_id) FROM labels GROUP BY window_id)""",
        con,
    )
    df["comment"] = df["conditions"].map(_comment)
    if len(TARGET_CODES) > 1 and TARGET_SINCE:
        unsearched = [
            sorted(set(TARGET_CODES) - set(searched_on(day) or TARGET_CODES) - {target_of(label)})
            for day, label in zip(df["created_at"], df["label"], strict=True)
        ]
        df[TARGETS_EXCLUDED] = pd.Series(
            ["|".join(codes) or None for codes in unsearched], index=df.index, dtype=object
        )
    return df.drop(columns=["conditions", "created_at"])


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


def _searched_column(spans: pd.DataFrame) -> pd.Series:
    """`_searched` de chaque extrait (`conditions`, `created_at`)."""
    values = [
        _searched(c, day) for c, day in zip(spans["conditions"], spans["created_at"], strict=True)
    ]
    return pd.Series(values, index=spans.index, dtype=object)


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
        "SELECT span_id, recording_id, start_s, end_s, other_label, quality, conditions, "
        f"created_at FROM spans {where} ORDER BY span_id",
        con,
        params=params,
    )
    spans["comment"] = spans["conditions"].map(_comment)
    if len(TARGET_CODES) > 1:  # S37 : cibles cherchées dans l'extrait (vide : toutes)
        spans["searched"] = _searched_column(spans)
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
    ceux qu'une réécoute plus récente a remplacés. Plusieurs cibles : colonne `searched` des
    extraits, les cibles cherchées (« strix|pulsatrix », vide : toutes), relue par
    `service.import_annotations` ; sans elle, un extrait d'un projet « strix » reçu d'un autre
    poste redevenait un négatif de pulsatrix (reste de S37 de l'audit de portabilité)."""
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, other_label, classes, quality, species, "
        "conditions, annotator, source, created_at FROM spans ORDER BY span_id",
        con,
    )
    rec = recordings_info(con, spans["recording_id"])
    _, intervals = load_spans(con)
    valid = current_intervals(spans, intervals)
    # Deux fenêtres de mêmes bornes et même étiquette, de bandes différentes, ont la même
    # validité (elle ne dépend que de l'extrait et des bornes) : une seule ligne à droite, sinon
    # la jointure les multiplie.
    key = ["span_id", "start_s", "end_s", "label", "quality"]
    intervals = intervals.merge(
        valid[key].drop_duplicates().assign(valable=True), on=key, how="left"
    )
    intervals["valable"] = intervals["valable"].eq(True)
    conditions = spans["conditions"].map(lambda c: json.loads(c) if c else {})
    spans["comment"] = conditions.map(lambda c: c.get("comment"))
    spans["multiclass"] = conditions.map(lambda c: c.get("multiclass", True))
    spans["channel"] = pd.array(conditions.map(lambda c: c.get("channel_listened")), "Int64")
    several = ["searched"] if len(TARGET_CODES) > 1 else []
    if several:
        spans["searched"] = _searched_column(spans).fillna("")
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
         "recording_id", "channel", *several]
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
    comme `annotated_spans`. Versions ordonnées par date d'écoute puis `span_id`
    (`version_rank`, comme `current_intervals` : S93 de l'audit de portabilité)."""
    out = extracts.copy()
    out["version"], out["n_versions"] = 1, 1
    out["remplace_par"] = pd.array([pd.NA] * len(out), dtype="Int64")
    rank = version_rank(out)
    names = out["annotator"].fillna("").str.casefold()
    for _, group in out.groupby([out["recording_id"], names], sort=False):
        if len(group) < 2:
            continue
        group = group.iloc[np.argsort(group["span_id"].map(rank).to_numpy(), kind="stable")]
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
    again = extracts[extracts["n_versions"] > 1]
    if not again.empty:  # S93 : première et dernière version par date d'écoute (`version_rank`)
        again = again.iloc[
            np.argsort(again["span_id"].map(version_rank(again)).to_numpy(), kind="stable")
        ]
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


def version_rank(spans: pd.DataFrame) -> dict[Any, int]:
    """{span_id : rang de la version}, du plus ancien au plus récent : par date d'écoute
    (`created_at`) puis `span_id` (S93 de l'audit de portabilité : un envoi du 01/12 importé
    après une réécoute locale du 09/12 a un `span_id` plus grand, il ne doit pas la remplacer).
    Sans colonne `created_at` (tableau fait à la main), ou date illisible : l'ordre des
    `span_id`, comme avant."""
    if spans.empty:
        return {}
    ids = spans["span_id"]
    if "created_at" not in spans:
        return {sid: int(sid) for sid in ids}
    when = pd.to_datetime(spans["created_at"], utc=True, errors="coerce", format="mixed")
    if when.isna().any():  # une date manque : l'ordre des span_id pour tous
        return {sid: int(sid) for sid in ids}
    order = pd.DataFrame({"when": when.to_numpy(), "span_id": ids.to_numpy()}).sort_values(
        ["when", "span_id"], kind="stable"
    )
    return {sid: rank for rank, sid in enumerate(order["span_id"])}


def current_intervals(spans: pd.DataFrame, intervals: pd.DataFrame) -> pd.DataFrame:
    """Intervalles encore valables : un extrait réécouté plus tard qui couvre entièrement un
    intervalle le remplace (correction en ajout seul, comme les labels). « Plus tard » : par
    date d'écoute, puis `span_id` (`version_rank`, S93). Un intervalle dont l'enregistrement
    n'a aucun extrait dans `spans` (filtré : jeu gelé) n'est pas corrigé."""
    if intervals.empty:
        return intervals
    keep = np.ones(len(intervals), dtype=bool)
    rank = version_rank(spans)
    by_recording = {rid: g for rid, g in spans.groupby("recording_id")}
    span_id = np.array([rank.get(s, -1) for s in intervals["span_id"]])
    i0, i1 = intervals["start_s"].to_numpy(dtype=float), intervals["end_s"].to_numpy(dtype=float)
    for rid, at in intervals.groupby("recording_id", sort=False).indices.items():
        later = by_recording.get(rid)
        if later is None:
            continue
        later_rank = np.array([rank[s] for s in later["span_id"]])
        covered = (
            (later_rank[None, :] > span_id[at, None])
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
    """Rang du premier intervalle de l'extrait le plus récent parmi `mask` (`ids` : rang de
    version de chaque intervalle, `version_rank`)."""
    at = np.flatnonzero(mask)
    return int(at[ids[at] == ids[at].max()][0])


def recording_durations(con: sqlite3.Connection) -> dict[str, float]:
    """{recording_id : durée en s} de la base, pour `interval_labels(durations=…)` (S83)."""
    rows = con.execute("SELECT recording_id, duration_s FROM recordings").fetchall()
    return {rid: float(d) for rid, d in rows if d is not None}


def interval_labels(
    spans: pd.DataFrame,
    intervals: pd.DataFrame,
    grid: pd.DataFrame,
    min_overlap: float = MIN_INTERVAL_OVERLAP,
    start_s: float | None = None,
    end_s: float | None = None,
    eps: float = 1e-6,
    durations: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Labels des fenêtres de grille déduits des intervalles (règle en tête du module).

    `durations` ({recording_id : durée en s}, facultatif) : la fin d'une fenêtre est bornée à
    la durée de son enregistrement avant de juger ce qu'elle voit (S83 de l'audit de
    portabilité) : la fenêtre nominale de 5 s d'un clip de 2,5 s (complétée de zéros par
    l'encodeur) est écoutée dès que le clip entier l'est, au lieu d'être sautée.

    grid : window_id, recording_id, offset_s, dur_s. Renvoie window_id, recording_id,
    offset_s, label, y, quality, comment ; les fenêtres incertaines et les bords y sont
    (labels `<cible>_uncertain`, `edge`, y = 0) : à écarter pour l'entraînement
    (`EXCLUDED_LABELS`). Positive : une des cibles (`labels.TARGET_CODES`) y chante, label
    de la cible de l'intervalle le plus récent (`<cible>_chorus` si cette cible y est notée
    en chœur) ; une étiquette hors cibles (faux ami, autre taxon) ne la rend jamais positive
    et lui donne son label. Une étiquette reçue inconnue (`inconnu_…`, S99) est un doute sur
    toutes les cibles : la fenêtre qui la touche sans cible certaine est écartée (label
    `uncertain`). Tampons : `start_s`, `end_s` pour tous les intervalles, sinon ceux
    de la cible de chacun (`labels.edges_of`).

    Plusieurs cibles (S37, S41) : en plus, `targets_present` (toutes les cibles certaines de la
    fenêtre, quel que soit l'ordre des intervalles) et `targets_excluded` (cibles douteuses ou
    au bord dans la fenêtre sans y être certaines, et cibles non cherchées dans l'extrait :
    colonne `searched` de `spans`, vide = toutes) ; `target_y` et `target_mask` les lisent.
    Une fenêtre douteuse ou au bord sans aucune cible certaine reste écartée pour toutes."""
    columns = ["window_id", "recording_id", "offset_s", "label", "y", "quality", "comment"]
    multi = len(TARGET_CODES) > 1
    if multi:
        columns += [TARGETS_PRESENT, TARGETS_EXCLUDED]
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
    rank = version_rank(spans)  # S93 : « le plus récent » par date d'écoute
    span_info = spans.set_index("span_id")
    # Une ligne par extrait, lue une fois : `.loc` à chaque fenêtre coûtait 1,5 s sur la grille
    # des 650 enregistrements écoutés de Blanci (tirage au hasard, relecture du lot 6).
    info_cache: dict = {}

    def span_row(span_id):
        if span_id not in info_cache:
            info_cache[span_id] = span_info.loc[span_id]
        return info_cache[span_id]

    rows = []
    grid = grid[grid["recording_id"].isin(set(spans["recording_id"]))]
    spans_of = dict(tuple(spans.groupby("recording_id")))
    valid_of = dict(tuple(valid.groupby("recording_id")))
    for rid, g in grid.groupby("recording_id"):
        w0 = g["offset_s"].to_numpy(dtype=float)
        w1 = w0 + g["dur_s"].to_numpy(dtype=float)
        length = (durations or {}).get(rid)
        if length is not None and length == length and length > 0:  # S83 : fin du fichier
            w1 = np.maximum(np.minimum(w1, float(length)), w0)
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
        # Étiquette reçue inconnue (S99) : peut-être une cible, un doute sur toutes.
        unknown = np.array([is_unknown(lab) for lab in labels], dtype=bool)
        # Hors cibles (faux amis, autres taxons) : jamais positifs, ils gardent leur label.
        friend = np.array([t is None for t in targets], dtype=bool) & ~unknown
        certain = ~friend & ~unknown & ~np.isin(labels, UNCERTAIN_LABELS)
        ids = iv["span_id"].to_numpy()
        ranks = np.array([rank.get(s, -1) for s in ids], dtype=np.int64)
        own = iv["quality"].to_numpy(dtype=object) if "quality" in iv else np.full(len(iv), None)

        def latest(mask, ids=ids, ranks=ranks, own=own):
            """(infos de l'extrait, qualité) de l'intervalle le plus récent parmi `mask` : sa
            propre qualité, sinon celle de son extrait."""
            at = np.flatnonzero(mask)
            at = at[ranks[at] == ranks[at].max()]
            info = span_row(ids[at[0]])
            mine = [own[a] for a in at if own[a] is not None and own[a] == own[a]]
            return info, (mine[0] if mine else info["quality"])

        for j, (wid, off) in enumerate(zip(g["window_id"], g["offset_s"], strict=True)):
            hits = touch[j] & ~friend
            if multi:
                sure = set(targets[enough[j] & certain])
                unsure = set(targets[hits & ~(enough[j] & certain)]) - sure - {None}
                if (hits & unknown).any():  # S99 : inconnue, un doute sur chaque cible
                    unsure |= set(TARGET_CODES) - sure
            if (enough[j] & certain).any():
                k = enough[j] & certain
                code = targets[_latest_index(k, ranks)]
                chorus = f"{code}_chorus"
                label = chorus if (labels[k] == chorus).any() else code
                (info, quality), y = latest(k), 1
            elif (hits & ~certain).any():
                code = targets[_latest_index(hits & ~certain, ranks)]
                label, y = (f"{code}_uncertain" if code else UNKNOWN_EXCLUDED), 0
                info, quality = latest(hits & ~certain)
            elif hits.any():
                label, y = "edge", 0
                info, quality = latest(hits)
            elif (enough[j] & friend).any():
                label, y = labels[_latest_index(enough[j] & friend, ranks)], 0
                info, quality = latest(enough[j] & friend)
            elif covered[j]:
                span_ids = sp["span_id"].to_numpy()
                span_ranks = np.array([rank[s] for s in span_ids])
                if inside[j].any():  # un seul extrait la contient : le plus récent
                    at = np.flatnonzero(inside[j])
                else:  # à cheval : l'extrait qui en couvre le plus, le plus récent à égalité
                    at = np.flatnonzero(overlap_span[j] >= overlap_span[j].max() - eps)
                chosen = span_ids[at[np.argmax(span_ranks[at])]]
                info = span_row(chosen)
                label, y, quality = info["other_label"], 0, info["quality"]
            else:
                continue
            row = (wid, rid, off, label, y, quality, info["comment"])
            if multi:
                searched = info.get("searched")
                unsearched = (
                    set(TARGET_CODES) - set(str(searched).split("|"))
                    if isinstance(searched, str) and searched
                    else set()
                )
                out = (unsure | unsearched) - sure
                row += ("|".join(sorted(sure)), "|".join(sorted(out)) or None)
            rows.append(row)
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
    df["point"] = point_of(df)  # groupe « micro »
    return df


def point_of(recordings: pd.DataFrame) -> pd.Series:
    """Le point de chaque enregistrement (`dataset`, `site`, `mic_id`) : « site/micro », et
    « jeu/site/micro » pour un couple site/micro qui revient dans plusieurs jeux (S81 de l'audit
    de portabilité : deux partenaires qui nomment leurs dossiers S1/M1 faisaient un seul point,
    et folds, tirage avec remise, centrage par micro les confondaient). Blanci, dont aucun
    couple ne revient d'un jeu à l'autre, garde ses points (et ses folds).

    Limite : le nom dépend de toute la table. Un jeu ajouté qui reprend un couple site/micro
    d'un jeu déjà là renomme aussi les points de ce jeu-là : folds (`fold_assignment` sur les
    noms), jeux gelés et empreintes hors-fold tirés avant sont à refaire (`kit … ingest` le
    dit). Un même enregistreur reposé au même site dans deux jeux-campagnes fait deux points."""
    site = recordings["site"].fillna("?").astype(str)
    point = site + "/" + recordings["mic_id"].fillna("?").astype(str)
    dataset = recordings["dataset"].fillna("?").astype(str)
    shared = dataset.groupby(point).transform("nunique") > 1
    return point.where(~shared, dataset + "/" + point)


# B22 de l'audit de portabilité : un détecteur qui tient sur un seul point est jugé par
# enregistrement, ce que ses rapports disent.
INTRA_POINT = (
    "évaluation intra-point, pas hors site : le détecteur n'a qu'un point (micro), les folds "
    "tiennent des enregistrements à l'écart"
)


def fold_groups(recordings: pd.DataFrame) -> pd.Series:
    """Groupe des folds de chaque enregistrement de `recordings` (`recordings_table`, la table
    entière) : son point (micro). Quand tout le détecteur tient sur un seul point (hydrophone
    unique, AudioMoth seul, clips vidés à plat dans `audio/<jeu>/`), l'enregistrement lui-même,
    « <point>#<recording_id> » : avant, aucun fold groupé n'était possible et le détecteur ne
    scorait jamais (B22 de l'audit de portabilité). L'évaluation est alors intra-point, pas
    hors site (`INTRA_POINT`). Un détecteur à plusieurs points (Blanci) garde ses folds."""
    point = recordings["point"]
    if point.nunique() != 1:
        return point
    return point.astype(str) + "#" + recordings["recording_id"].astype(str)


def recording_groups(con: sqlite3.Connection, by: str = "point") -> pd.Series:
    """{recording_id : groupe} : colonne `by` de `recordings_table` (`site`…), le groupe des
    folds pour `point` (`fold_groups`, celui de `training_set`)."""
    recordings = recordings_table(con)
    if by == "point":
        recordings = recordings.assign(point=fold_groups(recordings))
    return recordings.set_index("recording_id")[by]


def intra_point_note(con: sqlite3.Connection) -> str | None:
    """`INTRA_POINT` si le détecteur n'a qu'un point (`fold_groups`), sinon None."""
    points = recordings_table(con)["point"]
    return INTRA_POINT if points.nunique() == 1 else None


def local_minutes(start_utc: pd.Series, utc_offset_h: float | pd.Series) -> pd.Series:
    """Minute du jour en heure locale. `utc_offset_h` : un nombre, ou une série alignée
    (`core.heures.utc_offsets`, décalage du site de chaque jeu)."""
    t = local_datetimes(start_utc, utc_offset_h)
    return t.dt.hour * 60 + t.dt.minute


def local_days(start_utc: pd.Series, utc_offset_h: float | pd.Series) -> pd.Series:
    """Jour calendaire en heure locale (NaN sans `start_utc`), comme `local_minutes`."""
    return local_datetimes(start_utc, utc_offset_h).dt.strftime("%Y-%m-%d")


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
    if TARGETS_EXCLUDED in kept:  # cible ajoutée depuis ce label (`current_labels`)
        columns.append(TARGETS_EXCLUDED)
    return kept[columns].reset_index(drop=True)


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


def listened_share(
    grid: pd.DataFrame,
    heard: pd.DataFrame,
    eps: float = 1e-3,
    durations: pd.Series | None = None,
) -> pd.Series:
    """{enregistrement : part écoutée} : part de ses fenêtres de la grille couvertes en entier
    par le temps écouté (`heard` : recording_id, start_s, end_s, réunis enregistrement par
    enregistrement : fenêtres étiquetées, doutes compris, et extraits écoutés). Le temps, pas
    les labels de la grille : des labels sur des fenêtres de 3 s sans chevauchement couvrent
    aussi les fenêtres de la grille au pas de 1,5 s qui les chevauchent. Un enregistrement de
    2 min dont on a écouté un extrait de 30 s : ≈ 0,25 ; jamais écouté : 0.
    `durations` ({enregistrement : durée en s}) : une fenêtre qui déborde de la fin de
    l'enregistrement (complétée par du silence) n'a à être couverte que jusqu'à cette fin ; sans
    cela, un clip plus court qu'une fenêtre (tirs de 2 à 4 s, fenêtre de Perch de 5 s) ne
    serait jamais écouté (11/12/2026).
    `eps` : la tolérance (1 ms), car les bornes des annotations reçues sont arrondies à la
    milliseconde. Les négatifs du Vietnam (Gunshot) durent 3,000062 s et sont annotés jusqu'à
    3,000 s : à 1 µs près, aucun n'était écouté."""
    if grid.empty:
        return pd.Series(dtype=float)
    merged = _union_by_recording(heard[heard["recording_id"].isin(set(grid["recording_id"]))])
    windows = grid[["window_id", "recording_id", "offset_s", "dur_s"]].merge(
        merged, on="recording_id", how="left"
    )
    end = windows["offset_s"] + windows["dur_s"]
    if durations is not None:
        length = windows["recording_id"].map(durations)
        end = end.where(length.isna(), np.minimum(end, length))
    windows["covered"] = (windows["start_s"] <= windows["offset_s"] + eps) & (
        windows["end_s"] >= end - eps
    )
    covered = windows.groupby("window_id")["covered"].any()
    share = grid["window_id"].map(covered).fillna(False).astype(float)
    return share.groupby(grid["recording_id"]).mean()


def _union_by_recording(intervals: pd.DataFrame, eps: float = 1e-6) -> pd.DataFrame:
    """Intervalles (recording_id, start_s, end_s) réunis : ceux qui se touchent ou se
    chevauchent ne font plus qu'un."""
    columns = ["recording_id", "start_s", "end_s"]
    if intervals.empty:
        return pd.DataFrame(columns=columns)
    rows = intervals[columns].dropna().sort_values(["recording_id", "start_s"])
    reach = rows.groupby("recording_id")["end_s"].cummax()
    previous = reach.groupby(rows["recording_id"]).shift()
    block = (previous.isna() | (rows["start_s"] > previous + eps)).cumsum()
    return (
        rows.groupby(block)
        .agg(
            recording_id=("recording_id", "first"),
            start_s=("start_s", "min"),
            end_s=("end_s", "max"),
        )
        .reset_index(drop=True)
    )


_SAID_UNDECLARED: set[str] = set()  # étiquettes non déclarées déjà dites par ce processus


def _say_undeclared(
    excluded: pd.DataFrame, spans: pd.DataFrame, intervals: pd.DataFrame, grid: pd.DataFrame
) -> None:
    """Dit, une fois par processus et par étiquette, combien de fenêtres écoutées une étiquette
    reçue non déclarée (`inconnu_…`, `labels.is_unknown`) écarte de l'apprentissage, et comment la
    déclarer ; sur la sortie d'erreur, comme les autres avertissements. Sans ce message, les
    enregistrements sans l'espèce d'une table reçue (« rien ») ne servaient à rien sans que rien
    ne le montre. `excluded` : fenêtres mises de côté (`interval_labels`) ; celles qu'un autre
    doute écarte ne comptent pas. Ne change aucune fenêtre."""
    from kit.inputs.externes import NO_LABEL

    unknown = intervals[intervals["label"].map(is_unknown).astype(bool)]
    unknown = unknown[~unknown["label"].isin(_SAID_UNDECLARED)]
    excluded = excluded[excluded["label"] == UNKNOWN_EXCLUDED]
    if unknown.empty or excluded.empty:
        return
    unknown = current_intervals(spans, unknown)
    windows = excluded[["window_id", "recording_id", "offset_s"]].merge(
        grid[["window_id", "dur_s"]].drop_duplicates("window_id"), on="window_id"
    )
    pairs = windows.merge(
        unknown[["recording_id", "start_s", "end_s", "label", "comment"]], on="recording_id"
    )
    end = pairs["offset_s"] + pairs["dur_s"]
    common = np.minimum(end, pairs["end_s"]) - np.maximum(pairs["offset_s"], pairs["start_s"])
    pairs = pairs[common > 1e-6]
    if pairs.empty:
        return
    details, names = [], []
    for label, rows in pairs.groupby("label"):
        _SAID_UNDECLARED.add(label)
        # L'étiquette telle que la table l'écrit (commentaire posé par `externes`), sinon le nom
        # simplifié : la correspondance compare sans accents ni majuscules.
        notes = rows["comment"].dropna()
        name = str(notes.iloc[0]) if len(notes) else label.removeprefix(UNKNOWN_PREFIX)
        if label == NO_LABEL:  # case vide de la table : se déclare par une clé vide
            name = ""
        n, files = rows["window_id"].nunique(), rows["recording_id"].nunique()
        s = "s" if files > 1 else ""
        details.append(f"« {name or '(vide)'} » : {n} fenêtres, {files} enregistrement{s}")
        names.append(f"    {json.dumps(name, ensure_ascii=False)}: background")
    print(
        f"Attention : {pairs['window_id'].nunique()} fenêtres écoutées ne servent pas à "
        "l'apprentissage, ni comme chants ni comme exemples sans l'espèce, parce que leur "
        f"étiquette n'est pas déclarée ({' ; '.join(details)}). Si elle veut dire « sans "
        "l'espèce », écrire dans le detecteur.yaml du projet :\n"
        "annotations:\n  correspondances:\n" + "\n".join(names) + "\n"
        "(à la place de background : le code de la cible si c'est elle, custom_<nom> pour un "
        "autre son ; si « annotations: » y est déjà, compléter cette section), puis lancer "
        "kit <détecteur> import-annotations --relire",
        file=sys.stderr,
        flush=True,
    )


def training_set(
    con: sqlite3.Connection,
    grid: pd.DataFrame,
    exclude_recordings: set[str] | None = None,
    gap_radius_s: float = GAP_RADIUS_S,
    detector_verdicts: bool = False,
) -> pd.DataFrame:
    """Fenêtres étiquetées de la grille : toutes écoutées, aucun négatif présumé (n° 231).

    `grid` = métadonnées du stock d'embeddings (window_id, recording_id, offset_s), avec dur_s.
    Renvoie aussi `row` (indice dans `grid`), `point` (groupe des folds : le micro, ou
    l'enregistrement pour un détecteur à un seul point, `fold_groups`) et `site`.
    `exclude_recordings` (le jeu gelé, §6) : leurs labels sont écartés. `row` reste l'indice
    dans la grille complète.
    Colonne `suspect_fn` : négatif annoté encadré d'annotations positives à moins de
    `gap_radius_s` — faux négatif suspect, à réécouter ; il reste négatif (n° 85, 102).
    Une fenêtre écartée (« A. blanci ? », bord, incertaine : `EXCLUDED_LABELS`) n'est pas
    gardée (n° 182).
    Colonne `listened` : part écoutée de l'enregistrement (`listened_share`) ; au niveau
    enregistrement, un négatif écouté à moins de 95 % n'est pas jugé (S4 de l'audit de
    portabilité, `evaluation.evaluate.to_recordings`).
    Les verdicts d'un autre détecteur (`DETECTOR_VERDICT_SOURCES` : vérifications de BlanciNet
    importées) ne sont pas des labels d'entraînement, sauf `detector_verdicts=True` (le jeu de
    Blancibird V0, qui les prenait) ; les chants qu'ils valident comptent seulement pour
    repérer les faux négatifs suspects.
    Les fenêtres qu'une étiquette reçue non déclarée écarte sont dites (`_say_undeclared`).
    """
    grid = grid.reset_index(drop=True)
    if exclude_recordings:
        grid = grid[~grid["recording_id"].isin(exclude_recordings)]
    every_label = current_labels(con)
    verdicts = every_label["source"].isin(DETECTOR_VERDICT_SOURCES)
    annotations = every_label if detector_verdicts else every_label[~verdicts]
    validated = every_label[verdicts & every_label["label"].isin(POSITIVE_LABELS)]
    spans, intervals = load_spans(con)
    if exclude_recordings:
        spans = spans[~spans["recording_id"].isin(exclude_recordings)]
        intervals = intervals[intervals["span_id"].isin(spans["span_id"])]
    from_intervals = interval_labels(spans, intervals, grid, durations=recording_durations(con))
    doubtful = from_intervals["label"].isin(EXCLUDED_LABELS)
    _say_undeclared(from_intervals[doubtful], spans, intervals, grid)
    data = _merge_labelled(transfer_labels(annotations, grid), from_intervals[~doubtful])
    positive_parts = [
        positive_annotations(annotations, exclude_recordings),
        positive_annotations(validated, exclude_recordings),
        _positive_intervals(spans, intervals),
    ]
    positive_windows = pd.concat(
        [p for p in positive_parts if not p.empty] or positive_parts[:1], ignore_index=True
    )
    data["suspect_fn"] = suspect_false_negatives(data, grid, positive_windows, gap_radius_s)
    row_of = pd.Series(grid.index.to_numpy(), index=grid["window_id"])
    data["row"] = row_of.loc[data["window_id"]].to_numpy()
    labelled_time = pd.DataFrame(
        {
            "recording_id": annotations["recording_id"],
            "start_s": annotations["offset_s"],
            "end_s": annotations["offset_s"] + annotations["dur_s"],
        }
    )
    # temps écouté : toute fenêtre étiquetée (doutes compris) et tout extrait
    listened_spans = spans[["recording_id", "start_s", "end_s"]]
    parts = [f for f in (labelled_time, listened_spans) if not f.empty]
    heard = pd.concat(parts) if parts else labelled_time
    recordings = recordings_table(con)
    durations = recordings.set_index("recording_id")["duration_s"]
    share = listened_share(
        grid[grid["recording_id"].isin(set(data["recording_id"]))], heard, durations=durations
    )
    data["listened"] = data["recording_id"].map(share).to_numpy(dtype=float)
    recordings = recordings.assign(point=fold_groups(recordings))  # B22 : un seul point
    return data.merge(recordings[["recording_id", "point", "site"]], on="recording_id", how="left")


def embedded_training_set(
    con: sqlite3.Connection,
    store: EmbeddingStore,
    window_s: float,
    filters: dict | None = None,
    exclude_recordings: set[str] | None = None,
    gap_radius_s: float = GAP_RADIUS_S,
    detector_verdicts: bool = False,
) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres étiquetées du stock d'un encodeur, avec leurs embeddings alignés.

    Point d'entrée commun du benchmark (§2) et de l'entraînement de la tête (§4) : les deux
    doivent voir exactement les mêmes labels.
    """
    # Métadonnées d'abord, embeddings des seules fenêtres étiquetées ensuite : le stock entier
    # (plusieurs millions de fenêtres) ne tient pas en mémoire.
    paths, meta = store.load_meta(filters)
    if not len(meta):
        raise ValueError(f"aucun embedding pour {store.encoder_id} (filtres : {filters})")
    data = training_set(
        con,
        meta.assign(dur_s=window_s),
        exclude_recordings=exclude_recordings,
        gap_radius_s=gap_radius_s,
        detector_verdicts=detector_verdicts,
    )
    if data.empty:
        raise ValueError(f"aucune fenêtre étiquetée dans le stock de {store.encoder_id}")
    data["gated"] = gated_mask(meta)[data["row"].to_numpy()]  # seuillage en amont
    return data, store.load_rows(paths, data["row"].to_numpy())


def benchmark_recordings(con: sqlite3.Connection) -> pd.DataFrame:
    """Enregistrements dont le benchmark a besoin : les annotés (labels de fenêtres ou extraits
    écoutés), et eux seuls depuis le n° 231 (plus de candidats aux négatifs présumés). Encoder
    ce sous-ensemble suffit au §2, sans passer tout le corpus dans chaque encodeur."""
    recordings = recordings_table(con)
    labels = current_labels(con)
    labels = labels[~labels["label"].isin(EXCLUDED_LABELS)]
    spans, _ = load_spans(con)
    labelled = set(labels["recording_id"]) | set(spans["recording_id"])
    out = recordings[recordings["recording_id"].isin(labelled)]
    return out.sort_values("path").reset_index(drop=True)


def heard_recordings(con: sqlite3.Connection, target: str) -> set[str]:
    """Enregistrements où une écoute a entendu la cible `target`, sûre (ni douteuse ni de
    bord) : label courant d'une fenêtre, hors verdicts d'un autre détecteur
    (`DETECTOR_VERDICT_SOURCES`), ou intervalle encore valable de la dernière version d'un
    extrait. Statut « verified_positive » des points (S107 de l'audit de portabilité)."""
    labels = current_labels(con)
    labels = labels[~labels["source"].isin(DETECTOR_VERDICT_SOURCES)]
    sure = labels["label"].isin(POSITIVE_LABELS) & (labels["label"].map(target_of) == target)
    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    heard = valid["label"].isin(POSITIVE_LABELS) & (valid["label"].map(target_of) == target)
    return set(labels.loc[sure, "recording_id"]) | set(valid.loc[heard, "recording_id"])


def unsearched_notes(con: sqlite3.Connection, targets: Iterable[str] | None = None) -> list[str]:
    """Plusieurs cibles : une ligne par cible (de `targets`, défaut : toutes) sans
    `cherchee_depuis` dont des écoutes qui ne disent pas ce qu'elles cherchaient précèdent le
    jour de la première annotation. Si la cible a été ajoutée à un détecteur déjà écouté, ces
    écoutes sont de faux négatifs d'elle (reste de S37 de l'audit de portabilité) ; la base ne
    peut pas le savoir, la ligne dit quoi écrire dans les deux cas. Une seule cible : rien."""
    if len(TARGET_CODES) == 1:
        return []
    heard = con.execute(
        "SELECT recording_id, substr(created_at, 1, 10) FROM spans "
        "WHERE json_extract(conditions, '$.targets') IS NULL "
        "UNION SELECT w.recording_id, substr(l.created_at, 1, 10) "
        "FROM labels l JOIN windows w USING (window_id) "
        f"WHERE l.source NOT IN ({','.join('?' * len(DETECTOR_VERDICT_SOURCES))})",
        tuple(DETECTOR_VERDICT_SOURCES),
    ).fetchall()
    first: dict[str | None, str] = {}
    for label, day in con.execute(
        "SELECT i.label, MIN(substr(s.created_at, 1, 10)) FROM intervals i "
        "JOIN spans s USING (span_id) GROUP BY i.label "
        "UNION ALL SELECT label, MIN(substr(created_at, 1, 10)) FROM labels GROUP BY label"
    ):
        code = target_of(label)
        first[code] = min(day, first.get(code, day))
    out = []
    for code in TARGET_CODES if targets is None else targets:
        if code in TARGET_SINCE or code not in first:
            continue
        before = {rid for rid, day in heard if day < first[code]}
        if before:
            out.append(
                f"cible {code} : {len(before)} enregistrements écoutés avant le jour de sa "
                f"première annotation ({first[code]}) comptent comme ses négatifs. Si elle a été "
                f"ajoutée depuis, écrire sous elle, dans cibles.yaml, `cherchee_depuis: "
                f"{first[code]}` (le premier jour où on l'a cherchée) : ils ne la jugeront plus. "
                f"Si elle était déjà cherchée : `cherchee_depuis: {min(d for _, d in heard)}`"
            )
    return out


# Labels d'une écoute gênée (son étouffé) : elle ne prouve pas l'absence d'une cible.
_MUFFLED_LABELS = ("artefact_muffled", "artefact_in_bag")


def silent_recordings(con: sqlite3.Connection, target: str) -> set[str]:
    """Enregistrements écoutés en entier (au moins `evaluate.MIN_LISTENED` de leur durée, la
    règle des négatifs jugés, S4) sans que la cible `target` y soit entendue ni soupçonnée :
    aucun label courant ni intervalle encore valable de la cible, même douteux, aucune étiquette
    reçue inconnue, aucun « son étouffé ». Temps écouté : fenêtres étiquetées (hors verdicts
    d'un autre détecteur) et extraits où la cible était cherchée (`conditions.targets`). Une
    durée absente de la base ne prouve rien. Statut « verified_negative » des points, si
    `points.verified_negative` (S107 de l'audit de portabilité)."""
    from kit.evaluation.evaluate import MIN_LISTENED

    def open_question(labels: pd.Series) -> pd.Series:
        return (
            (labels.map(target_of) == target)
            | labels.isin(("uncertain", *_MUFFLED_LABELS))
            | labels.map(is_unknown).astype(bool)
        )

    labels = current_labels(con)
    spans, intervals = load_spans(con)
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    unsure = set(labels.loc[open_question(labels["label"]), "recording_id"])
    unsure |= set(valid.loc[open_question(valid["label"]), "recording_id"])
    unsure |= set(spans.loc[open_question(spans["other_label"]), "recording_id"])
    if "searched" in spans:  # plusieurs cibles : un extrait où on ne la cherchait pas
        known = spans["searched"].map(lambda s: not s or s != s or target in str(s).split("|"))
        spans = spans[known.astype(bool)]
    if TARGETS_EXCLUDED in labels:
        labels = labels[target_mask(labels, target)]
    labels = labels[~labels["source"].isin(DETECTOR_VERDICT_SOURCES)]
    windows = labels.assign(start_s=labels["offset_s"], end_s=labels["offset_s"] + labels["dur_s"])
    columns = ["recording_id", "start_s", "end_s"]
    parts = [f[columns] for f in (windows, spans) if len(f)]
    if not parts:
        return set()
    heard = _union_by_recording(pd.concat(parts, ignore_index=True))
    length = heard["recording_id"].map(recording_durations(con))
    seconds = np.minimum(heard["end_s"], length) - np.maximum(heard["start_s"], 0.0)
    share = seconds.clip(lower=0).groupby(heard["recording_id"]).sum(min_count=1)
    share = share / length.groupby(heard["recording_id"]).first()
    return set(share.index[share >= MIN_LISTENED]) - unsure


def benchmark_subset(con: sqlite3.Connection, cfg: dict) -> pd.DataFrame:
    """Enregistrements à encoder pour le benchmark : les annotés (`benchmark_recordings`).
    `cfg` est gardé pour la forme des appels (`kit … embed --subset benchmark`)."""
    del cfg
    return benchmark_recordings(con)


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
    from kit.evaluation.evaluate import fold_assignment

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
    if len(TARGET_CODES) > 1:  # B15 : strates = signature des cibles entendues
        per_recording = _target_signatures(labels, spans, intervals, annotated)
    recordings = recordings_table(con)
    points = pd.Series(fold_groups(recordings).to_numpy(), index=recordings["recording_id"])
    points = points[~points.index.duplicated()]
    known = per_recording.index.intersection(points.index)
    return fold_assignment(
        points.loc[known].to_numpy(), per_recording.loc[known].to_numpy(), n_splits, seed
    )


def _target_signatures(
    labels: pd.DataFrame, spans: pd.DataFrame, intervals: pd.DataFrame, annotated: list[str]
) -> pd.Series:
    """{enregistrement : signature de ses cibles} d'un détecteur à plusieurs cibles : somme
    des 2**i des cibles i qu'il fait entendre (label positif ou intervalle positif valable),
    0 sans cible. Les folds stratifiés sur elle répartissent aussi les positifs d'une cible
    rare (B15 de l'audit de portabilité : sur l'union des cibles, les deux points d'une cible
    rare tombaient souvent dans le même fold)."""
    valid = current_intervals(spans, intervals[intervals["span_id"].isin(spans["span_id"])])
    heard = pd.concat(
        [
            labels.loc[labels["label"].isin(POSITIVE_LABELS), ["recording_id", "label"]],
            valid.loc[valid["label"].isin(POSITIVE_LABELS), ["recording_id", "label"]],
        ],
        ignore_index=True,
    )
    bits = {code: 1 << i for i, code in enumerate(TARGET_CODES)}
    heard["bit"] = heard["label"].map(target_of).map(bits)
    signature = heard.dropna(subset=["bit"]).groupby("recording_id")["bit"].agg(
        lambda b: int(sum(set(b.astype(int))))
    )
    return pd.Series([int(signature.get(rid, 0)) for rid in annotated], index=annotated)


def folds_for(
    con: sqlite3.Connection, cfg: dict, detector_verdicts: bool = False
) -> dict[str, int]:
    """`benchmark_folds` avec les réglages de la config (folds, graine, jeu gelé exclu)."""
    from kit.inputs.frozen import frozen_recordings

    return benchmark_folds(
        con,
        cfg["head"]["n_splits"],
        cfg["head"]["seed"],
        frozen_recordings(cfg),
        detector_verdicts=detector_verdicts,
    )
