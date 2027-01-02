"""Tableaux et figures du plan de pose, à partir de `resultats/bruit_par_heure.csv`.

    uv run --no-sync python scripts/plan_suivi_grenouilles/calculer.py

Écrit dans resultats/ (CSV) et figures/ (PNG). Dure environ une minute.
"""

from __future__ import annotations

import itertools
from dataclasses import replace
from functools import cache
from pathlib import Path

import matplotlib
import modele as M
import numpy as np
import pandas as pd
from scipy.optimize import brentq

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ICI = Path(__file__).resolve().parent
SORTIE, FIGURES = ICI / "resultats", ICI / "figures"
ANOMA = ("surinamensis", "degranvillei", "dewynteri")
NOMS = {"surinamensis": "A. surinamensis", "degranvillei": "A. degranvillei",
        "dewynteri": "A. dewynteri", "espedeus": "P. espedeus"}  # fmt: skip
CENTILE = {"défavorable": "p75", "central": "p50", "favorable": "p25"}
COULEURS = {"défavorable": "#c2571a", "central": "#257de0", "favorable": "#2c8a57"}
DISTANCE_EAU = 5.0  # pose conseillée, m
DISTANCES_ABSENCE = (3, 5, 10, 15)  # micro à l'eau, m, pour juger un silence
LECTURE = (1, 60)  # une minute lue par heure
POSE = {"points": 8, "jours": 10, "poses": 2}  # pose conseillée
JOUR = ((5, 19),)
MOIS_FORT = 2
PROGRAMMES = {  # plages, durée, période (minutes)
    "jour et nuit, sans arrêt": (((0, 24),), 60, 60),
    "5 h-19 h, sans arrêt": (JOUR, 60, 60),
    "5 h-19 h, 2 min sur 10": (JOUR, 2, 10),
    "5 h-19 h, 2 min sur 30": (JOUR, 2, 30),
    "ciblé 6 h-9 h et 15 h-17 h, sans arrêt": (((6, 9), (15, 17)), 60, 60),
}


def bruit_scenario(bruit: pd.DataFrame, espece: str, nom: str) -> float:
    b = bruit[(bruit.espece == espece) & bruit.heure.between(6, 17)]
    return float(b[CENTILE[nom]].mean())


def a_portee(bruit, espece, nom, distance_eau=DISTANCE_EAU) -> float:
    s = M.scenario(espece, nom)
    r = M.portee(s.niveau_db, bruit_scenario(bruit, espece, nom), M.CENTRES[espece])
    return M.chance_male_a_portee(s.males_100m, M.berge_entendue(r, distance_eau))


@cache
def silence_moyen(s: M.Scenario, duree: float = LECTURE[0], periode: float = LECTURE[1]) -> float:
    """Jour de chant sans rien remarquer, de 5 h à 19 h. L'horaire vrai est inconnu : moyenne des
    trois horaires essayés."""
    debuts = M.debuts(JOUR, duree, periode)
    return float(np.mean([M.silence_du_jour(debuts, duree, h, s) for h in M.FORTES]))


def chance(bruit, espece, nom, points, jours, mois=MOIS_FORT, poses=1,
           pluie=None) -> float:
    s = M.scenario(espece, nom)
    u = silence_moyen(s)
    q = M.chance_jour_de_chant(mois, s, pluie)
    return 1 - M.chance_de_manquer(points, jours, a_portee(bruit, espece, nom), u, q, s, poses)


def table_portee(bruit) -> pd.DataFrame:
    lignes = []
    for e, n in itertools.product(ANOMA, M.SCENARIOS):
        s, b = M.scenario(e, n), bruit_scenario(bruit, e, n)
        r = M.portee(s.niveau_db, b, M.CENTRES[e])
        lignes.append({"espece": e, "scenario": n, "bruit_db": round(b, 1),
                       "portee_m": round(r, 1),
                       "portee_compteur_m": round(M.portee(s.niveau_db, b, M.CENTRES[e], 10), 1),
                       "berge_m": round(M.berge_entendue(r, DISTANCE_EAU), 1),
                       "male_a_portee": round(a_portee(bruit, e, n), 3)})  # fmt: skip
    return pd.DataFrame(lignes)


def chance_si_berge(espece: str, berge_m: float, points=POSE["points"], jours=POSE["jours"],
                    poses=POSE["poses"]) -> float:
    """Chance d'entendre l'espèce, tout au cas central sauf la berge entendue par chaque point."""
    s = M.scenario(espece, "central")
    return 1 - M.chance_de_manquer(points, jours, M.chance_male_a_portee(s.males_100m, berge_m),
                                   silence_moyen(s), M.chance_jour_de_chant(MOIS_FORT, s), s,
                                   poses)  # fmt: skip


def table_ruisseau(bruit) -> pd.DataFrame:
    """Berge à portée selon la distance du micro à l'eau, le bruit de la forêt (nom du scénario) et
    le niveau du chant ; chance de la pose conseillée, mâles, jours et heures au cas central."""
    lignes = []
    for e, niveau, foret, (eau, db), x in itertools.product(
        ANOMA, (60, 70), M.SCENARIOS, M.EAU.items(), (1, 2, 3, 5, 10, 15, 20, 30)
    ):
        fond = M.bruit_total(bruit_scenario(bruit, e, foret), db, x)
        r = M.portee(niveau, fond, M.CENTRES[e])
        berge = M.berge_entendue(r, x)
        lignes.append({"espece": e, "niveau_du_chant_db": niveau, "bruit_foret": foret,
                       "eau": eau, "distance_eau_m": x, "bruit_db": round(fond, 1),
                       "portee_m": round(r, 1), "berge_m": round(berge, 1),
                       "chance": round(chance_si_berge(e, berge), 3)})  # fmt: skip
    return pd.DataFrame(lignes)


def table_chances(bruit) -> pd.DataFrame:
    lignes = []
    for e, n, k, j, p in itertools.product(
        ANOMA, M.SCENARIOS, (1, 4, 8, 12, 20), (1, 3, 7, 10, 14, 21), (1, 2, 3)
    ):
        lignes.append({"espece": e, "scenario": n, "points": k, "jours": j, "poses": p,
                       "chance": round(chance(bruit, e, n, k, j, poses=p), 3)})  # fmt: skip
    return pd.DataFrame(lignes)


def table_saison(bruit) -> pd.DataFrame:
    lignes = []
    for e, n, m in itertools.product(ANOMA, M.SCENARIOS, range(1, 13)):
        ligne = {"espece": e, "scenario": n, "mois": m,
                 "chance": round(chance(bruit, e, n, 8, 10, m), 3)}
        for nom, pluie in (("si_pluie", True), ("sans_pluie", False)):
            ligne[nom] = round(chance(bruit, e, n, 8, 10, m, pluie=pluie), 3)
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def table_sensibilite(bruit, espece="degranvillei") -> pd.DataFrame:
    """Pose conseillée, cas central, une seule hypothèse changée à la fois."""
    def calcul(s, fond, x=DISTANCE_EAU):
        r = M.portee(s.niveau_db, fond, M.CENTRES[espece])
        pres = M.chance_male_a_portee(s.males_100m, M.berge_entendue(r, x))
        q = M.chance_jour_de_chant(MOIS_FORT, s)
        return 1 - M.chance_de_manquer(POSE["points"], POSE["jours"], pres, silence_moyen(s), q,
                                       s, POSE["poses"])  # fmt: skip

    base, fond = M.scenario(espece, "central"), bruit_scenario(bruit, espece, "central")
    lignes = []
    for n in ("défavorable", "favorable"):
        autre = M.scenario(espece, n)
        for champ in ("niveau_db", "males_100m", "jour_pluie", "activite"):
            s = replace(base, **{champ: getattr(autre, champ)})
            lignes.append({"change": champ, "vers": n, "chance": round(calcul(s, fond), 3)})
        f = bruit_scenario(bruit, espece, n)
        lignes.append({"change": "bruit_db", "vers": n, "chance": round(calcul(base, f), 3)})
        s = replace(base, jour_pluie=autre.jour_pluie, activite=autre.activite)
        lignes.append({"change": "jours et heures", "vers": n,
                       "chance": round(calcul(s, fond), 3)})  # fmt: skip
        s = replace(base, niveau_db=autre.niveau_db)
        lignes.append({"change": "niveau et bruit", "vers": n, "chance": round(calcul(s, f), 3)})
    lignes.append({"change": "rien", "vers": "central", "chance": round(calcul(base, fond), 3)})
    return pd.DataFrame(lignes)


def densite_exclue(portee_m: float, points: int, temps: str, jours: int = POSE["jours"],
                   poses: int = POSE["poses"], seuil: float = 0.95,
                   distance_eau: float = DISTANCE_EAU) -> float:
    """Mâles chanteurs par 100 m de crique qu'un silence complet permet d'exclure à 95 % ; infini
    si la pose est trop courte ou si le micro n'entend pas la berge, quel que soit leur nombre."""
    s = M.SCENARIOS[temps]
    u, q = silence_moyen(s), M.chance_jour_de_chant(MOIS_FORT, s)
    berge = M.berge_entendue(portee_m, distance_eau)

    def ecart(densite):
        pres = M.chance_male_a_portee(densite, berge)
        return 1 - M.chance_de_manquer(points, jours, pres, u, q, s, poses) - seuil

    return float(brentq(ecart, 1e-4, 1e4)) if ecart(1e4) > 0 else float("inf")


def table_portee_seule() -> pd.DataFrame:
    """Huit points, cas central : seule la portée change, tout le reste demeure."""
    lignes = []
    for e, r, (j, p) in itertools.product(ANOMA, (4, 10, 20, 30, 40), ((10, 2), (14, 3))):
        c = chance_si_berge(e, M.berge_entendue(r, DISTANCE_EAU), jours=j, poses=p)
        lignes.append({"espece": e, "portee_m": r, "jours_par_pose": j, "poses": p,
                       "chance": round(c, 3)})  # fmt: skip
    return pd.DataFrame(lignes)


def points_pour_conclure(portee_m: float, densite: float, jours: int = 14, poses: int = 3,
                         temps: str = "défavorable",
                         distance_eau: float = DISTANCE_EAU) -> int | None:
    """Plus petit nombre de points, sans berge commune, dont le silence exclut cette densité à
    95 % ; None si le micro n'entend pas la berge."""
    berge = M.berge_entendue(portee_m, distance_eau)
    if berge == 0:
        return None
    s = M.SCENARIOS[temps]
    u, q = silence_moyen(s), M.chance_jour_de_chant(MOIS_FORT, s)
    pres = M.chance_male_a_portee(densite, berge)
    return next(k for k in range(1, 1000)
                if M.chance_de_manquer(k, jours, pres, u, q, s, poses) <= 0.05)  # fmt: skip


def table_points() -> pd.DataFrame:
    """Points nécessaires selon la portée lue avec un son à 70 dB, le niveau admis du chant et la
    distance du micro à l'eau. Case vide : berge hors de portée, aucun nombre ne suffit."""
    lignes = []
    for r, niveau, x, d in itertools.product(
        (10, 20, 40), (60, 70), DISTANCES_ABSENCE, (0.5, 1.0)
    ):
        vraie = M.portee_corrigee(r, 70, niveau)
        lignes.append({"portee_du_son_m": r, "niveau_du_chant_db": niveau,
                       "portee_du_chant_m": round(vraie, 1), "distance_eau_m": x,
                       "berge_par_point_m": round(M.berge_entendue(vraie, x), 1),
                       "males_100m_a_exclure": d,
                       "points": points_pour_conclure(vraie, d, distance_eau=x)})  # fmt: skip
    return pd.DataFrame(lignes).astype({"points": "Int64"})


def table_densite() -> pd.DataFrame:
    return pd.DataFrame([
        {"distance_eau_m": x, "portee_m": r, "berge_par_point_m": round(M.berge_entendue(r, x), 1),
         "points": k, "jours_par_pose": j, "poses": p, "jours_et_heures": t,
         "males_100m_exclus": round(densite_exclue(r, k, t, j, p, distance_eau=x), 2)}
        for x, r, k, (j, p), t in itertools.product(
            DISTANCES_ABSENCE, (5, 10, 20, 40), (4, 8, 12, 20), ((10, 1), (10, 2), (14, 3)),
            ("défavorable", "central"))
    ])  # fmt: skip


def table_programmes() -> pd.DataFrame:
    """Un jour de chant, mâle à portée, scénario central : chance d'attraper un chant, en lisant
    tout ou 30 minutes par jour prises à intervalle régulier dans ce qui est enregistré."""
    s, lignes = M.SCENARIOS["central"], []
    for nom, (plages, duree, periode) in PROGRAMMES.items():
        heures = sum(b - a for a, b in plages) * duree / periode
        tout = M.debuts(plages, duree, periode)
        fichiers = M.debuts(plages, 1, 1) if duree == periode else np.concatenate(
            [tout + i for i in range(duree)])  # fmt: skip
        fichiers = np.sort(fichiers)
        pris = fichiers[np.unique(np.linspace(0, len(fichiers) - 1, 30).round().astype(int))]
        ligne = {"programme": nom, "heures_par_jour": round(heures, 2)}
        for h in M.FORTES:
            ligne[f"tout_lu, {h}"] = round(1 - M.silence_du_jour(tout, duree, h, s), 3)
            ligne[f"30_min_lues, {h}"] = round(1 - M.silence_du_jour(pris, 1, h, s), 3)
        ligne["go_par_jour"] = round(M.go_par_jour(heures), 2)
        ligne |= {k: round(v, 1) for k, v in M.autonomie_jours(heures).items()}
        lignes.append(ligne)
    return pd.DataFrame(lignes)


def table_espedeus() -> pd.DataFrame:
    """Deux chances : jours communs à tous les points (prudent), ou tirés à part à chaque point."""
    cas = {"comme l'étude": (1.0, 0.1), "dix fois moins de mâles": (0.1, 0.1),
           "dix fois moins de mâles, jours très liés": (0.1, 0.3),
           "trente fois moins de mâles": (1 / 30, 0.3)}  # fmt: skip
    lignes = []
    for (nom, (rare, rho)), (quand, kw), j, mois in itertools.product(
        cas.items(), {"soir": {"matin": False}, "matin": {"soir": False}, "soir et matin": {}}
        .items(), (1, 2, 3, 5, 7, 10, 14), ("janvier-avril", "novembre, décembre, mai")
    ):  # fmt: skip
        saison = 1.0 if mois == "janvier-avril" else 0.5
        for k, p in itertools.product((1, 3, 5), (1, 2)):
            commun, a_part = (
                round(1 - M.manque_espedeus(k, j, rarete=rare, correlation=rho, saison=saison,
                                            poses=p, jours_communs=c, **kw), 3)
                for c in (True, False))  # fmt: skip
            lignes.append({"cas": nom, "quand": quand, "mois": mois, "points": k, "jours": j,
                           "poses": p, "chance_jours_communs": commun,
                           "chance_jours_a_part": a_part})  # fmt: skip
    return pd.DataFrame(lignes)


def table_absence(bruit) -> pd.DataFrame:
    """Chance que l'espèce soit là malgré un silence complet, pour trois convictions de départ."""
    lignes = []
    for e, (k, j, p) in itertools.product(
        ANOMA, ((1, 7, 1), (4, 7, 1), (8, 10, 1), (8, 10, 2), (12, 14, 3), (20, 14, 3))
    ):
        manque = {n: 1 - chance(bruit, e, n, k, j, poses=p) for n in M.SCENARIOS}
        manque["moyenne des trois"] = float(np.mean(list(manque.values())))
        for n, m in manque.items():
            lignes.append({"espece": e, "points": k, "jours": j, "poses": p, "scenario": n,
                           "manque": round(m, 3),
                           **{f"presence_si_{int(a * 100)}": round(
                               M.presence_apres_silence(a, m), 3) for a in (0.2, 0.5, 0.8)}})
    return pd.DataFrame(lignes)  # fmt: skip


def _axe(ax, titre, x, y):
    ax.set_title(titre, fontsize=11, loc="left")
    ax.set_xlabel(x)
    ax.set_ylabel(y)
    ax.grid(color="#E4E7EB")
    ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.spines[["top", "right"]].set_visible(False)


def figures(bruit, ruisseau) -> None:
    FIGURES.mkdir(exist_ok=True)
    fig, axes = plt.subplots(1, 4, figsize=(14, 3.6), sharey=True, layout="constrained")
    for ax, e in zip(axes, NOMS, strict=True):
        b = bruit[bruit.espece == e]
        ax.fill_between(b.heure, b.p10, b.p90, color="#257de0", alpha=0.15, label="8 points sur 10")
        ax.fill_between(b.heure, b.p25, b.p75, color="#257de0", alpha=0.3, label="1 point sur 2")
        ax.plot(b.heure, b.p50, color="#257de0", lw=2, label="médiane")
        _axe(ax, NOMS[e], "heure locale", "bruit dans la bande (dB)" if ax is axes[0] else "")
    axes[0].legend(frameon=False, fontsize=8)
    fig.savefig(FIGURES / "bruit_par_heure.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), sharey=True, layout="constrained")
    jours = np.arange(1, 22)
    for ax, e in zip(axes, ANOMA, strict=True):
        for n, c in COULEURS.items():
            for p, style in ((1, "-"), (2, "--")):
                ax.plot(jours, [100 * chance(bruit, e, n, 8, int(j), poses=p) for j in jours],
                        style, color=c, lw=2,
                        label=f"cas {n}, {p} pose{'s' if p > 1 else ''}")  # fmt: skip
        ax.axhline(95, color="#52606D", lw=1, ls=":")
        ax.set_ylim(0, 101)
        _axe(ax, NOMS[e], "jours par pose", "chance de l'entendre (%)" if ax is axes[0] else "")
    axes[0].legend(frameon=False, fontsize=8)
    fig.savefig(FIGURES / "chance_par_jours.png", dpi=130)
    plt.close(fig)

    fig, axes = plt.subplots(2, 2, figsize=(10, 6.4), sharex=True, layout="constrained")
    calme = ruisseau[ruisseau.bruit_foret == "favorable"]
    for (i, niveau), (j, e) in itertools.product(
        enumerate((60, 70)), enumerate(("surinamensis", "degranvillei"))
    ):
        ax = axes[i, j]
        for eau, c in zip(M.EAU, ("#2c8a57", "#257de0", "#c2571a"), strict=True):
            r = calme[(calme.espece == e) & (calme.eau == eau)
                      & (calme.niveau_du_chant_db == niveau)]  # fmt: skip
            ax.plot(r.distance_eau_m, r.berge_m, "o-", color=c, lw=2, label=f"eau : {eau}")
        _axe(ax, f"{NOMS[e]}, chant supposé à {niveau} dB",
             "distance du micro à l'eau (m)" if i else "",
             "" if j else "berge à portée (m)")  # fmt: skip
    axes[0, 0].legend(frameon=False)
    fig.savefig(FIGURES / "distance_ruisseau.png", dpi=130)
    plt.close(fig)


def main() -> None:
    bruit = pd.read_csv(SORTIE / "bruit_par_heure.csv")
    ruisseau = table_ruisseau(bruit)
    for nom, t in {
        "portee": table_portee(bruit), "distance_ruisseau": ruisseau,
        "chances": table_chances(bruit), "saison": table_saison(bruit),
        "programmes": table_programmes(), "espedeus": table_espedeus(),
        "absence": table_absence(bruit), "densite_exclue": table_densite(),
        "sensibilite": table_sensibilite(bruit), "portee_seule": table_portee_seule(),
        "points_pour_conclure": table_points(),
    }.items():  # fmt: skip
        t.to_csv(SORTIE / f"{nom}.csv", index=False)
    figures(bruit, ruisseau)


if __name__ == "__main__":
    main()
