# ruff: noqa: E501
"""Ce que la base dit de chaque site : la partie calculée des fiches `documentation/sites/`.

    uv run python scripts/sites/faits_base.py                 # affiche tous les sites
    uv run python scripts/sites/faits_base.py Mataroni        # un seul site
    uv run python scripts/sites/faits_base.py --ecrire        # fiches existantes et LISEZMOI.md

`--ecrire` ne remplace que le texte placé entre `<!-- base : début -->` et `<!-- base : fin -->` ;
le reste de la fiche, écrit à la main, n'est jamais touché. Le tableau d'ensemble des sites va dans
`LISEZMOI.md`, entre les mêmes marques. Base ouverte en lecture seule. Compter deux minutes : c'est
l'empreinte de la base (`database_fingerprint`), qui compte les lignes de toutes les tables.

Campagne et point d'écoute : une ligne par relevé, et en 2026 par secteur ou parcelle quand le
relevé a de tels dossiers. Le tableau d'ensemble compte pour une seule campagne de pose les lignes
d'un site dont les dates se touchent (`nombre_campagnes`). Un enregistreur revenu au même site à une
autre période est un autre point d'écoute : le numéro de série ne dit pas l'endroit. En 2023, le
point est la station, la même toute l'année, et les lignes sont les six périodes entre deux relèves.
Les dates affichées sont celles des enregistrements gardés par le contrôle qualité.

Inventaire et drapeaux : fonctions de `kit.exploration.inventaire`, nommées à côté du chiffre.
Écoutes : exports versionnés d'A. blanci. Un enregistrement est positif s'il porte un intervalle
`valable` de `blanci` ou `blanci_chorus`, quelle que soit la version de l'écoute qui le porte : une
réécoute ne retire que ce qu'elle couvre. « A. blanci ? » est compté à part. Les retours de Benoît
(20 extraits, en base seulement) n'y sont pas : certains reprennent nos intervalles en disant qu'ils
sont faux (annotations/README.md). Un extrait qu'il a relu et que nous n'avons pas réannoté n'a plus
d'intervalle `valable` : il n'est compté ni dans les positifs ni dans « A. blanci ? ». Les fiches
citent ces retours à la main. Les étiquettes par fenêtre (table `labels`) sont données à part.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pandas as pd

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # avant d'importer kit
from kit.core.config import default_user_config, load_config
from kit.exploration import inventaire as inv

DEPOT = Path(__file__).resolve().parents[2]
FICHES = DEPOT / "documentation" / "sites"
ANNOTATIONS = DEPOT / "detecteurs" / "Blanci" / "annotations"
DEBUT, FIN = "<!-- base : début -->", "<!-- base : fin -->"
SURS = {"blanci", "blanci_chorus"}


def ouvrir(cfg: dict) -> sqlite3.Connection:
    uri = Path(cfg["paths"]["db"]).resolve().as_uri() + "?mode=ro"
    return sqlite3.connect(uri, uri=True)


def marquer(rec: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """`rec` avec `secteur` (sous-dossier de 2026 qui réunit plusieurs micros), `point` et `pose`.

    `point` : le nom affiché, station en 2023 et micro en 2026. `pose` : ce qui fait un point
    d'écoute distinct, soit (campagne, micro) en 2026 et la station en 2023.
    """
    rec = rec.copy()
    dossier = rec["path"].str.split("/").str[2].fillna("")
    dedans = rec["campaign"] & rec["dataset"].eq("2026")
    nb = rec[dedans].groupby([rec["survey"], dossier])["mic_id"].transform("nunique")
    rec["secteur"] = dossier.where(nb.reindex(rec.index).gt(1), "")
    noms = {(site, mic): nom for site in cfg["plan"]["stations_2023"]
            for mic, nom in stations(cfg, site).items()}
    rec["point"] = [noms.get(k, k[1]) for k in zip(rec["site"], rec["mic_id"], strict=True)]
    en_2026 = rec["dataset"].eq("2026")
    rec["pose"] = (rec["survey"] + "|" + rec["secteur"] + "|" + rec["mic_id"]).where(
        en_2026, rec["point"])
    return rec


def jour(t: pd.Timestamp) -> str:
    return f"{t:%d/%m/%Y}"


def periode(g: pd.DataFrame) -> str:
    """Premier et dernier jour des enregistrements gardés : un essai écarté ne date pas une pose."""
    jours = g.loc[~g["excluded"], "day"]
    return f"{jour(jours.min())} → {jour(jours.max())}" if len(jours) else "aucun gardé"


def nombre(x: float) -> str:
    return f"{x:,.0f}".replace(",", " ")


def pluriel(n: int, mot: str) -> str:
    return f"{nombre(n)} {mot}{'s' if n > 1 else ''}"


def stations(cfg: dict, site: str) -> dict[str, str]:
    """Micro → station, pour un site de 2023 (`plan.stations_2023`) ; vide pour un site de 2026."""
    par_site = cfg["plan"]["stations_2023"].get(site, {})
    return {mic: nom for nom, mics in par_site.items() for mic in mics}


def ecoutes() -> pd.DataFrame:
    """Une ligne par enregistrement écouté au poste : `pos`, `doute` (règle en tête de fichier)."""
    extraits = pd.read_csv(ANNOTATIONS / "extraits_annotes.csv")
    intervalles = pd.read_csv(ANNOTATIONS / "intervalles_annotes.csv")
    valables = intervalles[intervalles["valable"]]
    surs = set(valables.loc[valables["label"].isin(SURS), "span_id"])
    doutes = set(valables.loc[valables["label"].eq("blanci_uncertain"), "span_id"])
    # Toutes les versions : `valable` dit déjà ce qu'une réécoute a remplacé. Exiger en plus la
    # dernière version perdrait ce qu'une réécoute partielle ne couvre pas.
    extraits = extraits.assign(pos=extraits["span_id"].isin(surs),
                               doute=extraits["span_id"].isin(doutes),
                               plan=extraits["source"].eq("plan"))
    out = extraits.groupby("recording_id")[["pos", "doute", "plan"]].any()
    out["doute"] &= ~out["pos"]
    return out.reset_index()


def etiquettes(con: sqlite3.Connection) -> pd.DataFrame:
    """Les étiquettes par fenêtre (table `labels`), une ligne par enregistrement et annotateur."""
    lab = pd.read_sql_query(
        "SELECT w.recording_id, l.annotator, l.label FROM labels l JOIN windows w USING (window_id)",
        con)
    lab["pos"] = lab["label"].isin(SURS)
    return lab.groupby(["recording_id", "annotator"])["pos"].any().reset_index()


def bilan_ecoutes(g: pd.DataFrame, lus: pd.DataFrame) -> dict[str, int]:
    """Écoutes et positifs parmi les enregistrements de `g` : enregistrements et points d'écoute."""
    e = lus.merge(g[["recording_id", "pose"]], on="recording_id")
    return {"ecoutes": len(e), "points_ecoutes": e["pose"].nunique(), "pos": int(e["pos"].sum()),
            "points_pos": e.loc[e["pos"], "pose"].nunique(), "doute": int(e["doute"].sum())}


def campagnes(rec: pd.DataFrame, cfg: dict, lus: pd.DataFrame) -> list[str]:
    """Tableau des campagnes d'un site : dates déclarées (`qc.surveys`), effectifs, écoutes.

    Les enregistrements écoutés hors des dates d'un relevé ont leur ligne : la colonne des écoutes
    fait ainsi le total du site.
    """
    declare = {(s["survey"], s.get("site")): s for s in cfg["qc"]["surveys"]}
    dedans = rec[rec["campaign"]]
    lignes = ["| Relevé (dossier) | Pose et relève déclarées | Premier et dernier enregistrement gardé "
              "| Points d'écoute | Gardés | Écartés | Heures gardées | Écoutés (points) "
              "| Positifs sûrs (points) | « A. blanci ? » |", "|" + "---|" * 10]
    for (releve, secteur), g in sorted(dedans.groupby(["survey", "secteur"]),
                                       key=lambda kg: (kg[1]["local"].min(), kg[0])):
        s = declare.get((releve, g["site"].iloc[0])) or declare.get((releve, None))
        dates = (f"{jour(pd.Timestamp(s['start']))} → {jour(pd.Timestamp(s['end']))}"
                 if s else "non déclarées")
        garde = g[~g["excluded"]]
        nom = releve.split("/", 1)[-1] + (f", {secteur}" if secteur else "")
        b = bilan_ecoutes(g, lus)
        lignes.append(
            f"| {nom} | {dates} | {periode(g)} "
            f"| {g['pose'].nunique()} | {nombre(len(garde))} | {nombre(len(g) - len(garde))} "
            f"| {nombre(garde['duration_s'].sum() / 3600)} | {b['ecoutes']} ({b['points_ecoutes']}) "
            f"| {b['pos']} ({b['points_pos']}) | {b['doute']} |")
    h = bilan_ecoutes(rec[~rec["campaign"]], lus)
    if h["ecoutes"]:
        lignes.append(f"| hors relevé, écoutés pour contrôle | | | | | | | {h['ecoutes']} "
                      f"| {h['pos']} | {h['doute']} |")
    return lignes


def nombre_campagnes(dans: pd.DataFrame) -> int:
    """Campagnes de pose d'un site : ses relevés et secteurs, réunis quand leurs dates se touchent.

    Deux secteurs posés la même semaine font une campagne ; une année suivie en six relevés aussi.
    """
    bornes = dans.groupby(["survey", "secteur"])["day"].agg(["min", "max"]).sort_values("min")
    fin_avant = bornes["max"].cummax().shift()
    return int((bornes["min"] > fin_avant).sum()) + (1 if len(bornes) else 0)


def ensemble(rec: pd.DataFrame, lus: pd.DataFrame) -> str:
    """Tableau d'ensemble, une ligne par site et un total (`rec` passé par `marquer`)."""
    lignes = ["| Site | Jeu | Campagnes | Premier et dernier enregistrement gardé "
              "| Points d'écoute "
              "| Heures gardées | Points écoutés | Enregistrements écoutés | Positifs sûrs "
              "| Points à positifs | « A. blanci ? » |", "|" + "---|" * 11]
    total = dict.fromkeys(("camp", "points", "heures", "points_ecoutes", "ecoutes", "pos",
                           "points_pos", "doute"), 0)
    debut = rec[rec["campaign"]].groupby("site")["local"].min().sort_values()
    for site in debut.index:
        s = rec[rec["site"].eq(site)]
        dans = s[s["campaign"]]
        b = bilan_ecoutes(s, lus) | {
            "camp": nombre_campagnes(dans),
            "points": dans["pose"].nunique(),
            "heures": dans.loc[~dans["excluded"], "duration_s"].sum() / 3600}
        for k in total:
            total[k] += b[k]
        lignes.append(
            f"| [{site}]({site}.md) | {dans['dataset'].iloc[0]} | {b['camp']} "
            f"| {periode(dans)} | {b['points']} "
            f"| {nombre(b['heures'])} | {b['points_ecoutes']} | {b['ecoutes']} | {b['pos']} "
            f"| {b['points_pos']} | {b['doute']} |")
    lignes.append(
        f"| **Total** | | {total['camp']} | | {total['points']} | {nombre(total['heures'])} "
        f"| {total['points_ecoutes']} | {nombre(total['ecoutes'])} | {total['pos']} "
        f"| {total['points_pos']} | {total['doute']} |")
    return "\n".join(lignes)


def remplacer(fichier: Path, bloc: str) -> bool:
    """Remplace le bloc marqué de `fichier` ; faux, sans rien écrire, s'il n'y en a pas un seul.

    Une marque est seule sur sa ligne : une phrase qui la cite n'en est pas une.
    """
    lignes = fichier.read_text(encoding="utf-8").split("\n")
    debuts = [i for i, x in enumerate(lignes) if x == DEBUT]
    fins = [i for i, x in enumerate(lignes) if x == FIN]
    if len(debuts) != 1 or len(fins) != 1 or fins[0] < debuts[0]:
        return False
    texte = "\n".join([*lignes[:debuts[0]], bloc, *lignes[fins[0] + 1:]])
    fichier.write_text(texte, encoding="utf-8", newline="\n")
    return True


def faits(site: str, rec: pd.DataFrame, cfg: dict, lus: pd.DataFrame, lab: pd.DataFrame) -> str:
    """Le bloc Markdown d'un site (sans la ligne de provenance)."""
    s = rec[rec["site"] == site]
    dans, hors = s[s["campaign"]], s[~s["campaign"]]
    noms = stations(cfg, site)
    points = dans["pose"].nunique()
    micros = set(dans["mic_id"])
    lignes: list[tuple[str, str, str]] = []

    detail = ("stations " + ", ".join(
        f"{n} ({', '.join(m for m, k in noms.items() if k == n)})" for n in sorted(set(noms.values())))
        if noms else "un point = un enregistreur pendant une campagne"
        + (f" ; la base, qui ne compte que l'enregistreur et le site, en donne {len(micros)}"
           if points != len(micros) else ""))
    lignes.append(("Points d'écoute", f"{points} : {detail}",
                   "`plan.stations_2023`" if noms else "relevé, secteur et `mic_id`"))

    ailleurs = rec[rec["campaign"] & rec["mic_id"].isin(micros) & rec["site"].ne(site)]
    par_site = ailleurs.groupby("site")["mic_id"].nunique().sort_values(ascending=False)
    lignes.append(("Enregistreurs", f"{len(micros)}, dont {ailleurs['mic_id'].nunique()} aussi en service "
                   "à un autre site" + (" : " + ", ".join(f"{k} {v}" for k, v in par_site.items())
                                        if len(par_site) else ""), "`load_recordings`, `mic_id`"))

    prog = inv.recording_programme(s)
    horaires = prog.groupby("label")["mic_id"].nunique()
    lignes.append(("Heures couvertes (heure locale)", " ; ".join(
        f"{k.replace('-', ' à ')} ({v} sur {len(micros)})" for k, v in horaires.items())
        + ", 2 min toutes les 30 min", "`recording_programme`"))
    bilan = inv.completeness_summary(inv.mic_days(s, prog))
    lignes.append(("Jours complets entre pose et relève", f"{bilan['complete']} jours-enregistreur "
                   f"sur {bilan['mic_days']}", "`mic_days`, `completeness_summary`"))

    drapeaux = inv.flag_counts(s, cfg)
    causes = ", ".join(f"{k} {v}" for k, v in drapeaux["causes"].items())
    lignes.append(("Écartés par le contrôle qualité", f"{drapeaux['excluded']} sur {nombre(len(s))}"
                   + (f" : {causes}" if causes else ""), "`flag_counts`"))
    if len(hors):
        lignes.append(("Fichiers hors relevé", f"{len(hors)}, du {jour(hors['day'].min())} au "
                       f"{jour(hors['day'].max())}, durée médiane {hors['duration_s'].median():.0f} s, "
                       f"maximale {hors['duration_s'].max():.0f} s", "`campaign_blocks`, `off_campaign`"))

    e = lus.merge(s[["recording_id", "point", "pose"]], on="recording_id")
    pos = e[e["pos"]]
    lignes.append(("Enregistrements écoutés au poste", f"{len(e)}, dont {int(e['plan'].sum())} tirés "
                   f"par le plan d'annotation ; {e['pose'].nunique()} points écoutés sur {points}",
                   "`extraits_annotes.csv`"))
    lignes.append(("Positifs sûrs", f"{pluriel(len(pos), 'enregistrement')}, sur {pluriel(pos['pose'].nunique(), 'point')}"
                   f" ; « A. blanci ? » : {int(e['doute'].sum())}", "`extraits_annotes.csv`, `intervalles_annotes.csv`"))
    if len(pos):
        compte = pos.groupby("point").size().sort_index()
        lignes.append(("Points à positifs", ", ".join(f"{k} ({v})" for k, v in compte.items()),
                       "même règle"))
    anciens = lab.merge(s[["recording_id", "point"]], on="recording_id")
    for qui, g in anciens.groupby("annotator"):
        p = g[g["pos"]]
        seuls = sorted(set(p["point"]) - set(pos["point"]))
        titre = {"Biophonia": "Détections de BlanciNet vérifiées par Benoît (annotateur "
                              "« Biophonia » en base)"}.get(qui, f"Étiquettes par fenêtre de {qui}")
        lignes.append((titre, f"{pluriel(len(g), 'enregistrement')}, "
                       f"{pluriel(len(p), 'positif')} sur {pluriel(p['point'].nunique(), 'point')}"
                       + (f", dont {len(seuls)} sans positif au poste : {', '.join(seuls)}"
                          if seuls else ""), "table `labels`"))

    texte = [*campagnes(s, cfg, lus), "", "| Fait | Valeur | D'où vient le chiffre |",
             "|---|---|---|", *(f"| {a} | {b} | {c} |" for a, b, c in lignes)]
    return "\n".join(texte)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("sites", nargs="*")
    ap.add_argument("--ecrire", action="store_true", help="met à jour les fiches existantes")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # console Windows en cp1252 : « → » la fait échouer
    cfg = load_config(default_user_config())
    con = ouvrir(cfg)
    rec = marquer(inv.load_recordings(con, cfg), cfg)
    connus = sorted(rec["site"].unique())
    if inconnus := sorted(set(args.sites) - set(connus)):
        ap.error(f"site inconnu en base : {', '.join(inconnus)} (connus : {', '.join(connus)})")
    lus, lab = ecoutes(), etiquettes(con)
    empreinte = inv.database_fingerprint(con)
    source = (f"Calculé le {date.today():%d/%m/%Y} par `scripts/sites/faits_base.py`, base en lecture "
              f"seule, empreinte de l'inventaire `{empreinte['inventory_sha256'][:12]}`, des drapeaux "
              f"`{empreinte['flags_sha256'][:12]}`, dernière écoute {empreinte['last_span'][:10]}.")
    tableau = f"{DEBUT}\n{source}\n\n{ensemble(rec, lus)}\n{FIN}"
    if args.ecrire:
        fait = remplacer(FICHES / "LISEZMOI.md", tableau)
        print("LISEZMOI.md : " + ("tableau mis à jour" if fait else "marques absentes, rien écrit"))
    elif not args.sites:
        print(tableau)
    for site in args.sites or connus:
        bloc = f"{DEBUT}\n{source}\n\n{faits(site, rec, cfg, lus, lab)}\n{FIN}"
        fiche = FICHES / f"{site}.md"
        if not args.ecrire:
            print(f"\n## {site}\n\n{bloc}")
            continue
        if not fiche.exists():
            print(f"{site} : pas de fiche, rien écrit")
            continue
        fait = remplacer(fiche, bloc)
        print(f"{site} : " + ("fiche mise à jour" if fait else "marques absentes, rien écrit"))


if __name__ == "__main__":
    main()
