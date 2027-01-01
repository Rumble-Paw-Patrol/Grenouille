"""Ce que disent les files d'écoute des tirs, de la pluie et du kwata une fois écoutées :
prévalence, précision et rappel du logit de Perch 2.0, corrigés du tirage, avec intervalles à 95 %.

Plan (documentation/tirs-pluie-kwata/protocole.md) : n_h fenêtres de 5 s tirées au hasard sans
remise parmi les N_h de chaque strate du score, et m enregistrements entiers tirés au hasard. Les
logits couvrent tout le corpus (n/N = 1), donc π = n_h/N_h et chaque fenêtre écoutée pèse
1/π = N_h/n_h (Horvitz et Thompson 1952 ; tirage stratifié : Cochran 1977, ch. 5 ; tirage à deux
phases, quand n/N < 1 : Särndal et al. 1992, ch. 9). Une première phase partielle est refusée :
sa variance n'est pas dans les intervalles.

Intervalles. Une strate seule : Clopper–Pearson (1934), exact quel que soit l'effectif, y compris
à 0 positif. Une somme ou un rapport de strates (prévalence, précision au-dessus d'un seuil,
rappel) : les bornes de Clopper–Pearson de chaque strate sont combinées par simulation (Fay,
Proschan et Brittain 2015, « melding ») : borne basse, quantile 2,5 % obtenu avec les lois
Bêta(x, n − x + 1) ; borne haute, quantile 97,5 % avec Bêta(x + 1, n − x). Une strate sans positif
garde ainsi sa borne haute, là où un tirage avec remise lui donnerait un intervalle nul. Pour le
rappel, croissant avec les positifs au-dessus du seuil et décroissant avec ceux du dessous, les
deux lois se croisent.

Deux portées. « Corpus » : les fenêtres sont tirées au hasard dans tout le corpus, le regroupement
par point d'écoute n'y change rien. « Autres points » : ce qu'on attendrait ailleurs ; les fenêtres
d'un même point d'écoute se ressemblent, l'effectif de chaque strate est donc réduit par l'effet de
grappe (Korn et Graubard 1998). Sans positif, cet effet ne se mesure pas : le pire cas est pris.

Douteux. Une fenêtre « bord » (elle ne touche qu'un bout de l'intervalle) ou « incertaine » est
comptée négative (estimation « sûrs »), puis positive (« avec douteux »). L'intervalle affiché
couvre les deux lectures ; pour le rappel, les deux pires mélanges.

Cible rare (tirs, kwata) : le rappel n'est donné que par son intervalle. La plupart des tirages
n'ont aucun positif dans la strate la plus basse, et le rapport calculé est alors bien trop haut
(`simuler_estimateurs.py` : 0,80 en moyenne pour un vrai rappel de 0,45).

Rien n'est conclu tant qu'une écoute manque : le script dit combien, et à quels numéros de la file.
`--palier K` estime sur les K premiers extraits de la file, s'ils sont tous écoutés : l'ordre est
tiré au hasard, ce début de file est donc un tirage au hasard dans chaque strate. K se choisit
avant l'écoute (50 ou 100), jamais d'après ce qu'on a entendu. Seules comptent les écoutes faites
depuis la file elle-même : une écoute faite pour A. blanci n'a pas cherché la cible.

Base ouverte en lecture seule. Sorties : `--sortie/<file>.md` et `<file>.csv`.

    uv run --no-sync python scripts/tirs_pluie_kwata/estimer.py            # les trois cibles
    uv run --no-sync python scripts/tirs_pluie_kwata/estimer.py --cible pluie --palier 50
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import beta
from scipy.stats import t as student

REPO = Path(__file__).resolve().parents[2]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

ALPHA = 0.05
N_SIM = 20000
ENTIER = "enregistrement_entier"
PALIERS = (50, 100)
# `autres` : codes que le poste de Blanci donne à la cible (`etiquettes.slug` du nom tapé). Un
# « ? » disparaît du code : le doute doit s'écrire en toutes lettres (« kwata douteux »).
CIBLES = {
    "coup_de_feu": {
        "detecteur": "Gunshot",
        "rare": True,
        "autres": ("custom_coup_de_feu", "custom_tir"),
    },
    "pluie": {"detecteur": "Rain", "rare": False, "autres": ("custom_pluie",)},
    "kwata": {
        "detecteur": "Kwata",
        "rare": True,
        "autres": ("custom_kwata", "custom_ateles_paniscus"),
    },
}


def etiquettes_de(cible: str) -> tuple[set[str], set[str]]:
    """(étiquettes sûres, étiquettes douteuses) de la cible, telles que la base les range."""
    autres = CIBLES[cible]["autres"]
    sures = {cible, f"{cible}_chorus", f"{cible}_solo", *autres}
    sures |= {f"{a}_{s}" for a in autres for s in ("plusieurs", "chorus")}
    douteuses = {f"{cible}_uncertain"}
    douteuses |= {
        f"{a}_{s}"
        for a in autres
        for s in ("douteux", "douteuse", "incertain", "incertaine", "uncertain")
    }
    return sures, douteuses


# --- Estimateurs ---------------------------------------------------------------------------------


def clopper_pearson(x: float, n: float, alpha: float = ALPHA) -> tuple[float, float]:
    """Intervalle exact d'une proportion ; n = 0 : rien n'est su, [0, 1]. n peut ne pas être
    entier (effectif réduit par l'effet de grappe)."""
    if n <= 0:
        return 0.0, 1.0
    bas = 0.0 if x <= 0 else float(beta.ppf(alpha / 2, x, n - x + 1))
    haut = 1.0 if x >= n else float(beta.ppf(1 - alpha / 2, x + 1, n - x))
    return bas, haut


def _lois(x, n, rng, n_sim):
    """Tirages des bornes basse et haute de chaque strate (colonnes)."""
    x, n = np.asarray(x, float), np.asarray(n, float)
    bas, haut = np.zeros((n_sim, len(x))), np.ones((n_sim, len(x)))
    for h in range(len(x)):
        if x[h] > 0:
            bas[:, h] = rng.beta(x[h], n[h] - x[h] + 1, n_sim)
        if x[h] < n[h]:
            haut[:, h] = rng.beta(x[h] + 1, n[h] - x[h], n_sim)
    return bas, haut


def combiner(grands_n, x, n, x_large=None, n_sim: int = N_SIM, graine: int = 0) -> pd.DataFrame:
    """Prévalence, et à chaque frontière de strate (de la plus haute à la plus basse) précision
    et rappel au-dessus d'elle. `grands_n` : N_h, strates de la plus haute à la plus basse ; `x` :
    positifs sûrs, `x_large` : avec les douteux ; `n` : écoutées. Une ligne par grandeur :
    `mesure`, `rang` (strates au-dessus du seuil), `sur`, `large`, `bas`, `haut`."""
    w = np.asarray(grands_n, float) / np.sum(grands_n)
    x = np.asarray(x, float)
    xl = x if x_large is None else np.asarray(x_large, float)
    n = np.asarray(n, float)
    rng = np.random.default_rng(graine)
    bas, _ = _lois(x, n, rng, n_sim)
    _, haut = _lois(xl, n, rng, n_sim)
    with np.errstate(invalid="ignore", divide="ignore"):
        p, pl = x / n, xl / n  # strate jamais écoutée (palier) : NaN, l'estimation aussi
    lignes = []

    def ligne(mesure, rang, sur, large, b, h):
        lignes.append(
            {
                "mesure": mesure,
                "rang": rang,
                "sur": sur,
                "large": large,
                "bas": float(np.quantile(b, ALPHA / 2)),
                "haut": float(np.quantile(h, 1 - ALPHA / 2)),
            }
        )

    ligne("prevalence", len(w), w @ p, w @ pl, bas @ w, haut @ w)
    for k in range(1, len(w)):
        a, b = slice(None, k), slice(k, None)
        wa = w[a].sum()
        ligne(
            "precision",
            k,
            w[a] @ p[a] / wa,
            w[a] @ pl[a] / wa,
            bas[:, a] @ w[a] / wa,
            haut[:, a] @ w[a] / wa,
        )
        ligne(
            "rappel",
            k,
            _part(w[a] @ p[a], w[b] @ p[b]),
            _part(w[a] @ pl[a], w[b] @ pl[b]),
            _part(bas[:, a] @ w[a], haut[:, b] @ w[b], 0.0),
            _part(haut[:, a] @ w[a], bas[:, b] @ w[b], 1.0),
        )
    return pd.DataFrame(lignes)


def _part(dessus, dessous, vide=np.nan):
    """dessus / (dessus + dessous) ; `vide` quand il n'y a aucun positif."""
    total = np.asarray(dessus + dessous, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = np.where(total > 0, dessus / total, np.where(np.isnan(total), np.nan, vide))
    return out if out.ndim else float(out)


def effectif_efficace(y, points) -> float:
    """Effectif d'une strate réduit par le regroupement des écoutes par point d'écoute (Korn et
    Graubard 1998) : n / effet de grappe, corrigé des degrés de liberté, jamais plus que n. Sans
    positif, ou s'il n'y a que des positifs, l'effet ne se mesure pas : pire cas, les fenêtres
    d'un point se répètent à l'identique (n² / Σ m_g², m_g fenêtres au point g)."""
    y = np.asarray(y, float)
    n = len(y)
    if n == 0:
        return 0.0
    _, code = np.unique(np.asarray(points, dtype=str), return_inverse=True)
    m = np.bincount(code).astype(float)
    pire = n**2 / (m**2).sum()
    p = y.mean()
    g = len(m)
    if p in (0.0, 1.0) or g < 2:
        return pire
    residus = np.bincount(code, weights=y - p)
    variance = g / (g - 1) * (residus**2).sum() / n**2
    n_eff = n if variance <= 0 else p * (1 - p) / variance
    ddl = (student.ppf(1 - ALPHA / 2, n - 1) / student.ppf(1 - ALPHA / 2, g - 1)) ** 2
    return float(min(n, n_eff * ddl))


def verdict(table: pd.DataFrame, rare: bool) -> str:
    """Règle fixée avant l'écoute (protocole, « Décider après la file »). `table` : `par_strate`,
    strates de la plus haute à la plus basse, avec les positifs sûrs des deux strates hautes."""
    if not rare:
        premiere, derniere = table.iloc[0], table.iloc[-1]
        if premiere["bas"] > derniere["haut"]:
            return (
                "Le logit trie : la précision de la strate la plus haute dépasse celle de la "
                "plus basse, intervalles disjoints."
            )
        return "Pas de preuve que le logit trie : les intervalles des strates extrêmes se touchent."
    sommet = table.iloc[:2]
    positifs, jours = int(sommet["positifs"].sum()), int(table.attrs["site_jours_hauts"])
    if positifs == 0:
        return "Arrêt : aucun positif sûr dans les deux strates hautes. Ne plus trier sur ce logit."
    if positifs >= 5 and jours >= 3:
        return (
            f"Suite : {positifs} positifs sûrs, {jours} couples site × jour dans les deux "
            "strates hautes. Le logit sert de tri, à confirmer par la double écoute."
        )
    return (
        f"Indécis : {positifs} positif(s) sûr(s), {jours} couple(s) site × jour dans les deux "
        "strates hautes. Tirer la deuxième file prévue (70 extraits), estimée à part."
    )


# --- Écoutes -------------------------------------------------------------------------------------


def lire_ecoutes(con: sqlite3.Connection, file: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extraits écoutés depuis la file (`conditions.candidate_reason`) et leurs intervalles."""
    spans = pd.read_sql_query(
        "SELECT span_id, recording_id, start_s, end_s, other_label, classes, quality, conditions, "
        "annotator, created_at FROM spans WHERE json_extract(conditions, '$.candidate_reason') = ?",
        con,
        params=(file,),
    )
    conditions = [json.loads(c) for c in spans["conditions"]]
    spans["comment"] = [c.get("comment") for c in conditions]
    spans["pluie_notee"] = ["rain" in (c.get("tags") or ()) for c in conditions]
    intervals = pd.read_sql_query(
        "SELECT i.interval_id, i.span_id, s.recording_id, i.start_s, i.end_s, i.label, i.quality "
        "FROM intervals i JOIN spans s USING (span_id) "
        "WHERE json_extract(s.conditions, '$.candidate_reason') = ?",
        con,
        params=(file,),
    )
    return spans, intervals


def statuts(
    tirage: pd.DataFrame,
    spans: pd.DataFrame,
    intervals: pd.DataFrame,
    cible: str,
    tampons: tuple[float, float],
) -> pd.Series:
    """Statut de chaque unité du tirage : `non_ecoute`, `positif`, `negatif`, `bord`,
    `incertain`. Une fenêtre suit la règle de l'apprentissage (`dataset.interval_labels`, dernière
    version de l'écoute, tampons de la cible) ; un enregistrement entier est positif si un
    intervalle sûr encore valable y est tracé."""
    from kit.inputs.dataset import current_intervals, interval_labels
    from kit.inputs.labels import TARGET_CODES

    sures, douteuses = etiquettes_de(cible)
    # `interval_labels` ne connaît que les cibles du détecteur du processus (Blanci) : la cible
    # étudiée prend la place de la première, tout le reste (A. blanci compris) devient hors cible.
    porteur = TARGET_CODES[0]
    iv = intervals.copy()
    iv["label"] = [
        porteur if e in sures else f"{porteur}_uncertain" if e in douteuses else "false_friend"
        for e in iv["label"]
    ]
    ecoutes = {r: g for r, g in spans.groupby("recording_id")}
    entendu = []
    for u in tirage.itertuples():
        g = ecoutes.get(u.recording_id)
        entendu.append(
            g is not None
            and bool(
                (
                    (g["start_s"] <= u.offset_s + 0.05)
                    & (g["end_s"] >= u.offset_s + u.dur_s - 0.05)
                ).any()
            )
        )
    out = pd.Series("negatif", index=tirage.index)
    fen = tirage["unite"] == "fenetre"
    if len(spans):
        grille = tirage.loc[fen, ["window_id", "recording_id"]].assign(
            offset_s=tirage.loc[fen, "fenetre_offset_s"], dur_s=5.0
        )
        lab = interval_labels(spans, iv, grille, start_s=tampons[0], end_s=tampons[1])
        lab = dict(zip(lab["window_id"], lab["label"], strict=True))
        noms = {porteur: "positif", f"{porteur}_uncertain": "incertain", "edge": "bord"}
        out[fen] = [noms.get(lab.get(w), "negatif") for w in tirage.loc[fen, "window_id"]]
        valables = current_intervals(spans, iv)
        surs = set(valables.loc[valables["label"] == porteur, "recording_id"])
        doutes = set(valables.loc[valables["label"] == f"{porteur}_uncertain", "recording_id"])
        out[~fen] = [
            "positif" if r in surs else "incertain" if r in doutes else "negatif"
            for r in tirage.loc[~fen, "recording_id"]
        ]
    out[~np.array(entendu, dtype=bool)] = "non_ecoute"
    return out


def jours_de_pose(con: sqlite3.Connection, tirage: pd.DataFrame, utc: float = -3.0) -> np.ndarray:
    """Vrai pour une unité enregistrée le premier ou le dernier jour local d'une série de son
    micro (série : enregistrements du même micro au même site séparés de moins de 24 h) : jours où
    l'équipe de terrain est sans doute passée. Lu sur les dates de la base, pas sur un carnet."""
    rec = pd.read_sql_query(
        "SELECT site, mic_id, start_utc FROM recordings WHERE start_utc IS NOT NULL", con
    )
    rec = rec.merge(tirage[["site", "mic_id"]].drop_duplicates(), on=["site", "mic_id"])
    decalage = pd.Timedelta(hours=utc)
    rec["local"] = pd.to_datetime(rec["start_utc"], utc=True, format="mixed") + decalage
    bords = set()
    for cle, g in rec.groupby(["site", "mic_id"]):
        t = g["local"].sort_values()
        serie = (t.diff() > pd.Timedelta(hours=24)).cumsum()
        for _, s in t.groupby(serie):
            bords |= {(*cle, s.iloc[0].date()), (*cle, s.iloc[-1].date())}
    local = pd.to_datetime(tirage["start_utc"], utc=True, format="mixed") + decalage
    cles = zip(tirage["site"], tirage["mic_id"], local.dt.date, strict=True)
    return np.array([c in bords for c in cles], dtype=bool)


# --- Tableaux ------------------------------------------------------------------------------------


def par_strate(d: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par strate de fenêtres, de la plus haute à la plus basse : N_h, écoutées, points
    d'écoute distincts, statuts, précision et intervalles (corpus, autres points), part des
    positifs du corpus que porte la strate (`total_sur`, positifs estimés)."""
    f = d[d["unite"] == "fenetre"]
    ordre = f.groupby("strate")["score_min_strate"].first().sort_values(ascending=False).index
    lignes = []
    for s in ordre:
        tout = f[f["strate"] == s]
        g = tout[tout["statut"] != "non_ecoute"]
        sur, large = (g["statut"] == "positif"), g["statut"].isin(["positif", "bord", "incertain"])
        n, grand_n = len(g), int(tout["N_h"].iloc[0])
        n_bas, n_haut = effectif_efficace(sur, g["point"]), effectif_efficace(large, g["point"])
        p, pl = (sur.mean(), large.mean()) if n else (np.nan, np.nan)
        lignes.append(
            {
                "strate": s,
                "N_h": grand_n,
                "ecoutees": n,
                "points": g["point"].nunique(),
                "positifs": int(sur.sum()),
                "bords": int((g["statut"] == "bord").sum()),
                "incertains": int((g["statut"] == "incertain").sum()),
                "precision": p,
                "avec_douteux": pl,
                "bas": clopper_pearson(sur.sum(), n)[0],
                "haut": clopper_pearson(large.sum(), n)[1],
                "total_sur": grand_n * p,
                "n_bas": n_bas,
                "n_haut": n_haut,
                "bas_points": clopper_pearson((p if n else 0) * n_bas, n_bas)[0],
                "haut_points": clopper_pearson((pl if n else 0) * n_haut, n_haut)[1],
            }
        )
    t = pd.DataFrame(lignes)
    hauts = f[f["strate"].isin(ordre[:2]) & (f["statut"] == "positif")]
    t.attrs["site_jours_hauts"] = len(set(zip(hauts["site"], hauts["jour"], strict=True)))
    return t


def ensemble(strates: pd.DataFrame, n_sim: int = N_SIM) -> pd.DataFrame:
    """`combiner` sur les strates, avec les bornes « autres points » à côté."""
    s = strates
    large = s["positifs"] + s["bords"] + s["incertains"]
    t = combiner(s["N_h"], s["positifs"], s["ecoutees"], large, n_sim)
    n = s["ecoutees"].clip(lower=1)
    # Effectifs réduits : les parts observées ne changent pas, seules les bornes s'écartent.
    bas = combiner(s["N_h"], s["positifs"] / n * s["n_bas"], s["n_bas"], None, n_sim)
    haut = combiner(s["N_h"], large / n * s["n_haut"], s["n_haut"], None, n_sim)
    t["bas_points"], t["haut_points"] = bas["bas"], haut["haut"]
    r = t["mesure"] == "rappel"  # pires mélanges : douteux d'un seul côté du seuil
    for i in t[r].index:
        k = t.at[i, "rang"]
        xb = np.where(np.arange(len(s)) < k, s["positifs"], large)
        xh = np.where(np.arange(len(s)) < k, large, s["positifs"])
        for x, cote in ((xb, "bas"), (xh, "haut")):
            m = combiner(s["N_h"], x, s["ecoutees"], None, n_sim)
            t.at[i, cote] = m.at[i, cote]
            ne = np.where(x == s["positifs"], s["n_bas"], s["n_haut"])
            m = combiner(s["N_h"], x / n * ne, ne, None, n_sim)
            t.at[i, f"{cote}_points"] = m.at[i, cote]
    return t


def domaines(d: pd.DataFrame, colonne: str, oui: str, non: str) -> pd.DataFrame:
    """Précision de chaque strate, séparée par un domaine connu après coup. Dans une strate, les
    fenêtres d'un domaine restent un tirage au hasard de ce domaine : Clopper–Pearson."""
    f = d[(d["unite"] == "fenetre") & (d["statut"] != "non_ecoute")]
    lignes = []
    for (s, dans), g in f.groupby(["strate", colonne]):
        x = int((g["statut"] == "positif").sum())
        bas, haut = clopper_pearson(x, len(g))
        lignes.append(
            {
                "strate": s,
                "domaine": oui if dans else non,
                "ecoutees": len(g),
                "positifs": x,
                "precision": x / len(g),
                "bas": bas,
                "haut": haut,
            }
        )
    return pd.DataFrame(lignes)


def pourcent(v: float) -> str:
    if v is None or np.isnan(v):
        return "—"
    v = 100 * v
    if v == 0 or v >= 10:
        return f"{v:.0f} %"
    return f"{v:.2g} %".replace(".", ",") if v >= 0.01 else "< 0,01 %"


def rapport(nom: str, cible: str, d: pd.DataFrame, total: int, n_sim: int = N_SIM):
    """(texte Markdown, tableau long pour le CSV)."""
    rare = CIBLES[cible]["rare"]
    s = par_strate(d)
    e = ensemble(s, n_sim)
    if rare:  # un rappel ponctuel serait trompeur : voir l'en-tête du module
        e.loc[e["mesure"] == "rappel", ["sur", "large"]] = np.nan
    f = d[d["unite"] == "fenetre"]
    pos = f[f["statut"] == "positif"]
    lignes = [f"# {nom} : ce que dit l'écoute", ""]
    if len(d) < total:
        lignes += [
            f"**Résultat intermédiaire** : {len(d)} premiers extraits de la file sur "
            f"{total}. La règle de décision ne s'applique qu'à la file entière.",
            "",
        ]
    lignes += [
        "« Sûrs » : fenêtres au bord d'un son et fenêtres douteuses comptées sans la cible. "
        "« Avec douteux » : comptées avec. Les intervalles à 95 % couvrent les deux lectures. "
        "« Corpus » : nos enregistrements. « Autres points » : ce qu'on attendrait à d'autres "
        "points d'écoute.",
        "",
        "## Par strate",
        "",
        "| strate | fenêtres du corpus | écoutées | points d'écoute | positives | bord | "
        "incertaines | précision (sûrs) | avec douteux | IC corpus | IC autres points |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for r in s.itertuples():
        lignes.append(
            f"| {r.strate} | {r.N_h} | {r.ecoutees} | {r.points} | {r.positifs} | {r.bords} | "
            f"{r.incertains} | {pourcent(r.precision)} | {pourcent(r.avec_douteux)} | "
            f"{pourcent(r.bas)} – {pourcent(r.haut)} | {pourcent(r.bas_points)} – "
            f"{pourcent(r.haut_points)} |"
        )
    lignes += [
        "",
        "## Corrigé du tirage",
        "",
        "| grandeur | sûrs | avec douteux | IC corpus | IC autres points |",
        "|---|---|---|---|---|",
    ]
    for r in e.itertuples():
        seuil = s["strate"].iloc[r.rang - 1]
        quoi = {
            "prevalence": "part des fenêtres de 5 s qui contiennent la cible",
            "precision": f"précision, strate {seuil} et au-dessus",
            "rappel": f"rappel, strate {seuil} et au-dessus",
        }[r.mesure]
        lignes.append(
            f"| {quoi} | {pourcent(r.sur)} | {pourcent(r.large)} | {pourcent(r.bas)} – "
            f"{pourcent(r.haut)} | {pourcent(r.bas_points)} – {pourcent(r.haut_points)} |"
        )
    derniere = s.iloc[-1]
    lignes += [
        "",
        f"Positifs possibles dans la strate la plus basse : jusqu'à "
        f"{derniere['haut'] * derniere['N_h']:,.0f} fenêtres sur {derniere['N_h']:,} (borne "
        "haute). "
        "Un rappel sans cette borne serait trompeur.".replace(",", " "),
    ]
    ent = d[d["unite"] != "fenetre"]
    if len(ent):
        x, n = int((ent["statut"] == "positif").sum()), len(ent)
        xl = int(ent["statut"].isin(["positif", "incertain"]).sum())
        bas, haut = clopper_pearson(x, n)[0], clopper_pearson(xl, n)[1]
        lignes += [
            "",
            f"Enregistrements entiers (2 min, tirés au hasard) : {x} sur {n} avec la "
            f"cible, {xl} avec les douteux ; part du corpus entre {pourcent(bas)} et "
            f"{pourcent(haut)}.",
        ]
    lignes += [
        "",
        f"Les {len(pos)} fenêtres positives viennent de {pos['recording_id'].nunique()} "
        f"enregistrements, {pos['point'].nunique()} points d'écoute et "
        f"{len(set(zip(pos['site'], pos['jour'], strict=True)))} couples site × jour.",
    ]
    if len(d) == total:
        lignes += ["", "## Décision", "", verdict(s, rare)]
    for colonne, titre, oui, non in (
        ("pose", "Jours de pose ou de relève des micros", "pose ou relève", "autre jour"),
        ("pluie_notee", "Pluie notée en commentaire", "pluie", "sans pluie notée"),
    ):
        if d[colonne].any() and not (colonne == "pluie_notee" and cible == "pluie"):
            lignes += [
                "",
                f"## {titre}",
                "",
                "| strate | domaine | écoutées | positives | précision | IC corpus |",
                "|---|---|---|---|---|---|",
            ]
            lignes += [
                f"| {r.strate} | {r.domaine} | {r.ecoutees} | {r.positifs} | "
                f"{pourcent(r.precision)} | {pourcent(r.bas)} – {pourcent(r.haut)} |"
                for r in domaines(d, colonne, oui, non).itertuples()
            ]
    return "\n".join([*lignes, ""]), pd.concat(
        [s.assign(tableau="strate"), e.assign(tableau="ensemble")], ignore_index=True
    )


def traiter(cible: str, a: argparse.Namespace, con: sqlite3.Connection) -> bool:
    """Une cible ; vrai si le tableau est écrit."""
    from kit.inputs.labels import read_targets

    nom = f"{cible}_{a.nom}"
    chemin = a.tirages / nom / "tirage.csv"
    if not chemin.is_file():
        print(f"{nom} : pas de plan tiré ({chemin})")
        return False
    complet = pd.read_csv(chemin, dtype={"recording_id": str, "window_id": str})
    fen = complet[complet["unite"] == "fenetre"]
    if not np.allclose(fen["prob_tirage"], fen["n_h"] / fen["N_h"], rtol=1e-6):
        raise SystemExit(
            f"{nom} : tirage sur une partie du corpus (n/N < 1), variance de première "
            "phase non codée"
        )
    if fen["sautees_meme_enregistrement"].fillna(0).any():
        raise SystemExit(f"{nom} : fenêtres sautées au tirage, π n'est pas n_h/N_h")
    spans, intervals = lire_ecoutes(con, nom)
    qui = spans["annotator"].fillna("?").value_counts()
    if a.annotateur:
        if a.annotateur not in qui:
            print(f"{nom} : aucune écoute de {a.annotateur} ({qui.to_dict()})")
        spans = spans[spans["annotator"] == a.annotateur]
        intervals = intervals[intervals["span_id"].isin(spans["span_id"])]
    elif len(qui) > 1:
        raise SystemExit(
            f"{nom} : plusieurs annotateurs ({qui.to_dict()}) ; choisir le premier "
            "écouteur avec --annotateur"
        )
    if a.sans_qualite:  # variante : ces intervalles ne comptent plus comme la cible
        intervals = intervals[~intervals["quality"].isin(a.sans_qualite)]
    d = complet if a.palier is None else complet.iloc[: a.palier]
    d = d.reset_index(drop=True)
    cibles = read_targets(detecteur=CIBLES[cible]["detecteur"])["cibles"]
    t = next(c["tampons_s"] for c in cibles if c["code"] == cible)
    d["statut"] = statuts(d, spans, intervals, cible, (float(t["debut"]), float(t["fin"])))
    manque = d.index[d["statut"] == "non_ecoute"]
    if len(manque):
        numeros = ", ".join(str(i + 1) for i in manque[:20])
        print(
            f"{nom} : {len(d) - len(manque)} extraits écoutés sur {len(d)}, il en manque "
            f"{len(manque)} (n° {numeros}{'…' if len(manque) > 20 else ''}). Pas de conclusion."
        )
        return False
    sures, douteuses = etiquettes_de(cible)
    hors = intervals.loc[~intervals["label"].isin(sures | douteuses), "label"].value_counts()
    if len(hors):
        print(f"{nom} : étiquettes comptées hors cible, à vérifier : {hors.to_dict()}")
    d["point"] = d["site"].astype(str) + "/" + d["mic_id"].astype(str)
    local = pd.to_datetime(d["start_utc"], utc=True, format="mixed") - pd.Timedelta(hours=3)
    d["jour"] = local.dt.date.astype(str)
    d["pose"] = jours_de_pose(con, d)
    d["pluie_notee"] = d["recording_id"].isin(spans.loc[spans["pluie_notee"], "recording_id"])
    texte, table = rapport(nom, cible, d, len(complet))
    a.sortie.mkdir(parents=True, exist_ok=True)
    suffixe = "" if a.palier is None else f"_palier{a.palier}"
    suffixe += "".join(f"_sans_{q}" for q in a.sans_qualite)
    (a.sortie / f"{nom}{suffixe}.md").write_text(texte, encoding="utf-8")
    table.to_csv(a.sortie / f"{nom}{suffixe}.csv", index=False)
    print(f"{nom} : tableau écrit dans {a.sortie / (nom + suffixe + '.md')}")
    return True


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--cible", choices=list(CIBLES), nargs="*", default=list(CIBLES))
    p.add_argument("--nom", default="perch_v1", help="suffixe des files (<cible>_<nom>)")
    p.add_argument("--palier", type=int, choices=PALIERS, help="seulement le début de la file")
    p.add_argument("--annotateur", help="ne lire que ses écoutes (le premier écouteur)")
    p.add_argument(
        "--sans-qualite",
        nargs="*",
        default=[],
        help="ne pas compter les intervalles de ces qualités (pluie sans égouttement : egout)",
    )
    p.add_argument("--db", type=Path, help="défaut : la base de Blanci, où les files s'écoutent")
    p.add_argument("--tirages", type=Path, default=REPO / "documentation/tirs-pluie-kwata/tirages")
    p.add_argument("--sortie", type=Path, default=REPO / "rapports/tirs-pluie-kwata/estimations")
    a = p.parse_args(argv)
    os.environ.setdefault("KIT_DETECTEUR", "Blanci")
    from kit.core.config import config_path, load_config
    from kit.core.db import sqlite_uri

    db = (a.db or config_path(load_config(), "db")).resolve()
    if not db.is_file():
        raise SystemExit(f"base introuvable : {db}")
    con = sqlite3.connect(sqlite_uri(db, mode="ro"), uri=True, timeout=60)
    try:
        faits = [traiter(c, a, con) for c in a.cible]
    finally:
        con.close()
    return 0 if all(faits) else 1


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    raise SystemExit(main())
