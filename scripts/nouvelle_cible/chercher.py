"""Chercher un son nouveau dans un projet du kit, à partir de quelques exemples annotés.

    uv run python scripts/nouvelle_cible/chercher.py <projet> --nom tour1 --sans-jeu exemples
    uv run kit <projet> annotate
    uv run python scripts/nouvelle_cible/chercher.py <projet> bilan --nom tour1

`<projet>` : nom d'un dossier de `detecteurs/` ou chemin d'un dossier. Il faut des exemples
annotés (fenêtres où la cible est certaine, dernière version de chaque écoute) et un stock
d'embeddings des exemples et du corpus (`kit <projet> embed --encoder perch_v2`).

La file écrite réunit deux parts mélangées, que le poste d'annotation ouvre telles quelles :
- **recherche** : les enregistrements les mieux classés (`--methode`, jugées dans
  documentation/nouvelle-cible.md), un seul extrait par enregistrement, en variant les points
  d'écoute, les jours et les heures (`recherche.varier`) ;
- **hasard** : des enregistrements tirés au hasard dans tout le corpus, à chances égales. Eux
  seuls permettent d'estimer une fréquence ; `bilan` la calcule, avec son intervalle.

Un enregistrement déjà proposé par une autre file du projet n'est pas proposé une seconde fois,
même si cette file n'est pas encore écoutée. Tiré au hasard, il reste dans le tirage : sa réponse,
donnée dans l'autre file, comptera. N'effacer une file qu'avant d'en créer une autre : la suivante
compte sur ses réponses. `bilan` ne donne pas de fréquence tant qu'il en manque.

La base est ouverte en lecture seule ; seul le dossier de la file est écrit.
"""

from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
import recherche as R

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

PERCH = "perch"
METHODE = "moyenne"  # méthode par défaut (PROTOCOLE.md, décision 1)
HASARD = "hasard.csv"  # tout le tirage au hasard, déjà écoutés compris
RECHERCHE = "recherche.csv"  # rang et score des extraits cherchés, hors de la file
MOTIF = "nouvelle cible"  # le même pour les deux parts
SOURCES = {"recherche": "positive_mining", "hasard": "random"}


def choisir(projet: str) -> Path:
    """Fixe le détecteur du processus (les cibles se lisent à l'import du kit) ; son dossier."""
    from kit.core import detecteurs

    try:
        dossier = Path(detecteurs.detector_dir(projet)).resolve()
    except ValueError as erreur:
        raise SystemExit(f"Erreur : {erreur}") from erreur
    os.environ[detecteurs.ENV_VAR] = str(dossier)
    return dossier


def ouvrir(cfg: dict) -> sqlite3.Connection:
    from kit.core.config import config_path
    from kit.core.db import sqlite_uri

    base = config_path(cfg, "db")
    if not base.is_file():
        raise SystemExit(f"Erreur : pas de base {base} : faire d'abord l'inventaire (clic 1)")
    con = sqlite3.connect(sqlite_uri(base, mode="ro"), uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def trouver_stock(cfg: dict, encodeur: str):
    """Le stock d'embeddings dont l'identifiant est `encodeur` ou commence par lui."""
    from kit.core.config import config_path
    from kit.embedding.store import EmbeddingStore

    racine = config_path(cfg, "embeddings")
    stocks = sorted(d.name for d in racine.glob("*") if d.is_dir() and any(d.glob("*/*/*.parquet")))
    retenus = [s for s in stocks if s == encodeur] or [
        s for s in stocks if s.split("@")[0].split("-")[0] == encodeur
    ]
    if len(retenus) != 1:
        connus = ", ".join(stocks) or "aucun"
        quoi = "plusieurs stocks possibles" if retenus else "pas de stock d'embeddings"
        raise SystemExit(
            f"Erreur : {quoi} pour « {encodeur} » (stocks du projet : {connus}). "
            "Encoder d'abord : uv run kit <projet> embed --encoder perch_v2"
        )
    return EmbeddingStore(racine, retenus[0])


def exemples_annotes(con, cfg: dict, stock, cible: str) -> tuple[np.ndarray, np.ndarray, int]:
    """(vecteurs normés des fenêtres positives, ceux des fenêtres écoutées sans la cible, nombre
    d'enregistrements positifs), d'après les annotations encore valables."""
    from kit.core.db import encoder_params
    from kit.inputs.dataset import embedded_training_set, gap_radius_of, select_target
    from kit.inputs.frozen import frozen_recordings

    try:
        data, X = embedded_training_set(
            con, stock, encoder_params(con, stock.encoder_id)["window_s"],
            exclude_recordings=frozen_recordings(cfg), gap_radius_s=gap_radius_of(cfg),
        )  # fmt: skip
    except ValueError as erreur:
        raise SystemExit(f"Erreur : {erreur}. Annoter les exemples, puis les encoder") from erreur
    ouvertes = ~data["gated"].to_numpy()
    data, X = select_target(data[ouvertes].reset_index(drop=True), cible, X[ouvertes])
    y = data["y"].to_numpy()
    if not (y == 1).any():
        raise SystemExit(
            f"Erreur : aucun exemple de « {cible} » annoté et encodé. Déposer les exemples et leur "
            "table (annotations_recues/), refaire l'inventaire, puis encoder"
        )
    return R.normer(X[y == 1]), R.normer(X[y == 0]), data.loc[y == 1, "recording_id"].nunique()


def corpus(con, cfg: dict, stock, sans_jeux: list[str]) -> pd.DataFrame:
    """Enregistrements encodés où l'on cherche (index : recording_id) : ni écartés par un
    drapeau, ni gelés, ni d'un point d'écoute réservé au test, ni d'un jeu de `sans_jeux`.
    Colonnes : path, site, mic_id, start_utc, point, jour, heure (locaux)."""
    from kit.core.heures import local_datetimes, utc_offsets
    from kit.embedding.embed import select_recordings
    from kit.inputs.dataset import recordings_table
    from kit.inputs.frozen import frozen_recordings
    from kit.inputs.qc import excluding_flags

    r = recordings_table(con)
    if inconnus := set(sans_jeux) - set(r["dataset"]):
        raise SystemExit(
            f"Erreur : jeu inconnu : {', '.join(sorted(inconnus))} "
            f"(jeux du projet : {', '.join(sorted(set(r['dataset'].dropna())))})"
        )
    gardes = set(select_recordings(con, exclude_flags=excluding_flags(cfg))["recording_id"])
    gardes &= set(stock.load_meta()[1]["recording_id"])
    gardes -= frozen_recordings(cfg)
    r = r[r["recording_id"].isin(gardes) & ~r["dataset"].isin(sans_jeux)]
    local = local_datetimes(r["start_utc"], utc_offsets(cfg, r["dataset"]))
    r = r.assign(jour=local.dt.strftime("%Y-%m-%d"), heure=local.dt.hour)
    return r.set_index("recording_id")


def _morceaux(stock, gardes: set[str]):
    """(enregistrements, débuts, vecteurs normés, identifiants) des fenêtres ouvertes des
    enregistrements `gardes`, une partition à la fois : un grand stock ne tient pas en mémoire."""
    from kit.embedding.store import gated_mask

    for chemin in stock.fragments():
        meta, emb = stock.read(chemin)
        bon = meta["recording_id"].isin(gardes).to_numpy() & ~gated_mask(meta)
        if bon.any():
            m = meta[bon]
            yield (m["recording_id"].to_numpy(), m["offset_s"].to_numpy(float),
                   R.normer(emb[bon]), m["window_id"].to_numpy())  # fmt: skip


def moitie_de(enregistrements: np.ndarray, graine: int) -> np.ndarray:
    """0 ou 1, la même moitié pour toutes les fenêtres d'un enregistrement."""
    return np.array([zlib.crc32(f"{graine}|{r}".encode()) & 1 for r in enregistrements])


def fond_et_tirage(
    stock, gardes: set[str], negatifs_exclus: set[str], graine: int
) -> tuple[np.ndarray, list[np.ndarray]]:
    """(moyenne des vecteurs du corpus, 500 fenêtres au hasard de chaque moitié). Les fenêtres des
    enregistrements où la cible a été entendue ne servent pas de fond."""
    rng = np.random.default_rng(graine)
    somme, n = 0.0, 0
    cles: list[np.ndarray] = [np.empty(0), np.empty(0)]
    fonds: list[np.ndarray | None] = [None, None]
    for rec, _, X, _ in _morceaux(stock, gardes):
        somme, n = somme + X.sum(axis=0, dtype=np.float64), n + len(X)
        cle = rng.random(len(X))
        moitie = moitie_de(rec, graine)
        libre = ~pd.Series(rec).isin(negatifs_exclus).to_numpy()
        for m in (0, 1):
            ici = (moitie == m) & libre
            toutes = np.r_[cles[m], cle[ici]]
            V = X[ici] if fonds[m] is None else np.vstack([fonds[m], X[ici]])
            garde = np.argsort(toutes)[: R.N_FONDS]
            cles[m], fonds[m] = toutes[garde], V[garde]
    if not n:
        raise SystemExit("Erreur : aucun enregistrement du corpus dans ce stock")
    vide = np.zeros((0, len(somme)), np.float32)
    return (somme / n).astype(np.float32), [vide if f is None else f for f in fonds]


def _meilleures(rec: np.ndarray, debut: np.ndarray, S: np.ndarray) -> pd.DataFrame:
    """La meilleure fenêtre de chaque enregistrement ; `s0`, `s1`… : plus haut score par colonne."""
    S = S[:, None] if S.ndim == 1 else S
    t = pd.DataFrame(S).add_prefix("s").assign(recording_id=rec, offset_s=debut, score=S.max(1))
    haut = t.groupby("recording_id")[[c for c in t if c.startswith("s") and c != "score"]].max()
    tete = t.sort_values(["score", "offset_s"], ascending=[False, True], kind="stable")
    tete = tete.drop_duplicates("recording_id").set_index("recording_id")[["offset_s", "score"]]
    return tete.join(haut)


def classer(
    stock, gardes: set[str], methode: str, positifs: np.ndarray, negatifs: np.ndarray,
    entendus: set[str], graine: int,
) -> pd.DataFrame:  # fmt: skip
    """Enregistrements du mieux au moins bien classé (index : recording_id ; offset_s, score)."""
    centre, nom = methode.endswith("_c"), methode.removesuffix("_c")
    fond, modeles = None, []
    if centre or nom == "logistique":
        fond, tirages = fond_et_tirage(stock, gardes, entendus, graine)
        if nom == "logistique":
            fond = None
            for m in (0, 1):  # la moitié m est notée avec les fonds de l'autre
                autre = tirages[1 - m] if len(tirages[1 - m]) else tirages[m]
                modeles.append(R.apprendre(positifs, np.vstack([autre, negatifs])))
    parts = []
    for rec, debut, X, _ in _morceaux(stock, gardes):
        if modeles:
            m = moitie_de(rec, graine)
            deux = np.column_stack([X @ d + c for d, c in modeles])
            S = deux[np.arange(len(m)), m]
        else:
            S = R.scores_ressemblance(X, positifs, nom, fond)
        parts.append(_meilleures(rec, debut, S))
    return ranger(pd.concat(parts), nom)


def ranger(t: pd.DataFrame, nom: str) -> pd.DataFrame:
    """Un enregistrement par ligne, du mieux au moins bien classé."""
    if t.index.has_duplicates:  # un enregistrement à cheval sur deux morceaux du stock
        haut = t.drop(columns="offset_s").groupby(level=0).max()
        t = t.sort_values("score", ascending=False, kind="stable")
        t = haut.assign(offset_s=t[~t.index.duplicated()]["offset_s"])
    t = t.sort_index()
    if nom == "tour":
        colonnes = [c for c in t if c.startswith("s") and c != "score"]
        t = t.iloc[R.rangs_a_tour_de_role(t[colonnes].to_numpy())]
    else:
        t = t.sort_values("score", ascending=False, kind="stable")
    return t[["offset_s", "score"]]


def classer_perch(cfg: dict, stock, gardes: set[str], cible: str) -> pd.DataFrame:
    """Classement par la sortie de Perch pour la classe que nomme `cibles.yaml`, sans exemple."""
    from kit.core.config import config_path
    from kit.inputs.labels import foundation_classes

    classes = foundation_classes("perch_v2", cible)
    if not classes:
        raise SystemExit(
            f"Erreur : cibles.yaml ne nomme aucune classe de Perch pour « {cible} » (bloc "
            "modeles_fondation) : chercher par l'exemple"
        )
    lots = sorted((config_path(cfg, "logits") / stock.encoder_id).glob("lot_*.parquet"))
    if not lots:
        raise SystemExit(
            "Erreur : sorties de Perch pas encore calculées : uv run python scripts/lancer.py "
            "<projet> perch_v2 logit"
        )
    colonnes = ["recording_id", "offset_s", classes["classe"]]
    lg = pd.concat([pd.read_parquet(f, columns=colonnes) for f in lots], ignore_index=True)
    lg = lg[lg["recording_id"].isin(gardes)]
    if absents := len(gardes) - lg["recording_id"].nunique():
        print(f"{absents} enregistrements sans sortie de Perch : pas classés")
    return ranger(
        _meilleures(lg["recording_id"].to_numpy(), lg["offset_s"].to_numpy(float),
                    lg[classes["classe"]].to_numpy(np.float32)),
        PERCH,
    )  # fmt: skip


def deja_proposes(dossier: Path, fichier: str = "candidats.csv") -> set[str]:
    """Enregistrements de toutes les files d'écoute de `dossier`, écoutées ou non ; avec
    `fichier=HASARD`, ceux de leurs tirages au hasard seulement."""
    out: set[str] = set()
    for chemin in sorted(dossier.glob(f"*/{fichier}")):
        file = pd.read_csv(chemin, dtype=str)
        if "recording_id" in file:
            out |= set(file["recording_id"].dropna())
    return out


def composer(
    classement: pd.DataFrame, corpus_: pd.DataFrame, ecoutes: set[str], n: int, n_hasard: int,
    debuts: dict[str, np.ndarray], fenetre_s: float, graine: int, quota: int | None = None,
    proposes: set[str] = frozenset(),
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:  # fmt: skip
    """(file mélangée, extraits cherchés avec leur score, tirage au hasard entier).

    Un enregistrement tiré au hasard compte comme tel, même s'il est bien classé. Déjà écouté, ou
    déjà dans une autre file (`proposes`), il reste dans le tirage sans revenir dans la file : l'en
    retirer ferait baisser la fréquence estimée."""
    rng = np.random.default_rng(graine)
    tires = rng.choice(np.sort(corpus_.index), min(n_hasard, len(corpus_)), replace=False)
    hasard = corpus_.loc[tires].reset_index()
    hasard["offset_s"] = [float(rng.choice(debuts[r])) for r in hasard["recording_id"]]
    hasard["deja_ecoute"] = hasard["recording_id"].isin(ecoutes)
    hasard["autre_file"] = hasard["recording_id"].isin(proposes) & ~hasard["deja_ecoute"]

    c = classement[~classement.index.isin(ecoutes | proposes | set(tires))]
    c = c.join(corpus_).reset_index(names="recording_id")
    trouves = R.varier(c, n, quota) if n else c.head(0).assign(passage=0)
    colonnes = ["recording_id", "path", "site", "mic_id", "start_utc", "offset_s", "point"]
    parts = {
        "recherche": trouves,
        "hasard": hasard[~(hasard["deja_ecoute"] | hasard["autre_file"])],
    }
    file = pd.concat([t[colonnes].assign(source=SOURCES[p]) for p, t in parts.items()])
    # Même motif, aucun score, ordre mélangé : la personne qui écoute ne sait pas d'où vient un
    # extrait, et sa réponse n'en dépend pas
    file = file.assign(dur_s=fenetre_s, score="", reason=MOTIF)
    return file.sample(frac=1.0, random_state=graine).reset_index(drop=True), trouves, hasard


def ecouter_et_entendre(con, cible: str) -> tuple[set[str], set[str], set[str]]:
    """(enregistrements écoutés, où la cible est certaine, où elle est douteuse seulement)."""
    from kit.inputs.dataset import current_intervals, current_labels, load_spans

    spans, intervalles = load_spans(con)
    valables = current_intervals(spans, intervalles)
    fenetres = current_labels(con)
    dits = pd.concat([valables[["recording_id", "label"]], fenetres[["recording_id", "label"]]])
    surs = set(dits.loc[dits["label"].isin([cible, f"{cible}_solo", f"{cible}_chorus"]),
                        "recording_id"])  # fmt: skip
    doutes = set(dits.loc[dits["label"] == f"{cible}_uncertain", "recording_id"])
    return set(spans["recording_id"]) | set(fenetres["recording_id"]), surs, doutes - surs


def chercher(a: argparse.Namespace, cfg: dict, cible: str) -> Path:
    from kit.annotation.selection import queue_dir, write_queue
    from kit.annotation.workbench import CANDIDATE_COLUMNS
    from kit.core.db import encoder_params

    dossier = queue_dir(cfg) / a.nom
    if dossier.exists():
        raise SystemExit(f"Erreur : la file « {a.nom} » existe déjà ({dossier}) : autre --nom")
    con = ouvrir(cfg)
    stock = trouver_stock(cfg, a.encodeur)
    lieux = corpus(con, cfg, stock, a.sans_jeu)
    if lieux.empty:
        raise SystemExit("Erreur : aucun enregistrement encodé où chercher (--sans-jeu ?)")
    ecoutes, entendus, _ = ecouter_et_entendre(con, cible)
    gardes = set(lieux.index)
    proposes = deja_proposes(queue_dir(cfg)) & gardes
    print(f"Corpus : {len(lieux)} enregistrements, {lieux['point'].nunique()} points d'écoute, "
          f"dont {len(gardes & ecoutes)} enregistrements déjà écoutés")  # fmt: skip
    if attente := len(proposes - ecoutes):
        print(f"{attente} enregistrements attendent déjà dans une autre file : pas reproposés")
    if a.methode == PERCH:
        classement, n_ex = classer_perch(cfg, stock, gardes, cible), 0
        print("Classement par la sortie de Perch, sans exemple")
    else:
        positifs, negatifs, n_ex = exemples_annotes(con, cfg, stock, cible)
        print(f"Exemples : {n_ex} enregistrements où « {cible} » est certain, "
              f"{len(positifs)} fenêtres")  # fmt: skip
        classement = classer(stock, gardes, a.methode, positifs, negatifs, entendus, a.graine)
    meta = stock.load_meta()[1]
    meta = meta[meta["recording_id"].isin(gardes)]
    debuts = {r: g.to_numpy(float) for r, g in meta.groupby("recording_id")["offset_s"]}
    fenetre = float(encoder_params(con, stock.encoder_id)["window_s"])
    con.close()
    file, trouves, hasard = composer(
        classement, lieux, ecoutes, a.n, a.hasard, debuts, fenetre, a.graine, a.quota_point,
        proposes,
    )  # fmt: skip
    if len(trouves) < a.n:
        print(f"Corpus épuisé : {len(trouves)} extraits trouvés au lieu de {a.n}")
    if large := int((trouves["passage"] > 1).sum()):
        print(f"{large} extraits pris malgré un point, un jour ou une heure déjà représentés")
    if deja := int(hasard["deja_ecoute"].sum()):
        print(f"{deja} enregistrements du tirage au hasard déjà écoutés : leur réponse comptera")
    if ailleurs := int(hasard["autre_file"].sum()):
        print(f"{ailleurs} enregistrements du tirage au hasard sont dans une autre file : leur "
              "réponse, donnée là-bas, comptera ici aussi")  # fmt: skip
    if communs := len(set(hasard["recording_id"]) & deja_proposes(queue_dir(cfg), HASARD)):
        print(f"Attention : {communs} enregistrements sur {len(hasard)} étaient déjà dans le "
              "tirage au hasard d'une autre file : ce n'est pas une seconde estimation "
              "indépendante (--hasard 0, ou une autre --graine)")  # fmt: skip
    chemin = write_queue(cfg, file[CANDIDATE_COLUMNS], a.nom, {
        "cible": cible, "exemples": n_ex, "méthode": a.methode, "stock": stock.encoder_id,
        "recherche": len(trouves), "au hasard": len(hasard), "graine": a.graine,
        "jeux écartés": ", ".join(a.sans_jeu),
    })  # fmt: skip
    hasard[
        [
            "recording_id",
            "path",
            "site",
            "mic_id",
            "start_utc",
            "offset_s",
            "deja_ecoute",
            "autre_file",
        ]
    ].to_csv(chemin.parent / HASARD, index=False)
    trouves = trouves.assign(rang=np.arange(1, len(trouves) + 1))
    trouves[["rang", "recording_id", "path", "offset_s", "score", "passage"]].to_csv(
        chemin.parent / RECHERCHE, index=False
    )
    print(f"File écrite : {chemin}\n{len(trouves)} extraits cherchés sur "
          f"{trouves['point'].nunique()} points d'écoute, {len(file) - len(trouves)} au hasard. "
          f"Écouter : uv run kit {a.projet} annotate")  # fmt: skip
    return chemin


def phrase_frequence(positifs: int, n: int) -> str:
    if not n:
        return "rien à estimer : aucun enregistrement du tirage au hasard n'a été écouté"
    bas, haut = R.intervalle_exact(positifs, n)
    pc = f"{100 * bas:.1f} à {100 * haut:.1f} %".replace(".", ",")
    if not positifs:
        pc = f"moins de {100 * haut:.1f} %".replace(".", ",")
        return (f"0 sur {n} : la cible est dans {pc} des enregistrements (borne exacte à 95 %). "
                "Ce n'est pas la preuve d'une absence")  # fmt: skip
    return f"{positifs} sur {n}, soit {100 * positifs / n:.0f} % (intervalle exact à 95 % : {pc})"


def bilan(a: argparse.Namespace, cfg: dict, cible: str) -> dict:
    """Ce que l'écoute d'une file a donné : sons trouvés, et fréquence estimée sur le hasard."""
    from kit.annotation.selection import queue_dir

    dossier = queue_dir(cfg) / a.nom
    if not (dossier / HASARD).is_file():
        raise SystemExit(f"Erreur : pas de file « {a.nom} » écrite par ce programme ({dossier})")
    con = ouvrir(cfg)
    ecoutes, surs, doutes = ecouter_et_entendre(con, cible)
    con.close()
    file = pd.read_csv(dossier / "candidats.csv", dtype={"recording_id": str})
    parts = {
        "recherche": set(file.loc[file["source"] == SOURCES["recherche"], "recording_id"]),
        "hasard": set(pd.read_csv(dossier / HASARD, dtype={"recording_id": str})["recording_id"]),
    }
    out = {}
    for nom, r in parts.items():
        out[nom] = {"proposes": len(r), "ecoutes": len(r & ecoutes), "positifs": len(r & surs),
                    "doutes": len(r & doutes)}  # fmt: skip
    c, h = out["recherche"], out["hasard"]
    # Tirés au hasard, pas écoutés, et absents de cette file : une autre les proposait
    ailleurs = parts["hasard"] - ecoutes - set(file["recording_id"])
    perdus = ailleurs - deja_proposes(queue_dir(cfg))
    print(
        f"Recherche : {c['positifs']} enregistrements avec « {cible} » sur {c['ecoutes']} "
        f"écoutés ({c['proposes']} proposés, {c['doutes']} douteux). Ce n'est pas une "
        "fréquence : ils ont été choisis"
    )
    if ailleurs:
        # Souvent les mieux classés de l'autre file : sans eux, la fréquence serait trop basse
        print(
            f"Hasard : {h['ecoutes']} écoutés sur {h['proposes']}. Pas encore de fréquence : "
            f"{len(ailleurs)} enregistrements du tirage ne sont pas dans cette file et n'ont pas "
            "encore de réponse. Ce sont peut-être ceux qui portent le plus souvent la cible"
        )
        if reste := len(ailleurs - perdus):
            print(f"{reste} attendent dans une autre file : l'écouter jusqu'au bout")
        if perdus:
            print(
                f"{len(perdus)} ne sont plus dans aucune file (une file a été effacée) : pour les "
                f"écouter, refaire une file avec les réglages de « {a.nom} » (LISEZMOI.md : même "
                f"--graine, même --sans-jeu), --n 0 --hasard {h['proposes']} et un autre --nom"
            )
        return out
    if h["ecoutes"] < h["proposes"]:
        print(
            f"Hasard : {h['ecoutes']} écoutés sur {h['proposes']}. Attendre la fin : ceux qui "
            "restent peuvent différer"
        )
    print(f"Hasard : {phrase_frequence(h['positifs'], h['ecoutes'])}")
    if h["doutes"]:
        print(
            f"{h['doutes']} enregistrements douteux, comptés sans la cible. S'ils l'avaient "
            f"tous : {phrase_frequence(h['positifs'] + h['doutes'], h['ecoutes'])}"
        )
    return out


def main(argv: list[str] | None = None) -> None:
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("projet", help="nom d'un dossier de detecteurs/, ou chemin")
    p.add_argument("action", nargs="?", choices=("chercher", "bilan"), default="chercher")
    p.add_argument("--nom", required=True, help="nom de la file d'écoute")
    p.add_argument("--cible", help="code de la cible (inutile s'il n'y en a qu'une)")
    p.add_argument("--encodeur", default="perch_v2", help="stock d'embeddings (défaut : perch_v2)")
    p.add_argument("--methode", choices=(*R.METHODES, PERCH), default=METHODE)
    p.add_argument("--n", type=int, default=50, help="extraits cherchés (défaut : 50)")
    p.add_argument("--hasard", type=int, default=30, help="extraits au hasard (défaut : 30)")
    p.add_argument(
        "--sans-jeu", action="append", default=[], metavar="JEU",
        help="jeu où ne pas chercher, celui des exemples par exemple (répétable)",
    )  # fmt: skip
    p.add_argument(
        "--quota-point",
        type=int,
        help="extraits cherchés au plus par point d'écoute (défaut : 3 sur 10)",
    )
    p.add_argument("--graine", type=int, default=0, help="change les tirages au hasard")
    p.add_argument("--config", type=Path, help="remplace le local.yaml du projet")
    a = p.parse_args(argv)
    if min(a.n, a.hasard) < 0 or a.n + a.hasard == 0:
        p.error("--n et --hasard : des nombres positifs")
    if Path(a.nom).name != a.nom or a.nom in (".", ".."):
        p.error("--nom : un nom simple, sans dossier")
    dossier = choisir(a.projet)
    from kit.core.config import load_config
    from kit.inputs.labels import resolve_target

    cfg = load_config(a.config, dossier)
    try:
        cible = resolve_target(a.cible)
    except ValueError as erreur:
        raise SystemExit(f"Erreur : {erreur}") from erreur
    (bilan if a.action == "bilan" else chercher)(a, cfg, cible)


if __name__ == "__main__":
    main()
