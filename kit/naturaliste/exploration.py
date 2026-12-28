"""Les tables des autres vues de la carte : liste des points, jours et enregistrements d'un point,
tableau croisé. Tout part de la `Vue`, où un réservé n'a ni score ni statut : rien ici ne peut le
montrer, et les comptes le laissent de côté."""

from __future__ import annotations

import pandas as pd

from kit.naturaliste import courbes, style, textes
from kit.naturaliste.donnees import Vue

COLONNES_CROISEES = ("mois", "heures")
SANS_DATE = "sans date"
BORNES_PARTS = (0.10, 0.50)  # part des enregistrements avec détection : trois teintes


def analyses(rec: pd.DataFrame) -> pd.Series:
    """Vrai pour un enregistrement analysé et montrable. La colonne a trois valeurs : vide pour un
    réservé."""
    return rec["analyse"].fillna(False).astype(bool)


def detectes(rec: pd.DataFrame) -> pd.Series:
    """Avec détection : la cible y a été entendue, ou le modèle le signale et aucune écoute ne l'a
    démenti."""
    signale = (rec["statut"] == "positive").fillna(False) & ~rec["dementi"]
    return analyses(rec) & (signale | (rec["ecoute"] == "entendu"))


def entendu_connu(points: pd.DataFrame) -> pd.Series:
    """Le nombre d'enregistrements où la cible a été entendue veut-il dire quelque chose ? Seulement
    si l'on a écouté ici, ou si elle y est confirmée (réservés compris)."""
    return (points[["n_ecoutes", "n_ecoutes_partiel", "n_entendus"]] > 0).any(axis=1)


def liste(points: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par point, dans l'ordre de `points` (l'état le plus fort d'abord). Ce qui n'a pas
    été cherché, ou qu'on n'a pas le droit de montrer, est vide, pas nul."""
    connus = points["n_analyses"] > 0
    ecoutes = points["n_ecoutes"] + points["n_ecoutes_partiel"]
    entendus = entendu_connu(points)
    return pd.DataFrame({
        "signe": [style.image(textes.signe(p), int(p["teinte"])) for _, p in points.iterrows()],
        "etat": [textes.typo(textes.libelle(p)) for _, p in points.iterrows()],
        "site": points["site"], "enregistreur": points["enregistreur"],
        "debut": points["debut"], "fin": points["fin"],
        "enregistrements": points["n_enregistrements"],
        "analyses": points["n_analyses"].where(connus).astype("Int64"),
        "detections": (points["n_detections"] + points["n_isoles"]).where(connus).astype("Int64"),
        "ecoutes": ecoutes.where(connus | ecoutes.gt(0)).astype("Int64"),
        "entendus": points["n_entendus"].where(entendus).astype("Int64"),
        "dementis": (points["n_dementis"] + points["n_isoles_dementis"])
        .where(connus).astype("Int64"),
        # Une présence confirmée sur un point qui sert à évaluer le modèle : pourquoi sans score.
        "score": textes.notes(points["score_max"]).mask(
            (points["etat"] == "confirmee") & (points["n_utilisables"] == 0)
            & (points["n_reserves"] > 0), "Réservé"),
    }).reset_index(drop=True)  # fmt: skip


def jours(rec: pd.DataFrame) -> pd.DataFrame:
    """Les jours d'un point, dans l'ordre : `jour` (AAAA-MM-JJ ou « sans date »), `n`, `analyses`,
    `detections`, `reserves`."""
    t = pd.DataFrame({
        "jour": rec["debut_local"].dt.strftime("%Y-%m-%d").fillna(SANS_DATE),
        "analyses": analyses(rec), "detections": detectes(rec), "reserves": rec["reserve"],
    })  # fmt: skip
    sortie = t.groupby("jour").agg(
        n=("jour", "size"), analyses=("analyses", "sum"), detections=("detections", "sum"),
        reserves=("reserves", "sum"),
    )  # fmt: skip
    return sortie.reset_index()  # « sans date » se range après les chiffres


def du_jour(rec: pd.DataFrame, jour: str, conclut: bool = True) -> pd.DataFrame:
    """Les enregistrements d'un jour, par heure : `id, heure, duree_s, score, ecoute, etat`. `etat`
    est ce qu'en dit le modèle, quoi que l'écoute ait dit ensuite, ou pourquoi il n'en dit rien ;
    vide si le modèle ne permet pas de conclure (`conclut` faux)."""
    dates = rec["debut_local"].dt.strftime("%Y-%m-%d").fillna(SANS_DATE)
    r = rec[dates == jour].sort_values(["debut_local", "id"])
    dit = {"positive": "Détection", "suspect": "Signal isolé", "negative": "Non signalé"}
    etat = r["statut"].map(dit if conclut else {}).astype(object).where(analyses(r)).fillna("")
    etat[~analyses(r)] = "Pas encore analysé"
    etat[r["ecarte"]] = "Son inutilisable"
    etat[r["sourd"]] = "Son trop aigu pour l'enregistreur"
    etat[r["reserve"]] = "Réservé à l'évaluation"
    return pd.DataFrame({
        "id": r["id"],
        "heure": r["debut_local"].dt.strftime("%H:%M").where(
            r["debut_local"].notna(), r["chemin"].map(textes.nom_de_fichier)),
        "duree_s": r["duree_s"],
        "score": textes.notes(r["note"]),
        "etat": etat.map(textes.typo),
        "ecoute": r["ecoute"].map(textes.ECOUTES),
    }).reset_index(drop=True)  # fmt: skip


def croiser(vue: Vue, points: pd.DataFrame, colonnes: str = "mois") -> pd.DataFrame:
    """Le tableau croisé, au format long : `site, colonne, n, analyses, detections`. Une case sans
    enregistrement n'a pas de ligne : rien n'y a été cherché, ce n'est pas un zéro. Les réservés,
    les écartés et les sans date n'y sont pas (`hors_tableau` les compte). Par heure, un long
    fichier compte à chacune de ses heures, comme dans la fiche (`courbes.tranches`)."""
    if colonnes not in COLONNES_CROISEES:
        raise ValueError(f"colonnes inconnues : {colonnes!r}")
    r = vue.enregistrements
    r = r[r["point"].isin(points["id"]) & ~r["reserve"] & ~r["ecarte"] & r["debut_local"].notna()]
    t = pd.DataFrame({
        "id": r["id"], "site": r["site"], "jeu": r["jeu"], "quand": r["debut_local"],
        "duree_s": r["duree_s"], "analyses": analyses(r), "detections": detectes(r),
    })  # fmt: skip
    if colonnes == "heures" and t["analyses"].any():
        vus = courbes.tranches(vue, t[t["analyses"]].rename(columns={"detections": "detecte"}))
        vus = vus.rename(columns={"detecte": "detections"}).assign(
            analyses=True, site=vus["id"].map(t.set_index("id")["site"])
        )
        t = pd.concat([vus, t[~t["analyses"]]])[["site", "quand", "analyses", "detections"]]
    d = t["quand"].dt
    t = t.assign(colonne=d.strftime("%Y-%m") if colonnes == "mois" else d.hour)
    return t.groupby(["site", "colonne"], as_index=False).agg(
        n=("analyses", "size"), analyses=("analyses", "sum"), detections=("detections", "sum")
    )


def hors_tableau(vue: Vue, points: pd.DataFrame) -> dict[str, int]:
    """Ce que le tableau croisé laisse de côté : `reserves`, `ecartes`, `sans_date`, et ceux qui
    attendent d'être analysés, `a_analyser` (0 quand aucun ne l'est : chaque case le dit déjà)."""
    r = vue.enregistrements[vue.enregistrements["point"].isin(points["id"])]
    libre = ~r["reserve"] & ~r["ecarte"]
    return {
        "reserves": int((r["reserve"] & ~r["ecarte"]).sum()),
        "ecartes": int(r["ecarte"].sum()),
        "sans_date": int((libre & r["debut_local"].isna()).sum()),
        "a_analyser": int((libre & r["debut_local"].notna() & ~analyses(r)).sum())
        if analyses(r).any()
        else 0,
    }


def teinte_de(part: float) -> str:
    """Fond d'une case du tableau croisé, selon la part des enregistrements avec détection. Zéro
    reste blanc."""
    if not part > 0:
        return style.BLANC
    return style.PARTS[sum(part >= b for b in BORNES_PARTS)]
