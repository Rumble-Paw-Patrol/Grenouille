"""Ce que partagent les scripts de l'étude « jeux d'entraînement et de test v2 ».

Tout est en lecture seule : la base (`mode=ro`), les files d'écoute, la partition des points et
les stocks d'embeddings. Les sorties vont dans `rapports/autonomie-noel/jeux/` (non versionné) et
dans `scripts/jeux_v2/resultats/` (petits tableaux versionnés, sources du document
`documentation/jeux-entrainement-test-v2.md`).

Mots employés dans ces scripts :

- **point d'écoute** (`point`) : celui de la partition du plan. En 2026, le couple site/micro ; en
  2023, la station (Kaw/D garde ses deux micros successifs). C'est l'unité qui est tout entière
  dans l'entraînement ou tout entière dans le test ;
- **positif** (extrait de 30 s ou enregistrement) : un intervalle encore valable d'A. blanci sûr
  (`blanci`, `blanci_chorus`) le touche. Une réécoute ne retire que ce qu'elle couvre ;
- **douteux** : pas d'A. blanci sûr, mais un « A. blanci ? ». Au test, ni positif ni négatif ;
- **niveau** : 1 = nouveau point d'un site de 2026 connu, 2 = RNRT, 3 = une station sur deux de
  2023, `entrainement`, ou `hors plan` (Gabaret et Pai, arrivés après le tirage de la partition).
"""

from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # lu à l'import de kit

HERE = Path(__file__).resolve().parent
RESULTATS = HERE / "resultats"
SORTIES = ROOT / "rapports" / "autonomie-noel" / "jeux"
ANNOTATIONS = ROOT / "detecteurs" / "Blanci" / "annotations"
FIGURES = ROOT / "documentation" / "jeux-v2" / "figures"
POSITIFS = ("blanci", "blanci_chorus")
NIVEAUX_TEST = ("niveau1", "niveau2", "niveau3")
TRAIN = "entrainement"
CAMPAGNE_MIN = 100  # enregistrements
FILES_TRAIN = ("lot1", "lot2")
DEBUTS = (0.0, 30.0, 60.0, 90.0)  # les quatre extraits d'un enregistrement de 2 minutes
EXTRAIT_S = 30.0
NOMS_NIVEAUX = {
    "niveau1": "Niveau 1 : nouveaux points de 2026",
    "niveau2": "Niveau 2 : RNRT",
    "niveau3": "Niveau 3 : stations de 2023",
    TRAIN: "Entraînement",
    "hors plan": "Hors plan : Gabaret, Pai",
}


def structure():
    """Module `commun` de l'étude de structure acoustique (campagnes, tranches, encodeurs), chargé
    par son chemin : deux modules de même nom ne peuvent pas s'importer l'un et l'autre."""
    if "structure_commun" not in sys.modules:
        path = ROOT / "scripts" / "structure_acoustique" / "commun.py"
        spec = importlib.util.spec_from_file_location("structure_commun", path)
        module = importlib.util.module_from_spec(spec)
        sys.modules["structure_commun"] = module
        spec.loader.exec_module(module)
    return sys.modules["structure_commun"]


def banc_extraire():
    """`scripts/banc_blanci/extraire.py`, qui porte la règle de vérité du banc. Chargé par son
    chemin : l'étude de structure acoustique a un autre module `extraire`."""
    if "banc_extraire" not in sys.modules:
        dossier = ROOT / "scripts" / "banc_blanci"
        if str(dossier) not in sys.path:
            sys.path.append(str(dossier))  # `extraire.py` importe `banc_commun`
        spec = importlib.util.spec_from_file_location("banc_extraire", dossier / "extraire.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        sys.modules["banc_extraire"] = module
    return sys.modules["banc_extraire"]


def ouvrir():
    """(configuration de Blanci, connexion en lecture seule à sa base)."""
    from kit.core.config import config_path, load_config

    cfg = load_config(detecteur="Blanci")
    return cfg, structure().connect(config_path(cfg, "db"))


def lire_partition(path: Path | None = None) -> pd.DataFrame:
    path = path or ANNOTATIONS / "plan" / "partition_v1.csv"
    return pd.read_csv(path, dtype={"dataset": str})


def placer(rec: pd.DataFrame, partition: pd.DataFrame) -> pd.DataFrame:
    """Ajoute `point` et `niveau` de la partition à des enregistrements (`dataset`, `site`,
    `mic_id`). Un couple absent de la partition est `hors plan`, son point est site/micro."""
    place = {
        (str(p.dataset), p.site, mic): (p.point, p.niveau)
        for p in partition.itertuples()
        for mic in str(p.micros).split()
    }
    keys = list(zip(rec["dataset"].astype(str), rec["site"], rec["mic_id"], strict=True))
    out = rec.copy()
    out["point"] = [place.get(k, (f"{k[1]}/{k[2]}", ""))[0] for k in keys]
    out["niveau"] = [place.get(k, ("", "hors plan"))[1] for k in keys]
    return out


def enregistrements(con, cfg) -> pd.DataFrame:
    """Les enregistrements de 2023 et 2026 gardés par le contrôle qualité, avec leur campagne,
    leur point, leur niveau, leur jour, leur mois et leur tranche horaire (heure de Guyane).

    `tranche` : les cinq tranches du plan (aube, pic_matin, journee, pic_soir, soir), vide hors de
    ces tranches (nuit). Une campagne de moins de `CAMPAGNE_MIN` enregistrements n'est pas gardée.
    """
    from kit.inputs.dataset import recordings_table
    from kit.inputs.qc import excluding_flags, is_excluded

    S = structure()
    rec = recordings_table(con).drop(columns="point")
    rec["dataset"] = rec["dataset"].astype(str)
    keys = excluding_flags(cfg)
    ecarte = rec["qc_flags"].map(lambda q: is_excluded(q, keys))
    rec = rec[rec["dataset"].isin(S.JEUX) & ~ecarte].drop(columns="qc_flags")
    rec = S.add_campaigns(S.add_time(rec)).drop(columns=["point", "tranche", "local"])
    # Un bloc de quelques fichiers (horloge fausse) n'est pas une campagne : règle de `tirage.py`.
    rec = rec[rec.groupby("campagne")["recording_id"].transform("size") >= CAMPAGNE_MIN]
    rec = placer(rec, lire_partition())
    rec["tranche"] = None
    for nom, (debut, fin) in cfg["plan"]["tranches"].items():
        rec.loc[(rec["heure"] >= debut) & (rec["heure"] < fin), "tranche"] = nom
    return rec.sort_values("recording_id").reset_index(drop=True)


def ecoutes(con) -> pd.DataFrame:
    """Un extrait écouté par ligne, dernière version seulement : `span_id`, `recording_id`,
    `start_s`, `end_s`, `annotator`, `source`, `pos` (A. blanci sûr, intervalle valable). Pour la
    liste des écoutes et l'entraînement ; pas pour juger le test, car une réécoute partielle y
    ferait oublier le reste de l'écoute d'avant : `verite_extraits`."""
    from kit.inputs.dataset import add_versions, annotated_spans

    ext, iv = annotated_spans(con)
    ext = add_versions(ext)
    bons = set(iv.loc[iv["valable"] & iv["label"].isin(POSITIFS), "span_id"])
    ext = ext[ext["remplace_par"].isna()].copy()
    ext["pos"] = ext["span_id"].isin(bons)
    cols = ["span_id", "recording_id", "start_s", "end_s", "annotator", "source", "pos"]
    return ext[cols].reset_index(drop=True)


def annotations(con) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(extraits écoutés, versions remplacées comprises ; intervalles encore valables, avec leur
    `recording_id` et leur `annotator`) : ce que lit `verite_extraits`."""
    from kit.inputs.dataset import annotated_spans

    ext, iv = annotated_spans(con)
    iv = iv[iv["valable"]]
    par_span = ext.set_index("span_id")
    for c in ("recording_id", "annotator"):
        iv = iv.assign(**{c: iv["span_id"].map(par_span[c])})
    return ext, iv.reset_index(drop=True)


def verite_extraits(extraits: pd.DataFrame, lus: pd.DataFrame, iv: pd.DataFrame) -> np.ndarray:
    """1 (A. blanci sûr), -1 (douteux) ou 0 pour chaque ligne de `extraits` (`recording_id`,
    `start_s`, `end_s`) : la règle du banc, par le même code (`extraire.verite`), sur les
    intervalles valables, quelle que soit la version de l'écoute qui les porte. `lus`, `iv` :
    `annotations`.

    Comme dans le banc, un A. blanci sûr que seul un second annotateur affirme, là où Léonard a
    écouté aussi, est douteux tant que Léonard ne l'a pas réannoté (aucun cas dans test_v1)."""
    X = banc_extraire()
    leonard = X.ANNOTATEUR.casefold()

    def siens(t: pd.DataFrame) -> pd.DataFrame:
        return t[t["annotator"].fillna("").str.casefold() == leonard]

    ici = set(extraits["recording_id"])
    par_iv = dict(list(iv[iv["recording_id"].isin(ici)].groupby("recording_id")))
    par_lu = dict(list(siens(lus[lus["recording_id"].isin(ici)]).groupby("recording_id")))
    colonnes = extraits["recording_id"], extraits["start_s"], extraits["end_s"]
    out = []
    for rid, debut, fin in zip(*colonnes, strict=True):
        i = par_iv.get(rid)
        y = 0 if i is None else X.verite(i, rid, debut, fin)
        if y == 1 and rid in par_lu and X.verite(siens(i), rid, debut, fin) != 1:
            g = par_lu[rid]
            if (np.minimum(g["end_s"], fin) - np.maximum(g["start_s"], debut) > 0.07).any():
                y = -1
        out.append(y)
    return np.array(out, dtype=int)


def en_extraits(recording_ids) -> pd.DataFrame:
    """Les quatre extraits de 30 s de chaque enregistrement : `recording_id`, `start_s`, `end_s`."""
    t = pd.DataFrame({"recording_id": list(recording_ids)}, dtype=object)
    t = t.merge(pd.DataFrame({"start_s": DEBUTS}), how="cross")
    return t.assign(end_s=t["start_s"] + EXTRAIT_S)


def reunir_extraits(y: pd.Series, cle: pd.Series) -> pd.Series:
    """Vérité d'un enregistrement d'après celle de ses extraits : 1 si l'un est positif, sinon -1 si
    l'un est douteux, sinon 0 (règle de `juger_test.unites`)."""
    g = y.groupby(cle)
    haut, bas = g.max(), g.min()
    return haut.where((haut == 1) | (bas == 0), -1)


def lire_file(nom: str) -> pd.DataFrame:
    """`candidats.csv` d'une file du plan (lot1, lot2, test_v1)."""
    path = ANNOTATIONS / "files_ecoute" / nom / "candidats.csv"
    return pd.read_csv(path, dtype={"recording_id": str})


def apparier(nom: str, lus: pd.DataFrame) -> pd.DataFrame:
    """Les extraits d'une file du plan que Léonard a écoutés, avec `pos`. Un extrait de la file est
    retrouvé par son enregistrement et son début (à 1 s près) : c'est la règle de
    `presentation_10/chiffres.py`."""
    cand = lire_file(nom)
    plan = lus[(lus["source"] == "plan") & (lus["annotator"] == "Léonard")]
    m = cand.merge(plan[["recording_id", "start_s", "pos"]], on="recording_id")
    m = m[(m["start_s"] - m["offset_s"]).abs() <= 1]
    m = m.sort_values("pos", ascending=False).drop_duplicates(["recording_id", "offset_s"])
    return m.assign(file=nom).sort_index().reset_index(drop=True)


def verite_test(con, rec: pd.DataFrame) -> pd.DataFrame:
    """Un enregistrement de test_v1 par ligne : `y` (1, 0, ou -1 : douteux), `pos` (y = 1),
    `prob_tirage`, `point`, `niveau`, `strate`, `campagne`. Vérité : `verite_extraits` sur ses
    quatre extraits. Les enregistrements écartés depuis par le contrôle qualité (absents de `rec`)
    ne sont pas gardés."""
    cand = lire_file("test_v1").drop_duplicates("recording_id")
    lus, iv = annotations(con)
    siens = lus[(lus["source"] == "plan") & (lus["annotator"] == "Léonard")]
    cand = cand[cand["recording_id"].isin(siens["recording_id"])]
    out = cand[["recording_id", "strate", "prob_tirage"]].copy()
    e = en_extraits(out["recording_id"])
    y = reunir_extraits(pd.Series(verite_extraits(e, lus, iv)), e["recording_id"])
    out["y"] = out["recording_id"].map(y).astype(int)
    out["pos"] = out["y"] == 1
    return out.merge(rec, on="recording_id").reset_index(drop=True)


def fenetres_etiquetees(con, encodeur: str, rec: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    """Fenêtres écoutées des files du plan (lot1, lot2, test_v1) et leurs embeddings, tirés de
    l'extraction du 14/12 (`rapports/structure_acoustique/<encodeur>/`) : `y`, `jeu`
    (`entrainement` ou `test`), `recording_id`, `point`, `niveau`, `campagne`, `offset_s`.

    Étiquette : la règle des intervalles du kit (`dataset.interval_labels`) sur toutes les écoutes
    de l'enregistrement ; fenêtres douteuses et bords écartés. Aucun négatif présumé."""
    from kit.core.db import encoder_params
    from kit.inputs.dataset import (
        EXCLUDED_LABELS,
        interval_labels,
        load_spans,
        recording_durations,
    )

    dossier = structure().TRAVAIL / encodeur
    meta = pd.read_parquet(dossier / "annotees.parquet").reset_index(names="ligne")
    window_s = float(encoder_params(con, encodeur)["window_s"])
    jeu = {r: TRAIN for f in FILES_TRAIN for r in lire_file(f)["recording_id"]}
    jeu |= dict.fromkeys(lire_file("test_v1")["recording_id"], "test")
    garde = meta["recording_id"].isin(set(jeu) & set(rec["recording_id"]))
    grille = meta[garde].assign(dur_s=window_s)
    spans, intervals = load_spans(con)
    lab = interval_labels(spans, intervals, grille, durations=recording_durations(con))
    lab = lab[~lab["label"].isin(EXCLUDED_LABELS)]
    lab = lab.merge(grille[["window_id", "ligne"]], on="window_id").sort_values("ligne")
    lab["jeu"] = lab["recording_id"].map(jeu)
    cols = ["recording_id", "point", "niveau", "campagne", "site", "dataset", "mic_id", "jour"]
    lab = lab.merge(rec[cols], on="recording_id", how="left").reset_index(drop=True)
    X = np.load(dossier / "X16_annotees.npy", mmap_mode="r")[lab["ligne"].to_numpy()]
    return lab.drop(columns="ligne"), np.asarray(X, dtype=np.float32)


def ecrire(table: pd.DataFrame, nom: str) -> Path:
    """Petit tableau de résultats, versionné."""
    RESULTATS.mkdir(parents=True, exist_ok=True)
    path = RESULTATS / nom
    table.to_csv(path, index=False, float_format="%.5g", lineterminator="\n")
    return path
