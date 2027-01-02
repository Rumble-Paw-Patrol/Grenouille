"""Apprend chaque réglage sur les mêmes écoutes que scripts/ecoute_guidee, et juge (PROTOCOLE.md).

Un fichier par terrain, fréquence et répétition ; un fichier déjà écrit n'est pas refait, et le
programme s'arrête de lui-même après `--minutes`. Lit les données de scripts/banc_projets et, pour
les tirs, les sons du Vietnam recoupés par scripts/signal_tirs.

    uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain belize
    uv run --no-sync python scripts/tete_et_effectif/tete_effectif_etude.py --terrain belize \
        --apres-coup    # puis --echanges, puis --reserve
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ICI = Path(__file__).resolve().parent
ROOT = ICI.parents[1]
for _d in ("", "scripts/banc_projets", "scripts/ecoute_guidee", "scripts/tete_partant_de_perch",
           "scripts/tete_et_effectif"):  # fmt: skip
    if str(ROOT / _d) not in sys.path:
        sys.path.append(str(ROOT / _d))

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")  # petites matrices : un fil va trois fois plus vite que deux

import simuler as S  # noqa: E402

R = S.R

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import tete_effectif_modele as T  # noqa: E402

SORTIE = ROOT / "rapports" / "swarm-janvier" / "tete-et-effectif"  # non versionné
CHEMINS = ("hasard", "melange", "suite_kit", "suite_hasard")
PALIERS = (100, 200, 400)
REPETITIONS = 12  # et non les 20 de ecoute_guidee : voir la fin de PROTOCOLE.md
TERRAINS = ("belize", "coarsesoundnet", "edansa")
FAMILLES = {"zero": False, "perch": True}


def charger(nom: str):
    """Comme `simuler.charger`, avec en plus le logit de Perch de chaque fenêtre, rangé comme les
    embeddings, et les sons du Vietnam recoupés. Rend (terrain, ses logits, [(nom, jeux jugés,
    leurs logits)], voisins)."""
    import projets as P

    projet, source, _ = S.TERRAINS[nom]
    P.choisir(projet)
    f, X = P.charger(projet, P.PERCH)
    logits = pd.read_parquet(P.dossier(projet) / "donnees" / "logits.parquet")
    note = f["window_id"].map(logits.set_index("window_id")[P.REFERENCES[projet]]).to_numpy(float)
    if not np.isfinite(note).all():
        raise ValueError(f"{projet} : des fenêtres sans note de Perch")

    def ranger(f, X, note):
        z = S.assembler(f, note[:, None], note, False).X[:, 0]
        return S.assembler(f, X, note, False), z

    def lignes(masque):
        i = np.flatnonzero(np.asarray(masque))
        return f.iloc[i], X[i], note[i]

    terrain = ranger(*lignes(f["source"] == source))
    e = P.fichiers(projet)
    e = e[e["note"] & (e["source"] != source)]
    gardes = e.groupby("jeu", group_keys=False)[["y"]].apply(
        lambda g: g.sample(min(S.JUGES_MAX, len(g)), random_state=0)).index  # fmt: skip
    juges = [("", *ranger(*lignes(f["recording_id"].isin(gardes))))]
    if projet == "Gunshot":
        import tete_perch_donnees as D

        v = D.recouper_vietnam(*lignes(f["jeu"] == "vietnam"))
        juges.append(("_recoupe", *ranger(*v)))
    return *terrain, juges, P.voisins(projet)


def preparer(complet, z, voisins, part: float, graine: int):
    """Le terrain d'une répétition, tiré comme dans `simuler.une_repetition` (mêmes graines)."""
    rng = np.random.default_rng([graine, round(1000 * part)])
    garde, cote = S.separer(complet, part, rng)
    garde = garde[S.rarefier(complet.table["y"].to_numpy()[garde], part, rng)]
    e = complet.prendre(garde)
    noms = set(e.table["fichier"])
    proches = set(voisins.loc[voisins["a"].isin(noms), "b"])
    proches |= set(voisins.loc[voisins["b"].isin(noms), "a"])
    cote = cote[~complet.table["fichier"].iloc[cote].isin(proches)]

    def noter(pris):
        tete = S.apprendre(e, pris, S.C)
        return None if tete is None else e.noter(tete)

    terrain = R.Terrain(e.table["perch"].to_numpy(), e.table["point"].to_numpy(), None,
                        rng.permutation(len(garde)), noter)  # fmt: skip
    meme = ("meme", complet.prendre(cote), z[complet.lignes(cote)])
    return e, z[complet.lignes(garde)], terrain, meme


def ecouter(terrain, graine: int, n_max: float, chemins=CHEMINS) -> dict:
    """{(façon d'écouter, palier) : tirage}, avec les graines de `simuler --suite`."""
    ordre = (*R.REGLES, *R.SUITES)
    paliers = [n for n in PALIERS if n <= n_max]
    pris = {}
    for c in chemins:
        rng = np.random.default_rng([graine, ordre.index(c), 7])
        pris |= {(c, n): t for n, t in R.derouler(c, terrain, paliers, rng).items()}
    return pris


def juger(juges: list, tetes: dict[str, T.Lineaire], rangs: tuple[str, ...] = ()) -> dict:
    """{nom de la tête : {colonne : AP}}, pour chaque jeu d'ailleurs et pour le même terrain.
    `rangs` : têtes dont on juge aussi la moyenne des rangs avec Perch."""
    noms = list(tetes)
    W = np.column_stack([tetes[n].w for n in noms]).astype(np.float32)
    a, sortie = np.array([tetes[n].a for n in noms]), {}
    for suffixe, x, z in juges:
        fenetres = x.X @ W + z[:, None] * a
        s = np.maximum.reduceat(fenetres, x.debut, axis=0)
        perch, jeu = x.table["perch"].to_numpy(), x.table["jeu"].to_numpy()
        notes = {n: s[:, i] for i, n in enumerate(noms)}
        notes |= {f"rangs{n[4:]}": T.moyenne_des_rangs(jeu, notes[n], perch) for n in rangs}
        for n, v in {**notes, "perch_seul": perch}.items():
            if suffixe == "meme":
                sortie.setdefault(n, {})["meme"] = S.precision_moyenne(x.table, v)
                continue
            for p, ap in S.precision_par_publication(x.table, v).items():
                sortie.setdefault(n, {})[f"chez_{p}{suffixe}"] = ap
    return sortie


def ecoutes(e, ze: np.ndarray, i: np.ndarray) -> T.Ecoutes:
    """Les fenêtres des extraits `i` d'un terrain."""
    lignes, k, t = e.lignes(i), e.nombre[i], e.table
    return T.Ecoutes(e.X[lignes], ze[lignes], np.repeat(t["y"].to_numpy()[i], k), np.repeat(i, k),
                     np.repeat(t["point"].to_numpy()[i], k))  # fmt: skip


def decrire(y: np.ndarray, point: np.ndarray, moyen: np.ndarray, i: np.ndarray) -> dict:
    """Composition des extraits `i` ; `moyen` : embedding moyen de chaque extrait du terrain."""
    ici = y[i] == 1
    return {
        "positifs": int(ici.sum()),
        "points_pos": T.points_effectifs(point[i][ici]),
        "points_neg": T.points_effectifs(point[i][~ici]),
        "cosinus_neg": T.ressemblance(moyen[i][~ici]),
        "cosinus_pos": T.ressemblance(moyen[i][ici]),
        "cosinus_pos_neg": float(np.mean(_norme(moyen[i][ici]) @ _norme(moyen[i][~ici]).T))
        if ici.any()
        else np.nan,
    }


def une_repetition(nom, complet, z, juges, voisins, part, graine) -> tuple:
    """(réglages comparés, essais de diagnostic), une ligne par tête."""
    e, ze, terrain, meme = preparer(complet, z, voisins, part, graine)
    y, point = e.table["y"].to_numpy(), e.table["point"].to_numpy()
    moyen = np.add.reduceat(e.X, e.debut) / e.nombre[:, None]
    juges = [*juges, meme]
    pris = {k: t.pris for k, t in ecouter(terrain, graine, len(y) / 2).items()}
    dernier = max(n for _, n in pris)
    base = {"terrain": nom, "part": part, "graine": graine}

    reglages, diagnostics, vus = [], [], {}
    for (chemin, n), i in pris.items():
        cle = frozenset(i.tolist())  # à 100 écoutes, trois chemins sur quatre sont les mêmes
        if cle not in vus:
            vus[cle] = []
            if 0 < y[i].sum() < n:
                aj = T.Ajusteur(ecoutes(e, ze, i))
                C = {}
                for famille, perch in FAMILLES.items():
                    rng = np.random.default_rng([graine, n, 23])
                    C |= {f"{famille}_fixe": T.C_FIXE, f"{famille}_n": T.c_par_effectif(n)}
                    if chemin != "hasard":  # hors des règles de conclusion, et long à choisir
                        C[f"{famille}_choisi"] = aj.choisir(perch, S.ap, rng)
                C |= {f"grille_{c:g}": c for c in T.GRILLE}
                par_c = {perch: aj(tuple({c for k, c in C.items()
                                          if k.startswith("perch") == perch}), perch)
                         for perch in FAMILLES.values()}  # fmt: skip
                tetes = {k: par_c[k.startswith("perch")][c] for k, c in C.items()}
                notes = juger(juges, tetes, tuple(k for k in C if k.startswith("zero")))
                vus[cle] = [{"reglage": k, "C": C.get(k), **v} for k, v in notes.items()]
            else:  # une seule classe : pas de tête, l'AP du hasard, comme dans simuler.py
                vide = {f"chez_{p}{s}": v for s, x, _ in juges[:-1]
                        for p, v in S.precision_par_publication(x.table, None).items()}  # fmt: skip
                vus[cle] = [{"reglage": "aucun", "C": None, **vide,
                             "meme": S.precision_moyenne(meme[1].table, None)}]  # fmt: skip
        decrit = decrire(y, point, moyen, i)
        reglages += [{**base, "chemin": chemin, "ecoutes": n, **decrit, **v} for v in vus[cle]]
        if n != dernier or chemin == "hasard" or "aucun" in {v["reglage"] for v in vus[cle]}:
            continue
        rng = np.random.default_rng([graine, CHEMINS.index(chemin), 29])
        if not 0 < y[pris[chemin, 100]].sum() < 100:
            continue
        for essai, listes in T.essais(pris[chemin, 100], i, y, moyen, rng).items():
            for k, lot in enumerate(listes):
                ec = ecoutes(e, ze, lot)
                # dans chaque classe, chaque point d'écoute pèse autant ; classes équilibrées
                w = T.M.poids_egaux(ec.point, ec.y) if essai == "points_egaux" else None
                aj = T.Ajusteur(ec, w)
                C = {"fixe": T.C_FIXE, "n": T.c_par_effectif(len(lot)), "nul": T.C_PRESQUE_NUL}
                par_c = aj(tuple(set(C.values())), False)
                notes = juger(juges, {c: par_c[v] for c, v in C.items()})
                diagnostics += [{**base, "chemin": chemin, "ecoutes": n, "essai": essai,
                                 "tirage": k, "appris": len(lot), "positifs": int(y[lot].sum()),
                                 "frein": c, **notes[c]} for c in C]  # fmt: skip
    return pd.DataFrame(reglages), pd.DataFrame(diagnostics)


def apres_coup(nom, complet, z, juges, voisins, part, graine) -> pd.DataFrame:
    """Négatifs pris au hasard, à 100 et à 400 écoutes (fin de PROTOCOLE.md)."""
    e, ze, terrain, meme = preparer(complet, z, voisins, part, graine)
    y, lignes = e.table["y"].to_numpy(), []
    tirages = ecouter(terrain, graine, len(y) / 2, ("melange", "suite_kit"))
    for (chemin, n), t in tirages.items():
        if n not in (100, max(PALIERS)) or not 0 < y[t.pris].sum() < n:
            continue
        rng = np.random.default_rng([graine, n, 31])
        pos, neg = t.pris[y[t.pris] == 1], t.pris[y[t.pris] == 0]
        hasard = t.pris[t.choisis :]
        essais = {
            "complet": [t.pris],
            "neg_hasard": [np.r_[pos, rng.choice(np.flatnonzero(y == 0), len(neg), replace=False)]
                           for _ in range(3)],
            "neg_ecoutes_hasard": [np.r_[pos, hasard[y[hasard] == 0]]],
        }  # fmt: skip
        for essai, lots in essais.items():
            for k, lot in enumerate(lots):
                aj = T.Ajusteur(ecoutes(e, ze, lot))
                tetes = {f: aj((T.C_FIXE,), p)[T.C_FIXE] for f, p in FAMILLES.items()}
                notes = juger([*juges, meme], tetes)
                lignes += [{"terrain": nom, "part": part, "graine": graine, "chemin": chemin,
                            "ecoutes": n, "essai": essai, "tirage": k, "appris": len(lot),
                            "tete": f, **notes[f]} for f in tetes]  # fmt: skip
    return pd.DataFrame(lignes)


def echanges(nom, complet, z, juges, voisins, part, graine) -> pd.DataFrame:
    """Une classe échangée à nombre égal, et deux essais sur les négatifs (fin de PROTOCOLE.md)."""
    e, ze, terrain, meme = preparer(complet, z, voisins, part, graine)
    y, point = e.table["y"].to_numpy(), e.table["point"].to_numpy()
    moyen = np.add.reduceat(e.X, e.debut) / e.nombre[:, None]
    pris = {k: t.pris for k, t in
            ecouter(terrain, graine, len(y) / 2, ("melange", "suite_kit")).items()}  # fmt: skip
    dernier, lignes = max(PALIERS), []
    for chemin in ("melange", "suite_kit"):
        if (chemin, dernier) not in pris or not 0 < y[pris[chemin, 100]].sum() < 100:
            continue
        rng = np.random.default_rng([graine, CHEMINS.index(chemin), 37])
        lots = T.echanges(pris[chemin, 100], pris[chemin, dernier], y, moyen, point, rng)
        for essai, listes in lots.items():
            for k, lot in enumerate(listes):
                tete = T.Ajusteur(ecoutes(e, ze, lot))((T.C_FIXE,), False)[T.C_FIXE]
                lignes.append({"terrain": nom, "part": part, "graine": graine, "chemin": chemin,
                               "essai": essai, "tirage": k, "appris": len(lot),
                               **decrire(y, point, moyen, lot),
                               **juger([*juges, meme], {"tete": tete})["tete"]})  # fmt: skip
    return pd.DataFrame(lignes)


def reserve(nom, complet, z, juges, voisins, part, graine) -> pd.DataFrame:
    """Positifs que le terrain contient et que les écoutes ont trouvés, leur note de Perch, et les
    mêmes nombres d'écoutes tirés au hasard dans chaque classe (fin de PROTOCOLE.md)."""
    e, ze, terrain, meme = preparer(complet, z, voisins, part, graine)
    y, perch = e.table["y"].to_numpy(), e.table["perch"].to_numpy()
    tirages = ecouter(terrain, graine, len(y) / 2, ("melange", "suite_kit"))
    pris = {k: t.pris for k, t in tirages.items()}
    dernier, lignes = max(PALIERS), []
    for chemin in ("melange", "suite_kit"):
        if (chemin, dernier) not in pris or not 0 < y[pris[chemin, 100]].sum() < 100:
            continue
        cent, tous = pris[chemin, 100], pris[chemin, dernier]
        rng = np.random.default_rng([graine, CHEMINS.index(chemin), 41])
        pos1 = cent[y[cent] == 1]
        nouveaux = np.setdiff1d(tous[y[tous] == 1], pos1)
        decrit = {
            "positifs_terrain": int(y.sum()),
            "positifs_100": len(pos1),
            "positifs_dernier": int(y[tous].sum()),
            "note_pos_100": float(np.median(perch[pos1])),
            "note_pos_nouveaux": float(np.median(perch[nouveaux])) if len(nouveaux) else np.nan,
        }
        for essai, lots in T.au_hasard(cent, dernier, y, rng).items():
            for k, lot in enumerate(lots):
                tete = T.Ajusteur(ecoutes(e, ze, lot))((T.C_FIXE,), False)[T.C_FIXE]
                lignes.append({"terrain": nom, "part": part, "graine": graine, "chemin": chemin,
                               "essai": essai, "tirage": k, "appris": len(lot), **decrit,
                               **juger([*juges, meme], {"tete": tete})["tete"]})  # fmt: skip
    return pd.DataFrame(lignes)


def _norme(X: np.ndarray) -> np.ndarray:
    return X / np.linalg.norm(X, axis=1, keepdims=True)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--terrain", required=True, choices=TERRAINS)
    a.add_argument("--repetitions", type=int, default=REPETITIONS)
    a.add_argument("--minutes", type=float, default=9.0)
    a.add_argument("--apres-coup", action="store_true",
                   help="négatifs au hasard à 100 et 400 écoutes, rien d'autre")  # fmt: skip
    a.add_argument("--echanges", action="store_true",
                   help="une classe d'écoutes échangée à nombre égal, rien d'autre")  # fmt: skip
    a.add_argument("--reserve", action="store_true",
                   help="positifs du terrain, classes au hasard, rien d'autre")  # fmt: skip
    a.add_argument("--sortie", type=Path, default=SORTIE)
    o = a.parse_args(argv)
    debut = time.time()
    o.sortie.mkdir(parents=True, exist_ok=True)
    noms = {(p, g): f"{o.terrain}_{p:g}_{g:02d}.parquet"
            for g in range(o.repetitions) for p in S.FREQUENCES}  # fmt: skip
    controle = {"apres_coup": apres_coup} if o.apres_coup else {}
    controle = {"echanges": echanges} if o.echanges else controle
    controle = {"reserve": reserve} if o.reserve else controle
    dossiers = tuple(controle) or ("diagnostics", "reglages")
    for d in dossiers:
        (o.sortie / d).mkdir(exist_ok=True)
    # le dernier dossier est écrit en dernier : il dit si l'essai est complet
    reste = {c: n for c, n in noms.items() if not (o.sortie / dossiers[-1] / n).exists()}
    if reste:
        complet, z, juges, voisins = charger(o.terrain)
        print(f"{o.terrain} : données lues en {time.time() - debut:.0f} s", flush=True)
    fait = len(noms) - len(reste)
    for (part, graine), n in reste.items():
        if time.time() - debut > 60 * o.minutes:
            break
        t0 = time.time()
        essai = (o.terrain, complet, z, juges, voisins, part, graine)
        tables = [f(*essai) for f in controle.values()] or une_repetition(*essai)[::-1]
        for d, t in zip(dossiers, tables, strict=True):
            cible = o.sortie / d / n
            t.to_parquet(cible.with_suffix(".tmp"), index=False)
            cible.with_suffix(".tmp").replace(cible)
        fait += 1
        print(f"{o.terrain} {part:g} n°{graine} : {time.time() - t0:.1f} s", flush=True)
    print(f"{o.terrain} : {fait} sur {len(noms)}", flush=True)
    return 0 if fait == len(noms) else 3


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
