"""Étape 2 : les quatre candidats contre Perch nu, une publication tenue à l'écart à la fois, et
les contrôles qui disent pourquoi la logistique perd. Règles : PROTOCOLE.md.

    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_etude.py --projet Gunshot
    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_etude.py --choix-seul
    uv run --no-sync python scripts/tete_partant_de_perch/tete_perch_etude.py --bilan

Écrit dans rapports/swarm-janvier/tete-partant-de-perch/ : `scores_<Projet>.parquet` (un score par
fichier et par candidat), `reglages_<Projet>.json`, `grille_<Projet>.csv`, `controles_<Projet>.csv`,
`cosinus_<Projet>.csv`, `recalage_<Projet>.csv` ; `--choix-seul` (tirs, avec reprise) :
`controle_choix_Gunshot.csv`, le choix par publication sans élargir la grille ; `--bilan` :
`ap.csv`, `comparaisons.csv`.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass

import numpy as np
import pandas as pd
import tete_perch_donnees as D
import tete_perch_modele as M
from inj_analyser import unites_de_tirage

P = D.P
CANDIDATS = ("logistique", "direction", "decalage", "melange")
LAMBDAS = tuple(round(0.1 * i, 1) for i in range(11))
LIBRES = {"logistique": None, "direction": "g", "decalage": "z"}
TIRAGES = 10_000
C_KIT = (1e-3, 1e-2, 1e-1, 1.0, 10.0)  # head.C_grid de config/default.yaml
PERTE_TOLEREE = 0.02
ENTIERS = ("savane",)  # moins de cinq points, mais jamais partagés ni tirés fichier par fichier


# --- Petits outils --------------------------------------------------------------------------------


def unites(e: pd.DataFrame) -> pd.Series:
    """Point d'écoute de chaque fichier. La savane n'en a que cinq : deux séances de tir (appareils
    à 10 et 50 m, puis à 150 et 350 m), toutes armes réunies, et trois dates d'orage
    (`scripts/signal_tirs/PROTOCOLE.md`, 2 janvier 2027)."""
    out = e["point"].copy()
    noms = out[e["jeu"] == "savane"].str.split("/").str[1]
    tirs = e["y"].loc[noms.index] == 1
    m = noms[tirs].str.extract(r"^(.*?)-?(\d+)m$")
    date = noms[~tirs].str.extract(r"(\d+oct)")[0]
    if m.isna().any(axis=None) or date.isna().any():
        raise ValueError("savane : distance ou date illisible dans le nom d'un point")
    lots = "seance/" + m[0] + np.where(m[1].astype(int) < 100, "/pres", "/loin")
    out.loc[lots.index] = "savane/" + unites_de_tirage(lots)
    out.loc[date.index] = "savane/orage/" + date
    return out


def par_fichier(f: pd.DataFrame, lignes: np.ndarray, s: np.ndarray) -> pd.Series:
    """Le score d'un fichier est le plus haut de ses fenêtres."""
    return pd.Series(s, index=f["recording_id"].to_numpy()[lignes]).groupby(level=0).max()


def ap_par_jeu(s: pd.Series, e: pd.DataFrame) -> dict[str, float]:
    g = e.loc[s.index]
    return {j: P.C.ap(h["y"].to_numpy(), s.loc[h.index].to_numpy()) for j, h in g.groupby("jeu")}


def principale(aps: dict[str, float]) -> float:
    """Moyenne des jeux d'une publication, puis des publications."""
    t = pd.Series(aps)
    return float(t.groupby([P.source_de(j) for j in t.index]).mean().mean())


def grille(famille: str) -> tuple[float, ...]:
    return M.GRILLE if LIBRES[famille] is None else (0.0, *M.GRILLE)


# --- Un apprentissage, toute la grille ------------------------------------------------------------


@dataclass
class Donnees:
    f: pd.DataFrame
    X: np.ndarray
    libres: dict[str, np.ndarray]  # « z » (logit) et « g » (classe sur l'embedding moyen)
    e: pd.DataFrame
    axes: np.ndarray  # rotation commune, pour la vitesse

    @property
    def y(self) -> np.ndarray:
        return self.f["y"].to_numpy()


def charger(projet: str) -> Donnees:
    f, X, z, e = D.charger(projet)
    return Donnees(
        f, X, {"z": z, "g": D.classe_sur_moyenne(D.tete_de_perch(projet)[1], X)}, e, M.rotation(X)
    )


def scores_grille(
    d: Donnees, appris: np.ndarray, notes: np.ndarray
) -> tuple[dict[tuple[str, float], np.ndarray], dict[str, float]]:
    """{(famille, C) : score par fenêtre notée} et le recalage {a, b} de z dans son unité."""
    y = d.y[appris]
    p = M.poids_egaux(d.f["jeu"].to_numpy()[appris], y)
    rep = M.repere(d.X[appris], *M.moments(d.X[appris], p), d.axes)
    R, Rn = rep(d.X[appris]), rep(d.X[notes])
    out, recalage = {}, {}
    for famille, nom in LIBRES.items():
        u = un = None
        if nom is not None:
            m, e = M.moments(d.libres[nom][appris][:, None], p)
            u, un = ((d.libres[nom][k] - m[0]) / e[0] for k in (appris, notes))
        for C in grille(famille):
            tete = M.ajuster(R, y, p, C, u)
            out[famille, C] = tete.score(Rn, un)
            if famille == "decalage" and C == 0:
                a = tete.a / float(e[0])
                recalage = {"a": a, "b": tete.b - a * float(m[0])}
    return out, recalage


# --- Choix des réglages à l'intérieur de l'apprentissage ------------------------------------------


def tours_internes(d: Donnees, tous: dict, ecarte: str, appris: np.ndarray) -> list[tuple]:
    """[(appris, notés)] : les tours « deux publications écartées » qui contiennent `ecarte`, et où
    seule l'autre est notée. Moins de trois publications : cinq paquets de points."""
    src = d.f["source"].to_numpy()
    out = []
    for nom, (a, n) in tous.items():
        paire = nom.removeprefix("ecarte=").split(",")
        if ecarte in paire:
            out.append((a, n[src[n] != ecarte]))
    if out:
        return out
    from kit.evaluation.evaluate import fold_assignment

    paquet = fold_assignment(d.f["point"].to_numpy()[appris], d.y[appris], 5, P.SEED)
    k = d.f["point"].iloc[appris].map(paquet).to_numpy()
    note = d.f["jeu"].map(d.e.groupby("jeu")["note"].first()).to_numpy()[appris]
    return [(appris[k != i], appris[(k == i) & note]) for i in sorted(set(k))]


def ecart_type_interne(s: pd.Series, e: pd.DataFrame) -> float:
    """Écart-type d'un score par fichier à l'intérieur des jeux, moyenné entre les jeux."""
    return float(s.groupby(e["jeu"].loc[s.index]).std().mean())


def meilleur(notes: dict) -> float:
    """Réglage à la plus haute AP interne ; à égalité, le plus petit."""
    return max(sorted(notes), key=lambda c: round(notes[c], 6))


def etudier(projet: str) -> None:
    d = charger(projet)
    paires = P.voisins(projet)
    externes = P.tours(d.f, d.e, "jeu", paires)
    doubles = P.tours(d.f, d.e, "imbrique", paires)
    z = d.libres["z"]
    memoire: dict[tuple, dict] = {}  # un tour double sert à deux tours externes
    scores, reglages, lignes_grille, recalages = [], {}, [], []
    for nom, (appris, notes) in externes.items():
        ecarte = nom.removeprefix("ecarte=")
        internes = []  # [(lignes notées, {réglage : score})]
        for a, n in tours_internes(d, doubles, ecarte, appris):
            if len(set(d.y[a])) < 2 or not len(n):
                continue
            cle = (len(a), int(a.sum()))
            tout = np.flatnonzero(d.f["jeu"].map(d.e.groupby("jeu")["note"].first()).to_numpy())
            if cle not in memoire:
                memoire[cle] = scores_grille(d, a, np.setdiff1d(tout, a))[0]
                memoire[cle]["lignes"] = np.setdiff1d(tout, a)
            ou = np.searchsorted(memoire[cle]["lignes"], n)
            internes.append((n, {c: s[ou] for c, s in memoire[cle].items() if c != "lignes"}))

        par_paquets = len(P.sources_notees(d.e)) < 3

        def ap_interne(serie: list[tuple[np.ndarray, np.ndarray]], ensemble=par_paquets) -> float:
            """AP moyenne des publications notées à l'intérieur ; par paquets de points, les
            paquets sont réunis d'abord (un paquet peut n'avoir aucun positif)."""
            fichiers = [par_fichier(d.f, n, s) for n, s in serie]
            if ensemble:
                return principale(ap_par_jeu(pd.concat(fichiers), d.e))
            return float(np.mean([principale(ap_par_jeu(s, d.e)) for s in fichiers]))

        final, recalage = scores_grille(d, appris, notes)
        choisis = {}
        for famille in LIBRES:
            ap = {C: ap_interne([(n, s[famille, C]) for n, s in internes]) for C in grille(famille)}
            choisis[famille] = meilleur(ap)
            for C, v in ap.items():
                dehors = principale(ap_par_jeu(par_fichier(d.f, notes, final[famille, C]), d.e))
                lignes_grille.append({"tour": ecarte, "famille": famille, "C": C, "ap_interne": v,
                                      "ap_ecarte": dehors,
                                      "choisi": C == choisis[famille]})  # fmt: skip
        # mélange : chaque terme ramené à son écart-type dans les jeux d'apprentissage
        C = choisis["logistique"]
        h = [par_fichier(d.f, n, s["logistique", C]) for n, s in internes]
        e_h = float(np.mean([ecart_type_interne(s, d.e) for s in h]))
        vus = np.unique(np.concatenate([n for n, _ in internes]))
        e_z = ecart_type_interne(par_fichier(d.f, vus, z[vus]), d.e)

        def melanger(lam: float, lignes, tete, e_z=e_z, e_h=e_h) -> np.ndarray:
            return (1 - lam) * z[lignes] / e_z + lam * tete / e_h

        ap = {lam: ap_interne([(n, melanger(lam, n, s["logistique", C])) for n, s in internes])
              for lam in LAMBDAS}  # fmt: skip
        choisis["melange"] = meilleur(ap)
        reglages[ecarte] = choisis
        gagnants = {"perch": z[notes], "g": d.libres["g"][notes]}
        gagnants |= {k: final[k, choisis[k]] for k in LIBRES}
        gagnants["melange"] = melanger(choisis["melange"], notes, final["logistique", C])
        t = pd.DataFrame({k: par_fichier(d.f, notes, s) for k, s in gagnants.items()})
        scores.append(t.assign(tour=ecarte))
        recalages += juger_recalage(d, appris, notes, recalage, ecarte)
        print(f"{projet}, sans {ecarte} : {choisis}", flush=True)
    t = pd.concat(scores)
    t.index.name = "recording_id"
    t.join(d.e[["jeu", "y"]]).to_parquet(D.SORTIE / f"scores_{projet}.parquet")
    (D.SORTIE / f"reglages_{projet}.json").write_text(json.dumps(reglages, indent=1), "utf-8")
    ecrire(pd.DataFrame(lignes_grille), f"grille_{projet}.csv")
    ecrire(pd.DataFrame(recalages), f"recalage_{projet}.csv")
    controler(projet, d, externes)


def juger_recalage(d: Donnees, appris, notes, recalage: dict, tour: str) -> list[dict]:
    """Perte logistique de z brute et recalée, et fausses alertes au seuil appris (10 %)."""
    z = d.libres["z"]
    dedans, dehors = (par_fichier(d.f, k, z[k]) for k in (appris, notes))
    e = d.e
    seuil = np.mean([dedans[(e["jeu"].loc[dedans.index] == j) & (e["y"].loc[dedans.index] == 0)]
                     .quantile(0.9) for j in sorted(set(e["jeu"].loc[dedans.index]))
                     if ((e["jeu"] == j) & (e["y"] == 0)).any()])  # fmt: skip
    out = []
    for j, g in dehors.groupby(e["jeu"].loc[dehors.index]):
        y = e["y"].loc[g.index].to_numpy()
        out.append({"tour": tour, "jeu": j, **recalage, "perte_brute": M.perte_logistique(y, g),
                    "perte_recalee": M.perte_logistique(y, recalage["a"] * g + recalage["b"]),
                    "fausses_alertes": float((g[y == 0] > seuil).mean()),
                    "rappel": float((g[y == 1] > seuil).mean())})  # fmt: skip
    return out


# --- Pourquoi la logistique perd ------------------------------------------------------------------


def controler(projet: str, d: Donnees, externes: dict) -> None:
    from kit.evaluation.evaluate import fold_assignment

    lignes = []
    src, jeu = d.f["source"].to_numpy(), d.f["jeu"].to_numpy()
    vrais = unites(d.e)
    point = d.f["recording_id"].map(vrais).to_numpy()
    tous = np.arange(len(d.f))

    def apprendre(a, n, C, poids) -> np.ndarray:
        """Scores (n × C) d'une logistique, comme celle du kit : réduction sans poids."""
        rep = M.repere(d.X[a], *M.moments(d.X[a]), d.axes)
        R, Rn = rep(d.X[a]), rep(d.X[n])
        return np.column_stack([M.ajuster(R, d.y[a], poids(a), c).score(Rn) for c in C])

    def classes(a):
        return M.poids_classes(d.y[a])

    def egaux(a):
        return M.poids_egaux(jeu[a], d.y[a])

    def noter(nom, n, s, C=np.nan) -> None:
        for j, v in ap_par_jeu(par_fichier(d.f, n, s), d.e).items():
            lignes.append({"controle": nom, "jeu": j, "ap": v, "C": C})

    larges = tuple(sorted({*M.GRILLE, *C_KIT}))
    for nom, (_, notes) in externes.items():
        ecarte = nom.removeprefix("ecarte=")
        a = tous[src != ecarte]
        noter("perch", notes, d.libres["z"][notes])
        noter("g", notes, d.libres["g"][notes])
        if projet == "Rain":  # contrôle 1 : trop long ici (PROTOCOLE.md, « Changements »)
            continue
        fin = apprendre(a, notes, larges, classes)
        # par points, comme le kit : AP par fenêtre, moyenne des paquets
        paquet = fold_assignment(point[a], d.y[a], 5, P.SEED)
        k = pd.Series(point[a]).map(paquet).to_numpy()
        plis = []
        for i in sorted(set(k)):
            dedans, dehors = a[k != i], a[k == i]
            if len(set(d.y[dehors])) == 2 and len(set(d.y[dedans])) == 2:
                s = apprendre(dedans, dehors, larges, classes)
                plis.append([P.C.ap(d.y[dehors], s[:, c]) for c in range(len(larges))])
        par_point = dict(zip(larges, np.mean(plis, axis=0), strict=True))
        autres = [s for s in P.sources_notees(d.e) if s != ecarte]
        pub = {"classes": np.zeros(len(larges)), "egaux": np.zeros(len(larges))}
        if len(autres) >= 2:
            note = d.f["jeu"].map(d.e.groupby("jeu")["note"].first()).to_numpy()
            for b in autres:
                dedans, dehors = a[src[a] != b], a[(src[a] == b) & note[a]]
                for cle, poids in (("classes", classes), ("egaux", egaux)):
                    s = apprendre(dedans, dehors, larges, poids)
                    pub[cle] += [principale(ap_par_jeu(par_fichier(d.f, dehors, s[:, c]), d.e))
                                 for c in range(len(larges))]  # fmt: skip
        for etape, notes_c, s in (
            ("1 kit", {c: par_point[c] for c in C_KIT}, fin),
            ("2 grille élargie", par_point, fin),
            ("3 choix par publication", dict(zip(larges, pub["classes"], strict=True)), fin),
            ("4 jeux à poids égal", dict(zip(larges, pub["egaux"], strict=True)), None),
        ):
            if etape[0] in "34" and len(autres) < 2:
                continue
            C = meilleur(notes_c)
            if s is None:
                s = apprendre(a, notes, larges, egaux)
            noter(etape, notes, s[:, larges.index(C)], C)
        print(f"contrôle 1, sans {ecarte} : fait", flush=True)

    directions = {}
    for j in sorted(d.e.loc[d.e["note"], "jeu"].unique()):
        ici = tous[jeu == j]
        groupe = d.f["recording_id"].to_numpy() if vrais[d.e["jeu"] == j].nunique() < 5 \
            else point  # fmt: skip
        paquet = fold_assignment(groupe[ici], d.y[ici], 5, P.SEED)
        k = pd.Series(groupe[ici]).map(paquet).to_numpy()
        s = np.full(len(ici), np.nan)
        for i in sorted(set(k)):
            dedans = ici[k != i]
            if len(set(d.y[dedans])) == 2:
                s[k == i] = apprendre(dedans, ici[k == i], (1e-3,), classes)[:, 0]
        bons = ~np.isnan(s)
        noter("dans le jeu", ici[bons], s[bons], 1e-3)
        # directions comparées dans un même espace : réduction sur tous les jeux, à poids égal
        directions[j] = ici
    mo, ec = M.moments(d.X, M.poids_egaux(jeu, d.y))
    vecteurs = {}
    for j, ici in directions.items():
        rep = M.repere(d.X[ici], mo, ec, d.axes)
        vecteurs[j] = rep.axes @ M.ajuster(rep(d.X[ici]), d.y[ici], classes(ici), 1e-3).w
    tete = D.tete_de_perch(projet)[1]
    if len(tete.noms) == 1:  # la plus haute de plusieurs classes n'a pas une seule direction
        vecteurs["perch"] = (tete.protos @ tete.poids[0]) * ec
    V = np.stack([v / np.linalg.norm(v) for v in vecteurs.values()])
    ecrire(pd.DataFrame(V @ V.T, index=list(vecteurs), columns=list(vecteurs)).reset_index(),
           f"cosinus_{projet}.csv")  # fmt: skip
    ecrire(pd.DataFrame(lignes), f"controles_{projet}.csv")


def controler_choix(projet: str = "Gunshot") -> None:
    """La case qui manque au contrôle 1 : C choisi en écartant une publication à la fois, mais dans
    la grille du kit. Un tour déjà écrit est sauté."""
    chemin = D.SORTIE / f"controle_choix_{projet}.csv"
    fait = pd.read_csv(chemin) if chemin.exists() else pd.DataFrame({"jeu": []})
    d = charger(projet)
    src = d.f["source"].to_numpy()
    note = d.f["jeu"].map(d.e.groupby("jeu")["note"].first()).to_numpy()

    def aps(appris: np.ndarray, notes: np.ndarray) -> list[dict[str, float]]:
        rep = M.repere(d.X[appris], *M.moments(d.X[appris]), d.axes)
        R, Rn, p = rep(d.X[appris]), rep(d.X[notes]), M.poids_classes(d.y[appris])
        return [ap_par_jeu(par_fichier(d.f, notes, M.ajuster(R, d.y[appris], p, c).score(Rn)), d.e)
                for c in C_KIT]  # fmt: skip

    sources = P.sources_notees(d.e)
    for ecarte in sources:
        jeux = set(d.e.loc[(d.e["source"] == ecarte) & d.e["note"], "jeu"])
        if jeux <= set(fait["jeu"]):
            continue
        a = np.flatnonzero(src != ecarte)
        interne = np.mean([[principale(v) for v in aps(a[src[a] != b], a[(src[a] == b) & note[a]])]
                           for b in sources if b != ecarte], axis=0)  # fmt: skip
        choisi = meilleur(dict(zip(C_KIT, interne, strict=True)))
        dehors = aps(a, np.flatnonzero((src == ecarte) & note))
        lignes = [{"jeu": j, "C": c, "ap_interne": i, "ap": v[j], "choisi": c == choisi}
                  for c, i, v in zip(C_KIT, interne, dehors, strict=True) for j in v]  # fmt: skip
        fait = pd.concat([fait, pd.DataFrame(lignes)], ignore_index=True)
        ecrire(fait, chemin.name)
        print(f"choix par publication, grille du kit, sans {ecarte} : C = {choisi:g}", flush=True)
    print(fait.round(3).to_string())


# --- Bilan ----------------------------------------------------------------------------------------


def ecrire(t: pd.DataFrame, nom: str) -> None:
    t.to_csv(D.SORTIE / nom, index=False)


def tirages(e: pd.DataFrame, n: int, graine: int = P.SEED):
    """`tirer` du banc, sur les unités de cette étude. Sous cinq points, `tirer` tire les fichiers
    un à un ; pour un jeu de `ENTIERS`, on tire à la place ses points, même s'il y en a deux."""
    import analyser_projets as A

    u = unites(e)
    t = A.tirer(e.assign(point=u), n, graine)
    fois, unite, debut = [t.fois], t.unite.copy(), t.fois.shape[1]
    rng = np.random.default_rng([graine, 1])
    for j in ENTIERS:
        for c in (0, 1):
            ici = np.flatnonzero((e["jeu"] == j) & (e["y"] == c))
            if len(ici):
                code, noms = pd.factorize(u.iloc[ici], sort=True)
                k = len(noms)
                unite[ici] = debut + code
                fois.append(rng.multinomial(k, np.full(k, 1 / k), size=n).astype(np.uint8))
                debut += k
    return A.Tirages(np.hstack(fois), unite)


def bilan(projets: tuple[str, ...] = P.PROJETS, n: int = TIRAGES) -> None:
    import analyser_projets as A

    from kit.evaluation.evaluate import bootstrap_p, with_holm

    aps, ecarts = [], []
    for projet in projets:
        t = pd.read_parquet(D.SORTIE / f"scores_{projet}.parquet")
        e = P.fichiers(projet)
        e = e[e["note"]]
        t = t.loc[e.index]
        jeux = sorted(set(e["jeu"]))
        y, jeu = e["y"].to_numpy(), e["jeu"].to_numpy()
        tir = tirages(e, n)
        tires, points = {}, {}
        for c in ("perch", "g", *CANDIDATS):
            points[c] = ap_par_jeu(t[c], e)
            tires[c] = A.principale(A.ap_tirees(y, t[c].to_numpy(), jeu, jeux, tir), jeux)
            bas, haut = np.nanquantile(tires[c], [0.025, 0.975])
            aps.append({"projet": projet, "candidat": c, "ap": principale(points[c]), "bas": bas,
                        "haut": haut, **points[c]})  # fmt: skip
        for c in CANDIDATS:
            diff = tires[c] - tires["perch"]
            par_jeu = {j: points[c][j] - points["perch"][j] for j in jeux}
            bas, haut = np.nanquantile(diff, [0.025, 0.975])
            ecarts.append({"projet": projet, "candidat": c,
                           "ecart": principale(points[c]) - principale(points["perch"]),
                           "bas": bas, "haut": haut, "pire_jeu": min(par_jeu, key=par_jeu.get),
                           "ecart_pire_jeu": min(par_jeu.values()),
                           # Kwata : décrit, hors de la famille
                           "p": np.nan if projet == "Kwata" else bootstrap_p(diff)})  # fmt: skip
    c = with_holm(pd.DataFrame(ecarts))
    c["propose"] = (c["ecart"] > 0) & c["significant_holm"] & (c["ecart_pire_jeu"]
                                                               >= -PERTE_TOLEREE)  # fmt: skip
    ecrire(pd.DataFrame(aps), "ap.csv")
    ecrire(c, "comparaisons.csv")
    print(pd.DataFrame(aps).round(3).to_string(), "\n", c.round(4).to_string())


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    a.add_argument("--projet", choices=P.PROJETS)
    a.add_argument("--choix-seul", action="store_true")
    a.add_argument("--bilan", action="store_true")
    o = a.parse_args()
    P.console_utf8()
    if o.projet:
        etudier(P.choisir(o.projet))
    if o.choix_seul:
        controler_choix(P.choisir("Gunshot"))
    if o.bilan:
        bilan()


if __name__ == "__main__":
    main()
