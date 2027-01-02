"""Les mots communs à tous les écrans. Aucun ne s'accorde avec la cible : une grenouille, un coup de
feu ou la pluie passent dans les mêmes phrases, et les réglages d'un projet ne donnent ni genre, ni
nature. On écrit « détection », « présence », « enregistrements avec détection », jamais « chant »,
« activité », « espèce » ni « absent ».
"""

from __future__ import annotations

import math
import re
import string
from datetime import datetime
from typing import Any

import numpy as np
import pandas as pd

from kit.naturaliste.points import ETATS

FINE = "\u202f"  # espace fine insécable, entre les milliers
APOSTROPHE = "\u2019"
MOIS = (
    "janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
    "octobre", "novembre", "décembre",
)  # fmt: skip

LIBELLES = {
    "confirmee": "Présence confirmée à l'oreille",
    "probable": "Détection probable",
    "a_verifier": "À vérifier à l'oreille",
    "aucune": "Aucune détection",
    "non_analysee": "Pas encore analysé",
    "inutilisable": "Sons inutilisables",
    "reservee": "Réservé à l'évaluation du modèle",
    "sans_seuil": "Ce modèle ne permet pas de conclure",
    "masquee": "Scores masqués",
}
assert tuple(LIBELLES) == ETATS
DOUTE, ECARTEES = "Écoute incertaine", "Détections écartées"


def _noms() -> dict[str, str]:
    """Tout ce que `libelle` peut dire, dans l'ordre des états : nom → signe (`style.SIGNES`)."""
    noms = {}
    for code, nom in LIBELLES.items():
        noms[nom] = code
        if code == "a_verifier":
            noms[DOUTE] = code
        if code == "aucune":
            noms[ECARTEES] = "ecartees"
    return noms


NOMS = _noms()

ECOUTES = {"entendu": "Entendu", "rien": "Rien", "pas_sur": "Pas sûr", "partiel": "Rien, en partie",
           "": ""}  # fmt: skip

EXPLICATION_SCORE = (
    "Le score va de 0 à 10. À partir de 5, le modèle signale. Ce n'est pas une probabilité : 8 ne "
    "veut pas dire 8 chances sur 10."
)
# Un projet peut demander plusieurs passages avant de conclure (`Vue.plusieurs_passages`).
EXPLICATION_SCORE_PLUSIEURS = (
    "Le score va de 0 à 10. À partir de 5, le modèle reconnaît un passage ; il en faut plusieurs "
    "dans l'enregistrement pour une détection, sinon c'est un signal isolé. Ce n'est pas une "
    "probabilité : 8 ne veut pas dire 8 chances sur 10."
)


def explication_score(vue: Any) -> str:
    return EXPLICATION_SCORE_PLUSIEURS if vue.plusieurs_passages else EXPLICATION_SCORE


EXPLICATION_MODELE = (
    "Un modèle est un programme qui a appris à reconnaître un son à partir de vos écoutes."
)
LECTURE_SEULE = (
    "Projet ouvert en lecture seule. Vous pouvez tout consulter ; rien ne change dans le projet."
)
POSITIONS_INVENTEES = "Positions inventées : ne pas s'y fier."
TROP_AIGU = "il est trop aigu pour cet enregistreur"
AVEC_DETECTION = (
    "Compte les détections du modèle que l'écoute n'a pas écartées, et les présences entendues à "
    "l'oreille."
)


def positions_inventees(points_: Any) -> str:
    """L'avis d'une carte dont des positions sont inventées ; combien, si ce n'est pas toutes."""
    placees = points_["position"][points_["latitude"].notna()]
    n = int(placees.str.startswith("invent").sum())
    if n == len(placees):
        return POSITIONS_INVENTEES
    verbe = "position est inventée" if n < 2 else "positions sont inventées"
    return f"Sur {nombre(len(placees))}, {nombre(n)} {verbe} : ne pas s'y fier."


def typo(texte: str) -> str:
    """L'apostrophe courbe et les espaces insécables de la typographie française. À passer sur tout
    texte affiché ; les composants le font."""
    texte = texte.replace("'", APOSTROPHE)
    for signe in ";!?":
        texte = texte.replace(f" {signe}", f"{FINE}{signe}")
    return texte.replace(" :", "\u00a0:").replace("« ", "«\u00a0").replace(" »", "\u00a0»")


def litteral(texte: str) -> str:
    """Un nom donné par la personne, tel quel dans un libellé que Streamlit lit comme du
    Markdown."""
    return re.sub(f"([{re.escape(string.punctuation)}])", r"\\\1", typo(texte))


def majuscule(texte: str) -> str:
    """Majuscule en tête de phrase seulement : le nom de la cible garde sa casse ailleurs."""
    return texte[:1].upper() + texte[1:]


def nombre(n: float) -> str:
    """« 1 240 », « 3,5 » : espace fine tous les trois chiffres, virgule décimale."""
    if float(n).is_integer():
        return f"{int(n):,}".replace(",", FINE)
    return f"{n:,.1f}".replace(",", FINE).replace(".", ",")


def compte(n: int, singulier: str, pluriel: str | None = None) -> str:
    """« 1 point d'écoute », « 12 points d'écoute » ; zéro prend le singulier."""
    return f"{nombre(n)} {singulier if abs(n) < 2 else pluriel or singulier + 's'}"


def points(n: int) -> str:
    return compte(n, "point d'écoute", "points d'écoute")


def emplacements(n: int) -> str:
    """Un site et un enregistreur, quelles que soient les périodes de pose : ce que compte un
    modèle, quand la carte montre un point par période."""
    return compte(n, "emplacement")


def enregistrements(n: int) -> str:
    return compte(n, "enregistrement")


def durees(secondes: pd.Series) -> tuple[str, pd.Series]:
    """(titre, valeurs) d'une colonne de durées : « 00:45 », ou « 01:20:00 » dès qu'une atteint une
    heure. Du texte de même largeur : trié comme du texte, il l'est aussi comme une durée."""
    longues = bool((secondes >= 3600).any())

    def dite(s: float) -> str:
        if not s == s:
            return ""
        minutes, reste = divmod(round(s), 60)
        if not longues:
            return f"{minutes:02d}:{reste:02d}"
        return f"{minutes // 60:02d}:{minutes % 60:02d}:{reste:02d}"

    titre = "Durée (h:min:s)" if longues else "Durée (min:s)"
    return titre, secondes.map(dite).astype(object)


def note(valeur: float | None) -> str:
    """« 8,2 », ou un tiret long quand il n'y a pas de note. Arrondie vers le bas entre 4,95 et 5 :
    « 5,0 » veut toujours dire « signalé »."""
    if valeur is None or pd.isna(valeur):
        return "–"
    arrondi = round(float(valeur), 1)
    if arrondi >= 5 > valeur:
        arrondi = 4.9
    return f"{arrondi:.1f}".replace(".", ",")


def notes(valeurs: pd.Series) -> pd.Series:
    """La même note dans une colonne de table, vide quand il n'y en a pas. L'espace devant « 9,8 »
    range le texte avant « 10,0 » quand on trie la colonne."""
    return valeurs.map(lambda v: "" if pd.isna(v) else note(v).rjust(4)).astype(object)


def jour(date: Any) -> str:
    """« 12 mars 2026 », « 1er mai 2026 »."""
    d = pd.Timestamp(date)
    return f"{'1er' if d.day == 1 else d.day} {MOIS[d.month - 1]} {d.year}"


def importee(personne: str) -> bool:
    """Une annotation reçue sans nom : l'import la signe « externe », qui n'est pas quelqu'un."""
    from kit.inputs.externes import DEFAULT_ANNOTATOR

    return personne == DEFAULT_ANNOTATOR


def auteur(personne: str) -> str:
    """« , par Léa », après une réponse."""
    if importee(personne):
        return ", annotation importée"
    return f", par {personne}" if personne else ""


def date_locale(instant: str) -> str:
    """« 2026-03-12 » : le jour, à l'heure de cet ordinateur, d'un instant que le kit a écrit en
    UTC. Une réponse donnée le soir porte déjà la date du lendemain en UTC."""
    if len(str(instant)) <= 10:  # une date seule n'a pas d'heure à décaler
        return str(instant)
    return f"{datetime.fromisoformat(str(instant)).astimezone():%Y-%m-%d}"


def nom_de_fichier(chemin: str) -> str:
    """Le nom du fichier son, d'après son chemin dans le projet."""
    return str(chemin).rsplit("/", 1)[-1]


def moment(date: Any) -> str:
    """« 12 mars 2026 à 06:12 »."""
    if pd.isna(date):
        return "sans date"
    return f"{jour(date)} à {pd.Timestamp(date):%H:%M}"


def periode(debut: Any, fin: Any) -> str:
    """« du 3 au 10 janvier 2030 », « le 3 janvier 2030 », « sans date »."""
    if pd.isna(debut) or pd.isna(fin):
        return "sans date"
    a, b = pd.Timestamp(debut), pd.Timestamp(fin)
    if a.normalize() == b.normalize():
        return f"le {jour(a)}"
    texte = "1er" if a.day == 1 else str(a.day)
    if (a.year, a.month) != (b.year, b.month):
        texte += f" {MOIS[a.month - 1]}"
    if a.year != b.year:
        texte += f" {a.year}"
    return f"du {texte} au {jour(b)}"


def duree(secondes: float) -> str:
    """« 45 s », « 2 min », « 2 min 30 », « 1 h 20 »."""
    s = round(secondes)
    if s < 60:
        return f"{s} s"
    minutes, reste = divmod(s, 60)
    if minutes < 60:
        return f"{minutes} min" + (f" {reste:02d}" if reste else "")
    heures, minutes = divmod(minutes, 60)
    return f"{heures} h" + (f" {minutes:02d}" if minutes else "")


def duree_estimee(secondes: float) -> str:
    """Une durée de calcul, arrondie à ce qu'elle vaut : la minute sous dix, cinq minutes sous une
    heure, le quart d'heure au-delà. Jusqu'à une minute et demie, « 1 min » : arrondi vers le
    haut, le temps restant sautait de « moins d'une minute » à « 2 min »."""
    if secondes < 90:
        return duree(60)
    minutes = secondes / 60
    pas = 1 if minutes < 10 else 5 if minutes < 60 else 15
    return duree(60 * max(1, math.ceil(minutes / pas) * pas))


def heures(plages: Any) -> str:
    """« 18 h à 6 h », « 5 h à 8 h et 17 h à 20 h 30 »."""

    def heure(h: float) -> str:
        entiere, minutes = divmod(round(60 * (h % 24)), 60)
        return f"{entiere} h" + (f" {minutes:02d}" if minutes else "")

    return " et ".join(f"{heure(a)} à {heure(b)}" for a, b in plages)


def nom_point(point: Any) -> str:
    """« Site, enregistreur » ; le nom seul quand les deux sont les mêmes."""
    if point["site"] == point["enregistreur"]:
        return str(point["site"])
    return f"{point['site']}, {point['enregistreur']}"


# --- Phrases d'état ------------------------------------------------------------------------------


def libelle(p: Any) -> str:
    """Le nom de l'état d'un point. « Aucune détection » serait faux quand le modèle en a donné et
    que l'écoute les a toutes écartées. À vérifier sans rien que le modèle signale : c'est une
    écoute qui laisse un doute, pas une détection."""
    if p["etat"] == "a_verifier" and not p["n_detections"] and not p["n_isoles"]:
        return DOUTE
    if p["etat"] == "aucune" and p["n_dementis"]:
        return ECARTEES
    return LIBELLES[p["etat"]]


def signe(p: Any) -> str:
    """Le signe d'un point (`style.SIGNES`) : celui de son état, sauf pour des détections toutes
    écartées à l'écoute, qui ne se lisent pas comme « rien de signalé »."""
    return "ecartees" if p["etat"] == "aucune" and p.get("n_dementis") else p["etat"]


def libelles(points_: pd.DataFrame) -> pd.Series:
    """`libelle` de chaque point : ce que la légende compte et ce que le filtre propose."""
    return pd.Series([libelle(p) for _, p in points_.iterrows()], index=points_.index, dtype=object)


def phrase_presence(points_: pd.DataFrame, total: int | None = None) -> str:
    """La réponse de la carte. `total` : nombre de points du projet, si `points_` est filtrée."""
    n, confirmes = len(points_), int((points_["etat"] == "confirmee").sum())
    if total in (None, n):
        if not confirmes:
            return f"Aucune présence confirmée pour l'instant, sur {points(n)}."
        return f"Présence confirmée sur {points(confirmes)} sur {nombre(n)}."
    affiches = f"{points(n)} {'affiché' if n < 2 else 'affichés'}"
    if not confirmes:
        return f"Aucune présence confirmée pour l'instant, sur {affiches}."
    return f"Présence confirmée sur {nombre(confirmes)}, parmi {affiches}."


def _effort(p: Any) -> str:
    return (
        f"{enregistrements(int(p['n_analyses']))} "
        f"{'analysé' if p['n_analyses'] < 2 else 'analysés'}"
    )


def phrase_etat(p: Any) -> str:
    """Ce qu'on sait d'un point, en une phrase, toujours avec les nombres (`p` : une ligne de
    `Vue.points`)."""
    etat = p["etat"]
    if etat == "confirmee":
        return f"Présence confirmée à l'oreille dans {enregistrements(int(p['n_entendus']))}."
    if etat == "probable":
        return (
            f"Détection probable, pas encore confirmée à l'oreille : "
            f"{compte(int(p['n_detections']), 'détection')} sur {_effort(p)}."
        )
    if etat == "a_verifier":
        if p["n_detections"]:
            quoi = compte(int(p["n_detections"]), "détection")
        elif p["n_isoles"]:
            quoi = compte(int(p["n_isoles"]), "signal isolé", "signaux isolés")
        else:
            quoi = compte(int(p["n_douteux"]), "écoute dont on n'est pas sûr",
                          "écoutes dont on n'est pas sûr")  # fmt: skip
        if not p["n_analyses"]:
            return f"À vérifier à l'oreille : {quoi}. Pas encore analysé."
        return f"À vérifier à l'oreille : {quoi} sur {_effort(p)}."
    if etat == "aucune":
        n, partiel = int(p["n_ecoutes"]), int(p["n_ecoutes_partiel"])
        if faux := int(p["n_dementis"]):
            toutes = "" if faux < 2 else "toutes "
            ecartees = "écartée" if faux < 2 else "écartées"
            dits = [f"{nombre(k)} {'écouté' if k < 2 else 'écoutés'} {comment}"
                    for k, comment in ((n, "en entier"), (partiel, "en partie")) if k]  # fmt: skip
            return (f"{compte(faux, 'détection')}, {toutes}{ecartees} à l'écoute, sur {_effort(p)}"
                    f"{' ; ' if dits else ''}{', '.join(dits)}.")  # fmt: skip
        phrase = f"Aucune détection après {_effort(p)}"
        if n:
            phrase += f" et {nombre(n)} {'écouté' if n < 2 else 'écoutés'}"
        if partiel:
            phrase += f", {nombre(partiel)} {'écouté' if partiel < 2 else 'écoutés'} en partie"
        if not n and not partiel:
            phrase += ", aucun écouté"
        return phrase + "."
    if etat == "non_analysee":
        n, vus, partiel = (int(p[c]) for c in ("n_enregistrements", "n_ecoutes",
                                               "n_ecoutes_partiel"))  # fmt: skip
        phrase = f"{enregistrements(n)}, pas encore {'analysé' if n < 2 else 'analysés'}"
        dits = [f"{nombre(k)} {'écouté' if k < 2 else 'écoutés'} {comment}"
                for k, comment in ((vus, "en entier"), (partiel, "en partie")) if k]  # fmt: skip
        return f"{phrase} ; {', '.join(dits)}, sans rien entendre." if dits else phrase + "."
    if etat == "reservee":
        return (
            "Les enregistrements de ce point servent à évaluer le modèle. Leurs scores et leurs "
            "sons ne sont pas montrés."
        )
    if etat == "inutilisable":
        return f"{inutilisables(p)}."
    if etat == "sans_seuil":
        return f"{majuscule(_effort(p))}, mais ce modèle ne permet pas de conclure."
    return "Les scores de ce projet sont masqués."


def inutilisables(p: Any) -> str:
    """« 6 enregistrements inutilisables : 2 illisibles, 4 écartés par le contrôle des sons »."""
    n, illisibles, sourds = (int(p[c]) for c in ("n_ecartes", "n_illisibles", "n_sourds"))
    if n == illisibles:
        return compte(n, "enregistrement illisible", "enregistrements illisibles")
    if n == sourds:
        return f"{enregistrements(n)} où ce son ne peut pas s'entendre : {TROP_AIGU}"
    dits = [compte(illisibles, "illisible")] if illisibles else []
    if sourds:
        dits.append(f"{nombre(sourds)} où ce son est trop aigu pour l'enregistreur")
    if n > illisibles + sourds:
        dits.append(f"{compte(n - illisibles - sourds, 'écarté')} par le contrôle des sons "
                    "(silence, son étouffé ou durée anormale)")  # fmt: skip
    return (f"{compte(n, 'enregistrement inutilisable', 'enregistrements inutilisables')} : "
            f"{', '.join(dits)}")  # fmt: skip


def ecartes_a_l_ecoute(p: Any) -> str:
    """Ce que l'écoute a écarté d'un point : « 1 détection et 6 signaux isolés écartés à l'écoute ».
    Vide si rien ne l'a été."""
    n, isoles = int(p["n_dementis"]), int(p["n_isoles_dementis"])
    detections = compte(n, "détection")
    signaux = compte(isoles, "signal isolé", "signaux isolés")
    if n and isoles:
        return f"{detections} et {signaux} écartés à l'écoute"
    if isoles:
        return f"{signaux} {'écarté' if isoles < 2 else 'écartés'} à l'écoute"
    return f"{detections} {'écartée' if n < 2 else 'écartées'} à l'écoute" if n else ""


def peu_de_donnees(p: Any, heures_favorables: Any = None) -> str:
    """La raison qui a compté (`points._peu`) : trop peu d'enregistrements, de jours, ou de jours
    aux heures où la cible s'entend le plus."""
    jours, bons = int(p["n_jours_analyses"]), p["n_jours_favorables"]
    if not jours:
        return f"Peu de données : {_effort(p)}, sans date."
    if pd.isna(bons) or int(bons) >= jours or not heures_favorables:
        return f"Peu de données : {compte(jours, 'jour')}."
    ici = f"aux heures les plus favorables ({heures(heures_favorables)})"
    if not int(bons):
        return f"Peu de données : aucun enregistrement analysé {ici}."
    return f"Peu de données : {compte(int(bons), 'jour')} seulement {ici}."


def action_ecoute(points: Any) -> str:
    """Le nom de l'écoute guidée ici, le même sur tous les écrans : il dit ce que la file
    contient (`ecoute.file`). `points` : un point, ou la table de plusieurs."""
    detections, isoles, doutes = (int(np.sum(points[c]))
                                  for c in ("n_detections", "n_isoles", "n_douteux"))  # fmt: skip
    if detections:
        return "Écouter les détections"
    if isoles:
        return "Écouter les signaux isolés"
    if doutes:
        return "Réécouter les écoutes incertaines"
    return "Écouter les mieux notés"


def erreurs_possibles(p: Any) -> str:
    """Combien des détections d'un point à vérifier peuvent n'être que des erreurs du modèle ; vide
    s'il n'y a rien à en dire."""
    n = int(p["n_detections"])
    if p["etat"] not in ("a_verifier", "probable") or not n:
        return ""
    if not pd.isna(p["mesure_s"]):
        return (f"Ce modèle a été mesuré sur des enregistrements de {duree(p['mesure_s'])} : sur "
                "des sons plus longs, il se trompe plus souvent.")  # fmt: skip
    if pd.isna(p["alertes_attendues"]):
        return "Le taux de fausses alertes de ce modèle n'a pas été mesuré par enregistrement."
    fausses = min(n, int(p["alertes_attendues"]))
    if p["etat"] == "probable" or not fausses:
        return ""
    if n == 1:
        return "Cette détection peut être une erreur du modèle."
    if fausses == n:
        return "Ces détections peuvent toutes être des erreurs du modèle."
    if fausses == 1:
        return "Une de ces détections peut être une erreur du modèle."
    return f"Jusqu'à {nombre(fausses)} de ces détections peuvent être des erreurs du modèle."


def _reste_a_analyser(p: Any) -> str:
    if not p["n_analyses"] or p["n_analyses"] >= 0.95 * p["n_utilisables"]:
        return ""
    reste = int(p["n_utilisables"] - p["n_analyses"])
    return f"{enregistrements(reste)} pas encore {'analysé' if reste < 2 else 'analysés'}."


def _peu(p: Any, heures_favorables: Any) -> str:
    if not p["peu_de_donnees"]:
        return ""
    suite = " Une présence a pu passer inaperçue." if p["etat"] == "aucune" else ""
    return peu_de_donnees(p, heures_favorables) + suite


def reserve_en_entier(p: Any) -> str:
    """Un point confirmé dont tout sert à évaluer le modèle : pourquoi rien n'y est proposé. Les
    autres points réservés le disent dans leur phrase d'état."""
    if p["etat"] != "confirmee" or not p["n_reserves"] or p["n_utilisables"]:
        return ""
    return ("Les enregistrements de ce point servent à évaluer le modèle : ils ne s'écoutent pas, "
            "et leurs résultats ne sont pas montrés.")  # fmt: skip


def a_analyser(p: Any) -> bool:
    """Un point que le modèle n'a pas vu et qu'il peut voir. Il peut être confirmé, par l'écoute
    d'enregistrements réservés."""
    return p["etat"] == "non_analysee" or bool(
        p["etat"] == "confirmee" and p["n_utilisables"] and not p["n_analyses"])  # fmt: skip


def essentiel(p: Any, heures_favorables: Any = None) -> str:
    """La seule de ces précisions qui tienne dans le panneau de la carte : celle qui change le plus
    la lecture de l'état. La fiche les dit toutes (`precisions`)."""
    return (p["etat"] == "aucune" and _peu(p, heures_favorables)) or erreurs_possibles(p) \
        or _reste_a_analyser(p)  # fmt: skip


def precisions(p: Any, heures_favorables: Any = None) -> list[str]:
    """Ce qui nuance l'état sans le changer, une phrase chacune. `heures_favorables` : celles de la
    cible (`Vue.heures`)."""
    sortie = []
    if p["n_detections"] and p["n_isoles"] and p["etat"] in ("a_verifier", "probable"):
        n = int(p["n_isoles"])
        sortie.append(f"Et {compte(n, 'signal isolé', 'signaux isolés')}.")
    if tout := reserve_en_entier(p):
        sortie.append(tout)
    elif p["n_entendus_reserves"] and p["etat"] == "confirmee":
        n = int(p["n_entendus_reserves"])
        sortie.append(f"Dont {nombre(n)} {'réservé' if n < 2 else 'réservés'} à l'évaluation.")
    if p["etat"] == "a_verifier" and p["n_analyses"] and not (p["n_detections"] or p["n_isoles"]):
        sortie.append("Le modèle n'y signale rien.")
    sortie += filter(None, (_reste_a_analyser(p), _peu(p, heures_favorables)))
    if p["n_reserves"] and not tout and p["etat"] != "reservee" and p["etat"] != "masquee":
        n = int(p["n_reserves"])
        sortie.append(
            f"{enregistrements(n)} {'réservé' if n < 2 else 'réservés'} à l'évaluation du "
            "modèle : "
            + (
                "son résultat n'est pas montré."
                if n < 2
                else "leurs résultats ne sont pas montrés."
            )
        )
    if p["n_ecartes"] and p["etat"] != "inutilisable":
        sortie.append(inutilisables(p) + ".")
    if p["etat"] == "aucune":  # la phrase d'état a dit les détections
        p = {**p, "n_dementis": 0}
    if ecartes := ecartes_a_l_ecoute(p):
        sortie.append(ecartes + ".")
    if erreurs := erreurs_possibles(p):
        sortie.append(erreurs)
    return sortie


def sans_modele(vue: Any) -> str:
    """À plusieurs cibles, une autre peut avoir le sien."""
    if len(vue.projet.cibles) > 1:
        return f"Pas encore de modèle pour {vue.nom_cible}."
    return "Ce projet n'a pas encore de modèle."


def modeles_prets(connus: list[Any]) -> str:
    """Il y a des modèles, mais aucun n'est en service."""
    if len(connus) == 1:
        return f"{connus[0].nom} est prêt, mais pas encore en service."
    return "Des modèles sont prêts, mais aucun n'est en service."


def protocole(p: dict[str, Any] | None) -> str | None:
    """La ligne de protocole, d'après `points.protocole` ; None si l'on ne peut rien en dire. La
    période du point s'écrit à côté (`periode`)."""
    if p is None:
        return None
    if p["regulier"]:
        texte = duree(p["duree_s"])
        intervalle = "heures" if p["intervalle_s"] == 3600 else duree(p["intervalle_s"])
        texte += " en continu" if p["continu"] else f" toutes les {intervalle}"
        if p["jour_et_nuit"]:
            texte += ", jour et nuit"
        elif p["plages"]:
            texte += ", " + " et ".join(f"de {a} h à {b} h" for a, b in p["plages"])
        if p["pas_jours"] > 1:
            texte += f", {'une nuit' if p['par_nuit'] else 'un jour'} sur {p['pas_jours']}"
        if p["n_manquants"]:
            texte += f", {compte(p['n_manquants'], 'créneau', 'créneaux')} sans fichier"
        return texte
    texte = f"Programme irrégulier : {enregistrements(p['n'])}"
    if p["duree_min_s"] == p["duree_max_s"]:
        return texte + f" de {duree(p['duree_min_s'])}"
    return texte + f", de {duree(p['duree_min_s'])} à {duree(p['duree_max_s'])}"
