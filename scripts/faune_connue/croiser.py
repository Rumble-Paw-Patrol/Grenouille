"""Un encodeur a-t-il déjà une classe pour cette espèce de Guyane ? Table et recherche par nom.

    uv run --no-sync python scripts/faune_connue/croiser.py cherche "singe hurleur"
    uv run --no-sync python scripts/faune_connue/croiser.py bilan
    uv run --no-sync python scripts/faune_connue/croiser.py table --poids <dossier des encodeurs>

`cherche` et `bilan` lisent `donnees/table.csv` et se passent des encodeurs et du réseau ; `table`
la refait à partir de `donnees/especes_guyane.csv` (voir `recolter.py`) et des listes de classes.

Une classe veut dire que l'encodeur a appris sur des sons rangés sous ce nom. Elle ne dit ni
combien, ni d'où ils viennent, ni que l'espèce sera reconnue en forêt. Explications et limites :
`documentation/faune-connue-des-encodeurs.md`.
"""

from __future__ import annotations

import argparse
import csv
import difflib
import sys
import unicodedata
from collections import Counter
from importlib.util import find_spec
from pathlib import Path

DONNEES = Path(__file__).with_name("donnees")
ENCODEURS = {"perch_2_0": "Perch 2.0", "birdnet_2_4": "BirdNET 2.4",
             "birdnet_3_0_preversion": "BirdNET 3.0, préversion 3.1",
             "birdnet_3_0": "BirdNET 3.0"}  # fmt: skip
PEU_DE_SON = 1.0  # heure ; repère de lecture, pas un seuil mesuré
FORME = "forme_de_guyane"  # nom de l'espèce de Guyane dans les listes, si TAXREF en a un plus large
NOMS = ("nom", FORME, "noms_francais", "noms_locaux", "autres_noms")  # colonnes de la recherche,
NOM_LARGE = "ancien_nom_large"  # puis celle-ci : noms de l'espèce dont on a séparé celle-là
CHAMPS = ("groupe", "famille", "nom", "noms_francais", "noms_locaux", "autres_noms", "statut",
          "en_guyane", *ENCODEURS, "birdnet_3_0_heures", "ancien_nom_large",
          "classes_ancien_nom", FORME, "autres_classes")  # fmt: skip


def lire_csv(chemin: Path) -> list[dict]:
    with chemin.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def classes(chemin: Path) -> set[str]:
    """Noms latins d'une liste de classes : Perch (un par ligne), BirdNET 2.4 (« nom_nom
    courant »), BirdNET 3 (CSV à points-virgules, colonne `sci_name`)."""
    texte = chemin.read_text(encoding="utf-8-sig").splitlines()
    if chemin.suffix == ".csv":
        return {r["sci_name"].strip() for r in csv.DictReader(texte, delimiter=";")}
    return {x.split("_")[0].strip() for x in texte if x.strip()}


def listes_du_poste(poids: Path) -> dict[str, set[str]]:
    """Listes de classes du poste. Celle de BirdNET 3.0.1 n'y est pas : sa colonne vient des fiches
    publiques de BirdNET, et la préversion 3.1 est donnée à part."""
    bac = Path(find_spec("bacpipe").origin).parent / "model_pipelines" / "model_specific_utils"
    return {
        "perch_2_0": classes(poids / "bacpipe" / "perch_v2" / "labels.txt"),
        "birdnet_2_4": classes(bac / "birdnet" / "BirdNET_GLOBAL_6K_V2.4_Labels_en_uk.txt"),
        "birdnet_3_0_preversion": classes(
            bac / "birdnet_v3" / "BirdNET+_V3.0-preview3.1_Global_11K_Labels.csv"),
    }  # fmt: skip


def appliquer_arbitrages(especes: list[dict], arbitrages: list[dict]) -> list[dict]:
    """Décisions prises à la main : `ecarter` ou `ajouter` une espèce, `synonyme` (ajoute un autre
    nom), `pas_synonyme` (en retire un), `separee_de` (l'autre nom est celui d'une espèce dont
    celle-ci a été séparée, ou avec qui on la confondait : il ne compte pas comme un synonyme, mais
    il est gardé à part, suivi des anciens noms de cette autre espèce), `forme_de_guyane` (le cas
    inverse : TAXREF garde un nom large, l'autre nom est celui que les listes de classes donnent à
    l'espèce de Guyane, et c'est lui seul qui est cherché)."""
    table = {}
    for e in especes:  # une espèce chassée et protégée n'a qu'une ligne
        if e["nom"] in table:
            statuts = [table[e["nom"]]["statut"], e["statut"]]
            table[e["nom"]]["statut"] = " ; ".join(dict.fromkeys(s for s in statuts if s))
        else:
            table[e["nom"]] = dict(e)
    for a in arbitrages:
        nom, autre = a["nom"], a["autre_nom"]
        if a["decision"] == "ajouter":
            table[nom] = {"groupe": a["groupe"], "famille": a["famille"], "nom": nom,
                          "noms_francais": a["noms_francais"], "autres_noms": autre,
                          "statut": "", "en_guyane": "native"}  # fmt: skip
            continue
        if nom not in table:
            raise ValueError(f"arbitrage sur une espèce absente de la liste : {nom}")
        noms = [x for x in table[nom]["autres_noms"].split("|") if x]
        if a["decision"] == "ecarter":
            del table[nom]
        elif a["decision"] == "synonyme":
            table[nom]["autres_noms"] = "|".join(sorted({*noms, autre}))
        elif a["decision"] == FORME:
            table[nom][FORME] = autre
            table[nom]["autres_noms"] = "|".join(x for x in noms if x not in autre.split("|"))
        elif a["decision"] in ("separee_de", "pas_synonyme"):
            # Les anciens genres de l'autre espèce (Hypsiboas, Hyla) partent avec elle.
            fin = autre.split("|")[0].split(" ")[1][:-2]
            partis = [x for x in noms if x.split(" ")[1].startswith(fin)]
            table[nom]["autres_noms"] = "|".join(x for x in noms if x not in partis)
            if a["decision"] == "separee_de":
                table[nom][NOM_LARGE] = "|".join(dict.fromkeys([*autre.split("|"), *partis]))
        else:
            raise ValueError(f"décision inconnue : {a['decision']}")
    return list(table.values())


def classe_de(espece: dict, liste: set[str], retenus: set[str]) -> str:
    """Nom de la classe qui correspond à l'espèce, sous son nom actuel puis sous un autre nom ; un
    autre nom qui est aussi le nom retenu d'une espèce de la table ne compte pas. "" : aucune."""
    if espece["nom"] in liste:
        return espece["nom"]
    autres = [x for x in espece["autres_noms"].split("|") if x and x not in retenus]
    return next((x for x in sorted(autres) if x in liste), "")


def croiser(especes: list[dict], listes: dict[str, set[str]], fiches: list[dict]) -> list[dict]:
    """Table finale : pour chaque espèce, le nom de sa classe dans chaque encodeur, ou rien. Une
    espèce qui a une `forme_de_guyane` n'est cherchée que sous ce nom-là."""
    retenus = {e["nom"] for e in especes}
    par_nom = {f["nom"]: f for f in fiches}
    sortie = []
    for e in especes:
        forme, *formes = e.get(FORME, "").split("|")
        f = par_nom.get(forme or e["nom"])
        larges = [x for x in e.get(NOM_LARGE, "").split("|") if x]
        autres = set(e["autres_noms"].split("|")) - retenus - {"", *larges}
        trouve = f and f["nom_birdnet"] and f["cherche"] in {forme or e["nom"], *autres, *formes}
        if trouve and not forme:  # BirdNET donne aussi le nom du moment et les précédents
            autres |= {f["nom_birdnet"], *f["autres_noms_birdnet"].split("|")}
            autres -= {"", e["nom"], *larges}
        e = e | {"autres_noms": "|".join(sorted(autres))}
        ligne = {c: e.get(c, "") for c in CHAMPS}
        cible = e | {"nom": forme, "autres_noms": "|".join(formes)} if forme else e
        ligne |= {k: classe_de(cible, liste, retenus) for k, liste in listes.items()}
        ligne["birdnet_3_0"] = f["nom_birdnet"] if trouve and f["classe_v3"] == "1" else ""
        ligne["birdnet_3_0_heures"] = f["heures"] if trouve else ""
        if forme:
            larges = [e["nom"], *autres - {forme, *formes}]  # la classe peut en porter un autre
        else:
            ligne["autres_classes"] = "|".join(sorted({
                x for x in autres for k, liste in listes.items() if x in liste and x != ligne[k]}))
        ou = [k for k, liste in listes.items() if liste & set(larges)]
        if any(par_nom.get(x, {}).get("classe_v3") == "1" for x in larges):
            ou.append("birdnet_3_0")
        ligne["classes_ancien_nom"] = "|".join(ou)
        sortie.append(ligne)
    return sorted(sortie, key=lambda x: (x["groupe"], x["famille"], x["nom"]))


def racine(nom: str) -> str:
    """Épithète sans sa terminaison : « cruentomma » et « cruentommus » donnent la même."""
    e = nom.split(" ")[-1]
    for fin in ("us", "um", "is", "a", "e"):
        if e.endswith(fin) and len(e) - len(fin) >= 5:
            return e[: -len(fin)]
    return e


def epithetes_differentes(table: list[dict], arbitrages: list[dict]) -> list[tuple[str, str]]:
    """Classes prises sous une autre épithète sans décision écrite : un vrai changement de nom garde
    d'ordinaire l'épithète, alors qu'une autre épithète cache souvent une autre espèce."""
    vus = {(a["nom"], x) for a in arbitrages for x in a["autre_nom"].split("|")}
    return sorted({(e["nom"], e[k]) for e in table for k in ENCODEURS
                   if e[k] and racine(e[k]) != racine(e["nom"])} - vus)  # fmt: skip


def ressemblances(table: list[dict], listes: dict[str, set[str]]) -> list[tuple[str, str, str]]:
    """Absences à relire : une classe porte la même épithète (à la terminaison près) sous un autre
    genre du même groupe, signe possible d'un changement de nom que les sources n'ont pas donné."""
    genres: dict[str, set[str]] = {}
    for e in table:
        genres.setdefault(e["groupe"], set()).update(
            n.split(" ")[0] for n in [e["nom"], *e["autres_noms"].split("|")] if n)  # fmt: skip

    sortie = []
    for k, liste in listes.items():
        index: dict[str, list[str]] = {}
        for c in liste:
            index.setdefault(racine(c), []).append(c)
        for e in table:
            if not e[k] and not e.get(FORME):
                sortie += [(k, e["nom"], c) for c in sorted(index.get(racine(e["nom"]), []))
                           if c.split(" ")[0] in genres[e["groupe"]]]  # fmt: skip
    return sortie


def simplifier(texte: str) -> str:
    """Minuscules, sans accent, apostrophes et traits d'union en blancs."""
    t = unicodedata.normalize("NFD", texte.lower().replace("œ", "oe"))
    t = "".join(c for c in t if not unicodedata.combining(c))
    return " ".join("".join(c if c.isalnum() else " " for c in t).split())


def chercher(table: list[dict], texte: str) -> list[dict]:
    """Espèces dont un nom, français, local, latin ou ancien, contient tous les mots cherchés ou
    des mots qui commencent pareil. Un nom identique au texte passe devant ; une espèce trouvée par
    le nom de celle dont on l'a séparée vient après."""
    mots = simplifier(texte).split()
    trouves = []
    for e in table:
        for rang, colonnes in enumerate((NOMS, (NOM_LARGE,))):
            noms = [simplifier(n) for c in colonnes for n in e.get(c, "").split("|") if n]
            if mots and any(all(any(x.startswith(m) for x in n.split()) for m in mots)
                            for n in noms):  # fmt: skip
                trouves.append((2 * (simplifier(texte) not in noms) + rang, e["nom"], e))
                break
    return [e for *_, e in sorted(trouves, key=lambda x: x[:2])]


def proches(table: list[dict], texte: str) -> list[str]:
    """Noms de la table qui ressemblent au texte, pour une faute de frappe."""
    noms = {simplifier(n): n for e in table for c in (*NOMS, NOM_LARGE)
            for n in e.get(c, "").split("|") if n}  # fmt: skip
    return [noms[x] for x in difflib.get_close_matches(simplifier(texte), noms, 5, 0.75)]


def nombre(x: float, decimales: int = 1) -> str:
    return f"{x:.{decimales}f}".replace(".", ",")


def duree(heures: str) -> str:
    """Durée de son d'apprentissage en toutes lettres."""
    h = float(heures)
    return f"{nombre(h)} h" if h >= 1 else f"{nombre(h * 60)} min"


def fiche(e: dict) -> str:
    """Réponse pour une espèce, encodeur par encodeur."""
    francais = ", ".join(e["noms_francais"].split("|")[:3])
    lignes = [f"{e['nom']}" + (f" ({francais})" if francais else "")
              + (f" — {e['statut']}" if e["statut"] else "")]  # fmt: skip
    forme = e[FORME].split("|")[0]
    for k, titre in ENCODEURS.items():
        t = "classe présente" if e[k] else f"pas de classe {forme}".rstrip()
        if e[k] and e[k] != e["nom"]:
            t += f", sous le nom {e[k]}"
        if k == "birdnet_3_0" and e["birdnet_3_0_heures"]:
            h = e["birdnet_3_0_heures"]
            t += f", {duree(h)} de son d'apprentissage"
            if e[k] and float(h) < PEU_DE_SON:
                t += " (peu)"
        lignes.append(f"  {titre} : {t}")
    if forme:
        ou = [k for k in e["classes_ancien_nom"].split("|") if k]
        seuls = [ENCODEURS[k] for k in ou if not e[k]]
        lignes.append(f"  TAXREF emploie un nom large : l'espèce attendue en Guyane est {forme} "
                      "dans les listes récentes. La classe au nom large"
                      + (f" ({' ; '.join(ENCODEURS[k] for k in ou)})" if ou else "")
                      + " porte le nom d'une autre espèce"
                      + (f" ; sans classe {forme}, elle a pu apprendre les deux dans : "
                         f"{' ; '.join(seuls)}" if seuls else ""))  # fmt: skip
    if e["autres_classes"]:
        lignes.append("  Un autre de ses noms est aussi celui d'une classe, à comparer : "
                      + ", ".join(e["autres_classes"].split("|")))  # fmt: skip
    if large := e[NOM_LARGE].split("|")[0]:
        ou = [ENCODEURS[k] for k in e["classes_ancien_nom"].split("|") if k]
        lignes.append(f"  Rangée autrefois sous, ou confondue avec, {large}, "
                      + (f"qui a une classe dans : {' ; '.join(ou)}" if ou
                         else "qui n'a de classe nulle part"))  # fmt: skip
    return "\n".join(lignes)


def ligne_forme(e: dict) -> str:
    """Ligne du document pour une espèce au nom trop large dans TAXREF."""
    ou = " ; ".join(t for k, t in ENCODEURS.items() if e[k])
    francais = e["noms_francais"].split("|")[0]
    return f"| *{e['nom']}* ({francais}) | *{e[FORME].split('|')[0]}* | {ou or 'nulle part'} |"


def bilan(table: list[dict]) -> str:
    """Nombre d'espèces de chaque groupe qui ont une classe dans chaque encodeur."""
    groupes = {"amphibien": [e for e in table if e["groupe"] == "amphibien"],
               "dont Anura": [e for e in table if e["groupe"] == "amphibien"
                              and e["famille"] not in GYMNOPHIONES],
               "primate": [e for e in table if e["groupe"] == "primate"],
               "autre mammifère": [e for e in table if e["groupe"] == "mammifère"],
               "oiseau chassé": [e for e in table if "chassé" in e["statut"]],
               "oiseau protégé, article 2": [e for e in table if "article 2" in e["statut"]],
               "oiseau protégé, article 3": [e for e in table if "article 3" in e["statut"]],
               }  # fmt: skip
    lignes = ["| Groupe | Espèces | " + " | ".join(ENCODEURS.values()) + " | Aucun |",
              "|---" * (len(ENCODEURS) + 3) + "|"]  # fmt: skip
    for titre, es in groupes.items():
        n = Counter(k for e in es for k in ENCODEURS if e[k])
        aucun = sum(not any(e[k] for k in ENCODEURS) for e in es)
        lignes.append(f"| {titre} | {len(es)} | "
                      + " | ".join(str(n[k]) for k in ENCODEURS) + f" | {aucun} |")  # fmt: skip
    return "\n".join(lignes)


GYMNOPHIONES = {"Caeciliidae", "Rhinatrematidae", "Siphonopidae", "Typhlonectidae"}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    s = p.add_subparsers(dest="commande", required=True)
    c = s.add_parser("cherche", help="une espèce, par nom français, local, latin ou ancien")
    c.add_argument("texte")
    s.add_parser("bilan", help="nombre d'espèces connues par groupe")
    t = s.add_parser("table", help="refaire la table")
    t.add_argument("--poids", type=Path, required=True, help="dossier des poids des encodeurs")
    for x in (c, t, s.choices["bilan"]):
        x.add_argument("--donnees", type=Path, default=DONNEES)
    a = p.parse_args(argv)
    if a.commande == "table":
        listes = listes_du_poste(a.poids)
        arbitrages = lire_csv(a.donnees / "arbitrages.csv")
        especes = appliquer_arbitrages(lire_csv(a.donnees / "especes_guyane.csv"), arbitrages)
        table = croiser(especes, listes, lire_csv(a.donnees / "birdnet_v3_fiches.csv"))
        with (a.donnees / "table.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(CHAMPS), lineterminator="\n")
            w.writeheader()
            w.writerows(table)
        print({k: len(v) for k, v in listes.items()})
        for k, nom, autre in ressemblances(table, listes):
            print(f"à relire : {ENCODEURS[k]} n'a pas {nom}, mais a {autre}")
        for nom, autre in epithetes_differentes(table, arbitrages):
            print(f"à relire : {nom} prend la classe {autre}, peut-être une autre espèce")
        print(bilan(table))
        return 0
    table = lire_csv(a.donnees / "table.csv")
    if a.commande == "bilan":
        print(bilan(table))
        return 0
    trouves = chercher(table, a.texte)
    if trouves:
        print("\n".join(fiche(e) for e in trouves[:15]))
        if len(trouves) > 15:
            print(f"… et {len(trouves) - 15} autres : précisez le nom.")
        print("Une classe présente ne garantit pas que l'espèce soit reconnue sur vos sites.")
        return 0
    print(f"« {a.texte} » n'est pas dans la table. Cela ne veut pas dire que les encodeurs ne la "
          "connaissent pas : la table ne couvre que les amphibiens, les mammifères terrestres hors "
          "chauves-souris et les oiseaux chassés ou protégés de Guyane.")  # fmt: skip
    if p_ := proches(table, a.texte):
        print("Noms qui ressemblent :", ", ".join(p_))
    return 1


if __name__ == "__main__":
    sys.exit(main())
