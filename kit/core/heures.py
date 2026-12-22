"""Heures locales d'un détecteur : plages d'heures et décalage horaire du site, jeu par jeu.

Une seule source pour trois règles que chaque module refaisait à sa façon (audit de
portabilité du 09/12/2026, lot 4) :

- une plage d'heures `[a, b[` (heures locales, décimales permises : `[18.5, 20]`) peut passer
  minuit quand `a > b` : `[19, 5]` = de 19 h à 5 h (`in_hours`) ;
- une heure inconnue (enregistrement sans `start_utc`, clip d'un jeu public) n'est dans aucune
  plage, ni hors d'elles : chaque appelant la compte à part ;
- l'heure locale d'un enregistrement se lit avec le décalage du site de son jeu
  (`recorder.dataset_utc_offset_h`, par jeu), à défaut celui du détecteur
  (`recorder.filename_utc_offset_h`) : `utc_offsets`, `local_datetimes`.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
import pandas as pd

# Clés de la configuration qui portent des plages d'heures locales, vérifiées au chargement.
HOUR_RANGE_KEYS = (
    ("peak_hours_local",),
    ("activity", "reference", "peak_hours"),
    ("selection", "phenology", "priority_hours"),
)


def check_ranges(ranges: Any, where: str = "plages d'heures") -> list[list[float]]:
    """Les plages `[[début, fin], …]` (heures locales) validées : deux bornes numériques dans
    [0, 24], distinctes. ValueError qui nomme la clé sinon. `[a, b]` avec `a > b` passe minuit."""
    if ranges is None:
        return []
    if not isinstance(ranges, list | tuple):
        raise ValueError(f"{where} : liste de plages [début, fin] attendue, pas {ranges!r}")
    out = []
    for item in ranges:
        if not isinstance(item, list | tuple) or len(item) != 2:
            raise ValueError(f"{where} : plage {item!r} : deux bornes [début, fin] attendues")
        try:
            a, b = float(item[0]), float(item[1])
        except (TypeError, ValueError):
            raise ValueError(f"{where} : plage {item!r} : bornes numériques attendues") from None
        if not (0 <= a <= 24 and 0 <= b <= 24):
            raise ValueError(f"{where} : plage {item!r} : bornes entre 0 et 24 attendues")
        if a == b:
            raise ValueError(
                f"{where} : plage {item!r} vide (début = fin) ; toute la journée : [0, 24]"
            )
        out.append([a, b])
    return out


def check_config_ranges(cfg: Mapping[str, Any]) -> None:
    """`check_ranges` sur toutes les plages d'heures de la configuration (`HOUR_RANGE_KEYS`,
    et `selection.phenology.site_hours`), au chargement : une plage fausse est dite avant
    qu'une file d'écoute ou une courbe ne se vide sans raison."""
    for keys in HOUR_RANGE_KEYS:
        value: Any = cfg
        for key in keys:
            value = value.get(key) if isinstance(value, Mapping) else None
        check_ranges(value, ".".join(keys))
    phenology = (cfg.get("selection") or {}).get("phenology") or {}
    for site, ranges in (phenology.get("site_hours") or {}).items():
        check_ranges(ranges, f"selection.phenology.site_hours.{site}")


def split_ranges(ranges: Iterable[Iterable[float]] | None) -> list[tuple[float, float]]:
    """Les plages en morceaux `[a, b[` avec a < b : une plage qui passe minuit (`[19, 5]`)
    donne `[19, 24[` et `[0, 5[`."""
    out = []
    for a, b in ranges or []:
        a, b = float(a), float(b)
        if a > b:
            out += [(a, 24.0), (0.0, b)]
        else:
            out.append((a, b))
    return out


def in_hours(hours: Any, ranges: Iterable[Iterable[float]] | None) -> np.ndarray:
    """Vrai pour chaque heure locale (décimale : 18,5 = 18 h 30) dans l'une des plages
    `[début, fin[`. Une plage `[a, b]` avec `a > b` passe minuit. Heure inconnue (NaN) : faux,
    à compter à part (elle n'est pas non plus « hors des plages »)."""
    h = np.asarray(pd.to_numeric(pd.Series(np.ravel(hours)), errors="coerce"), dtype=float)
    out = np.zeros(h.shape, dtype=bool)
    for a, b in split_ranges(ranges):
        out |= (h >= a) & (h < b)
    return out


def whole_day(ranges: Iterable[Iterable[float]] | None) -> bool:
    """Vrai si les plages couvrent les 24 h : un filtre d'heures n'écarte alors rien, pas même
    un enregistrement sans heure."""
    covered = 0.0
    for a, b in sorted(split_ranges(ranges)):
        if a > covered:
            return False
        covered = max(covered, b)
    return covered >= 24


def nfc_name(value: Any) -> str:
    """Nom d'un jeu en Unicode NFC : un réglage par jeu se compare ainsi des deux côtés (X52 du
    troisième tour de l'audit de portabilité : une clé collée du Finder de macOS est en NFD, la
    base en NFC, et le réglage du jeu était ignoré sans rien dire), comme les règles de piste."""
    return unicodedata.normalize("NFC", str(value))


def dataset_offsets(cfg: Mapping[str, Any]) -> dict[str, float]:
    """`recorder.dataset_utc_offset_h` : {jeu : heure locale du site − UTC}, pour les jeux d'un
    détecteur qui ne sont pas dans le fuseau de `recorder.filename_utc_offset_h` (Gunshot : le
    jeu du Belize à UTC−6 parmi des jeux à UTC−3). Vide par défaut. Noms en NFC (`nfc_name`)."""
    recorder = cfg.get("recorder") or {}
    offsets = recorder.get("dataset_utc_offset_h") or {}
    return {nfc_name(k): float(v) for k, v in offsets.items()}


def utc_offsets(cfg: Mapping[str, Any], datasets: pd.Series) -> pd.Series:
    """Décalage de l'heure locale du site (heures) de chaque ligne, selon son jeu :
    `recorder.dataset_utc_offset_h`, sinon `recorder.filename_utc_offset_h`. Même index que
    `datasets`."""
    default = float((cfg.get("recorder") or {}).get("filename_utc_offset_h") or 0.0)
    return row_offsets(datasets, default, dataset_offsets(cfg))


def row_offsets(
    datasets: pd.Series, default: float, by_dataset: Mapping[str, float] | None = None
) -> pd.Series:
    """`utc_offsets` sans la configuration : `by_dataset[jeu]`, sinon `default`. Noms comparés
    en NFC (`nfc_name`)."""
    if not by_dataset:
        return pd.Series(float(default), index=datasets.index, dtype=float)
    mapping = {nfc_name(k): float(v) for k, v in by_dataset.items()}
    return datasets.map(nfc_name).map(mapping).fillna(float(default)).astype(float)


def local_datetimes(start_utc: pd.Series, offsets: float | pd.Series) -> pd.Series:
    """Heures locales (naïves) des débuts `start_utc` (ISO UTC), au décalage `offsets` : un
    nombre, ou une série alignée sur `start_utc` (`utc_offsets`). NaT sans `start_utc`."""
    t = pd.to_datetime(start_utc, utc=True, errors="coerce")
    if isinstance(offsets, pd.Series):
        shift = pd.to_timedelta(offsets.to_numpy(dtype=float), unit="h")
        local = t + pd.Series(shift, index=t.index)
    else:
        local = t + pd.Timedelta(hours=float(offsets))
    return local.dt.tz_localize(None)


def local_hours(start_utc: pd.Series, offsets: float | pd.Series) -> pd.Series:
    """Heure locale décimale (18,5 = 18 h 30) des débuts ; NaN sans `start_utc`."""
    t = local_datetimes(start_utc, offsets)
    return t.dt.hour + t.dt.minute / 60 + t.dt.second / 3600
