"""Relevé des encodeurs (§2) : débit, mémoire, dimension, jetons, projection sur la cible.

Mesuré sur du bruit synthétique à 48 kHz (f_e des Song Meter) : le rééchantillonnage vers la
f_e du modèle est compté, aucun enregistrement n'est lu ni encodé. Chaque encodeur tourne dans
son propre processus : le pic de mémoire est alors le sien, et un modèle qui échoue n'arrête
pas les autres.

Projection (§7) : une campagne d'une semaine ≈ 575 h d'audio ; la grille avance d'une
demi-fenêtre par défaut (`encoders.overlap`), donc une heure d'audio = 3 600 / pas fenêtres.

Corpus du détecteur (F68 de l'audit de portabilité, `corpus_profile`) : quand sa base existe,
la f_e la plus fréquente de ses enregistrements remplace les 48 kHz du bruit, son volume
d'audio les 575 h, et la part de cet audio dans ses heures de pic (`peak_hours_local`) le
÷ 3,6 d'A. blanci. Sans base : les constantes d'A. blanci, dites dans le rapport.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.embedding.grid import overlap_from_cfg

CAMPAIGN_HOURS = 575.0  # une semaine de pose (§7)
PEAK_HOURS_SHARE = 1 / 3.6  # heures de pic seules (7–9 h, 15–17 h) : ÷ 3,6 (§7)
RECORDER_SR = 48_000


def peak_memory_mb() -> float:
    """Pic de mémoire résidente du processus, en Mo (Windows, macOS, Linux)."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        class Counters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        kernel32 = ctypes.WinDLL("kernel32")
        # Types déclarés : sans eux, ctypes tronque le pseudo-handle en 32 bits.
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        kernel32.K32GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(Counters),
            wintypes.DWORD,
        ]
        kernel32.K32GetProcessMemoryInfo.restype = wintypes.BOOL
        counters = Counters()
        counters.cb = ctypes.sizeof(Counters)
        kernel32.K32GetProcessMemoryInfo(
            kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb
        )
        return counters.PeakWorkingSetSize / 2**20
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2**20 if sys.platform == "darwin" else peak / 2**10  # octets / Kio


def corpus_profile(con: Any, cfg: dict) -> dict[str, float]:
    """F_e la plus fréquente (`sample_rate`), heures d'audio (`hours`) et part de cet audio
    dans les heures de pic locales (`peak_share`, `peak_hours_local` ; seuls les
    enregistrements datés comptent ; NaN si aucun) de la base du détecteur, pour projeter le
    débit sur son corpus plutôt que sur la campagne d'A. blanci (F68). Vide si la base n'a
    aucun enregistrement."""
    from kit.core.heures import dataset_offsets, in_hours, local_hours, row_offsets

    rec = pd.read_sql_query(
        "SELECT dataset, start_utc, duration_s, sample_rate FROM recordings", con
    )
    if rec.empty:
        return {}
    rates = pd.to_numeric(rec["sample_rate"], errors="coerce").dropna()
    durations = pd.to_numeric(rec["duration_s"], errors="coerce").fillna(0.0)
    out = {"hours": float(durations.sum() / 3600)}
    if len(rates):
        out["sample_rate"] = float(rates.mode().max())
    dated = rec["start_utc"].fillna("").astype(str).str.len() > 0
    peak = cfg.get("peak_hours_local")
    if dated.any() and durations[dated].sum() > 0:
        if peak:
            offsets = row_offsets(
                rec.loc[dated, "dataset"],
                float(cfg["recorder"]["filename_utc_offset_h"]),
                dataset_offsets(cfg),
            )
            inside = in_hours(local_hours(rec.loc[dated, "start_utc"], offsets), peak)
            share = durations[dated][np.asarray(inside, dtype=bool)].sum() / durations[dated].sum()
        else:
            share = 1.0
        out["peak_share"] = float(share)
    else:
        out["peak_share"] = float("nan")
    return out


def measure_encoder(
    encoder: Any,
    n_windows: int = 64,
    hop_ratio: float = 0.5,
    seed: int = 0,
    load_s: float = float("nan"),
    sample_rate: float = RECORDER_SR,
    campaign_hours: float = CAMPAIGN_HOURS,
    peak_share: float = PEAK_HOURS_SHARE,
) -> dict[str, Any]:
    """Débit de `encoder.embed` sur `n_windows` fenêtres de bruit à `sample_rate` (48 kHz par
    défaut ; la f_e du corpus, `corpus_profile`), après un tour à vide (initialisations
    paresseuses, compilation) ; projeté sur `campaign_hours` d'audio, et sur leur part
    `peak_share` dans les heures de pic."""
    rate = int(round(sample_rate))
    rng = np.random.default_rng(seed)
    n = round(encoder.window_s * rate)
    batch = rng.normal(0, 0.05, (n_windows, n)).astype(np.float32)
    encoder.embed(batch[: min(2, n_windows)], rate)  # tour à vide
    start = time.perf_counter()
    out = encoder.embed(batch, rate)
    elapsed = time.perf_counter() - start

    windows_per_s = n_windows / elapsed
    hop_s = encoder.window_s * hop_ratio
    realtime = windows_per_s * hop_s  # secondes d'audio couvertes par seconde de calcul
    campaign_h = campaign_hours / realtime
    return {
        "encoder": encoder.name,
        "version": encoder.version,
        "sample_rate": int(encoder.sample_rate),
        "window_s": float(encoder.window_s),
        "dim": int(out.shape[1]),
        "has_tokens": bool(encoder.has_tokens),
        "load_s": float(load_s),
        "windows_per_s": float(windows_per_s),
        "realtime_factor": float(realtime),
        "min_per_audio_hour": float(60 / realtime),
        "input_rate": rate,
        "audio_h": float(campaign_hours),
        "campaign_h": float(campaign_h),
        "campaign_peak_hours_h": float(campaign_h * peak_share),
        "peak_memory_mb": float(peak_memory_mb()),
        "finite": bool(np.isfinite(out).all()),
    }


def measure_by_name(
    name: str, cfg: dict, n_windows: int = 64, profile: dict[str, float] | None = None
) -> dict[str, Any]:
    """Charge l'encodeur `name` (config) et le mesure, dans le processus courant ; `profile`
    (`corpus_profile`) : f_e, heures et part de pic du corpus, à défaut celles d'A. blanci."""
    from kit.embedding.encoders import get_encoder

    profile = profile or {}
    start = time.perf_counter()
    encoder = get_encoder(name, cfg)
    load_s = time.perf_counter() - start
    share = profile.get("peak_share", PEAK_HOURS_SHARE)
    return measure_encoder(
        encoder,
        n_windows=n_windows,
        hop_ratio=1.0 - overlap_from_cfg(cfg),
        load_s=load_s,
        sample_rate=profile.get("sample_rate", RECORDER_SR),
        campaign_hours=profile.get("hours", CAMPAIGN_HOURS),
        peak_share=share,
    )


def measure_in_subprocess(
    name: str,
    config: Path | None,
    n_windows: int = 64,
    timeout_s: float = 3600,
    profile: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Mesure dans un processus neuf ; en cas d'échec, une ligne avec l'erreur."""
    command = [sys.executable, "-m", "kit.evaluation.throughput", name]
    command += ["--n-windows", str(n_windows)]
    if config is not None:
        command += ["--config", str(config)]
    if profile:
        command += ["--profile", json.dumps(profile)]
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, timeout=timeout_s, encoding="utf-8"
        )
    except subprocess.TimeoutExpired:
        return {"encoder": name, "error": f"plus de {timeout_s:.0f} s"}
    for line in reversed(done.stdout.splitlines()):
        if line.startswith("{"):
            return json.loads(line)
    tail = (done.stderr or done.stdout).strip().splitlines()[-1:] or ["sortie vide"]
    return {"encoder": name, "error": tail[0][:300]}


REPORT_COLUMNS = [
    "encoder",
    "sample_rate",
    "window_s",
    "dim",
    "has_tokens",
    "windows_per_s",
    "realtime_factor",
    "min_per_audio_hour",
    "input_rate",
    "audio_h",
    "campaign_h",
    "campaign_peak_hours_h",
    "peak_memory_mb",
    "load_s",
    "error",
]


def write_throughput_report(
    rows: list[dict], reports_dir: Path, machine: str, profile: dict[str, float] | None = None
) -> dict[str, Path]:
    """`debit.csv` et `debit.md` ; `profile` (`corpus_profile`) : ce sur quoi la mesure est
    projetée, dit en tête du rapport (F68)."""
    from kit.evaluation.benchmark import to_markdown

    reports_dir = Path(reports_dir)
    reports_dir.mkdir(parents=True, exist_ok=True)
    paths = {"csv": reports_dir / "debit.csv", "markdown": reports_dir / "debit.md"}
    table = pd.DataFrame(rows).reindex(columns=REPORT_COLUMNS)
    if paths["csv"].exists():  # une mesure met à jour sa ligne, les autres encodeurs restent
        previous = pd.read_csv(paths["csv"]).reindex(columns=REPORT_COLUMNS)
        previous = previous[~previous["encoder"].isin(table["encoder"])]
        table = pd.concat([previous, table], ignore_index=True)
    for column in ("sample_rate", "dim", "input_rate"):
        table[column] = pd.to_numeric(table[column]).astype("Int64")
    table["has_tokens"] = table["has_tokens"].map(
        lambda v: v if pd.isna(v) else str(v).lower() in ("true", "1", "1.0")
    )
    table.to_csv(paths["csv"], index=False)
    shown = table.drop(columns=["error"] if table["error"].isna().all() else [])
    shown = shown.astype({"sample_rate": object, "dim": object, "input_rate": object})
    shown = shown.fillna({"error": ""})
    profile = profile or {}
    if profile.get("hours") is not None:
        share = profile.get("peak_share", float("nan"))
        peak = (
            f"part dans les heures de pic (peak_hours_local) : {share:.0%}"
            if share == share
            else "heures de pic : aucun enregistrement daté, pas de projection"
        )
        basis = (
            f"Bruit synthétique à {profile.get('sample_rate', RECORDER_SR):g} Hz (f_e la plus "
            f"fréquente du corpus), rééchantillonnage compris, CPU seul. Projection sur le corpus "
            f"du détecteur : {profile['hours']:.1f} h d'audio ; {peak}."
        )
    else:
        basis = (
            f"Bruit synthétique à {RECORDER_SR} Hz, rééchantillonnage compris, CPU seul. Sans "
            f"base du détecteur, projection sur la campagne d'A. blanci : {CAMPAIGN_HOURS:.0f} h "
            "d'audio (une semaine de pose) ; heures de pic seules : ÷ 3,6."
        )
    text = [
        "# Débit des encodeurs (§2, §7)",
        "",
        f"Machine : {machine}. {basis} Temps réel : secondes d'audio traitées par seconde de "
        "calcul, grille au pas d'une demi-fenêtre. Colonnes : input_rate, f_e du bruit "
        "mesuré ; audio_h, heures projetées ; campaign_h, heures de calcul pour elles.",
        "",
        to_markdown(shown, floatfmt="{:.1f}"),
    ]
    paths["markdown"].write_text("\n".join(text), encoding="utf-8")
    return paths


def machine_description() -> str:
    import os
    import platform

    return (
        f"{platform.processor() or platform.machine()}, {os.cpu_count()} fils, {platform.system()}"
    )


def main(argv: list[str] | None = None) -> None:
    """Point d'entrée du sous-processus : imprime une ligne JSON."""
    from kit.core.config import default_user_config, load_config

    parser = argparse.ArgumentParser()
    parser.add_argument("encoder")
    parser.add_argument("--config", type=Path, default=None)
    parser.add_argument("--n-windows", type=int, default=64)
    parser.add_argument("--profile", default=None, help="`corpus_profile` en JSON (F68).")
    args = parser.parse_args(argv)
    row = measure_by_name(
        args.encoder,
        load_config(args.config or default_user_config()),
        args.n_windows,
        json.loads(args.profile) if args.profile else None,
    )
    print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
