"""Apprend la tête logistique sur des entraînements de plus en plus grands, et la juge ailleurs.

    uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur birdnet
    uv run --no-sync python scripts/courbe_annotation/calculer.py --encodeur perch

Une campagne de pose entière est tenue à l'écart ; on apprend sur des écoutes tirées des autres et
on juge les extraits de 30 s de la campagne écartée (score = meilleure fenêtre). Tête :
`kit.heads.head.fit_logistic`, classes équilibrées, C = 0,001, la valeur que la validation du kit
retient déjà sur tout l'entraînement. `--c 0.01` : contrôle, valeur suivante de la grille du kit.

Expériences (plan écrit avant de voir les résultats) :

- `campagnes` : toutes les écoutes de 1, 2 ou 3 campagnes riches (toutes les combinaisons), puis
  des six autres campagnes ;
- `positifs` : 5, 10, 20, 40 extraits positifs tirés au hasard, puis tous ; tous les négatifs ;
- `negatifs` : 10, 20, 40, 80, 160 négatifs tirés au hasard, puis tous ; tous les positifs ;
- `grille` : k campagnes riches × p positifs dans chacune, 24 négatifs en tout partagés entre
  elles. Elle sépare « plus de positifs au même endroit » de « des endroits nouveaux ». Le nombre
  de négatifs est constant, pas les négatifs : avec deux campagnes, la moitié vient de la seconde ;
- `lieux` : apprentissage à Mataroni seul, jugement sur les trois campagnes de 2023. m points
  d'écoute positifs × p positifs dans chacun, tous les négatifs de Mataroni ;
- `points` : la même chose, avec 2, 4, 8 puis 16 points d'écoute positifs et tous leurs positifs.

Les tirages sont emboîtés : à une répétition donnée, le grand jeu contient le petit. Reprise : un
fichier par encodeur, C, expérience et campagne écartée dans `rapports/autonomie-noel/courbe/`.
"""

from __future__ import annotations

import argparse
import itertools
import time

import commun_courbe as C
import numpy as np
import pandas as pd

TAILLES_POS = (5, 10, 20, 40)
TAILLES_NEG = (10, 20, 40, 80, 160)
POSITIFS_PAR_CAMPAGNE = (2, 5, 10, 20)
NEGATIFS_GRILLE = 24
LIEUX = ((3, 1), (3, 2), (6, 1), (6, 2), (12, 1))  # (points d'écoute, positifs par point)
TAILLES_POINTS = (2, 4, 8, 16)
EXPERIENCES = ("campagnes", "positifs", "negatifs", "grille", "lieux", "points")
MATARONI = C.JUGEES[0]


def jeux(e: pd.DataFrame, experience: str, ecartee: str, repetitions: int):
    """Les entraînements d'une expérience : (étiquette, répétition, numéros des extraits appris).

    `e` : `commun_courbe.extraits`. L'étiquette est un dict `k`, `p`, `n`, `sources`. Aucun
    extrait de la campagne écartée n'est jamais rendu."""
    ici = e[e["campagne"] != ecartee]
    pos = {c: g["extrait"].to_numpy() for c, g in ici[ici["pos"] == 1].groupby("campagne")}
    neg = {c: g["extrait"].to_numpy() for c, g in ici[ici["pos"] == 0].groupby("campagne")}
    riches = [c for c in C.JUGEES if c != ecartee]
    tous_pos, tous_neg = np.concatenate(list(pos.values())), np.concatenate(list(neg.values()))

    def rng(rep: int):
        # Pas la campagne écartée : `lieux` et `points` apprennent alors une seule fois. Dans
        # `grille`, une partie des positifs tirés est donc commune aux campagnes écartées.
        return np.random.default_rng([C.GRAINE, EXPERIENCES.index(experience), rep])

    if experience == "campagnes":
        for k in range(1, len(riches) + 1):
            for s in itertools.combinations(riches, k):
                ids = ici.loc[ici["campagne"].isin(s), "extrait"].to_numpy()
                yield {"k": k, "sources": "+".join(s)}, 0, ids
        yield {"k": ici["campagne"].nunique(), "sources": "toutes"}, 0, ici["extrait"].to_numpy()
    elif experience in ("positifs", "negatifs"):
        varie, fixe = (tous_pos, tous_neg) if experience == "positifs" else (tous_neg, tous_pos)
        tailles = TAILLES_POS if experience == "positifs" else TAILLES_NEG
        for rep in range(repetitions):
            ordre = rng(rep).permutation(varie)
            for n in tailles:
                if n < len(varie):
                    yield {"n": n}, rep, np.concatenate([ordre[:n], fixe])
        yield {"n": -1}, 0, np.concatenate([varie, fixe])
    elif experience == "grille":
        for rep in range(repetitions):
            r = rng(rep)
            op = {c: r.permutation(pos[c]) for c in riches}
            on = {c: r.permutation(neg[c]) for c in riches}
            for k in range(1, len(riches) + 1):
                for s in itertools.combinations(riches, k):
                    for p in POSITIFS_PAR_CAMPAGNE:
                        if any(len(op[c]) < p for c in s) or (p == 20 and k > 1):
                            continue
                        ids = [op[c][:p] for c in s] + [on[c][: NEGATIFS_GRILLE // k] for c in s]
                        yield {"k": k, "p": p, "sources": "+".join(s)}, rep, np.concatenate(ids)
    elif ecartee != MATARONI:  # lieux, points
        m = ici[(ici["campagne"] == MATARONI) & (ici["pos"] == 1)]
        par_lieu = {p: g["extrait"].to_numpy() for p, g in m.groupby("lieu")}
        for rep in range(repetitions):
            r = rng(rep)
            melange = {p: r.permutation(v) for p, v in sorted(par_lieu.items())}
            doubles = r.permutation([p for p in sorted(melange) if len(melange[p]) >= 2])
            if experience == "lieux":
                # Les points à deux positifs d'abord : 6 × 1, 6 × 2 et 12 × 1 partagent 6 points.
                autres = r.permutation([p for p in sorted(melange) if p not in set(doubles[:6])])
                ordre = [*doubles[:6], *autres]
                for nb, p in LIEUX:
                    ids = [melange[q][:p] for q in ordre[:nb]]
                    yield {"k": nb, "p": p}, rep, np.concatenate([*ids, neg[MATARONI]])
            else:
                ordre = r.permutation(sorted(melange))
                for nb in TAILLES_POINTS:
                    if nb < len(ordre) or rep == 0:
                        ids = [melange[q] for q in ordre[:nb]]
                        yield {"k": nb}, rep, np.concatenate([*ids, neg[MATARONI]])


def calculer(cle: str, c_reg: float, repetitions: int, experiences, limite_s: float) -> bool:
    """Vrai si tout est calculé ; faux si la limite de temps a arrêté le calcul avant la fin."""
    from kit.heads.head import fit_logistic

    t0 = time.time()
    d, X = C.preparer(cle)
    e = C.extraits(d)
    y, ext = d["y"].to_numpy(), d["extrait"].to_numpy()
    sortie = C.SORTIES / "parties"
    sortie.mkdir(parents=True, exist_ok=True)
    for experience in experiences:
        tetes: dict[bytes, object] = {}
        for ecartee in C.JUGEES:
            if experience in ("lieux", "points") and ecartee == MATARONI:
                continue
            nom = f"{cle}_C{c_reg:g}_r{repetitions}_{experience}_{ecartee.replace(' ', '_')}"
            cible = sortie / f"{nom}.parquet"
            if cible.exists():
                continue
            if time.time() - t0 > limite_s:
                print("limite de temps atteinte : relancer la même commande pour finir", flush=True)
                return False
            juges = e[(e["campagne"] == ecartee) & ~e["douteux"]]
            vus = np.isin(ext, juges["extrait"])
            lignes = []
            for etiquette, rep, ids in jeux(e, experience, ecartee, repetitions):
                appris = np.isin(ext, ids)
                if (appris & (d["campagne"] == ecartee).to_numpy()).any():
                    raise SystemExit("la campagne écartée est dans l'entraînement")
                empreinte = np.sort(ids).tobytes()
                if empreinte not in tetes:
                    tetes[empreinte] = fit_logistic(X[appris], y[appris], c_reg, 0)
                s = pd.Series(tetes[empreinte].decision(X[vus])).groupby(ext[vus]).max()
                bon = e[e["extrait"].isin(ids)]
                lignes.append(
                    pd.DataFrame({"extrait": s.index, "score": s.to_numpy()}).assign(
                        **({"k": 0, "p": 0, "n": 0, "sources": ""} | etiquette),
                        rep=rep,
                        appris_pos=int(bon["pos"].sum()),
                        appris_neg=int((bon["pos"] == 0).sum()),
                        appris_points=bon["lieu"].nunique(),
                    )
                )
            out = pd.concat(lignes, ignore_index=True)
            out = out.merge(juges[["extrait", "pos"]], on="extrait").rename(columns={"pos": "y"})
            out = out.assign(encodeur=cle, C=c_reg, experience=experience, campagne=ecartee)
            provisoire = cible.with_suffix(".tmp")
            out.to_parquet(provisoire, index=False)
            provisoire.replace(cible)
            print(f"{nom} : {len(lignes)} têtes ({time.time() - t0:.0f} s)", flush=True)
    return True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--encodeur", choices=C.ENCODEURS, required=True)
    ap.add_argument("--c", type=float, default=0.001)
    ap.add_argument("--repetitions", type=int, default=10)
    ap.add_argument("--experiences", nargs="+", choices=EXPERIENCES, default=EXPERIENCES)
    ap.add_argument("--limite-s", type=float, default=480, help="ne plus rien commencer après")
    a = ap.parse_args()
    if not calculer(a.encodeur, a.c, a.repetitions, a.experiences, a.limite_s):
        raise SystemExit(3)


if __name__ == "__main__":
    main()
