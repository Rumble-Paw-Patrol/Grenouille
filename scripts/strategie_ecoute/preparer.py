"""Range le vivier de l'étude : extraits des lots 1 et 2, leurs fenêtres et leurs embeddings.

    uv run --no-sync python scripts/strategie_ecoute/preparer.py  # 3 minutes

Lit la base (lecture seule, écoutes hors des lots 1 et 2 masquées) et l'extraction d'embeddings du
14/12 (`rapports/structure_acoustique/`), sans toucher aux stocks. Écrit dans
`rapports/autonomie-noel/strategie/` et `resultats/vivier.csv` (effectifs par campagne).
"""

from __future__ import annotations

import commun_strategie as C
import numpy as np
import pandas as pd

J = C.J


def main() -> None:
    from kit.annotation.plan import eligible_recordings
    from kit.core.db import encoder_params
    from kit.inputs.dataset import (
        EXCLUDED_LABELS,
        interval_labels,
        load_spans,
        recording_durations,
    )

    files = pd.concat([J.lire_file(f).assign(file=f) for f in J.FILES_TRAIN], ignore_index=True)
    cfg, con = J.ouvrir()
    # Vivier du tirage : ne lit que les dates des écoutes, jamais une étiquette.
    eligibles = eligible_recordings(con, cfg)
    C.masquer(con, files["recording_id"])
    rec = J.enregistrements(con, cfg)
    lus, iv = J.annotations(con)
    if set(lus["recording_id"]) - set(files["recording_id"]):
        raise SystemExit("une écoute hors des lots 1 et 2 est visible")
    ext = J.apparier("lot1", J.ecoutes(con))
    ext = pd.concat([ext, J.apparier("lot2", J.ecoutes(con))], ignore_index=True)
    ext = ext[["recording_id", "offset_s", "dur_s", "strate", "file"]].merge(
        rec[["recording_id", "point", "niveau", "campagne", "site", "dataset", "tranche",
             "duration_s"]],
        on="recording_id",
    )  # fmt: skip
    if set(ext["niveau"]) != {J.TRAIN}:
        raise SystemExit("un extrait du vivier vient d'un point d'écoute de test")
    ext["start_s"], ext["end_s"] = ext["offset_s"], ext["offset_s"] + ext["dur_s"]
    ext["y"] = J.verite_extraits(ext, lus, iv)
    ext["proba"] = C.proba_tirage(ext, eligibles, cfg)
    ext["poids"] = ext["duration_s"] / ext["dur_s"] / ext["proba"]

    tables = {}
    for nom, encodeur in C.ENCODEURS.items():
        dossier = J.structure().TRAVAIL / encodeur
        meta = pd.read_parquet(dossier / "annotees.parquet").reset_index(names="ligne")
        window_s = float(encoder_params(con, encodeur)["window_s"])
        g = meta.merge(
            ext.reset_index(names="extrait")[["extrait", "recording_id", "start_s", "end_s"]],
            on="recording_id",
        )
        dedans = (g["offset_s"] >= g["start_s"] - 0.05) & (
            g["offset_s"] + window_s <= g["end_s"] + 0.05
        )
        g = g[dedans].assign(dur_s=window_s).reset_index(drop=True)
        spans, intervals = load_spans(con)
        lab = interval_labels(spans, intervals, g, durations=recording_durations(con))
        lab["yf"] = np.where(lab["label"].isin(EXCLUDED_LABELS), -1, lab["y"]).astype(int)
        g = g.merge(lab[["window_id", "yf"]], on="window_id", how="left")
        g["yf"] = g["yf"].fillna(-1).astype(int)
        X = np.load(dossier / "X16_annotees.npy", mmap_mode="r")[g["ligne"].to_numpy()]
        tables[nom] = (g[["extrait", "offset_s", "yf"]].rename(columns={"yf": "y"}), X)
    # Les deux encodeurs jugent les mêmes extraits.
    communs = sorted(set.intersection(*(set(t["extrait"]) for t, _ in tables.values())))
    print(f"{len(ext)} extraits, {len(communs)} avec des fenêtres pour les deux encodeurs")
    rang = {e: i for i, e in enumerate(communs)}
    ext = ext.loc[communs].reset_index(drop=True)
    C.SORTIES.mkdir(parents=True, exist_ok=True)
    ext.to_parquet(C.SORTIES / "vivier.parquet", index=False)
    for nom, (t, X) in tables.items():
        garde = t["extrait"].isin(rang).to_numpy()
        t = t[garde].assign(extrait=lambda d: d["extrait"].map(rang)).reset_index(drop=True)
        t.to_parquet(C.SORTIES / f"fenetres_{nom}.parquet", index=False)
        X = np.asarray(X[garde], dtype=np.float32)
        np.save(C.SORTIES / f"X_{nom}.npy", X)
        print(nom, X.shape, t["y"].value_counts().to_dict())

    def compter(t: pd.DataFrame) -> pd.Series:
        connu = t[(t["y"] >= 0) & t["poids"].notna()]
        return pd.Series({
            "extraits": len(t), "positifs": int((t["y"] == 1).sum()),
            "douteux": int((t["y"] == -1).sum()), "points": t["point"].nunique(),
            "points_positifs": t.loc[t["y"] == 1, "point"].nunique(),
            "presence": (connu["y"] == 1).mean(),
            "presence_ponderee": np.average(connu["y"] == 1, weights=connu["poids"]),
            "sans_poids": int(t["poids"].isna().sum()),
        })  # fmt: skip

    par = pd.DataFrame({k: compter(t) for k, t in ext.groupby("campagne")}).T
    for nom, t in (("2023", ext[ext["dataset"] == "2023"]), ("2026", ext[ext["dataset"] == "2026"]),
                   ("ensemble", ext)):  # fmt: skip
        par.loc[nom] = compter(t)
    par = par.reset_index(names="campagne")
    C.ecrire(par, "vivier.csv")
    print(par.to_string())


if __name__ == "__main__":
    main()
