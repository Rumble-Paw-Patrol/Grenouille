"""Simule un suivi des tirs de chasse par enregistreurs. Règles : PROTOCOLE.md.

    uv run --no-sync python scripts/plan_suivi_tirs/plan_tirs.py            (environ 15 minutes)
    uv run --no-sync python scripts/plan_suivi_tirs/plan_tirs.py --n 200    (essai rapide)
    uv run --no-sync python scripts/plan_suivi_tirs/plan_tirs.py --seulement zeros robustesse

Écrit dix tableaux dans rapports/swarm-janvier/plan-suivi-tirs/ (ou --sortie) : `bioko.csv`,
`zeros.csv`, `variantes.csv`, `budget.csv`, `robustesse.csv`, `methodes.csv`, `grille.csv`,
`portee.csv` (les plans du rapport à 500 m et à 1,2 km), `rappels.csv` (rappel sous 50 %) et
`korup.csv` (les plans du rapport à la fréquence de Korup).
Aucune donnée du projet n'est lue.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
SORTIE = ROOT / "rapports" / "swarm-janvier" / "plan-suivi-tirs"
FREQUENCES = {"très rare": 0.08, "rare": 0.6, "moyenne": 1.6, "fréquente": 4.0}
POINTS = (3, 4, 6, 8, 12, 16, 24, 32)
SEMAINES = (2, 4, 8, 13, 26, 52)
BAISSES = (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.2, 0.1, 0.05)
HAUSSES = (1.25, 1.5, 2.0, 2.5, 3.0, 4.0, 6.0, 10.0)
# Branch et al. 2022, tableau 1 : tirs 2018, tirs 2019, heures 2018, heures 2019.
BIOKO = np.array([
    [45, 1, 2731.35, 6543.06], [76, 14, 3124.92, 6175.06], [41, 51, 3837.20, 5452.91],
    [40, 18, 2798.91, 2123.74], [61, 62, 2213.54, 2860.09], [19, 22, 494.33, 2839.21],
    [33, 8, 1872.10, 3216.70], [2, 0, 2208.56, 3402.17], [8, 12, 1568.17, 2428.44],
    [23, 60, 709.62, 7524.35],
])  # fmt: skip
# Wrege et al. 2024, table publiée des tirs (CC0) : nombre de tirs de chacun des 86 groupes.
CONGO = (1,) * 65 + (2,) * 9 + (3,) * 2 + (6, 8, 8, 9, 13, 23, 32, 35, 40, 56)
# Plans discutés dans le rapport : points, semaines, groupes de points écoutés à des dates
# différentes (3 groupes de 8 points : 8 enregistreurs déplacés deux fois).
# Astaras et al. 2020 : 766 tirs, 12 enregistreurs. Période supposée : novembre à février, celle des
# patrouilles ; l'article ne la donne pas pour les tirs (1,2 par semaine sur une année entière).
KORUP = 766 / 12 / (120 / 7)
PORTEE_KM = 1.2  # portée supposée des fréquences publiées
PORTEES_KM = (0.5, 0.735, PORTEE_KM)  # 0,735 : centre calculé par scripts/portee_detecteurs
RAPPELS = (0.8, 0.5, 0.3, 0.17, 0.1, 0.01)
PLANS = ((4, 13, 1), (12, 13, 1), (24, 4, 1), (24, 4, 3), (24, 13, 1), (32, 26, 1))


@dataclass(frozen=True)
class Cas:
    """Un plan de suivi et le monde où il se déroule (cas central du protocole)."""

    frequence: float = 1.6  # tirs par semaine et par enregistreur
    points: int = 12
    semaines: float = 13
    methode: str = "continu"
    par_sortie: float = 3.7
    cv_points: float = 0.7
    sd_annee: float = 0.5
    cv_semaine: float = 0.0
    rappel: float = 0.8
    rappel_par_sortie: bool = False
    fausses_par_jour: float = 0.0
    part_nuit: float = 2 / 3
    groupes: int = 1  # groupes de points écoutés à des dates différentes
    tailles: tuple[int, ...] = ()  # tirs par sortie tirés dans cette liste, de moyenne par_sortie

    @property
    def part_tirs(self) -> float:
        """Part des tirs qui tombent pendant l'enregistrement."""
        return {"continu": 1.0, "1 min sur 10": 0.1, "nuit": self.part_nuit,
                "jour": 1 - self.part_nuit}[self.methode]  # fmt: skip

    @property
    def part_temps(self) -> float:
        return {"continu": 1.0, "1 min sur 10": 0.1, "nuit": 0.5, "jour": 0.5}[self.methode]

    @property
    def sorties(self) -> float:
        """Sorties attendues par point pendant l'enregistrement, dont aucune n'est encore ratée.

        Une sortie est tout entière de nuit ou de jour ; une minute sur dix trie les tirs."""
        part = self.part_tirs if self.methode in ("nuit", "jour") else 1.0
        if self.rappel_par_sortie:
            part *= self.rappel
        return self.frequence * self.semaines / self.par_sortie * part

    @property
    def garde(self) -> float:
        """Chance qu'un tir d'une sortie enregistrée soit compté."""
        g = 0.1 if self.methode == "1 min sur 10" else 1.0
        return g if self.rappel_par_sortie else g * self.rappel


def gamma(rng, cv: float, taille) -> np.ndarray:
    return rng.gamma(1 / cv**2, cv**2, taille) if cv > 0 else np.ones(taille)


def lognormale(rng, sd: float, taille) -> np.ndarray:
    return np.exp(rng.normal(-(sd**2) / 2, sd, taille)) if sd > 0 else np.ones(taille)


def comptes(rng, c: Cas, moyenne: np.ndarray) -> np.ndarray:
    """Tirs comptés quand `moyenne` sorties sont attendues : groupes de taille géométrique,
    ou tirés avec remise dans `c.tailles`."""
    k = rng.poisson(moyenne)
    tirs = k.copy()
    if c.tailles:
        cumul = np.concatenate([[0], rng.choice(c.tailles, k.sum()).cumsum()])
        fin = k.cumsum().reshape(k.shape)
        tirs = cumul[fin] - cumul[fin - k]
    elif c.par_sortie > 1:
        oui = k > 0
        tirs[oui] += rng.negative_binomial(k[oui], 1 / c.par_sortie)
    return rng.binomial(tirs, c.garde) if c.garde < 1 else tirs


def campagne(rng, c: Cas, n: int, rapports=(1.0,)) -> tuple[np.ndarray, np.ndarray]:
    """Comptes de la première année (n × points), et de la seconde pour chaque rapport."""
    forme = (n, c.points)
    durable = gamma(rng, c.cv_points, forme)
    faux = c.fausses_par_jour * 7 * c.semaines * c.part_temps * gamma(rng, c.cv_points, forme)

    def une_annee(rapport: float) -> np.ndarray:
        commun = lognormale(rng, c.cv_semaine / np.sqrt(c.semaines), (n, c.groupes))
        commun = commun.repeat(c.points // c.groupes, 1)
        taux = c.sorties * rapport * durable * lognormale(rng, c.sd_annee, forme) * commun
        bruit = rng.poisson(faux * lognormale(rng, c.sd_annee, forme)) if c.fausses_par_jour else 0
        return comptes(rng, c, taux) + bruit

    return une_annee(1.0), np.stack([une_annee(r) for r in rapports])


def chance_de_tout_manquer(c: Cas) -> float:
    """Formule exacte : aucun tir détecté sur aucun point."""
    u, m = 1 - c.garde, c.par_sortie
    # Chance qu'aucun tir d'une sortie ne soit compté.
    rate = np.mean(u ** np.array(c.tailles)) if c.tailles else (u / m) / (1 - u * (1 - 1 / m))
    mu = c.sorties * (1 - rate)
    x, w = np.polynomial.hermite_e.hermegauss(40)
    w = w / w.sum()
    annee = np.exp(c.sd_annee * x - c.sd_annee**2 / 2)
    sd = c.cv_semaine / np.sqrt(c.semaines)
    taux = mu * annee * np.exp(sd * x - sd**2 / 2)[:, None]  # variation commune × point
    if c.cv_points > 0:
        k = 1 / c.cv_points**2
        zero = (1 + taux / k) ** (-k)
    else:
        zero = np.exp(-taux)
    groupe = (zero @ w) ** (c.points // c.groupes)
    return float(w @ groupe) ** c.groupes


def student(d: np.ndarray) -> np.ndarray:
    """Statistique de Student par ligne ; 0 si tous les écarts sont nuls."""
    m, s = d.mean(-1), d.std(-1, ddof=1) / np.sqrt(d.shape[-1])
    t = np.zeros_like(m)
    np.divide(m, s, out=t, where=s > 0)
    plat = (s == 0) & (m != 0)
    t[plat] = np.copysign(np.inf, m[plat])
    return t


def changement(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """-1, 0 ou 1 : baisse démontrée, rien, hausse démontrée (bilatéral, 5 %)."""
    t = student(np.sqrt(b) - np.sqrt(a))
    return np.where(np.abs(t) > stats.t.ppf(0.975, a.shape[-1] - 1), np.sign(t), 0).astype(int)


def seuil_80(valeurs, puissances) -> float:
    """Premier changement vu 8 fois sur 10, `valeurs` allant du plus petit au plus grand."""
    avant_v, avant_p = 1.0, 0.0
    for v, p in zip(valeurs, puissances, strict=True):
        if p >= 0.8:
            return avant_v + (v - avant_v) * (0.8 - avant_p) / (p - avant_p)
        avant_v, avant_p = v, p
    return np.nan


def evaluer(c: Cas, n: int = 4000, graine: int = 0) -> dict:
    rng = np.random.default_rng(graine)
    rapports = (1.0, *BAISSES, *HAUSSES)
    a, b = campagne(rng, c, n, rapports)
    echelle = c.semaines * c.part_tirs * c.rappel
    moyenne = a.mean(1) / echelle
    demi = stats.t.ppf(0.975, c.points - 1) * a.std(1, ddof=1) / np.sqrt(c.points) / echelle
    bas, haut = np.maximum(moyenne - demi, 0), moyenne + demi
    verdict = np.stack([changement(a, x) for x in b])
    nb = len(BAISSES)
    # Même test, avec la limite qui ne donnerait que 5 % de faux changements dans ce monde-là.
    t = np.stack([student(np.sqrt(x) - np.sqrt(a)) for x in b[: 1 + nb]])
    limite = np.quantile(np.abs(t[0]), 0.95)
    p_corrigee = (t[1:] < -limite).mean(1)
    p_baisse = (verdict[1 : 1 + nb] == -1).mean(1)
    p_hausse = (verdict[1 + nb :] == 1).mean(1)
    return {
        "frequence": c.frequence, "points": c.points, "semaines": c.semaines,
        "methode": c.methode, "tout_manquer": chance_de_tout_manquer(c),
        "zero_simule": (a.sum(1) == 0).mean(), "estime": moyenne.mean(),
        "bas": np.median(bas), "haut": np.median(haut), "largeur": np.median(haut - bas),
        "couverture": ((bas <= c.frequence) & (c.frequence <= haut)).mean(),
        "faux_changements": (verdict[0] != 0).mean(),
        "baisse_visible": 1 - seuil_80(BAISSES, p_baisse),
        "baisse_visible_corrigee": 1 - seuil_80(BAISSES, p_corrigee),
        "hausse_visible": seuil_80(HAUSSES, p_hausse),
        "puissance_moitie": p_baisse[BAISSES.index(0.5)],
        "puissance_double": p_hausse[HAUSSES.index(2.0)],
    }  # fmt: skip


def congo(c: Cas) -> Cas:
    """Le même cas, avec les 86 groupes de tirs publiés au lieu de la loi géométrique."""
    return replace(c, tailles=CONGO, par_sortie=float(np.mean(CONGO)))


def a_portee(c: Cas, km: float) -> Cas:
    """Le même cas avec une autre portée : les tirs audibles suivent la surface écoutée."""
    return replace(c, frequence=c.frequence * (km / PORTEE_KM) ** 2)


def mondes(c: Cas) -> dict[str, Cas]:
    """Les hypothèses dont dépendent les conseils du rapport, pour un plan donné."""
    return {
        "cas central": c,
        "1,2 tir par sortie": replace(c, par_sortie=1.2),
        "8 tirs par sortie": replace(c, par_sortie=8),
        "groupes du Congo tels quels": congo(c),
        "points très inégaux": replace(c, cv_points=1.5),
        "8 tirs et points très inégaux": replace(c, par_sortie=8, cv_points=1.5),
        "rappel 0,5": replace(c, rappel=0.5),
        "semaines communes, 0,3": replace(c, cv_semaine=0.3),
        "semaines communes, 0,6": replace(c, cv_semaine=0.6),
    }


def variantes() -> dict[str, Cas]:
    c = Cas()
    return {
        "cas central": c,
        "tirs isolés (Poisson)": replace(c, par_sortie=1),
        "1,2 tir par sortie": replace(c, par_sortie=1.2),
        "8 tirs par sortie": replace(c, par_sortie=8),
        "groupes du Congo tels quels": congo(c),
        "fréquence de Bioko corrigée d'un rappel de 0,8": replace(c, frequence=2.0),
        "points tous pareils": replace(c, cv_points=0),
        "points très inégaux": replace(c, cv_points=1.5),
        "points stables d'une année à l'autre": replace(c, sd_annee=0),
        "points instables (0,9)": replace(c, sd_annee=0.9),
        "semaines communes, 0,3": replace(c, cv_semaine=0.3),
        "semaines communes, 0,6": replace(c, cv_semaine=0.6),
        "semaines communes, 0,6, 2 semaines": replace(c, cv_semaine=0.6, semaines=2),
        "rappel 0,5": replace(c, rappel=0.5),
        "rappel 1": replace(c, rappel=1),
        "rappel 0,8 par sortie": replace(c, rappel_par_sortie=True),
        "0,1 fausse alarme par jour": replace(c, fausses_par_jour=0.1),
        "1 fausse alarme par jour": replace(c, fausses_par_jour=1),
        "10 fausses alarmes par jour": replace(c, fausses_par_jour=10),
        "portée de 500 m": a_portee(c, 0.5),
        "nuit, 2/3 des tirs": replace(c, methode="nuit"),
        "nuit, 1/2 des tirs": replace(c, methode="nuit", part_nuit=0.5),
        "nuit, 1/10 des tirs": replace(c, methode="nuit", part_nuit=0.1),
        "jour, 1/3 des tirs": replace(c, methode="jour"),
        "1 min sur 10": replace(c, methode="1 min sur 10"),
        "1 min sur 10, tirs isolés": replace(c, methode="1 min sur 10", par_sortie=1),
    }


def bioko(n: int = 20000, graine: int = 0) -> dict:
    """Ce que disent les dix points de Bioko sur nos hypothèses, et le test appliqué à eux."""
    t1, t2, h1, h2 = BIOKO.T
    r1, r2 = t1 / h1 * 168, t2 / h2 * 168
    total = (t1 + t2) / (h1 + h2) * 168
    rng = np.random.default_rng(graine)
    garde = (t1 > 0) & (t2 > 0)
    ecart = np.log((t2 + 0.5) / h2) - np.log((t1 + 0.5) / h1)
    var = ecart.var(ddof=1)
    tirage = ecart[rng.integers(0, 10, (n, 10))].var(1, ddof=1)
    # Bruit de comptage : 1/n par compte si les tirs sont isolés ; s'ils sont groupés par sorties
    # de taille géométrique de moyenne m, la variance d'un compte est multipliée par 2m - 1.
    bruit = (1 / (t1 + 0.5) + 1 / (t2 + 0.5)).mean()

    def sd(v, facteur=1.0):
        return float(np.sqrt(max(v - facteur * bruit, 0) / 2))

    t = float(student((np.sqrt(r2) - np.sqrt(r1))[None])[0])
    return {
        "tirs": int((t1 + t2).sum()), "heures": (h1 + h2).sum(), "moyenne": total.mean(),
        "cv_points": total.std(ddof=1) / total.mean(), "rapport_taux":
        (t2.sum() / h2.sum()) / (t1.sum() / h1.sum()), "sd_annee_isoles": sd(var),
        "sd_annee_groupes": sd(var, 2 * 3.7 - 1), "sd_annee_bas": sd(np.quantile(tirage, 0.025)),
        "sd_annee_haut": sd(np.quantile(tirage, 0.975)), "sd_annee_sans_zero":
        sd(ecart[garde].var(ddof=1)), "t": t, "p": 2 * stats.t.sf(abs(t), 9),
    }  # fmt: skip


def table_zeros(n: int) -> list[dict]:
    """Chance de tout manquer, sans simulation, pour les plans du rapport et chaque hypothèse."""
    return [{"frequence": f, "points": p, "semaines": s, "groupes": g, "hypothese": nom,
             "tout_manquer": chance_de_tout_manquer(c)}
            for f in FREQUENCES.values() for p, s, g in ((4, 4, 1), (8, 13, 1), *PLANS)
            for nom, c in mondes(Cas(f, p, s, groupes=g)).items()]  # fmt: skip


def table_budget(n: int) -> list[dict]:
    """Même effort, réparti autrement : points × semaines constant."""
    cas = [(f, 0.0) for f in FREQUENCES.values()] + [(1.6, 0.3), (1.6, 0.6)]
    return [{"effort": p * s, "cv_semaine": cv} | evaluer(Cas(f, p, s, cv_semaine=cv), n)
            for f, cv in cas
            for p, s in ((4, 26), (8, 13), (13, 8), (26, 4), (52, 2))]  # fmt: skip


def table_portee(n: int) -> list[dict]:
    """Les plans du rapport, et de plus grands, selon la portée : même chasse, moins de tirs
    audibles quand l'enregistreur entend moins loin. `frequence_monde` : à la portée de 1,2 km."""
    plans = [(4, 4), (8, 13), *((p, s) for p, s, g in PLANS if g == 1)]
    plans += [(48, 13), (64, 13), (96, 13), (48, 26), (32, 52)]
    return [{"portee_km": km, "frequence_monde": f} | evaluer(a_portee(Cas(f, p, s), km), n)
            for km in PORTEES_KM for f in (0.08, 0.6, 1.6) for p, s in plans]  # fmt: skip


def table_korup(n: int) -> list[dict]:
    """Les plans du rapport à la fréquence supposée de Korup (3,7), aux trois portées."""
    return [{"portee_km": km, "frequence_monde": KORUP} | evaluer(a_portee(Cas(KORUP, p, s), km), n)
            for km in PORTEES_KM
            for p, s in ((4, 13), (8, 13), (12, 13), (24, 4), (24, 13), (32, 26))]  # fmt: skip


TABLES = {
    "bioko": lambda n: [{"grandeur": k, "valeur": v} for k, v in bioko().items()],
    "zeros": table_zeros,
    "variantes": lambda n: [{"variante": k} | evaluer(c, n) for k, c in variantes().items()],
    "budget": table_budget,
    "portee": table_portee,
    "korup": table_korup,
    "rappels": lambda n: [{"rappel": r} | evaluer(Cas(f, rappel=r), n) for r in RAPPELS
                          for f in (0.08, 0.6, 1.6)],
    "robustesse": lambda n: [{"hypothese": k, "groupes": g} | evaluer(c, n) for p, s, g in PLANS
                             for k, c in mondes(Cas(1.6, p, s, groupes=g)).items()],
    "methodes": lambda n: [evaluer(Cas(f, methode=m), n) for f in FREQUENCES.values()
                           for m in ("continu", "nuit", "jour", "1 min sur 10")],
    "grille": lambda n: [evaluer(Cas(f, p, s, m), n) for m in ("continu", "1 min sur 10")
                         for f in FREQUENCES.values() for p in POINTS for s in SEMAINES],
}  # fmt: skip


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=4000, help="simulations par cas")
    p.add_argument("--sortie", type=Path, default=SORTIE)
    p.add_argument("--seulement", nargs="+", choices=list(TABLES), default=list(TABLES))
    a = p.parse_args()
    a.sortie.mkdir(parents=True, exist_ok=True)
    for nom in a.seulement:
        pd.DataFrame(TABLES[nom](a.n)).to_csv(a.sortie / f"{nom}.csv", index=False)


if __name__ == "__main__":
    main()
