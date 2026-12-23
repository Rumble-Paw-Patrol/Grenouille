"""Piste lue pour chaque enregistrement, et enregistrements d'un stock encodés sur une autre.

La piste par défaut est `audio.channel` (0 : premier micro, réglé à 6 dB). Deux choses la changent :

- une règle de `audio.channel_rules` : pour ces micros (sur ce site, ce jeu, cette période), lire
  telle piste. Micro sourd (Kaw D SMA14079 en 2024), gain inversé (piste 0 réglée à 18 dB) ;
- le repli du son étouffé : la piste choisie est étouffée et une autre est lue et saine (indices
  rangés, non étouffée, au-dessus du seuil), on lit cette autre (`muffled_0` sans `muffled_1`,
  DECISIONS n° 203 ; et l'inverse quand la règle choisit la piste 1 ; au-delà de deux pistes, la
  première saine). Une piste non lue ou douteuse (sous le seuil sans épisode) ne sert pas de
  repli.

Prémisse de tout le kit (S70 de l'audit de portabilité) : les pistes d'un enregistreur entendent la
même scène ; un label tracé sur l'une vaut pour les autres.

Chaque stock range la piste lue de chaque enregistrement (table `stock_channels`, rangée par
`embed`). Un enregistrement encodé avant cette table a la piste que donnent les réglages rangés
avec son stock (`legacy_channels`). `channel_plan` compare, pour tout le stock, la piste rangée
à celle de la règle ; `embed` refuse un stock qui en contient d'autres (`check_stock_channels`),
et `drop_recordings` les retire de leur partition pour que la reprise de `embed` les réencode
(elle saute un enregistrement déjà présent dans le stock).
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from kit.embedding.store import PART_MARK, WRITE_OPTIONS, EmbeddingStore
from kit.inputs.labels import POSITIVE_LABELS, TARGET_INTERVAL_LABELS, target_of
from kit.inputs.qc import other_indices, parse_flags

# Piste 0 étouffée et piste 1 valable (`muffled_0` sans `muffled_1`, DECISIONS n° 203) :
# l'enregistrement est encodé sur la piste 1.
MUFFLED_0_CHANNEL = 1
# Seuils du contrôle audio (`qc` de la configuration) quand l'appelant n'en donne pas.
DEFAULT_QC = {"silent_dbfs": -70.0, "muffled_hf_ratio": 0.05}
RULE_KEYS = ("dataset", "site", "mic_id", "from", "to", "channel", "reason", "broken")


def is_track(value: Any) -> bool:
    """Une piste : entier ≥ 0 (0 : la première ; booléens refusés)."""
    return isinstance(value, (int, np.integer)) and not isinstance(value, bool) and value >= 0


def track_value(key: Any) -> int | str:
    """Piste rangée (« 0 », « 2 », « mean ») sous la forme de `load_audio` (0, 2, « mean »)."""
    text = str(key)
    return int(text) if text.isdigit() else text


def _utc(value: Any) -> str:
    """Instant UTC au format de `recordings.start_utc` (« 2024-05-23T11:00:00Z ») : les chaînes
    se comparent alors dans l'ordre du temps. Une heure sans fuseau est lue en UTC."""
    t = pd.Timestamp(value)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def channel_rules(raw: Iterable[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
    """Règles de `audio.channel_rules`, vérifiées et mises sous une forme fixe : `mic_id` en
    liste triée, `from` / `to` en UTC, `reason` retirée (un commentaire ne change pas la piste).
    C'est cette forme qui entre dans l'identité du stock."""
    rules = []
    for i, rule in enumerate(raw or []):
        unknown = set(rule) - set(RULE_KEYS)
        if unknown:
            raise ValueError(f"audio.channel_rules[{i}] : clés inconnues {sorted(unknown)}")
        if "mic_id" not in rule or "channel" not in rule:
            raise ValueError(f"audio.channel_rules[{i}] : mic_id et channel sont obligatoires")
        if not is_track(rule["channel"]):
            # B29 : toute piste (entier ≥ 0) ; celle qu'un fichier n'a pas est refusée à
            # l'encodage (`embed`, « piste absente »), pas ici
            raise ValueError(
                f"audio.channel_rules[{i}] : channel est une piste, entier ≥ 0 (0 : la première)"
            )
        mics = rule["mic_id"]
        out: dict[str, Any] = {
            "mic_id": sorted({str(m) for m in ([mics] if isinstance(mics, str) else mics)}),
            "channel": int(rule["channel"]),
        }
        if rule.get("broken"):
            out["broken"] = True
        for key in ("dataset", "site"):
            if rule.get(key) is not None:
                out[key] = str(rule[key])
        for key in ("from", "to"):
            if rule.get(key) is not None:
                out[key] = _utc(rule[key])
        if "from" in out and "to" in out and out["from"] >= out["to"]:
            raise ValueError(f"audio.channel_rules[{i}] : from doit précéder to")
        rules.append(out)
    return rules


def _nfc(value: Any) -> str:
    """`str(value)` en Unicode NFC."""
    return unicodedata.normalize("NFC", str(value))


def matching_rule(rec: Mapping[str, Any], rules: list[dict[str, Any]]) -> int | None:
    """Rang de la première règle qui s'applique à l'enregistrement (`mic_id`, et s'ils sont
    dits : `dataset`, `site`, début dans [`from`, `to`[), None si aucune. Noms comparés en
    Unicode NFC (S106 : un dossier créé sous macOS est en NFD, la règle tapée en NFC) ; la
    règle rangée dans l'identité du stock n'est pas changée."""
    for i, rule in enumerate(rules):
        if _nfc(rec.get("mic_id")) not in {_nfc(m) for m in rule["mic_id"]}:
            continue
        if any(k in rule and _nfc(rec.get(k)) != _nfc(rule[k]) for k in ("dataset", "site")):
            continue
        if "from" in rule or "to" in rule:
            if not rec.get("start_utc"):
                continue
            start = _utc(rec["start_utc"])
            if start < rule.get("from", start) or ("to" in rule and start >= rule["to"]):
                continue
        return i
    return None


def rule_channel(
    rec: Mapping[str, Any], rules: list[dict[str, Any]], default: int | str
) -> int | str:
    """Piste que donne la première règle qui s'applique à l'enregistrement ; `default` sinon."""
    i = matching_rule(rec, rules)
    return default if i is None else rules[i]["channel"]


def track_indices(flags: Mapping[str, Any], track: int) -> Mapping[str, Any] | None:
    """Indices rangés d'une piste (`indices` pour la 0, `indices_<k>` pour les autres)."""
    return flags.get("indices" if track == 0 else f"indices_{track}")


def _quiet(indices: Mapping[str, Any] | None, thresholds: Mapping[str, float]) -> bool:
    """Piste mesurée et muette (sous `silent_dbfs`)."""
    return (
        bool(indices) and "rms_dbfs" in indices and indices["rms_dbfs"] < thresholds["silent_dbfs"]
    )


def _sound(indices: Mapping[str, Any] | None, thresholds: Mapping[str, float]) -> bool:
    """Piste lue et saine : indices rangés, pas muette et au-dessus du seuil du son étouffé. Une
    piste sous le seuil sans épisode (candidat isolé) n'est pas saine : douteuse."""
    if not indices or "rms_dbfs" not in indices or "hf_ratio" not in indices:
        return False
    return (
        indices["rms_dbfs"] >= thresholds["silent_dbfs"]
        and indices["hf_ratio"] >= thresholds["muffled_hf_ratio"]
    )


def _other_tracks(flags: Mapping[str, Any], track: int) -> list[int]:
    """Pistes mesurées de l'enregistrement, sauf `track`, dans l'ordre du fichier."""
    measured = [k for k in (0, 1) if track_indices(flags, k)] + list(other_indices(flags))
    return [k for k in measured if k != track]


def _sound_track(
    flags: Mapping[str, Any], track: int, thresholds: Mapping[str, float]
) -> int | None:
    """Première autre piste lue, saine (`_sound`) et non retenue étouffée ; None s'il n'y en a
    pas. Sur deux pistes : l'autre (n° 203)."""
    for k in _other_tracks(flags, track):
        if not flags.get(f"muffled_{k}") and _sound(track_indices(flags, k), thresholds):
            return k
    return None


def recording_channel(
    flags: Mapping[str, Any],
    channel: int | str,
    rec: Mapping[str, Any] | None = None,
    rules: list[dict[str, Any]] | None = None,
    fallback: bool = True,
    thresholds: Mapping[str, float] | None = None,
    listened: int | None = None,
) -> int | str:
    """Canal lu pour un enregistrement : la seule fonction qui le décide (lot 5 de l'audit de
    portabilité ; `recording_tracks` la lit pour toute relecture d'audio). Règle `broken` qui
    s'applique (piste cassée passée à travers les filtres, Kaw D SMA14079 du 23/05 au
    31/07/2024) : la piste de la règle, même pour un enregistrement annoté. Sinon la piste
    réglée : celle de la règle qui s'applique (`rule_channel`), sinon `channel`.

    - Réglée sur la moyenne (« mean ») : la moyenne de toutes les pistes, toujours ; ni la piste
      écoutée ni le repli ne la changent (S61, S58 : l'identité du stock dit « mean »).
    - Annoté (`listened`, une piste : `annotation_channels`) : la piste écoutée, cassée ou non
      (son label n'est vrai que pour elle), quelle qu'elle soit (S63 : piste 2 d'un 4 pistes).
    - Sinon, avec `fallback`, le repli, quand la piste réglée est **elle-même** cassée (S58 : une
      piste 2 saine est lue telle quelle, quoi qu'il arrive à la 0) : une autre piste si
      celle-ci est étouffée (`muffled_<k>`) et que l'autre est **lue et saine** (n° 203,
      précisé le 20/11/2026) : ses indices sont rangés, elle n'est pas retenue étouffée, pas
      muette et son `hf_ratio` n'est pas sous le seuil (`thresholds` : `qc` de la configuration,
      `DEFAULT_QC` à défaut) ; au-delà de deux pistes, la première saine dans l'ordre du fichier.
      Une piste que `kit … qc` n'a pas lue, ou sous le seuil sans épisode (douteuse), ne sert pas
      de repli à une piste étouffée. Une piste réglée muette (sous `silent_dbfs`, S64) passe à
      une autre dès que celle-ci est mesurée et pas muette (la saine d'abord), même étouffée ou
      douteuse : une piste morte n'a rien à entendre ; aucune autre mesurée, l'enregistrement
      reste `silent` (`qc_flags`).

    Un fichier mono est lu tel quel quel que soit le canal (`load_audio`)."""
    i = matching_rule(rec, rules) if rec is not None and rules else None
    if i is not None and rules[i].get("broken"):
        # piste cassée que les filtres ne voient pas (`broken`) : la règle l'emporte sur la piste
        # écoutée, tant que dure la casse mesurée
        return rules[i]["channel"]
    chosen = channel if i is None else rules[i]["channel"]
    if chosen == "mean":
        return chosen
    if is_track(listened):
        return int(listened)
    if not fallback or not is_track(chosen):
        return chosen
    th = thresholds or DEFAULT_QC
    dead = _quiet(track_indices(flags, chosen), th)
    if not dead and not flags.get(f"muffled_{chosen}"):
        return chosen
    sound = _sound_track(flags, chosen, th)
    if sound is None and dead:
        # piste morte (S64, reprise du lot 5) : une autre dès qu'elle est mesurée et pas muette,
        # même étouffée ou douteuse ; sinon l'enregistrement est `silent` et écarté
        for k in _other_tracks(flags, chosen):
            theirs = track_indices(flags, k)
            if "rms_dbfs" in theirs and not _quiet(theirs, th):
                return k
    return chosen if sound is None else sound


def channel_key(channel: int | str, channels: Any = 2) -> str:
    """Piste telle que rangée dans `stock_channels` : « 0 », « 1 », « 2 »… ou « mean » ; « 0 »
    pour un fichier mono, qui n'a qu'une piste quel que soit le canal demandé."""
    try:
        mono = int(channels) == 1
    except (TypeError, ValueError):
        mono = False
    return "0" if mono else str(channel)


def _channels_of(
    recordings: pd.DataFrame,
    channel: int | str,
    rules: list[dict[str, Any]],
    fallback: bool,
    thresholds: Mapping[str, float] | None = None,
    listened: Mapping[str, int] | None = None,
) -> pd.Series:
    listened = listened or {}
    out = {
        rec["recording_id"]: channel_key(
            recording_channel(
                parse_flags(rec.get("qc_flags")),
                channel,
                rec,
                rules,
                fallback,
                thresholds,
                listened.get(rec["recording_id"]),
            ),
            rec.get("channels"),
        )
        for rec in recordings.to_dict("records")
    }
    return pd.Series(out, dtype=object)


def expected_channels(
    recordings: pd.DataFrame,
    channel: int | str,
    rules: list[dict[str, Any]],
    thresholds: Mapping[str, float] | None = None,
    listened: Mapping[str, int] | None = None,
) -> pd.Series:
    """Piste à lire pour chaque enregistrement (index : `recording_id`) : la piste écoutée d'un
    enregistrement annoté (`listened`, `annotation_channels`), sinon règles et repli."""
    return _channels_of(recordings, channel, rules, True, thresholds, listened)


def legacy_channels(
    recordings: pd.DataFrame,
    stored: Mapping[str, Any],
    channel: int | str,
    thresholds: Mapping[str, float] | None = None,
) -> pd.Series:
    """Piste lue pour un enregistrement encodé avant la table `stock_channels`, d'après les
    réglages rangés avec son stock : son canal (`channel` s'il n'est pas rangé, comme le
    faisait `check_stock_identity`), ses règles (aucune avant leur création), le repli du son
    étouffé s'il y était (`muffled_0_channel`, rangé depuis le n° 203). Les drapeaux sont ceux
    d'aujourd'hui : un drapeau `muffled_0` posé après l'encodage n'est pas vu."""
    rules = stored.get("channel_rules") or []
    return _channels_of(
        recordings,
        stored.get("channel", channel),
        rules,
        "muffled_0_channel" in stored,
        thresholds,
    )


# Intervalles qui disent où A. blanci a été entendu (les faux amis et étiquettes ajoutées non).
HEARD_LABELS = TARGET_INTERVAL_LABELS  # `cibles.yaml` du détecteur


# Piste dite dans un commentaire (texte normalisé, `labels.normalize`) : « micro n », en base 1
# comme le poste (micro n = piste n − 1, tout n ≥ 1) ; ou « piste 0 », « piste 1 » à la façon
# de Blanci (piste 1 = la seconde), « piste 2 » ne pouvant être que la seconde. « Piste 3 » et
# au-delà : ignorée (base ambiguë, S65 de l'audit de portabilité) ; `kit … pistes` signale un
# commentaire qui contredit les intervalles (`listened_channels`, colonne `contradicts`).
_TRACK = r"(piste|micro) ?([0-9])"
_BROKEN = r"(?:muffled|etouffee?|sourde?|cassee?)"
_GOOD = (
    rf"(?:ecouter|annotee?|lire)\b[^,.;]{{0,25}}?(?:sur|via) (?:la |le )?{_TRACK}",
    rf"(?:voir|garder|prendre) (?:la |le )?{_TRACK}",
    rf"{_TRACK} (?:est )?(?:valable|saine?|ok|bonne?|bien mieux|mieux|aide|en entend)",
)
_BAD = (
    rf"{_BROKEN} (?:sur )?(?:la |le )?{_TRACK}",
    rf"{_TRACK} (?:est )?{_BROKEN}",
    rf"{_BROKEN} ?([01])\b",  # « muffled 0 »
)
_RULE = r"bascule (?:deja )?faite"


def comment_channel(comment: str | None) -> int | str | None:
    """Piste que dit un commentaire d'écoute quand il dit la piste valable (« piste 1
    valable », « garder piste 1 », « écouter sur le micro 2 », « annoté sur la piste 1 ») ou,
    sur deux pistes, la piste cassée (« muffled 0 », « seul le micro 1 est étouffé » : l'autre) ;
    « rule » pour « bascule déjà faite » (la règle et le repli décident, pas la piste écoutée) ;
    None s'il ne dit rien, ou se contredit. Micro n = piste n − 1 (tout n ≥ 1, comme le poste) ;
    « piste 0 » et « piste 1 » à la façon de Blanci, « piste 2 » = piste 1 ; « piste 3 » et
    au-delà ignorées (S65)."""
    from kit.inputs.labels import normalize

    if not comment:
        return None
    text = normalize(comment)

    def tracks(patterns: tuple[str, ...]) -> set[int]:
        found = set()
        for pattern in patterns:
            for m in re.finditer(pattern, text):
                groups = [g for g in m.groups() if g is not None]
                kind, digit = (groups[0], groups[1]) if len(groups) == 2 else ("piste", groups[0])
                if kind == "micro":
                    n = int(digit) - 1  # base 1, comme les boutons du poste
                else:
                    n = {"0": 0, "1": 1, "2": 1}.get(digit, -1)  # convention de Blanci
                if n >= 0:
                    found.add(n)
        return found

    good, bad = tracks(_GOOD), tracks(_BAD)
    if len(good) == 1 and not (good & bad):
        return good.pop()
    if not good and len(bad) == 1 and bad <= {0, 1}:
        return 1 - bad.pop()
    if re.search(_RULE, text):
        return "rule"
    return None


def listened_channels(
    con: sqlite3.Connection,
    labels: Iterable[str] = HEARD_LABELS,
    thresholds: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Piste écoutée de chaque enregistrement annoté par extraits (poste, paquet d'écoute) : un
    extrait annoté s'encode sur la piste où on l'a écouté, son label n'est vrai que pour elle.

    - Cible entendue : la piste de la majorité de ses intervalles encore valables
      (`dataset.current_intervals`), celle qu'on écoutait en plaçant chacun (`intervals.channel`,
      migration 7 ; celle de l'envoi pour un intervalle d'avant), toutes pistes confondues (0, 1,
      2… : S63) ; à égalité, la plus basse ;
    - sinon (extraits « rien », faux amis seuls) : la piste du dernier envoi qui la dit
      (`spans.conditions.channel_listened`) : réécouter un extrait sur l'autre piste l'y fait
      passer ;
    - une piste écoutée cassée cède la place à une autre : étouffée, l'autre lue et
      saine (`muffled_<piste>`, repli du n° 203 ; `thresholds` : `qc` du détecteur,
      `DEFAULT_QC` à défaut, S66) ; une casse que les filtres ne voient pas passe par une règle
      `broken` (`recording_channel`) ;
    - mais le commentaire passe avant tout (« toujours regarder le commentaire », 20/11/2026) :
      la piste que dit le dernier commentaire qui en dit une (`comment_channel` : « piste 1
      valable », « micro 2 », « muffled 0 »…) ; « bascule déjà faite » : pas de piste écoutée,
      la règle et le repli décident.

    Une piste que le fichier n'a pas (`recordings.channels`) est lue comme inconnue, celle d'un
    commentaire comprise (« micro 3 valable » sur un stéréo : ignoré, et dit).

    Colonnes `recording_id`, `n_0`, `n_1`, `n_other` (intervalles de la cible sur la piste 0,
    1, ou une autre), `n_unknown` (sans piste), `last` (piste du dernier envoi), `comment`
    (« 0 », « 1 »… ou « rule » : `comment_channel`), `listened` (« 0 », « 1 »…, comme
    `stock_channels` ; vide sans piste connue ou pour « rule »), `source` (« commentaire »,
    « piste cassée », « intervalles » ou « envoi »), `mixed` (une même cible a des intervalles
    sûrs, donc des fenêtres positives, sur plusieurs pistes ; compté cible par cible, un douteux
    n'y compte pas, il est écarté de l'apprentissage : S70), `apart` (sinon, une cible n'a
    d'intervalles sûrs que hors de la piste de la majorité : deux cibles sur deux pistes, ou des
    douteux qui font la majorité),
    `contradicts` (le commentaire dit une autre piste que la majorité des intervalles, S65) et
    `comment_beyond` (un commentaire dit une piste que le fichier n'a pas : ignoré).
    Les labels par fenêtres (import de Biophonia) ne disent pas de piste."""
    from kit.inputs.dataset import current_intervals, load_spans

    columns = [
        "recording_id", "n_0", "n_1", "n_other", "n_unknown", "last", "comment", "listened",
        "source", "mixed", "apart", "contradicts", "comment_beyond",
    ]  # fmt: skip
    sent = pd.read_sql_query(
        "SELECT recording_id, json_extract(conditions, '$.channel_listened') AS channel, "
        "json_extract(conditions, '$.comment') AS comment FROM spans ORDER BY span_id",
        con,
    )
    if sent.empty:
        return pd.DataFrame(columns=columns)
    width = dict(con.execute("SELECT recording_id, channels FROM recordings").fetchall())

    def valid(rids: pd.Series, channel: pd.Series) -> pd.Series:
        """Piste gardée si le fichier l'a (nombre de pistes inconnu : toute piste ≥ 0)."""
        n = pd.to_numeric(rids.map(width), errors="coerce")
        ok = (channel >= 0) & (n.isna() | (n == 1) & (channel <= 1) | (channel < n))
        return channel.where(ok)

    sent["channel"] = valid(sent["recording_id"], pd.to_numeric(sent["channel"], errors="coerce"))
    known = sent.dropna(subset=["channel"])
    last = known.groupby("recording_id")["channel"].last().astype(int).astype(str)
    out = pd.DataFrame({"recording_id": sent["recording_id"].unique()})
    spans, intervals = load_spans(con)
    intervals = current_intervals(spans, intervals)
    heard = intervals[intervals["label"].isin(list(labels))] if len(intervals) else intervals
    majority_of: dict[str, str] = {}
    mixed: set[str] = set()
    apart: set[str] = set()
    if len(heard):
        channel = valid(heard["recording_id"], pd.to_numeric(heard["channel"], errors="coerce"))
        counts = (
            pd.DataFrame(
                {
                    "recording_id": heard["recording_id"].to_numpy(),
                    "n_0": (channel == 0).to_numpy(dtype=int),
                    "n_1": (channel == 1).to_numpy(dtype=int),
                    "n_other": (channel >= 2).to_numpy(dtype=int),
                    "n_unknown": channel.isna().to_numpy(dtype=int),
                }
            )
            .groupby("recording_id", as_index=False)
            .sum()
        )
        out = out.merge(counts, on="recording_id", how="left")
        per = (
            pd.DataFrame({"recording_id": heard["recording_id"].to_numpy(), "track": channel})
            .dropna()
            .astype({"track": int})
            .groupby(["recording_id", "track"])
            .size()
            .reset_index(name="n")
            .sort_values(["recording_id", "n", "track"], ascending=[True, False, True])
        )
        majority_of = per.drop_duplicates("recording_id").set_index("recording_id")["track"]
        majority_of = majority_of.astype(str).to_dict()
        sure = heard["label"].isin(POSITIVE_LABELS) & channel.notna()
        elsewhere = channel != pd.to_numeric(heard["recording_id"].map(majority_of))
        traced = heard.assign(track=channel, target=heard["label"].map(target_of))[sure]
        tracks = traced.groupby(["recording_id", "target"])["track"].nunique()
        mixed = set(tracks[tracks > 1].index.get_level_values("recording_id"))
        apart = set(heard.loc[sure & elsewhere, "recording_id"]) - mixed
    for col in ("n_0", "n_1", "n_other", "n_unknown"):
        out[col] = out[col].fillna(0).astype(int) if col in out else 0
    # En objets : sans aucun envoi qui dise sa piste (annotations reçues), la colonne serait en
    # flottants vides et np.where plus bas en ferait la chaîne « nan » (Kwata, 08/12/2026).
    out["last"] = out["recording_id"].map(last).astype(object)
    # Piste en texte dès la lecture : sans « rule » dans la base, la colonne des pistes serait
    # numérique avec des trous (float) et « 1 » deviendrait « 1.0 » (essai du 07/12/2026).
    track = sent["comment"].map(lambda c: None if (t := comment_channel(c)) is None else str(t))
    # Piste d'un commentaire que le fichier n'a pas (« micro 3 » sur un stéréo) : inconnue,
    # comme celle d'un envoi ou d'un intervalle, et dite (`comment_beyond`, reprise du lot 5).
    said_n = pd.to_numeric(track, errors="coerce")
    beyond = said_n.notna() & valid(sent["recording_id"], said_n).isna()
    said = sent.assign(track=track)[track.notna() & ~beyond]
    told = said.groupby("recording_id")["track"].last()
    out["comment"] = out["recording_id"].map(told)
    majority = out["recording_id"].map(majority_of)
    by_intervals = majority.notna()
    listened = pd.Series(np.where(by_intervals, majority, out["last"]), index=out.index)
    by_send = np.where(out["last"].notna(), "envoi", None)
    source = pd.Series(np.where(by_intervals, "intervalles", by_send), index=out.index)
    # Piste écoutée cassée (étouffée, une autre lue et saine : le repli du n° 203) : la piste
    # valable, comme si on l'avait écoutée.
    qc = dict(con.execute("SELECT recording_id, qc_flags FROM recordings").fetchall())
    th = thresholds or DEFAULT_QC
    for i, (rid, track) in enumerate(zip(out["recording_id"], listened, strict=True)):
        if not isinstance(track, str) or not track.isdigit():
            continue
        flags = parse_flags(qc.get(rid))
        if not flags.get(f"muffled_{track}"):
            continue
        other = _sound_track(flags, int(track), th)
        if other is not None:
            listened.iloc[i], source.iloc[i] = str(other), "piste cassée"
    by_comment = out["comment"].notna()
    said_track = out["comment"].where(out["comment"] != "rule")
    out["contradicts"] = said_track.notna() & by_intervals & (said_track != majority)
    listened = listened.where(~by_comment, said_track)
    out["listened"] = listened.where(listened.notna(), None)
    out["source"] = source.where(~by_comment, "commentaire")
    out["mixed"] = out["recording_id"].isin(mixed)
    out["apart"] = out["recording_id"].isin(apart)
    out["comment_beyond"] = out["recording_id"].isin(set(sent.loc[beyond, "recording_id"]))
    return out[columns]


def annotation_channels(
    con: sqlite3.Connection, thresholds: Mapping[str, float] | None = None
) -> dict[str, int]:
    """{recording_id : piste écoutée} des enregistrements annotés dont la piste est connue
    (`listened_channels`, aux seuils `thresholds` : `qc` du détecteur, S66), à passer à
    `recording_channel` : elle passe avant la règle et le repli (sauf « mean »)."""
    heard = listened_channels(con, thresholds=thresholds).dropna(subset=["listened"])
    return {rid: int(ch) for rid, ch in zip(heard["recording_id"], heard["listened"], strict=True)}


def listening_warnings(
    con: sqlite3.Connection, thresholds: Mapping[str, float] | None = None, examples: int = 3
) -> list[str]:
    """Avertissements sur les pistes écoutées (`listened_channels`), dits par `kit … pistes` et
    par l'étape d'encodage de la chaîne :

    - S70 : une même cible tracée sur plusieurs pistes (`mixed`, cible par cible, sans les
      douteux), ou une cible tracée seulement hors de la piste de la majorité (`apart` : deux
      cibles sur deux pistes) : un seul encodage par enregistrement ; les fenêtres tracées sur
      une autre piste y sont positives sans y avoir été entendues, ce qui est juste tant que
      les pistes entendent la même scène ;
    - S65 : un commentaire qui dit une autre piste que la majorité des intervalles
      (`contradicts`) : le commentaire l'emporte (« micro n » = piste n − 1 ; « piste 1 » = la
      seconde, à la façon de Blanci) ;
    - S65 (reprise du lot 5) : un commentaire qui dit une piste que le fichier n'a pas
      (`comment_beyond`) : ignoré."""
    heard = listened_channels(con, thresholds=thresholds)
    out = []
    unheard = (
        "un seul encodage, sur la piste de la majorité ou du commentaire ; les fenêtres tracées "
        "sur une autre y sont positives sans y avoir été entendues : sans effet si les pistes "
        "entendent la même scène, sinon retracer sur une seule"
    )
    for column, text in (
        (
            "mixed",
            f"enregistrements où une même cible est tracée sur plusieurs pistes ({unheard})",
        ),
        (
            "apart",
            "enregistrements où une cible n'est tracée que hors de la piste de la majorité des "
            f"intervalles ({unheard})",
        ),
        (
            "contradicts",
            "enregistrements dont le commentaire dit une autre piste que les intervalles (le "
            "commentaire l'emporte ; « micro n » = piste n − 1, « piste 1 » = la seconde)",
        ),
        (
            "comment_beyond",
            "enregistrements dont un commentaire dit une piste que le fichier n'a pas (ignoré : "
            "« micro n » = piste n − 1)",
        ),
    ):
        found = heard[heard[column].astype(bool)] if len(heard) else heard
        if len(found):
            names = ", ".join(found["recording_id"].astype(str).head(examples))
            more = " …" if len(found) > examples else ""
            out.append(f"{len(found)} {text} : {names}{more}")
    return out


def recording_tracks(
    con: sqlite3.Connection,
    cfg: Mapping[str, Any],
    recording_ids: Iterable[str] | None = None,
    encoder_id: str | None = None,
) -> pd.Series:
    """Piste de chaque enregistrement (index : `recording_id` ; « 0 », « 1 », « 2 »…, « mean »,
    comme `stock_channels`) pour toute relecture de son audio (S60 de l'audit de portabilité :
    débuts de notes, portes, baselines, jetons, contrôle des seuils, extraits exportés) : celle
    rangée pour le stock `encoder_id` quand il l'a encodé (le son qu'a entendu l'encodeur),
    sinon celle que lirait `embed` (`expected_channels` : règles de `audio.channel_rules`, piste
    écoutée, repli, aux seuils `qc` du détecteur). `track_value` la rend lisible par
    `load_audio`."""
    recs = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id, start_utc, channels, qc_flags FROM recordings",
        con,
    )
    if recording_ids is not None:
        recs = recs[recs["recording_id"].isin(set(recording_ids))]
    audio = cfg["audio"]
    thresholds = cfg.get("qc")
    expected = expected_channels(
        recs,
        audio["channel"],
        channel_rules(audio.get("channel_rules")),
        thresholds,
        annotation_channels(con, thresholds),
    )
    if encoder_id is not None:
        recorded = recorded_channels(con, encoder_id)
        expected = expected.where(~expected.index.isin(recorded.index), recorded)
    return expected


# --- Contenu d'un stock -----------------------------------------------------------------------


def stock_contents(store: EmbeddingStore) -> pd.DataFrame:
    """Enregistrements d'un stock et leurs fenêtres, partition par partition (morceaux d'un
    passage interrompu compris) : `recording_id`, `dataset`, `site`, `month`, `windows`. Ne lit
    que la colonne `recording_id`."""
    rows = []
    for path in store.fragments():
        ids = pq.read_table(path, columns=["recording_id"]).column("recording_id")
        counts = pd.Series(ids.to_pylist()).value_counts()
        month = path.stem.split(PART_MARK)[0]
        for rid, n in counts.items():
            rows.append((rid, path.parent.parent.name, path.parent.name, month, int(n)))
    columns = ["recording_id", "dataset", "site", "month", "windows"]
    df = pd.DataFrame(rows, columns=columns)
    return df.groupby(columns[:4], as_index=False)["windows"].sum()


def recorded_channels(con: sqlite3.Connection, encoder_id: str) -> pd.Series:
    """Piste rangée par `embed` pour chaque enregistrement du stock (index : `recording_id`) ;
    vide dans une base ouverte en lecture seule d'avant la table (migration 6)."""
    try:
        rows = con.execute(
            "SELECT recording_id, channel FROM stock_channels WHERE encoder_id = ?", (encoder_id,)
        ).fetchall()
    except sqlite3.OperationalError:  # no such table
        rows = []
    return pd.Series({r[0]: r[1] for r in rows}, dtype=object)


def record_channels(
    con: sqlite3.Connection, encoder_id: str, channels: Mapping[str, str], replace: bool = True
) -> None:
    """Range la piste lue de chaque enregistrement ; `replace=False` garde une piste déjà rangée."""
    verb = "INSERT OR REPLACE" if replace else "INSERT OR IGNORE"
    con.executemany(
        f"{verb} INTO stock_channels (encoder_id, recording_id, channel) VALUES (?, ?, ?)",
        [(encoder_id, rid, str(ch)) for rid, ch in channels.items()],
    )
    con.commit()


def _stored_identity(con: sqlite3.Connection, encoder_id: str) -> dict[str, Any]:
    row = con.execute(
        "SELECT params_json FROM models WHERE model_id = ? AND kind = 'encoder'", (encoder_id,)
    ).fetchone()
    return json.loads(row[0] or "{}") if row else {}


def channel_plan(
    con: sqlite3.Connection,
    store: EmbeddingStore,
    channel: int | str,
    rules: list[dict[str, Any]],
    contents: pd.DataFrame | None = None,
    thresholds: Mapping[str, float] | None = None,
    listened: Mapping[str, int] | None = None,
) -> pd.DataFrame:
    """Pour chaque enregistrement du stock : la piste encodée (`encoded` : rangée, sinon
    `legacy_channels`), celle de la règle (`expected`, la piste écoutée pour un enregistrement
    annoté : `listened`, lue dans la base par `annotation_channels` aux seuils `thresholds`
    s'il n'est pas donné),
    `recorded` (piste rangée en base), `stale` (les deux diffèrent), avec sa partition, ses
    fenêtres, son micro et sa date. Un enregistrement du stock absent de la table `recordings`
    est laissé de côté."""
    contents = stock_contents(store) if contents is None else contents
    columns = [*contents.columns, "mic_id", "start_utc", "encoded", "expected", "recorded", "stale"]
    if contents.empty:
        return pd.DataFrame(columns=columns)
    recs = pd.read_sql_query(
        "SELECT recording_id, dataset, site, mic_id, start_utc, channels, qc_flags FROM recordings",
        con,
    )
    recs = recs[recs["recording_id"].isin(contents["recording_id"])]
    recorded = recorded_channels(con, store.encoder_id)
    legacy = legacy_channels(
        recs[~recs["recording_id"].isin(recorded.index)],
        _stored_identity(con, store.encoder_id),
        channel,
        thresholds,
    )
    if listened is None:  # aux mêmes seuils que le repli, comme `embed` (S66, reprise du lot 5)
        listened = annotation_channels(con, thresholds)
    expected = expected_channels(recs, channel, rules, thresholds, listened)
    out = contents.merge(recs[["recording_id", "mic_id", "start_utc"]], on="recording_id")
    out["recorded"] = out["recording_id"].isin(recorded.index)
    out["encoded"] = out["recording_id"].map(pd.concat([recorded, legacy]))
    out["expected"] = out["recording_id"].map(expected)
    out["stale"] = out["encoded"] != out["expected"]
    return out[columns]


def check_stock_channels(
    con: sqlite3.Connection,
    store: EmbeddingStore,
    channel: int | str,
    rules: list[dict[str, Any]],
    command: str = "kit <détecteur> pistes",
    thresholds: Mapping[str, float] | None = None,
    listened: Mapping[str, int] | None = None,
) -> pd.DataFrame:
    """ValueError si le stock contient des enregistrements encodés sur une autre piste que celle
    de la règle : la reprise les sauterait, et le stock mêlerait les deux pistes. Sinon, range
    la piste des enregistrements encodés avant la table `stock_channels` (celle de
    `legacy_channels`) : un changement de règle ou de drapeau sera jugé contre elle. Rend le
    plan (`channel_plan`). `listened` : comme `channel_plan`."""
    plan = channel_plan(con, store, channel, rules, thresholds=thresholds, listened=listened)
    stale = plan[plan["stale"]]
    if len(stale):
        by = stale.groupby(["encoded", "expected"]).size()
        detail = ", ".join(f"{n} de la piste {a} à la piste {b}" for (a, b), n in by.items())
        raise ValueError(
            f"le stock {store.encoder_id} contient {stale['recording_id'].nunique()} "
            f"enregistrements encodés sur une autre piste que celle de la règle ({detail} ; "
            f"{int(stale['windows'].sum())} fenêtres) : la reprise les sauterait. "
            f"`{command}` montre ce qui serait retiré, `--apply` le retire ; puis relancer "
            "l'encodage, qui les réencode"
        )
    legacy = plan[~plan["recorded"]].drop_duplicates("recording_id")
    if len(legacy):
        found = dict(zip(legacy["recording_id"], legacy["encoded"], strict=True))
        record_channels(con, store.encoder_id, found, replace=False)
    return plan


# --- Retrait ----------------------------------------------------------------------------------


def archive_store(store: EmbeddingStore, day: str) -> EmbeddingStore:
    """Où vont les fenêtres retirées d'un stock : `<racine>/_mis_de_cote/<stock>_pistes_<jour>`,
    un stock comme un autre (mêmes partitions, `EmbeddingStore.load`), hors des stocks que lisent
    `embed`, les têtes et `kit … pistes`. Sert à comparer les scores sur les anciens et les
    nouveaux embeddings."""
    return EmbeddingStore(Path(store.root) / "_mis_de_cote", f"{store.encoder_id}_pistes_{day}")


def drop_from_partition(
    store: EmbeddingStore,
    dataset: str,
    site: str,
    month: str,
    recording_ids: Iterable[str],
    keep: EmbeddingStore | None = None,
) -> int:
    """Retire d'une partition les fenêtres de ces enregistrements ; rend le nombre retiré.

    Les morceaux d'un passage interrompu sont d'abord fondus (`consolidate`). La partition est
    recopiée groupe de lignes par groupe de lignes, sans être chargée, dans un fichier
    temporaire qui la remplace d'un coup : interrompu, le retrait laisse la partition entière.
    Une partition vidée est supprimée. Avec `keep`, les fenêtres retirées vont d'abord dans la
    même partition de ce stock (`archive_store`), écrite en entier avant que la partition
    d'origine ne soit remplacée ; un retrait refait après une coupure les y remet sans doublon
    (`consolidate` garde la dernière écriture d'une fenêtre)."""
    path = store.consolidate(dataset, site, month)
    wanted = pa.array(sorted(set(recording_ids)), type=pa.string())
    if not path.exists() or not len(wanted):
        return 0
    tmp = path.with_suffix(".parquet.tmp")
    kept_tmp = None
    if keep is not None:
        target = keep.partition_path(dataset, site, month)
        target.parent.mkdir(parents=True, exist_ok=True)
        kept_tmp = target.with_suffix(".parquet.tmp")
    removed = kept = 0
    with pq.ParquetFile(path) as source:
        schema = source.schema_arrow
        writer = pq.ParquetWriter(tmp, schema, **WRITE_OPTIONS)
        archive = pq.ParquetWriter(kept_tmp, schema, **WRITE_OPTIONS) if kept_tmp else None
        try:
            for group in range(source.num_row_groups):
                table = source.read_row_group(group)
                ids = table.column("recording_id")
                if pa.types.is_dictionary(ids.type):
                    ids = ids.cast(pa.string())
                drop = pc.is_in(ids, value_set=wanted)
                n = int(pc.sum(drop).as_py() or 0)
                if n and archive is not None:
                    archive.write_table(table.filter(drop))
                removed += n
                table = table.filter(pc.invert(drop))
                kept += table.num_rows
                if table.num_rows:
                    writer.write_table(table)
        finally:
            writer.close()
            if archive is not None:
                archive.close()
    if kept_tmp is not None:
        if removed:
            parts = keep.part_paths(dataset, site, month)
            number = int(parts[-1].stem.split(PART_MARK)[1]) + 1 if parts else 1
            kept_tmp.replace(target.with_name(f"{month}{PART_MARK}{number:06d}.parquet"))
            keep.consolidate(dataset, site, month)
        else:
            kept_tmp.unlink()
    if not removed:
        tmp.unlink()
    elif not kept:
        tmp.unlink()
        path.unlink()
    else:
        tmp.replace(path)
    return removed


def drop_recordings(
    con: sqlite3.Connection,
    store: EmbeddingStore,
    plan: pd.DataFrame,
    keep: EmbeddingStore | None = None,
) -> pd.DataFrame:
    """Retire du stock les enregistrements du plan (colonnes `recording_id`, `dataset`, `site`,
    `month`), partition par partition, puis leur piste rangée (`stock_channels`). Avec `keep`
    (`archive_store`), les fenêtres retirées y sont gardées, et le plan à côté (`retrait.csv` :
    piste encodée et piste de la règle de chaque enregistrement). La table `windows` n'est pas
    touchée : ses lignes ne dépendent pas de la piste, servent aux autres stocks de même grille
    et portent les labels. Rend, par partition, les fenêtres retirées."""
    if keep is not None and len(plan):
        keep.directory.mkdir(parents=True, exist_ok=True)
        listing = keep.directory / "retrait.csv"
        old = pd.read_csv(listing, dtype=str) if listing.exists() else pd.DataFrame()
        new = plan.drop(columns=["stale"], errors="ignore").astype(str)
        pd.concat([old, new], ignore_index=True).drop_duplicates(
            "recording_id", keep="last"
        ).to_csv(listing, index=False)
    rows = []
    for (dataset, site, month), part in plan.groupby(["dataset", "site", "month"]):
        removed = drop_from_partition(store, dataset, site, month, part["recording_id"], keep)
        rows.append((dataset, site, month, part["recording_id"].nunique(), removed))
    con.executemany(
        "DELETE FROM stock_channels WHERE encoder_id = ? AND recording_id = ?",
        [(store.encoder_id, rid) for rid in plan["recording_id"].unique()],
    )
    con.commit()
    return pd.DataFrame(rows, columns=["dataset", "site", "month", "recordings", "windows"])
