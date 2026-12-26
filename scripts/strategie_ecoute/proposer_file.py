"""Propose la prochaine file d'écoute d'entraînement : meilleurs scores avec un quota par point
d'écoute, et une part tirée par plan.

    uv run --no-sync python scripts/strategie_ecoute/proposer_file.py --n 120

`select --method active --quota-point 2` s'en approche depuis le 26/12/2026, mais peut prendre deux
enregistrements du même jour et ne met pas de côté Mataroni en mai 2026, Gabaret et Pai. Ici sont
écartés :

- les points d'écoute de test (garde du kit, `inputs/frozen.reserved_recordings`) ;
- Mataroni en mai 2026, gardé pour le contrôle après le choix du modèle ;
- Gabaret et Pai, sauf avec `--hors-plan` : ils pourraient rejoindre le test (option 2d de
  `documentation/jeux-entrainement-test-v2.md`) ;
- tout enregistrement déjà écouté.

Score : moyenne des trois têtes apprises sur les lots 1 et 2 seuls (`scripts/jeux_v2/noter.py`),
donc rien à recalculer. Part par scores : au plus `--quota` enregistrements par point d'écoute, un
seul par jour. Part par plan (un quart) : à parts égales entre site et tranche horaire, sans score ;
elle garde des négatifs ordinaires et montre ce que les scores ne voient pas.

Écrit dans `rapports/autonomie-noel/strategie/file_proposee/` (non versionné), jamais dans
`detecteurs/` : `candidats.csv`, sans score ni motif visible, et `tirage.csv`, à n'ouvrir qu'après.
"""

from __future__ import annotations

import argparse

import commun_strategie as C
import numpy as np
import pandas as pd
from strategies import PART_PLAN

from kit.annotation.selection import _stratified_sample

J = C.J
RESERVEES = ("Mataroni 2026-05",)
FENETRE_S = 3.0  # le poste ouvre l'enregistrement entier, cette durée ne sert que de repère


def par_scores(cadre: pd.DataFrame, n: int, quota: int) -> pd.DataFrame:
    """Les `n` meilleurs scores, `quota` au plus par point d'écoute et un seul par jour."""
    t = cadre.sort_values(["score", "recording_id"], ascending=[False, True])
    t = t.drop_duplicates(["point", "jour"])
    return t[t.groupby("point").cumcount() < quota].head(n)


def par_plan(cadre: pd.DataFrame, n: int, rng: np.random.Generator) -> pd.DataFrame:
    pool = cadre[["site", "tranche"]].set_axis(["mic_id", "hour"], axis=1)
    return cadre.loc[_stratified_sample(pool, n, rng).index]


def composer(cadre: pd.DataFrame, n: int, quota: int, graine: int) -> pd.DataFrame:
    """La file, mélangée, avec `part` (`scores` ou `plan`)."""
    rng = np.random.default_rng(graine)
    n_plan = round(n * PART_PLAN)
    haut = par_scores(cadre, n - n_plan, quota)
    bas = par_plan(cadre.drop(haut.index), n_plan, rng)
    out = pd.concat([haut.assign(part="scores"), bas.assign(part="plan")])
    return out.sample(frac=1.0, random_state=graine).reset_index(drop=True)


def main() -> None:
    import strates

    from kit.annotation.workbench import CANDIDATE_COLUMNS
    from kit.inputs.frozen import reserved_recordings

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--n", type=int, default=120)
    ap.add_argument("--quota", type=int, default=2)
    ap.add_argument("--graine", type=int, default=20270104)
    ap.add_argument("--hors-plan", action="store_true", help="avec Gabaret et Pai")
    args = ap.parse_args()
    cfg, con = J.ouvrir()
    ecoutes = {
        r[0]
        for r in con.execute(
            "SELECT recording_id FROM main.spans UNION "
            "SELECT w.recording_id FROM labels l JOIN windows w USING (window_id)"
        )
    }
    rec = J.enregistrements(con, cfg)
    debuts = pd.concat(
        pd.read_parquet(J.SORTIES / "scores" / f"{e}.parquet", columns=["recording_id", "offset_s"])
        for e in (C.ENCODEURS["birdnet"],)
    )
    rec = rec.merge(strates.lire_scores()[["recording_id", "score"]], on="recording_id")
    rec = rec.merge(debuts, on="recording_id")
    niveaux = (J.TRAIN, "hors plan") if args.hors_plan else (J.TRAIN,)
    test = reserved_recordings(cfg)
    libre = ~rec["recording_id"].isin(ecoutes) & rec["score"].notna()
    # Ce que la file actuelle du kit irait chercher : les meilleurs scores, garde absente.
    haut = rec[libre].nlargest(40, "score")
    print(
        f"sans la garde, {haut['recording_id'].isin(test).sum()} des 40 meilleurs scores viennent "
        f"d'un point d'écoute de test, {haut['campagne'].isin(RESERVEES).sum()} de Mataroni en mai"
    )
    cadre = rec[
        libre
        & rec["niveau"].isin(niveaux)
        & ~rec["campagne"].isin(RESERVEES)
        & ~rec["recording_id"].isin(test)
        & rec["tranche"].notna()
    ].reset_index(drop=True)
    file = composer(cadre, args.n, args.quota, args.graine)
    sortie = C.SORTIES / "file_proposee"
    sortie.mkdir(parents=True, exist_ok=True)
    marques = ",".join("?" * len(file))
    infos = pd.read_sql_query(
        f"SELECT recording_id, path FROM recordings WHERE recording_id IN ({marques})",
        con,
        params=list(file["recording_id"]),
    )
    f = file.drop(columns=[c for c in ("path",) if c in file]).merge(infos, on="recording_id")
    # Le début de la meilleure fenêtre dirait où est le chant attendu : la file commence à 0.
    vue = f.assign(offset_s=0.0, dur_s=FENETRE_S, score=np.nan, reason="lot3", source="active")
    vue[CANDIDATE_COLUMNS].to_csv(sortie / "candidats.csv", index=False, lineterminator="\n")
    cols = ["recording_id", "campagne", "point", "tranche", "part", "score", "offset_s"]
    f[cols].to_csv(sortie / "tirage.csv", index=False, lineterminator="\n")
    (sortie / "LISEZMOI.md").write_text(
        "# File proposée « lot3 »\n\n"
        f"{len(f)} enregistrements d'entraînement, {f['point'].nunique()} points d'écoute : trois "
        f"quarts par scores ({args.quota} au plus par point d'écoute), un quart par plan. Graine "
        f"{args.graine}. Tirage : `scripts/strategie_ecoute/proposer_file.py`. Ne pas ouvrir "
        "`tirage.csv` avant la fin de l'écoute. Ensuite, `scripts/strategie_ecoute/bilan_file.py` "
        "dit si le score a aidé. Jamais pour le jeu de test : ces écoutes sont choisies par un "
        "score.\n",
        encoding="utf-8",
    )
    bilan = f.groupby(["campagne", "part"]).agg(
        enregistrements=("recording_id", "size"), points=("point", "nunique")
    )
    print(bilan.to_string())
    print(f"{len(cadre)} enregistrements possibles, {len(f)} proposés : {sortie}")


if __name__ == "__main__":
    main()
