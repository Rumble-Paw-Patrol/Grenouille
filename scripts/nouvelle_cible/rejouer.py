"""Rejoue une recherche par l'exemple sur Gunshot, Rain et Kwata, où l'on connaît les réponses
(PROTOCOLE.md) : combien de sons trouvés parmi les premiers extraits proposés ?

    uv run --no-sync python scripts/nouvelle_cible/rejouer.py premier --projet Gunshot
    uv run --no-sync python scripts/nouvelle_cible/rejouer.py second --projet Gunshot \\
        --methode <méthode retenue>

Lit seulement ce que `scripts/banc_projets/extraire_projets.py` et `scripts/etude_kwata/` ont
déjà extrait sous rapports/ (`--source`). Écrit un fichier par jeu, encodeur et situation sous
`--sortie` : relancée, la commande saute ce qui est fait.
"""

from __future__ import annotations

import argparse
import math
import time
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
import recherche as R

RACINE = Path(__file__).resolve().parents[2]
SOURCE = RACINE / "rapports" / "swarm-janvier"
SORTIE = SOURCE / "nouvelle-cible"
PROJETS = ("Gunshot", "Rain", "Kwata")
PERCH = "perch_v2-bacpipe1.3.5"
ENCODEURS = (PERCH, "birdnet-bacpipe1.3.5", "birdnet_v3_0-3.0.1")
REFERENCES = {"Gunshot": "classe", "Rain": "classe", "Kwata": "variante"}
K = (1, 3, 5, 10, 30)
N = 50
TIRAGES = 100
MIN_FICHIERS = 10  # de chaque classe, pour qu'un jeu soit noté
FENETRES_KWATA = 6
PART = {"tel_quel": None, "rare": 0.05, "tres_rare": 0.01, "interne": None}
# Jeux où les mêmes points ont des positifs et des négatifs : la variété s'y juge.
JEUX_VARIETE = ("belize", "edansa", "beambient")
JEUX_INTERNES = ("belize", "savane", "edansa", "beambient", "vietnam")
QUOTAS = (2, 5, 10, 15, 25, 50)  # extraits au plus par point ; 50 : aucune limite
# Jeux où `point` est un vrai lieu ou un enregistreur (ailleurs : une date, un pli de découpage ;
# en savane, une arme à une distance, dans deux séances de tir seulement)
JEUX_LIEUX = ("beambient", "edansa", "hardrain-bresil", "hardrain-java")
MIN_SECOND = 500  # fichiers d'un jeu, pour rejouer un second tour


@dataclass
class Jeux:
    """Les sons d'un projet : `e`, une ligne par fichier (jeu, source, point, y, ref) ; `f`, pour
    chaque fenêtre, le numéro de ligne de son fichier ; `X`, les vecteurs normés."""

    e: pd.DataFrame
    f: np.ndarray
    X: np.ndarray
    ref: np.ndarray | None  # sortie de Perch, par fenêtre
    notes: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        n = self.e.groupby("jeu")["y"].agg(pos="sum", tous="size")
        bons = (n["pos"] >= MIN_FICHIERS) & (n["tous"] - n["pos"] >= MIN_FICHIERS)
        self.notes = sorted(n.index[bons])


def espacees(offsets: np.ndarray, n: int) -> np.ndarray:
    """`n` rangs au plus, répartis régulièrement."""
    if len(offsets) <= n:
        return np.arange(len(offsets))
    return np.unique(np.linspace(0, len(offsets) - 1, n).round().astype(int))


def charger(projet: str, encodeur: str, source: Path = SOURCE) -> Jeux:
    d = source / "banc-projets" / projet / "donnees"
    e = pd.read_parquet(d / "fichiers.parquet")
    f = pd.read_parquet(d / encodeur / "fenetres.parquet")
    X = np.load(d / encodeur / "X16.npy").astype(np.float32)
    corrections = pd.read_csv(source / "jeux-corriges" / f"corrections_{projet}.csv")
    douteux = corrections.loc[
        (corrections["champ"] == "etiquette")
        & corrections["nouvelle"].astype(str).str.endswith("_uncertain"),
        "recording_id",
    ]
    f["ref"] = np.nan
    if encodeur == PERCH:
        lg = pd.read_parquet(d / "logits.parquet").set_index("window_id")[REFERENCES[projet]]
        f["ref"] = lg.reindex(f["window_id"]).to_numpy()
    if projet == "Kwata":
        if encodeur != PERCH:
            raise ValueError("Kwata : les M4A ne sont relus qu'avec Perch")
        return _kwata(f, X, source)
    garde = ~f["recording_id"].isin(set(douteux)).to_numpy()
    f, X = f[garde].reset_index(drop=True), X[garde]
    e = e.loc[sorted(set(f["recording_id"]))]
    return Jeux(
        e[["jeu", "source", "point", "y"]].reset_index(),
        e.index.get_indexer(f["recording_id"]),
        R.normer(X),
        f["ref"].to_numpy(np.float32) if encodeur == PERCH else None,
    )


def _kwata(f: pd.DataFrame, X: np.ndarray, source: Path) -> Jeux:
    """Sons de `scripts/etude_kwata` : ceux de la base et les M4A décodés, étiquette corrigée, six
    fenêtres au plus par fichier."""
    sons = pd.read_csv(source / "temoin-templates" / "ateles_sons.csv")
    sons = sons[sons["y_corrige"].notna()].reset_index(drop=True)
    par_id = f.groupby("recording_id").indices
    numeros, blocs, refs, manque = [], [], [], []
    for i, s in enumerate(sons.itertuples()):
        if s.lot == "m4a":
            z = np.load(source / "etude-kwata" / "encodage_perch" / f"{s.fid}.npz")
            x, ref = z["e5"], z["l5"].max(axis=1)
        elif s.fid in par_id:
            lignes = par_id[s.fid]
            lignes = lignes[np.argsort(f["offset_s"].to_numpy()[lignes])]
            x, ref = X[lignes], f["ref"].to_numpy()[lignes]
        else:
            manque.append(s.fid)
            continue
        choix = espacees(np.arange(len(x)), FENETRES_KWATA)
        numeros += [i] * len(choix)
        blocs.append(np.asarray(x, np.float32)[choix])
        refs.append(np.asarray(ref, np.float32)[choix])
    if manque:
        print(f"Kwata : {len(manque)} sons sans embedding, écartés", flush=True)
    e = pd.DataFrame(
        {"recording_id": sons["fid"], "jeu": sons["jeu"], "source": sons["jeu"],
         "point": sons["groupe"], "y": sons["y_corrige"].astype(int)}
    )  # fmt: skip
    vus = np.unique(numeros)
    nouveau = np.full(len(e), -1)
    nouveau[vus] = np.arange(len(vus))
    return Jeux(e.iloc[vus].reset_index(drop=True), nouveau[numeros], R.normer(np.vstack(blocs)),
                np.concatenate(refs))  # fmt: skip


def generateur(*cle: object) -> np.random.Generator:
    """Tirage fixe, propre à cette clé : le même pour toutes les méthodes et les encodeurs."""
    return np.random.default_rng(zlib.crc32("|".join(map(str, cle)).encode("utf-8")))


def tirer_exemples(
    e: pd.DataFrame, jeu: str, situation: str, rng: np.random.Generator
) -> tuple[np.ndarray, str]:
    """(numéros de 30 fichiers positifs au plus, dans l'ordre du tirage ; jeu donneur)."""
    pos = e["y"] == 1
    if situation == "interne":
        donneur = jeu
    else:
        ecartee = e.loc[e["jeu"] == jeu, "source"].iloc[0]
        n = e[pos & (e["source"] != ecartee)].groupby(["source", "jeu"]).size()
        n = n[n >= MIN_FICHIERS]
        publication = rng.choice(sorted(set(n.index.get_level_values("source"))))
        donneur = str(rng.choice(sorted(n.loc[publication].index)))
    reserve = np.flatnonzero((e["jeu"] == donneur) & pos)
    return rng.permutation(reserve)[: max(K)], donneur


def corpus(
    e: pd.DataFrame, jeu: str, situation: str, exemples: np.ndarray, rng: np.random.Generator
) -> np.ndarray:
    """Numéros des fichiers où l'on cherche : ceux du jeu, avec la part de positifs voulue, sans
    les points des exemples quand ils viennent du jeu même."""
    dedans = e["jeu"] == jeu
    if situation == "interne":
        dedans &= ~e["point"].isin(set(e["point"].iloc[exemples]))
    part = PART[situation]
    neg, pos = np.flatnonzero(dedans & (e["y"] == 0)), np.flatnonzero(dedans & (e["y"] == 1))
    if part is not None:
        voulus = round(len(neg) * part / (1 - part))
        pos = np.sort(rng.choice(pos, min(voulus, len(pos)), replace=False))
    return np.sort(np.r_[neg, pos])


@dataclass
class Vue:
    """Le corpus d'un tirage : ses fichiers, renumérotés de 0 à n - 1, et leurs fenêtres."""

    X: np.ndarray
    f: np.ndarray
    y: np.ndarray
    point: np.ndarray
    fond: np.ndarray
    moitie: np.ndarray  # par fenêtre
    ref: np.ndarray | None

    @property
    def n(self) -> int:
        return len(self.y)


def vue(j: Jeux, fichiers: np.ndarray, rng: np.random.Generator) -> Vue:
    numero = np.full(len(j.e), -1)
    numero[fichiers] = np.arange(len(fichiers))
    lignes = np.flatnonzero(numero[j.f] >= 0)
    X, f = j.X[lignes], numero[j.f[lignes]]
    moitie = rng.permutation(np.arange(len(fichiers)) % 2)
    sous = j.e.iloc[fichiers]
    return Vue(X, f, sous["y"].to_numpy(), sous["point"].to_numpy(), X.mean(axis=0), moitie[f],
               None if j.ref is None else j.ref[lignes])  # fmt: skip


def ordre(v: Vue, E: np.ndarray, methode: str, rng: np.random.Generator) -> np.ndarray:
    """Fichiers du corpus, du mieux au moins bien classé."""
    if methode == "logistique":
        s = R.par_fichier(R.scores_logistique(v.X, v.moitie, E, rng), v.f, v.n)
    else:
        nom = methode.removesuffix("_c")
        s = R.scores_ressemblance(v.X, E, nom, v.fond if methode.endswith("_c") else None)
        s = R.par_fichier(s, v.f, v.n)
        if nom == "tour":
            return R.rangs_a_tour_de_role(s)
    return np.argsort(-s, kind="stable")


def ordres(
    v: Vue, j: Jeux, exemples: np.ndarray, ks: list[int], cle: tuple, logistique: bool = True
) -> dict[tuple[int, str], np.ndarray]:
    """{(k, méthode) : fichiers classés}, comme `ordre` pour chacun ; les cosinus avec les exemples
    ne sont calculés qu'une fois pour tous les k."""
    out = {}
    lignes = np.concatenate([np.flatnonzero(j.f == x) for x in exemples])
    rang = np.concatenate([np.full((j.f == x).sum(), i) for i, x in enumerate(exemples)])
    E = j.X[lignes]
    for fond, suffixe in ((None, ""), (v.fond, "_c")):
        S = R.par_fichier(R.cosinus(v.X, R.requetes(E, "tour", fond), fond), v.f, v.n)
        D = np.vstack([R.requetes(E[rang < k], "moyenne", fond) for k in ks])
        M = R.par_fichier(R.cosinus(v.X, D, fond), v.f, v.n)
        for i, k in enumerate(ks):
            s = S[:, rang < k]
            out[k, "proche" + suffixe] = np.argsort(-s.max(axis=1), kind="stable")
            out[k, "tour" + suffixe] = R.rangs_a_tour_de_role(s)
            out[k, "moyenne" + suffixe] = np.argsort(-M[:, i], kind="stable")
    for k in ks if logistique else ():
        out[k, "logistique"] = ordre(v, E[rang < k], "logistique", generateur(*cle, k))
    return out


def compter(v: Vue, rangs: np.ndarray) -> dict:
    tete = rangs[:N]
    bons = tete[v.y[tete] == 1]
    return {
        "trouves_50": len(bons),
        "trouves_10": int(v.y[rangs[:10]].sum()),
        "points_50": len(set(v.point[bons])),
    }


def quota_du_protocole(n: int, n_points: int) -> int:
    """Décision 3 : deux fois la part égale, et au moins deux."""
    return max(2, math.ceil(2 * n / max(n_points, 1)))


def file_variee(v: Vue, rangs: np.ndarray) -> np.ndarray:
    c = pd.DataFrame({"numero": rangs, "point": v.point[rangs]})
    # Les points du corpus, pas ceux des seuls premiers : c'est ce que sait le programme
    return R.varier(c, N, quota=quota_du_protocole(N, len(set(v.point))))["numero"].to_numpy()


def premier_tour(
    j: Jeux, jeu: str, situation: str, tirages: int, logistique: bool = True
) -> pd.DataFrame:
    """Une ligne par tirage, k et méthode (k = 0 : hasard et sortie de Perch)."""
    lignes = []
    for t in range(tirages):
        rng = generateur(situation == "interne", jeu, t)
        exemples, donneur = tirer_exemples(j.e, jeu, situation, rng)
        if situation == "interne":
            exemples = exemples[:5]
        v = vue(j, corpus(j.e, jeu, situation, exemples, rng), rng)
        commun = {"jeu": jeu, "situation": situation, "tirage": t, "donneur": donneur,
                  "n_fichiers": v.n, "n_positifs": int(v.y.sum())}  # fmt: skip
        s = R.par_fichier(rng.random(len(v.X), dtype=np.float32), v.f, v.n)
        lignes.append({**commun, "k": 0, "methode": "hasard", **compter(v, np.argsort(-s))})
        if v.ref is not None:
            s = R.par_fichier(v.ref, v.f, v.n)
            lignes.append({**commun, "k": 0, "methode": "perch",
                           **compter(v, np.argsort(-s, kind="stable"))})  # fmt: skip
        ks = [k for k in K if k <= len(exemples) and (situation != "interne" or k == 5)]
        for (k, m), rangs in ordres(v, j, exemples, ks, (jeu, t), logistique).items():
            lignes.append({**commun, "k": k, "methode": m, **compter(v, rangs)})
            if k == 5 and situation == "rare" and jeu in JEUX_VARIETE:
                lignes.append({**commun, "k": k, "methode": m + "+variee",
                               **compter(v, file_variee(v, rangs))})  # fmt: skip
    return pd.DataFrame(lignes)


def quotas(j: Jeux, jeu: str, methode: str, tirages: int, k: int = 5) -> pd.DataFrame:
    """Sons et points trouvés selon la limite par point d'écoute, cas rare (essai ajouté après la
    décision 3, voir la fin du PROTOCOLE.md)."""
    lignes = []
    for t in range(tirages):
        rng = generateur(False, jeu, t)
        exemples, _ = tirer_exemples(j.e, jeu, "rare", rng)
        v = vue(j, corpus(j.e, jeu, "rare", exemples, rng), rng)
        rangs = ordre(v, j.X[np.isin(j.f, exemples[:k])], methode, generateur(jeu, t, k))
        c = pd.DataFrame({"numero": rangs, "point": v.point[rangs]})
        for q in QUOTAS:
            file = R.varier(c, N, quota=q)["numero"].to_numpy()
            lignes.append({"jeu": jeu, "tirage": t, "quota": q, **compter(v, file)})
    return pd.DataFrame(lignes)


def sources(j: Jeux, jeu: str, tirages: int, k: int = 6) -> pd.DataFrame:
    """Six exemples d'une publication, ou deux de chacune de trois (essai ajouté, PROTOCOLE.md)."""
    e = j.e
    ecartee = e.loc[e["jeu"] == jeu, "source"].iloc[0]
    autres = e[(e["y"] == 1) & (e["source"] != ecartee)]
    n = autres.groupby("source").size()
    publications = sorted(n.index[n >= MIN_FICHIERS])
    lignes = []
    for t in range(tirages):
        rng = generateur("sources", jeu, t)
        v = vue(j, corpus(e, jeu, "rare", np.empty(0, int), rng), rng)
        # Dans une publication, un jeu tiré au hasard, comme au premier tour
        reserves = {}
        for p in publications:
            de_p = autres[autres["source"] == p]
            tire = str(rng.choice(sorted(set(de_p["jeu"]))))
            reserves[p] = rng.permutation(de_p.index[de_p["jeu"] == tire].to_numpy())
        seule = str(rng.choice(publications))
        trois = rng.permutation(publications)[:3]
        choix = {
            "une": reserves[seule][:k],
            "trois": np.concatenate([reserves[p][: k // len(trois)] for p in trois]),
        }
        for nom, exemples in choix.items():
            E = j.X[np.isin(j.f, exemples)]
            for m in ("proche", "tour", "moyenne"):
                rangs = ordre(v, E, m, rng)
                lignes.append({"jeu": jeu, "tirage": t, "sources": nom, "methode": m,
                               "k": len(exemples), **compter(v, rangs)})  # fmt: skip
    return pd.DataFrame(lignes)


def points(j: Jeux, jeu: str, tirages: int, k: int = 6) -> pd.DataFrame:
    """Six exemples d'un seul point, ou deux de chacun de trois points, du MÊME jeu donneur (essai
    ajouté, PROTOCOLE.md). Les points viennent des deux côtés de la même réserve : ceux d'au moins
    six positifs, s'il y en a trois."""
    e = j.e
    ecartee = e.loc[e["jeu"] == jeu, "source"].iloc[0]
    autres = e[(e["y"] == 1) & (e["source"] != ecartee)]
    lignes = []
    for donneur, d in autres.groupby("jeu"):
        par_point = {p: g.to_numpy() for p, g in d.groupby("point").groups.items() if len(g) >= k}
        noms = sorted(par_point)
        if len(noms) < 3:
            continue
        for t in range(tirages):
            rng = generateur("points", jeu, donneur, t)
            v = vue(j, corpus(e, jeu, "rare", np.empty(0, int), rng), rng)
            trois = rng.permutation(noms)[:3]
            choix = {
                "un": rng.permutation(par_point[trois[0]])[:k],
                "trois": np.concatenate(
                    [rng.permutation(par_point[p])[: k // 3] for p in trois]
                ),
            }  # fmt: skip
            for nom, exemples in choix.items():
                rangs = ordre(v, j.X[np.isin(j.f, exemples)], "moyenne", rng)
                lignes.append({"jeu": jeu, "donneur": donneur, "tirage": t, "points": nom,
                               "methode": "moyenne", "k": len(exemples),
                               **compter(v, rangs)})  # fmt: skip
    return pd.DataFrame(lignes)


def second_tour(j: Jeux, jeu: str, methode: str, tirages: int, k: int = 5) -> pd.DataFrame:
    """Après 50 écoutes, 50 autres : quatre façons de les choisir, cas rare."""
    lignes = []
    for t in range(tirages):
        rng = generateur(False, jeu, t)
        exemples, donneur = tirer_exemples(j.e, jeu, "rare", rng)
        v = vue(j, corpus(j.e, jeu, "rare", exemples, rng), rng)
        E = j.X[np.isin(j.f, exemples[:k])]
        rangs = ordre(v, E, methode, generateur(jeu, t, k))
        ecoutes = rangs[:N]
        oui, non = ecoutes[v.y[ecoutes] == 1], ecoutes[v.y[ecoutes] == 0]
        P = np.vstack([E, v.X[np.isin(v.f, oui)]])
        Nn = v.X[np.isin(v.f, non)]
        libre = ~np.isin(v.f, ecoutes)
        differentiel = R.scores_ressemblance(v.X, P, "proche")
        if len(Nn):
            differentiel = differentiel - R.scores_ressemblance(v.X, Nn, "proche")
        logistique = R.scores_logistique(
            v.X, v.moitie, P, generateur(jeu, t, "second"), negatifs=Nn, fonds_ok=libre
        )
        facons = {
            "suite": rangs,
            "memes_exemples_plus": ordre(v, P, methode, generateur(jeu, t, "plus")),
            "moins_negatifs": np.argsort(-R.par_fichier(differentiel, v.f, v.n), kind="stable"),
            "logistique_ecoutes": np.argsort(-R.par_fichier(logistique, v.f, v.n), kind="stable"),
        }
        for nom, r in facons.items():
            suivants = r[~np.isin(r, ecoutes)][:N]
            lignes.append(
                {"jeu": jeu, "situation": "rare", "tirage": t, "donneur": donneur, "k": k,
                 "methode": nom, "n_fichiers": v.n, "n_positifs": int(v.y.sum()),
                 "premier": len(oui), "second": int(v.y[suivants].sum())}
            )  # fmt: skip
    return pd.DataFrame(lignes)


def situations(j: Jeux, projet: str, jeu: str, encodeur: str) -> list[str]:
    if projet == "Kwata":
        return ["tel_quel"]
    if encodeur != PERCH:
        return ["rare"]
    out = ["tel_quel", "rare"]
    if jeu in ("belize", "savane"):
        out.append("tres_rare")
    if jeu in JEUX_INTERNES:
        out.append("interne")
    return out


def _ecrire(t: pd.DataFrame, chemin: Path) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    provisoire = chemin.with_suffix(".tmp")
    t.to_parquet(provisoire, index=False)
    provisoire.replace(chemin)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("tour", choices=("premier", "second", "quotas", "sources", "points"))
    p.add_argument("--projet", choices=PROJETS, required=True)
    p.add_argument("--encodeur", choices=ENCODEURS, default=PERCH)
    p.add_argument("--methode", choices=R.METHODES, help="second tour : méthode du premier")
    p.add_argument("--jeu", action="append", help="un seul jeu (répétable) ; défaut : tous")
    p.add_argument("--tirages", type=int, default=TIRAGES)
    p.add_argument("--source", type=Path, default=SOURCE)
    p.add_argument("--sortie", type=Path, default=SORTIE)
    a = p.parse_args(argv)
    if a.tour in ("second", "quotas") and not a.methode:
        p.error(f"{a.tour} : dire la méthode du premier tour (--methode)")
    j = charger(a.projet, a.encodeur, a.source)
    if inconnus := set(a.jeu or ()) - set(j.notes):
        p.error(f"jeux inconnus : {sorted(inconnus)} (notés : {j.notes})")
    for jeu in a.jeu or j.notes:
        if a.tour == "second":
            if (j.e["jeu"] == jeu).sum() < MIN_SECOND or a.projet == "Kwata":
                continue
            travaux = [f"second_{a.methode}"]
        elif a.tour == "quotas":
            travaux = [f"quotas_{a.methode}"] if jeu in JEUX_VARIETE else []
        elif a.tour == "sources":
            travaux = ["sources"] if a.projet != "Kwata" else []
        elif a.tour == "points":
            travaux = ["points"] if a.projet != "Kwata" else []
        else:
            travaux = situations(j, a.projet, jeu, a.encodeur)
        for quoi in travaux:
            chemin = a.sortie / a.tour / f"{a.projet}_{jeu}_{a.encodeur}_{quoi}.parquet"
            if chemin.exists() and pd.read_parquet(chemin)["tirage"].nunique() >= a.tirages:
                continue
            debut = time.monotonic()
            if a.tour == "second":
                t = second_tour(j, jeu, a.methode, a.tirages)
            elif a.tour == "quotas":
                t = quotas(j, jeu, a.methode, a.tirages)
            elif a.tour == "sources":
                t = sources(j, jeu, a.tirages)
            elif a.tour == "points":
                t = points(j, jeu, a.tirages)
            else:
                t = premier_tour(j, jeu, quoi, a.tirages, logistique=a.encodeur == PERCH)
            _ecrire(t.assign(projet=a.projet, encodeur=a.encodeur), chemin)
            print(f"{chemin.name} : {time.monotonic() - debut:.0f} s", flush=True)


if __name__ == "__main__":
    main()
