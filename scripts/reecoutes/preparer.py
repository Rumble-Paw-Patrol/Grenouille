"""Extraits d'A. blanci à réécouter : page HTML, tableau, files du poste, poids des doutes.

    uv run --no-sync python scripts/reecoutes/suspects.py      (d'abord : scores hors tour)
    uv run --no-sync python scripts/reecoutes/preparer.py --reperes     (puis : reperes.csv)
    uv run --no-sync python scripts/reecoutes/preparer.py               (enfin : tout le reste)

Lecture seule de la base et de l'audio. Sorties dans rapports/autonomie-noel/reecoutes/ (non
versionné : les extraits situent une espèce protégée) :

- reecoutes.html : une page unique, sans réseau, avec les images et les sons ;
- reecoutes.csv : le tableau ; images/ et sons/ : les mêmes, un fichier par fiche ;
- poids.csv : positifs et points d'écoute avec et sans les doutes ;
- reperes.csv : les mêmes mesures sur des A. blanci sûrs et non mis en doute, pour comparer ;
- commentaires_non_retenus.csv : tous les commentaires où la règle n'a pas vu de doute ;
- file/reecoutes_entrainement/ et file/reecoutes_test/ : files au format du kit, et
  file/poste.yaml, la configuration qui les ouvre au poste.

Trois fichiers écrits à la main sont lus à côté des sorties : ils citent des lieux et un document à
diffusion restreinte, ils n'ont donc pas leur place dans un script public. connus.csv : les cas
connus ; ecartes.csv : les doutes où un second humain a répondu contre A. blanci, avec la raison ;
contexte.json : campagnes de repère et phrases de la page. Trois groupes :

1. les cas de connus.csv, les « A. blanci ? » et les doutes écrits de l'entraînement ;
2. les étiquettes d'entraînement que contredisent les scores hors tour (suspects.py) ;
3. le test : seulement les doutes écrits par un humain. Aucun score de nos modèles n'est lu ni
   montré pour ces extraits : choisir d'après eux avantagerait ces modèles au moment du jugement.

Doute écrit : la dernière version de l'écoute porte « A. blanci ? », ou son commentaire contient
une tournure de `DOUTES`. La même règle vaut pour l'entraînement et pour le test.
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

ICI = Path(__file__).resolve().parent
sys.path[:0] = [str(ICI), str(ICI.parent / "banc_blanci")]
import banc_commun as C  # noqa: E402
import mesures as M  # noqa: E402
import page as P  # noqa: E402
from suspects import lire_contexte  # noqa: E402

SORTIE = C.ROOT / "rapports" / "autonomie-noel" / "reecoutes"
CONTEXTE_S = 3.0  # son lu de part et d'autre pour mesurer le fond, ni montré ni joué
MOTIF = "reecoute"  # motif des files, affiché par le poste avant l'écoute
MASQUES = ("Benoît",)  # collègues dont le poste cache l'avis à l'ouverture des files
MORCEAU_S = 30.0  # une écoute plus longue est montrée par morceaux de cette durée
# Tournures qui disent un doute, cherchées sans accents ni majuscules dans les commentaires.
DOUTES = (
    r"\?", r"\bdout", r"convaincu", r"conviction", r"difficile", r"pas facile", r"on dirait",
    r"sais pas", r"pas certain", r"quasi sur", r"\d ?% sur", r"inclassable", r"verif",
    r"perturbe", r"meme probleme", r"impression", r"me semble", r"je pense", r"du principe",
)  # fmt: skip
# Sites de 2026 présents dans les fichiers de détections de BlanciNet importés en base.
COUVERTS = ("CDR", "Mataroni", "PatawaOuest", "RNRT")


def _extraire():
    """scripts/banc_blanci/extraire.py, sous un nom à lui (un autre script s'appelle pareil)."""
    spec = importlib.util.spec_from_file_location(
        "banc_extraire", ICI.parent / "banc_blanci" / "extraire.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def cle(recording_id: str, debut: float) -> str:
    return f"{recording_id}@{float(debut):.2f}"


def lire_connus(chemin: Path) -> pd.DataFrame:
    d = pd.read_csv(chemin, sep=";", dtype={"recording_id": str}, encoding="utf-8-sig")
    d = d.fillna({"rapport": "", "autre": ""})
    d["extrait_id"] = [cle(r, s) for r, s in zip(d["recording_id"], d["debut_s"], strict=True)]
    if d["extrait_id"].duplicated().any():
        raise ValueError(f"{chemin.name} : deux lignes pour le même extrait")
    return d


def lire_ecartes(chemin: Path) -> pd.DataFrame:
    d = pd.read_csv(chemin, sep=";", dtype={"recording_id": str}, encoding="utf-8-sig")
    d["extrait_id"] = [cle(r, s) for r, s in zip(d["recording_id"], d["debut_s"], strict=True)]
    return d


def sans_seconde_reponse(ecartes: set[str], spans: pd.DataFrame, annotateur: str) -> set[str]:
    """Extraits écartés que personne d'autre que `annotateur` n'a écoutés : à remettre en liste."""
    autres = spans[spans["annotator"] != annotateur]
    vus = {cle(r, s) for r, s in zip(autres["recording_id"], autres["start_s"], strict=True)}
    return set(ecartes) - vus


def doute_ecrit(commentaire: str) -> bool:
    texte = unicodedata.normalize("NFD", commentaire.casefold())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return any(re.search(motif, texte) for motif in DOUTES)


def commentaires(extraits: pd.DataFrame) -> pd.Series:
    """Commentaire de chaque extrait (index : extrait_id). « idem » reprend celui de l'extrait
    précédent du même enregistrement ; sans précédent, il reste « idem »."""
    out, avant = {}, (None, "")
    for x in extraits.sort_values(["recording_id", "start_s"]).itertuples():
        texte = x.comment.strip() if isinstance(x.comment, str) else ""
        if texte.casefold() == "idem" and avant[0] == x.recording_id and avant[1]:
            texte = avant[1]
        if texte:
            avant = (x.recording_id, texte)
        out[x.extrait_id] = texte
    return pd.Series(out, dtype=object)


def choisir(
    extraits: pd.DataFrame, connus: pd.DataFrame, scores: pd.DataFrame, ecartes: set[str]
) -> pd.DataFrame:
    """Une ligne par extrait à réécouter : groupe, jeu, motif, priorité, raison.

    `extraits` : `extraire.extraits` (dernière version de chaque écoute) ; `scores` : sortie de
    suspects.py ; `ecartes` : extraits déjà tranchés. Un extrait du test n'entre jamais par un
    score : ValueError."""
    e = extraits.set_index("extrait_id")
    dits = commentaires(extraits)
    enregistrements_test = set(e.loc[e["file"] == "test_v1", "recording_id"])
    lignes = []

    def ajouter(k: str, groupe: int, jeu: str, motif: str, priorite: int, raison: str) -> None:
        debut, fin = float(e.at[k, "start_s"]), float(e.at[k, "end_s"])
        lignes.append({
            "extrait_id": k, "recording_id": e.at[k, "recording_id"], "debut_s": debut,
            "duree_s": fin - debut, "groupe": groupe, "jeu": jeu, "motif": motif,
            "priorite": priorite, "raison": raison, "rapport": "", "autre": "",
        })  # fmt: skip

    for x in connus.itertuples():
        jeu = "test" if x.recording_id in enregistrements_test else "entraînement"
        lignes.append({
            "extrait_id": x.extrait_id, "recording_id": x.recording_id, "debut_s": x.debut_s,
            "duree_s": x.duree_s, "groupe": 3 if x.motif.startswith("test") else 1, "jeu": jeu,
            "motif": x.motif, "priorite": int(x.priorite), "raison": x.raison,
            "rapport": x.rapport, "autre": x.autre,
        })  # fmt: skip
    vus = set(connus["extrait_id"]) | set(ecartes)
    for x in scores[scores["suspect"]].itertuples():
        if x.recording_id in enregistrements_test:
            raise ValueError(f"{x.extrait_id} : extrait du test choisi d'après un score")
        if x.extrait_id in vus:
            continue
        sens = (
            f"positif au score bas chez {x.n_encodeurs} encodeurs sur 3"
            if x.y == 1
            else f"négatif au score haut chez {x.n_encodeurs} encodeurs sur 3"
        )
        raison = (
            "Le modèle ne reconnaît pas A. blanci là où tu l'as tracée : note faible, autre "
            "espèce, ou simple erreur du modèle."
            if x.y == 1
            else "Le modèle entend A. blanci là où l'étiquette dit non : chant manqué, espèce "
            "voisine, ou simple erreur du modèle."
        )
        if doute_ecrit(dits[x.extrait_id]):
            raison += f" Le commentaire doute aussi : « {dits[x.extrait_id]} »."
        ajouter(x.extrait_id, 2, "entraînement", sens, 1 if x.n_encodeurs == 3 else 3, raison)
        vus.add(x.extrait_id)
    for x in extraits[extraits["file"].isin(["lot1", "lot2", "test_v1"])].itertuples():
        test = x.file == "test_v1"
        ouvert, dit = x.y_extrait < 0, dits[x.extrait_id]
        if x.extrait_id in vus or not (ouvert or doute_ecrit(dit)):
            continue
        if ouvert:
            motif = "« A. blanci ? » laissé ouvert"
            raison = "Laissé à « A. blanci ? » : ni positif ni négatif tant que tu ne tranches pas."
        else:
            motif = "doute écrit dans un commentaire"
            signe = "positive" if x.y_extrait == 1 else "négative"
            raison = f"Étiquette {signe}, mais le commentaire doute : « {dit} »."
        ajouter(
            x.extrait_id, 3 if test else 1, "test" if test else "entraînement",
            f"test : {motif}" if test else motif, 4 if test else 3, raison,
        )  # fmt: skip
    return pd.DataFrame(lignes)


def commentaires_non_retenus(
    extraits: pd.DataFrame, choix: pd.DataFrame, ecartes: set[str]
) -> pd.DataFrame:
    """Extraits commentés de l'entraînement et du test ni listés ni écartés : ce que la règle a
    laissé de côté, pour pouvoir la contredire. Même commentaire d'un enregistrement : une ligne."""
    e = extraits[extraits["file"].isin(["lot1", "lot2", "test_v1"])]
    e = e.assign(commentaire=e["extrait_id"].map(commentaires(extraits)))
    e = e[(e["commentaire"] != "") & ~e["extrait_id"].isin(set(choix["extrait_id"]) | ecartes)]
    e = e.assign(
        jeu=np.where(e["file"] == "test_v1", "test", "entraînement"),
        etiquette=e["y_extrait"].map({1: "A. blanci sûr", 0: "négatif", -1: "« A. blanci ? »"}),
        debut=e["start_s"].map(P.nombre),
    )
    par = ["jeu", "etiquette", "recording_id", "commentaire"]
    return e.groupby(par, as_index=False).agg(debuts_s=("debut", " ; ".join))


def en_morceaux(choix: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par morceau de 30 s au plus : une écoute de 120 s ne tient pas dans une image
    lisible. `extrait_id` reste celui de l'écoute, `fiche_id` nomme le morceau."""
    lignes = []
    for x in choix.to_dict("records"):
        n = max(1, round(x["duree_s"] / MORCEAU_S))
        for k in range(n):
            debut = x["debut_s"] + k * x["duree_s"] / n
            suite = f" Écoute de {x['duree_s']:.0f} s, morceau {k + 1} sur {n}." if n > 1 else ""
            lignes.append(
                x | {"debut_s": debut, "duree_s": x["duree_s"] / n, "raison": x["raison"] + suite,
                     "fiche_id": cle(x["recording_id"], debut)}
            )  # fmt: skip
    return pd.DataFrame(lignes)


def ranger(choix: pd.DataFrame) -> pd.DataFrame:
    """Par priorité ; dans une priorité, les extraits d'un même enregistrement se suivent."""
    choix = choix.reset_index(drop=True)
    rang = choix.reset_index().groupby(["priorite", "recording_id"])["index"].transform("min")
    choix = choix.assign(_rang=rang).sort_values(["priorite", "_rang", "debut_s"])
    return choix.drop(columns="_rang").reset_index(drop=True)


def poids(
    extraits: pd.DataFrame, choix: pd.DataFrame, base: set[str], ecartes: set[str]
) -> pd.DataFrame:
    """Positifs et points d'écoute positifs, avec et sans les doutes, à l'entraînement (lot1 et
    lot2) et au test. `base` : extraits que la règle du kit compte positifs dans la base telle
    quelle, retours de Benoît compris (ses tracés recopient les nôtres). Les bornes prennent toute
    la liste `choix` : aucun extrait listé ne peut leur échapper."""
    e = extraits.set_index("extrait_id")
    lignes = []

    def ligne(jeu: str, cas: str, positifs) -> None:
        p = e.loc[sorted(positifs)]
        mat = p[p["campagne"].str.startswith("Mataroni")]
        lignes.append({
            "jeu": jeu, "cas": cas, "extraits_positifs": len(p),
            "enregistrements_positifs": p["recording_id"].nunique(),
            "points_positifs": p["point"].nunique(),
            "dont_points_de_Mataroni": mat["point"].nunique(),
        })  # fmt: skip

    def ids(motif: str, jeu: str) -> set[str]:
        ici = choix["motif"].str.contains(motif, regex=False) & (choix["jeu"] == jeu)
        return set(choix.loc[ici, "extrait_id"]) & set(e.index)

    lots = e[e["file"].isin(["lot1", "lot2"])]
    pos = set(lots.index[lots["y_extrait"] == 1])
    nom = "entraînement"
    contestes, bas, liste = ids("contesté", nom), ids("score bas", nom), ids("", nom)
    confirmes = ids("confirmé par Benoît", nom)
    fermes = set(ecartes) & set(lots.index[lots["y_extrait"] < 0])
    ligne(nom, "aujourd'hui (règle du banc : retours douteux de Benoît mis à part)", pos)
    ligne(nom, "aujourd'hui, règle du kit appliquée à la base telle quelle", base & set(lots.index))
    ligne(nom, "sans les positifs contestés par le rapport", pos - contestes)
    ligne(nom, "sans les contestés ni les positifs au score bas", pos - contestes - bas)
    ligne(nom, "aujourd'hui, plus ceux que Benoît confirme", pos | confirmes)
    ligne(nom, "au plus bas : toute la liste levée contre A. blanci, sauf ceux que Benoît confirme",
          (pos - liste) | confirmes)  # fmt: skip
    ligne(nom, "au plus haut : toute la liste levée en faveur d'A. blanci", pos | liste)
    ligne(nom, "au plus haut, en ajoutant les « A. blanci ? » écartés, où Benoît répond contre",
          pos | liste | fermes)  # fmt: skip
    t = e[e["file"] == "test_v1"]
    pos_t, liste_t = set(t.index[t["y_extrait"] == 1]), ids("", "test")
    ligne("test", "aujourd'hui", pos_t)
    ligne("test", "sans le point contesté par le rapport", pos_t - ids("contesté", "test"))
    ligne("test", "au plus bas : toute la liste levée contre A. blanci", pos_t - liste_t)
    ligne("test", "au plus haut : toute la liste levée en faveur d'A. blanci", pos_t | liste_t)
    return pd.DataFrame(lignes)


def positifs_du_kit(con, extraits: pd.DataFrame) -> set[str]:
    """Extraits qui portent un intervalle sûr encore valable au sens de `current_intervals`, tous
    annotateurs confondus : ce que lit l'entraînement du kit."""
    from kit.inputs.dataset import current_intervals, load_spans

    v = current_intervals(*load_spans(con))
    v = v[v["label"].isin(C.SURS)]
    par = {r: g[["start_s", "end_s"]].to_numpy(float) for r, g in v.groupby("recording_id")}
    out = set()
    for x in extraits.itertuples():
        iv = par.get(x.recording_id)
        if (
            iv is not None
            and ((np.minimum(iv[:, 1], x.end_s) - np.maximum(iv[:, 0], x.start_s)) > 0.07).any()
        ):
            out.add(x.extrait_id)
    return out


def avis(con, choix: pd.DataFrame) -> tuple[dict, dict]:
    """({fiche : [avis, du plus ancien au plus récent]}, {fiche : tracés à montrer}).

    Une écoute plus longue que la fiche n'est résumée que par ses tracés dans la fiche.
    Tracés montrés : ceux de la dernière écoute de Léonard, sinon de la dernière."""
    X = _extraire()
    spans, intervalles = X.annotated_spans(con)
    spans = spans.sort_values("created_at")
    par_span = {i: g for i, g in intervalles.groupby("span_id")}
    textes, traces = {}, {}
    for x in choix.itertuples():
        ici = spans[(spans["recording_id"] == x.recording_id)]
        commun = np.minimum(ici["end_s"], x.debut_s + x.duree_s) - np.maximum(
            ici["start_s"], x.debut_s
        )
        ici = ici[commun > x.duree_s / 2]
        fin = x.debut_s + x.duree_s

        def dans_la_fiche(g, debut=x.debut_s, fin=fin):
            if g is None:
                return None
            return g[np.minimum(g["end_s"], fin) - np.maximum(g["start_s"], debut) > 0.07]

        textes[x.fiche_id] = [
            {
                "qui": s.annotator, "quand": pd.Timestamp(s.created_at).strftime("%d/%m/%Y"),
                "traces": P.resumer_traces(dans_la_fiche(par_span.get(s.span_id))),
                "commentaire": s.comment or "",
                "portee": f"{P.nombre(s.start_s, 0)} à {P.nombre(s.end_s, 0)} s"
                if s.end_s - s.start_s > x.duree_s + 1 else "",
            }
            for s in ici.itertuples()
        ]  # fmt: skip
        siens = ici[ici["annotator"] == X.ANNOTATEUR]
        choisi = (siens if len(siens) else ici)["span_id"]
        g = par_span.get(choisi.iloc[-1]) if len(choisi) else None
        traces[x.fiche_id] = (
            []
            if g is None
            else [(float(a), float(b), str(lab)) for a, b, lab in
                  zip(g["start_s"], g["end_s"], g["label"], strict=True)]
        )  # fmt: skip
    return textes, traces


def blancinet(con, choix: pd.DataFrame) -> dict[str, dict]:
    """Ce que BlanciNet et sa vérification par Benoît disent de chaque extrait. Les fichiers de
    Biophonia descendent au score 0,1 : une fenêtre absente est sous ce score."""
    out = {}
    for x in choix.itertuples():
        lieu = con.execute(
            "SELECT dataset, site FROM recordings WHERE recording_id = ?", (x.recording_id,)
        ).fetchone()
        w = con.execute(
            "SELECT offset_s, dur_s, score FROM windows JOIN scores USING (window_id) "
            "WHERE recording_id = ? AND model_id = 'blancinet' ORDER BY offset_s",
            (x.recording_id,),
        ).fetchall()
        dedans = [tuple(r) for r in w if x.debut_s - r[1] < r[0] < x.debut_s + x.duree_s]
        verifs = con.execute(
            "SELECT offset_s, label, species FROM labels JOIN windows USING (window_id) "
            "WHERE recording_id = ? AND annotator = 'Biophonia' ORDER BY offset_s",
            (x.recording_id,),
        ).fetchall()
        out[x.fiche_id] = {
            "couvert": lieu["dataset"] == "2026" and lieu["site"] in COUVERTS,
            "extrait": dedans, "n_enregistrement": len(w),
            "max_enregistrement": max((r[2] for r in w), default=None),
            "verifications": [tuple(r) for r in verifs],
        }  # fmt: skip
    return out


def reperes(con, extraits: pd.DataFrame, choix: pd.DataFrame, lire, plage) -> pd.DataFrame:
    """Les mesures des fiches, refaites sur les extraits d'A. blanci sûrs que rien ne met en doute
    (entraînement et file de référence, jamais le test) : ce qu'un vrai chant donne avec ce calcul.

    `lire(recording_id, debut, fin)` -> (onde, fréquence, origine), ou None sans audio."""
    surs = extraits[
        extraits["file"].isin(["lot1", "lot2", "reference"])
        & (extraits["y_extrait"] == 1)
        & ~extraits["recording_id"].isin(choix["recording_id"])
    ]
    surs = surs.assign(
        fiche_id=surs["extrait_id"],
        debut_s=surs["start_s"],
        duree_s=surs["end_s"] - surs["start_s"],
    )
    _, traces = avis(con, surs)
    lignes = []
    for x in surs.itertuples():
        lu = lire(x.recording_id, x.start_s, x.end_s)
        if lu is None:
            continue
        onde, sr, origine = lu
        tr = [t for t in traces[x.fiche_id] if t[2] in C.SURS]
        notes = [
            n for n in M.notes_de(tr, onde, sr, origine) if x.start_s - 0.02 <= n[0] <= x.end_s
        ]
        m = M.mesurer(notes, onde, sr, origine, plage)
        lignes.append({"extrait_id": x.extrait_id, "file": x.file, **m})
    return pd.DataFrame(lignes)


def resumer_reperes(d: pd.DataFrame, plage) -> dict:
    """Résumé de `reperes`. Intervalle : extraits d'au moins trois notes, séparés selon l'origine
    des notes, car un tracé note par note en oublie et un calcul en prend trop."""
    d = d[d["n_notes"] > 0]
    trois = d[d["n_intervalles"] >= 2]
    origine = [
        M.origine_des_notes(n, k)
        for n, k in zip(trois["n_notes"], trois["notes_tracees"], strict=True)
    ]
    intervalles = {
        nom: {
            "extraits": len(g),
            "medianes_dans_plage": int(g["intervalle_median_s"].between(*plage).sum()),
            "quartiles": np.percentile(g["intervalle_median_s"], (25, 50, 75)).tolist(),
        }
        for nom, g in trois.groupby(np.array(origine, dtype=object))
    }
    f = d["freq_mediane_hz"]
    return {
        "extraits": len(d), "intervalles": intervalles,
        "freq_etendue_hz": np.percentile(f, (5, 95)).tolist(),
        "freq_sous_la_bande": int((f < M.BANDE_BLANCI[0]).sum()),
        "freq_au_dessus": int((f > M.BANDE_BLANCI[1]).sum()),
        "freq_min_hz": float(f.min()),
        "rsb_quartiles_db": np.percentile(d["rsb_median_db"], (25, 50, 75)).tolist(),
    }  # fmt: skip


def ecrire_files(sortie: Path, choix: pd.DataFrame, infos: pd.DataFrame, cfg: dict) -> list[Path]:
    """Files du poste (références seulement) et configuration qui les ouvre. L'entraînement et le
    test sont séparés : on ne les écoute pas dans la même séance sans le savoir."""
    import yaml

    from kit.annotation.selection import write_queue
    from kit.core.config import read_yaml

    dossier = sortie / "file"
    reglages = {"paths": {**cfg["paths"], "queues": str(dossier)}}
    chemins = []
    for jeu, nom in (("entraînement", "reecoutes_entrainement"), ("test", "reecoutes_test")):
        c = choix[choix["jeu"] == jeu]
        i = infos.loc[c["recording_id"]]
        q = pd.DataFrame({
            "recording_id": c["recording_id"].to_numpy(), "path": i["path"].to_numpy(),
            "site": i["site"].to_numpy(), "mic_id": i["mic_id"].to_numpy(),
            "start_utc": i["start_utc"].to_numpy(), "offset_s": c["debut_s"].to_numpy(),
            "dur_s": c["duree_s"].to_numpy(), "score": np.nan,
            # neutre et le même partout : le poste affiche le motif avant l'écoute, et la priorité
            # disait déjà un peu d'où vient le doute (elle reste dans reecoutes.csv)
            "reason": MOTIF,
            "source": "plan", "channel": c["piste"].to_numpy(),
        })  # fmt: skip
        chemins.append(write_queue(reglages, q, nom, {
            "origine": "scripts/reecoutes/preparer.py",
            "contenu": f"extraits de {jeu} dont l'étiquette est mise en doute",
            "à savoir": f"ouvert avec poste.yaml, le poste masque {' et '.join(MASQUES)} et ne "
            "saute pas les extraits déjà écoutés ; les menus restent modifiables",
        }))  # fmt: skip
    local = C.ROOT / "detecteurs" / "Blanci" / "local.yaml"
    config = read_yaml(local) if local.is_file() else {}
    config.setdefault("paths", {})["queues"] = dossier.resolve().as_posix()
    # à l'ouverture : avis du collègue masqués, et aucun extrait sauté (presque tous ont déjà
    # été écoutés, le filtre les sauterait)
    config["poste"] = {"masquer": list(MASQUES), "sauter_deja_ecoutes": False}
    entete = (
        "# local.yaml de Blanci, avec les files de réécoute à la place des files habituelles et\n"
        "# l'état des menus du poste à l'ouverture (section poste).\n"
    )
    (dossier / "poste.yaml").write_text(
        entete + yaml.safe_dump(config, allow_unicode=True, sort_keys=False), encoding="utf-8"
    )
    return chemins


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sortie", type=Path, default=SORTIE)
    ap.add_argument("--reperes", action="store_true", help="calculer seulement reperes.csv")
    args = ap.parse_args()
    import soundfile as sf

    from kit.core.audio import pick_channel
    from kit.core.config import config_path, load_config
    from kit.core.locate import RecordingFinder
    from kit.embedding.channels import recording_tracks, track_value

    sortie = args.sortie
    cfg = load_config(detecteur="Blanci")
    con = C.connecter(config_path(cfg, "db"))
    X = _extraire()
    extraits = X.extraits(con)
    connus = lire_connus(sortie / "connus.csv")
    scores = pd.read_csv(sortie / "scores_hors_tour.csv")
    attendus = json.loads((sortie / "attendus.json").read_text(encoding="utf-8"))
    ecartes = lire_ecartes(sortie / "ecartes.csv")
    exclus = set(ecartes["extrait_id"])
    if inconnus := exclus - set(extraits["extrait_id"]):
        raise ValueError(f"ecartes.csv : extraits absents de la base : {sorted(inconnus)}")
    if seuls := sans_seconde_reponse(exclus, X.annotated_spans(con)[0], X.ANNOTATEUR):
        raise ValueError(f"ecartes.csv : aucun second humain n'a répondu : {sorted(seuls)}")
    choix = ranger(en_morceaux(choisir(extraits, connus, scores, exclus)))
    choix["numero"] = range(1, len(choix) + 1)
    textes, traces = avis(con, choix)
    marques = ",".join("?" * len(choix))
    infos = pd.read_sql_query(
        "SELECT recording_id, path, dataset, site, mic_id, start_utc, sample_rate, duration_s "
        f"FROM recordings WHERE recording_id IN ({marques})", con,
        params=list(choix["recording_id"]),
    ).set_index("recording_id")  # fmt: skip
    surs = set(extraits.loc[extraits["y_extrait"] == 1, "recording_id"])
    pistes = recording_tracks(con, cfg, set(choix["recording_id"]) | surs)
    choix["piste"] = choix["recording_id"].map(pistes).map(track_value)
    lieux = X.lieux(con).loc[choix["recording_id"].unique(), ["campagne", "point"]]
    bn = blancinet(con, choix)
    signal = cfg["signal"]
    trouver = RecordingFinder(config_path(cfg, "raw"), cfg["audio"].get("renamed"))
    par_score = scores.set_index("extrait_id")

    def lire(rec: str, debut: float, fin: float):
        """(onde de la piste écoutée, fréquence, début lu), 3 s de contexte de part et d'autre."""
        i = con.execute(
            "SELECT path, sample_rate, duration_s FROM recordings WHERE recording_id = ?", (rec,)
        ).fetchone()
        fichier = trouver(*i)
        if fichier is None:
            return None
        with sf.SoundFile(fichier) as s:
            sr, origine = s.samplerate, max(0.0, debut - CONTEXTE_S)
            s.seek(round(origine * sr))
            wav = s.read(
                round((min(fin + CONTEXTE_S, s.frames / sr) - origine) * sr),
                dtype="float64", always_2d=True,
            )  # fmt: skip
        piste = track_value(pistes[rec])
        return np.asarray(pick_channel(wav, piste), dtype=np.float64), sr, origine

    if args.reperes:
        d = reperes(con, extraits, choix, lire, signal["ioi_range_s"])
        d.to_csv(sortie / "reperes.csv", index=False, encoding="utf-8-sig")
        print(resumer_reperes(d, signal["ioi_range_s"]))
        return
    if not (sortie / "reperes.csv").is_file():
        raise SystemExit("reperes.csv absent : lancer d'abord ce script avec --reperes")
    connu = resumer_reperes(pd.read_csv(sortie / "reperes.csv"), signal["ioi_range_s"])
    print("repères :", connu, flush=True)

    for d in ("images", "sons"):
        (sortie / d).mkdir(parents=True, exist_ok=True)
        for vieux in (sortie / d).glob("*.webp" if d == "images" else "*.flac"):
            vieux.unlink()  # sorties d'un passage précédent de ce script
    fiches, lignes = [], []
    for x in choix.itertuples():
        i = infos.loc[x.recording_id]
        fin = min(x.debut_s + x.duree_s, float(i["duration_s"]))
        lu = lire(x.recording_id, x.debut_s, fin)
        if lu is None:
            raise FileNotFoundError(f"audio introuvable : {i['path']}")
        onde, sr, origine = lu
        tr = [t for t in traces[x.fiche_id] if t[1] > x.debut_s and t[0] < fin]
        det = [
            (a, a + d, "blancinet", score)
            for a, d, score in bn[x.fiche_id]["extrait"]
            if "sans verdict" in x.motif and score >= 0.9
        ]
        centre = max(det, key=lambda w: w[3])[0] + 1.5 if det else None
        det = [w[:3] for w in det]
        vues = []
        if x.groupe == 2 and not any(b - a <= M.NOTE_LONGUE_S for a, b, _ in tr):
            # rien de tracé note par note : montrer où les encodeurs entendent quelque chose
            for e in C.ENCODEURS:
                a = float(par_score.at[x.extrait_id, f"fenetre_{e}"])
                vues.append((a, a + (5.0 if e.startswith("perch") else 3.0), "modele"))
            centre = float(np.median([(a + b) / 2 for a, b, _ in vues]))
        notes = M.notes_de(tr or det, onde, sr, origine)
        notes = [n for n in notes if x.debut_s - 0.02 <= n[0] <= fin]
        m = M.mesurer(notes, onde, sr, origine, signal["ioi_range_s"])
        heure = pd.Timestamp(i["start_utc"]).tz_convert(None) - pd.Timedelta(hours=3)
        ligne = {
            "numero": x.numero, "priorite": x.priorite, "groupe": x.groupe, "jeu": x.jeu,
            "motif": x.motif, "raison": x.raison,
            "recording_id": x.recording_id, "site": i["site"],
            "point": lieux.at[x.recording_id, "point"], "enregistreur": i["mic_id"],
            "heure_locale": heure.strftime("%d/%m/%Y %H:%M"), "debut_s": x.debut_s, "fin_s": fin,
            "piste": x.piste,
            "etiquette_actuelle": P.etiquette_actuelle(textes[x.fiche_id]),
            **{k: round(v, 2) if isinstance(v, float) else v for k, v in m.items()},
            "avis": " || ".join(P.une_ligne(a) for a in textes[x.fiche_id]),
            "rapport": x.rapport, "autre": x.autre,
            "blancinet": P.phrase_blancinet(bn[x.fiche_id]), "path": i["path"],
        }  # fmt: skip
        if x.groupe != 3 and x.jeu != "test" and x.extrait_id in par_score.index:
            ligne |= {
                f"score_{n}": round(float(par_score.at[x.extrait_id, e]), 3)
                for e, n in C.NOMS.items()
            }
        lignes.append(ligne)
        numero = x.numero
        nom = f"{numero:02d}_{i['mic_id']}_{heure:%Y%m%d_%H%M}_{x.debut_s:.0f}s"
        titre = (
            f"n° {numero} · {i['site']} · {i['mic_id']} · {heure:%d/%m/%Y %H:%M} · "
            f"{P.nombre(x.debut_s)} à {P.nombre(fin)} s · micro {int(x.piste) + 1}"
        )
        image = M.dessiner(
            onde, sr, origine, x.debut_s, fin, (tr or det) + vues, notes, titre, centre
        )
        a, b = round((x.debut_s - origine) * sr), round((fin - origine) * sr)
        flac, gain = M.son(onde[a:b], sr)
        (sortie / "images" / f"{nom}.webp").write_bytes(image)
        (sortie / "sons" / f"{nom}.flac").write_bytes(flac)
        fiches.append(ligne | {
            "titre": titre, "gain_db": gain, "avis_liste": textes[x.fiche_id],
            "image64": base64.b64encode(image).decode(), "son64": base64.b64encode(flac).decode(),
            "voisines": sorted(
                set(choix.loc[choix["recording_id"] == x.recording_id, "numero"]) - {numero}
            ),
        })  # fmt: skip
        print(f"{numero:2d} {titre}", flush=True)

    tableau = pd.DataFrame(lignes)
    tableau.to_csv(sortie / "reecoutes.csv", index=False, encoding="utf-8-sig")
    lourd = poids(extraits, choix, positifs_du_kit(con, extraits), exclus)
    lourd.to_csv(sortie / "poids.csv", index=False, encoding="utf-8-sig")
    laisses = commentaires_non_retenus(extraits, choix, exclus)
    laisses.to_csv(sortie / "commentaires_non_retenus.csv", index=False, encoding="utf-8-sig")
    fichiers = ecrire_files(sortie, choix, infos, cfg)
    html = P.page(
        fiches, lourd, attendus, signal, reperes=connu, contexte=lire_contexte(sortie),
        ecartes=ecartes, laisses=laisses,
    )  # fmt: skip
    C.ecrire_atomique(sortie / "reecoutes.html", lambda t: t.write_text(html, encoding="utf-8"))
    print(lourd.to_string())
    print(choix.groupby(["priorite", "groupe", "jeu"]).size())
    print(*fichiers, f"page : {(sortie / 'reecoutes.html').stat().st_size / 1e6:.0f} Mo", sep="\n")


if __name__ == "__main__":
    main()
