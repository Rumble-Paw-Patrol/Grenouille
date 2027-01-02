"""Contrôle qualité par enregistrement : les drapeaux.

Un drapeau est une remarque sur un enregistrement, rangée dans `recordings.qc_flags` (le
fichier n'est jamais touché). Trois origines :
- inventaire, sans lire l'audio : durée anormale (`duration_off`), hors relevé
  (`off_campaign`), horloge douteuse (`clock_off`, une remarque : n'écarte plus rien,
  DECISIONS n° 191) ;
- audio, calculé sur le son (`kit … qc`, avant tout encodage) : silencieux, son étouffé
  (`muffled`) ; indices simples (numpy/scipy) des deux pistes, seuils de config/default.yaml
  calibrés par `kit … qc-calibrate` ;
- écoute : clé `annotated`, présente sur tout enregistrement annoté à la main, avec la liste
  des drapeaux que l'annotateur y a posés (label `artefact_muffled`, label ou mention de pluie).

Son étouffé (micro dans un sac, bonnette contre le sol…) : un enregistrement n'est écarté que si
**toutes ses pistes** le sont (`muffled_0` et `muffled_1`, et `muffled_2`… au-delà de deux
pistes, chacune par la carte CUSUM, `muffled_cusum`) ; si une piste est valable il reste dans le
corpus avec son drapeau (DECISIONS n° 203). Une piste muette (entrée sans micro) ne compte pas :
elle n'est ni étouffée ni valable.

Le contrôle audio ne sert qu'à sortir du projet les fichiers cassés ou sans rapport avec lui
(DECISIONS n° 174) : il ne signale ni la pluie ni la saturation, qui font partie du milieu
enregistré (n° 79). Seuls les drapeaux de `qc.exclude` (`excluding_flags`, défaut
`EXCLUDING_FLAGS`) écartent un enregistrement du corpus (jamais encodé) ; `qc.checks`
(`enabled_checks`) choisit les contrôles calculés : un détecteur de cibles basses (coups de feu,
pluie, kwata) peut ne pas calculer ni écarter le son étouffé. Un enregistrement où une cible a
été entendue n'est jamais écarté : l'écoute prime sur le calcul.
"""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from typing import Any

import numpy as np
import pandas as pd
import soundfile as sf
from scipy import fft
from scipy.signal import get_window, welch

from kit.core.audio import BLOCK_FRAMES, finite
from kit.core.heures import local_datetimes, nfc_name, row_offsets
from kit.inputs.labels import FLAG_NAMES, POSITIVE_LABELS

# Drapeaux qui écartent un enregistrement du corpus : jamais encodé, donc ni candidat à écouter,
# ni score. La pluie notée à l'écoute est une remarque.
# Drapeaux confirmés à l'écoute (`confirm_flags`) : clés propres, que ni l'inventaire ni le
# contrôle audio ne réécrivent. Ils écartent comme le drapeau calculé, qu'il soit levé ou non.
CONFIRMED_FLAGS = ("confirmed_muffled", "confirmed_duration_off", "confirmed_off_campaign")
# Écouté et gardé malgré un drapeau (calculé ou posé à l'écoute) : l'emporte sur tous les autres.
KEEP_FLAG = "keep"
# Enregistrement dit inutilisable à l'écoute (« poubelle », « micro dans le sac » : étiquette de
# condition « discard ») : écarté pour tout détecteur, même sans `muffled` dans `qc.exclude`
# (S21 de l'audit de portabilité, DECISIONS n° 238). Distinct du son étouffé calculé.
DISCARD_FLAG = "discard"
EXCLUDING_FLAGS = (
    "muffled", "silent", "duration_off", "off_campaign", *CONFIRMED_FLAGS, DISCARD_FLAG
)  # fmt: skip
AUDIO_FLAGS = ("silent", "muffled")
# Ancien nom du drapeau (« micro dans sac », piste 0 seule, avant le n° 203) : lu comme `muffled`
# tant que `kit … qc` n'a pas recalculé la base, donc l'enregistrement reste écarté.
LEGACY_FLAGS = {"in_bag": "muffled"}


def parse_flags(qc: Any) -> dict[str, Any]:
    """Contenu de `recordings.qc_flags` (JSON, dict déjà lu, ou vide). Les anciens noms de
    drapeaux (`LEGACY_FLAGS`) sont lus sous le nouveau, dans les clés et dans `annotated`."""
    if isinstance(qc, dict):
        flags = qc
    else:
        flags = json.loads(qc) if isinstance(qc, str) and qc else {}
    if any(k in LEGACY_FLAGS for k in flags) or any(
        k in LEGACY_FLAGS for k in flags.get("annotated", ())
    ):
        flags = {LEGACY_FLAGS.get(k, k): v for k, v in flags.items()} | {
            k: v for k, v in flags.items() if k not in LEGACY_FLAGS
        }
        if "annotated" in flags:
            flags["annotated"] = [LEGACY_FLAGS.get(k, k) for k in flags["annotated"]]
    return flags


def flag_raised(flags: dict[str, Any], key: str) -> bool:
    """Drapeau levé par le calcul (inventaire, audio) ou posé à l'écoute."""
    return bool(flags.get(key)) or key in flags.get("annotated", ())


CHECKS = ("silent", "muffled", "duration_off", "off_campaign", "clock_off")
# Drapeaux que pose chaque contrôle : un contrôle absent de `qc.checks` ne pose aucun d'eux (et
# retire ceux d'un calcul d'avant). `survey_edge` (zone tampon) va avec le hors relevé ;
# `muffled_0`/`muffled_1` (et `muffled_<k>` au-delà de deux pistes, `is_track_flag`) avec le son
# étouffé, et avec eux le repli de piste qu'ils commandent
# (`embedding.channels.recording_channel`).
CHECK_FLAGS = {
    "silent": ("silent",),
    "muffled": ("muffled", "muffled_0", "muffled_1"),
    "duration_off": ("duration_off",),
    "off_campaign": ("off_campaign", "survey_edge"),
    "clock_off": ("clock_off",),
}
# Coupure du rapport « étouffé » (`hf_ratio`, énergie au-dessus / énergie totale) : 2 kHz,
# valeur d'avant le template, calibrée sur les Song Meter de l'ONF (A. blanci chante vers
# 5 kHz ; un micro dans un sac perd surtout l'aigu). `qc.muffled_hf_hz` la remplace.
MUFFLED_HF_HZ = 2000.0


def excluding_flags(cfg: dict[str, Any] | None) -> tuple[str, ...]:
    """Drapeaux qui écartent un enregistrement pour ce détecteur : `qc.exclude` (défaut :
    `EXCLUDING_FLAGS`), chacun avec sa version confirmée à l'écoute (`confirmed_<drapeau>`)
    s'il en a une. Retirer `muffled` garde les micros étouffés (cibles basses fréquences).
    `ValueError` pour un nom qui n'est pas un drapeau (`labels.FLAG_NAMES`, hors `keep` et
    `annotated`) : une faute de frappe (« mufled ») n'écarterait plus rien sans le dire, comme
    dans `effective_checks`. `ValueError` aussi pour une ligne `exclude:` laissée vide (YAML
    null, `_vide`) : elle remplacerait la liste générique par le défaut d'A. blanci, `muffled`
    compris, alors qu'on la vide d'ordinaire pour ne garder que `discard` (cible basse).
    `discard` (inutilisable, dit à l'écoute) écarte toujours, qu'il soit dans la liste ou non
    (S21)."""
    qc = (cfg or {}).get("qc") or {}
    _vide(qc, "exclude", "pour n'écarter que les enregistrements dits inutilisables à l'écoute")
    chosen = qc.get("exclude")
    if chosen is None:
        return EXCLUDING_FLAGS
    keys = [str(k) for k in chosen]
    allowed = [f for f in FLAG_NAMES if f not in ("keep", "annotated")]
    unknown = sorted(set(keys) - set(allowed))
    if unknown:
        raise ValueError(f"qc.exclude : drapeau(x) inconnu(s) {unknown} (attendus : {allowed})")
    keys += [c for c in CONFIRMED_FLAGS if c.removeprefix("confirmed_") in keys]
    return tuple(dict.fromkeys([*keys, DISCARD_FLAG]))


def enabled_checks(cfg: dict[str, Any] | None) -> frozenset[str]:
    """Contrôles calculés pour ce détecteur (`qc.checks`, défaut : tous, `CHECKS`). Un contrôle
    absent ne pose pas son drapeau. Ligne `checks:` laissée vide (YAML null) : `ValueError`
    (`_vide`), plutôt que tous les contrôles en silence."""
    qc = (cfg or {}).get("qc") or {}
    _vide(qc, "checks", "pour ne rien contrôler")
    chosen = qc.get("checks")
    return frozenset(CHECKS if chosen is None else (str(k) for k in chosen))


def _vide(qc: dict[str, Any], key: str, empty: str) -> None:
    """`ValueError` si la clé `key` est présente dans la section `qc` mais vaut None : une ligne
    `exclude:` ou `checks:` laissée vide dans un detecteur.yaml. `_merge` remplace alors la
    liste générique par None, que l'on prendrait pour le défaut, alors que l'intention est le
    plus souvent « aucun » (règle d'`inventaire.datasets`, où vide veut dire tous les jeux,
    inverse). Erreur plutôt qu'un sens deviné : `[]` ou la ligne retirée disent l'intention.
    Absente (configs faites à la main, `{"qc": {}}`) : le défaut, sans erreur."""
    if key in qc and qc[key] is None:
        raise ValueError(
            f"qc.{key} vide : écrire [] {empty}, ou retirer la ligne pour le défaut "
            "(config/default.yaml)"
        )


def effective_checks(cfg: dict[str, Any] | None) -> frozenset[str]:
    """Contrôles réellement calculés : `enabled_checks`, sans `duration_off` quand
    `qc.expected_duration_s` est vide (pas de programme connu, donc pas de durée anormale).
    `ValueError` pour un contrôle inconnu : une faute de frappe ne doit pas retirer un contrôle
    sans le dire."""
    checks = set(enabled_checks(cfg))
    unknown = sorted(checks - set(CHECKS))
    if unknown:
        raise ValueError(f"qc.checks : contrôle(s) inconnu(s) {unknown} (attendus : {CHECKS})")
    if ((cfg or {}).get("qc") or {}).get("expected_duration_s", 0) is None:
        checks.discard("duration_off")
    return frozenset(checks)


def expected_durations(datasets: pd.Series, durations: pd.Series, expected: Any) -> pd.Series:
    """Durée attendue de chaque enregistrement (`qc.expected_duration_s`), alignée sur
    `durations` ; NaN quand sa durée n'est pas contrôlée. `expected` (F69 de l'audit de
    portabilité) : vide (aucun contrôle), un nombre (tous les jeux), une liste de durées
    admises (la plus proche de chaque enregistrement), ou un dictionnaire {jeu : nombre ou
    liste} : un jeu absent du dictionnaire n'est pas contrôlé (clips publics de durées
    variées à côté d'un parc de terrain)."""
    index = durations.index
    if expected is None:
        return pd.Series(np.nan, index=index, dtype=float)
    if not isinstance(expected, Mapping | list | tuple):
        return pd.Series(float(expected), index=index, dtype=float)
    by_dataset = {}  # noms de jeu en NFC des deux côtés, comme les décalages (X52)
    if isinstance(expected, Mapping):
        by_dataset = {nfc_name(k): v for k, v in expected.items()}

    def admitted(dataset: Any) -> list[float]:
        value = by_dataset.get(nfc_name(dataset)) if isinstance(expected, Mapping) else expected
        if value is None:
            return []
        return [float(v) for v in (value if isinstance(value, list | tuple) else [value])]

    out = []
    for dataset, duration in zip(datasets, durations, strict=True):
        options = admitted(dataset)
        if not options:
            out.append(np.nan)
        elif duration is None or duration != duration:
            out.append(options[0])
        else:
            out.append(min(options, key=lambda e: abs(float(duration) - e)))
    return pd.Series(out, index=index, dtype=float)


def duration_off_mask(
    datasets: pd.Series, durations: pd.Series, thresholds: Mapping[str, Any]
) -> pd.Series:
    """Durée anormale : à plus de `qc.duration_tolerance_s` de la durée attendue
    (`expected_durations`) ; jamais pour un enregistrement dont la durée n'est pas contrôlée."""
    expected = expected_durations(datasets, durations, thresholds.get("expected_duration_s"))
    gap = (pd.to_numeric(durations, errors="coerce") - expected).abs()
    return (gap > float(thresholds["duration_tolerance_s"])).fillna(False).astype(bool)


def muffled_hf_hz(thresholds: dict[str, Any] | None) -> float:
    """Coupure du rapport « étouffé » (`qc.muffled_hf_hz`, défaut `MUFFLED_HF_HZ`)."""
    value = (thresholds or {}).get("muffled_hf_hz")
    return MUFFLED_HF_HZ if value is None else float(value)


def is_track_flag(key: str) -> bool:
    """Drapeau du son étouffé d'une piste : `muffled_0`, `muffled_1`, `muffled_2`…"""
    return re.fullmatch(r"muffled_\d+", key) is not None


def _missing_track(flags: Mapping[str, Any], channels: Any) -> bool:
    """Une piste au-delà de la première n'a pas d'indices rangés : la seconde, et les suivantes
    quand `recordings.channels` en dit plus de deux ; jamais pour un mono."""
    n = 2 if channels is None or pd.isna(channels) else int(channels)
    return any(f"indices_{k}" not in flags for k in range(1, n))


def hf_measurable(indices: Mapping[str, Any] | None, thresholds: Mapping[str, Any] | None) -> bool:
    """Le son étouffé se juge-t-il sur cette piste ? Non quand la moitié de la f_e (`sr` des
    indices, rangé depuis le lot 7 de l'audit de portabilité, ou `recordings.sample_rate`
    ajouté par `apply_audio_flags`) ne dépasse pas la coupure `qc.muffled_hf_hz` : `hf_ratio`
    vaut alors ≈ 0 par construction (S82 : AudioMoth à 4 kHz, hydrophone à 2 kHz), ce n'est pas
    un micro dans un sac. Sans f_e connue : jugé, comme avant."""
    sr = (indices or {}).get("sr")
    return not sr or float(sr) / 2 > muffled_hf_hz(dict(thresholds or {}))


def _checks_of(thresholds: dict[str, Any] | None) -> frozenset[str]:
    """`effective_checks` lus dans la section `qc` (les fonctions de ce module la reçoivent
    seule, sous le nom `thresholds`)."""
    return effective_checks({"qc": thresholds or {}})


def _exclude_of(thresholds: dict[str, Any] | None) -> tuple[str, ...]:
    """`excluding_flags` lus dans la section `qc`."""
    return excluding_flags({"qc": thresholds or {}})


def _off_flags(checks: frozenset[str]) -> tuple[str, ...]:
    """Drapeaux des contrôles qui ne sont pas calculés (`CHECK_FLAGS`)."""
    return tuple(f for c, flags in CHECK_FLAGS.items() if c not in checks for f in flags)


def is_excluded(qc: Any, keys: tuple[str, ...] = EXCLUDING_FLAGS) -> bool:
    """Écarté par l'un des drapeaux `keys`, sauf `keep` (écouté et jugé bon, `keep_flags`)."""
    flags = parse_flags(qc)
    if flags.get(KEEP_FLAG):
        return False
    return any(flag_raised(flags, k) for k in keys)


def confirm_flags(
    con: sqlite3.Connection, recording_ids: Iterable[str], flags: Iterable[str]
) -> int:
    """Pose `confirmed_<drapeau>` sur ces enregistrements, après écoute. Renvoie le nombre
    d'enregistrements modifiés. Les autres clés de `qc_flags` ne bougent pas."""
    keys = [f"confirmed_{f}" for f in flags]
    unknown = [k for k in keys if k not in CONFIRMED_FLAGS]
    if unknown:
        raise ValueError(f"drapeau inconnu : {unknown} (attendus : {CONFIRMED_FLAGS})")
    updates = []
    for rid in dict.fromkeys(recording_ids):
        row = con.execute(
            "SELECT qc_flags FROM recordings WHERE recording_id = ?", (rid,)
        ).fetchone()
        if row is None:
            raise KeyError(f"enregistrement absent de la base : {rid}")
        current = parse_flags(row[0])
        new = current | dict.fromkeys(keys, True)
        if new != current:
            updates.append((json.dumps(new), rid))
    _write_flags(con, updates)
    return len(updates)


def keep_flags(con: sqlite3.Connection, recording_ids: Iterable[str]) -> int:
    """Pose `keep` sur ces enregistrements : plus écartés, quels que soient leurs drapeaux.
    Renvoie le nombre d'enregistrements modifiés."""
    updates = []
    for rid in dict.fromkeys(recording_ids):
        row = con.execute(
            "SELECT qc_flags FROM recordings WHERE recording_id = ?", (rid,)
        ).fetchone()
        if row is None:
            raise KeyError(f"enregistrement absent de la base : {rid}")
        current = parse_flags(row[0])
        if not current.get(KEEP_FLAG):
            updates.append((json.dumps(current | {KEEP_FLAG: True}), rid))
    _write_flags(con, updates)
    return len(updates)


def positive_recordings(con: sqlite3.Connection, heard_only: bool = False) -> set[str]:
    """Enregistrements où une cible a été entendue : une fenêtre a pour dernier label un
    positif, ou un intervalle positif est encore valable (annotation par intervalles, n° 182).

    `heard_only` (protection des positifs contre les drapeaux écartants : `embed`, rapport
    d'inventaire) : sans les intervalles importés d'une table d'un autre outil (`spans.source`
    `external`, `externes.SOURCE`), que personne n'a écoutés ici. S78 de l'audit de
    portabilité : les 11 tirs muets de Gunshot étaient gardés sur leur seule étiquette
    externe, les 35 bruits muets écartés ; un clip muet gardé était alors un tir à 100 %."""
    from kit.inputs.dataset import _positive_intervals, load_spans

    marks = ", ".join("?" * len(POSITIVE_LABELS))
    rows = con.execute(
        f"""SELECT DISTINCT w.recording_id FROM labels l JOIN windows w USING (window_id)
            WHERE l.label_id IN (SELECT MAX(label_id) FROM labels GROUP BY window_id)
              AND l.label IN ({marks})""",
        POSITIVE_LABELS,
    )
    spans, intervals = load_spans(con)
    valid = _positive_intervals(spans, intervals)
    if heard_only and len(valid):
        external = {
            sid for (sid,) in con.execute("SELECT span_id FROM spans WHERE source = 'external'")
        }
        if external:
            valid = _positive_intervals(spans, intervals[~intervals["span_id"].isin(external)])
    return {row[0] for row in rows} | set(valid["recording_id"])


def _welch(x: np.ndarray, sr: int, nperseg: int = 2048) -> tuple[np.ndarray, np.ndarray]:
    """Densité spectrale de `scipy.signal.welch(x, fs=sr, nperseg=nperseg)` (Hann, recouvrement
    de moitié, moyenne de chaque segment retirée), par paquets de segments : trois à quatre fois
    plus vite sur un enregistrement de 2 min, écart relatif de 1e-7 (somme en double précision).
    Un signal de moins de deux segments passe par scipy."""
    if len(x) < 2 * nperseg:
        return welch(x, fs=sr, nperseg=min(nperseg, len(x)))
    window = get_window("hann", nperseg).astype(x.dtype)
    segments = np.lib.stride_tricks.sliding_window_view(x, nperseg)[:: nperseg // 2]
    return fft.rfftfreq(nperseg, 1 / sr), _psd(
        _segments_power(segments, window), len(segments), sr, window
    )


def _segments_power(segments: np.ndarray, window: np.ndarray) -> np.ndarray:
    """Somme des |spectre|² des segments (moyenne de chacun retirée), par paquets de 256."""
    power = np.zeros(len(window) // 2 + 1)
    for i in range(0, len(segments), 256):
        chunk = segments[i : i + 256]
        spectrum = fft.rfft((chunk - chunk.mean(axis=-1, keepdims=True)) * window, axis=-1)
        power += (spectrum.real**2 + spectrum.imag**2).sum(axis=0, dtype=np.float64)
    return power


def _psd(power: np.ndarray, count: int, sr: int, window: np.ndarray) -> np.ndarray:
    """Densité spectrale de `count` segments sommés par `_segments_power`."""
    psd = power / (count * sr * float((window * window).sum()))
    psd[1:-1] *= 2  # spectre d'un seul côté : tout sauf le continu et Nyquist compte double
    return psd


# Part d'échantillons qui ne sont pas des nombres (NaN, infinis) au-delà de laquelle une piste n'a
# plus de son utilisable. Lus comme des zéros (`core.audio.finite`), ils ajoutent une erreur dont
# l'énergie, s'ils tombent au hasard, est en moyenne cette part de celle du son : à 1 %, 20 dB
# sous lui. D'un seul tenant, 1 % de 2 min fait 1,2 s, moins qu'une fenêtre.
INVALID_MAX = 0.01
SILENCE_DBFS = -200.0  # niveau d'une piste nulle (`_indices`), sous tout `qc.silent_dbfs`


def qc_indices(
    wav: np.ndarray, sr: int, hf_hz: float = MUFFLED_HF_HZ, invalid: float | None = None
) -> dict[str, float]:
    """Indices d'une piste : niveau (RMS en dBFS), crête, part saturée, `hf_ratio` (énergie
    au-dessus de `hf_hz` sur l'énergie au-dessus de 100 Hz, `qc.muffled_hf_hz`) et platitude du
    spectre entre 1 et 10 kHz. Une coupure autre que 2 kHz est rangée avec eux (`hf_hz`) :
    `kit … qc` remesure les enregistrements mesurés à une autre coupure que celle du
    détecteur. `invalid` : part d'échantillons impossibles du fichier, quand `wav` en a déjà été
    débarrassé (`load_audio`) ; sinon comptée ici (`_indices`)."""
    clean = finite(wav)
    if invalid is None:
        invalid = 0.0 if clean is wav else float(np.mean(~np.isfinite(wav)))
    wav = clean
    x = wav - wav.mean()
    rms = float(np.sqrt(np.mean(x**2))) if len(x) else 0.0
    freqs, psd = _welch(x, sr)
    peak = float(np.abs(wav).max()) if len(wav) else 0.0
    clip = float(np.mean(np.abs(wav) >= 0.999)) if len(wav) else 0.0
    return _indices(freqs, psd, sr, hf_hz, rms=rms, peak=peak, clip=clip, invalid=invalid)


def _indices(
    freqs: np.ndarray, psd: np.ndarray, sr: int, hf_hz: float, *, rms: float, peak: float,
    clip: float, invalid: float = 0.0,
) -> dict[str, float]:  # fmt: skip
    """Indices de `qc_indices` d'après la densité spectrale et les sommes d'une piste. Une piste
    qui a des échantillons impossibles porte leur part (`invalid_fraction`) ; au-delà
    d'`INVALID_MAX`, son niveau est celui du silence : elle est alors traitée partout comme une
    piste muette (`silent`, carte du son étouffé, piste de repli)."""
    total = psd[freqs >= 100].sum()
    hf = psd[freqs >= hf_hz].sum()
    mid = psd[(freqs >= 1000) & (freqs <= min(10000, sr / 2))]
    flatness = (
        float(np.exp(np.mean(np.log(mid + 1e-20))) / (mid.mean() + 1e-20)) if len(mid) else 0.0
    )
    return {
        "rms_dbfs": (
            SILENCE_DBFS if invalid > INVALID_MAX else 20 * float(np.log10(max(rms, 1e-10)))
        ),
        "peak": peak,
        "clip_fraction": clip,
        "hf_ratio": float(hf / total) if total > 0 else 0.0,
        "flatness_1_10k": flatness,
        "sr": float(sr),  # S82 : f_e de la piste mesurée (`hf_measurable`)
        # F61 : coupure du rapport, dite seulement hors du défaut (indices de Blanci inchangés)
        **({} if hf_hz == MUFFLED_HF_HZ else {"hf_hz": float(hf_hz)}),
        # au moins 1e-6 : un seul échantillon ne s'arrondit pas à 0 (`qc_flags`)
        **({"invalid_fraction": max(float(invalid), 1e-6)} if invalid else {}),
    }


def hf_ratios(wav: np.ndarray, sr: int, cutoffs: Iterable[float]) -> list[float]:
    """`hf_ratio` d'une piste à chaque coupure, d'après une seule densité spectrale (essai d'une
    autre `qc.muffled_hf_hz`, `kit … qc-calibrate --grille`) ; NaN quand la moitié de la f_e ne
    dépasse pas la coupure (S82)."""
    freqs, psd = _welch(wav - wav.mean(), sr)
    total = psd[freqs >= 100].sum()
    return [
        float("nan") if sr / 2 <= hz else float(psd[freqs >= hz].sum() / total) if total else 0.0
        for hz in cutoffs
    ]


LONG_QC_BYTES = 512 * 1024**2  # au-delà (pistes décodées en float32), lecture par blocs (B9)


def is_long_file(source: Any) -> bool:
    """Les pistes décodées de ce fichier dépassent-elles `LONG_QC_BYTES` ? (1 h de mono à
    48 kHz : 691 Mo ; les 2 min stéréo d'A. blanci : 46 Mo.)"""
    info = sf.info(source)
    if hasattr(source, "seek"):
        source.seek(0)
    return info.frames * info.channels * 4 > LONG_QC_BYTES


def stream_indices(
    source: Any, hf_hz: float = MUFFLED_HF_HZ, tracks: Iterable[int] | None = None
) -> list[dict[str, float]]:
    """`qc_indices` de chaque piste d'un fichier (ou des seules `tracks`), lu par blocs : un
    continu de 24 h ne tient pas en mémoire (B9 de l'audit de portabilité). Mêmes segments que
    `_welch` ; moyenne et RMS par sommes en double précision : écart relatif sous 1e-5 avec la
    lecture entière. Un fichier de moins de deux segments est lu en entier."""
    nperseg, step = 2048, 1024
    with sf.SoundFile(source) as f:
        sr = f.samplerate
        kept = list(range(f.channels)) if tracks is None else list(tracks)
        if f.frames < 2 * nperseg:
            wav = f.read(dtype="float32", always_2d=True)
            return [qc_indices(wav[:, k], sr, hf_hz) for k in kept]
        window = get_window("hann", nperseg).astype(np.float32)
        power = np.zeros((len(kept), nperseg // 2 + 1))
        total, squares = np.zeros(len(kept)), np.zeros(len(kept))
        peak, clipped = np.zeros(len(kept)), np.zeros(len(kept))
        invalid = np.zeros(len(kept))
        carry = np.zeros((0, len(kept)), dtype=np.float32)
        count = n = 0
        for block in f.blocks(blocksize=BLOCK_FRAMES, dtype="float32", always_2d=True):
            read = block[:, kept]
            block = finite(read)
            if block is not read:
                invalid += np.count_nonzero(~np.isfinite(read), axis=0)
            n += len(block)
            total += block.sum(axis=0, dtype=np.float64)
            squares += np.square(block, dtype=np.float64).sum(axis=0)
            level = np.abs(block)
            peak = np.maximum(peak, level.max(axis=0, initial=0.0))
            clipped += (level >= 0.999).sum(axis=0)
            carry = np.concatenate([carry, block])
            done = max(0, (len(carry) - nperseg) // step + 1)
            if done:
                for j in range(len(kept)):
                    track = np.ascontiguousarray(carry[:, j])
                    view = np.lib.stride_tricks.sliding_window_view(track, nperseg)[::step]
                    power[j] += _segments_power(view, window)
                count += done
                carry = carry[done * step :].copy()
    freqs = fft.rfftfreq(nperseg, 1 / sr)
    rms = np.sqrt(np.maximum(squares / n - (total / n) ** 2, 0.0))
    return [
        _indices(freqs, _psd(power[j], count, sr, window), sr, hf_hz, rms=float(rms[j]),
                 peak=float(peak[j]), clip=float(clipped[j] / n), invalid=float(invalid[j] / n))
        for j in range(len(kept))
    ]  # fmt: skip


def muffled_candidate(indices: dict[str, float], thresholds: dict[str, float]) -> bool:
    """Une piste d'un enregistrement ressemble à un son étouffé : pas silencieuse, et peu
    d'énergie au-dessus de la coupure. Un candidat, pas un drapeau (carte CUSUM, `muffled_cusum`) ;
    sert à décider de lire la piste 1. Jamais quand la f_e est trop basse pour en juger
    (`hf_measurable`, S82)."""
    return (
        indices["rms_dbfs"] >= thresholds["silent_dbfs"]
        and indices["hf_ratio"] < thresholds["muffled_hf_ratio"]
        and hf_measurable(indices, thresholds)
    )


def other_indices(flags: Mapping[str, Any]) -> dict[int, dict[str, float]]:
    """Indices rangés des pistes au-delà de la seconde ({2: indices_2, 3: indices_3…})."""
    found = {}
    for key, value in flags.items():
        m = re.fullmatch(r"indices_(\d+)", key)
        if m and int(m.group(1)) >= 2 and isinstance(value, Mapping):
            found[int(m.group(1))] = value
    return dict(sorted(found.items()))


def track_values(flags: Mapping[str, Any]) -> dict[int, dict[str, float]]:
    """Indices rangés de toutes les pistes au-delà de la première."""
    second = flags.get("indices_1")
    return ({} if second is None else {1: second}) | other_indices(flags)


def qc_flags(
    indices: dict[str, float],
    thresholds: dict[str, float],
    indices_1: dict[str, float] | None = None,
    others: Mapping[int, dict[str, float]] | None = None,
) -> dict[str, Any]:
    """Drapeaux audio d'après les indices de la piste 0 (micro 1) et, pour un fichier stéréo,
    de la piste 1 (micro 2). Les indices sont gardés avec eux : un seuil changé se réapplique
    sans relire l'audio (`apply_audio_flags`). Tous les indices mesurés sont rangés, y compris
    ceux qu'aucun drapeau ne lit (saturation, platitude du spectre).

    `muffled_0`, `muffled_1` (et `muffled_<k>` des pistes au-delà) ne sont ici que des candidats,
    jugés sur un seul enregistrement : `apply_audio_flags` les remplace par la carte CUSUM de la
    série du micro (`muffled_cusum`), et ne lève `muffled` que si toutes les pistes, hors
    pistes muettes, sont retenues (n° 203).

    `silent` : **toutes** les pistes mesurées sont muettes (S64 de l'audit de portabilité : une
    piste 0 morte n'écarte plus un enregistrement dont une autre piste est saine ; la piste lue
    passe alors sur l'autre, `channels.recording_channel`). `others` : indices des pistes 2 et
    au-delà ({2: …}), rangés sous `indices_<k>`.

    Contrôles au choix (`qc.checks`, lu dans `thresholds`) : sans `silent`, pas de clé
    `silent` ; sans `muffled`, aucun `muffled_<k>`. Les indices sont toujours rangés."""
    checks = _checks_of(thresholds)
    out: dict[str, Any] = {}
    measured = [indices, *([indices_1] if indices_1 is not None else []), *(others or {}).values()]
    if "silent" in checks:
        out["silent"] = all(bool(i["rms_dbfs"] < thresholds["silent_dbfs"]) for i in measured)
    if "muffled" in checks:
        out["muffled_0"] = muffled_candidate(indices, thresholds)
    out["indices"] = {k: round(v, 6) for k, v in indices.items()}
    if indices_1 is not None:
        if "muffled" in checks:
            out["muffled_1"] = muffled_candidate(indices_1, thresholds)
        out["indices_1"] = {k: round(v, 6) for k, v in indices_1.items()}
    for track, values in (others or {}).items():
        if "muffled" in checks:
            out[f"muffled_{track}"] = muffled_candidate(values, thresholds)
        out[f"indices_{track}"] = {k: round(v, 6) for k, v in values.items()}
    return out


def audio_qc(source: Any, thresholds: dict[str, float]) -> dict[str, Any]:
    """`qc_flags` d'un fichier audio (chemin ou tampon), toutes ses pistes lues en une fois (les
    pistes 2 et au-delà d'un enregistreur multipiste comprises, S64), à la coupure
    `qc.muffled_hf_hz`. Un fichier de plus de `LONG_QC_BYTES` est lu par blocs (B9). Un
    échantillon qui n'est pas un nombre compte comme un zéro, comme à l'encodage
    (`core.audio.finite`) ; leur part est rangée avec les indices, et une piste qui en a plus
    d'`INVALID_MAX` compte comme muette (`_indices`)."""
    hf_hz = muffled_hf_hz(thresholds)
    if is_long_file(source):
        first, *rest = stream_indices(source, hf_hz)
        return qc_flags(first, thresholds, rest[0] if rest else None, dict(enumerate(rest[1:], 2)))
    wav, sr = sf.read(source, dtype="float32", always_2d=True)
    second = qc_indices(wav[:, 1], sr, hf_hz) if wav.shape[1] > 1 else None
    others = {k: qc_indices(wav[:, k], sr, hf_hz) for k in range(2, wav.shape[1])}
    return qc_flags(qc_indices(wav[:, 0], sr, hf_hz), thresholds, second, others)


# --- Drapeaux d'inventaire : calculés sur les métadonnées, sans lire l'audio -----------------

METADATA_FLAGS = ("duration_off", "off_campaign", "clock_off", "survey_edge")


def survey_of(path: Any) -> str | None:
    """Le relevé d'origine d'un enregistrement : les deux premiers dossiers de son chemin en
    base (`Projet blanci 2025/RELEVE 3 Mataroni - 06-13 janv 2026`), en NFC. `None` sans chemin.
    Des dossiers seulement, jamais le nom du fichier : un jeu à plat (`<jeu>/fichier`) est un
    seul relevé, `<jeu>` (les chemins d'A. blanci ont tous au moins trois parties : inchangés)."""
    if not isinstance(path, str) or not path:
        return None
    parts = path.replace("\\", "/").split("/")
    folders = parts[:-1][:2]
    return unicodedata.normalize("NFC", "/".join(folders)) if folders else None


def declared_surveys(thresholds: dict[str, Any]) -> dict[tuple[str, str | None], tuple[Any, Any]]:
    """Les relevés aux dates déclarées (`qc.surveys`) : `{(relevé, site ou None): (pose, relève)}`.

    Chaque entrée de la configuration a `survey` (`survey_of`), `start` (jour de la pose) et `end`
    (jour de la relève), jours locaux inclus ; `site` est facultatif (relevé dont les sites n'ont
    pas été relevés le même jour : phénologie 2023-24). Une entrée avec `site` l'emporte sur
    celle du relevé entier. Lève `ValueError` sur une entrée incomplète, une relève avant la
    pose ou un relevé déclaré deux fois."""
    out: dict[tuple[str, str | None], tuple[Any, Any]] = {}
    for entry in thresholds.get("surveys") or ():
        try:
            survey, start, end = entry["survey"], entry["start"], entry["end"]
        except KeyError as err:
            raise ValueError(f"qc.surveys : clé {err} manquante dans {entry!r}") from err
        start, end = pd.Timestamp(start).normalize(), pd.Timestamp(end).normalize()
        if end < start:
            raise ValueError(f"qc.surveys : relève avant la pose dans {entry!r}")
        key = (unicodedata.normalize("NFC", str(survey)), entry.get("site"))
        if key in out:
            raise ValueError(f"qc.surveys : relevé déclaré deux fois : {key}")
        out[key] = (start, end)
    return out


def survey_windows(
    recordings: pd.DataFrame, thresholds: dict[str, Any]
) -> tuple[pd.Series, pd.Series]:
    """Pose et relève déclarées de chaque enregistrement (`NaT` : relevé sans dates).

    Entrée : `recordings` avec `path` et `site`. Sortie : deux séries `start`, `end` (jours, sans
    fuseau), de même index. Sans colonne `path`, tout est `NaT`."""
    start = pd.Series(pd.NaT, index=recordings.index, dtype="datetime64[ns]")
    end = start.copy()
    declared = declared_surveys(thresholds)
    if not declared or "path" not in recordings:
        return start, end
    for _, rows, (first, last) in _survey_rows(recordings, declared):
        start[rows], end[rows] = first, last
    return start, end


def _folders_of(path: Any) -> str | None:
    """Dossiers du chemin en base (sans le nom du fichier), en NFC, « / » ; None sans dossier."""
    if not isinstance(path, str) or "/" not in path.replace("\\", "/"):
        return None
    return unicodedata.normalize("NFC", path.replace("\\", "/").rpartition("/")[0])


def _survey_rows(
    recordings: pd.DataFrame, declared: dict[tuple[str, str | None], tuple[Any, Any]]
) -> list[tuple[tuple[str, str | None], pd.Series, tuple[Any, Any]]]:
    """[((relevé, site), lignes couvertes, (pose, relève))] de chaque relevé déclaré, dans
    l'ordre où les appliquer : relevés entiers d'abord, sites ensuite, et du dossier le moins
    profond au plus profond (le plus précis l'emporte). S77 de l'audit de portabilité :
    `survey` est un préfixe de dossiers (« 2025 » couvre « 2025/<site>/<micro>/… », comme
    « Projet/RELEVE 3 » couvre ses sous-dossiers) ; `site` se compare en texte (`site: 12`
    dans le YAML), en Unicode NFC des deux côtés (S106 : site d'un dossier créé sous macOS)."""
    folders = recordings["path"].map(_folders_of)
    sites = recordings["site"].map(
        lambda s: None if s is None or s != s else unicodedata.normalize("NFC", str(s))
    )
    entries = sorted(
        declared.items(), key=lambda kv: (kv[0][1] is not None, kv[0][0].count("/"))
    )
    out = []
    for (name, site), dates in entries:
        prefix = unicodedata.normalize("NFC", name.strip("/"))
        rows = folders.map(lambda f, p=prefix: f is not None and (f == p or f.startswith(p + "/")))
        if site is not None:
            rows &= sites == unicodedata.normalize("NFC", str(site))
        out.append(((name, site), rows.astype(bool), dates))
    return out


def empty_surveys(recordings: pd.DataFrame, thresholds: dict[str, Any]) -> list[str]:
    """Relevés déclarés (`qc.surveys`) qui ne couvrent aucun enregistrement : nom mal écrit,
    site d'un autre relevé… (S77) ; « relevé » ou « relevé (site X) ». Vide sans colonne
    `path`."""
    declared = declared_surveys(thresholds)
    if not declared or "path" not in recordings:
        return []
    return [
        name if site is None else f"{name} (site {site})"
        for (name, site), rows, _ in _survey_rows(recordings, declared)
        if not rows.any()
    ]


def position_in_survey(
    local: pd.Series, first: pd.Series, last: pd.Series, buffer_h: float = 0.0
) -> pd.Series:
    """Où tombe chaque heure locale par rapport à son relevé déclaré (`survey_windows`).

    `dans` : du début du jour de pose à la fin du jour de relève. `bordure avant` / `bordure
    après` : hors de ces jours, mais à moins de `buffer_h` heures (zone tampon : un micro
    récupéré le lendemain de la relève, posé la veille de la pose). `avant la pose` / `après la
    relève` : plus loin, hors relevé. `NaN` : relevé sans dates, ou fichier sans date."""
    buffer = pd.Timedelta(hours=float(buffer_h))
    begin, stop = first, last + pd.Timedelta(days=1)
    pos = pd.Series(np.nan, index=local.index, dtype=object)
    known = first.notna() & local.notna()
    pos[known & (local >= begin) & (local < stop)] = "dans"
    pos[known & (local < begin)] = "avant la pose"
    pos[known & (local < begin) & (local >= begin - buffer)] = "bordure avant"
    pos[known & (local >= stop)] = "après la relève"
    pos[known & (local >= stop) & (local < stop + buffer)] = "bordure après"
    return pos


def undeclared_surveys(recordings: pd.DataFrame, thresholds: dict[str, Any]) -> pd.DataFrame:
    """Les relevés sans dates déclarées, jugés par la règle de repli (trou de plus de
    `campaign_gap_days`) : une ligne par relevé d'origine (`survey`), avec son nombre
    d'enregistrements (`recordings`). Vide sans règle de repli (`campaign_gap_days` vide) ou
    sans contrôle `off_campaign` (`qc.checks`)."""
    if thresholds.get("campaign_gap_days") is None or "off_campaign" not in _checks_of(
        thresholds
    ):  # pas de règle de repli (template), ou pas de contrôle hors relevé : aucun relevé n'y passe
        return pd.DataFrame(columns=["survey", "recordings"])
    start, _ = survey_windows(recordings, thresholds)
    rest = recordings.loc[start.isna()]
    if "path" not in rest or rest.empty:
        return pd.DataFrame(columns=["survey", "recordings"])
    counts = rest["path"].map(survey_of).fillna("(sans chemin)").value_counts().sort_index()
    return counts.rename_axis("survey").rename("recordings").reset_index()


def metadata_flags(
    recordings: pd.DataFrame,
    thresholds: dict[str, Any],
    utc_offset_h: float,
    filename_tz_h: float | None = None,
    dataset_utc_offset_h: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """`duration_off`, `off_campaign`, `clock_off` et `survey_edge` par enregistrement.

    - duration_off : durée hors du programme (2 min ± tolérance) — tests, déclenchements
      manuels, fichiers coupés.
    - off_campaign : enregistrement hors des dates de son relevé. Un relevé déclaré dans
      `qc.surveys` (dossier d'origine, jour de pose, jour de relève, en jours locaux à
      `utc_offset_h`) écarte tout fichier daté hors de ces jours et de la zone tampon
      `survey_buffer_h` : essais de réglage d'avant la pose, restes de carte SD, enregistreur
      oublié après la relève.
    - survey_edge : fichier d'un relevé déclaré, hors des jours de pose à relève mais dans la
      zone tampon (`survey_buffer_h`, 24 h : micro posé la veille ou récupéré le lendemain).
      Remarque seulement : il reste dans le corpus. Un relevé sans dates
      déclarées (ou sans `path`) garde l'ancienne règle, de repli : pour chaque couple (jeu,
      site, micro), les dates sont découpées en blocs là où un trou dépasse `campaign_gap_days`,
      le plus gros bloc est la campagne, les autres en sortent. Elle devine les dates de pose et
      se trompe dans les deux sens (essais à 5,8-6,9 jours de la pose laissés passer, micro
      reposé tard écarté) ; `undeclared_surveys` liste les relevés qui y passent encore. Un
      fichier sans date n'est jamais signalé.
    - clock_off : l'heure du nom de fichier (lue au décalage des noms, `filename_tz_h`, par
      défaut `utc_offset_h` : l'enregistreur réglé à l'heure locale) et celle de l'en-tête
      (`start_utc`, GUANO) diffèrent de plus de `clock_tolerance_min` (DECISIONS n° 154 :
      un enregistreur de 2023-2024, en-tête en avance d'une heure). Remarque seulement : ces
      enregistrements restent dans le corpus (n° 191). Sans `path`, ou sans horodatage
      `<préfixe>_AAAAMMJJ_HHMMSS` ou `AAAAMMJJ_HHMMSS` (AudioMoth) dans le nom, rien n'est
      signalé.

    Contrôles au choix (`qc.checks`, lu dans `thresholds`, `effective_checks`) : un contrôle
    absent rend sa colonne fausse partout (`apply_metadata_flags` n'en range rien). Sans
    `expected_duration_s` (vide : programme inconnu), pas de `duration_off`. Sans
    `campaign_gap_days` (vide), pas de règle de repli : seuls les relevés déclarés comptent.

    `recordings` : recording_id, dataset, site, mic_id, start_utc, duration_s ; path.
    `utc_offset_h` : décalage de l'heure locale du site (`recorder.filename_utc_offset_h`) ;
    `dataset_utc_offset_h` ({jeu : décalage}, `recorder.dataset_utc_offset_h`) le remplace pour
    les jeux qu'il nomme, aux jours locaux des relevés comme à l'heure des noms quand
    `filename_tz_h` est vide : l'ingestion lit les noms d'un tel jeu à son décalage
    (`ingest.filename_tz`), le contrôle les compare au même (sans lui, tout un jeu daté par ses
    noms serait `clock_off`, de l'écart entre les deux décalages).
    """
    checks = _checks_of(thresholds)
    tolerance = float(thresholds["duration_tolerance_s"])
    gap_days = thresholds.get("campaign_gap_days")
    site_h = row_offsets(recordings["dataset"], float(utc_offset_h), dataset_utc_offset_h)
    names_h = site_h if filename_tz_h is None else float(filename_tz_h)

    df = recordings[["recording_id", "dataset", "site", "mic_id", "start_utc", "duration_s"]]
    out = pd.DataFrame({"recording_id": df["recording_id"]})
    if "duration_off" in checks:  # un nombre, une liste ou {jeu : durées} (F69)
        out["duration_off"] = duration_off_mask(
            df["dataset"], df["duration_s"], {**thresholds, "duration_tolerance_s": tolerance}
        ).to_numpy()
    else:
        out["duration_off"] = False
    out["off_campaign"] = False
    out["survey_edge"] = False

    t = pd.to_datetime(df["start_utc"], utc=True, errors="coerce")
    first, last = survey_windows(recordings, thresholds)
    if "off_campaign" in checks:
        local = local_datetimes(df["start_utc"], site_h)
        buffer_h = float(thresholds.get("survey_buffer_h", 0.0))
        where = position_in_survey(local, first, last, buffer_h)
        out["off_campaign"] = where.isin(("avant la pose", "après la relève")).to_numpy()
        out["survey_edge"] = where.isin(("bordure avant", "bordure après")).to_numpy()

    # Repli : ce que les dates déclarées ne couvrent pas, jugé sur la série de son micro.
    if "off_campaign" in checks and gap_days is not None:
        gap = pd.Timedelta(days=float(gap_days))
        dated = df.assign(t=t)[first.isna()].dropna(subset=["t"])
        keys = [dated[c].fillna("?") for c in ("dataset", "site", "mic_id")]
        for _, group in dated.sort_values("t").groupby(keys, sort=False):
            block = (group["t"].diff() > gap).cumsum()
            main = block.value_counts().idxmax()
            outside = group.index[block != main]
            out.loc[outside, "off_campaign"] = True

    out["clock_off"] = False
    if "path" in recordings and "clock_off" in checks:
        # `<préfixe>_AAAAMMJJ_HHMMSS` (Song Meter) ou `AAAAMMJJ_HHMMSS` seul (AudioMoth).
        stamp = recordings["path"].astype(str).str.extract(
            r"(?:^|[_/])(\d{8}_\d{6})\.\w+$"
        )[0]
        named = pd.to_datetime(stamp, format="%Y%m%d_%H%M%S", errors="coerce")
        local = local_datetimes(recordings["start_utc"], names_h)
        minutes = (local - named).dt.total_seconds().abs() / 60
        tolerance_min = float(thresholds.get("clock_tolerance_min", 5.0))
        out["clock_off"] = (minutes > tolerance_min).fillna(False).to_numpy()
    return out


def apply_metadata_flags(
    con: sqlite3.Connection,
    thresholds: dict[str, Any],
    utc_offset_h: float,
    filename_tz_h: float | None = None,
    dataset_utc_offset_h: Mapping[str, float] | None = None,
) -> dict[str, int]:
    """Recalcule les drapeaux d'inventaire et les fusionne dans `recordings.qc_flags`.

    Seules les clés de `METADATA_FLAGS` sont réécrites : les indices audio déjà
    calculés (pluie, saturation…) sont conservés. Le drapeau d'un contrôle non calculé
    (`qc.checks`, `effective_checks`) n'est pas rangé, et celui d'un calcul d'avant est retiré ;
    aucune autre clé n'est supprimée. `utc_offset_h`, `filename_tz_h`, `dataset_utc_offset_h` :
    `metadata_flags` (`ingest.metadata_offsets` les tire de `recorder`).
    """
    recordings = pd.read_sql_query(
        "SELECT recording_id, path, dataset, site, mic_id, start_utc, duration_s, qc_flags "
        "FROM recordings",
        con,
    )
    if recordings.empty:
        return dict.fromkeys(METADATA_FLAGS, 0)
    flags = metadata_flags(
        recordings, thresholds, utc_offset_h, filename_tz_h, dataset_utc_offset_h
    )
    flags = flags.set_index("recording_id")
    off = [k for k in _off_flags(_checks_of(thresholds)) if k in METADATA_FLAGS]
    written = [k for k in METADATA_FLAGS if k not in off]
    updates = []
    for rid, current in zip(recordings["recording_id"], recordings["qc_flags"], strict=True):
        merged = json.loads(current) if isinstance(current, str) and current else {}
        merged |= {k: bool(flags.at[rid, k]) for k in written}
        for k in off:
            merged.pop(k, None)
        updates.append((json.dumps(merged), rid))
    with con:
        con.executemany("UPDATE recordings SET qc_flags = ? WHERE recording_id = ?", updates)
    return {k: int(flags[k].sum()) if k in written else 0 for k in METADATA_FLAGS}


def _write_flags(con: sqlite3.Connection, updates: list[tuple[str, str]]) -> None:
    if updates:
        with con:
            con.executemany("UPDATE recordings SET qc_flags = ? WHERE recording_id = ?", updates)


def merge_audio_flags(
    con: sqlite3.Connection, recording_id: str, audio: dict[str, Any]
) -> dict[str, Any]:
    """Range les drapeaux audio d'un enregistrement sans effacer les autres ; renvoie le tout."""
    row = con.execute(
        "SELECT qc_flags FROM recordings WHERE recording_id = ?", (recording_id,)
    ).fetchone()
    merged = parse_flags(row[0] if row else None) | audio
    _write_flags(con, [(json.dumps(merged), recording_id)])
    return merged


def _is_measured(flags: Mapping[str, Any], channels: Any, thresholds: dict[str, Any]) -> bool:
    """Indices rangés, à la coupure du détecteur. Les autres pistes ne sont relues que si la
    piste 0 est candidate (sans elles, on ne sait pas si toutes les pistes sont étouffées) ou
    muette (sans elles, ni `silent` ni `muffled` ne se jugent, S64)."""
    if "indices" not in flags:
        return False
    muffled = "muffled" in _checks_of(thresholds)
    first = flags["indices"]
    if any(i.get("rms_dbfs") != i.get("rms_dbfs") for i in (first, *track_values(flags).values())):
        return False  # indices NaN, rangés avant que ces échantillons soient comptés : à refaire
    if muffled and first.get("hf_hz", MUFFLED_HF_HZ) != muffled_hf_hz(thresholds):
        return False  # F61 : mesuré à une autre coupure
    if not _missing_track(flags, channels):
        return True
    if first["rms_dbfs"] < thresholds["silent_dbfs"]:
        return False
    return not (muffled and muffled_candidate(first, thresholds))


def recordings_to_check(recordings: pd.DataFrame, thresholds: dict[str, Any]) -> list[Any]:
    """Lignes de `recordings` que `check_recordings` lirait d'abord : pas encore mesurées, ou à
    une autre coupure (`_is_measured`) ; aucune sans contrôle audio (`qc.checks`). Lue aussi par
    `pipeline --dry-run`. Les voisins d'un épisode (`_unread_neighbours`) viennent en plus."""
    if not {"silent", "muffled"} & _checks_of(thresholds):
        return []
    return [
        rec
        for rec in recordings.itertuples()
        if not _is_measured(parse_flags(rec.qc_flags), getattr(rec, "channels", 2), thresholds)
    ]


def check_recordings(
    con: sqlite3.Connection,
    recordings: pd.DataFrame,
    raw_root: Any,
    thresholds: dict[str, Any],
    workers: int = 4,
    commit_every: int = 100,
    progress_every: int = 1000,
    renamed: dict[str, str] | None = None,
) -> dict[str, int]:
    """Contrôle audio des enregistrements qui ne l'ont pas encore eu, sans encodeur : une
    lecture de chaque fichier, dans `workers` fils.

    À lancer avant le premier encodage (`kit … qc`) : `embed` ne le refait pas, et n'encode
    aucun enregistrement écarté. Reprenable : ce qui est fait est sauté.

    `renamed` (`audio.renamed`) : l'audio est cherché sous son chemin d'origine, puis sous le nom
    que lui a donné la copie sur un disque du stage.

    Contrôles au choix (`qc.checks`) : sans `silent` ni `muffled`, rien n'est lu (tout est
    compté `skipped`) ; sans `muffled`, la piste 1 n'est jamais lue. « Écartés » : selon
    `qc.exclude` (`excluding_flags`).

    Un enregistrement mesuré à une autre coupure que `qc.muffled_hf_hz` est remesuré (F61).
    """

    from kit.core.locate import stored_file

    report = {"checked": 0, "excluded": 0, "skipped": 0, "errors": 0}
    checks = _checks_of(thresholds)
    if not {"silent", "muffled"} & checks:
        report["skipped"] = len(recordings)
        return report
    protected = positive_recordings(con, heard_only=True)

    todo = recordings_to_check(recordings, thresholds)
    report["skipped"] = len(recordings) - len(todo)

    def prepare(rec: Any) -> dict[str, Any] | None:
        try:
            return audio_qc(stored_file(raw_root, rec.path, renamed), thresholds)
        except Exception:  # fichier illisible : déjà signalé à l'inventaire
            return None

    by_id = {rec.recording_id: rec for rec in recordings.itertuples()}
    todo_ids: set[str] = set()
    todo = todo or [by_id[rid] for rid in _unread_neighbours(con, by_id, thresholds)]
    while todo:
        todo_ids |= {rec.recording_id for rec in todo}
        _read_tracks(
            con,
            todo,
            prepare,
            workers,
            report,
            protected,
            raw_root,
            commit_every,
            progress_every,
            thresholds,
        )
        # L'épisode d'une piste 1 peut déborder celui de la piste 0, et la carte retient des
        # pistes 0 au-dessus du seuil : ces pistes 1 sont lues aussi, de proche en proche.
        todo = [
            by_id[rid] for rid in _unread_neighbours(con, by_id, thresholds) if rid not in todo_ids
        ]
    con.commit()
    return report


def _unread_neighbours(
    con: sqlite3.Connection, known: dict[str, Any], thresholds: dict[str, Any]
) -> list[str]:
    """Enregistrements à plusieurs pistes de `known` dont une piste au-delà de la 0 n'est pas lue
    et qu'il faut lire : la piste 0 est retenue par la carte CUSUM sans être candidate (dans un
    épisode, au-dessus de la référence), ou l'enregistrement suit ou précède au programme
    (créneau voisin du même micro, nuit sautée, `_programme_ranks`) un candidat d'une de ces
    pistes. La série du micro est lue dans toute la
    base, pour que la carte et le programme soient ceux de `apply_audio_flags`. Sans le
    contrôle du son étouffé (`qc.checks`), aucun."""
    if "muffled" not in _checks_of(thresholds):
        return []
    settings = cusum_settings(thresholds)
    rows = []
    for rid, dataset, site, mic, start, channels, qc in con.execute(
        "SELECT recording_id, dataset, site, mic_id, start_utc, channels, qc_flags "
        "FROM recordings"
    ):
        flags = parse_flags(qc)
        if "indices" not in flags:
            continue
        rows.append(
            (
                rid,
                dataset,
                site,
                mic,
                start,
                _track_hf(flags["indices"], thresholds),
                _missing_track(flags, channels),
                any(muffled_candidate(i, thresholds) for i in track_values(flags).values()),
            )
        )
    columns = [*SERIES_COLUMNS, "unread", "cand"]
    frame = pd.DataFrame(rows, columns=columns)
    frame["start_utc"] = pd.to_datetime(frame["start_utc"], utc=True, errors="coerce")
    frame = frame.dropna(subset=["start_utc"]).sort_values("start_utc", kind="stable")
    retained = muffled_cusum(frame, **settings)
    wanted = set(frame.loc[frame["unread"] & frame["recording_id"].isin(retained), "recording_id"])
    keys = [frame[c].fillna("?") for c in ("dataset", "site", "mic_id")]
    for _, mic in frame.groupby(keys, sort=False):
        seg = _segments(_programme_ranks(mic["start_utc"]), settings["max_missed"])
        same = np.diff(seg) == 0  # deux voisins au programme, sans trou
        cand = mic["cand"].to_numpy()
        near = np.zeros(len(mic), dtype=bool)
        near[1:] |= cand[:-1] & same
        near[:-1] |= cand[1:] & same
        wanted.update(mic["recording_id"][mic["unread"].to_numpy() & near])
    return sorted(wanted & set(known))


def _read_tracks(
    con: sqlite3.Connection,
    todo: list[Any],
    prepare: Any,
    workers: int,
    report: dict[str, int],
    protected: set[str],
    raw_root: Any,
    commit_every: int,
    progress_every: int,
    thresholds: dict[str, Any] | None = None,
) -> None:
    from pathlib import Path
    from time import perf_counter

    from kit.core.ahead import ahead

    start = perf_counter()
    keys = _exclude_of(thresholds)
    for n, (rec, flags) in enumerate(ahead(todo, prepare, 2 * workers, workers), start=1):
        if flags is None:
            if not Path(raw_root).exists():  # disque débranché : ne pas tout compter illisible
                con.commit()
                raise RuntimeError(f"{raw_root} n'est plus accessible ; relancer (reprenable)")
            report["errors"] += 1
            continue
        merged = merge_audio_flags(con, rec.recording_id, flags)
        report["checked"] += 1
        # `muffled_*` ne sont ici que des candidats : seule la carte CUSUM
        # (`apply_audio_flags`, n° 203) les confirme. Pas comptés parmi les écartés.
        report["excluded"] += (
            is_excluded(merged | {"muffled": False}, keys) and rec.recording_id not in protected
        )
        if n % commit_every == 0:
            con.commit()
        if n % progress_every == 0:
            rate = n / (perf_counter() - start)
            left_h = (len(todo) - n) / rate / 3600
            print(
                f"  {n}/{len(todo)} enregistrements, {rate:.1f} par seconde, "
                f"reste ≈ {left_h:.1f} h",
                flush=True,
            )
    con.commit()


# --- Son étouffé : carte CUSUM sur la série de chaque piste de chaque micro ------------------

# Colonnes d'une série pour `muffled_cusum` : `hf_ratio` vide = piste non mesurée (non lue,
# muette) à ce créneau.
SERIES_COLUMNS = ["recording_id", "dataset", "site", "mic_id", "start_utc", "hf_ratio"]
# Plancher de `hf_ratio` avant le logarithme : sous toutes les valeurs mesurées (la plus basse
# est vers 4e-4) ; borne l'apport d'un seul enregistrement à log10(référence / plancher).
HF_FLOOR = 1e-4


def cusum_settings(thresholds: dict[str, Any]) -> dict[str, float]:
    """Réglage de la carte du son étouffé, lu dans `qc` de la configuration : référence
    (`muffled_hf_ratio`), seuil (`muffled_cusum_h`) et créneaux manquants tolérés
    (`muffled_max_missed_slots`)."""
    return {
        "ref_ratio": float(thresholds["muffled_hf_ratio"]),
        "h": float(thresholds.get("muffled_cusum_h", 4.0)),
        "max_missed": int(thresholds.get("muffled_max_missed_slots", 1)),
    }


def _track_hf(indices: dict[str, float] | None, thresholds: dict[str, Any]) -> float:
    """`hf_ratio` d'une piste pour la carte ; NaN si elle n'est pas lue, si elle est muette
    (une piste muette n'est pas étouffée : elle sort de la série) ou si sa f_e est trop basse
    pour en juger (`hf_measurable`, S82)."""
    if indices is None or indices["rms_dbfs"] < thresholds["silent_dbfs"]:
        return np.nan
    if not hf_measurable(indices, thresholds):
        return np.nan
    return float(indices["hf_ratio"])


def _programme_ranks(t: pd.Series) -> np.ndarray:
    """Rang de chaque enregistrement d'un micro dans son programme : deux créneaux qui se
    suivent au programme ont des rangs consécutifs, **nuit comprise**. `t` : heures de début
    d'un seul micro. Le programme est lu dans les données : les minutes du jour (UTC) présentes
    au moins un jour sur deux, en grille régulière au pas médian (un créneau manqué reste un
    créneau) ; le jour du programme commence après le plus grand écart, la nuit (vrai aussi
    au-delà de minuit UTC). Hors grille : le créneau le plus proche. Un seul créneau (un
    fichier par jour) : un rang par jour (T7 de l'audit de portabilité ; avant, deux jours de
    suite faisaient 48 créneaux manqués). Sans programme lisible : un rang par pas de 30 min.
    """
    t = pd.to_datetime(pd.Series(t), utc=True)
    minutes = ((t - pd.Timestamp("2000-01-01", tz="UTC")).dt.total_seconds() / 60).to_numpy()
    seen = pd.DataFrame({"m": np.floor(minutes % 1440), "d": minutes // 1440}).drop_duplicates()
    share = seen.groupby("m").size() / seen["d"].nunique()
    slots = np.sort(share.index[share >= 0.5].to_numpy())
    if len(slots) == 1 and seen["d"].nunique() > 1:
        return np.round((minutes - slots[0]) / 1440).astype(np.int64)
    if len(slots) < 2:
        return np.round(minutes / 30).astype(np.int64)
    night = int(np.argmax(np.diff(np.append(slots, slots[0] + 1440))))
    start = slots[(night + 1) % len(slots)]
    offsets = np.sort((slots - start) % 1440)
    step = float(np.median(np.diff(offsets)))
    n = int(round(offsets[-1] / step)) + 1
    shifted = minutes - start
    day = np.floor(shifted / 1440)
    position = np.clip(np.round((shifted - day * 1440) / step), 0, n - 1)
    return (day * n + position).astype(np.int64)


def _segments(ranks: np.ndarray, max_missed: int) -> np.ndarray:
    """Numéro de tronçon de chaque enregistrement (rangs dans l'ordre du temps) : un nouveau
    tronçon commence après plus de `max_missed` créneaux manqués. La carte repart de zéro."""
    missed = np.diff(ranks) - 1
    return np.concatenate([[0], np.cumsum(missed > max_missed)]).astype(np.int64)


def _cusum(increments: np.ndarray, segments: np.ndarray) -> np.ndarray:
    """Statistique de Page (1954) : S = max(0, S précédent + apport), remise à zéro à chaque
    tronçon."""
    out = np.zeros(len(increments))
    s = 0.0
    for i, inc in enumerate(increments):
        if i and segments[i] != segments[i - 1]:
            s = 0.0
        s = max(0.0, s + inc)
        out[i] = s
    return out


def _alarmed(stat: np.ndarray, h: float, segments: np.ndarray) -> np.ndarray:
    """Points d'une excursion (S > 0 sans interruption, dans un tronçon) dont le maximum
    atteint `h` : l'excursion commence au début estimé de l'épisode (dernier zéro de S)."""
    positive = stat > 0
    follows = np.concatenate([[False], positive[:-1] & (np.diff(segments) == 0)])
    excursion = np.cumsum(positive & ~follows)
    peak = pd.Series(stat).groupby(excursion).transform("max").to_numpy()
    return positive & (peak >= h)


def _cusum_episodes(increments: np.ndarray, segments: np.ndarray, h: float) -> np.ndarray:
    """Points retenus : le cœur de l'épisode (dans une excursion qui alarme en lisant la série
    dans le sens du temps **et** à l'envers : du début estimé à la fin estimée) en entier ; la
    traîne (excursion d'un seul sens, la statistique n'est pas encore retombée) seulement sous
    la référence (apport positif)."""
    forward = _alarmed(_cusum(increments, segments), h, segments)
    backward = _alarmed(_cusum(increments[::-1], segments[::-1]), h, segments[::-1])[::-1]
    return (forward & backward) | ((forward | backward) & (increments > 0))


def muffled_cusum(
    series: pd.DataFrame,
    ref_ratio: float = 0.05,
    h: float = 4.0,
    max_missed: int = 1,
) -> set[str]:
    """Pistes retenues étouffées : carte CUSUM de Page (1954) sur la série de `hf_ratio` d'une
    piste, micro par micro (jeu, site, micro), dans l'ordre du programme.

    Apport de chaque enregistrement : log10(`ref_ratio`) − log10(`hf_ratio`), en décades ;
    positif sous la référence. La référence est le milieu, en log, entre une piste saine
    (médiane 0,75) et une piste dans un sac (médiane 0,0035) : 0,05, la valeur de référence
    de Page pour ce saut. Une alarme quand la somme atteint `h` : à h = 4, un sac typique
    (+1,16 par enregistrement) est retenu au 4e enregistrement, un enregistrement seul jamais
    (apport au plus log10(0,05 / 1e-4) = 2,7). La série suit le programme
    (`_programme_ranks`) : la nuit ne la coupe pas ; plus de `max_missed` créneaux sans mesure
    la coupent. Épisodes retenus : `_cusum_episodes`. Réglage calibré le 19/11/2026
    (`data/reports/son_etouffe/cusum.md`).

    `series` : `SERIES_COLUMNS` ; toutes les lignes du micro servent à lire son programme,
    seules celles qui ont un `hf_ratio` entrent dans la carte.

    Enregistrements sans heure de début (`start_utc` vide : AudioMoth renommés, clips) : sans
    programme à lire, ils forment, micro par micro, une série à part, d'un seul tenant, dans
    l'ordre naturel de leur chemin (colonne facultative `path` de `series` ; à défaut, de leur
    identifiant, qui est un hachage : ordre arbitraire) ; sans elle, un micro dans un sac aux
    noms sans heure n'était jamais retenu.
    """
    t = pd.to_datetime(series["start_utc"], utc=True, errors="coerce")
    dated = series.assign(t=t).dropna(subset=["t"]).sort_values("t", kind="stable")
    keys = [dated[c].fillna("?") for c in ("dataset", "site", "mic_id")]
    ref = np.log10(ref_ratio)
    kept: set[str] = set()
    for _, mic in dated.groupby(keys, sort=False):
        hf = mic["hf_ratio"].to_numpy(dtype=float)
        measured = ~np.isnan(hf)
        if not measured.any():
            continue
        segments = _segments(_programme_ranks(mic["t"])[measured], max_missed)
        increments = ref - np.log10(np.maximum(hf[measured], HF_FLOOR))
        retained = _cusum_episodes(increments, segments, h)
        kept.update(mic["recording_id"].to_numpy()[measured][retained])
    undated = series[t.isna().to_numpy()]
    if len(undated):
        names = undated["path"] if "path" in undated else undated["recording_id"]
        names = names.where(names.notna(), undated["recording_id"]).astype(str)
        order = sorted(range(len(undated)), key=lambda i: (_natural(names.iloc[i]), names.iloc[i]))
        undated = undated.iloc[order]
        keys = [undated[c].fillna("?") for c in ("dataset", "site", "mic_id")]
        for _, mic in undated.groupby(keys, sort=False):
            hf = mic["hf_ratio"].to_numpy(dtype=float)
            measured = ~np.isnan(hf)
            if not measured.any():
                continue
            segments = np.zeros(int(measured.sum()), dtype=int)  # un seul tenant
            increments = ref - np.log10(np.maximum(hf[measured], HF_FLOOR))
            retained = _cusum_episodes(increments, segments, h)
            kept.update(mic["recording_id"].to_numpy()[measured][retained])
    return kept


def _natural(text: Any) -> list[Any]:
    """Clé de tri naturel : « clip2 » avant « clip10 »."""
    return [(0, int(t)) if t.isdigit() else (1, t.lower()) for t in re.split(r"(\d+)", str(text))]


def apply_audio_flags(con: sqlite3.Connection, thresholds: dict[str, Any]) -> dict[str, int]:
    """Recalcule les drapeaux audio depuis les indices déjà rangés, aux seuils actuels.

    Sans relire l'audio : sert après un changement de réglage. Les enregistrements sans indices
    (contrôle audio jamais fait) ne changent pas. `muffled_0`, `muffled_1` (et `muffled_2`…
    des pistes au-delà) : piste retenue par la carte CUSUM de la série de son micro
    (`muffled_cusum`, réglage `cusum_settings`). `muffled` : toutes les pistes à la fois (un
    fichier mono n'a que la piste 0, qui compte pour les deux ; n° 203 ; restes du lot 5 de
    l'audit de portabilité : sur 4 pistes, les 0 et 1 étouffées n'écartent plus un
    enregistrement dont la 2 est saine), hors pistes muettes : deux micros dans un sac et deux
    entrées vides, l'enregistrement est écarté. Un fichier dont une piste n'a pas été lue et
    dont la piste 0 est candidate, retenue ou muette garde son `muffled` d'avant (relancer
    `kit … qc` pour la lire).

    Contrôles au choix (`qc.checks`, lu dans `thresholds`) : sans `silent`, la clé `silent`
    est retirée ; sans `muffled`, ni carte ni `muffled`, ni `muffled_<k>` (retirés s'ils
    étaient rangés), donc pas de repli de piste. Les indices restent.
    """
    checks = _checks_of(thresholds)
    audio_keys = (*AUDIO_FLAGS, "muffled_0", "muffled_1")
    off = tuple(k for k in _off_flags(checks) if k in audio_keys)
    rows = con.execute(
        "SELECT recording_id, dataset, site, mic_id, start_utc, channels, qc_flags, path, "
        "sample_rate FROM recordings"
    ).fetchall()
    audio_by_id, items = {}, []
    tracks_of: dict[str, tuple[int, ...]] = {}
    mute_of: dict[str, set[int]] = {}
    for rid, dataset, site, mic, start, channels, qc, path, rate in rows:
        flags = parse_flags(qc)
        if "indices" not in flags:
            continue
        # S82 : f_e de la base pour les indices rangés avant qu'ils ne la portent
        known = {} if not rate else {"sr": float(rate)}
        ind_0 = known | flags["indices"]
        ind_1 = None if flags.get("indices_1") is None else known | flags["indices_1"]
        others = {k: known | i for k, i in other_indices(flags).items()}
        audio = qc_flags(ind_0, thresholds, ind_1, others)
        each = {0: ind_0, 1: ind_1, **others}
        hf = {k: _track_hf(i, thresholds) for k, i in each.items()}
        mute = {k for k, i in each.items() if i and i["rms_dbfs"] < thresholds["silent_dbfs"]}
        if channels == 1 and "muffled" in checks:  # une seule piste : la 1 est la 0
            audio["muffled_1"] = audio["muffled_0"]
            hf[1] = hf[0]
            mute = {0, 1} if 0 in mute else set()
        audio_by_id[rid] = audio
        tracks_of[rid], mute_of[rid] = (0, 1, *others), mute
        items.append(
            {"recording_id": rid, "dataset": dataset, "site": site, "mic_id": mic,
             "start_utc": start, "path": path, **{f"hf_{k}": v for k, v in hf.items()}}
        )  # fmt: skip
    # `path` : ordre de la série des enregistrements sans heure (`muffled_cusum`).
    columns = [*SERIES_COLUMNS[:-1], "path", "hf_0", "hf_1"]
    frame = pd.DataFrame(items) if items else pd.DataFrame(columns=columns)
    settings = cusum_settings(thresholds)
    kept: dict[int, set[str]] = defaultdict(set)
    if "muffled" in checks:
        for track in sorted({0, 1}.union(*tracks_of.values())):
            series = frame.rename(columns={f"hf_{track}": "hf_ratio"})
            kept[track] = muffled_cusum(series, **settings)
    updates, counts = [], Counter()
    for rid, channels, qc in ((r[0], r[5], r[6]) for r in rows):
        if rid not in audio_by_id:
            continue
        flags = parse_flags(qc)
        audio = audio_by_id[rid]
        new: dict[str, Any] = {}
        if "silent" in checks:
            new["silent"] = audio["silent"]
        unread = False
        if "muffled" in checks:
            # piste à lire : sans elle, on ne sait pas si toutes les pistes sont étouffées
            unread = _missing_track(flags, channels) and (
                audio["muffled_0"] or rid in kept[0] or 0 in mute_of[rid]
            )
            for k in tracks_of[rid]:
                new[f"muffled_{k}"] = rid in kept[k] if f"muffled_{k}" in audio else False
            heard = [k for k in tracks_of[rid] if k not in mute_of[rid]]
            every = bool(heard) and all(new[f"muffled_{k}"] for k in heard)
            new["muffled"] = bool(flags.get("muffled")) if unread else every
        merged = flags | new
        if unread and "muffled_1" not in audio:
            # piste 1 inconnue : pas de `muffled_1`, même rangé avant (False périmé)
            new.pop("muffled_1")
            merged.pop("muffled_1")
        removed = [k for k in merged if k in off or ("muffled" not in checks and is_track_flag(k))]
        for k in removed:
            merged.pop(k)
        counts.update(k for k in AUDIO_FLAGS if new.get(k))
        counts.update(k for k in ("muffled_0", "muffled_1") if new.get(k))
        if removed or any(flags.get(k) != merged.get(k) for k in {*flags, *merged}):
            updates.append((json.dumps(merged), rid))
    _write_flags(con, updates)
    _say_invalid({r[7]: audio_by_id[r[0]] for r in rows if r[0] in audio_by_id})
    return {k: counts[k] for k in audio_keys}


def _say_invalid(audio: Mapping[str, Mapping[str, Any]]) -> None:
    """Affiche les enregistrements ({chemin : drapeaux audio}) qui ont des échantillons
    impossibles, les plus abîmés d'abord ; rien s'il n'y en a pas."""
    worst = {}
    for path, flags in audio.items():
        tracks = (flags["indices"], *track_values(flags).values())
        share = max(i.get("invalid_fraction", 0.0) for i in tracks)
        if share:
            worst[path] = share
    if not worst:
        return
    over = sum(share > INVALID_MAX for share in worst.values())
    first = sorted(worst, key=lambda p: (-worst[p], str(p)))[:5]
    print(
        f"Attention : {len(worst)} enregistrement(s) ont des échantillons qui ne sont pas des "
        f"nombres (fichier abîmé ou mal exporté), lus comme des zéros ; {over} au-delà de "
        f"{100 * INVALID_MAX:g} % sur une piste, traitée alors comme muette (mais encore dans la "
        "moyenne si audio.channel vaut « mean ») : "
        + " ; ".join(f"{p} ({100 * worst[p]:.2g} %)" for p in first),
        flush=True,
    )


# Part d'un micro retenue étouffée au-delà de laquelle `kit … qc` avertit (S82) : un micro
# presque tout entier « dans un sac » est plus souvent un réglage à revoir (coupure
# `qc.muffled_hf_hz` au-dessus de la bande utile, cible grave) qu'un vrai sac.
MUFFLED_MIC_WARNING = 0.9


def muffled_mics(
    con: sqlite3.Connection, share: float = MUFFLED_MIC_WARNING, min_recordings: int = 5
) -> list[str]:
    """Micros (jeu, site, micro) dont plus de `share` des enregistrements mesurés portent
    `muffled`, sur au moins `min_recordings` : une ligne de texte par micro, pour l'avertir
    (S82 de l'audit de portabilité)."""
    counts: dict[tuple, list[int]] = defaultdict(lambda: [0, 0])
    for dataset, site, mic, qc in con.execute(
        "SELECT dataset, site, mic_id, qc_flags FROM recordings"
    ):
        flags = parse_flags(qc)
        if "indices" not in flags:
            continue
        c = counts[(dataset, site, mic)]
        c[0] += 1
        c[1] += bool(flags.get("muffled"))
    return [
        f"{d}/{s}/{m} : {k} sur {n}"
        for (d, s, m), (n, k) in sorted(counts.items(), key=lambda x: tuple(map(str, x[0])))
        if n >= min_recordings and k > share * n
    ]


def excluded_counts(con: sqlite3.Connection, keys: tuple[str, ...]) -> dict[str, int]:
    """Enregistrements écartés par chaque drapeau de `keys` (`is_excluded`, sans les
    enregistrements où une cible a été entendue, toujours gardés), drapeau par drapeau : ce que
    `select_recordings` retire avant l'encodage, dit par `kit … embed` (S82)."""
    protected = positive_recordings(con, heard_only=True)
    out: Counter = Counter()
    for rid, qc in con.execute("SELECT recording_id, qc_flags FROM recordings"):
        if rid in protected or not qc:
            continue
        flags = parse_flags(qc)
        if flags.get(KEEP_FLAG):
            continue
        out.update(k for k in keys if flag_raised(flags, k))
    return {k: out[k] for k in keys if out[k]}


# --- Drapeaux posés à l'écoute --------------------------------------------------------------

# Dernier label d'une fenêtre écoutée → drapeau de son enregistrement. Une mention de pluie
# dans le commentaire (étiquette de condition « rain ») le pose aussi, même sur un positif ; un
# enregistrement dit inutilisable (« poubelle », « dans sac », « deux pistes muffled », « en
# train d'être posé »… : étiquette « discard ») porte `discard`, qui écarte pour tout détecteur
# (S21 : traduit en `muffled`, il restait dans le corpus d'un détecteur qui garde l'étouffé).
ANNOTATION_FLAGS = {"artefact_muffled": "muffled", "artefact_in_bag": "muffled", "rain": "rain"}
CONDITION_FLAGS = {"rain": "rain", "discard": DISCARD_FLAG}


def _condition_tags(conditions: str | None) -> list[str]:
    """Étiquettes de condition d'un label ou d'un extrait : celles rangées à l'envoi, et celles
    que le commentaire dit aujourd'hui (`labels.comment_fields`, relu à chaque fois : une
    étiquette ajoutée après l'envoi, comme « discard », vaut pour les anciens commentaires)."""
    from kit.inputs.labels import comment_fields

    if not conditions:
        return []
    stored = json.loads(conditions)
    return [*stored.get("tags", []), *comment_fields(stored.get("comment")).get("tags", [])]


def _current_spans(con: sqlite3.Connection) -> list[tuple[str, list[str], str | None]]:
    """(enregistrement, classes entendues avec le label hors intervalles, conditions) de chaque
    extrait encore valable : un extrait réécouté plus tard, entièrement couvert par le nouvel
    extrait, est remplacé (comme `dataset.current_intervals`, plus tard par date d'écoute puis
    `span_id` : `dataset.version_rank`, S93)."""
    import pandas as pd

    from kit.inputs.dataset import version_rank

    rows = con.execute(
        "SELECT span_id, recording_id, start_s, end_s, other_label, classes, conditions, "
        "created_at FROM spans ORDER BY span_id"
    ).fetchall()
    rank = version_rank(
        pd.DataFrame([(r[0], r[7]) for r in rows], columns=["span_id", "created_at"])
    )
    by_recording: dict[str, list[tuple]] = defaultdict(list)
    for row in rows:
        by_recording[row[1]].append(tuple(row))
    out = []
    for span_id, rid, start, end, other, classes, conditions, _ in (tuple(r) for r in rows):
        if any(
            rank[later[0]] > rank[span_id]
            and later[2] <= start + 1e-6
            and later[3] >= end - 1e-6
            for later in by_recording[rid]
        ):
            continue
        heard = [other, *(json.loads(classes) if classes else [])]
        out.append((rid, heard, conditions))
    return out


def annotation_flags(
    con: sqlite3.Connection, recording_ids: Iterable[str] | None = None
) -> dict[str, list[str]]:
    """{enregistrement annoté : drapeaux posés à l'écoute} (liste vide : rien de signalé).
    Lit les derniers labels de fenêtres et les extraits encore valables (classes cochées,
    label hors intervalles, étiquettes du commentaire, n° 182)."""
    wanted = None if recording_ids is None else set(recording_ids)
    found: dict[str, set[str]] = defaultdict(set)
    rows = con.execute(
        """SELECT w.recording_id, l.label, l.conditions
           FROM labels l JOIN windows w USING (window_id)
           WHERE l.label_id IN (SELECT MAX(label_id) FROM labels GROUP BY window_id)"""
    ).fetchall()
    heard = [(rid, [label], conditions) for rid, label, conditions in rows]
    for rid, labels, conditions in heard + _current_spans(con):
        if wanted is not None and rid not in wanted:
            continue
        flags = found[rid]  # annoté, même sans drapeau
        flags.update(ANNOTATION_FLAGS[label] for label in labels if label in ANNOTATION_FLAGS)
        tags = _condition_tags(conditions)
        flags.update(CONDITION_FLAGS[t] for t in tags if t in CONDITION_FLAGS)
    return {rid: sorted(flags) for rid, flags in found.items()}


def apply_annotation_flags(
    con: sqlite3.Connection, recording_ids: Iterable[str] | None = None
) -> dict[str, int]:
    """Réécrit la clé `annotated` d'après les derniers labels et les extraits écoutés (tous
    les enregistrements, ou ceux donnés). Un label corrigé, ou un extrait réécouté, retire le
    drapeau qu'il avait posé. Renvoie le nombre
    d'enregistrements annotés et, par drapeau, le nombre d'enregistrements signalés.

    Pose aussi `keep` sur tout enregistrement où une cible a été entendue
    (`positive_recordings`, positifs écoutés ici : pas ceux d'une table externe, S78) : un
    positif n'est plus jamais écarté, quels que soient ses drapeaux (demande de Léonard du
    11/12/2026 ; avant, seul l'encodage les gardait). Appelée après chaque extrait envoyé du
    poste (`service.save_span`), chaque import et chaque étiquetage en bloc. `keep` n'est
    jamais retiré, même si le positif est corrigé ensuite : l'enregistrement a été écouté, et
    `keep` peut aussi avoir été posé à la main."""
    wanted = None if recording_ids is None else set(recording_ids)
    found = annotation_flags(con, wanted)
    positives = positive_recordings(con, heard_only=True)
    updates = []
    for rid, qc in con.execute("SELECT recording_id, qc_flags FROM recordings"):
        if wanted is not None and rid not in wanted:
            continue
        flags = parse_flags(qc)
        if rid in found:
            new = flags | {"annotated": found[rid]}
        else:
            new = {k: v for k, v in flags.items() if k != "annotated"}
        if rid in positives and not new.get(KEEP_FLAG):
            new = new | {KEEP_FLAG: True}
        if new != flags:
            updates.append((json.dumps(new), rid))
    _write_flags(con, updates)
    counts = Counter(flag for flags in found.values() for flag in flags)
    return {"annotated": len(found), **{k: counts[k] for k in ("muffled", DISCARD_FLAG, "rain")}}
