"""Relit les pages publiques et refait les deux listes de `donnees/` (réseau nécessaire, 20 min).

    uv run --no-sync python scripts/faune_connue/recolter.py --sortie <dossier>

Sources, toutes publiques et sans compte :
- TAXREF (INPN), copie publiée chez GBIF sous licence CC BY 4.0 : noms retenus, noms français,
  synonymes, famille ;
- page de chaque espèce sur le site de TAXREF : son statut en Guyane ;
- GBIF : synonymes de sa taxonomie, et espèces signalées en Guyane (`country=GF`) que TAXREF
  ne retient pas, à relire ;
- arrêté du 25/03/2015 (oiseaux protégés de Guyane), texte de la page AIDA (Ineris) ;
- taxonomie de BirdNET (Cornell) : classe présente ou non dans BirdNET+ V3.0, heures de son ;
- liste des oiseaux de Guyane du SACC, sur Wikipedia : repère un nom de TAXREF qui n'est pas celui
  de l'espèce de Guyane (Himantopus himantopus pour H. mexicanus).

Seuls des noms d'espèces partent vers ces sites. Le script écrit `especes_guyane.csv`,
`birdnet_v3_fiches.csv`, `sources.json` et `a_trier.csv` (espèces laissées de côté, que
`donnees/arbitrages.csv` peut reprendre à la main). `croiser.py` n'a pas besoin du réseau.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import html
import http.client
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

GBIF = "https://api.gbif.org/v1"
TAXREF = "0e61f8fe-7d25-4f81-ada7-d970bbb2c6d6"
ARRETE = ("https://aida.ineris.fr/reglementation/arrete-250315-fixant-liste-oiseaux-"
          "representes-departement-guyane-proteges-lensemble")  # fmt: skip
PAGE_TAXREF = "https://taxref.mnhn.fr/taxref-web/taxa/"
BIRDNET = "https://birdnet.cornell.edu/taxonomy/api/species/"
# Oiseaux de Guyane d'après le comité sud-américain de classification (SACC), recopiés par Wikipedia
OISEAUX_SACC = ("https://en.wikipedia.org/w/index.php?title=List_of_birds_of_French_Guiana"
                "&action=raw")  # fmt: skip
# Mammifères laissés de côté : chauves-souris (ultrasons, au-dessus de ce que lisent les encodeurs)
# et mammifères de mer (ils ne s'entendent pas à un micro posé en forêt).
ORDRES_ECARTES = {"Chiroptera", "Cetacea", "Sirenia"}
CETACES = {"Balaenidae", "Balaenopteridae", "Delphinidae", "Iniidae", "Kogiidae", "Phocoenidae",
           "Physeteridae", "Pontoporiidae", "Ziphiidae"}  # fmt: skip
# Statuts de TAXREF gardés (légende de ses pages) : présente, native, endémique, subendémique,
# cryptogène, occasionnelle, introduite, envahissante. Écartés : absente, douteuse, citée par
# erreur, disparue, introduite non établie.
STATUTS = {"P": "présente", "N": "native", "E": "endémique", "S": "subendémique",
           "C": "cryptogène", "B": "occasionnelle", "I": "introduite",
           "J": "introduite envahissante"}  # fmt: skip
# Oiseaux nommés par la page « Pratiquer la chasse en Guyane » de l'OFB : liste des chassables (non
# exhaustive, dit la page) et tableau des quotas. La page donne des noms français, le nom latin est
# notre lecture ; les lignes de groupe (toucans, pigeons, perroquets) ne sont pas dépliées.
CHASSES = {
    "Tinamus major": "Grand tinamou", "Crypturellus variegatus": "Tinamou varié",
    "Odontophorus gujanensis": "Tocro", "Ortalis motmot": "Ortalide motmot",
    "Penelope marail": "Marail", "Crax alector": "Hocco", "Psophia crepitans": "Agami",
    "Amazona amazonica": "Amazone aourou", "Actitis macularius": "Chevalier grivelé",
    "Tringa semipalmata": "Chevalier semi-palmé", "Tringa melanoleuca": "Grand chevalier",
    "Dendrocygna autumnalis": "Dendrocygne à ventre noir",
    "Patagioenas speciosa": "Pigeon ramiret", "Spatula discors": "Sarcelle à ailes bleues",
    "Ramphastos tucanus": "Toucan à bec rouge", "Ramphastos vitellinus": "Toucan ariel",
    "Arenaria interpres": "Tournepierre à collier",
}  # fmt: skip
CHAMPS = ("groupe", "ordre", "famille", "cd_nom", "nom", "noms_francais", "noms_locaux",
          "autres_noms", "statut", "en_guyane", "source")  # fmt: skip
BINOME = re.compile(r"[A-Z][a-z]+ [a-z][a-z-]+")
# Descriptions en anglais de BirdNET : pays cités, et mots qui peuvent couvrir la Guyane
PAYS = re.compile("Argentina|Bolivia|Brazil|Colombia|Ecuador|Paraguay|Peru|Uruguay|Venezuela")
REGION = re.compile("French Guiana|Guianas|Guiana Shield|Guyana|Surinam|South America|Amazon|"
                    "Neotrop|New World|Americas|tropical America")


REPRISE: Path | None = None  # dossier des pages déjà lues, pour reprendre une récolte coupée


def lire(url: str) -> bytes:
    """Contenu d'une page, pris dans le dossier de reprise s'il y est déjà."""
    if REPRISE is None:
        return telecharger(url)
    garde = REPRISE / hashlib.sha256(url.encode()).hexdigest()
    if not garde.exists():
        octets = telecharger(url)
        # Un nom provisoire par fil : deux fils peuvent lire la même page au même moment.
        provisoire = garde.with_suffix(f".{threading.get_ident()}")
        try:
            provisoire.write_bytes(octets)
            provisoire.replace(garde)
        except PermissionError:  # Windows : l'autre fil tient le fichier ; la page est déjà lue
            provisoire.unlink(missing_ok=True)
        return octets
    return garde.read_bytes()


def telecharger(url: str, essais: int = 4) -> bytes:
    """Page lue sur le réseau ; une panne passagère, ou une connexion coupée avant la fin de la
    réponse, est réessayée ; un 404 rend une page vide."""
    requete = urllib.request.Request(url, headers={"User-Agent": "faune-connue/1.0"})
    for i in range(essais):
        try:
            with urllib.request.urlopen(requete, timeout=60) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return b"{}"
            if i == essais - 1:
                raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            if i == essais - 1:
                raise
        time.sleep(3 * (i + 1))
    raise RuntimeError(url)


def api(chemin: str, **parametres) -> dict:
    """Réponse JSON de l'interface de GBIF."""
    return json.loads(lire(f"{GBIF}/{chemin}?{urllib.parse.urlencode(parametres)}"))


def oiseaux_proteges(texte: str) -> list[dict]:
    """Espèces de l'arrêté : « Nom français/Autre nom (Nom latin/Ancien nom). », par article."""
    parties = re.split(r"Article (\d+)(?:er)? de l'arrêté du 25 mars 2015", texte)
    sortie = []
    for numero, corps in zip(parties[1::2], parties[2::2], strict=True):
        if numero not in ("2", "3"):
            continue
        for m in re.finditer(r"([A-ZÉÈ][^().]*?) \(([A-Z][a-z]+ [^()]*)\)", corps):
            noms = [x.strip(" .") for x in m[2].replace("[", "").replace("]", "").split("/")]
            noms = list(dict.fromkeys(BINOME.match(x)[0] for x in noms if BINOME.match(x)))
            if noms:
                sortie.append({"francais": m[1].strip(), "noms": noms, "article": numero})
    return sortie


def texte_page(octets: bytes) -> str:
    """Texte d'une page web, balises et blancs en trop retirés."""
    t = octets.decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style|head|nav).*?</\1>", "", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).replace("’", "'")


def taxons_taxref(classe: int) -> list[dict]:
    """Toutes les espèces retenues d'une classe dans TAXREF (France entière, outre-mer compris)."""
    sortie, debut = [], 0
    while True:
        page = api("species/search", datasetKey=TAXREF, highertaxonKey=classe, rank="SPECIES",
                   status="ACCEPTED", limit=200, offset=debut)  # fmt: skip
        sortie += page["results"]
        if page["endOfRecords"]:
            return sortie
        debut += 200


def signalees(classe: int) -> dict[int, int]:
    """Clé d'espèce de GBIF -> nombre de signalements en Guyane."""
    r = api("occurrence/search", country="GF", classKey=classe, limit=0, facet="speciesKey",
            facetLimit=3000)  # fmt: skip
    return {int(c["name"]): c["count"] for c in r["facets"][0]["counts"]}


def synonymes(cle: int | None) -> set[str]:
    """Synonymes à deux mots d'un taxon ; « en partie » et noms mal appliqués sont écartés."""
    if not cle:
        return set()
    r = api(f"species/{cle}/synonyms", limit=300).get("results", [])
    return {s["canonicalName"] for s in r
            if BINOME.fullmatch(s.get("canonicalName") or "")
            and s.get("taxonomicStatus") not in ("PROPARTE_SYNONYM", "MISAPPLIED")}  # fmt: skip


def cle_gbif(taxon: dict) -> int | None:
    """Espèce de la taxonomie de GBIF à laquelle un taxon de TAXREF est rattaché."""
    cle = taxon.get("nubKey")
    return api(f"species/{cle}").get("speciesKey") if cle else None


def nom(taxon: dict) -> str:
    """Nom latin sans auteur ; une espèce pas encore nommée (« Scinax sp. 1 ») garde le sien."""
    return taxon.get("canonicalName") or taxon["scientificName"]


def noms_courants(taxon: dict, langue: str) -> str:
    """Noms courants de TAXREF séparés par « | », sans l'article entre parenthèses. `langue` :
    "fra", ou "" pour les noms créoles et amérindiens, dont la copie de GBIF tait la langue."""
    noms = []
    for v in taxon.get("vernacularNames", []):
        if v.get("language", "") == langue:
            noms += [re.sub(r"\s*\((?:Le|La|L'|Les)\)", "", x).strip()
                     for x in v["vernacularName"].split(",")]  # fmt: skip
    return "|".join(dict.fromkeys(x for x in noms if x))


def statut_guyane(page: str) -> str:
    """Code de TAXREF pour la Guyane, lu sur la page de l'espèce ; « ? » s'il n'y est pas."""
    m = re.search(r"Guyane française\s*\(<span>(\w)</span>\)", page)
    return m[1] if m else "?"


def ligne(taxon: dict, groupe: str, en_guyane: str = "", cle: int | None = None) -> dict:
    """Ligne de `especes_guyane.csv` pour un taxon de TAXREF."""
    nom_retenu = nom(taxon)
    autres = (synonymes(taxon["key"]) | synonymes(cle)) - {nom_retenu}
    return {"groupe": groupe, "ordre": taxon.get("order", ""), "famille": taxon.get("family", ""),
            "cd_nom": taxon.get("taxonID", ""), "nom": nom_retenu,
            "noms_francais": noms_courants(taxon, "fra"), "noms_locaux": noms_courants(taxon, ""),
            "autres_noms": "|".join(sorted(autres)),
            "statut": "", "en_guyane": STATUTS.get(en_guyane, ""), "source": "TAXREF"}  # fmt: skip


def fiche_birdnet(espece: dict) -> dict:
    """Fiche de BirdNET, cherchée sous le nom retenu puis sous chaque autre nom."""
    for n in [espece["nom"], *filter(None, espece["autres_noms"].split("|"))]:
        f = json.loads(lire(BIRDNET + urllib.parse.quote(n)))
        if f.get("found", True) and f.get("birdnet_id"):
            m = f.get("models", {}).get("BirdNET+ V3.0", {})
            return {"nom": espece["nom"], "nom_birdnet": f["scientific_name"], "cherche": n,
                    "autres_noms_birdnet": "|".join(f.get("scientific_name_aliases", [])),
                    "classe_v3": int(bool(m.get("in_model"))), "heures": m.get("training_hours"),
                    "separee_de": f.get("split_from", ""),
                    "version": f["taxonomy_version"]}  # fmt: skip
    return {"nom": espece["nom"], "nom_birdnet": "", "cherche": "", "autres_noms_birdnet": "",
            "classe_v3": 0, "heures": "",
            "separee_de": "", "version": ""}  # fmt: skip


def avec_arbitrages(especes: list[dict]) -> list[dict]:
    """Espèces à chercher chez BirdNET : celles des sources, avec les noms et les espèces ajoutés à
    la main dans `donnees/arbitrages.csv`, celles dont une espèce de Guyane a été séparée, et les
    formes de Guyane que TAXREF laisse sous un nom plus large."""
    with (Path(__file__).with_name("donnees") / "arbitrages.csv").open(encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    plus = {r["nom"]: r["autre_nom"] for r in lignes if r["decision"] == "synonyme"}
    sortie = [e | {"autres_noms": "|".join(filter(None, [plus.get(e["nom"]), e["autres_noms"]]))}
              for e in especes]  # fmt: skip
    sortie += [{"nom": r["nom"], "autres_noms": r["autre_nom"]} for r in lignes
               if r["decision"] == "ajouter"]  # fmt: skip
    deja = {e["nom"] for e in sortie}
    larges = {r["autre_nom"].split("|")[0] for r in lignes
              if r["decision"] in ("separee_de", "forme_de_guyane")}
    return sortie + [{"nom": n, "autres_noms": ""} for n in sorted(larges - deja)]


def noms_trop_larges(especes: list[dict], separees: dict[str, str], sacc: set[str],
                     ailleurs: set[str], decides: set[str]) -> list[dict]:
    """Oiseaux dont le nom retenu est peut-être celui d'une autre espèce que celle de Guyane : aucun
    de leurs noms n'est dans la liste du SACC, BirdNET en a séparé une espèce (`separees` :
    nouvelle -> ancienne), ou sa description le fait vivre dans d'autres pays (`ailleurs`). Ceux de
    `decides` (donnees/arbitrages.csv) sont déjà relus."""
    sortie = []
    for nom_, autres in {e["nom"]: e["autres_noms"] for e in especes
                         if e["groupe"] == "oiseau"}.items():  # fmt: skip
        if nom_ in decides:
            continue
        if not {nom_, *autres.split("|")} & sacc:
            sortie.append({"groupe": "oiseau", "nom": nom_, "cas": "absent de la liste du SACC"})
        sortie += [{"groupe": "oiseau", "nom": nom_, "cas": f"BirdNET en sépare {n}"}
                   for n, ancienne in separees.items() if ancienne == nom_]
        sortie += [{"groupe": "oiseau", "nom": nom_, "cas": f"BirdNET décrit {n} ailleurs"}
                   for n in sorted({nom_, *autres.split("|")} & ailleurs)]
    return sortie


def vit_ailleurs(description: str) -> bool:
    """Vrai si la description cite des pays d'Amérique du Sud sans rien qui couvre la Guyane."""
    return bool(PAYS.search(description)) and not REGION.search(description)


def taxonomie_birdnet() -> tuple[dict[str, str], set[str]]:
    """Espèces que la taxonomie de BirdNET dit séparées d'une autre (nouvelle -> ancienne), et
    espèces que sa description en anglais fait vivre ailleurs qu'en Guyane."""
    separees, ailleurs, page = {}, set(), 1
    while True:
        r = json.loads(lire(f"{BIRDNET.rstrip('/')}?per_page=200&page={page}"))
        for x in r["results"]:
            if x.get("split_from"):
                separees[x["scientific_name"]] = x["split_from"]
            if vit_ailleurs((x.get("descriptions") or {}).get("en") or ""):
                ailleurs.add(x["scientific_name"])
        if page * r["per_page"] >= r["total"]:
            return separees, ailleurs
        page += 1


def ecrire(chemin: Path, lignes: list[dict], champs: list[str] | tuple) -> None:
    with chemin.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(champs), lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--sortie", type=Path, required=True)
    p.add_argument("--reprise", type=Path, help="garder les pages lues dans ce dossier (≈ 50 Mo)")
    a = p.parse_args(argv)
    a.sortie.mkdir(parents=True, exist_ok=True)
    if a.reprise:
        global REPRISE
        REPRISE = a.reprise
        REPRISE.mkdir(parents=True, exist_ok=True)
    especes, trier = [], []
    with ThreadPoolExecutor(4) as fils:
        for classe, cle_nub, groupe in (("Amphibia", 131, "amphibien"),
                                        ("Mammalia", 359, "mammifère")):  # fmt: skip
            racine = [t for t in api("species", datasetKey=TAXREF, name=classe)["results"]
                      if t["rank"] == "CLASS"][0]["key"]  # fmt: skip
            taxons = [t for t in taxons_taxref(racine) if t.get("order") not in ORDRES_ECARTES
                      and t.get("family") not in CETACES]  # fmt: skip
            cles = list(fils.map(cle_gbif, taxons))
            codes = list(fils.map(lambda t: statut_guyane(html.unescape(
                lire(PAGE_TAXREF + t["taxonID"]).decode("utf-8", "replace"))), taxons))  # fmt: skip
            gardes = [x for x in zip(taxons, cles, codes, strict=True) if x[2] in STATUTS]
            especes += fils.map(lambda x, g=groupe: ligne(
                x[0], "primate" if x[0].get("order") == "Primates" else g, x[2], x[1]),
                gardes)  # fmt: skip
            trier += [{"groupe": groupe, "nom": nom(t), "cas": f"TAXREF, statut {code}"}
                      for t, code in zip(taxons, codes, strict=True)
                      if code not in STATUTS and code != "A"]  # fmt: skip
            restes = {c: n for c, n in signalees(cle_nub).items() if c not in cles}
            for r in fils.map(lambda c: api(f"species/{c}"), restes):
                if r.get("order") in ORDRES_ECARTES or r.get("family") in CETACES:
                    continue
                trier.append({"groupe": groupe, "nom": nom(r), "cas": "GBIF seul",
                              "signalements_gbif": restes[r["key"]]})  # fmt: skip
            print(groupe, len(gardes), "gardés", flush=True)

        oiseaux = oiseaux_proteges(texte_page(lire(ARRETE)))
        oiseaux += [{"francais": f, "noms": [n], "article": "chasse"} for n, f in CHASSES.items()]

        def oiseau(o: dict) -> dict:
            for n in o["noms"]:
                r = [t for t in api("species", datasetKey=TAXREF, name=n).get("results", [])
                     if t.get("class") == "Aves"]  # fmt: skip
                if r:
                    t = r[0]
                    if t.get("acceptedKey"):
                        t = api(f"species/{t['acceptedKey']}")
                    break
            else:
                t = {"canonicalName": o["noms"][0], "key": None, "vernacularNames": []}
            cle = cle_gbif(t) if t["key"] else None
            e = ligne(t, "oiseau", "", cle)
            e["autres_noms"] = "|".join(
                sorted((set(e["autres_noms"].split("|")) | set(o["noms"])) - {"", e["nom"]}))
            e["noms_francais"] = "|".join(dict.fromkeys(
                [*o["francais"].split("/"), *filter(None, e["noms_francais"].split("|"))]))
            e["statut"] = ("chassé" if o["article"] == "chasse"
                           else f"protégé (article {o['article']})")  # fmt: skip
            e["source"] = ("page de l'OFB" if o["article"] == "chasse" else "arrêté du 25/03/2015")
            if not t["key"]:
                trier.append({"groupe": "oiseau", "nom": e["nom"], "cas": "absent de TAXREF"})
            return e

        especes += fils.map(oiseau, oiseaux)
        print("oiseaux", len(oiseaux), flush=True)
        fiches = list(fils.map(fiche_birdnet, avec_arbitrages(especes)))
    ecrire(a.sortie / "especes_guyane.csv", especes, CHAMPS)
    ecrire(a.sortie / "birdnet_v3_fiches.csv", fiches, list(fiches[0]))
    with (Path(__file__).with_name("donnees") / "arbitrages.csv").open(encoding="utf-8") as f:
        decides = {r["nom"] for r in csv.DictReader(f)}
    sacc = set(re.findall(r"''\[*([A-Z][a-z]+ [a-z]+)", lire(OISEAUX_SACC).decode("utf-8")))
    separees, ailleurs = taxonomie_birdnet()
    trier += noms_trop_larges(especes, separees, sacc, ailleurs, decides)
    ecrire(a.sortie / "a_trier.csv", trier, ("groupe", "nom", "cas", "signalements_gbif"))
    jeu = api(f"dataset/{TAXREF}")
    (a.sortie / "sources.json").write_text(json.dumps({
        "lu_le": date.today().isoformat(), "taxref": jeu["citation"]["text"],
        "taxref_publie_le": jeu["pubDate"][:10], "taxref_licence": jeu["license"],
        "birdnet_taxonomie": sorted({f["version"] for f in fiches if f["version"]}),
        "arrete": ARRETE, "oiseaux_sacc": OISEAUX_SACC,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # fmt: skip


if __name__ == "__main__":
    main()
