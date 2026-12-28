"""Les séries d'un point d'écoute : par heure, par mois, par jour. Aucune lecture de scores ici,
sauf par `activity.hourly_detections` pour les fichiers de plus d'une heure et demie, et seulement
pour des enregistrements que la garde laisse montrer : tout part de `Vue.enregistrements`, où un
réservé n'a déjà plus ni statut, ni note.

Un enregistrement compte comme « avec détection » s'il est signalé et non démenti, ou si la cible y
a été entendue. Une heure ou un mois sans enregistrement est un blanc, jamais un zéro.

L'intervalle est celui de Wilson à 95 %, sur les **jours** et non sur les enregistrements : deux
fichiers de la même heure du même jour ne sont pas deux preuves. C'est un choix prudent.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from kit.evaluation.evaluate import wilson_interval
from kit.naturaliste import textes
from kit.naturaliste.donnees import Vue, moments_entendus, signales_restants
from kit.results.activity import MIN_DATED

MIN_JOURS = 3  # sous ce nombre de jours, une heure ou un mois n'a pas d'intervalle
MOIS_MIN, JOURS_PAR_MOIS = 3, 5  # une saison demande trois mois d'au moins cinq jours
SERIE = ["k", "n", "jours", "part", "bas", "haut"]


def _analyses(vue: Vue, point: str) -> pd.DataFrame:
    """Les enregistrements analysés, montrables et datés du point : `id, jeu, quand, detecte`."""
    r = vue.du_point(point)
    r = r[r["analyse"].fillna(False).astype(bool) & r["debut_local"].notna()]
    detecte = (r["ecoute"] == "entendu") | ((r["statut"] == "positive") & ~r["dementi"])
    return pd.DataFrame({
        "id": r["id"], "jeu": r["jeu"], "quand": r["debut_local"], "duree_s": r["duree_s"],
        "detecte": detecte.astype(bool),
    }).reset_index(drop=True)  # fmt: skip


def _longs(durees: pd.Series) -> pd.Series:
    from kit.results.activity import SPLIT_S

    return durees >= 1.5 * SPLIT_S


def decoupes(vue: Vue, point: str) -> bool:
    """Des fichiers de ce point comptent-ils à chacune de leurs heures ? `par_heure` compte alors
    des heures d'enregistrement, et non des enregistrements."""
    return vue.conclut and bool(_longs(_analyses(vue, point)["duree_s"]).any())


def tranches(vue: Vue, t: pd.DataFrame) -> pd.DataFrame:
    """Un fichier de plusieurs heures compte à chacune de ses heures, pas à celle de son début :
    le découpage du kit (`activity.hourly_detections`). `t` : `id, jeu, quand, duree_s, detecte`.
    Le kit marque une heure dès un passage signalé : seules comptent ici les heures d'un
    enregistrement qui est une détection, non démentie, où il reste un passage signalé qu'aucune
    écoute n'a démenti, et celles où la cible a été entendue."""
    from kit.results.activity import hourly_detections

    if not vue.conclut or not _longs(t["duree_s"]).any():
        return t
    decisions = pd.DataFrame({
        "recording_id": t["id"], "dataset": t["jeu"], "detected": t["detecte"],
        # Déjà en heure locale : on la donne comme UTC, avec un décalage nul.
        "start_utc": t["quand"].dt.strftime("%Y-%m-%dT%H:%M:%S"),
        "hour": t["quand"].dt.hour, "day": t["quand"].dt.strftime("%Y-%m-%d"),
        "month": t["quand"].dt.strftime("%Y-%m"),
    })  # fmt: skip
    with vue.projet.lire() as con:
        if con is None:
            return t
        decoupe, _ = hourly_detections(con, decisions, vue.modele.id, vue.modele.seuil, 0.0)
    sortie = pd.DataFrame({
        "id": decoupe["recording_id"],
        "quand": pd.to_datetime(decoupe["start_utc"], utc=True, format="ISO8601").dt.tz_localize(
            None
        ),
        "detecte": decoupe["detected"].astype(bool),
    }).reset_index(drop=True)  # fmt: skip
    longs = sortie["id"].isin(t.loc[_longs(t["duree_s"]), "id"])
    detectes = set(t.loc[t["detecte"], "id"]) & set(sortie.loc[longs, "id"])
    marques = [
        signales_restants(vue.projet, vue.modele, vue.cible, detectes),
        moments_entendus(vue.projet, vue.cible, detectes)[["recording_id", "start_s"]],
    ]
    marques = pd.concat([m for m in marques if len(m)] or marques[:1])
    sortie.loc[longs, "detecte"] = False
    debuts = t.set_index("id")["quand"]
    for rid, siennes in marques.groupby("recording_id"):
        heures = sortie.loc[sortie["id"] == rid, "quand"].sort_values()
        instants = debuts[rid] + pd.to_timedelta(siennes["start_s"].astype(float), unit="s")
        rangs = np.unique(np.searchsorted(heures.to_numpy(), instants.to_numpy(), "right") - 1)
        sortie.loc[heures.index[rangs[rangs >= 0]], "detecte"] = True
    return sortie


def _parts(table: pd.DataFrame) -> pd.DataFrame:
    """Ajoute `part, bas, haut` à une table `k, n, jours`."""
    part = table["k"] / table["n"].where(table["n"] > 0)
    bornes = [
        wilson_interval(p * j, int(j)) if j >= MIN_JOURS and p == p else (np.nan, np.nan)
        for p, j in zip(part, table["jours"], strict=True)
    ]
    return table.assign(
        part=part,
        bas=[max(0.0, b) if b == b else b for b, _ in bornes],
        haut=[min(1.0, h) if h == h else h for _, h in bornes],
    )


def empechement(vue: Vue, point: str) -> str | None:
    """Pourquoi ce point n'a pas de courbe, en une phrase ; None s'il peut en avoir une."""
    r = vue.du_point(point)
    analyses = r[r["analyse"].fillna(False).astype(bool)]
    if vue.modele is not None and not vue.conclut:
        return "Pas de courbe : ce modèle ne permet pas de conclure."
    if vue.modele is None:
        return "Pas encore de courbe : aucun modèle n'est en service."
    if analyses.empty and (~r["reserve"] & ~r["ecarte"]).any() and not vue.garde.scores_masques:
        return "Pas encore de courbe : les enregistrements de ce point ne sont pas analysés."
    if analyses.empty:
        return "Pas de courbe : aucun résultat à montrer pour ce point."
    dates = int(analyses["debut_local"].notna().sum())
    if dates < MIN_DATED:
        combien = textes.compte(dates, "enregistrement analysé et daté",
                                "enregistrements analysés et datés")  # fmt: skip
        return f"Pas de courbe : {combien}, il en faut {MIN_DATED}."
    return None


def rien(p: pd.Series, heures: pd.DataFrame, jours: pd.DataFrame) -> str:
    """La phrase qui remplace des courbes nulles, avec l'effort."""
    n, h, j = int(jours["n"].sum()), int((heures["n"] > 0).sum()), int((jours["n"] > 0).sum())
    combien = textes.compte(n, "enregistrement analysé et daté", "enregistrements analysés et "
                            "datés")  # fmt: skip
    effort = f"{combien} : {textes.compte(j, 'jour')}, {textes.compte(h, 'heure')} de la journée"
    if isoles := int(p["n_isoles"]):
        combien = textes.compte(isoles, "signal isolé", "signaux isolés")
        return f"Aucune détection franche ; {combien}. {effort}."
    if faux := int(p["n_dementis"]):
        toutes = "elle a été écartée" if faux < 2 else "toutes ont été écartées"
        return f"{textes.compte(faux, 'détection')} : {toutes} à l'écoute. {effort}."
    return f"Aucune détection, sur {effort}."


def par_heure(vue: Vue, point: str) -> pd.DataFrame:
    """`heure, k, n, jours, part, bas, haut`, 24 lignes. `part` = k / n ; NaN sans
    enregistrement ; `bas` et `haut` NaN sous `MIN_JOURS` jours."""
    t = tranches(vue, _analyses(vue, point))
    groupes = t.assign(jour=t["quand"].dt.normalize()).groupby(t["quand"].dt.hour)
    table = groupes.agg(k=("detecte", "sum"), n=("detecte", "size"), jours=("jour", "nunique"))
    table = table.reindex(range(24), fill_value=0).astype(int).rename_axis("heure").reset_index()
    return _parts(table)[["heure", *SERIE]]


def par_jour(vue: Vue, point: str) -> pd.DataFrame:
    """`jour, k, n, jours, part, bas, haut`, du premier au dernier jour, sans intervalle : un jour
    seul ne se répète pas."""
    t = _analyses(vue, point)
    if t.empty:
        return pd.DataFrame(columns=["jour", *SERIE])
    table = t.groupby(t["quand"].dt.normalize())["detecte"].agg(k="sum", n="size")
    tous = pd.date_range(table.index.min(), table.index.max(), freq="D")
    table = table.reindex(tous, fill_value=0).astype(int).rename_axis("jour").reset_index()
    return _parts(table.assign(jours=(table["n"] > 0).astype(int)))[["jour", *SERIE]]


def par_mois(vue: Vue, point: str) -> pd.DataFrame | str:
    """`mois, k, n, jours, part, bas, haut` : part des **jours** avec au moins une détection (`n` =
    `jours`), mois du calendrier dans l'ordre. Une phrase quand la période est trop courte."""
    jours = par_jour(vue, point)
    jours = jours[jours["n"] > 0]
    par = jours.assign(vu=jours["k"] > 0).groupby(pd.to_datetime(jours["jour"]).dt.to_period("M"))
    table = par["vu"].agg(k="sum", n="size")
    if (table["n"] >= JOURS_PAR_MOIS).sum() < MOIS_MIN:
        n = len(jours)
        return f"{textes.compte(n, 'jour')} d'enregistrement : trop court pour une saison."
    tous = pd.period_range(table.index.min(), table.index.max(), freq="M")
    table = table.reindex(tous, fill_value=0).astype(int).rename_axis("mois").reset_index()
    table["mois"] = table["mois"].dt.to_timestamp()
    return _parts(table.assign(jours=table["n"]))[["mois", *SERIE]]


def effort_inegal(vue: Vue, point: str) -> bool:
    """Le nombre d'enregistrements par jour varie-t-il du simple au double d'un mois à l'autre ?
    Un jour très échantillonné a plus de chances d'avoir une détection."""
    jours = par_jour(vue, point)
    jours = jours[jours["n"] > 0]
    if jours.empty:
        return False
    medianes = jours.groupby(pd.to_datetime(jours["jour"]).dt.to_period("M"))["n"].median()
    return bool(medianes.max() > 2 * medianes.min())


def niveau_fausses_alertes(vue: Vue, point: str) -> float | None:
    """Part des enregistrements du point que des fausses alertes seules peuvent signaler : le nombre
    de la phrase d'état (`alertes_attendues`), pour que le dessin dise la même chose qu'elle. None
    s'il n'est pas connu, ou si les fichiers sont découpés par heure."""
    p = vue.point(point)
    if pd.isna(p["alertes_attendues"]) or decoupes(vue, point):
        return None
    return int(p["alertes_attendues"]) / int(p["n_analyses"])


def niveau_par_jour(vue: Vue, point: str) -> float | None:
    """Part des jours que des fausses alertes seules peuvent marquer : il suffit d'une dans la
    journée. Pour un jour ordinaire du point (nombre médian d'enregistrements), en supposant les
    fausses alertes sans lien entre elles."""
    niveau, jours = niveau_fausses_alertes(vue, point), par_jour(vue, point)
    n = jours.loc[jours["n"] > 0, "n"].median()
    return None if niveau is None or n != n else float(1 - (1 - niveau) ** n)


def heures_du_lieu(vue: Vue, jeu: str) -> str:
    """« heure locale (UTC−3) », ou l'aveu que le décalage du lieu n'est pas réglé."""
    from kit.application.donnees import site_offset
    from kit.core.heures import dataset_offsets, nfc_name, utc_offsets

    cfg = vue.projet.cfg
    if nfc_name(jeu) not in dataset_offsets(cfg) and not site_offset(cfg)[1]:
        return "heure UTC : l'heure du lieu n'est pas réglée"
    ecart = float(utc_offsets(cfg, pd.Series([jeu])).iloc[0])
    if not ecart:
        return "heure locale (UTC)"
    heures, minutes = divmod(round(abs(ecart) * 60), 60)
    signe = "+" if ecart > 0 else "\u2212"
    return f"heure locale (UTC{signe}{heures}{f':{minutes:02d}' if minutes else ''})"
