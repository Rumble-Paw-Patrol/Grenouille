"""Plan de suivi du kwata : lance les simulations et écrit les tableaux dans `resultats/`.

    uv run --no-sync python scripts/plan_suivi_kwata/simuler.py [--lieux 2000] [--essais 1000]

Compter 20 minutes sur une machine chargée. Chaque tableau est écrit dès qu'il est prêt ;
`--etape` en refait un seul.
"""

import argparse
import json
import zlib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from modele import (
    COTE,
    FAUSSES_PUBLIEES,
    Scenario,
    bibliotheque,
    cris_entendus,
    ecart_detecteur,
    meilleur_score,
    part_cris_communs,
    points_du_lieu,
    rang_premier_cri,
    seuil,
)
from occupation import RoyleLink, intervalle, mackenzie
from scipy.stats import norm

RESULTATS = Path(__file__).with_name("resultats")
JOURS = 28
K = 10  # extraits écoutés par point et par jour
PUBLIE = ecart_detecteur(0.75, FAUSSES_PUBLIEES)
FAIBLE = ecart_detecteur(0.31, FAUSSES_PUBLIEES)
CENTRAL = Scenario(d=PUBLIE)
SCENARIOS = {
    "central": CENTRAL,
    "portée 50 m": replace(CENTRAL, portee=50),
    "portée 200 m": replace(CENTRAL, portee=200),
    "0,5 cri par heure": replace(CENTRAL, rythme=0.5),
    "3 cris par heure": replace(CENTRAL, rythme=3),
    "groupe de 10": replace(CENTRAL, groupe=10),
    "un tiers du domaine": replace(CENTRAL, part_domaine=1 / 3),
    "3 h par jour": replace(CENTRAL, heures=3),
    "détecteur faible": replace(CENTRAL, d=FAIBLE),
    "sosies": replace(CENTRAL, sosies=1),
    "défavorable": replace(CENTRAL, portee=50, rythme=0.5, part_domaine=1 / 3, d=FAIBLE),
    "favorable": replace(CENTRAL, portee=200, rythme=3),
}
DISPOSITIONS = {"1 point": 0, "4 points à 250 m": 250, "4 points à 500 m": 500,
                "4 points étalés": None}
REGLES = {"10 par point et par jour": (10, "point"), "10 par lieu et par jour": (10, "jour"),
          "3 par lieu et par jour": (3, "jour"), "1 par lieu et par jour": (1, "jour"),
          "30 par lieu en tout": (30, "lieu")}
LIEUX = (30, 50, 70, 80, 90, 100, 110, 125, 150, 200, 300, 400)


def graine(*mots):
    """Tirages propres à chaque tableau : en refaire un seul redonne les mêmes chiffres."""
    return np.random.default_rng([20270101, zlib.crc32("|".join(map(str, mots)).encode())])


def ecrire(nom, lignes):
    pd.DataFrame(lignes).to_csv(RESULTATS / nom, index=False, float_format="%.4g",
                                lineterminator="\n", encoding="utf-8")
    print("écrit", nom, flush=True)


def confirmes(sc, cris, k, rng):
    """Jours où l'un des k extraits au plus haut score contient un cri."""
    return rang_premier_cri(cris, sc.heures, sc.d, rng, sc.sosies) <= k


def controle(libs):
    """Cris entendus par jour dans un lieu occupé, à côté de ceux de la péninsule d'Osa."""
    lignes = []
    for nom, cris in libs.items():
        sc = SCENARIOS[nom]
        p = confirmes(sc, cris, K, graine("controle", nom))
        q = p.mean(2)
        lignes.append({
            "scenario": nom,
            "cris_entendus_par_jour": cris.mean(),
            "part_jours_avec_cri": (cris > 0).mean(),
            "part_jours_confirmes": p.mean(),
            "confirme_sachant_la_veille": p[..., 1:][p[..., :-1]].mean(),
            "ecart_type_entre_points": q.std(),
            "points_jamais_confirmes_28_jours": (q == 0).mean(),
        })
    ecrire("controle.csv", lignes)


def controle_osa(n_lieux):
    """Le même contrôle à l'horaire de Lawson et al. : 15 h par jour, dont 7,5 h de 6 h à 18 h."""
    publie = 2977 / (64 * 7)
    lignes = []
    for nom in ("central", "3 cris par heure", "portée 200 m", "favorable", "défavorable"):
        for horaire, sc in (
            ("6 h à 18 h", SCENARIOS[nom]),
            ("Lawson et al.", replace(SCENARIOS[nom], debut=5, heures=13.5, pause=(9.5, 14))),
        ):
            rng = graine("osa", nom, horaire)
            cris = bibliotheque(sc, n_lieux, 7, rng)
            ecoute = replace(sc, heures=15) if horaire != "6 h à 18 h" else sc
            retrouves = cris.mean() * norm.sf(seuil(FAUSSES_PUBLIEES) - sc.d)
            lignes.append({
                "scenario": nom, "horaire": horaire, "cris_retrouves_par_jour": retrouves,
                "publies_par_jour": publie, "facteur": publie / retrouves,
                "part_jours_confirmes": confirmes(ecoute, cris, K, rng).mean(),
                "part_jours_publiee": 273 / (64 * 7),
            })
    ecrire("controle_osa.csv", lignes)


def presence(libs):
    """Chance de confirmer la présence dans un lieu occupé."""
    lignes = []
    for nom, cris in libs.items():
        for k in (1, 3, 10, 30):
            vu = confirmes(SCENARIOS[nom], cris, k, graine("presence", nom, k))
            for m in range(1, 10):
                for j in (1, 2, 3, 5, 7, 10, 14, 21, 28):
                    chance = vu[:, :m, :j].any((1, 2)).mean()
                    lignes.append({
                        "scenario": nom, "extraits_par_jour": k, "points": m, "jours": j,
                        "chance": chance,
                        # Part 1/2 avant l'étude (pile ou face), puis rien trouvé.
                        "encore_present_si_rien": (1 - chance) / (2 - chance),
                    })
    ecrire("presence.csv", lignes)


def poser(disposition, n, rng):
    """Places des points autour du centre du lieu, et côté du lieu (les points et 100 m autour)."""
    if disposition == "4 points étalés":
        x, y = points_du_lieu(n, rng)
        return x[:, :4] - COTE / 2, y[:, :4] - COTE / 2, COTE
    demi = DISPOSITIONS[disposition] / 2
    signes = np.array([(-1, -1), (-1, 1), (1, -1), (1, 1)] if demi else [(0, 0)]).T * demi
    x, y = (np.tile(v, (n, 1)) for v in signes)
    return x, y, 2 * demi + 200


def lieux_au_hasard(sc, disposition, part, n, jours, rng):
    """Cris (lieux, points, jours) de lieux au hasard, lieu traversé ou non, domaine central occupé.

    Chaque lieu a sa propre mosaïque de 5 sur 5 domaines ; son centre tombe dans celui du milieu.
    """
    dx, dy, cote = poser(disposition, n, rng)
    centre = rng.uniform(2 * COTE, 3 * COTE, (2, n, 1))
    occupe = rng.uniform(size=(n, 5, 5)) < part
    cris = cris_mosaique(sc, centre[0] + dx, centre[1] + dy, occupe, jours, rng)
    (x0, x1), (y0, y1) = [
        [((c[:, 0] + s * cote / 2) // COTE).astype(int) for s in (-1, 1)] for c in centre]
    i = np.arange(n)
    traverse = occupe[i, x0, y0] | occupe[i, x0, y1] | occupe[i, x1, y0] | occupe[i, x1, y1]
    return cris, traverse, occupe[:, 2, 2]


def ecouter(sc, cris, regle, rng):
    """Jours confirmés (lieux, jours) et extraits écoutés par lieu, selon la règle d'écoute.

    On écoute du plus haut score au plus bas et on s'arrête au premier kwata. La règle « par lieu en
    tout » rend une seule colonne : confirmé ou non.
    """
    m, j = cris.shape[1:]
    k, unite = REGLES[regle]
    if unite == "point":
        rang = rang_premier_cri(cris, sc.heures, sc.d, rng, sc.sosies)
        return (rang <= k).any(1), np.minimum(rang, k).sum((1, 2))
    somme, heures = cris.sum(1), sc.heures * m
    if unite == "lieu":
        somme, heures = somme.sum(1, keepdims=True), heures * j
    rang = rang_premier_cri(somme, heures, sc.d, rng, sc.sosies)
    return rang <= k, np.minimum(rang, k).sum(1)


def plan(n_lieux, essais):
    """Le plan proposé, simulé tel quel : lieux au hasard, dispositions, budgets d'écoute."""
    resume, precision, simules = [], [], {}
    for nom in ("central", "sosies", "défavorable"):
        sc = SCENARIOS[nom]
        for disposition in DISPOSITIONS:
            for part in (0.2, 0.5, 0.8):
                # Mêmes animaux et mêmes micros dans « central » et « sosies » : mêmes cris.
                cle = (sc.portee, sc.rythme, sc.part_domaine, disposition, part)
                if cle not in simules:
                    simules[cle] = lieux_au_hasard(
                        sc, disposition, part, n_lieux, 14, graine("lieux", *cle))
                cris, traverse, domaine = simules[cle]
                for j in (7, 14):
                    for regle, (k, unite) in REGLES.items():
                        cle = {"scenario": nom, "disposition": disposition, "part_domaines": part,
                               "jours": j, "ecoute": regle}
                        rng = graine("plan", *cle.values())
                        vu, ecoutes = ecouter(sc, cris[..., :j], regle, rng)
                        y = vu.sum(1)
                        fois = {"point": j * cris.shape[1], "jour": j, "lieu": 1}[unite]
                        resume.append({
                            **cle, "part_lieux_traverses": traverse.mean(),
                            "chance_si_traverse": (y[traverse] > 0).mean(),
                            "chance_si_domaine_du_centre_occupe": (y[domaine] > 0).mean(),
                            "ecoutes_par_lieu": ecoutes.mean(), "ecoutes_au_plus": k * fois,
                        })
                        # Études emboîtées : les s premiers lieux d'un même tirage.
                        t = y[rng.integers(0, n_lieux, (essais, LIEUX[-1]))]
                        positifs, totaux = (t > 0).cumsum(1), t.cumsum(1)
                        for s in LIEUX:
                            n, total = positifs[:, s - 1], totaux[:, s - 1]
                            e = n / s if unite == "lieu" else mackenzie(n, total, s, j)[0]
                            ecart = e - traverse.mean()
                            precision.append({
                                **cle, "lieux": s, "estimation": e.mean(),
                                "biais": ecart.mean(), "ecart_type": e.std(),
                                "erreur_95": 1.96 * np.sqrt((ecart**2).mean()),
                                "erreur_95_part_domaines":
                                    1.96 * np.sqrt(((e - domaine.mean()) ** 2).mean()),
                            })
            print("plan :", nom, disposition, flush=True)
    ecrire("plan_lieux.csv", resume)
    ecrire("plan_precision.csv", precision)
    d = pd.DataFrame(precision)
    d = d[d.erreur_95 <= 0.10].sort_values("lieux")
    cles = ["scenario", "disposition", "part_domaines", "jours", "ecoute"]
    ecrire("lieux_necessaires.csv", d.groupby(cles, sort=False).first().reset_index())


def fausses_alarmes(libs, essais):
    """Part estimée quand personne n'écoute, selon les fausses alarmes, en 7 jours."""
    sc, j, s, rl = CENTRAL, 7, 100, RoyleLink(7)
    cris = libs["central"][:, 0, :j]
    lignes = []
    for f in (FAUSSES_PUBLIEES, 0.5, 0.1, 0.03, 0.01, 0.003, 0.001):
        for inegal in (False, True):
            for part in (0.2, 0.5):
                rng = graine("fausses", f, inegal, part)
                vrai = meilleur_score(cris, sc.d, rng) > seuil(f)
                tire = vrai[rng.integers(0, len(vrai), (essais, s))]
                tire &= rng.uniform(size=(essais, s, 1)) < part
                taux = f * sc.heures * (rng.gamma(1, 1, (essais, s, 1)) if inegal else 1)
                faux = rng.uniform(size=tire.shape) < -np.expm1(-taux)
                y = (tire | faux).sum(2)
                mk = mackenzie((y > 0).sum(1), y.sum(1), s, j)[0]
                n_rl = min(essais, 300)
                n_y = [np.bincount(v, minlength=j + 1) for v in y[:n_rl]]
                r = np.array([rl.part(v) for v in n_y])
                largeur = np.array([np.diff(rl.plage(v))[0] for v in n_y])
                lignes.append({
                    "fausses_par_heure": f, "inegales": inegal, "part": part,
                    "rappel_par_cri": float((meilleur_score(np.ones(20000), sc.d, rng)
                                             > seuil(f)).mean()),
                    "jours_vrais_detectes": vrai.mean(),
                    "jours_vides_positifs": faux.mean(),
                    "mackenzie": mk.mean(), "mackenzie_ecart_type": mk.std(),
                    "royle_link": r.mean(), "royle_link_ecart_type": r.std(),
                    "royle_link_largeur_intervalle": largeur.mean(),
                })
    ecrire("fausses_alarmes.csv", lignes)


def cris_mosaique(sc, x, y, occupe, jours, rng):
    """Cris entendus par des points (essais, points) dans une mosaïque de domaines."""
    essai, point, groupe, dx, dy = [], [], [], [], []
    (essais, n), n_cases, e = x.shape, occupe.shape[1], np.arange(len(x))[:, None]
    cx, cy = (x // COTE).astype(int), (y // COTE).astype(int)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            gx, gy = cx + a, cy + b
            rx, ry = x - gx * COTE, y - gy * COTE
            pres = np.maximum(np.maximum(-rx, rx - COTE), 0) ** 2
            pres = pres + np.maximum(np.maximum(-ry, ry - COTE), 0) ** 2 <= sc.portee**2
            e_, p_ = np.nonzero(pres & occupe[e, gx, gy])
            essai.append(e_)
            point.append(p_)
            groupe.append((e_ * n_cases + gx[e_, p_]) * n_cases + gy[e_, p_])
            dx.append(rx[e_, p_])
            dy.append(ry[e_, p_])
    essai, point, groupe, dx, dy = map(np.concatenate, (essai, point, groupe, dx, dy))
    _, groupe = np.unique(groupe, return_inverse=True)
    cris = np.zeros((essais, n, jours), np.int32)
    np.add.at(cris, (essai, point), cris_entendus(sc, groupe, dx, dy, jours, rng))
    return cris


def paysage(sc, ecart, part, essais, jours, cote_grille, rng):
    """Jours confirmés de points en carré dans une mosaïque de domaines (essais, points, jours)."""
    n = cote_grille**2
    i, k = np.divmod(np.arange(n), cote_grille)
    origine = rng.uniform(0, COTE, (2, essais, 1)) + COTE  # une rangée de domaines tout autour
    x, y = origine[0] + i * ecart, origine[1] + k * ecart
    n_cases = int((cote_grille - 1) * ecart / COTE) + 5
    occupe = rng.uniform(size=(essais, n_cases, n_cases)) < part
    cris = cris_mosaique(sc, x, y, occupe, jours, rng)
    cx, cy = (x // COTE).astype(int), (y // COTE).astype(int)
    return confirmes(sc, cris, K, rng), occupe[np.arange(essais)[:, None], cx, cy]


def espacement(essais):
    """Erreur annoncée et erreur vraie quand les points partagent des groupes."""
    lignes, n, jours = [], 36, 14
    for part in (0.2, 0.5):
        for ecart in (150, 250, 500, 1000, 1600, 2500, 4000):
            vu, dedans = paysage(CENTRAL, ecart, part, essais, jours, 6, graine("esp", part, ecart))
            y = vu.sum(2)
            npos, total = (y > 0).sum(1), y.sum(1)
            est = mackenzie(npos, total, n, jours)[0]
            bornes = np.array([intervalle(int(a), int(b), n, jours) for a, b in
                               zip(npos, total, strict=True)])
            lignes.append({
                "part": part, "ecart_m": ecart, "points": n, "jours": jours,
                "estimation": est.mean(), "ecart_type_vrai": est.std(),
                "demi_largeur_annoncee": np.diff(bornes).mean() / 2,
                "intervalle_contient_la_vraie_part":
                    ((bornes[:, 0] <= part) & (part <= bornes[:, 1])).mean(),
                "contient_la_part_des_points_poses":
                    ((bornes[:, 0] <= dedans.mean(1)) & (dedans.mean(1) <= bornes[:, 1])).mean(),
                "points_equivalents": part * (1 - part) / dedans.mean(1).var(),
                "cris_communs_au_voisin": part_cris_communs(ecart, CENTRAL.portee),
            })
    ecrire("espacement.csv", lignes)


def ecoutes(libs):
    """Extraits à écouter pour confirmer la présence, du plus haut score au plus bas."""
    lignes = []
    for nom in ("central", "détecteur faible", "sosies", "défavorable", "favorable"):
        sc = SCENARIOS[nom]
        for m, j in ((1, 7), (4, 3), (4, 7), (4, 14), (4, 28)):
            cris = libs[nom][:, :m, :j].sum((1, 2))
            rng = graine("ecoutes", nom, m, *([] if j == 7 else [j]))
            rang = rang_premier_cri(cris, sc.heures * j * m, sc.d, rng, sc.sosies)
            for budget in (1, 3, 10, 30, 100, 300, 1000):
                lignes.append({
                    "scenario": nom, "points": m, "jours": j,
                    "extraits_au_plus": budget,
                    "chance_de_confirmer": (rang <= budget).mean(),
                    "chance_si_le_point_a_entendu_un_cri": (rang <= budget)[cris > 0].mean(),
                    "ecoutes_si_occupe": np.minimum(rang, budget).mean(),
                    "ecoutes_si_vide": budget,
                    # Oreille qui prend à tort 1 extrait sur 1000 pour un kwata.
                    "fausse_presence_oreille_1_pour_1000": 1 - 0.999**budget,
                })
    ecrire("ecoutes.csv", lignes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--lieux", type=int, default=2000, help="lieux occupés simulés par scénario")
    ap.add_argument("--essais", type=int, default=1000, help="études simulées par plan")
    etapes = ["controle", "osa", "presence", "plan", "fausses", "espacement", "ecoutes"]
    ap.add_argument("--etape", choices=etapes, nargs="*", default=etapes)
    a = ap.parse_args()
    RESULTATS.mkdir(exist_ok=True)
    if set(a.etape) - {"espacement", "osa", "plan"}:
        libs = {nom: bibliotheque(replace(sc), a.lieux, JOURS, graine("lieux", nom))
                for nom, sc in SCENARIOS.items()}
        print("lieux simulés", flush=True)
    if "controle" in a.etape:
        controle(libs)
    if "presence" in a.etape:
        presence(libs)
    if "osa" in a.etape:
        controle_osa(a.lieux)
    if "plan" in a.etape:
        plan(2 * a.lieux, 4 * a.essais)
    if "fausses" in a.etape:
        fausses_alarmes(libs, a.essais)
    if "ecoutes" in a.etape:
        ecoutes(libs)
    if "espacement" in a.etape:
        espacement(a.essais)
    (RESULTATS / "reglages.json").write_text(
        json.dumps({"lieux": a.lieux, "essais": a.essais, "jours": JOURS, "extraits_par_jour": K,
                    "ecart_publie": PUBLIE, "ecart_faible": FAIBLE}, indent=1) + "\n",
        encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
