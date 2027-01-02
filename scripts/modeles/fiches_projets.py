# ruff: noqa: E501  (textes des fiches sur une ligne)
"""Fiches des modèles de Gunshot, Rain et Kwata (`documentation/modeles/projets/`), écrites depuis
les bases et les rapports.

- `fiches.yaml` : les phrases (à quoi sert le modèle, ses erreurs). Un chiffre n'y est admis que dans
  une citation, avec le fichier du dépôt et le passage exact d'où il vient, dans un nom de modèle ou
  de licence, dans l'année d'une référence, ou dans la courte liste `commun.admis`. Tous les champs
  sont contrôlés. Un nombre écrit en lettres, lui, n'est pas vu.
- `mesures.json` : ce que `mesures_projets.py` a recalculé ; versionné, il dit ce que les fiches
  annonçaient.
- `README.md`, `Gunshot.md`, `Rain.md`, `Kwata.md` : générés, ne pas les éditer.

Un écart est signalé, et le code de sortie vaut 1, quand : une mesure refaite n'est plus celle de
`mesures.json` (`--verifier`) ; une page n'est plus celle que le programme écrirait (idem) ; la base,
la tête et les rapports publiés ne disent pas la même chose ; une citation a disparu de sa source ;
une licence n'est plus celle du SOURCE.md du jeu ; les tables de `hors_publication.py` viennent d'une
autre tête, d'autres fichiers, d'autres étiquettes ou d'autres points d'écoute ; la base a été annotée après la tête. Sur un poste sans le disque des données,
`--sans-donnees` refait les pages depuis `mesures.json` et contrôle le reste.

    uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases>
    uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases> \\
        --corrections <dossier des corrections>
    uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases>
    uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases> --verifier
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
for _d in (RACINE, Path(__file__).resolve().parent):
    if str(_d) not in sys.path:
        sys.path.append(str(_d))
DOSSIER = RACINE / "documentation" / "modeles" / "projets"
HORS = RACINE / "rapports" / "swarm-janvier" / "fiches-modeles" / "hors_publication"
CORRECTIONS = RACINE / "rapports" / "swarm-janvier" / "jeux-corriges"
PROJETS = ("Gunshot", "Rain", "Kwata")
NOMS_ENCODEURS = {"perch_v2-bacpipe1.3.5": "Perch 2.0", "birdnet-bacpipe1.3.5": "BirdNET 2.4",
                  "birdnet_v3_0-3.0.1": "BirdNET 3.0.1"}  # fmt: skip
# Fichier de poids de chaque encodeur, sous --poids
POIDS = {"perch_v2-bacpipe1.3.5": "bacpipe/perch_v2/perch_v2_no_dft.onnx",
         "birdnet-bacpipe1.3.5": "bacpipe/birdnet/birdnet_tf215/variables/variables.data-00000-of-00001",
         "birdnet_v3_0-3.0.1": "birdnet_v3_0/BirdNET+_V3.0_Global_12K_FP32.onnx"}  # fmt: skip
TOLERANCE = 1e-6  # mesure refaite sur les mêmes données
TOLERANCE_HORS = 0.05  # AP hors site : même recette, C choisi autrement que dans `comparer.py`
NOMBRE = re.compile(r"\d+(?:[   ]\d{3})*(?:,\d+)?")
# Chiffres qui font partie d'un nom : modèles, jeu ESC-50, licences
NOMS = re.compile(r"Perch 2\.0|BirdNET (?:2\.4|3\.0\.1)|ESC-50|CC BY[A-Z-]* \d\.\d|Apache 2\.0|\bv\d\b")
ANNEE = re.compile(r"(?:(?<=[^\W\d_] )|(?<=al\. ))(?:19|20)\d\d\b")  # après un nom d'auteur, champ « provenance »


# --- Écriture des nombres -------------------------------------------------------------------------


def dec(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def ent(n: int) -> str:
    return f"{n:,}".replace(",", " ")


def pct(x: float) -> str:
    """Pourcentage entier, sans jamais arrondir à 0 ou à 100 ce qui ne l'est pas."""
    if 0 < x < 0.01:
        return f"{dec(100 * x, 1)} %" if x >= 0.0005 else "moins de 0,1 %"
    return "plus de 99 %" if 0.995 <= x < 1 else f"{100 * x:.0f} %"


def ic(v: list[float] | None) -> str:
    return f"[{dec(v[0])} ; {dec(v[1])}]" if v else "(sans intervalle)"


# --- Contrôles ------------------------------------------------------------------------------------


def controler_textes(fiches: dict) -> list[str]:
    """Chiffres sans source, citations introuvables, nombres absents du passage cité."""
    ecarts, commun = [], fiches["commun"]

    def reste(x: str, ou: str) -> str:
        """Le texte sans ses chiffres admis."""
        x = NOMS.sub("", x)
        if ou.endswith(".provenance"):
            x = ANNEE.sub("", x)
        for admis in commun["admis"]:
            x = x.replace(admis, "")
        return x

    def phrase(x, ou: str) -> None:
        if isinstance(x, str):
            if re.search(r"\d", reste(x, ou)):
                ecarts.append(f"{ou} : nombre sans source dans « {x[:80]} »")
            return
        source = RACINE / x["source"]
        lu = source.read_text("utf-8") if source.exists() else ""
        if " ".join(x["extrait"].split()) not in " ".join(lu.split()):
            ecarts.append(f"{ou} : passage introuvable dans {x['source']} : « {x['extrait'][:80]} »")
        connus = set(NOMBRE.findall(x["extrait"]))
        for n in NOMBRE.findall(reste(x["texte"], ou)):
            if n not in connus:
                ecarts.append(f"{ou} : {n} n'est pas dans le passage cité de {x['source']}")

    def parcourir(x, ou: str) -> None:
        if isinstance(x, list):
            for v in x:
                parcourir(v, ou)
        elif isinstance(x, dict) and "extrait" not in x:
            for k, v in x.items():
                if k not in ("admis", "sources", "licence_lue"):  # jamais affichés
                    parcourir(v, f"{ou}.{k}" if ou else str(k))
        elif isinstance(x, (str, dict)):
            phrase(x, ou)
        elif not isinstance(x, bool):
            ecarts.append(f"{ou} : {x!r} n'est pas un texte")

    parcourir({"commun": commun, **fiches["projets"]}, "")
    return ecarts


def tableau_publie(texte: str, titre: str) -> dict[str, dict[str, str]]:
    """Premier tableau Markdown après `titre` : {première colonne : {colonne : cellule}}."""
    if titre not in texte:
        return {}
    lignes = texte.split(titre, 1)[1].split("\n")
    debut = next((i for i, x in enumerate(lignes) if x.startswith("|")), None)
    if debut is None:
        return {}
    cellules = []
    for x in lignes[debut:]:
        if not x.startswith("|"):
            break
        cellules.append([c.strip().strip("*") for c in x.strip().strip("|").split("|")])
    return {r[0]: dict(zip(cellules[0][1:], r[1:], strict=True)) for r in cellules[2:]}


def controler_mesures(projet: str, r: dict, publications: Path | None = None) -> list[str]:
    """Base, têtes et rapports publiés d'accord entre eux."""
    d = publications or RACINE / "documentation" / "tirs-pluie-kwata"
    ecarts = []

    def egal(a: float, b: float, quoi: str, tol: float = TOLERANCE) -> None:
        if not abs(a - b) <= tol:
            ecarts.append(f"{projet} : {quoi} : {a:.4f} contre {b:.4f}")

    positifs = sum(j["positifs"] for j in r["jeux"].values())
    from mesures_projets import PUBLICATIONS

    for cle, m in r["modeles"].items():
        if m["encodeur_sha256"] and m["encodeur"].startswith("perch"):
            if m["encodeur_sha256"] != r["sha256_perch_des_sorties"]:
                ecarts.append(f"{projet} : le fichier de Perch 2.0 n'est pas celui des sorties rangées")
        if m["genre"] != "tete":
            continue
        c = m["_controles"]
        egal(c["seuil_base"], m["seuil"]["valeur"], f"{cle}, seuil de la base et de la tête")
        egal(c["ap_base"], m["dans_les_jeux"]["ap_fichiers"], f"{cle}, AP de la base et refaite")
        egal(c["rappel_manifeste"], m["seuil"]["rappel_passages"], f"{cle}, rappel rangé et refait")
        egal(c["positifs_manifeste"], positifs, f"{cle}, fichiers positifs appris et annotés")
        ecarts += [f"{projet} : {cle} : {x}" for x in c["perimes"]]
        nom = f"{NOMS_ENCODEURS[m['encodeur']]} + logistic (jeu tenu à l'écart)"
        for jeu, v in m["hors_site"]["jeux"].items():
            if jeu in PUBLICATIONS:  # le rapport publié n'y écarte pas toute la publication
                continue
            egal(v["ap"], r["comparaison"][nom][jeu], f"{cle}, AP hors site sur {jeu}", TOLERANCE_HORS)
    publie = tableau_publie((d / "comparaison" / f"{projet}.md").read_text("utf-8"), "## AP par jeu")
    for nom, v in r["comparaison"].items():
        for jeu, x in v.items():
            lu = publie.get(nom, {}).get(jeu, "absent").split(" ")[0]
            if lu != dec(x):
                ecarts.append(f"{projet} : comparaison publiée, {nom}, {jeu} : {lu}, refait {dec(x)}")
    importes = tableau_publie((d / "jeux-importes.md").read_text("utf-8"), f"## {projet} (")
    for jeu, v in r["jeux"].items():
        ligne = list(importes.get(jeu, {}).values())
        lus = [NOMBRE.match(ligne[i]) for i in (0, 2)] if len(ligne) > 2 else [None, None]
        for m, n, quoi in zip(lus, (v["fichiers"], v["positifs"]), ("fichiers", "positifs"), strict=True):
            if m is None or int(re.sub(r"\D", "", m.group())) != n:
                ecarts.append(f"{projet} : jeux-importes.md, {jeu}, {quoi} : {m and m.group()}, en base {n}")
    return ecarts


def controler_licences(fiches: dict, mesures: dict, externes: Path | None) -> list[str]:
    ecarts = []
    for projet, r in mesures.items():
        connus = fiches["projets"][projet]["jeux"]
        ecarts += [f"{projet} : jeu {j} sans ligne dans fiches.yaml" for j in set(r["jeux"]) - set(connus)]
        for jeu, v in connus.items() if externes else ():
            for source in v["sources"]:
                f = externes / source / "SOURCE.md"
                lignes = f.read_text("utf-8").split("\n") if f.exists() else []
                if not any("icence" in x and v["licence_lue"] in x for x in lignes):
                    ecarts.append(f"{projet} : licence de {jeu} : « {v['licence_lue']} » absent de {source}")
    return ecarts


def comparer(ancien, nouveau, ou: str = "") -> list[str]:
    """Différences entre deux mesures rangées, chemin par chemin."""
    if isinstance(ancien, dict) and isinstance(nouveau, dict):
        out = []
        for k in sorted(set(ancien) | set(nouveau)):
            if k not in ancien or k not in nouveau:
                out.append(f"{ou}/{k} : {'nouveau' if k not in ancien else 'disparu'}")
            else:
                out += comparer(ancien[k], nouveau[k], f"{ou}/{k}")
        return out
    if isinstance(ancien, list) and isinstance(nouveau, list) and len(ancien) == len(nouveau):
        return [e for i, (a, b) in enumerate(zip(ancien, nouveau, strict=True))
                for e in comparer(a, b, f"{ou}/{i}")]  # fmt: skip
    nombres = all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in (ancien, nouveau))
    if nombres and abs(ancien - nouveau) <= TOLERANCE or ancien == nouveau:
        return []
    return [f"{ou} : rangé {ancien}, refait {nouveau}"]


def sans_controles(x):
    """Ce qui est rangé : ni les valeurs de contrôle, ni la comparaison déjà publiée ailleurs."""
    if isinstance(x, dict):
        return {k: sans_controles(v) for k, v in x.items() if k not in ("_controles", "comparaison")}
    return x


# --- Pages ----------------------------------------------------------------------------------------


def constantes(x: str) -> str:
    """Remplace {TIRAGES}, {MIN_POINTS} et {MIN_FICHIERS} par les réglages du calcul."""
    import mesures_projets as M

    for nom in ("TIRAGES", "MIN_POINTS", "MIN_FICHIERS"):
        x = x.replace(f"{{{nom}}}", ent(getattr(M, nom)))
    return x


def texte(x) -> str:
    if isinstance(x, str):
        return " ".join(constantes(x).split())
    return f"{' '.join(x['texte'].split())} ([source](../../../{x['source']}))"


def tableau(entete: list[str], lignes: list[list[str]]) -> list[str]:
    return [f"| {' | '.join(r)} |" for r in (entete, ["---"] * len(entete), *lignes)]


def resume(p: dict, r: dict) -> list[str]:
    lignes = []
    for cle, m in sorted(r["modeles"].items(), key=lambda x: -x[1]["hors_site"]["ap"]):
        h = m["hors_site"]
        pire, mieux = (f(h["jeux"].items(), key=lambda x: x[1]["ap"]) for f in (min, max))
        lignes.append([
            f"[{p['modeles'][cle]['nom']}](#{ancre(p['modeles'][cle]['nom'])})", p["modeles"][cle]["usage"],
            f"{dec(h['ap'])} {ic(h['ic'])}", dec(h["hasard"]),
            f"{dec(pire[1]['ap'])} ({pire[0]}) à {dec(mieux[1]['ap'])} ({mieux[0]})",
        ])  # fmt: skip
    return tableau(["Modèle", "Usage possible aujourd'hui", "AP hors site [95 %]", "Hasard", "Du pire au meilleur jeu"], lignes)


def ancre(titre: str) -> str:
    """Ancre que GitHub donne à un titre."""
    return re.sub(r"[^\w\- ]", "", titre.lower()).replace(" ", "-")


def donnees(p: dict, r: dict) -> list[str]:
    lignes, total = [], [0, 0, 0]
    notes = set(next(iter(r["modeles"].values()))["hors_site"]["jeux"])
    for jeu, v in r["jeux"].items():
        j = p["jeux"][jeu]
        total = [a + b for a, b in zip(total, (v["fichiers"], v["positifs"], v["douteux"]), strict=True)]
        lignes.append([jeu, j["provenance"], j["licence"], ent(v["fichiers"]), ent(v["positifs"]),
                       ent(v["douteux"]), f"{v['points']} ({v['points_positifs']})", dec(v["heures"], 1) if v["heures"] >= 0.1 else "moins de 0,1",
                       "oui" if jeu in notes else "non", "oui" if j.get("connu_de_perch") else "non, à notre connaissance"])  # fmt: skip
    lignes.append(["**total**", "", "", *[ent(x) for x in total], "", dec(sum(v["heures"] for v in r["jeux"].values()), 1), "", ""])
    return tableau(["Jeu", "Provenance", "Licence", "Fichiers", "Positifs", "Douteux", "Points d'écoute (avec positif)", "Heures", "Sert à mesurer", "Déjà entendu par Perch"], lignes)


def mesure(m: dict) -> list[str]:
    h, tete = m["hors_site"], m["genre"] == "tete"
    entete = ["Jeu jamais appris" if tete else "Jeu", "Fichiers (positifs)", "AP [95 %]", "Hasard", "Sons sans la cible signalés pour trouver 80 % des positifs"]
    if tete:
        entete += ["Au seuil rangé : positifs trouvés", "Au seuil rangé : sons sans la cible signalés"]
    lignes = []
    for jeu, v in h["jeux"].items():
        ligne = [jeu, f"{ent(v['fichiers'])} ({ent(v['positifs'])})", f"{dec(v['ap'])} {ic(v['ic'])}", dec(v["hasard"]), pct(v["fausses_rappel_08"])]
        lignes.append(ligne + ([pct(v["au_seuil"]["rappel"]), pct(v["au_seuil"]["fausses"])] if tete else []))
    moyenne = f"**Moyenne des {h['publications']} publications : AP de {dec(h['ap'])} {ic(h['ic'])}, hasard {dec(h['hasard'])}.**"
    if tete:
        moyenne += f" À l'intérieur des jeux appris, l'AP monte à {dec(m['dans_les_jeux']['ap_fichiers'])} : ce chiffre, tous jeux mélangés, est optimiste et ne s'annonce pas."
    return [moyenne, "", *tableau(entete, lignes), ""]


def justes_hors_site(jeux: dict, part: float) -> tuple[list, str]:
    """Part de signalements justes si `part` des passages contiennent la cible (Bayes), avec les taux
    de chaque jeu jamais appris : jeux du pire au meilleur, et la phrase qui le dit."""
    from mesures_projets import precision_rare

    v = [(precision_rare(j["au_seuil"]["rappel"], j["au_seuil"]["fausses"], part), nom) for nom, j in jeux.items()]
    v = sorted(x for x in v if x[0] == x[0])  # sans un jeu où rien n'est signalé
    if not v:
        return [], "Dans les jeux jamais appris, ce seuil ne signale rien."
    (bas, pire), (haut, mieux) = v[0], v[-1]
    suite = " Au pire, le seuil n'apporte donc rien, ou presque." if bas < 1.2 * part else ""
    etendue = f"va de {pct(bas)} ({pire}) à {pct(haut)} ({mieux})"
    if pct(bas) == pct(haut):
        etendue = f"est de {pct(bas)} dans chacun d'eux" if len(v) > 1 else f"est de {pct(bas)} ({pire})"
    return v, f"Avec les taux des jeux jamais appris (tableau ci-dessus), à un passage sur {ent(round(1 / part))}, cette part {etendue} ; écouter au hasard donnerait {pct(part)}.{suite} C'est un ordre de grandeur : ces taux comptent des fichiers, dont certains ont plusieurs fenêtres."


def seuil(m: dict, cible: str) -> list[str]:
    if m["genre"] != "tete":
        return ["Aucun seuil n'est réglé. La sortie classe les sons, elle ne dit pas « présent » ou « absent ». Un seuil se règle après l'écoute de sons de nos sites."]
    s = m["seuil"]
    bas, haut = s["precision_croisee_ic"]
    croisee = ""
    if s["precision_croisee"] < s["plancher"]:
        croisee = f" C'est moins que les {pct(s['plancher'])} demandés : ce seuil est optimiste. Le kit le range pourtant sans réserve, car l'intervalle atteint encore ce plancher."
    if s["statut"] != "ok":
        raison = "il a appris trop peu de fichiers positifs"
        if haut < s["plancher"]:
            raison = f"même le haut de cet intervalle reste sous les {pct(s['plancher'])} demandés"
        croisee = f" Le kit dit ce seuil **provisoire** : {raison}."
    parts = sorted(s["precision_si_rare"].items(), key=lambda x: -float(x[0]))
    rare = ", ".join(f"{pct(v)} à un passage sur {ent(round(1 / float(p)))}" for p, v in parts)
    jeu, pire = max(m["hors_site"]["jeux"].items(), key=lambda x: x[1]["au_seuil"]["fausses"])
    f = pire["au_seuil"]["fausses"]
    rate, moins = min(m["hors_site"]["jeux"].items(), key=lambda x: x[1]["au_seuil"]["rappel"])
    r = moins["au_seuil"]["rappel"]
    if r < 0.5:
        manque = f"Il peut aussi **rater la cible** : à {rate}, il ne trouve que {pct(r)} des sons qui la contiennent. Un silence du modèle ne veut donc pas dire que la cible est absente."
    else:
        manque = f"Dans ces mêmes jeux, il trouve au moins {pct(r)} des sons avec la cible ({rate}) ; cela ne promet rien chez nous, et un silence du modèle ne prouve pas une absence."
    alerte = " **Il ne tient pas dans un lieu nouveau : ne pas s'en servir tel quel.**" if f > 0.5 or r < 0.5 else ""
    _, hors = justes_hors_site(m["hors_site"]["jeux"], max(float(p) for p, _ in parts))
    dedans, chez = max(m["dans_les_jeux"]["au_seuil"].items(), key=lambda x: x[1]["fausses"])
    return [
        f"- Seuil rangé : {dec(s['valeur'])} (score brut), par fenêtre, réglé pour une précision d'au moins {pct(s['plancher'])} dans des jeux où {pct(s['part_du_jeu'])} des fenêtres contiennent la cible.",
        f"- Dans ces jeux, il signale {pct(s['rappel_passages'])} des fenêtres positives et {pct(s['fausses_passages'])} des autres. Seuil choisi sans le point d'écoute jugé : {pct(s['rappel_croise'])} des positives, précision {pct(s['precision_croisee'])} [{pct(bas)} ; {pct(haut)}].{croisee}",
        f"- Une seule fenêtre suffit pour signaler un fichier entier : même dans les jeux appris (validation croisée), il signale jusqu'à {pct(chez['fausses'])} des fichiers sans la cible ({dedans}).",
        f"- Porté par une tête apprise sans le jeu jugé, il signale jusqu'à {pct(f)} des sons sans la cible ({jeu}). {manque}{alerte}",
        f"- **Chez nous la cible peut être bien plus rare, et le seuil moins bon.** Le calcul (Bayes) donne la part de signalements justes selon la part de passages qui contiennent {cible}. {hors} Avec les taux mesurés dans les jeux appris (deuxième puce), ce serait {rare} : ces chiffres-là sont optimistes et ne s'annoncent pas. Ces raretés sont des hypothèses : personne n'a encore mesuré la vraie.",
    ]


def identite(cle: str, m: dict, r: dict, commun: dict) -> list[str]:
    e = commun["encodeurs"][m["encodeur"]]
    sha = m["encodeur_sha256"]
    lignes = [["Identifiant", f"`{cle}`" if m["genre"] == "tete" else f"`{m['encodeur']}`, {m['sortie']}"]]
    if m["genre"] == "tete":
        lignes += [
            ["Type", f"régression logistique sur les embeddings de {NOMS_ENCODEURS[m['encodeur']]} ({ent(m['dimension'])} nombres par fenêtre), centrés et réduits, classes équilibrées"],
            ["Régularisation", f"C = {str(m['C']).replace('.', ',')}, choisi par validation croisée groupée par point d'écoute ; graine {m['graine']}"],
            ["Entraînée le", m["entraine_le"]],
            ["A appris", f"{ent(m['fenetres_positives'])} fenêtres positives ({ent(m['fichiers_positifs'])} fichiers) et {ent(m['fenetres_negatives'])} négatives ({ent(m['fichiers_negatifs'])} fichiers), de tous les jeux ci-dessus"],
            ["Son attendu", f"{ent(m['echantillonnage_hz'])} Hz, fenêtres de {dec(m['fenetre_s'], 0)} s tous les {dec(m['pas_s'], 1)} s"],
            ["Empreinte des poids", f"`weights.npz`, SHA-256 `{m['sha256_poids']}`"],
            ["Empreinte du manifeste", f"`manifest.json`, SHA-256 `{m['sha256_manifeste']}`"],
        ]  # fmt: skip
    else:
        t = r["modeles"][f"{m['encodeur']}:head:v1"]  # même encodeur, mêmes fenêtres
        lignes += [["Type", "sortie du modèle publié, aucun apprentissage de notre part"], ["Son attendu", f"{ent(t['echantillonnage_hz'])} Hz, fenêtres de {dec(t['fenetre_s'], 0)} s"]]
    lignes.append([f"Encodeur {NOMS_ENCODEURS[m['encodeur']]}", f"`{Path(POIDS[m['encodeur']]).name}`, SHA-256 {f'`{sha}`' if sha else 'non relevé'} ; licence : {e['licence']}"])
    return tableau(["", ""], lignes)


def effet(p: dict, r: dict) -> list[str]:
    """Ce que les corrections des jeux changent à l'AP hors site de chaque modèle."""
    modeles = {c: r["modeles"][c] for c in p["modeles"]}
    jeux = list(next(iter(modeles.values()))["hors_site"]["jeux"])
    lignes = []
    for cle, m in modeles.items():
        a, b = m["hors_site"], m["corrige"]
        lignes.append([p["modeles"][cle]["nom"], f"{dec(a['ap'])} {ic(a['ic'])}", f"{dec(b['ap'])} {ic(b['ic'])}",
                       *[f"{dec(a['jeux'][j]['ap'])} puis {dec(b['jeux'][j]['ap'])}" if j in b["jeux"] else "n'est plus mesurable" for j in jeux]])
    n, c = r["corrections"]["etiquettes"], next(iter(modeles.values()))
    if n:
        pos = [sum(v["positifs"] for v in c[k]["jeux"].values()) for k in ("hors_site", "corrige")]
        quoi = f"{ent(n)} fichier{'s' if n > 1 else ''} passé{'s' if n > 1 else ''} en douteux, retiré{'s' if n > 1 else ''} de l'apprentissage et de la mesure ({ent(pos[0])} positifs mesurés avant, {ent(pos[1])} après), et points d'écoute corrigés pour l'intervalle"
    else:
        quoi = "aucune étiquette ne change, donc l'AP non plus ; seuls les points d'écoute, et avec eux l'intervalle, sont corrigés"
    cle, pire = max(modeles.items(), key=lambda x: abs(x[1]["corrige"]["ap"] - x[1]["hors_site"]["ap"]))
    a, b = pire["hors_site"], pire["corrige"]
    bilan = ""
    if n and dec(a["ap"]) == dec(b["ap"]):
        bilan = " À deux décimales, aucune moyenne ne change."
    elif n:
        ecart, largeur = abs(a["ap"] - b["ap"]), a["ic"][1] - a["ic"][0]
        bilan = f" Le plus grand changement est celui de « {p['modeles'][cle]['nom']} », de {dec(a['ap'])} à {dec(b['ap'])}"
        bilan += ", moins que la largeur de son intervalle." if ecart < largeur else ", plus que la largeur de son intervalle : **ses chiffres, plus bas, ne sont plus à croire.**"
    return [
        f"**Effet sur l'AP hors site, calculé pour chaque modèle** : {quoi}.{bilan}", "",
        *tableau(["Modèle", "AP hors site, base d'origine", "AP hors site, après corrections", *jeux], lignes), "",
        ("Les têtes sont réapprises avec la même régularisation" if n else "Les têtes gardent leur régularisation") + " ; en choisir une autre sur les données corrigées n'est pas essayé. Les seuils et les fausses alarmes des fiches, plus bas, ne sont pas recalculés.", "",
    ]  # fmt: skip


def jour(r: dict) -> str:
    """Jour d'apprentissage des têtes, écrit jj/mm/aaaa."""
    jours = sorted({m["entraine_le"] for m in r["modeles"].values() if m["genre"] == "tete"})
    return " et ".join("/".join(reversed(j.split("-"))) for j in jours)


def page(projet: str, fiches: dict, r: dict) -> str:
    p = fiches["projets"][projet]
    out = [
        f"# Modèles de {projet} : {p['titre']}", "",
        "Page générée par `scripts/modeles/fiches_projets.py` depuis [fiches.yaml](fiches.yaml) et [mesures.json](mesures.json) : ne pas l'éditer. Plan et mots expliqués : [README](README.md).", "",
        f"**Un naturaliste peut-il s'en servir aujourd'hui ? {texte(p['reponse'])}**", "",
        *resume(p, r), "",
        "L'AP (précision moyenne) résume le classement : 1 si tous les sons avec la cible passent devant, le hasard si l'ordre ne vaut rien. « Hors site » : mesurée sur des jeux publics que nos têtes n'avaient pas appris ; Perch 2.0, lui, a sans doute déjà entendu ceux que marque la dernière colonne des données, et y est avantagé ; ce qu'on sait de BirdNET est écrit sous ce tableau. Aucun de ces sons ne vient de nos sites. L'intervalle dit ce que donneraient d'autres points d'écoute des mêmes jeux, pas ce qui se passerait dans un lieu nouveau ; pour cela, regarder la dernière colonne.", "",
        "## Données communes", "",
        *donnees(p, r), "",
        f"Un fichier est positif si son étiquette dit {p['cible']} et n'est pas rangée « douteuse », dans la dernière version de l'écoute et sur un intervalle encore valable. Les étiquettes sont celles des auteurs des jeux : personne du projet ne les a réécoutées. Les douteux ne servent ni à apprendre ni à mesurer. Un jeu sert à mesurer s'il a au moins {constantes('{MIN_FICHIERS}')} fichiers avec la cible et autant sans. Quelques fichiers du tableau, muets ou trop douteux, n'ont pas été encodés : les effectifs des mesures peuvent être un peu plus bas.", "",
        *[f"- {texte(x)}" for x in p["ethique"]], "",
        "### Erreurs trouvées depuis dans ces données", "",
        f"Le tableau et toutes les mesures de cette page décrivent la base avec laquelle les têtes ont appris, le {jour(r)}. Une relecture des jeux a montré depuis des étiquettes et des points d'écoute à corriger. Ces corrections ne sont pas encore passées dans la base :", "",
        *[f"- {texte(x)}" for x in p["corrections"]], "", *effet(p, r),
    ]  # fmt: skip
    for cle in p["modeles"]:
        f, m = p["modeles"][cle], r["modeles"][cle]
        out += [
            f"## {f['nom']}", "",
            f"**{texte(f['reponse'])}**", "",
            "**Sert à**", "", *[f"- {texte(x)}" for x in f["sert"]], "",
            "**Ne sert pas à**", "", *[f"- {texte(x)}" for x in f["ne_sert_pas"]], "",
            "### Mesure hors site", "", *mesure(m),
            "### Seuil et fausses alarmes", "", *seuil(m, p["cible"]), "",
            "### Erreurs connues", "", *[f"- {texte(x)}" for x in f["erreurs"]], "",
            "### Identité", "", *identite(cle, m, r, fiches["commun"]), "",
        ]  # fmt: skip
    return "\n".join(out).rstrip() + "\n"


def sommaire(fiches: dict, mesures: dict) -> str:
    c = fiches["commun"]
    lignes = []
    for projet, r in mesures.items():
        p = fiches["projets"][projet]
        cle, m = max(r["modeles"].items(), key=lambda x: x[1]["hors_site"]["ap"])
        lignes.append([f"[{projet}]({projet}.md)", texte(p["reponse"]), f"{p['modeles'][cle]['nom']} : {dec(m['hors_site']['ap'])} {ic(m['hors_site']['ic'])}, hasard {dec(m['hors_site']['hasard'])}"])
    return "\n".join([
        "# Fiches des modèles de Gunshot, Rain et Kwata", "",
        "Pages générées par `scripts/modeles/fiches_projets.py` : ne pas les éditer. Les modèles d'A. blanci ont leur propre registre : [../README.md](../README.md).", "",
        f"**{texte(c['reponse'])}**", "",
        *tableau(["Projet", "Un naturaliste peut-il s'en servir ?", "Plus haute AP hors site, à titre indicatif"], lignes), "",
        "La plus haute AP d'un tableau est un peu flattée, puisqu'on l'a choisie après coup ; les intervalles se recouvrent souvent. Elle ne désigne pas un modèle à déployer.", "",
        "## Lire une fiche", "", *[f"- {texte(x)}" for x in c["lire"]], "",
        "## Méthode", "", *[f"- {texte(x)}" for x in c["methode"]], "",
        "## Refaire et contrôler", "", *[f"- {texte(x)}" for x in c["refaire"]], "",
        "```powershell", "uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases>",
        "uv run python scripts/modeles/hors_publication.py --donnees <dossier des bases> --corrections <dossier des corrections>",
        "uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases> --poids <dossier des poids>",
        "uv run python scripts/modeles/fiches_projets.py --donnees <dossier des bases> --verifier", "```", "",
    ])  # fmt: skip


def pages(fiches: dict, mesures: dict) -> dict[str, str]:
    mesures = {p: mesures[p] for p in PROJETS if p in mesures}  # mesures.json est trié par nom
    return {"README.md": sommaire(fiches, mesures)} | {
        f"{p}.md": page(p, fiches, mesures[p]) for p in mesures}  # fmt: skip


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--donnees", type=Path, help="dossier qui contient Gunshot/, Rain/ et Kwata/")
    a.add_argument("--projet", choices=PROJETS, action="append",
                   help="ne remesurer que celui-ci (répétable) ; les autres restent ceux de mesures.json")
    a.add_argument("--externes", type=Path, help="jeux téléchargés (défaut : <donnees>/../external)")
    a.add_argument("--hors", type=Path, default=HORS, help="sortie de hors_publication.py")
    a.add_argument("--corrections", type=Path, default=CORRECTIONS,
                   help="dossier des corrections_<Projet>.csv pas encore passées dans les bases")
    a.add_argument("--poids", type=Path, help="poids des encodeurs, pour refaire leurs empreintes")
    a.add_argument("--sortie", type=Path, default=DOSSIER)
    a.add_argument("--verifier", action="store_true", help="ne rien écrire, comparer à ce qui est rangé")
    a.add_argument("--sans-donnees", action="store_true", help="partir de mesures.json")
    o = a.parse_args(argv)
    if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")
    if not o.donnees and not o.sans_donnees:
        a.error("--donnees ou --sans-donnees")
    os.environ.setdefault("KIT_DETECTEUR", "Gunshot")  # le kit veut un détecteur à l'import
    from kit.core.config import read_yaml

    fiches = read_yaml(o.sortie / "fiches.yaml")
    rangees = o.sortie / "mesures.json"
    anciennes = json.loads(rangees.read_text("utf-8")) if rangees.exists() else None
    ecarts = controler_textes(fiches)
    if o.sans_donnees:
        if anciennes is None:
            raise SystemExit(f"{rangees} absent : lancer d'abord avec --donnees")
        mesures, externes = {p: anciennes[p] for p in PROJETS if p in anciennes}, None
    else:
        import mesures_projets as M

        connus = {m["encodeur"]: m["encodeur_sha256"] for r in (anciennes or {}).values()
                  for m in r["modeles"].values()}  # fmt: skip
        shas = {e: M.sha256(o.poids / f) for e, f in POIDS.items()} if o.poids else connus
        completes = {}
        for projet in o.projet or PROJETS:
            completes[projet] = M.mesurer(projet, o.donnees, o.hors, shas, o.corrections)
            ecarts += controler_mesures(projet, completes[projet])
            print(f"{projet} : mesuré", flush=True)
        nouvelles = (anciennes or {}) | json.loads(json.dumps(sans_controles(completes)))
        mesures = {p: nouvelles[p] for p in PROJETS if p in nouvelles}
        externes = o.externes or o.donnees.parent / "external"
        if not externes.is_dir():
            ecarts.append(f"{externes} absent : licences non contrôlées")
            externes = None
    ecarts += controler_licences(fiches, mesures, externes)
    textes = pages(fiches, mesures)
    if o.verifier:
        ecarts += comparer(anciennes or {}, mesures)
        for nom, t in textes.items():
            f = o.sortie / nom
            if not f.exists() or f.read_text("utf-8") != t:
                ecarts.append(f"{nom} n'est plus la page que le programme écrirait : la régénérer")
    else:
        if not o.sans_donnees:
            rangees.write_text(json.dumps(mesures, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")  # fmt: skip
        for nom, t in textes.items():
            (o.sortie / nom).write_text(t, encoding="utf-8", newline="\n")
        print(f"écrit : {o.sortie} ({len(textes)} pages)")
    for e in ecarts:
        print(f"ÉCART  {e}")
    print(f"{len(ecarts)} écart(s)")
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
