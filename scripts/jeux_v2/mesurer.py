"""LE jugement final : les modèles retenus, sur test_v1 et son complément réunis, une seule fois.

    uv run --no-sync python scripts/jeux_v2/mesurer.py --scores a.csv b.csv --seuil 0.42 aucun

À lancer quand la file proposée est écoutée en entier et le choix des modèles figé. Les fichiers de
scores et la commande exacte viennent de `scripts/banc_blanci/juger_test.py --scores-seulement` ;
la marche à suivre est dans `scripts/banc_blanci/PROTOCOLE.md`.

`--scores` : un CSV ou parquet par modèle, trois au plus, tous dans le même appel. Colonnes
`recording_id`, `start_s` (0, 30, 60 ou 90) et `score` : une ligne par extrait de 30 s.
`--seuil` : un par fichier, dans le même ordre, réglé sur l'entraînement et jamais ici ; « aucun »
pour un modèle sans seuil (une moyenne de rangs). Sans seuil : ni rappel, ni précision, ni fausses
alertes ; à un niveau sans positif, il ne reste alors aucune mesure du modèle.
`--sans-complement` : test_v1 seul. Compte comme LA lecture du test, comme tout autre appel.

Deux unités, jamais mélangées : l'extrait de 30 s (celle du choix du modèle et du réglage du seuil)
et l'enregistrement de 2 minutes, dont le score est le plus haut de ses quatre extraits. Sur 2
minutes ce maximum est plus haut : le même seuil y donne plus d'alertes, à dire à côté du rappel, de
la précision et des fausses alertes par enregistrement. L'AP ne dépend d'aucun seuil.

Vérité : la même que celle de `juger_test.py` (`commun_jeux.verite_extraits`). Une unité douteuse
(« A. blanci ? » sans A. blanci sûr) est comptée à part et n'est pas jugée. Chaque unité pèse
l'inverse de la probabilité de tirage de son enregistrement (`estimateur.py`), avec l'intervalle par
point d'écoute. Les niveaux ne se mélangent pas : leurs poids viennent de tirages différents.

S'arrête, sans user la lecture, si un enregistrement n'a pas été écouté en entier (ses 2 minutes, en
un ou plusieurs extraits, toutes versions réunies) ou si un extrait n'a pas de score : l'oublier
fausserait la mesure. Refuse si le test est déjà jugé, par ce script ou par l'autre (`jugement.py`).
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import commun_jeux as J
import estimateur as E
import jugement
import numpy as np
import pandas as pd

DUREE_S = 120.0  # tous les enregistrements du test durent 2 minutes
TOLERANCE_S = 1.0
UNITES = ("extrait", "enregistrement")
CLE = ["recording_id", "start_s"]


def secondes_ecoutees(lus: pd.DataFrame) -> pd.Series:
    """Par enregistrement, durée de la réunion de ses extraits écoutés : quatre extraits de 30 s ou
    une seule écoute de 0 à 120 s donnent 120, deux extraits qui se chevauchent ne comptent pas
    deux fois."""
    total = {}
    for rid, g in lus.sort_values("start_s").groupby("recording_id"):
        somme, fin = 0.0, 0.0
        for debut, bout in zip(g["start_s"], g["end_s"], strict=True):
            somme += max(0.0, bout - max(debut, fin))
            fin = max(fin, bout)
        total[rid] = somme
    return pd.Series(total, dtype=float)


def assembler(
    test_v1: pd.DataFrame, cadre: pd.DataFrame | None, lus: pd.DataFrame, iv: pd.DataFrame
) -> pd.DataFrame:
    """Une ligne par extrait de 30 s du test : `recording_id`, `start_s`, `niveau`, `point`, `pi`,
    `y` (1, 0, ou -1 : douteux). `test_v1` : `commun_jeux.verite_test` ; `cadre` : `cadre.parquet`
    de `tirer_file.py`, ou rien ; `lus`, `iv` : `commun_jeux.annotations` (toutes les versions)."""
    cols = ["recording_id", "niveau", "point", "pi"]
    t = test_v1.rename(columns={"prob_tirage": "pi"})[cols]
    if cadre is not None:
        # Un enregistrement de test_v1 pouvait aussi être tiré par le complément : π de la réunion.
        pi = cadre.set_index("recording_id")["pi"]
        t = t.assign(pi=t["recording_id"].map(pi).fillna(t["pi"]))
        c = cadre[cadre["tire"]].rename(columns={"groupe": "niveau"})[cols]
        t = pd.concat([t, c], ignore_index=True)
    if t["recording_id"].duplicated().any():
        raise SystemExit("un enregistrement est deux fois dans le test : test_v1 et complément")
    plan = lus[(lus["source"] == "plan") & lus["recording_id"].isin(t["recording_id"])]
    entendu = t["recording_id"].map(secondes_ecoutees(plan)).fillna(0.0)
    incomplets = t[entendu < DUREE_S - TOLERANCE_S]
    if len(incomplets):
        raise SystemExit(
            f"{len(incomplets)} enregistrement(s) du test sur {len(t)} pas écoutés en entier "
            f"({', '.join(incomplets['recording_id'].head(5))}"
            f"{'…' if len(incomplets) > 5 else ''}) : finir la file avant le jugement"
        )
    e = J.en_extraits(t["recording_id"])
    e["y"] = J.verite_extraits(e, lus, iv)
    return e.drop(columns="end_s").merge(t, on="recording_id")


def par_enregistrement(t: pd.DataFrame) -> pd.DataFrame:
    """Les extraits de `assembler` (avec `score`) réunis en enregistrements : score le plus haut,
    extraits douteux compris ; vérité de `commun_jeux.reunir_extraits`."""
    g = t.groupby("recording_id")
    u = g[["niveau", "point", "pi"]].first()
    u["score"] = g["score"].max()
    u["y"] = J.reunir_extraits(t["y"], t["recording_id"])
    return u.reset_index()


def tableau(t: pd.DataFrame, seuil: float | None, unite: str) -> pd.DataFrame:
    """Les mesures de chaque niveau, une ligne par mesure. `nombre` : ce que compte la mesure, sans
    poids (rappel et précision : positifs trouvés ; prévalence : positifs ; fausses alertes : unités
    sans l'espèce au-dessus du seuil). `valeur`, `bas`, `haut` : la part pondérée et son intervalle
    à 95 % ; pour les fausses alertes, leur part parmi les unités sans l'espèce."""
    lignes = []
    for niveau, tous in t.groupby("niveau"):
        g = tous[tous["y"] >= 0]
        s, pi, pt = (g[k].to_numpy() for k in ("score", "pi", "point"))
        y = g["y"].to_numpy() == 1
        base = {
            "unite": unite, "niveau": J.NOMS_NIVEAUX[niveau], "jugees": len(g),
            "positifs": int(y.sum()), "douteux": len(tous) - len(g),
            "points_positifs": len(np.unique(pt[y].astype(str))),
        }  # fmt: skip
        mesures = [("prévalence", y.sum(), E.prevalence(y, pi, pt))]
        if seuil is not None:
            alerte = s >= seuil
            mesures += [
                ("rappel", (y & alerte).sum(), E.rappel(y, alerte, pi, pt)),
                ("précision", (y & alerte).sum(), E.precision(y, alerte, pi, pt)),
                ("fausses alertes", (~y & alerte).sum(), E.proportion(alerte, ~y, pi, pt)),
            ]
        for nom, n, m in mesures:
            valeurs = {"nombre": int(n), "valeur": m.valeur, "bas": m.bas, "haut": m.haut}
            lignes.append({**base, "mesure": nom, **valeurs})
        if y.any():
            v, bas, haut = E.intervalle_ap(y, s, pi, pt)
            lignes.append({**base, "mesure": "AP", "valeur": v, "bas": bas, "haut": haut})
    out = pd.DataFrame(lignes)
    return out.assign(nombre=out["nombre"].astype("Int64"))


def lire_scores(chemin: Path) -> pd.DataFrame:
    """Un fichier de scores vérifié : une ligne par extrait de 30 s, aucun score absent."""
    types = {"recording_id": str}  # un identifiant fait de chiffres et d'un « e » est un nombre
    d = pd.read_parquet(chemin) if chemin.suffix == ".parquet" else pd.read_csv(chemin, dtype=types)
    if absentes := {*CLE, "score"} - set(d.columns):
        raise SystemExit(f"{chemin} : colonnes absentes : {', '.join(sorted(absentes))}")
    d = d[[*CLE, "score"]].astype({"start_s": float, "score": float})
    if not d["start_s"].isin(J.DEBUTS).all():
        raise SystemExit(f"{chemin} : start_s doit valoir 0, 30, 60 ou 90")
    if d.duplicated(CLE).any():
        raise SystemExit(f"{chemin} : un extrait a deux scores")
    if not np.isfinite(d["score"]).all():
        raise SystemExit(f"{chemin} : score absent ou infini")
    return d


def avec_scores(t: pd.DataFrame, scores: pd.DataFrame, nom: str) -> pd.DataFrame:
    out = t.merge(scores, on=CLE, how="left")
    if n := int(out["score"].isna().sum()):
        raise SystemExit(f"{nom} : {n} extrait(s) du test sans score")
    return out


def juger(t: pd.DataFrame, scores: dict[str, pd.DataFrame], seuils: list) -> pd.DataFrame:
    """Le tableau de chaque modèle, aux deux unités."""
    parts = []
    for (nom, s), seuil in zip(scores.items(), seuils, strict=True):
        e = avec_scores(t, s, nom)
        for unite, u in zip(UNITES, (e, par_enregistrement(e)), strict=True):
            parts.append(
                tableau(u, seuil, unite).assign(
                    modele=nom, seuil=np.nan if seuil is None else seuil
                )
            )
    out = pd.concat(parts, ignore_index=True)
    return out[["modele", "seuil", *(c for c in out if c not in ("modele", "seuil"))]]


def lire_seuil(texte: str) -> float | None:
    if texte == "aucun":
        return None
    seuil = float(texte)
    if not np.isfinite(seuil):
        raise ValueError(texte)
    return seuil


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--scores", type=Path, nargs="+", required=True)
    ap.add_argument("--seuil", type=lire_seuil, nargs="+", default=None,
                    help="un par fichier de scores, ou « aucun »")  # fmt: skip
    ap.add_argument("--cadre", type=Path, default=J.SORTIES / "file_proposee" / "cadre.parquet")
    ap.add_argument("--sans-complement", action="store_true")
    args = ap.parse_args()
    jugement.refuser_si_juge()
    if len(args.scores) > jugement.MODELES_MAX:
        ap.error(f"{jugement.MODELES_MAX} modèles au plus : chaque modèle de plus use le test")
    seuils = args.seuil or [None] * len(args.scores)
    if len(seuils) != len(args.scores):
        ap.error("--seuil : un par fichier de scores, « aucun » pour un modèle qui n'en a pas")
    scores = {c.stem: lire_scores(c) for c in args.scores}
    if len(scores) != len(args.scores):
        ap.error("deux fichiers de scores portent le même nom")

    cfg, con = J.ouvrir()
    cadre = None if args.sans_complement else pd.read_parquet(args.cadre)
    t = assembler(J.verite_test(con, J.enregistrements(con, cfg)), cadre, *J.annotations(con))
    for nom, s in scores.items():
        avec_scores(t, s, nom)
    # Tout est là : le verrou est posé ici, avant la première mesure.
    ouvert = jugement.ouvrir(
        "scripts/jeux_v2/mesurer.py",
        jeu="test_v1 seul" if cadre is None else "test_v1 et son complément",
        cadre=None if cadre is None else args.cadre.name,
        modeles=[
            {"scores": c.name, "sha256": hashlib.sha256(c.read_bytes()).hexdigest(), "seuil": s}
            for c, s in zip(args.scores, seuils, strict=True)
        ],
    )
    out = juger(t, scores, seuils)
    sans_vide = out.astype(object).where(out.notna(), None)
    jugement.terminer(ouvert, sans_vide.to_dict("records"))
    print(out.round(3).to_string(index=False))
    print(
        "Le seuil est réglé sur des extraits de 30 s : par enregistrement de 2 minutes, il donne "
        f"plus d'alertes.\nMesures : {jugement.RESULTATS}\n"
        f"Verrou, à committer et pousser maintenant : {jugement.VERROU}"
    )


if __name__ == "__main__":
    main()
