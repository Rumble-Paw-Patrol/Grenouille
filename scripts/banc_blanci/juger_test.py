"""Étape 5 du banc : le ou les modèles retenus, notés UNE fois sur test_v1.

    uv run --no-sync python scripts/banc_blanci/juger_test.py --choix chemin/choix.yaml

À lancer quand la méthode est choisie, et pas avant : c'est le seul script qui lit test_v1. Il
refuse de tourner sans un choix.yaml figé, et refuse de rejouer un test déjà jugé.

choix.yaml :

    fige_le: 2027-01-05          # date du gel
    fige_par: Léonard
    raison: pourquoi ces modèles, une phrase
    empreintes:                  # celles de donnees/<encodeur>/meta.json (dev.empreinte)
      perch_v2-bacpipe1.3.5: 0123456789ab
    modeles:                     # trois au plus
      - {encodeur: perch_v2-bacpipe1.3.5, tete: logistic}

Chaque modèle est appris sur lot1 + lot2 en entier, avec le code du banc, puis note toutes les
fenêtres de test_v1. Lecture par niveau, jamais tous niveaux mélangés : niveau 1 (points d'écoute
de 2026 tenus à l'écart), niveau 2 (RNRT, sans A. blanci : fausses alertes seulement), niveau 3
(stations de 2023 tenues à l'écart). Unités : l'extrait de 30 s et l'enregistrement de 2 min
(score le plus haut). Chaque unité pèse 1 / probabilité de tirage de son enregistrement
(estimateur de Horvitz-Thompson) ; les mesures sans poids sont données à côté. Intervalles par
tirage avec remise des points d'écoute de chaque niveau. Les modèles se jugent sur les mêmes
extraits : ceux qui ont des fenêtres dans les stocks des trois encodeurs.

Doute : un extrait qui ne porte qu'un « A. blanci ? » est noté mais pas jugé. Un enregistrement sans
A. blanci sûr dont un extrait est douteux est douteux lui aussi : ni positif, ni négatif, il n'est
pas jugé (compté dans `douteuses`). Avec un A. blanci sûr ailleurs, il est positif.
"""

from __future__ import annotations

import argparse
import hashlib
import time
from pathlib import Path

import analyser as A
import banc as B
import banc_commun as C
import numpy as np
import pandas as pd
import yaml

TIRAGES = 10_000
MODELES_MAX = 3
MIN_POINTS = 5  # points d'écoute en dessous desquels un intervalle ne s'interprète pas
NIVEAUX = ("niveau1", "niveau2", "niveau3")


class Refus(SystemExit):
    pass


def lire_choix(chemin: Path | None, sortie: Path) -> dict:
    """choix.yaml vérifié : figé, complet, trois modèles au plus, mêmes données qu'au choix."""
    if chemin is None or not Path(chemin).is_file():
        raise Refus("choix.yaml absent : figer le choix de la méthode avant de lire test_v1")
    choix = yaml.safe_load(Path(chemin).read_text(encoding="utf-8")) or {}
    manquants = [c for c in ("fige_le", "fige_par", "raison", "empreintes", "modeles")
                 if not choix.get(c)]  # fmt: skip
    if manquants:
        raise Refus(f"choix.yaml incomplet : {', '.join(manquants)}")
    modeles = choix["modeles"]
    if not isinstance(modeles, list) or len(modeles) > MODELES_MAX:
        raise Refus(f"{MODELES_MAX} modèles au plus : chaque modèle de plus use le test")
    connus = {(t.encodeur, t.tete) for t in B.taches()}
    for m in modeles:
        if (m.get("encodeur"), m.get("tete")) not in connus:
            raise Refus(f"modèle hors du banc : {m}")
        for e in B.composants(m["encodeur"]):
            if choix["empreintes"].get(e) != B.empreinte_encodeur(e, sortie):
                raise Refus(
                    f"{e} : les données de développement ne sont pas celles du choix "
                    f"(empreinte {B.empreinte_encodeur(e, sortie)}) ; refaire le choix"
                )
    changes = B.ecarts_au_fige(sortie)
    if changes is None:
        raise Refus("fige.json absent : le banc n'a pas tourné dans ce dossier")
    if changes:
        raise Refus("réglages ou code changés depuis le banc, le modèle appris ne serait pas celui "
                    "du choix :\n  " + "\n  ".join(changes))  # fmt: skip
    for m in modeles:
        if not B.chemin_resultat(B.Tache(1, m["encodeur"], m["tete"], "foret"), sortie).exists():
            raise Refus(f"modèle sans résultat du banc sur ces données : {m}")
    return choix


def donnees_jointes(encodeur: str, sortie: Path) -> tuple[pd.DataFrame, np.ndarray, int]:
    """Développement puis test, dans un même tableau ; nombre de lignes du développement."""
    fd, Xd = C.charger_dev(encodeur, sortie)
    parts = [C._lire(C.dossier_test(e, sortie)) for e in encodeur.split("+")]
    ft, Xt = C.concatener(parts) if len(parts) > 1 else parts[0]
    ft, Xt = C.garder(ft, Xt, C.extraits_communs(sortie, C.dossier_test))
    communs = set(fd["point"]) & set(ft["point"]), set(fd["recording_id"]) & set(ft["recording_id"])
    if any(communs):
        raise Refus(f"points ou enregistrements à la fois à l'entraînement et au test : {communs}")
    return pd.concat([fd, ft], ignore_index=True), np.vstack([Xd, Xt]), len(fd)


def noter_test(encodeur: str, tete: str, sortie: Path) -> pd.DataFrame:
    """Fenêtres du test et leur score. Une moyenne de rangs classe les unités dans leur niveau :
    elle rend un rang par extrait."""
    if encodeur.startswith("rang:"):
        parts = [noter_test(e, tete, sortie) for e in B.composants(encodeur)]
        niveau = parts[0].drop_duplicates("extrait_id").set_index("extrait_id")["niveau"]
        r = B.moyenne_de_rangs([p.assign(tour="test") for p in parts], niveau)
        lieux = parts[0].drop_duplicates("extrait_id").set_index("extrait_id")
        cols = ["recording_id", "niveau", "point", "campagne", "prob_tirage", "y_extrait"]
        return r[["extrait_id", "score"]].join(lieux[cols], on="extrait_id")
    corps, _, adaptation = tete.partition("|")
    f, X, n = donnees_jointes(encodeur, sortie)
    if adaptation:
        X = B.adapter(f, X, C.statistiques(encodeur, sortie), adaptation)
    train = np.flatnonzero((np.arange(len(f)) < n) & (f["y"].to_numpy() >= 0))
    test = np.arange(n, len(f))
    scores, _ = B.noter(f, X, corps, train, test, B._config())
    return f.iloc[test].assign(score=scores).reset_index(drop=True)


def unites(r: pd.DataFrame, unite: str) -> pd.DataFrame:
    """Une ligne par extrait ou enregistrement : score le plus haut de toutes ses fenêtres, niveau,
    poids, vérité (1 : A. blanci sûr quelque part ; -1 : aucun sûr mais un doute ; 0 sinon)."""
    g = r.groupby(unite)
    u = g[["niveau", "point", "prob_tirage"]].first()
    haut, bas = g["y_extrait"].max(), g["y_extrait"].min()
    u["score"], u["y"] = g["score"].max(), np.where(haut == 1, 1, np.where(bas < 0, -1, 0))
    if not ((u["prob_tirage"] > 0) & (u["prob_tirage"] <= 1)).all():
        raise Refus("probabilité de tirage absente ou hors de ]0, 1]")
    return u.assign(poids=1 / u["prob_tirage"])


def part_ponderee(vrai: np.ndarray, poids: np.ndarray) -> float:
    return float(poids[vrai].sum() / poids.sum()) if len(poids) else float("nan")


def tirages_de_points(point: np.ndarray, n: int, seed: int = C.SEED) -> np.ndarray:
    points, code = np.unique(point.astype(str), return_inverse=True)
    rng = np.random.default_rng(seed)
    return rng.multinomial(len(points), np.full(len(points), 1 / len(points)), size=n)[:, code]


def juger_niveau(u: pd.DataFrame, seuil: float | None, tirages: int) -> dict:
    douteuses = int((u["y"] < 0).sum())
    u = u[u["y"] >= 0]
    y, s, w = u["y"].to_numpy(), u["score"].to_numpy(), u["poids"].to_numpy()
    pos = y == 1
    d = {
        "unites": len(u), "positives": int(pos.sum()), "douteuses": douteuses,
        "points": u["point"].nunique(), "points_positifs": u.loc[pos, "point"].nunique(),
    }  # fmt: skip
    if pos.any() and (~pos).any():
        W = tirages_de_points(u["point"].to_numpy(), tirages) * w
        v = np.concatenate([C.ap_ponderee(y, s, W[a : a + 1000]) for a in range(0, tirages, 1000)])
        bas, haut, valides = A.intervalle(v)
        d |= {
            "prevalence_ponderee": part_ponderee(pos, w), "ap_ponderee": C.ap(y, s, w),
            "ap_sans_poids": C.ap(y, s), "bas": bas, "haut": haut, "tirages_valides": valides,
            "intervalle_interpretable": d["points_positifs"] >= MIN_POINTS,
            "rappel_10pc_fa_sans_poids": C.rappel_a_fausses_alertes(y, s, 0.10),
        }  # fmt: skip
    if seuil is not None:
        haut_ = s >= seuil
        d["seuil"] = float(seuil)
        d["fausses_alertes_ponderees"] = part_ponderee(haut_[~pos], w[~pos])
        d["fausses_alertes"] = int(haut_[~pos].sum())
        if pos.any():
            d["rappel_pondere"] = part_ponderee(haut_[pos], w[pos])
            d["positives_trouvees"] = int(haut_[pos].sum())
            d["precision_ponderee"] = part_ponderee(pos[haut_], w[haut_])
    return d


def seuil_du_developpement(encodeur: str, tete: str, sortie: Path) -> float | None:
    """Seuil par extrait à la précision visée, sur les scores hors tour du plan principal : fixé
    sans le test. None pour une moyenne de rangs (son échelle est propre à chaque lot noté) ou si
    le plan principal n'est pas calculé."""
    if encodeur.startswith("rang:"):
        return None
    chemins = [B.chemin_resultat(B.Tache(1, encodeur, tete, "foret"), sortie)]
    if not chemins[0].exists():
        return None
    r = pd.read_parquet(chemins[0])
    s = r.groupby("extrait_id")["score"].max()
    f, _ = C.charger_dev(encodeur, sortie)
    y = C.extraits_de(f)["y"].reindex(s.index)
    seuil = A.seuil_a_precision(y.to_numpy(), s.to_numpy(), A.PLANCHER)
    return float(seuil) if np.isfinite(seuil) else None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--choix", type=Path, default=None)
    ap.add_argument("--sortie", type=Path, default=C.SORTIE)
    ap.add_argument("--tirages", type=int, default=TIRAGES)
    args = ap.parse_args()
    choix = lire_choix(args.choix, args.sortie)
    jugement = args.sortie / "jugement_test_v1.json"
    if jugement.exists():
        raise Refus(f"test_v1 est déjà jugé ({jugement}) : une seule lecture")
    seuils = {(m["encodeur"], m["tete"]): seuil_du_developpement(m["encodeur"], m["tete"],
              args.sortie) for m in choix["modeles"]}  # fmt: skip
    # Le verrou est posé avant la première lecture du test : un arrêt en route laisse sa trace.
    texte = args.choix.read_text(encoding="utf-8")
    ouvert = {
        "etat": "ouvert, non terminé",
        "quand": time.strftime("%Y-%m-%d %H:%M:%S"),
        "choix": texte,
        "sha256_choix": hashlib.sha256(texte.encode()).hexdigest(),
    }
    C.ecrire_json(jugement, ouvert)
    B.priorite_basse()
    B.borner_les_fils(B.COEURS)
    resultats = []
    for m in choix["modeles"]:
        r = noter_test(m["encodeur"], m["tete"], args.sortie)
        seuil = seuils[m["encodeur"], m["tete"]]
        C.ecrire_atomique(
            args.sortie / "jugement" / (B.propre(f"{m['encodeur']}|{m['tete']}") + ".parquet"),
            lambda t, r=r: r.to_parquet(t, index=False),
        )
        for unite, nom in (("extrait_id", "extrait"), ("recording_id", "enregistrement")):
            u = unites(r, unite)
            for niveau in NIVEAUX:
                ici = u[u["niveau"] == niveau]
                if len(ici):
                    resultats.append(
                        {"encodeur": m["encodeur"], "tete": m["tete"], "unite": nom,
                         "niveau": niveau} | juger_niveau(ici, seuil, args.tirages)
                    )  # fmt: skip
    C.ecrire_json(jugement, ouvert | {"etat": "jugé", "resultats": resultats})
    print(pd.DataFrame(resultats).T.to_string())


if __name__ == "__main__":
    main()
