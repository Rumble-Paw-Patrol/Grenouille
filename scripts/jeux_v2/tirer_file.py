"""Tire la file d'écoute proposée pour compléter test_v1 (option recommandée du document).

    uv run --no-sync python scripts/jeux_v2/tirer_file.py

Lecture seule sur la base ; écrit dans `rapports/autonomie-noel/jeux/file_proposee/` (rien dans
`detecteurs/`) :

- `test_v2_pilote/` : 20 enregistrements, à écouter d'abord ;
- `test_v2/` : la suite du même tirage ;
  (chacun : `candidats.csv`, lu par le poste d'annotation, et `LISEZMOI.md`) ;
- `tirage.csv` : strate, score et probabilité de tirage de chaque enregistrement. À ne pas ouvrir
  avant d'avoir fini d'écouter : savoir qu'un score est haut influence l'oreille ;
- `cadre.parquet` : tous les enregistrements qui pouvaient être tirés, avec leur strate et leur
  probabilité, pour vérifier ou refaire le calcul.

**Qui peut être tiré.** Les enregistrements des points d'écoute de test de 2026 (niveaux 1 et 2),
gardés par le contrôle qualité, dans les tranches horaires du plan, jamais écoutés. Mataroni de mai
2026 est laissé de côté : le plan validé le 17/12 le garde pour un contrôle après le gel.

**Comment.** Dans chaque groupe (niveau 1, RNRT), trois strates de score (`strates.py`). Strate
haute : le même nombre d'enregistrements par point d'écoute, sinon un seul point en prendrait
presque tout. Strates moyenne et basse : au hasard dans le groupe. Chaque enregistrement a donc une
probabilité de tirage connue, jamais nulle : c'est elle qui rend la mesure juste.

**Agrandir.** Dans chaque cellule, les enregistrements ont un ordre au hasard fixé par la graine, et
le tirage prend les premiers. `--facteur 2` donne donc le même tirage, plus d'autres
enregistrements : rien de déjà écouté n'est perdu, seules les probabilités changent.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

import commun_jeux as J
import estimateur as E
import numpy as np
import pandas as pd
import strates as T

GRAINE = 20270104
EXTRAIT_S = 30.0
MIN_PAR_ENREGISTREMENT = 4 * 23 / 60  # 23 s par extrait de 30 s : rythme de test_v1
# (groupe, strate) → enregistrements : par point d'écoute pour « haut », en tout sinon.
# Répartition choisie avec `allocations.py` : à écoutes égales, elle a une des plus petites erreurs
# et ses positifs viennent de plus de points d'écoute qu'un tirage au hasard dans la strate haute.
PLAN = {
    ("niveau1", "haut"): 3,
    ("niveau1", "moyen"): 45,
    ("niveau1", "bas"): 20,
    ("niveau2", "haut"): 1,
    ("niveau2", "moyen"): 15,
    ("niveau2", "bas"): 10,
}
PILOTE = {
    ("niveau1", "haut"): 9,
    ("niveau2", "haut"): 3,
    ("niveau1", "moyen"): 4,
    ("niveau2", "moyen"): 1,
    ("niveau1", "bas"): 2,
    ("niveau2", "bas"): 1,
}
RESERVEES = ("Mataroni 2026-05",)


def probabilites_test_v1(con, cfg, rec: pd.DataFrame) -> pd.Series:
    """Probabilité que test_v1 avait de prendre chaque enregistrement (index `recording_id`),
    recalculée avec la règle de `kit.annotation.plan.evaluation_set` : dans une strate, n couples
    point × jour au hasard, puis un enregistrement dans chacun. Pour un enregistrement tiré, la
    valeur écrite dans la file fait foi. Contrôle du 24/12/2026 sur les enregistrements tirés : la
    valeur recalculée est la même pour tous à RNRT, et pour au moins trois sur quatre au niveau 1
    (le contrôle qualité a bougé depuis le tirage)."""
    from kit.annotation.plan import eligible_recordings

    file = J.lire_file("test_v1").drop_duplicates("recording_id")
    r = eligible_recordings(con, cfg)
    r = r[r["recording_id"].isin(rec["recording_id"])].drop(columns="point")
    r = r.merge(rec[["recording_id", "point", "niveau", "campagne"]], on="recording_id")
    r = r[r["niveau"].isin(J.NIVEAUX_TEST) & ~r["campagne"].isin(RESERVEES)].copy()
    periode = np.where(r["period"].notna(), r["period"].astype(str) + "/", "")
    r["strate"] = r["niveau"] + "/" + r["site"] + "/" + periode + r["tranche"]
    r["psu"] = r["point"] + "|" + r["day"]
    n = r["strate"].map(file["strate"].value_counts()).fillna(0)
    jours = r.groupby("strate")["psu"].transform("nunique")
    taille = r.groupby(["strate", "psu"])["recording_id"].transform("size")
    pi = pd.Series((n / jours / taille).clip(upper=1).to_numpy(), index=r["recording_id"])
    return file.set_index("recording_id")["prob_tirage"].combine_first(pi)


def cadre(con, cfg, rec: pd.DataFrame, niveaux=("niveau1", "niveau2")) -> pd.DataFrame:
    """Les enregistrements des points de test concernés : `groupe`, `score`, `strate`, `pi1`
    (test_v1), `deja` (déjà dans test_v1). Écartés : campagne réservée, tranche horaire hors plan,
    écoutes faites en dehors de test_v1 (elles ont été choisies, pas tirées au sort)."""
    r = rec[rec["niveau"].isin(niveaux) & ~rec["campagne"].isin(RESERVEES)].copy()
    pi1 = probabilites_test_v1(con, cfg, rec)
    r["pi1"] = r["recording_id"].map(pi1)
    test = set(J.verite_test(con, rec)["recording_id"])
    r["deja"] = r["recording_id"].isin(test)
    autres = set(J.ecoutes(con)["recording_id"]) - test
    r = r[r["pi1"].notna() & ~r["recording_id"].isin(autres)]
    r = r.merge(T.lire_scores(), on="recording_id").rename(columns={"niveau": "groupe"})
    if r["score"].isna().any():
        raise SystemExit("un enregistrement n'est pas noté par les trois encodeurs")
    r["strate"] = T.ranger(r["score"].to_numpy(), r["groupe"].to_numpy())
    return r.sort_values("recording_id").reset_index(drop=True)


def tirer(
    c: pd.DataFrame, plan: dict = PLAN, facteur: float = 1.0, graine=GRAINE, par_point=("haut",)
) -> pd.DataFrame:
    """Ajoute `cellule`, `pi2` (probabilité d'être tiré, sachant qu'il n'est pas dans test_v1),
    `tire`, `pi` (probabilité d'être dans test_v1 ou dans le complément). `par_point` : les strates
    où le plan donne un nombre d'enregistrements par point d'écoute."""
    haut = c["strate"].isin(par_point).to_numpy()
    cellule = c["groupe"] + "/" + c["strate"] + np.where(haut, "/" + c["point"], "")
    libre = ~c["deja"].to_numpy()
    rng = np.random.default_rng(graine)
    alea = np.where(libre, rng.random(len(c)), np.inf)
    d = pd.DataFrame({"cellule": cellule, "alea": alea, "libre": libre})
    rang = d.groupby("cellule")["alea"].rank(method="first").to_numpy()
    n_libres = d.groupby("cellule")["libre"].transform("sum").to_numpy()
    voulu = np.array(
        [
            math.ceil(plan.get(k, 0) * facteur - 1e-9)
            for k in zip(c["groupe"], c["strate"], strict=True)
        ]
    )
    pi2 = np.minimum(1.0, voulu / np.maximum(n_libres, 1))
    return c.assign(
        cellule=cellule,
        pi2=pi2,
        tire=libre & (rang <= voulu),
        pi=E.probabilite_union(c["pi1"].to_numpy(), pi2),
    )


def choisir_pilote(tires: pd.DataFrame, quotas: dict = PILOTE, graine=GRAINE) -> np.ndarray:
    """Au hasard dans le tirage, par groupe et strate : vrai pour les enregistrements du pilote."""
    rng = np.random.default_rng([graine, 1])
    alea = pd.Series(rng.random(len(tires)), index=tires.index)
    rang = alea.groupby([tires["groupe"], tires["strate"]]).rank(method="first")
    quota = [quotas.get(k, 0) for k in zip(tires["groupe"], tires["strate"], strict=True)]
    return (rang <= np.array(quota)).to_numpy()


def en_file(tires: pd.DataFrame, infos: pd.DataFrame, motif: str, graine: int) -> pd.DataFrame:
    """File du poste : extraits de 30 s à la suite, enregistrements mélangés, ni score, ni strate,
    ni probabilité (colonnes de `kit.annotation.workbench.CANDIDATE_COLUMNS`)."""
    from kit.annotation.plan import split_extracts
    from kit.annotation.workbench import CANDIDATE_COLUMNS

    f = tires[["recording_id"]].merge(infos, on="recording_id")
    f = f.sample(frac=1.0, random_state=graine % 2**32)
    f = f.assign(
        offset_s=0.0,
        dur_s=f["duration_s"].astype(float).round(2),
        score=np.nan,
        reason=motif,
        source="plan",
    )
    return split_extracts(f[CANDIDATE_COLUMNS], EXTRAIT_S)


def lisezmoi(nom: str, f: pd.DataFrame, lignes: list[str]) -> str:
    n = f["recording_id"].nunique()
    return "\n".join(
        [
            f"# File proposée « {nom} »",
            "",
            f"{n} enregistrements de 2 minutes, {len(f)} extraits de 30 s, environ "
            f"{n * MIN_PAR_ENREGISTREMENT / 60:.1f} h d'écoute au rythme de test_v1 (23 s par "
            "extrait en moyenne, pauses de plus de 5 minutes non comptées).",
            "",
            *lignes,
            "",
        ]
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--facteur", type=float, default=1.0, help="2 : deux fois plus d'écoutes")
    ap.add_argument("--sortie", type=Path, default=J.SORTIES / "file_proposee")
    args = ap.parse_args()
    if J.ANNOTATIONS.resolve() in [args.sortie.resolve(), *args.sortie.resolve().parents]:
        raise SystemExit("la file proposée ne s'écrit pas dans detecteurs/")
    if args.facteur < 1:
        raise SystemExit("--facteur : 1 ou plus")
    cfg, con = J.ouvrir()
    rec = J.enregistrements(con, cfg)
    c = tirer(cadre(con, cfg, rec), facteur=args.facteur)
    b, _ = T.lire_calibration()
    c["chance"] = T.chance(c["score"].to_numpy(), b)
    tires = c[c["tire"]].reset_index(drop=True)
    # Le pilote se choisit dans le tirage de base : il ne change pas quand on agrandit.
    base = c[tirer(c)["tire"]].reset_index(drop=True)
    pilote = set(base.loc[choisir_pilote(base), "recording_id"])
    tires["pilote"] = tires["recording_id"].isin(pilote)
    if not set(tires["groupe"]) <= {"niveau1", "niveau2"}:
        raise SystemExit("un enregistrement tiré n'est pas d'un point de test")

    marques = ",".join("?" * len(tires))
    infos = pd.read_sql_query(
        "SELECT recording_id, path, site, mic_id, start_utc, duration_s FROM recordings "
        f"WHERE recording_id IN ({marques})",
        con,
        params=list(tires["recording_id"]),
    )
    args.sortie.mkdir(parents=True, exist_ok=True)
    commun = [
        "Écoute à l'aveugle : le score et la strate ne sont pas dans la file. Écouter chaque "
        "enregistrement en entier (ses quatre extraits), jusqu'au dernier de la file : un "
        "enregistrement sauté fausse le calcul.",
        "",
        f"Tirage : `scripts/jeux_v2/tirer_file.py`, graine {GRAINE}, facteur {args.facteur:g}. "
        "Points d'écoute de test de 2026 seulement (niveau 1 et RNRT), partition_v1 inchangée. "
        "Méthode : `documentation/jeux-entrainement-test-v2.md`.",
        "",
        "Pour l'écouter : copier ce dossier dans `detecteurs/Blanci/annotations/files_ecoute/`, "
        "puis l'ouvrir dans le poste d'annotation.",
    ]
    for nom, part in (
        ("test_v2_pilote", tires[tires["pilote"]]),
        ("test_v2", tires[~tires["pilote"]]),
    ):
        f = en_file(part, infos, "test_v2", GRAINE)
        (args.sortie / nom).mkdir(exist_ok=True)
        f.to_csv(args.sortie / nom / "candidats.csv", index=False, lineterminator="\n")
        (args.sortie / nom / "LISEZMOI.md").write_text(lisezmoi(nom, f, commun), encoding="utf-8")
    cols = [
        "recording_id",
        "site",
        "campagne",
        "point",
        "groupe",
        "strate",
        "cellule",
        "score",
        "chance",
        "pi1",
        "pi2",
        "pi",
        "pilote",
    ]
    tires[cols].sort_values(["groupe", "strate", "recording_id"]).to_csv(
        args.sortie / "tirage.csv", index=False, lineterminator="\n"
    )
    c[[*cols[:-1], "deja", "tire"]].to_parquet(args.sortie / "cadre.parquet", index=False)
    bilan = (
        c.groupby(["groupe", "strate"])
        .agg(
            enregistrements=("tire", "size"),
            deja_dans_test_v1=("deja", "sum"),
            tires=("tire", "sum"),
            points_tires=("point", lambda p: p[c.loc[p.index, "tire"]].nunique()),
            score_min=("score", "min"),
            pi_min=("pi", "min"),
            pi_max=("pi", "max"),
            positifs_prevus=("chance", lambda p: p[c.loc[p.index, "tire"]].sum()),
        )
        .reset_index()
    )
    bilan["pilote"] = [
        int(((tires["groupe"] == g) & (tires["strate"] == s) & tires["pilote"]).sum())
        for g, s in zip(bilan["groupe"], bilan["strate"], strict=True)
    ]
    if args.facteur == 1:
        J.ecrire(bilan, "file_proposee.csv")
    print(bilan.round(4).to_string(index=False))
    print(
        f"{len(tires)} enregistrements, {tires['point'].nunique()} points d'écoute, "
        f"{len(tires) * MIN_PAR_ENREGISTREMENT / 60:.1f} h ; {args.sortie}"
    )


if __name__ == "__main__":
    main()
