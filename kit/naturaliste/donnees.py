"""La seule porte vers les scores et les décisions d'un projet.

Aucun autre module de `kit/naturaliste/` ne lit ces deux tables (un test le vérifie) : la garde du
jeu de test est appliquée ici, à la source, et aucun écran ne peut l'oublier. Un enregistrement
réservé n'a ni score, ni statut, ni note dans ce que ce module rend : des cases vides, pas des
zéros.

**Vitesse.** Relire des millions de scores prend des secondes. Le meilleur score de chaque
enregistrement est donc gardé dans `agregats/scores_<empreinte>.parquet`, effaçable sans perte. Son
empreinte change avec le modèle, les réservés et les décisions, pas avec les écoutes : une réponse
ne fait relire aucun score. Le reste (points, états, écoutes) se refait en mémoire.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.application.donnees import stamp
from kit.naturaliste import modeles as liste_modeles
from kit.naturaliste import points as calcul_points
from kit.naturaliste import positions as table_positions
from kit.naturaliste.fichiers import date_de, ecrire, lire_json
from kit.naturaliste.modeles import Modele
from kit.naturaliste.projet import (
    Garde,
    Projet,
    dates_de_la_garde,
    dates_des_reglages,
    lire_garde,
)

FORMAT = 1  # à changer avec le contenu des fichiers d'agrégats
AGREGATS = "agregats"
ILLISIBLES = "illisibles.json"  # {enregistrement: taille} de ceux que l'encodage n'a pas su lire
ETOUFFES = ("artefact_muffled", "artefact_in_bag")  # son gêné : on n'y prouve aucune absence

COLONNES = [
    "id", "jeu", "site", "enregistreur", "point", "debut_local", "duree_s", "ecarte", "illisible",
    "sourd", "reserve",
    "analyse", "statut", "score_max", "note", "ecoute", "ecoute_entiere", "dementi", "chemin",
]  # fmt: skip


@dataclass(frozen=True)
class Vue:
    """Tout ce qu'un écran de lecture reçoit, pour une cible et le modèle en service. Partagée
    entre les écrans : ne jamais modifier ses tables, en prendre une copie."""

    projet: Projet
    cible: str
    modele: Modele | None
    garde: Garde
    points: pd.DataFrame  # `points.COLONNES_POINTS`
    enregistrements: pd.DataFrame  # `COLONNES`
    cle: str

    @property
    def nom_cible(self) -> str:
        return self.projet.cible(self.cible).nom

    @property
    def conclut(self) -> bool:
        """Le modèle en service sait-il dire « signalé » ? Sans seuil, il ne fait que classer."""
        return self.modele is not None and self.modele.seuil is not None

    @property
    def heures(self) -> tuple[tuple[float, float], ...] | None:
        """Les heures où la cible s'entend le plus, si le projet les dit."""
        return self.projet.cible(self.cible).heures

    @property
    def plusieurs_passages(self) -> bool:
        """Faut-il plusieurs passages au-dessus du seuil pour une détection ? Un seul donne alors un
        signal isolé."""
        from kit.results.aggregate import aggregate_rule

        if not self.conclut:
            return False
        decision = {"decision_unit": self.modele.unite}
        regle = aggregate_rule(self.projet.cfg["aggregate"], decision)
        return regle["min_positive_windows"] > 1 or regle["min_span_s"] > 0

    def point(self, identifiant: str | None) -> pd.Series | None:
        """La ligne d'un point ; None s'il n'existe plus (une adresse peut être vieille)."""
        lignes = self.points[self.points["id"] == identifiant]
        return None if lignes.empty else lignes.iloc[0]

    def du_point(self, identifiant: str) -> pd.DataFrame:
        return self.enregistrements[self.enregistrements["point"] == identifiant]


def note(scores: Any, modele: Modele) -> np.ndarray:
    """La note sur 10 : 5 au seuil, indépendante de l'échelle du modèle. Ce n'est pas une
    probabilité. Vide si le modèle n'a pas de pente ou pas de seuil."""
    x = np.asarray(scores, dtype=float)
    if modele.pente is None or modele.seuil is None:
        return np.full(x.shape, np.nan)
    return 10 / (1 + np.exp(-np.clip(modele.pente * (x - modele.seuil), -60, 60)))


def cle(projet: Projet, cible: str) -> str:
    """Change dès que quelque chose d'affiché a pu changer : base, positions, modèle, réglages,
    enregistrements réservés."""
    mesures = projet.donnees_app / liste_modeles.MESURES
    parts = [
        str(projet.dossier), cible, *stamp(projet.cfg),
        sorted((f.name, date_de(f)) for f in mesures.glob("*.json")),
        date_de(table_positions.fichier(projet)), date_de(liste_modeles.fichier(projet)),
        date_de(projet.donnees_app / ILLISIBLES),
        dates_des_reglages(projet.dossier), dates_de_la_garde(projet),
    ]  # fmt: skip
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]


def charger(projet: Projet, cible: str, modele: Modele | None = None) -> Vue:
    """La vue d'un projet pour une cible, avec `modele` ou celui en service."""
    empreinte = cle(projet, cible)
    garde = lire_garde(projet)
    modele = modele or liste_modeles.en_service(projet, cible)
    with projet.lire() as con:
        rec = _enregistrements(con, projet, garde, projet.cible(cible).bande_hz[0])
        scores = _scores(projet, con, modele, garde)
        rec = _joindre(rec, scores, modele)
        entendus = _ecoutes(con, rec, cible, modele)
    lieux = table_positions.charger(projet)
    rec["point"] = calcul_points.attribuer(rec, lieux, _releves(projet))
    points = calcul_points.resumer(
        rec, lieux, modele, projet.cible(cible).heures, entendus, garde.scores_masques
    )
    return Vue(projet, cible, modele, garde, points, rec[COLONNES], empreinte)


# --- Enregistrements ------------------------------------------------------------------------------


def _releves(projet: Projet) -> dict:
    from kit.inputs.qc import declared_surveys

    try:
        return declared_surveys(projet.cfg.get("qc") or {})
    except ValueError:  # relevé mal écrit : l'inventaire le dit, la carte coupe sur les trous
        return {}


def trop_aigu(bas_hz: float, f_e: Any) -> Any:
    """Un son qui commence à `bas_hz` est-il au-dessus de tout ce que garde un enregistrement
    échantillonné à `f_e` (la moitié de `f_e`) ? Un enregistreur qui ne peut pas le capter ne prouve
    pas son silence. Non quand `f_e` n'est pas connue. `f_e` : un nombre ou une colonne."""
    return bas_hz >= f_e / 2


def _enregistrements(
    con: sqlite3.Connection | None, projet: Projet, garde: Garde, bas_hz: float
) -> pd.DataFrame:
    from kit.annotation.selection import listening_points
    from kit.core.heures import local_datetimes, utc_offsets
    from kit.inputs.qc import excluding_flags, is_excluded, survey_of

    champs = ("recording_id, path, dataset, site, mic_id, start_utc, duration_s, qc_flags, "
              "sample_rate")  # fmt: skip
    if con is None:
        rec = pd.DataFrame(columns=champs.split(", "))
    else:
        rec = pd.read_sql_query(f"SELECT {champs} FROM recordings", con)
    drapeaux = excluding_flags(projet.cfg)
    ecartes = {q: is_excluded(q, drapeaux) for q in rec["qc_flags"].unique()}
    # Ceux que l'encodage n'a pas su lire ne s'écoutent pas plus qu'ils ne s'analysent.
    illisible = rec["recording_id"].isin(lire_json(projet.donnees_app / ILLISIBLES))
    sourd = trop_aigu(bas_hz, rec["sample_rate"].astype(float)) & ~illisible
    lieu = listening_points(rec, projet.cfg)
    micro = rec["mic_id"].fillna("?").astype(str)
    # Une station du plan garde son nom quand ses enregistreurs se succèdent.
    propre = lieu.str.rsplit("/", n=1).str[-1] if len(rec) else micro
    sortie = pd.DataFrame({
        "id": rec["recording_id"], "jeu": rec["dataset"].fillna("?").astype(str),
        "site": rec["site"].fillna("?").astype(str), "enregistreur": propre, "lieu": lieu,
        "debut_local": local_datetimes(rec["start_utc"], utc_offsets(projet.cfg, rec["dataset"])),
        "duree_s": rec["duration_s"].astype(float), "chemin": rec["path"],
        "ecarte": rec["qc_flags"].map(ecartes).astype(bool) | illisible | sourd,
        "illisible": illisible, "sourd": sourd,
        "reserve": True if garde.scores_masques else rec["recording_id"].isin(garde.reserves),
    })  # fmt: skip
    if (projet.cfg.get("qc") or {}).get("surveys"):
        sortie["releve"] = rec["path"].map(survey_of)
    sortie["debut_local"] = sortie["debut_local"].where(
        calcul_points.date_possible(sortie["debut_local"])
    )
    return sortie


def ecoutable(vue: Vue, enregistrement: str) -> bool:
    """Le son peut-il être joué ? Non pour un réservé, ni tant que la garde est fermée."""
    return not (vue.garde.scores_masques or enregistrement in vue.garde.reserves)


# --- Scores et décisions --------------------------------------------------------------------------


def derniere_decision(con: sqlite3.Connection, seuils: list[str]) -> str | None:
    """Parmi `seuils`, le `threshold_id` des décisions les plus récentes."""
    if not seuils:
        return None
    ligne = con.execute(
        "SELECT threshold_id FROM decisions WHERE threshold_id IN "
        f"({','.join('?' * len(seuils))}) ORDER BY rowid DESC LIMIT 1", seuils,
    ).fetchone()  # fmt: skip
    return None if ligne is None else ligne[0]


def analyses(projet: Projet, modele: Modele) -> set[str]:
    """Enregistrements déjà passés par ce modèle : ceux qui ont une décision à son seuil. C'est la
    seule preuve : `stock_channels` compte aussi des enregistrements perdus lors d'un arrêt net.
    Réservés compris : sert au calcul (« rien n'est analysé deux fois »), jamais à l'écran."""
    with projet.lire() as con:
        if con is None:
            return set()
        return {r for (r,) in con.execute(
            "SELECT recording_id FROM decisions WHERE encoder_id = ? AND head_version = ? "
            "AND threshold_id = ?", (modele.encodeur, modele.version, modele.seuil_id),
        )}  # fmt: skip


def _scores(
    projet: Projet, con: sqlite3.Connection | None, modele: Modele | None, garde: Garde
) -> pd.DataFrame:
    """`id, statut, score_max` des enregistrements montrables passés par `modele`."""
    vide = pd.DataFrame({
        "id": pd.Series(dtype=str), "statut": pd.Series(dtype=str),
        "score_max": pd.Series(dtype=float),
    })  # fmt: skip
    if con is None or modele is None or garde.scores_masques:
        return vide
    triplet = (modele.encodeur, modele.version, modele.seuil_id)
    etat = con.execute(
        "SELECT COUNT(*), MAX(created_at), MAX(rowid), SUM(rowid) FROM decisions "
        "WHERE encoder_id = ? AND head_version = ? AND threshold_id = ?", triplet,
    ).fetchone()  # fmt: skip
    if not etat[0]:
        return vide
    parts = [FORMAT, modele.id, modele.seuil_id, modele.cree_le, garde.empreinte, *etat]
    empreinte = hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:16]
    du_modele = hashlib.sha256(modele.id.encode()).hexdigest()[:12]
    fichier = projet.donnees_app / AGREGATS / f"scores_{du_modele}_{empreinte}.parquet"
    if fichier.is_file():
        try:
            return pd.read_parquet(fichier)
        except (OSError, ValueError):  # fichier abîmé : refait
            pass
    decisions = pd.read_sql_query(
        "SELECT recording_id AS id, status AS statut FROM decisions "
        "WHERE encoder_id = ? AND head_version = ? AND threshold_id = ?", con, params=triplet,
    )  # fmt: skip
    table = decisions[~decisions["id"].isin(garde.reserves)].drop_duplicates("id", keep="last")
    table = table.merge(_meilleurs(con, modele.id), on="id", how="left").reset_index(drop=True)
    _ranger(fichier, table, f"scores_{du_modele}_*.parquet")
    return table


def _meilleurs(con: sqlite3.Connection, modele: str) -> pd.DataFrame:
    """Le meilleur passage de chaque enregistrement. L'identifiant d'une fenêtre commence par celui
    de son enregistrement (`db.window_id_for`) : un seul parcours de la clé, sans jointure. Une
    fenêtre arrêtée par une porte (`GATED_SCORE`) n'a pas de score : elle ne compte pas."""
    from kit.heads.signal_processing import GATED_SCORE

    return pd.read_sql_query(
        "SELECT substr(window_id, 1, instr(window_id, ':') - 1) AS id, MAX(score) AS score_max "
        "FROM scores WHERE model_id = ? AND score > ? GROUP BY id",
        con, params=(modele, GATED_SCORE),
    )  # fmt: skip


def _ranger(fichier: Path, table: pd.DataFrame, anciens: str) -> None:
    """Écrit l'agrégat et retire ceux qu'il remplace. Disque plein ou protégé : on s'en passe."""
    import io

    tampon = io.BytesIO()
    table.to_parquet(tampon, index=False)
    try:
        ecrire(fichier, tampon.getvalue())
        for ancien in fichier.parent.glob(anciens):
            if ancien != fichier:
                ancien.unlink(missing_ok=True)
    except OSError:
        pass


def _joindre(rec: pd.DataFrame, scores: pd.DataFrame, modele: Modele | None) -> pd.DataFrame:
    """Ajoute `analyse, statut, score_max, note`. Un réservé garde des cases vides ; un écarté par
    le contrôle qualité n'est pas « analysé », même si une vieille décision le nomme."""
    rec = rec.merge(scores, on="id", how="left")
    montre = ~rec["reserve"] & ~rec["ecarte"]
    rec["statut"] = rec["statut"].where(montre)
    rec["score_max"] = rec["score_max"].where(montre).astype(float)
    rec["analyse"] = rec["statut"].notna().astype("boolean").mask(rec["reserve"])
    rec["note"] = note(rec["score_max"], modele) if modele else np.nan
    return rec


def passages(
    projet: Projet, modele: Modele, enregistrement: str, n: int = 5,
    sauf: Iterable[tuple[float, float]] = (),
) -> pd.DataFrame:  # fmt: skip
    """Les `n` meilleurs passages d'un enregistrement, sans recouvrement, le mieux noté d'abord :
    `debut_s, fin_s, score, note, signale`. `sauf` : des morceaux déjà écoutés, dont les passages
    ne comptent plus. Lève `EnregistrementReserve` pour un réservé."""
    lire_garde(projet).verifier(enregistrement)
    with projet.lire() as con:
        fenetres = _fenetres(con, modele.id, [enregistrement])
    sauf = list(sauf)
    if sauf and len(fenetres):
        garde = [not dans(sauf, a, b) for a, b in zip(fenetres["debut_s"], fenetres["fin_s"],
                                                      strict=True)]  # fmt: skip
        fenetres = fenetres[garde]
    fenetres = fenetres.sort_values("score", ascending=False, kind="stable")
    gardes: list[tuple[float, float, float]] = []
    for f in fenetres.itertuples(index=False):
        if len(gardes) == n:
            break
        if all(f.fin_s <= a or f.debut_s >= b for a, b, _ in gardes):
            gardes.append((f.debut_s, f.fin_s, f.score))
    table = pd.DataFrame(gardes, columns=["debut_s", "fin_s", "score"])
    seuil = np.inf if modele.seuil is None else modele.seuil
    return table.assign(note=note(table["score"], modele), signale=table["score"] >= seuil)


def _fenetres(con: sqlite3.Connection, modele: str, ids: list[str]) -> pd.DataFrame:
    """`id, debut_s, fin_s, score` des fenêtres notées de quelques enregistrements."""
    from kit.heads.signal_processing import GATED_SCORE

    lignes = []
    for rid in ids:  # plage de la clé primaire : immédiat, quel que soit le nombre de scores
        lignes += con.execute(
            "SELECT ?, w.offset_s, w.offset_s + w.dur_s, s.score FROM scores s "
            "JOIN windows w USING (window_id) WHERE s.window_id >= ? AND s.window_id < ? "
            "AND s.model_id = ? AND s.score > ?",
            (rid, f"{rid}:", f"{rid};", modele, GATED_SCORE),
        ).fetchall()
    return pd.DataFrame([tuple(x) for x in lignes], columns=["id", "debut_s", "fin_s", "score"])


# --- Écoutes --------------------------------------------------------------------------------------


def _ecoutes(
    con: sqlite3.Connection | None, rec: pd.DataFrame, cible: str, modele: Modele | None
) -> frozenset[str]:
    """Ajoute à `rec` `ecoute` (`entendu`, `rien`, `pas_sur`, `partiel`, ou vide),
    `ecoute_entiere` et `dementi`, et rend les enregistrements où la cible a été entendue. Tout
    passe par les règles du kit : dernière version, intervalle encore valable, étiquette sûre."""
    rec["ecoute"], rec["ecoute_entiere"], rec["dementi"] = "", False, False
    if con is None or rec.empty:
        return frozenset()
    from kit.evaluation.evaluate import MIN_LISTENED
    from kit.inputs.dataset import (
        current_intervals,
        current_labels,
        heard_recordings,
        load_spans,
        silent_recordings,
    )
    from kit.inputs.labels import UNCERTAIN_LABELS, is_unknown, target_of

    entendus = frozenset(heard_recordings(con, cible))
    extraits, intervalles = load_spans(con)
    etiquettes = current_labels(con)
    if extraits.empty and etiquettes.empty:
        return entendus
    valables = current_intervals(extraits, intervalles)
    siens = valables[valables["label"].map(target_of) == cible]
    douteux = set(siens.loc[siens["label"].isin(UNCERTAIN_LABELS), "recording_id"])
    doutes = etiquettes["label"].isin(UNCERTAIN_LABELS) & (
        etiquettes["label"].map(target_of) == cible
    )
    douteux |= set(etiquettes.loc[doutes, "recording_id"])
    extraits = en_vigueur(cherches(extraits, valables, cible))
    # « Pas sûr » dit de tout un extrait, sans tracer d'intervalle : ce n'est pas un « Rien ».
    indecis = extraits["other_label"].map(lambda e: sans_avis(e, cible)).astype(bool)
    douteux |= set(extraits.loc[indecis, "recording_id"])
    touches = set(extraits["recording_id"]) | set(etiquettes["recording_id"])
    vides = _vides(extraits, siens, cible)

    durees = rec.set_index("id")["duree_s"]
    part, part_vide = _part_ecoutee(extraits, durees), _part_ecoutee(vides, durees)
    # Le kit laisse « douteux » un enregistrement dont un « Pas sûr » a été corrigé en « Rien » :
    # il lit aussi l'étiquette des extraits remplacés.
    dits = pd.concat([valables[["recording_id", "label"]], etiquettes[["recording_id", "label"]]])
    ouverts = dits["label"].isin(("uncertain", *ETOUFFES)) | dits["label"].map(is_unknown)
    silencieux = silent_recordings(con, cible) | (
        set(part_vide.index[part_vide >= MIN_LISTENED])
        - set(dits.loc[ouverts.astype(bool), "recording_id"]) - douteux - entendus
    )  # fmt: skip
    entiers = set(part.index[part >= MIN_LISTENED]) | silencieux
    libre = ~rec["reserve"]  # un réservé ne dit rien ici, sa présence figure à l'échelle du point
    ident = rec["id"]
    rec["ecoute"] = np.select(
        [libre & ident.isin(entendus), libre & ident.isin(silencieux),
         libre & ident.isin(douteux), libre & ident.isin(touches)],
        ["entendu", "rien", "pas_sur", "partiel"], default="",
    )  # fmt: skip
    rec["ecoute_entiere"] = libre & ident.isin(entiers)

    signale = rec["statut"].isin(("positive", "suspect")) & ~ident.isin(entendus)
    dementis = set(ident[signale]) & silencieux
    a_voir = sorted((set(ident[signale]) & set(extraits["recording_id"])) - dementis)
    if a_voir and modele is not None and modele.seuil is not None:
        fenetres = _fenetres(con, modele.id, a_voir)
        fenetres = fenetres[fenetres["score"] >= modele.seuil]
        dementis |= _couverts(fenetres, vides)
    rec["dementi"] = ident.isin(dementis) & libre
    return entendus


def relire_ecoutes(vue: Vue, rec: pd.DataFrame) -> pd.DataFrame:
    """Ces enregistrements de la vue, avec leurs écoutes relues en base : pendant un calcul, la vue
    de l'écran date d'avant les dernières."""
    rec = rec.copy()
    with vue.projet.lire() as con:
        _ecoutes(con, rec, vue.cible, vue.modele)
    return rec


def _vides(extraits: pd.DataFrame, siens: pd.DataFrame, cible: str) -> pd.DataFrame:
    """Ceux de ces extraits où l'on dit n'avoir rien entendu. `siens` : les intervalles valables de
    la cible, sûrs ou non."""
    indecis = extraits["other_label"].map(lambda e: sans_avis(e, cible)).astype(bool)
    return extraits[~extraits["span_id"].isin(set(siens["span_id"])) & ~indecis]


def signales_restants(
    projet: Projet, modele: Modele, cible: str, ids: Iterable[str]
) -> pd.DataFrame:
    """`recording_id, start_s` des passages que le modèle signale dans ces enregistrements, sans
    ceux où une écoute n'a rien entendu : la règle de `dementi`, passage par passage. À n'appeler
    que sur des enregistrements que la garde laisse montrer."""
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import target_of

    ids = sorted(set(ids))
    with projet.lire() as con:
        if con is None or not ids:
            return pd.DataFrame(columns=["recording_id", "start_s"])
        fenetres = _fenetres(con, modele.id, ids)
        extraits, intervalles = load_spans(con)
    fenetres = fenetres[fenetres["score"] >= modele.seuil]
    if len(extraits):
        valables = current_intervals(extraits, intervalles)
        siens = valables[valables["label"].map(target_of) == cible]
        ecoutes = _morceaux(_vides(en_vigueur(cherches(extraits, valables, cible)), siens, cible))
        vides = [dans(ecoutes.get(f.id, ()), f.debut_s, f.fin_s)
                 for f in fenetres.itertuples(index=False)]  # fmt: skip
        fenetres = fenetres[~np.array(vides, dtype=bool)]
    return pd.DataFrame({"recording_id": fenetres["id"], "start_s": fenetres["debut_s"]})


def cherches(extraits: pd.DataFrame, intervalles: pd.DataFrame, cible: str) -> pd.DataFrame:
    """Les extraits qui disent quelque chose de `cible` : on l'y cherchait, ou elle y a un
    intervalle (`intervalles` de `load_spans`, ou les seuls valables)."""
    from kit.inputs.labels import target_of

    if "searched" not in extraits or extraits.empty:  # une seule cible
        return extraits
    voulue = extraits["searched"].map(lambda s: not s or s != s or cible in str(s).split("|"))
    siens = intervalles.loc[intervalles["label"].map(target_of) == cible, "span_id"]
    return extraits[voulue.astype(bool) | extraits["span_id"].isin(set(siens))]


def en_vigueur(extraits: pd.DataFrame) -> pd.DataFrame:
    """Sans les extraits qu'un plus récent couvre en entier : une correction les a remplacés. C'est
    la règle de `dataset.current_intervals`, appliquée à l'extrait lui-même."""
    from kit.inputs.dataset import version_rank

    rang = version_rank(extraits)
    garder = pd.Series(True, index=extraits.index)
    for _, siens in extraits.groupby("recording_id"):
        if len(siens) == 1:
            continue
        lignes = [(rang[e.span_id], e.start_s, e.end_s, e.Index) for e in siens.itertuples()]
        for r, a, b, i in lignes:
            garder[i] = not any(
                autre > r and debut <= a + 1e-6 and fin >= b - 1e-6
                for autre, debut, fin, _ in lignes
            )
    return extraits[garder]


def sans_avis(etiquette: Any, cible: str) -> bool:
    """L'étiquette d'un extrait entier dit-elle qu'on n'a pas pu trancher pour `cible` ?"""
    from kit.inputs.labels import UNCERTAIN_LABELS, target_of

    return etiquette in ("uncertain", *ETOUFFES) or (
        etiquette in UNCERTAIN_LABELS and target_of(etiquette) == cible
    )


def moments_entendus(projet: Projet, cible: str, ids: Iterable[str]) -> pd.DataFrame:
    """`recording_id, start_s, end_s, annotator, created_at` : là où la cible a été entendue, sans
    doute et sans correction depuis, dans ces enregistrements, par qui et quand. Une annotation
    d'avant les intervalles ne dit pas à quel moment : elle n'y est pas."""
    from kit.inputs.dataset import current_intervals, load_spans
    from kit.inputs.labels import UNCERTAIN_LABELS, target_of

    vide = pd.DataFrame(columns=["recording_id", "start_s", "end_s", "annotator", "created_at"])
    ids = set(ids)
    if not ids:
        return vide
    with projet.lire() as con:
        if con is None:
            return vide
        t = current_intervals(*load_spans(con))
        qui = pd.read_sql_query("SELECT span_id, annotator, created_at FROM spans", con)
    t = t.merge(qui, on="span_id")
    t = t[t["recording_id"].isin(ids) & ~t["label"].isin(UNCERTAIN_LABELS)]
    t = t[t["label"].map(target_of) == cible].sort_values("start_s")
    return t[list(vide.columns)].reset_index(drop=True)


def _morceaux(extraits: pd.DataFrame) -> dict[str, list[tuple[float, float]]]:
    """Par enregistrement, la réunion des morceaux écoutés, jointifs à 0,05 s près."""
    par_son: dict[str, list[tuple[float, float]]] = {}
    lignes = extraits[["recording_id", "start_s", "end_s"]].itertuples(index=False, name=None)
    for rid, a, b in lignes:
        par_son.setdefault(rid, []).append((float(a), float(b)))
    return {rid: reunir(siens) for rid, siens in par_son.items()}


def reunir(morceaux: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    """Les mêmes morceaux, ceux qui se touchent à 0,05 s près n'en faisant qu'un."""
    reunis: list[tuple[float, float]] = []
    for a, b in sorted(morceaux):
        if reunis and a <= reunis[-1][1] + 0.05:
            reunis[-1] = (reunis[-1][0], max(b, reunis[-1][1]))
        else:
            reunis.append((a, b))
    return reunis


def dans(morceaux: Iterable[tuple[float, float]], a: float, b: float) -> bool:
    """Un de ces morceaux couvre-t-il tout le passage, à 0,05 s près ?"""
    return any(x - 0.05 <= a and b <= y + 0.05 for x, y in morceaux)


def _part_ecoutee(extraits: pd.DataFrame, durees: pd.Series) -> pd.Series:
    connues = durees[durees > 0].to_dict()
    return pd.Series({
        rid: sum(max(0.0, min(b, connues[rid]) - max(a, 0.0)) for a, b in siens) / connues[rid]
        for rid, siens in _morceaux(extraits).items() if rid in connues
    }, dtype=float)  # fmt: skip


def _couverts(fenetres: pd.DataFrame, extraits: pd.DataFrame) -> set[str]:
    """Enregistrements dont tous les passages signalés ont été écoutés sans rien entendre. Sans
    cette règle, répondre « Rien » sur le passage signalé ne changerait rien à l'écran : le kit
    demande 95 % de l'enregistrement pour le dire silencieux."""
    ecoutes = _morceaux(extraits)
    sortie = set()
    for rid, siennes in fenetres.groupby("id"):
        morceaux = ecoutes.get(rid, [])
        if all(dans(morceaux, f.debut_s, f.fin_s) for f in siennes.itertuples(index=False)):
            sortie.add(str(rid))
    return sortie
