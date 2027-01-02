"""Ce que l'analyse du banc des projets lit à côté des scores, sans rien recalculer : corrections
des jeux publics, fuites du plan « point » déjà calculé, combinaisons manquantes, sons que Perch 2.0
n'a pas pu apprendre. Voir PROTOCOLE.md, notes du 2 janvier 2027.
"""

from __future__ import annotations

from pathlib import Path

import banc_projets as R
import numpy as np
import pandas as pd
import projets as P

DATE_PERCH = "2025-04-01"  # iNaturalist a été pris en mars 2025 (arXiv 2508.04665)


# --- Corrections des jeux -------------------------------------------------------------------------


def lire_corrections(dossier: Path, projet: str) -> pd.DataFrame:
    """La table de `scripts/tirs_pluie_kwata/corriger_bases.py produire`, vérifiée."""
    chemin = Path(dossier) / f"corrections_{projet}.csv"
    if not chemin.exists():
        raise SystemExit(
            f"{chemin} manque : sans lui, les points d'écoute de l'analyse seraient faux. Le "
            f"refaire : corriger_bases.py produire --projet {projet} --sortie {dossier}"
        )
    c = pd.read_csv(chemin, dtype=str, keep_default_na=False)
    etiquettes = c.loc[c["champ"] == "etiquette", "nouvelle"]
    if (
        not c["champ"].isin(["site", "mic_id", "etiquette"]).all()
        or not etiquettes.str.endswith("_uncertain").all()
    ):
        raise SystemExit(f"{chemin} : correction d'un genre que l'analyse ne sait pas appliquer")
    return c


def corriger(e: pd.DataFrame, c: pd.DataFrame | None) -> pd.DataFrame:
    """`e` avec les vrais points d'écoute, et `ecarte` : fichier passé en douteux, qui n'est plus
    noté. Un point s'écrit jeu/site/micro. Rien n'est changé sur le disque."""
    e = e.assign(ecarte=False)
    if c is None or not len(c):
        return e
    c = c[c["recording_id"].isin(e.index)]
    parts = e["point"].str.split("/", expand=True)
    for champ, i in (("site", 1), ("mic_id", 2)):
        g = c[c["champ"] == champ].set_index("recording_id")
        if not len(g):
            continue
        # déjà faite, ou d'une autre base ; un champ vide se lit « nan » d'un côté, vide de l'autre
        if (parts.loc[g.index, i].replace("nan", "") != g["ancienne"].replace("nan", "")).any():
            raise SystemExit(f"{champ} : l'ancienne valeur n'est pas celle des données extraites")
        parts.loc[g.index, i] = g["nouvelle"]
    changes = c.loc[c["champ"] != "etiquette", "recording_id"].unique()
    e.loc[changes, "point"] = parts.loc[changes].agg("/".join, axis=1)
    e.loc[c.loc[c["champ"] == "etiquette", "recording_id"], "ecarte"] = True
    return e


# --- Plan « point » déjà calculé ------------------------------------------------------------------


def fuites(e: pd.DataFrame, r: pd.DataFrame) -> dict[str, dict[str, int]]:
    """{jeu : fichiers notés dont le vrai point d'écoute était aussi à l'apprentissage}.

    `e` : table corrigée, fichiers écartés compris (ils ont été appris) ; `r` : n'importe quel
    résultat du plan « point », ses paquets étant les mêmes pour toutes les combinaisons."""
    tour = r.set_index("recording_id")["tour"].reindex(e.index)
    g = pd.DataFrame({"jeu": e["jeu"], "point": e["point"], "y": e["y"], "tour": tour,
                      "ecarte": e["ecarte"]})[tour.notna()]  # fmt: skip
    a_cheval = g.groupby("point")["tour"].transform("nunique") > 1
    out = {}
    for jeu, h in g[~g["ecarte"]].groupby("jeu"):
        f = a_cheval[h.index]
        out[jeu] = {"fichiers": len(h), "fuite": int(f.sum()), "positifs": int(h["y"].sum()),
                    "fuite_positifs": int((f & (h["y"] == 1)).sum())}  # fmt: skip
    return out


# --- Ce qui manque --------------------------------------------------------------------------------


def etats(projet: str, taches: list[R.Tache], sortie: Path) -> pd.DataFrame:
    """Une ligne par combinaison et par plan : fini, erreur, attend (ses composants) ou manque."""
    lignes = []
    for t in taches:
        etat, detail = "manque", ""
        rapport = R.chemin_erreur(projet, t, sortie)
        if R.chemin_resultat(projet, t, sortie).exists():
            etat = "fini"
        elif rapport.exists():
            etat = "erreur"
            detail = rapport.read_text("utf-8").strip().splitlines()[-1]
        elif t.encodeur.startswith("rang:"):
            etat = "attend ses encodeurs"
        lignes.append({"vague": t.vague, "encodeur": t.encodeur, "tete": t.tete, "plan": t.plan,
                       "etat": etat, "detail": detail})  # fmt: skip
    return pd.DataFrame(lignes)


# --- Perch a-t-il déjà entendu ces sons ? ---------------------------------------------------------


def hors_de_perch(fiches: pd.DataFrame) -> pd.Series:
    """Pour chaque fichier d'iNaturalist (index : recording_id ; colonnes obs_id, date, qualite) :
    « après » (mis en ligne après la copie de mars 2025 : Perch ne l'a pas appris), « non validé »
    (fiche qui n'a pas la qualité « recherche », seule prise par Perch : sans doute pas appris),
    ou « possible ».

    Les numéros d'observation se suivent dans l'ordre de mise en ligne : toute fiche dont le numéro
    dépasse celui d'un son enregistré après `DATE_PERCH` a été mise en ligne après lui."""
    dates = pd.to_datetime(fiches["date"], errors="coerce")
    recentes = fiches.loc[dates >= DATE_PERCH, "obs_id"]
    limite = recentes.min() if len(recentes) else np.inf
    return pd.Series(
        np.select([fiches["obs_id"] >= limite, fiches["qualite"] != "research"],
                  ["après", "non validé"], "possible"),
        index=fiches.index,
    )  # fmt: skip


def lire_fiches(chemin: Path, e: pd.DataFrame) -> pd.Series | None:
    """`hors_de_perch` des fichiers d'iNaturalist de `e` ; None si la table des fiches manque."""
    if not Path(chemin).exists():
        return None
    f = pd.read_csv(chemin).set_index("fid")
    ici = e.index[(e["jeu"] == "inaturalist").to_numpy()]
    if not len(ici) or not ici.isin(f.index).all():
        return None
    return hors_de_perch(f.loc[ici])


FICHES = P.ROOT / "rapports" / "swarm-janvier" / "etude-kwata" / "fichiers.csv"
CORRECTIONS = P.ROOT / "rapports" / "swarm-janvier" / "jeux-corriges"
