"""Étape 5 du banc : les scores du ou des modèles retenus sur le test, sans le juger.

    uv run --no-sync python scripts/banc_blanci/juger_test.py --choix <dossier>/choix.yaml
        --sortie <dossier> --scores-seulement

À lancer quand la méthode est choisie, et pas avant : c'est le seul script du banc qui lit test_v1.
Il refuse de tourner sans un choix.yaml figé, et refuse un test déjà jugé. Une des deux options
ci-dessous est obligatoire : en oublier une arrête le script, sans rien lire ni juger.

`--scores-seulement` (cas prévu) : écrit un CSV par modèle dans <dossier>/scores_du_test/, une ligne
par extrait de 30 s de test_v1 et de son complément, et la commande de `scripts/jeux_v2/mesurer.py`,
qui rend le jugement. Les étiquettes du test ne sont pas lues, aucune mesure n'est affichée.

`--complement-abandonne` (secours) : ce script juge lui-même, sur test_v1 seul. À ne donner que si
l'écoute du complément est abandonnée : le script ne peut pas le vérifier. C'est alors LA lecture
du test, et mesurer.py refusera d'en faire une autre. Le verrou est commun aux deux scripts,
à un endroit fixe (`scripts/jeux_v2/jugement.py`). test_v1 avait déjà été lu en décembre 2026, avant
ce banc : voir PROTOCOLE.md, qui donne aussi la marche à suivre complète.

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
import importlib.util
import sys
from functools import lru_cache
from pathlib import Path

import analyser as A
import banc as B
import banc_commun as C
import numpy as np
import pandas as pd
import yaml

ICI = Path(__file__).resolve().parent
sys.path.append(str(ICI.parent / "jeux_v2"))
import jugement  # noqa: E402
from jugement import MODELES_MAX, Refus  # noqa: E402

TIRAGES = 10_000
CADRE = C.ROOT / "rapports" / "autonomie-noel" / "jeux" / "file_proposee" / "cadre.parquet"
DEBUTS = (0.0, 30.0, 60.0, 90.0)  # les quatre extraits de 30 s d'un enregistrement du test
# Ce que `--scores-seulement` lit du test : ni `y`, ni `y_extrait`, ni `label`.
SANS_ETIQUETTE = ["window_id", "recording_id", "offset_s", "dur_s", "foret", "campagne", "point",
                  "jour", "niveau"]  # fmt: skip
MIN_POINTS = 5  # points d'écoute en dessous desquels un intervalle ne s'interprète pas
NIVEAUX = ("niveau1", "niveau2", "niveau3")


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


@lru_cache(maxsize=1)
def _extraire():
    """`extraire.py` du banc, chargé par son chemin : un autre script du dépôt s'appelle pareil."""
    spec = importlib.util.spec_from_file_location("banc_extraire", ICI / "extraire.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fenetres_du_test(
    encodeur: str, sortie: Path, cadre: pd.DataFrame
) -> tuple[pd.DataFrame, np.ndarray]:
    """(fenêtres, embeddings) de test_v1 et de son complément, sans aucune étiquette (`y` = -1).

    Le complément est dans `donnees_hors_banc/`, où `extraire.py` range ce qui n'est ni lot1, ni
    lot2, ni test_v1 ; ce sont les enregistrements dont `tire` est vrai dans `cadre`. Une écoute
    faite d'un bloc y reste un seul extrait de 120 s : chaque fenêtre est donc rattachée ici aux
    quatre extraits de 30 s de son enregistrement, par la règle d'`extraire.attacher`."""
    niveaux = cadre[cadre["tire"]].set_index("recording_id")["groupe"]
    tables, matrices = [], []
    for dossier in (C.dossier_test(encodeur, sortie), sortie / "donnees_hors_banc" / encodeur):
        f = pd.read_parquet(dossier / "fenetres.parquet", columns=SANS_ETIQUETTE)
        X = np.load(dossier / "X16.npy", mmap_mode="r")
        if len(f) != len(X):
            raise ValueError(f"{dossier} : {len(f)} fenêtres et {len(X)} embeddings")
        if dossier.parent.name == "donnees_hors_banc":
            ici = f["recording_id"].isin(niveaux.index).to_numpy()
            f, X = f[ici], X[np.flatnonzero(ici)]
            f = f.assign(niveau=f["recording_id"].map(niveaux))
        tables.append(f.astype({"niveau": object}))
        matrices.append(np.asarray(X, dtype=np.float32))
    f, X = pd.concat(tables, ignore_index=True), np.vstack(matrices)
    if f["window_id"].duplicated().any():
        raise Refus("une fenêtre est à la fois dans test_v1 et dans son complément")
    e = pd.DataFrame({"recording_id": f["recording_id"].unique()})
    e = e.merge(pd.DataFrame({"start_s": DEBUTS}), how="cross")
    e["end_s"] = e["start_s"] + 30.0
    e["extrait_id"] = e["recording_id"] + "@" + e["start_s"].map("{:.2f}".format)
    lien = _extraire().attacher(f[["recording_id", "offset_s", "dur_s"]], e).sort_values("ligne")
    lignes = lien["ligne"].to_numpy()
    f = f.iloc[lignes].assign(extrait_id=lien["extrait_id"].to_numpy(), y=-1, label=None)
    f["start_s"] = f["extrait_id"].map(e.set_index("extrait_id")["start_s"])
    return f.reset_index(drop=True), X[lignes]


def extraits_a_noter(sortie: Path, cadre: pd.DataFrame) -> frozenset[str]:
    """Extraits de test_v1 et du complément présents chez les trois encodeurs : les modèles se
    jugent sur les mêmes. Refuse si un enregistrement du complément n'y est pas en entier."""
    communs = frozenset.intersection(
        *(frozenset(fenetres_du_test(e, sortie, cadre)[0]["extrait_id"]) for e in C.ENCODEURS)
    )
    attendus = cadre.loc[cadre["tire"], "recording_id"]
    manquants = [r for r in attendus if any(f"{r}@{d:.2f}" not in communs for d in DEBUTS)]
    if manquants:
        raise Refus(
            f"{len(manquants)} enregistrement(s) du complément sur {len(attendus)} absents des "
            f"données ({', '.join(manquants[:5])}) : finir l'écoute, puis relancer extraire.py "
            "pour les trois encodeurs"
        )
    return communs


def donnees_jointes(
    encodeur: str, sortie: Path, cadre: pd.DataFrame | None = None
) -> tuple[pd.DataFrame, np.ndarray, int]:
    """Développement puis test, dans un même tableau ; nombre de lignes du développement. `cadre` :
    ajoute le complément de test_v1 et ne lit aucune étiquette du test."""
    fd, Xd = C.charger_dev(encodeur, sortie)
    if cadre is None:
        parts = [C._lire(C.dossier_test(e, sortie)) for e in encodeur.split("+")]
        communs = C.extraits_communs(sortie, C.dossier_test)
    else:
        parts = [fenetres_du_test(e, sortie, cadre) for e in encodeur.split("+")]
        communs = extraits_a_noter(sortie, cadre)
    ft, Xt = C.concatener(parts) if len(parts) > 1 else parts[0]
    ft, Xt = C.garder(ft, Xt, communs)
    communs = set(fd["point"]) & set(ft["point"]), set(fd["recording_id"]) & set(ft["recording_id"])
    if any(communs):
        raise Refus(f"points ou enregistrements à la fois à l'entraînement et au test : {communs}")
    return pd.concat([fd, ft], ignore_index=True), np.vstack([Xd, Xt]), len(fd)


def noter_test(
    encodeur: str, tete: str, sortie: Path, cadre: pd.DataFrame | None = None
) -> pd.DataFrame:
    """Fenêtres du test et leur score. Une moyenne de rangs classe les unités dans leur niveau
    (test_v1 et son complément ensemble) : elle rend un rang par extrait."""
    if encodeur.startswith("rang:"):
        parts = [noter_test(e, tete, sortie, cadre) for e in B.composants(encodeur)]
        niveau = parts[0].drop_duplicates("extrait_id").set_index("extrait_id")["niveau"]
        r = B.moyenne_de_rangs([p.assign(tour="test") for p in parts], niveau)
        lieux = parts[0].drop_duplicates("extrait_id").set_index("extrait_id")
        cols = ["recording_id", "niveau", "point", "campagne"]
        cols += ["start_s"] if cadre is not None else ["prob_tirage", "y_extrait"]
        return r[["extrait_id", "score"]].join(lieux[cols], on="extrait_id")
    corps, _, adaptation = tete.partition("|")
    f, X, n = donnees_jointes(encodeur, sortie, cadre)
    if adaptation:
        X = B.adapter(f, X, C.statistiques(encodeur, sortie), adaptation)
    train = np.flatnonzero((np.arange(len(f)) < n) & (f["y"].to_numpy() >= 0))
    test = np.arange(n, len(f))
    scores, _ = B.noter(f, X, corps, train, test, B._config())
    return f.iloc[test].assign(score=scores).reset_index(drop=True)


def en_texte(seuil: float | None) -> str:
    """Le seuil pour `mesurer.py --seuil`, en décimales et sans perte : argparse prend « -3.2e-05 »
    pour une option."""
    return "aucun" if seuil is None else np.format_float_positional(seuil, trim="-")


def ecrire_scores(
    modeles: list[dict], seuils: dict, sortie: Path, cadre: pd.DataFrame, chemin_cadre: Path
) -> str:
    """Un CSV par modèle, `recording_id`, `start_s`, `score` (le plus haut des fenêtres de l'extrait
    de 30 s), et la commande de `mesurer.py`, seuils compris ; rend cette commande."""
    dossier = sortie / "scores_du_test"
    chemins = []
    for m in modeles:
        r = noter_test(m["encodeur"], m["tete"], sortie, cadre)
        s = r.groupby(["recording_id", "start_s"])["score"].max().reset_index()
        chemin = dossier / (B.propre(f"{m['encodeur']}|{m['tete']}") + ".csv")
        C.ecrire_atomique(chemin, lambda t, s=s: s.to_csv(t, index=False, lineterminator="\n"))
        chemins.append(chemin)
        print(f"{chemin} : {len(s)} extraits, {s['recording_id'].nunique()} enregistrements")
    textes = [en_texte(seuils[m["encodeur"], m["tete"]]) for m in modeles]
    commande = (
        "uv run --no-sync python scripts/jeux_v2/mesurer.py --scores "
        + " ".join(f'"{c.as_posix()}"' for c in chemins)
        + f' --seuil {" ".join(textes)} --cadre "{Path(chemin_cadre).as_posix()}"'
    )
    C.ecrire_atomique(
        dossier / "commande.txt", lambda t: t.write_text(commande + "\n", encoding="utf-8")
    )
    return commande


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
    quoi = ap.add_mutually_exclusive_group(required=True)
    quoi.add_argument("--scores-seulement", action="store_true",
                      help="écrire les scores pour mesurer.py, sans juger (cas prévu)")  # fmt: skip
    quoi.add_argument("--complement-abandonne", action="store_true",
                      help="juger ici, sur test_v1 seul : use l'unique lecture")  # fmt: skip
    ap.add_argument("--cadre", type=Path, default=CADRE, help="cadre.parquet de la file écoutée")
    args = ap.parse_args()
    jugement.refuser_si_juge()
    choix = lire_choix(args.choix, args.sortie)
    seuils = {(m["encodeur"], m["tete"]): seuil_du_developpement(m["encodeur"], m["tete"],
              args.sortie) for m in choix["modeles"]}  # fmt: skip
    if args.scores_seulement:
        B.priorite_basse()
        B.borner_les_fils(B.COEURS)
        cadre = pd.read_parquet(args.cadre, columns=["recording_id", "groupe", "tire"])
        commande = ecrire_scores(choix["modeles"], seuils, args.sortie, cadre, args.cadre)
        print(f"Rien n'est jugé. Pour LE jugement, une seule fois :\n{commande}")
        return
    # Le verrou est posé avant la première lecture du test : un arrêt en route laisse sa trace.
    texte = args.choix.read_text(encoding="utf-8")
    ouvert = jugement.ouvrir(
        "scripts/banc_blanci/juger_test.py",
        jeu="test_v1 seul",
        choix=texte,
        sha256_choix=hashlib.sha256(texte.encode()).hexdigest(),
    )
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
    jugement.terminer(ouvert, resultats)
    print(pd.DataFrame(resultats).T.to_string())


if __name__ == "__main__":
    main()
