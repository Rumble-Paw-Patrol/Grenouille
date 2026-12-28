"""Les points d'écoute : période de pose, état, protocole.

Point = (jeu, site, enregistreur, période). Le même enregistreur sert à plusieurs endroits, et au
même endroit à plusieurs dates.

**Période**, dans l'ordre : les dates de la table des positions ; celles du relevé (`qc.surveys`) ;
sinon on coupe la suite des enregistrements d'un même lieu
- après plus de `TROU_J` jours sans enregistrement (convention : plus long qu'une carte pleine,
  plus court que l'écart entre deux campagnes) ;
- après plus d'un jour si l'enregistreur a servi ailleurs entre-temps. Un jour, parce que beaucoup
  de projets nomment « M1 » le premier micro de chaque site : deux homonymes qui tournent en même
  temps s'entrelacent à l'heure, et couperaient sinon à chaque enregistrement.

**État**, pour une cible et un modèle : `etats`, règles lues de haut en bas, la première vraie
l'emporte (`ETATS`). Seule une oreille confirme. Le mot « absent » n'existe pas ici.
"""

from __future__ import annotations

import hashlib
from typing import Any

import numpy as np
import pandas as pd

from kit.naturaliste import positions as table_positions

TROU_J = 14
MIDI = pd.Timedelta(hours=12)
JOURS_PEU = 5  # sous ce nombre de jours analysés : « peu de données »
NOMBRE_PEU = 30  # la même chose pour des enregistrements sans date
# Ressemblance des enregistrements d'un même point (corrélation intra-groupe) dans la loi des
# fausses alertes : un son trompeur les concentre sur quelques points. Convention, faute de mesure.
RESSEMBLANCE = 0.05
PREMIERE_DATE = pd.Timestamp("2000-01-01")
BORNES_TEINTES = (1.0, 2.5, 4.0)  # note la plus haute d'un point « aucune » : quatre teintes
# Un taux de fausses alertes par enregistrement ne vaut que pour des durées proches de celles où il
# a été mesuré : une heure donne soixante fois plus d'occasions de se tromper qu'une minute.
PLUS_LONG = 1.5
TROP_LONGS = 0.1  # part de fichiers trop longs au-delà de laquelle un point n'a plus de taux

# Du plus fort au plus faible : l'ordre des listes, et l'inverse de celui du dessin.
ETATS = (
    "confirmee",  # une oreille a entendu la cible
    "probable",  # plus de détections que les fausses alertes n'en expliquent, aucune démentie
    "a_verifier",  # au moins une détection, un signal isolé ou un doute d'écoute
    "aucune",  # analysé, rien de signalé
    "non_analysee",  # aucun enregistrement passé par ce modèle
    "inutilisable",  # aucun son qui se lise : tous illisibles ou écartés par leur contrôle
    "reservee",  # tout le point sert à évaluer le modèle
    "sans_seuil",  # le modèle ne permet pas de conclure
    "masquee",  # la liste des réservés est introuvable : aucun score ne se montre
)

# Colonnes d'état et de nombre de la table des points, à côté de l'identité et de la position.
COLONNES_POINTS = [
    "id", "jeu", "site", "enregistreur", "debut", "fin", "latitude", "longitude", "position",
    "etat", "teinte", "peu_de_donnees", "n_enregistrements", "n_ecartes", "n_illisibles",
    "n_sourds", "n_reserves",
    "n_utilisables", "n_analyses", "n_jours_analyses", "n_jours_favorables", "n_detections",
    "n_isoles", "n_douteux", "n_ecoutes", "n_ecoutes_partiel", "n_entendus",
    "n_entendus_reserves", "n_dementis", "n_isoles_dementis", "n_notes", "score_max",
    "score_moyen", "id_score_max", "alertes_attendues", "mesure_s",
]  # fmt: skip


# --- Périodes de pose -----------------------------------------------------------------------------


def maintenant() -> pd.Timestamp:
    return pd.Timestamp.now()


def date_possible(dates: pd.Series) -> pd.Series:
    """Faux pour une date d'avant 2000 ou d'après aujourd'hui (un jour de marge pour le décalage
    horaire) : un enregistreur dont l'horloge s'est remise à zéro. Son heure ne vaut rien non plus,
    et l'enregistrement compte partout comme s'il n'avait pas de date."""
    return dates.between(PREMIERE_DATE, maintenant() + pd.Timedelta(days=1))


def _ailleurs(t: pd.DataFrame, avant: np.ndarray) -> np.ndarray:
    """Pour chaque ligne à éprouver (`avant` : la ligne précédente est du même lieu, plus d'un jour
    plus tôt), l'enregistreur a-t-il servi ailleurs entre les deux ?"""
    sortie = np.zeros(len(t), dtype=bool)
    lignes = np.flatnonzero(avant)
    if not len(lignes):
        return sortie
    temps = t["debut_local"].to_numpy().astype("datetime64[s]").astype("int64")
    micros = t["enregistreur"].to_numpy()
    concernes = set(micros[lignes])
    dates = {m: np.sort(temps[g]) for m, g in t.groupby("enregistreur").indices.items()
             if m in concernes}  # fmt: skip
    for i in lignes:
        suite = dates[micros[i]]
        entre = np.searchsorted(suite, temps[i], "left") - np.searchsorted(
            suite, temps[i - 1], "right"
        )
        sortie[i] = entre > 0
    return sortie


def _periodes_datees(
    rec: pd.DataFrame, positions: pd.DataFrame, releves: dict[tuple[str, str | None], tuple]
) -> pd.Series:
    """Période écrite par quelqu'un (table des positions, puis relevé), « » si aucune."""
    periode = pd.Series("", index=rec.index, dtype=object)
    jour = rec["debut_local"].dt.normalize()
    if releves:
        for (releve, site), (debut, fin) in sorted(releves.items(), key=lambda r: r[0][1] or ""):
            oui = (rec["releve"] == releve) & jour.between(debut, fin)
            if site is not None:
                oui &= rec["site"].map(table_positions.cle) == table_positions.cle(site)
            periode[oui] = f"releve:{releve}:{debut:%Y%m%d}"
    datees = positions[positions["debut"].notna() | positions["fin"].notna()]
    if len(datees):
        site, micro = (
            rec["site"].map(table_positions.cle),
            rec["enregistreur"].map(table_positions.cle),
        )
        for i, p in enumerate(datees.itertuples()):
            oui = (site == table_positions.cle(p.site)) & (
                micro == table_positions.cle(p.enregistreur)
            )
            if p.jeu:
                oui &= rec["jeu"].map(table_positions.cle) == table_positions.cle(p.jeu)
            if pd.notna(p.debut):
                oui &= jour >= p.debut
            if pd.notna(p.fin):
                oui &= jour <= p.fin
            periode[oui & jour.notna()] = f"position:{i}"
    return periode


def attribuer(
    rec: pd.DataFrame,
    positions: pd.DataFrame,
    releves: dict[tuple[str, str | None], tuple] | None = None,
) -> pd.Series:
    """Identifiant du point de chaque enregistrement. `rec` : `jeu, site, enregistreur, lieu,
    debut_local` (heure locale, NaT sans date) et `releve` si `releves` est donné. L'identifiant
    vient du lieu et du premier jour : il change si l'on ajoute des enregistrements plus anciens,
    donc rien de durable ne s'y accroche. Sans date, deux dossiers (jeux) d'un même enregistreur au
    même site ne se distinguent par rien à l'écran : ils font un seul point."""
    if rec.empty:
        return pd.Series(dtype=object, index=rec.index)
    t = rec.assign(ecrite=_periodes_datees(rec, positions, releves or {}))
    sans_date = t["debut_local"].isna()
    ici = (
        "|" + t["site"].map(table_positions.cle) + "|" + t["enregistreur"].map(table_positions.cle)
    )
    t["lieu"] = t["lieu"].mask(sans_date, ici)
    t = t.sort_values(["lieu", "debut_local"], kind="stable")
    memes = (t["lieu"] == t["lieu"].shift()).to_numpy()
    ecart = t["debut_local"].diff().where(memes)
    date = t["debut_local"].notna().to_numpy()
    date_avant = np.r_[False, date[:-1]]
    libre = (t["ecrite"] == "").to_numpy()
    change = (t["ecrite"] != t["ecrite"].shift()).to_numpy()
    un_jour = (ecart > pd.Timedelta(days=1)).to_numpy()
    coupe = (
        ~memes
        | change
        | (memes & date_avant & ~date)  # les enregistrements sans date sont rangés à la fin
        | (libre & (ecart > pd.Timedelta(days=TROU_J)).to_numpy())
        | (libre & _ailleurs(t, memes & un_jour))
    )
    rang = np.cumsum(coupe)
    # Une même période écrite, interrompue par des lignes hors de ses dates, reste une seule.
    cle = np.where(libre, [f"libre:{r}" for r in rang], t["ecrite"])
    t = t.assign(cle=cle)
    premier = t.groupby(["lieu", "cle"])["debut_local"].transform("min")
    noms_jours = {d: f"{d:%Y%m%d}" for d in premier.dt.normalize().dropna().unique()}
    jour = premier.dt.normalize().map(noms_jours).fillna("sans date")
    # Deux périodes d'un lieu qui commencent le même jour (dates écrites qui se touchent).
    texte = t["lieu"].astype(str) + "|" + jour
    doubles = t.assign(texte=texte).groupby("texte")["cle"].transform("nunique") > 1
    texte = texte.where(~doubles, texte + "|" + t["cle"])
    noms = {v: hashlib.sha256(v.encode()).hexdigest()[:12] for v in texte.unique()}
    return texte.map(noms).reindex(rec.index)


# --- États ----------------------------------------------------------------------------------------


def alertes_attendues(n: int, taux: float | None) -> int | None:
    """Nombre de détections que des fausses alertes seules peuvent donner sur `n` enregistrements :
    97,5e centile d'une loi bêta-binomiale, plus large que la binomiale parce que le taux change
    d'un point à l'autre (`RESSEMBLANCE`). None : taux non mesuré par enregistrement."""
    if taux is None or n <= 0:
        return None
    if not 0 < taux < 1:
        return int(n * taux)
    from scipy.stats import betabinom

    poids = 1 / RESSEMBLANCE - 1
    return int(betabinom.ppf(0.975, n, taux * poids, (1 - taux) * poids))


def taux_par_enregistrement(modele: Any, duree_s: float | None) -> float | None:
    """Fausses alertes par enregistrement, borne haute ; None si le modèle n'a pas été mesuré
    ainsi (seuil choisi par passage et modèle entraîné sans l'application), ou l'a été sur des
    enregistrements bien plus courts (`mesure_trop_courte`)."""
    if modele is None or modele.fausses_alertes is None:
        return None
    if modele.unite_alertes in ("recording", None):
        return None if mesure_trop_courte(modele, duree_s) else modele.fausses_alertes
    if not modele.extrait_s or not duree_s or not np.isfinite(duree_s):
        return None
    return min(1.0, max(1.0, np.ceil(duree_s / modele.extrait_s)) * modele.fausses_alertes)


def _taux_du_point(modele: Any, durees: pd.Series) -> tuple[float | None, bool]:
    """(fausses alertes attendues par enregistrement du point, sont-elles tues parce que trop de
    fichiers dépassent la durée de mesure ?). La moyenne du taux de chacun : au même point, des
    fichiers d'une heure peuvent se mêler à des fichiers d'une minute, et porter à eux seuls les
    détections. Au-delà de `TROP_LONGS`, aucun taux ne vaut pour le tout."""
    if not len(durees):
        return None, False
    if np.mean([mesure_trop_courte(modele, d) for d in durees]) > TROP_LONGS:
        return None, True
    connus = [t for t in (taux_par_enregistrement(modele, d) for d in durees) if t is not None]
    if len(connus) < (1 - TROP_LONGS) * len(durees):
        return None, False
    return float(np.mean(connus)), False


def _vus_aux_bonnes_heures(
    debuts: pd.Series, durees: pd.Series, heures: tuple[tuple[float, float], ...]
) -> pd.Series:
    """L'enregistrement couvre-t-il, du début à la fin, un moment de ces plages ? Un fichier de
    24 h commencé à midi couvre la nuit."""
    from kit.core.heures import split_ranges

    h = debuts.dt.hour + debuts.dt.minute / 60
    fin = h + durees.fillna(0) / 3600
    oui = pd.Series(False, index=debuts.index)
    for a, b in split_ranges(heures):
        tour = 24 * (np.floor((h - b) / 24) + 1)  # la première de ces plages qui n'est pas finie
        oui |= (a + tour < fin) | (a + tour <= h)
    return oui & debuts.notna()


def mesure_trop_courte(modele: Any, duree_s: float | None) -> bool:
    """Ces enregistrements durent-ils bien plus que ceux où les fausses alertes ont été comptées ?
    Non quand l'une des deux durées n'est pas connue (modèle mesuré avant qu'elle soit gardée)."""
    if modele is None or modele.unite_alertes not in ("recording", None):
        return False
    return bool(modele.mesure_s and duree_s and duree_s > PLUS_LONG * modele.mesure_s)


def etat(ligne: dict[str, Any], modele: Any, masque: bool) -> str:
    """Le code d'état d'un point d'après ses nombres ; règles dans l'ordre de la conception."""
    if ligne["n_entendus"]:
        return "confirmee"
    if masque:
        return "masquee"
    if ligne["n_reserves"] and not ligne["n_utilisables"]:
        return "reservee"
    if not ligne["n_utilisables"]:
        return "inutilisable"
    if not ligne["n_analyses"]:
        return "a_verifier" if ligne["n_douteux"] else "non_analysee"
    if modele.seuil is None:
        return "sans_seuil"
    attendues = ligne["alertes_attendues"]
    # Une détection démentie : le modèle se trompe ici, il ne suffit plus. Un signal isolé démenti
    # n'en dit rien : le modèle n'y voyait pas de détection non plus.
    if attendues is not None and ligne["n_detections"] > attendues and not ligne["n_dementis"]:
        return "probable"
    if ligne["n_detections"] or ligne["n_isoles"] or ligne["n_douteux"]:
        return "a_verifier"
    return "aucune"


def _peu(jours: int, jours_favorables: int | None, analyses: int, dates: int) -> bool:
    if not analyses:
        return False  # pas analysé : c'est l'état qui le dit
    if not dates:
        return analyses < NOMBRE_PEU
    return min(jours, jours if jours_favorables is None else jours_favorables) < JOURS_PEU


def resumer(
    rec: pd.DataFrame,
    positions: pd.DataFrame,
    modele: Any,
    heures: tuple[tuple[float, float], ...] | None,
    entendus: frozenset[str],
    masque: bool,
) -> pd.DataFrame:
    """Une ligne par point (`COLONNES_POINTS`), l'état le plus fort d'abord. `rec` : la table des
    enregistrements de `donnees.charger`, sans aucun score de réservé. `entendus` : entendus à
    l'oreille sur tout le projet, réservés compris : l'oreille suffit."""
    if rec.empty:
        return pd.DataFrame(columns=COLONNES_POINTS)
    jour = rec["debut_local"].dt.normalize()
    analyse = rec["analyse"].fillna(False).astype(bool)
    detecte = analyse & (rec["statut"] == "positive") & ~rec["dementi"]
    isole = analyse & (rec["statut"] == "suspect") & ~rec["dementi"]
    entendu = rec["id"].isin(entendus)
    # Un doute compte partout où une écoute se montre : hors réservés et écartés.
    utilisable = ~rec["reserve"] & ~rec["ecarte"]
    t = pd.DataFrame({
        "point": rec["point"], "jeu": rec["jeu"], "site": rec["site"],
        "enregistreur": rec["enregistreur"], "jour": jour, "duree": rec["duree_s"],
        "n_ecartes": rec["ecarte"], "n_illisibles": rec["illisible"], "n_sourds": rec["sourd"],
        "n_reserves": rec["reserve"] & ~rec["ecarte"],
        "n_utilisables": utilisable, "n_analyses": analyse,
        "n_detections": detecte & ~entendu, "n_isoles": isole & ~entendu,
        "n_douteux": utilisable & (rec["ecoute"] == "pas_sur"),
        # Sans condition d'analyse : dans un projet neuf, on écoute avant d'avoir un modèle.
        "n_ecoutes": utilisable & rec["ecoute_entiere"],
        "n_ecoutes_partiel": utilisable & rec["ecoute"].ne("") & ~rec["ecoute_entiere"],
        "n_entendus": entendu, "n_entendus_reserves": entendu & rec["reserve"],
        "n_dementis": rec["dementi"] & (rec["statut"] == "positive"),
        "n_isoles_dementis": rec["dementi"] & (rec["statut"] == "suspect"),
        # Une détection démentie à l'écoute ne rapproche plus le point d'une présence.
        "note": rec["note"].astype(float).mask(rec["dementi"]),
    })  # fmt: skip
    t["n_notes"] = t["note"].notna()
    groupes = t.groupby("point", sort=False)
    p = groupes.agg(
        jeu=("jeu", "first"), site=("site", "first"), enregistreur=("enregistreur", "first"),
        debut=("jour", "min"), fin=("jour", "max"), duree=("duree", "median"),
        n_enregistrements=("site", "size"),
        **{c: (c, "sum") for c in t.columns if c.startswith("n_")},
        score_max=("note", "max"), score_moyen=("note", "mean"),
    )  # fmt: skip
    vus = t[analyse]
    p["n_jours_analyses"] = vus.groupby("point")["jour"].nunique()
    dates = vus.groupby("point")["jour"].count()
    if heures:
        bonnes = vus[_vus_aux_bonnes_heures(rec["debut_local"], rec["duree_s"], heures)[analyse]]
        favorables = bonnes.groupby("point")["jour"].nunique()
    else:
        favorables = None
    mieux = t[t["n_notes"]].sort_values("note", ascending=False, kind="stable")
    mieux = mieux.drop_duplicates("point")
    p["id_score_max"] = pd.Series(rec.loc[mieux.index, "id"].to_numpy(), index=mieux["point"])
    p["n_jours_analyses"] = p["n_jours_analyses"].fillna(0).astype(int)
    p["n_jours_favorables"] = pd.array(
        [pd.NA if favorables is None else int(favorables.get(i, 0)) for i in p.index], "Int64"
    )
    durees = {i: g.round() for i, g in vus.groupby("point")["duree"]}
    taux = {i: _taux_du_point(modele, durees.get(i, pd.Series(dtype=float))) for i in p.index}
    p["alertes_attendues"] = pd.array(
        [alertes_attendues(int(n), taux[i][0]) for i, n in p["n_analyses"].items()], "Int64"
    )
    p["mesure_s"] = [modele.mesure_s if taux[i][1] else np.nan for i in p.index]
    lignes = p.assign(
        alertes_attendues=[None if pd.isna(a) else int(a) for a in p["alertes_attendues"]]
    ).to_dict("records")
    p["etat"] = [etat(ligne, modele, masque) for ligne in lignes]
    p["teinte"] = np.where(
        p["etat"].eq("aucune") & p["score_max"].notna(),
        np.searchsorted(BORNES_TEINTES, p["score_max"].fillna(0), side="right"), -1,
    )  # fmt: skip
    p["peu_de_donnees"] = [
        _peu(
            int(j),
            None if favorables is None else int(favorables.get(i, 0)),
            int(a),
            int(dates.get(i, 0)),
        )
        for i, j, a in zip(p.index, p["n_jours_analyses"], p["n_analyses"], strict=True)
    ]
    p = p.rename_axis("id").reset_index()
    p = p.join(table_positions.placer(p, positions))
    ordre = p["etat"].map({e: i for i, e in enumerate(ETATS)})
    p = p.assign(_o=ordre, _s=-p["score_max"].fillna(-1)).sort_values(["_o", "_s"], kind="stable")
    return p[COLONNES_POINTS].reset_index(drop=True)


# --- Protocole déduit des fichiers ----------------------------------------------------------------


def _plages(heures: list[int], pas: int) -> list[tuple[int, int]]:
    """Heures de départ réunies en plages `(début, fin)`, minuit compris : deux heures se suivent
    quand `pas` heures au plus les séparent. `[(0, 24)]` : tout le jour."""
    if not heures:
        return []
    suivantes = [*heures[1:], heures[0] + 24]
    trous = [i for i, (a, b) in enumerate(zip(heures, suivantes, strict=True)) if b - a > pas]
    if not trous:
        return [(0, 24)]
    debuts = [heures[(i + 1) % len(heures)] for i in trous]
    fins = {h: heures[i] for h, i in zip(debuts, [*trous[1:], trous[0]], strict=True)}
    return sorted((h, (fins[h] + 1) % 24) for h in debuts)


def _au_programme(plages: list[tuple[int, int]]) -> set[int]:
    """Les heures couvertes par des `_plages`."""
    if plages == [(0, 24)]:
        return set(range(24))
    return {h % 24 for a, b in plages for h in range(a, b if b > a else b + 24)}


def _dans_le_programme(instants: pd.Series, plages: list[tuple[int, int]]) -> np.ndarray:
    """Pour chaque enregistrement, l'écart au précédent compte-t-il dans la régularité ? Non s'il
    saute des heures hors programme : la journée entre deux nuits n'est pas une irrégularité."""
    dedans = _au_programme(plages)
    heures = instants.dt.floor("h")
    ecarts = (heures.diff().dt.total_seconds() / 3600).to_numpy()
    return np.array([
        e == e and all((h - k) % 24 in dedans for k in range(1, int(min(e, 24))))
        for h, e in zip(heures.dt.hour, ecarts, strict=True)
    ], dtype=bool)  # fmt: skip


def _pas_des_jours(instants: pd.Series) -> int:
    """4 quand on enregistre un jour sur quatre ; 1 tous les jours, ou sans régularité."""
    jours = pd.Series(sorted(instants.dt.normalize().unique()))
    ecarts = jours.diff().dt.days.dropna()
    if len(ecarts) < 3:
        return 1
    pas = int(ecarts.mode().iloc[0])
    return pas if (ecarts == pas).mean() >= 0.9 else 1


def protocole(rec: pd.DataFrame) -> dict[str, Any] | None:
    """Ce que les fichiers d'un point disent du programme d'enregistrement ; `rec` : ses lignes de
    `Vue.enregistrements`, réservés et écartés compris (le programme ne dépend pas de l'analyse).

    None sous 20 enregistrements datés. Sinon : `regulier`, `duree_s` et `intervalle_s` (None s'ils
    varient), `continu`, `jour_et_nuit`, `plages` (heures couvertes au moins un jour sur deux :
    `[(18, 6)]`), `pas_jours` (4 : un jour sur quatre, ou une nuit si `par_nuit`), `n_manquants`
    (créneaux sans fichier, ces jours-là seulement), `duree_min_s`, `duree_max_s`. Le premier et le
    dernier jour, souvent incomplets, ne comptent pas quand il y en a au moins trois. La phrase est
    `textes.protocole`."""
    t = rec[rec["debut_local"].notna()].sort_values("debut_local")
    if len(t) < 20:
        return None
    # Une nuit à cheval sur deux dates : comptée de midi à midi, si c'est ce qui la rend régulière.
    decalage, pas_jours = pd.Timedelta(0), _pas_des_jours(t["debut_local"])
    nuits = _pas_des_jours(t["debut_local"] - MIDI) if pas_jours == 1 else 1
    if nuits > 1:
        decalage, pas_jours = MIDI, nuits
    journee = (t["debut_local"] - decalage).dt.normalize()
    if journee.nunique() >= 3:
        dedans = (journee > journee.min()) & (journee < journee.max())
        t, journee = t[dedans], journee[dedans]
    if len(t) < 2:
        return None
    durees = t["duree_s"].round()
    duree = durees.mode().iloc[0] if durees.notna().any() else np.nan
    duree_fixe = bool((durees == duree).mean() >= 0.9)
    ecarts = (t["debut_local"].diff().dt.total_seconds() / 60).round() * 60
    if pas_jours > 1:  # d'un jour enregistré au suivant : le programme le veut
        ecarts = ecarts.where(journee == journee.shift())
    presence = journee.groupby(t["debut_local"].dt.hour).nunique()
    heures = sorted(int(h) for h in presence.index[presence >= journee.nunique() / 2])

    def regularite() -> tuple[float | None, list[tuple[int, int]], bool]:
        """(intervalle le plus courant, plages d'heures, l'intervalle est-il tenu dans celles-ci)"""
        if not ecarts.notna().any():
            return None, _plages(heures, 1), False
        courant = float(ecarts.mode().iloc[0])
        plages = _plages(heures, max(1, round(courant / 3600)))
        siens = ecarts[_dans_le_programme(t["debut_local"], plages)].dropna()
        return courant, plages, bool(len(siens) and (siens == courant).mean() >= 0.9)

    intervalle, plages, intervalle_fixe = regularite()
    if not intervalle_fixe:
        plages = _plages(heures, 1)
    manquants = 0
    if intervalle_fixe and intervalle:
        # Un créneau ne manque que s'il tombe dans les heures du programme.
        instants = t["debut_local"].dt.round("min")
        prevus = pd.date_range(instants.min(), instants.max(), freq=f"{int(intervalle)}s")
        rang = ((prevus - decalage).normalize() - journee.min()).days
        prevus = prevus[prevus.hour.isin(heures) & (rang % pas_jours == 0)]
        manquants = int((~prevus.isin(instants)).sum())
    return {
        "regulier": duree_fixe and intervalle_fixe,
        "duree_s": float(duree) if duree_fixe else None,
        "intervalle_s": intervalle if intervalle_fixe else None,
        "continu": bool(duree_fixe and intervalle_fixe and abs(intervalle - duree) <= 0.05 * duree),
        "jour_et_nuit": plages == [(0, 24)],
        "plages": plages,
        "pas_jours": pas_jours,
        "par_nuit": bool(decalage),
        "n_manquants": manquants,
        "duree_min_s": float(durees.min()),
        "duree_max_s": float(durees.max()),
        "n": len(rec),
    }
