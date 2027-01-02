"""Combien d'extraits voulez-vous écouter ? Ce programme donne le seuil qui en signale ce nombre,
et ce qu'on peut en attendre (RAPPORT.md).

Entrée : les scores de VOS enregistrements (.csv ou .parquet), une ligne par passage de 5 s, avec
une colonne de scores (--colonne) et, si possible, une colonne qui nomme l'enregistrement
(--enregistrement). Aucune étiquette n'est nécessaire. Rien n'est écrit, sauf --liste.

    uv run --no-sync python scripts/seuils_projets/seuil_budget.py scores.parquet \\
        --colonne score --budget 100 [--enregistrement recording_id --debut offset_s] \\
        [--liste a_ecouter.csv]

Budget : des extraits de longueur fixe, 15 s (--duree). Avec --enregistrement et --debut, chaque
enregistrement est découpé en tranches de 15 s ; un passage va à la tranche qui contient son milieu,
et la note d'un extrait est celle de son meilleur passage. 100 extraits font donc 25 minutes
de son au plus. Écouter, regarder et répondre prend plus longtemps : le programme affiche les deux
durées. Sans ces deux colonnes, un passage = un extrait de 5 s.

Petit lot : si le budget couvre tous les extraits, rien n'est trié et le programme le dit.

Lignes incomplètes : un passage sans score est laissé de côté, et compté. Un passage noté dont le
nom d'enregistrement ou le début manque ne peut être ni placé ni retrouvé : le programme s'arrête et
donne leur nombre, plutôt que de trier un lot où il manquerait peut-être les mieux notés.

Heures d'enregistrement : avec --debut, le temps vraiment couvert par les passages. Sans --debut, le
programme suppose que les passages ne se recouvrent pas (720 par heure). Les modèles de
l'application notent un passage toutes les 2,5 s : sans --debut, leurs heures comptent double.

Ce que le programme garantit : le nombre d'extraits, sur ces scores-là seulement. Ce qu'il ne sait
pas : combien sont justes. Il le calcule pour plusieurs raretés supposées, avec un rappel supposé
(--rappel), et dit quand ce rappel est impossible, parce que le budget est trop petit ou trop
grand pour lui ; tout y est compté en extraits. Une fois les extraits écoutés, avec --justes N et
--ecoutes M, il donne la précision et son intervalle de Clopper et Pearson (1934) à 95 %.
L'intervalle suppose que les M écoutés sont tous les signalés, ou qu'ils y ont été tirés au hasard.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta

ICI = Path(__file__).resolve().parent
if str(ICI) not in sys.path:
    sys.path.insert(0, str(ICI))

import regles as R  # noqa: E402

RARETES = (1e-1, 1e-2, 1e-3, 1e-4, 1e-5)
SECONDES_PAR_EXTRAIT = 62  # 1 112 écarts entre deux réponses, A. blanci, extraits de 30 s


def lire(chemin: Path, colonnes: list[str]) -> pd.DataFrame:
    if not chemin.is_file():
        raise SystemExit(f"fichier introuvable : {chemin}")
    lecteur = pd.read_parquet if chemin.suffix == ".parquet" else pd.read_csv
    t = lecteur(chemin)
    absentes = [c for c in colonnes if c not in t.columns]
    if absentes:
        raise SystemExit(f"colonne absente : {', '.join(absentes)} ; colonnes du fichier : "
                         f"{', '.join(map(str, t.columns))}")  # fmt: skip
    return t


def refuser_incomplets(t: pd.DataFrame, enr: str | None, debut: str | None) -> None:
    """Arrête le programme si un passage noté n'a pas de nom d'enregistrement ou de début lisible :
    `groupby` le retirerait du lot sans un mot."""
    manques = []
    if enr:
        vides = t[enr].isna() | (t[enr].astype(str).str.strip() == "")
        manques.append((int(vides.sum()), f"sans nom d'enregistrement ({enr})"))
    if debut:
        d = pd.to_numeric(t[debut], errors="coerce").to_numpy(float)
        manques.append((int((~np.isfinite(d)).sum()), f"sans début lisible ({debut})"))
    textes = [f"{n} {quoi}" for n, quoi in manques if n]
    if textes:
        raise SystemExit(f"Sur {len(t)} passages notés : {', '.join(textes)}. Ils ne peuvent pas "
                         "être placés dans un extrait : compléter ces lignes, ou les retirer du "
                         "fichier en sachant que le lot trié sera plus petit.")  # fmt: skip


def extraits(t: pd.DataFrame, colonne: str, enr: str | None, debut: str | None,
             duree: float) -> pd.DataFrame:  # fmt: skip
    """Tous les extraits du lot, le mieux noté d'abord : tranches de `duree` secondes de chaque
    enregistrement, notées par leur meilleur passage, même découpage que `regles.par_extrait`.
    `debut_s` et `fin_s` : ce qu'il faut écouter, jamais plus de `duree` ; `meilleur_debut_s` : où
    commence le meilleur passage. Sans colonne de début, un extrait est un passage."""
    if enr is None or debut is None:
        return t.sort_values(colonne, ascending=False, kind="stable").reset_index(drop=True)
    d = t[debut].to_numpy(float)
    tranche = np.floor((d + R.PASSAGE_S / 2) / duree + 1e-9)
    e = (
        t.assign(_t=tranche, _d=d, _f=d + R.PASSAGE_S)
        .sort_values(colonne, ascending=False, kind="stable")
        .groupby([enr, "_t"], sort=False, observed=True)
        .agg(premier=("_d", "min"), dernier=("_f", "max"), meilleur_debut_s=("_d", "first"),
             passages=("_d", "size"), note=(colonne, "first"))
        .reset_index()
    )  # fmt: skip
    return pd.DataFrame({
        enr: e[enr], "debut_s": np.maximum(e["premier"], e["_t"] * duree),
        "fin_s": np.minimum(e["dernier"], (e["_t"] + 1) * duree),
        "meilleur_debut_s": e["meilleur_debut_s"], "passages": e["passages"], colonne: e["note"],
    }).sort_values(colonne, ascending=False, kind="stable").reset_index(drop=True)  # fmt: skip


def travail(n: int) -> str:
    """Temps d'écoute de `n` extraits à SECONDES_PAR_EXTRAIT, en clair."""
    m = round(n * SECONDES_PAR_EXTRAIT / 60)
    return f"{m} minutes" if m < 90 else f"{nombre(m / 60)} heures"


def minutes(e: pd.DataFrame) -> float:
    """Durée d'audio de ces extraits, en minutes."""
    if "fin_s" in e and "debut_s" in e:
        return float((e["fin_s"] - e["debut_s"]).sum()) / 60
    return len(e) * R.PASSAGE_S / 60


def clopper_pearson(x: int, n: int) -> tuple[float, float]:
    bas = float(beta.ppf(0.025, x, n - x + 1)) if x else 0.0
    return bas, float(beta.ppf(0.975, x + 1, n - x)) if x < n else 1.0


def attendu(n: int, signales: int, rappel: float) -> pd.DataFrame:
    """Par rareté supposée π : ce que contiendraient les `signales` extraits, sur `n`, si le seuil
    retrouvait `rappel` des cibles. Le volume signalé est connu : justes = rappel × présents, tout
    le reste est fausse alarme. Ce rappel est impossible (`possible` faux, rien n'est calculé)
    quand il faudrait plus de justes que de signalés, ou plus de fausses alarmes que d'extraits
    sans la cible. `rappel_min` et `rappel_max` : ce que permet ce volume, du pire tri au
    meilleur."""
    pi = np.array(RARETES)
    presents = pi * n
    absents = n - presents
    justes = rappel * presents
    possible = (justes <= signales + 1e-9) & (signales - justes <= absents + 1e-9)
    justes = np.where(possible, justes, np.nan)
    rappel_min = np.clip((signales - absents) / presents, 0.0, 1.0)
    return pd.DataFrame({
        "rareté": [f"1 sur {round(1 / p):,}".replace(",", " ") for p in pi],
        "présents": presents, "possible": possible, "justes": justes,
        "fausses": signales - justes, "hasard": 100 * pi,
        "sur_100": 100 * justes / signales if signales else np.nan,
        "rappel_min": rappel_min,
        "sur_100_min": 100 * rappel_min * presents / signales if signales else np.nan,
        "rappel_max": np.minimum(1.0, signales / presents),
    })  # fmt: skip


def phrase(r, rappel: float) -> str:
    """Une ligne de `attendu`, en clair."""
    debut = f"  cible dans {r.rareté} extraits : {nombre(r.présents)} présents, "
    if r.possible:
        return (f"{debut}{nombre(r.justes)} justes et {nombre(r.fausses)} fausses alarmes, soit "
                f"{nombre(r.sur_100)} justes sur 100 signalés")  # fmt: skip
    if rappel < r.rappel_min:
        return (f"{debut}budget trop grand pour n'en retrouver que {100 * rappel:.0f} sur 100 : "
                f"{nombre(100 * r.rappel_min)} sur 100 au moins, même avec un mauvais tri, soit "
                f"au moins {nombre(r.sur_100_min)} justes sur 100 signalés")  # fmt: skip
    return (f"{debut}budget trop petit pour en retrouver {100 * rappel:.0f} sur 100 : "
            f"{nombre(100 * r.rappel_max)} sur 100 au plus. Part de signalés justes inconnue "
            f"({nombre(r.hasard)} sur 100 si le modèle triait au hasard)")  # fmt: skip


def nombre(x: float) -> str:
    """Deux chiffres significatifs, sans puissance de dix : 130 000 ; 39 ; 0,13."""
    if not np.isfinite(x):
        return "?"
    arrondi = float(f"{x:.2g}")
    texte = f"{arrondi:,.0f}" if arrondi >= 10 or arrondi == int(arrondi) else f"{arrondi:g}"
    return texte.replace(",", " ").replace(".", ",")


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("scores", type=Path)
    a.add_argument("--colonne", default="score")
    a.add_argument("--budget", type=int, required=True, help="extraits à écouter")
    a.add_argument("--enregistrement")
    a.add_argument("--debut", help="colonne du début du passage, en secondes ; "
                   "nécessaire quand les passages se recouvrent")  # fmt: skip
    a.add_argument("--duree", type=float, default=15.0,
                   help="longueur d'un extrait, en secondes (avec --debut)")  # fmt: skip
    a.add_argument("--rappel", type=float, default=0.3, help="part des cibles signalées, supposée")
    a.add_argument("--justes", type=int)
    a.add_argument("--ecoutes", type=int)
    a.add_argument("--liste", type=Path, help="écrit les extraits à écouter (fichier neuf)")
    o = a.parse_args(argv)
    if o.budget < 1 or not 0 < o.rappel <= 1:
        raise SystemExit("--budget : 1 au moins ; --rappel : entre 0 (exclu) et 1")
    if not np.isfinite(o.duree) or o.duree < R.PASSAGE_S:
        raise SystemExit("--duree : 5 secondes au moins, la longueur d'un passage")
    if (o.justes is None) != (o.ecoutes is None) or (o.justes or 0) > (o.ecoutes or 0):
        raise SystemExit("--justes et --ecoutes vont ensemble, et justes ne dépasse pas écoutés")
    if o.debut and not o.enregistrement:
        raise SystemExit("--debut demande --enregistrement")
    if o.liste and o.liste.exists():
        raise SystemExit(f"{o.liste} existe déjà : choisir un autre nom")
    t = lire(o.scores, [c for c in (o.colonne, o.enregistrement, o.debut) if c])
    sans = int((~np.isfinite(t[o.colonne].astype(float))).sum())
    t = t[np.isfinite(t[o.colonne].astype(float))]
    if not len(t):
        raise SystemExit("aucun score lisible")
    refuser_incomplets(t, o.enregistrement, o.debut)
    tous = extraits(t, o.colonne, o.enregistrement, o.debut, o.duree)
    seuil = R.seuil_budget(tous[o.colonne].to_numpy(float), o.budget)
    liste = tous[tous[o.colonne] >= seuil]
    if o.debut:
        heures, reserve = R.heures_couvertes(t[o.enregistrement], t[o.debut]), ""
    else:
        heures = len(t) / R.PASSAGES_PAR_HEURE
        reserve = " si les passages ne se recouvrent pas (sinon, donner --debut)"
    if sans:
        print(f"{sans} passages sans score, laissés de côté")
    print(f"{len(t)} passages de 5 s, soit {heures:.1f} h d'enregistrement{reserve}")
    if not len(liste):
        print(f"Aucun seuil ne convient : plus de {o.budget} extraits sont ex æquo en tête.")
        return 1
    ecoute, total = minutes(liste), minutes(tous)
    print(f"Seuil : {seuil:.4f}")
    print(f"À écouter : {len(liste)} extraits sur {len(tous)}, {ecoute:.0f} minutes d'audio, "
          f"{nombre(100 * ecoute / total)} % du lot, {nombre(len(liste) / heures)} extraits "
          "par heure")  # fmt: skip
    print(f"Temps de travail : environ {travail(len(liste))}, à {SECONDES_PAR_EXTRAIT} s par "
          "extrait (mesuré sur A. blanci, extraits de 30 s ; à chronométrer ici)")  # fmt: skip
    if len(liste) == len(tous):
        print("ATTENTION : le budget couvre tout le lot. Rien n'est trié, ce seuil ne sert à "
              "rien : baisser --budget, ou tout écouter.")  # fmt: skip
    elif ecoute > total / 2:
        print("ATTENTION : plus de la moitié du lot est à écouter, le tri fait gagner peu.")
    if len(liste) < 0.8 * o.budget and len(liste) < len(tous):
        print("Moins que le budget : des scores sont ex æquo au bord.")
    if len(liste) < len(tous):
        pour = f"{100 * o.rappel:.0f} cibles sur 100"
        print(f"\nSi le modèle retrouve {pour} (supposé, pas mesuré) :")
        for r in attendu(len(tous), len(liste), o.rappel).itertuples():
            print(phrase(r, o.rappel))
    if o.ecoutes:
        bas, haut = clopper_pearson(o.justes, o.ecoutes)
        print(f"\nAprès écoute : {o.justes} justes sur {o.ecoutes}, soit "
              f"{100 * o.justes / o.ecoutes:.1f} sur 100 (entre {100 * bas:.1f} et "
              f"{100 * haut:.1f}, intervalle à 95 %)")  # fmt: skip
    print("\nCe seuil vaut pour ces enregistrements. Pour un nouveau lot, refaire le calcul.")
    if o.liste:
        liste.to_csv(o.liste, index=False)
        print(f"Liste écrite : {o.liste}")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
