"""Pièges des sons de Guyane : à quoi ressemblent les fenêtres que Perch note le mieux.

Étude (audio de 2023-2024 et stocks de Perch lus seulement ; sorties dans PRIVE, jamais versionné) :

    uv run --no-sync python scripts/guides_ecoute/pieges.py choisir      # fenêtres à décrire
    uv run --no-sync python scripts/guides_ecoute/pieges.py mesurer      # son : formes (reprise)
    uv run --no-sync python scripts/guides_ecoute/pieges.py stock        # embeddings (reprise)
    uv run --no-sync python scripts/guides_ecoute/pieges.py pluie        # sortie « pluie »
    uv run --no-sync python scripts/guides_ecoute/pieges.py publics      # sons publics mesurés
    uv run --no-sync python scripts/guides_ecoute/pieges.py bilan        # familles, tableaux
    uv run --no-sync python scripts/guides_ecoute/pieges.py galerie      # images de nos sons
    uv run --no-sync python scripts/guides_ecoute/pieges.py tirage       # 30 extraits à écouter
    uv run --no-sync python scripts/guides_ecoute/pieges.py arches       # famille « arche » à l'œil

Page publique, sons de SYNTHÈSE seulement :

    uv run --no-sync python scripts/guides_ecoute/pieges.py images
    uv run --no-sync python scripts/guides_ecoute/pieges.py ecouter claquement

Personne n'a écouté les fenêtres décrites. Une famille est une forme mesurée, jamais une cause :
aucune étiquette n'est écrite, et rien ici ne dit qu'un son est, ou n'est pas, un tir ou un kwata.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parents[2]
GUIDE = RACINE / "documentation" / "guides-ecoute" / "pieges"
PRIVE = RACINE / "rapports" / "swarm-janvier" / "pieges"
INJECTION = RACINE / "rapports" / "swarm-janvier" / "injection"
GRAINE = 20270102
SR = 32_000
FENETRE_S, CONTEXTE_S = 5.0, 1.0
PAR_POINT = 100  # enregistrements par projet et par point d'écoute
PROJETS = {"tir": "tirs", "kwata": "kwata"}


# --- Choix des fenêtres ---------------------------------------------------------------------------


def choisir_fenetres(scores: pd.DataFrame, projet: str, par_point: int = PAR_POINT):
    """(fenêtres choisies, seuil par point). Une fenêtre par enregistrement, la mieux notée, et les
    `par_point` enregistrements les mieux notés de chaque point d'écoute."""
    t = scores.sort_values([projet, "recording_id", "offset_s"], ascending=[False, True, True])
    t = t.drop_duplicates("recording_id").groupby("point").head(par_point)
    return t.assign(role=projet, score=t[projet]), t.groupby("point")[projet].min()


def repetitions(choix: pd.DataFrame, scores: pd.DataFrame, projet: str, seuil: pd.Series):
    """Ajoute, au seuil du point d'écoute : `dans_fichier`, fenêtres au-dessus sur les 24 de
    l'enregistrement ; `dans_jour`, autres enregistrements du même jour au-dessus ; `part_jour`,
    la part que cela fait ; `part_hasard`, la même part sur tout le point d'écoute."""
    haut = scores[projet] >= scores["point"].map(seuil)
    rec = (
        scores.assign(haut=haut)
        .groupby("recording_id")
        .agg(n=("haut", "sum"), point=("point", "first"), jour=("jour", "first"))
    )
    rec["oui"] = rec["n"] > 0
    jour = rec.groupby(["point", "jour"])["oui"].agg(["sum", "size"])
    ici = pd.MultiIndex.from_frame(choix[["point", "jour"]])
    autres = jour["sum"].reindex(ici).to_numpy() - 1
    total = jour["size"].reindex(ici).to_numpy() - 1
    return choix.assign(
        dans_fichier=rec["n"].reindex(choix["recording_id"]).to_numpy(),
        dans_jour=autres,
        part_jour=autres / np.maximum(total, 1),
        part_hasard=choix["point"].map(rec.groupby("point")["oui"].mean()).to_numpy(),
    )


def choisir_temoins(choix: pd.DataFrame, scores: pd.DataFrame, rng: np.random.Generator):
    """Pour chaque fenêtre choisie, une fenêtre au hasard d'un enregistrement non choisi du même
    point d'écoute, du même mois et de la même heure."""
    libres = scores[~scores["recording_id"].isin(choix["recording_id"])]
    groupes = libres.groupby(["point", "mois", "heure"]).indices
    pris, lignes = set(), []
    for r in choix.itertuples():
        ordre = rng.permutation(groupes.get((r.point, r.mois, r.heure), []))
        i = next((j for j in ordre if libres["recording_id"].iat[j] not in pris), None)
        if i is not None:
            pris.add(libres["recording_id"].iat[i])
            lignes.append(libres.iloc[[i]].assign(role=f"temoin_{r.role}", score=np.nan))
    return pd.concat(lignes)


def _admis():
    """(réglages, enregistrements de 2023-2024 jamais écoutés) : test_v1, jeux gelés et points
    d'écoute de test écartés avant toute autre lecture, par le code de l'étude d'injection."""
    sys.path.insert(0, str(RACINE / "scripts" / "injection_fond_guyane"))
    import inj_fonds

    cfg, rec, lus = inj_fonds.permis()
    rec = rec[(rec["dataset"] == inj_fonds.JEU) & ~rec["recording_id"].isin(lus["recording_id"])]
    return cfg, rec


def commande_choisir() -> None:
    _, rec = _admis()
    cols = ["recording_id", "path", "channel", "point", "mois", "jour", "heure"]
    s = pd.read_parquet(INJECTION / "logits_fond.parquet").merge(rec[cols], on="recording_id")
    lots = []
    for projet in PROJETS:
        t, seuil = choisir_fenetres(s, projet)
        lots.append(repetitions(t, s, projet, seuil))
    choix = pd.concat(lots, ignore_index=True)
    temoins = choisir_temoins(choix, s, np.random.default_rng(GRAINE))
    PRIVE.mkdir(parents=True, exist_ok=True)
    pd.concat([choix, temoins], ignore_index=True).to_parquet(PRIVE / "fenetres.parquet")
    heures = s.drop_duplicates("recording_id").groupby("heure").size()
    heures.rename("enregistrements").to_csv(PRIVE / "fond_par_heure.csv")
    print(s["recording_id"].nunique(), "enregistrements admis, jamais écoutés")
    print(choix.groupby(["role", "point"])["score"].agg(["size", "min", "median", "max"]))
    deux = choix.duplicated("recording_id", keep=False) & (choix["role"] == "tir")
    print(f"{deux.sum()} enregistrements choisis pour les deux projets ; {len(temoins)} témoins")


# --- Forme d'un son -------------------------------------------------------------------------------

NFFT, PAS = 512, 160  # 16 ms de fenêtre, un pas de 5 ms, 62,5 Hz par case
SORTIE_DB = 10.0  # une case ressort à 10 dB au-dessus de la médiane de sa fréquence
LARGE = 0.4  # un instant est « large » si 40 % des cases de 200 à 8 000 Hz ressortent
COLLER = 4  # pas : deux instants séparés de moins de 25 ms font un seul coup
TRAIT_DB = 15.0
QUEUE_DB = 6.0


def ressort(x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fréquences, temps, dB au-dessus de la médiane de chaque fréquence sur tout `x`). Un son
    continu, comme une pluie régulière ou un chœur d'insectes, disparaît donc de cette image."""
    from scipy.signal import spectrogram

    f, t, p = spectrogram(
        x, SR, window="hann", nperseg=NFFT, noverlap=NFFT - PAS, scaling="spectrum"
    )
    p = p + 1e-14
    return f, t, 10 * np.log10(p / np.median(p, axis=1, keepdims=True))


def suites(oui: np.ndarray, coller: int = COLLER) -> list[tuple[int, int]]:
    """(début, fin exclue) des suites de vrais ; un trou de `coller` pas au plus est comblé."""
    i = np.flatnonzero(oui)
    if not len(i):
        return []
    coupes = np.flatnonzero(np.diff(i) > coller + 1)
    return list(zip(i[np.r_[0, coupes + 1]], i[np.r_[coupes, len(i) - 1]] + 1, strict=True))


def decrire(x: np.ndarray, debut_s: float = CONTEXTE_S, duree_s: float = FENETRE_S) -> dict:
    """La forme de ce qui ressort du fond dans la fenêtre. Chaque octave pèse autant.

    `n_coups`, `coup_s` : nombre de bandes verticales et durée de la plus longue ; `arche_s` :
    durée où l'on ne voit ressortir que 1 500 à 5 000 Hz ; `trait_s` : durée où une ligne étroite
    ressort entre 300 et 5 300 Hz. Autour de l'instant le plus chargé : `bas_hz` et `haut_hz`,
    `grave_db` (100 à 1 000 Hz) et `queue_s`, temps que ce grave met à revenir près du fond ;
    `fort_s`, durée au-dessus du quart du maximum."""
    from scipy.ndimage import uniform_filter1d

    f, t, r = ressort(np.asarray(x, dtype=np.float64))
    dedans = (t >= debut_s) & (t < debut_s + duree_s)
    oui, poids = r >= SORTIE_DB, 1 / np.maximum(f, 200.0)

    def part(lo: float, hi: float) -> np.ndarray:
        ici = (f >= lo) & (f < hi)
        return poids[ici] @ oui[ici] / poids[ici].sum()

    large, voix = part(200, 8000), part(300, 5300)
    coups = suites((large >= LARGE) & dedans)
    bas, milieu, haut = part(200, 1200), part(1500, 5000), part(6000, 11_000)
    arche = (milieu >= 0.2) & (bas <= milieu / 2) & (haut <= milieu / 2) & dedans
    ici = (f >= 300) & (f < 5300)
    trait = (r[ici].max(axis=0) >= TRAIT_DB) & (voix <= 0.2) & dedans
    # énergie large, chaque case en multiple de sa médiane, puis le grave seul
    k = int(np.argmax(np.where(dedans, large, -1)))
    ressortent = np.flatnonzero(oui[:, max(k - 2, 0) : k + 3].any(axis=1) & (f >= 100) & (f < 12e3))
    fort = suites(large >= max(0.25 * large[k], 1e-9))
    fort_s = next(((b - a) * PAS / SR for a, b in fort if a <= k < b), 0.0)
    g = (f >= 100) & (f < 1000)
    grave = uniform_filter1d((10 ** (r[g] / 10)).mean(axis=0), 6)
    grave = 10 * np.log10(grave / np.median(grave))
    j = max(k - 10, 0) + int(grave[max(k - 10, 0) : k + 11].argmax())
    sous = np.flatnonzero(grave[j:] < QUEUE_DB)
    return {
        "instant_s": float(t[k] - debut_s),
        "largeur": float(large[k]),
        "fort_s": fort_s,
        "bas_hz": float(f[ressortent[0]]) if len(ressortent) else np.nan,
        "haut_hz": float(f[ressortent[-1]]) if len(ressortent) else np.nan,
        "n_coups": len(coups),
        "coup_s": max(((b - a) * PAS / SR for a, b in coups), default=0.0),
        "arche_s": float(sum(b - a for a, b in suites(arche, 10) if b - a >= 20) * PAS / SR),
        "trait_s": float(sum(b - a for a, b in suites(trait, 4) if b - a >= 8) * PAS / SR),
        "grave_db": float(grave[j]),
        "queue_s": float((sous[0] if len(sous) else len(grave) - j) * PAS / SR),
    }


def niveaux(x: np.ndarray) -> dict:
    """Niveaux de la fenêtre, mesurés comme dans l'étude d'injection : dB du moment fort au-dessus
    du fond (20 ms, 50 à 2 000 Hz pour un tir ; 500 ms, 300 à 5 300 Hz pour un cri), niveau du fond
    dans chaque bande (dB sous le maximum du fichier), part d'échantillons au maximum."""
    from scipy.signal import butter, sosfilt

    out = {"coupe": float((np.abs(x) >= 0.99).mean())}
    for nom, bande, bloc, n in (
        ("tir", (50, 2000), 0.005, 4),
        ("cri", (300, 5300), 0.05, 10),
        ("aigu", (2000, 7000), 0.05, 1),
        ("grave", (50, 200), 0.05, 1),
    ):
        sos = butter(4, bande, "bandpass", fs=SR, output="sos")
        y = sosfilt(sos, x - x.mean())
        m = round(bloc * SR)
        e = (y[: len(y) // m * m].reshape(-1, m) ** 2).mean(axis=1)[round(CONTEXTE_S / bloc) :]
        e = e[: round(FENETRE_S / bloc)]
        fort = np.convolve(e, np.ones(n) / n, "valid").max()
        out[f"fond_{nom}_db"] = float(10 * np.log10(np.median(e) + 1e-14))
        out[f"fort_{nom}_db"] = float(10 * np.log10((fort + 1e-14) / (np.median(e) + 1e-14)))
    return out


def lire(cfg: dict, r, debut_s: float, duree_s: float) -> np.ndarray:
    """Le son d'une ligne de `fenetres.parquet`, à 32 kHz, complété par des zéros hors du fichier.
    Le disque audio est lu, jamais écrit."""
    import soundfile as sf

    from kit.core.audio import load_slice, resample
    from kit.core.config import config_path
    from kit.core.locate import stored_file

    source = stored_file(Path(config_path(cfg, "raw")), r.path, cfg["audio"]["renamed"])
    sr = sf.info(source).samplerate
    a, n = round(debut_s * sr), round(duree_s * sr)
    piste = r.channel if r.channel == "mean" else int(r.channel)
    x = load_slice(source, a, a + n, piste)
    avant = max(0, -a)
    x = np.pad(x, (avant, max(0, n - avant - len(x))))[:n]
    return resample(x, sr, SR)


def commande_mesurer(minutes: float) -> None:
    """Un fichier par tranche de 100 fenêtres ; ce qui est déjà fait est sauté."""
    sys.path.insert(0, str(RACINE))
    from kit.core.config import load_config

    cfg, fin = load_config(detecteur="Blanci"), time.time() + 60 * minutes
    t = pd.read_parquet(PRIVE / "fenetres.parquet")
    (PRIVE / "sons").mkdir(exist_ok=True)
    for i in range(0, len(t), 100):
        sortie = PRIVE / "sons" / f"{i:05d}.npz"
        if sortie.exists():
            continue
        if time.time() > fin:
            print(f"arrêt à {i} sur {len(t)} : relancer la même commande")
            return
        lot = t.iloc[i : i + 100]
        x = np.stack([
            lire(cfg, r, r.offset_s - CONTEXTE_S, FENETRE_S + 2 * CONTEXTE_S)
            for r in lot.itertuples()
        ])  # fmt: skip
        tmp = sortie.with_suffix(".tmp.npz")
        np.savez(tmp, x=x.astype(np.float16), i=lot.index.to_numpy())
        tmp.replace(sortie)
    mesures = [decrire(x) | niveaux(x) for x in sons()]
    pd.DataFrame(mesures).to_parquet(PRIVE / "mesures.parquet")
    print(len(mesures), "fenêtres mesurées")


def sons():
    """Les sons lus par `mesurer`, dans l'ordre de `fenetres.parquet`."""
    for f in sorted((PRIVE / "sons").glob("[0-9]*[0-9].npz")):
        yield from np.load(f)["x"].astype(np.float32)


def commande_stock() -> None:
    """Embeddings déjà calculés des fenêtres choisies ; un fichier par paquet du stock."""
    import pyarrow.parquet as pq

    sys.path.insert(0, str(RACINE))
    from kit.core.config import config_path, load_config

    cfg = load_config(detecteur="Blanci")
    t = pd.read_parquet(PRIVE / "fenetres.parquet")
    voulus = set(t["window_id"])
    racine = Path(config_path(cfg, "embeddings")) / "perch_v2-bacpipe1.3.5" / "2023"
    (PRIVE / "stock").mkdir(exist_ok=True)
    for n, f in enumerate(sorted(racine.glob("*/*.parquet"))):
        sortie = PRIVE / "stock" / f"{n:03d}.npz"
        if sortie.exists():
            continue
        pf, ids, X = pq.ParquetFile(f), [], []
        for g in range(pf.num_row_groups):
            w = pf.read_row_group(g, columns=["window_id"]).column(0).to_pylist()
            ici = [i for i, v in enumerate(w) if v in voulus]
            if ici:
                emb = pf.read_row_group(g, columns=["emb"]).column(0).combine_chunks()
                v = emb.flatten().to_numpy(zero_copy_only=False).reshape(len(w), -1)
                ids += [w[i] for i in ici]
                X.append(v[ici].astype(np.float32))
        tmp = sortie.with_suffix(".tmp.npz")
        np.savez(tmp, ids=np.array(ids, str), X=np.concatenate(X) if X else np.zeros((0, 1536)))
        tmp.replace(sortie)
        print(f"{f.parent.name}/{f.name} : {len(ids)}", flush=True)
    z = [np.load(f) for f in sorted((PRIVE / "stock").glob("*.npz"))]
    X = pd.DataFrame(np.concatenate([a["X"] for a in z]), np.concatenate([a["ids"] for a in z]))
    X = X[~X.index.duplicated()].reindex(t["window_id"])
    if X.isna().any().any():
        raise SystemExit("fenêtres sans embedding dans le stock")
    np.save(PRIVE / "embeddings.npy", X.to_numpy(np.float32))
    print(X.shape)


# --- Familles de formes ---------------------------------------------------------------------------

FAMILLES = {
    "bouffee": "bouffée large et longue",
    "serie": "claquements en série",
    "claquement": "claquement bref isolé",
    "arche": "arche sifflée, de 1,5 à 5 kHz",
    "froissement": "froissement bref",
    "traits": "traits fins",
    "rien": "rien de net",
}


def famille(d) -> str:
    """Une seule forme par fenêtre : la première de la liste qui convient. Les seuils ont été fixés
    en regardant les images d'une fenêtre sur deux (rang pair) ; les parts publiées séparent cette
    moitié de l'autre, jamais regardée avant."""
    if d["coup_s"] >= 0.2:
        return "bouffee"
    if d["largeur"] >= 0.65 and d["fort_s"] < 0.12:
        return "serie" if d["n_coups"] >= 4 else "claquement"
    if d["arche_s"] >= 0.4:
        return "arche"
    if d["largeur"] >= 0.45 and d["fort_s"] >= 0.08:
        return "froissement"
    return "traits" if d["trait_s"] >= 0.5 else "rien"


def intervalle(oui: np.ndarray, blocs: np.ndarray, rng, n: int = 1000) -> tuple[float, float]:
    """Intervalle à 95 % d'une part, par tirage avec remise des blocs point d'écoute × mois."""
    _, b = np.unique(blocs, return_inverse=True)
    num, den = np.bincount(b, oui.astype(float)), np.bincount(b)
    w = rng.multinomial(len(den), np.ones(len(den)) / len(den), n)
    bas, haut = np.percentile(w @ num / np.maximum(w @ den, 1), [2.5, 97.5])
    return float(bas), float(haut)


def accord_voisins(X: np.ndarray, fam: np.ndarray, jour: np.ndarray, k: int = 5):
    """(part des `k` plus proches voisins de même famille, même part au hasard), pour des voisins
    d'un autre jour ou d'un autre point d'écoute : un même orage ne compte pas deux fois."""
    X = X / np.linalg.norm(X, axis=1, keepdims=True)
    c = X @ X.T
    autre = jour[:, None] != jour[None]
    c[~autre] = -np.inf
    v = np.argsort(-c, axis=1)[:, :k]
    meme = fam[:, None] == fam[None]
    hasard = np.where(autre, meme, 0).sum(axis=1) / autre.sum(axis=1)
    return (fam[v] == fam[:, None]).mean(axis=1), hasard


def hasard_des_voisins(X: np.ndarray, fam: np.ndarray, jour: np.ndarray, rng, n: int = 1000):
    """Par famille, la chance d'un accord au moins aussi fort si les familles étaient distribuées au
    hasard entre les fenêtres (`n` mélanges). Les fenêtres d'un même orage ne sont pas
    indépendantes : ces chances sont plutôt trop petites."""
    vrai = pd.Series(accord_voisins(X, fam, jour)[0]).groupby(fam).mean()
    fois = pd.Series(1.0, vrai.index)
    for _ in range(n):
        m = rng.permutation(fam)
        fois += pd.Series(accord_voisins(X, m, jour)[0]).groupby(m).mean() >= vrai - 1e-12
    return fois / (n + 1)


def grave_qui_traine(t: pd.DataFrame, queue_s: float = 0.18) -> pd.DataFrame:
    """Les fenêtres de la file des tirs où un grave traîne après le coup, comme dans la moitié des
    mélanges de tirs publics à 20 dB. Toutes les familles comptent, la bouffée d'abord : c'est la
    forme de la plupart des tirs publics forts. C'est une forme à écouter d'abord, pas un tir."""
    return t[(t["role"] == "tir") & (t["queue_s"] >= queue_s)]


def auc(a: np.ndarray, b: np.ndarray) -> float:
    """Chance qu'une valeur de `a` dépasse une valeur de `b`."""
    from scipy.stats import rankdata

    r = rankdata(np.concatenate([a, b]))[: len(a)].sum()
    return float((r - len(a) * (len(a) + 1) / 2) / len(a) / len(b))


def sons_publics_dans_nos_fonds(quoi: str, niveau: int):
    """(sons, sortie de Perch) : les mélanges de l'étude d'injection, refaits à l'identique."""
    sys.path.insert(0, str(RACINE / "scripts" / "injection_fond_guyane"))
    import inj_commun as I

    genre = "tir" if quoi == "tirs" else "cri"
    p = pd.read_parquet(INJECTION / f"plan_{quoi}.parquet")
    m = pd.read_parquet(INJECTION / "melanges.parquet")
    energie = pd.read_parquet(INJECTION / f"cibles_{quoi}.parquet")["energie"]
    sons, fonds = (np.load(INJECTION / n)["x"] for n in (f"cibles_{quoi}.npz", "fonds_audio.npz"))
    c, x, s = round(I.CONTEXTE_S * I.SR), [], []
    for jeu, g in p.groupby("jeu"):
        sortie = np.load(INJECTION / "melanges" / f"{quoi}_{jeu}_{niveau}.npz")
        s.append(sortie["tir"] if quoi == "tirs" else sortie["ateles"].max(axis=1))
        for r in g.itertuples():
            e_fond = I.energie_fond(fonds[r.fond][c:], SR, genre)
            gain = I.gain_pour(niveau, energie[r.cible], e_fond)
            x.append(I.melanger(fonds[r.fond], sons[r.cible], gain, c + round(r.debut_s * SR))[0])
    ecoute = (m["role"] == "ecoute").to_numpy()[p.sort_values("jeu", kind="stable")["fond"]]
    return [y for y, e in zip(x, ecoute, strict=True) if e], np.concatenate(s)[ecoute]


def origines_des_melanges(quoi: str) -> pd.DataFrame:
    """Jeu, son et séance de chaque mélange, dans l'ordre de `sons_publics_dans_nos_fonds`. Un même
    son sert plusieurs fois : il y a moins de sons que de mélanges. En savane, les trois armes ont
    été tirées dans les mêmes enregistrements : deux séances, une de près et une de loin."""
    p = pd.read_parquet(INJECTION / f"plan_{quoi}.parquet").sort_values("jeu", kind="stable")
    m = pd.read_parquet(INJECTION / "melanges.parquet")
    p = p[(m["role"] == "ecoute").to_numpy()[p["fond"]]]
    unite = pd.read_parquet(INJECTION / f"cibles_{quoi}.parquet")["unite"].astype(str)
    unite = unite.str.replace(r"^seance/.+/", "seance/", regex=True)
    return p.assign(unite=unite.to_numpy()[p["cible"]])[["jeu", "cible", "unite"]]


def parts_par_jeu(pu: pd.DataFrame, rng, n: int = 1000) -> pd.DataFrame:
    """Part de chaque forme parmi les mélanges : en tout, dans chaque jeu public, et intervalle à
    95 % par tirage avec remise des séances à l'intérieur de chaque jeu. Ce que l'intervalle ne dit
    pas, l'écart entre les jeux le montre."""
    lignes = []
    for (quoi, niveau), g in pu.groupby(["quoi", "niveau"]):
        jeux = [u for _, u in g.groupby("jeu")]
        poids = []
        for u in jeux:
            code = pd.factorize(u["unite"])[0]
            k = code.max() + 1
            w = rng.multinomial(k, np.ones(k) / k, n)[:, code].astype(float)
            poids.append(w / w.sum(axis=1, keepdims=True) * len(u) / len(g))
        W = np.hstack(poids)
        g = pd.concat(jeux)
        mesures = {cle: g["famille"] == cle for cle in FAMILLES}
        mesures["claquement ou série"] = g["famille"].isin(["claquement", "serie"])
        mesures["froissement ou bouffée"] = g["famille"].isin(["froissement", "bouffee"])
        mesures["queue d'au moins 0,18 s"] = g["queue_s"] >= 0.18
        for nom, oui in mesures.items():
            bas, haut = np.percentile(W @ oui.to_numpy(float), [2.5, 97.5])
            lignes.append({
                "quoi": quoi, "niveau": niveau, "forme": nom, "melanges": len(g),
                "sons": g["cible"].nunique(), "seances": g["unite"].nunique(),
                "part": oui.mean(), "bas": bas, "haut": haut,
                **{f"part_{j}": v for j, v in oui.groupby(g["jeu"]).mean().items()},
            })  # fmt: skip
    return pd.DataFrame(lignes)


def commande_publics() -> None:
    lots = []
    for quoi, niveau in (("tirs", 20), ("tirs", 30), ("kwata", 10), ("kwata", 20)):
        sons_, s = sons_publics_dans_nos_fonds(quoi, niveau)
        d = pd.DataFrame([decrire(x) for x in sons_])
        lots.append(d.assign(quoi=quoi, niveau=niveau, score=s))
        print(quoi, niveau, len(d), flush=True)
    pd.concat(lots, ignore_index=True).to_parquet(PRIVE / "publics.parquet")


def commande_pluie() -> None:
    """Sorties « pluie », « goutte », « vent », « insecte » de Perch, par fenêtre."""
    sys.path.insert(0, str(RACINE))
    from kit.core.config import config_path, load_config

    dossier = Path(config_path(load_config(detecteur="Blanci"), "logits")) / "perch_v2-bacpipe1.3.5"
    t = pd.read_parquet(PRIVE / "fenetres.parquet")
    voulus, cols = set(t["window_id"]), ["Rain", "Raindrop", "Wind", "Insect"]
    lots = []
    for f in sorted(dossier.glob("lot_*.parquet")):
        u = pd.read_parquet(f, columns=["window_id", *cols])
        lots.append(u[u["window_id"].isin(voulus)])
    u = pd.concat(lots).drop_duplicates("window_id").set_index("window_id")
    u.reindex(t["window_id"]).reset_index().to_parquet(PRIVE / "pluie.parquet")
    print(len(u), "fenêtres")


def tableau() -> pd.DataFrame:
    """Fenêtres, mesures, sorties « pluie » et famille, une ligne par fenêtre."""
    t = pd.read_parquet(PRIVE / "fenetres.parquet")
    u = pd.read_parquet(PRIVE / "pluie.parquet").drop(columns="window_id")
    t = pd.concat([t, pd.read_parquet(PRIVE / "mesures.parquet"), u], axis=1)
    t["famille"] = [famille(d) for d in t.to_dict("records")]
    t["moitie"] = np.where(t.index % 2 == 0, "regardée", "neuve")
    return t


def commande_bilan() -> None:
    rng, t = np.random.default_rng(GRAINE), tableau()
    X = np.load(PRIVE / "embeddings.npy")
    lignes, resume = [], []
    for projet in PROJETS:
        t_p, temoins = t[t["role"] == projet], t[t["role"] == f"temoin_{projet}"]
        bloc = (t_p["point"] + t_p["mois"]).to_numpy()
        jour = (t_p["point"] + t_p["jour"].astype(str)).to_numpy()
        v, h = accord_voisins(X[t_p.index], t_p["famille"].to_numpy(), jour)
        chance = hasard_des_voisins(
            X[t_p.index], t_p["famille"].to_numpy(), jour, np.random.default_rng(GRAINE)
        )
        for cle in FAMILLES:
            oui = (t_p["famille"] == cle).to_numpy()
            g = t_p[oui]
            if not len(g):
                continue
            bas, haut = intervalle(oui, bloc, rng)
            lignes.append({
                "projet": projet, "famille": cle, "n": len(g), "part": oui.mean(), "bas": bas,
                "haut": haut, "part_temoins": (temoins["famille"] == cle).mean(),
                **{f"part_{m}": (t_p.loc[t_p["moitie"] == m, "famille"] == cle).mean()
                   for m in ("regardée", "neuve")},
                **{f"n_{p}": int((g["point"] == p).sum()) for p in sorted(t_p["point"].unique())},
                "fort_s": g["fort_s"].median(), "trait_s": g["trait_s"].median(),
                "arche_s": g["arche_s"].median(), "n_coups": g["n_coups"].median(),
                "fort_tir_db": g["fort_tir_db"].median(), "fort_cri_db": g["fort_cri_db"].median(),
                "fond_cri_db": g["fond_cri_db"].median(), "queue_s": g["queue_s"].median(),
                "dans_fichier": g["dans_fichier"].median(),
                "dans_fichier_2": (g["dans_fichier"] > 1).mean(),
                "part_jour": g["part_jour"].mean(), "part_hasard": g["part_hasard"].mean(),
                "jours": (g["point"] + g["jour"].astype(str)).nunique(),
                "matin_5_8": g["heure"].between(5, 8).mean(),
                "jour_9_16": g["heure"].between(9, 16).mean(),
                "soir_17_19": g["heure"].between(17, 19).mean(),
                "auc_pluie": auc(g["Rain"].to_numpy(), temoins["Rain"].to_numpy()),
                "voisins": v[oui].mean(), "voisins_hasard": h[oui].mean(),
                "voisins_p": chance[cle],
            })  # fmt: skip
        for col in ("Rain", "Raindrop", "Wind", "Insect", "fond_tir_db", "fond_cri_db",
                    "fond_aigu_db", "fond_grave_db", "fort_tir_db", "fort_cri_db", "largeur",
                    "arche_s", "trait_s", "queue_s"):  # fmt: skip
            resume.append({
                "projet": projet, "mesure": col, "choisies": t_p[col].median(),
                "temoins": temoins[col].median(),
                "auc": auc(t_p[col].to_numpy(), temoins[col].to_numpy()),
            })  # fmt: skip
        sec = t_p["famille"].isin(["claquement", "serie"]).to_numpy()
        lignes.append({
            "projet": projet, "famille": "deux claquements réunis", "n": sec.sum(),
            "part": sec.mean(),
            **dict(zip(("bas", "haut"), intervalle(sec, bloc, rng), strict=True)),
            "part_temoins": temoins["famille"].isin(["claquement", "serie"]).mean(),
            **{f"q{q}_{c}": t_p.loc[sec, c].quantile(q / 100)
               for c in ("fort_s", "queue_s") for q in (10, 50, 90)},
        })  # fmt: skip
    pd.DataFrame(lignes).to_csv(PRIVE / "familles.csv", index=False)
    pd.DataFrame(resume).to_csv(PRIVE / "contre_temoins.csv", index=False)
    # Situé dans le temps et l'espace : ne quitte pas PRIVE.
    suivi = grave_qui_traine(t)
    cols = ["window_id", "path", "point", "jour", "heure", "offset_s", "instant_s", "queue_s",
            "fort_s", "famille", "score"]  # fmt: skip
    suivi[cols].to_csv(PRIVE / "tirs_a_ecouter_d_abord.csv", index=False, encoding="utf-8-sig")
    print("grave qui traîne :", len(suivi), suivi["famille"].value_counts().to_dict())
    if (PRIVE / "arches_vues.csv").exists():  # jugement à l'œil des planches de `arches`
        cle = pd.read_csv(PRIVE / "arches_cle.csv").merge(pd.read_csv(PRIVE / "arches_vues.csv"))
        nettes = t.index.isin(cle.loc[cle["arche_nette"], "ligne"])
        for role in ("kwata", "temoin_kwata"):
            ici = (t["role"] == role).to_numpy()
            oui, bloc = nettes[ici], (t["point"] + t["mois"]).to_numpy()[ici]
            bornes = np.round(intervalle(oui, bloc, np.random.default_rng(GRAINE)), 3)
            print(f"arches nettes, {role} : {oui.sum()} sur {len(oui)}, {bornes}")
    pu = pd.read_parquet(PRIVE / "publics.parquet")
    pu["famille"] = [famille(d) for d in pu.to_dict("records")]
    pu.groupby(["quoi", "niveau"])["famille"].value_counts(normalize=True).unstack().to_csv(
        PRIVE / "publics_familles.csv"
    )
    lots = []
    for quoi, g in pu.groupby("quoi"):
        o = origines_des_melanges(quoi)
        for _, u in g.groupby("niveau"):
            lots.append(pd.concat([u.reset_index(drop=True), o.reset_index(drop=True)], axis=1))
            assert len(u) == len(o), "publics.parquet ne suit plus le plan des mélanges"
    parts_par_jeu(pd.concat(lots), np.random.default_rng(GRAINE)).to_csv(
        PRIVE / "publics_par_jeu.csv", index=False
    )
    # Les mêmes mesures sur les sons publics, tous puis ceux que Perch note comme les fenêtres
    # choisies (au moins la plus basse note choisie du projet).
    bas = {"tirs": "tir", "kwata": "kwata"}
    bas = {q: t.loc[t["role"] == r, "score"].min() for q, r in bas.items()}
    hauts = pu[pu["score"] >= pu["quoi"].map(bas)]
    pd.concat({
        nom: u.groupby(["quoi", "niveau"]).agg(
            n=("fort_s", "size"), fort_10=("fort_s", lambda x: x.quantile(0.1)),
            fort_50=("fort_s", "median"), queue_10=("queue_s", lambda x: x.quantile(0.1)),
            queue_50=("queue_s", "median"),
            claquements=("famille", lambda x: x.isin(["claquement", "serie"]).mean()))
        for nom, u in (("tous", pu), ("bien notés", hauts))
    }, names=["lot"]).to_csv(PRIVE / "publics_durees.csv")  # fmt: skip
    pd.set_option("display.width", 200, "display.max_columns", 60)
    publics = ("publics_familles", "publics_par_jeu", "publics_durees")
    for f in ("familles", "contre_temoins", *publics):
        u = pd.read_csv(PRIVE / f"{f}.csv").round(3)
        print((u.T if f == "familles" else u).to_string())


# --- Trente extraits à faire écouter --------------------------------------------------------------

TIRAGE = 30
EXTRAIT_S = 15.0


def partager(effectifs: dict, total: int) -> dict:
    """Autant d'extraits par strate, sans dépasser ce qu'elle contient ; le reste va aux strates les
    plus nombreuses."""
    parts = dict.fromkeys(effectifs, 0)
    ordre = sorted(effectifs, key=lambda c: (-effectifs[c], c))
    while sum(parts.values()) < total:
        libres = [c for c in ordre if parts[c] < effectifs[c]]
        if not libres:
            break
        for c in libres[: total - sum(parts.values())]:
            parts[c] += 1
    return parts


def tirer(t: pd.DataFrame, parts: dict, rng: np.random.Generator) -> pd.DataFrame:
    """Dans chaque strate (projet, famille), au hasard : les points d'écoute à tour de rôle, jamais
    deux fois le même jour au même point ni le même enregistrement. Ordre final mélangé."""
    pris, jours, lignes = set(), set(), []
    for cle, n in parts.items():
        g = t[(t["role"] == cle[0]) & (t["famille"] == cle[1])]
        g = g.iloc[rng.permutation(len(g))]
        g = g.assign(tour=g.groupby("point").cumcount(), hasard=rng.random(len(g)))
        faits = 0
        for r in g.sort_values(["tour", "hasard"]).itertuples():
            if faits == n:
                break
            if r.recording_id in pris or (r.point, r.jour) in jours:
                continue
            pris.add(r.recording_id)
            jours.add((r.point, r.jour))
            lignes.append(r.Index)
            faits += 1
    out = t.loc[rng.permutation(lignes)].reset_index(drop=True)
    out.insert(0, "numero", np.arange(1, len(out) + 1))
    return out


def commande_tirage() -> None:
    """Trente sons numérotés et une feuille de réponse sans famille, score, lieu ni projet ; la clé
    est à part."""
    import soundfile as sf

    sys.path.insert(0, str(RACINE))
    from kit.core.config import load_config

    t, rng = tableau(), np.random.default_rng(GRAINE)
    t = t[t["role"].isin(PROJETS)]
    effectifs, parts = t.groupby(["role", "famille"]).size(), {}
    for projet in PROJETS:
        # « rien de net » n'a pas de forme à nommer : il n'est pas tiré
        ici = {(projet, f): int(n) for f, n in effectifs[projet].items() if f != "rien"}
        parts |= partager(ici, TIRAGE // len(PROJETS))
    c = tirer(t, parts, rng)
    c["strate_n"] = [int(effectifs[r.role, r.famille]) for r in c.itertuples()]
    c["debut_s"] = (c["offset_s"] - 5.0).clip(0, 120.0 - EXTRAIT_S)
    dossier, cfg = PRIVE / "ecoute", load_config(detecteur="Blanci")
    dossier.mkdir(exist_ok=True)
    for r in c.itertuples():
        x = lire(cfg, r, r.debut_s, EXTRAIT_S)
        sf.write(dossier / f"E{r.numero:02d}.wav", np.clip(x, -1, 1), SR, subtype="PCM_16")
    feuille = pd.DataFrame({
        "extrait": [f"E{n:02d}" for n in c["numero"]],
        "regarder_de_s": (c["offset_s"] - c["debut_s"]).round(1),
        "regarder_a_s": (c["offset_s"] - c["debut_s"] + FENETRE_S).round(1),
        "ce_que_j_entends": "", "sur_ou_incertain": "", "autres_sons": "",
    })  # fmt: skip
    feuille.to_csv(dossier / "feuille.csv", index=False, encoding="utf-8-sig")
    cle = ["numero", "role", "famille", "strate_n", "recording_id", "path", "channel", "point",
           "jour", "heure", "offset_s", "debut_s", "score"]  # fmt: skip
    c[cle].to_csv(PRIVE / "cle_des_30_extraits.csv", index=False, encoding="utf-8-sig")
    print(c.groupby(["role", "famille"]).agg(tires=("numero", "size"), sur=("strate_n", "first")))


def commande_galerie() -> None:
    """Une planche d'images de nos sons par projet et par famille, dans PRIVE seulement."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    t, x = tableau(), list(sons())
    (PRIVE / "galerie").mkdir(exist_ok=True)
    for (projet, cle), g in t[t["role"].isin(PROJETS)].groupby(["role", "famille"]):
        g = g.sample(min(len(g), 24), random_state=GRAINE)
        rangs = -(-len(g) // 6)
        fig, axes = plt.subplots(
            rangs, 6, figsize=(18, 2.5 * rangs + 0.5), squeeze=False, layout="constrained"
        )
        for ax in axes.flat[len(g) :]:
            ax.axis("off")
        for ax, r in zip(axes.flat, g.itertuples(), strict=False):
            dessiner(ax, x[r.Index], -CONTEXTE_S)
            ax.set_xlim(0, FENETRE_S)
            ax.set_title(f"{r.Index} {r.point} {r.heure} h score {r.score:.1f}", fontsize=8)
        fig.suptitle(f"{projet} : {FAMILLES[cle]} (personne n'a écouté)")
        fig.savefig(PRIVE / "galerie" / f"{projet}_{cle}.png", dpi=75)
        plt.close(fig)


def commande_arches() -> None:
    """Toutes les fenêtres de la famille « arche » du kwata, choisies et témoins mêlées, sous un
    simple numéro : pour compter à l'œil, sans savoir laquelle est laquelle, les arches nettes."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    sys.path.insert(0, str(RACINE))
    from kit.core.config import load_config

    t, cfg = tableau(), load_config(detecteur="Blanci")
    t = t[t["role"].isin(["kwata", "temoin_kwata"]) & (t["famille"] == "arche")]
    t = t.sample(frac=1, random_state=GRAINE)
    for p in range(0, len(t), 28):
        fig, axes = plt.subplots(4, 7, figsize=(21, 11), layout="constrained")
        for ax in axes.flat:
            ax.axis("off")
        for k, (ax, r) in enumerate(zip(axes.flat, t.iloc[p : p + 28].itertuples(), strict=False)):
            ax.axis("on")
            dessiner(ax, lire(cfg, r, r.offset_s, FENETRE_S), 0.0)
            ax.set_title(f"n° {p + k + 1}", fontsize=10)
        fig.savefig(PRIVE / "galerie" / f"arches_melangees_{p // 28 + 1}.png", dpi=75)
        plt.close(fig)
    cle = t[["role", "recording_id", "offset_s", "arche_s"]].assign(numero=range(1, len(t) + 1))
    cle.to_csv(PRIVE / "arches_cle.csv", index_label="ligne", encoding="utf-8-sig")
    print(t["role"].value_counts().to_dict())


def dessiner(ax, x: np.ndarray, debut_s: float, haut: float = 10_000) -> None:
    from scipy.signal import spectrogram

    f, t, p = spectrogram(x, SR, window="hann", nperseg=1024, noverlap=768, scaling="spectrum")
    db = 10 * np.log10(p[f <= haut] + 1e-14)
    repere = np.median(db)
    ax.imshow(db, origin="lower", aspect="auto", cmap="gray_r", vmin=repere, vmax=repere + 45,
              extent=(debut_s + t[0], debut_s + t[-1], 0, haut / 1000))  # fmt: skip


# --- Sons de synthèse de la page publique ---------------------------------------------------------


def bruit(rng, bas: float, haut: float, db: float, duree_s: float = FENETRE_S) -> np.ndarray:
    """Bruit de la bande, à `db` sous le maximum (niveau efficace)."""
    n = round(duree_s * SR)
    f = np.fft.rfftfreq(n, 1 / SR)
    z = rng.normal(size=len(f)) + 1j * rng.normal(size=len(f))
    y = np.fft.irfft(z * ((f >= bas) & (f <= haut)), n)
    return y / y.std() * 10 ** (db / 20)


def poser(y: np.ndarray, son: np.ndarray, t: float) -> None:
    a = round(t * SR)
    son = son[: len(y) - a]
    y[a : a + len(son)] += son


def choc(rng, montee_s: float, chute_s: float, bas: float, haut: float, db: float) -> np.ndarray:
    """Bruit qui monte d'un coup puis s'éteint ; `db` : niveau au plus fort."""
    d = montee_s + 7 * chute_s
    t = np.arange(round(d * SR)) / SR
    y = bruit(rng, bas, haut, db, d)[: len(t)]
    return y * np.minimum(t / montee_s, 1) * np.exp(-np.maximum(t - montee_s, 0) / chute_s)


def glissade(points: list[tuple[float, float]], db: float, sons: int = 1) -> np.ndarray:
    """Sifflement qui suit les (instant, hauteur en Hz), avec `sons` harmoniques."""
    t = np.arange(round(points[-1][0] * SR)) / SR
    phase = 2 * np.pi * np.cumsum(np.interp(t, *zip(*points, strict=True))) / SR
    y = sum(np.sin(k * phase) / k for k in range(1, sons + 1))
    bord = np.minimum(1, np.minimum(t, t[-1] - t) / 0.02)
    return y * bord * 10 ** (db / 20)


def synthese() -> dict[str, np.ndarray]:
    """Les huit sons de la page : inventés d'après les formes mesurées, aucun n'est enregistré."""
    rng = np.random.default_rng(GRAINE)
    calme = lambda: bruit(rng, 60, 12_000, -62) + bruit(rng, 6500, 8000, -54)  # noqa: E731
    pluie = lambda: bruit(rng, 200, 9000, -40) + bruit(rng, 400, 2500, -38)  # noqa: E731
    s = {nom: pluie() if nom in ("claquement", "serie") else calme() for nom in TITRES}
    poser(s["tir"], choc(rng, 0.003, 0.03, 100, 7000, -12), 1.5)
    poser(s["tir"], choc(rng, 0.005, 0.22, 80, 900, -18), 1.5)
    poser(s["claquement"], choc(rng, 0.002, 0.008, 80, 12_000, -8), 2.2)
    for t in (0.4, 0.9, 1.05, 1.9, 2.6, 3.3, 3.45, 4.2):
        poser(s["serie"], choc(rng, 0.002, 0.007, 80, 12_000, rng.uniform(-16, -8)), t)
    for t, d in ((0.8, 0.12), (1.3, 0.2), (3.0, 0.25)):
        poser(s["bouffee"], choc(rng, 0.15, d, 50, 11_000, -12), t)
        poser(s["bouffee"], choc(rng, 0.15, d * 1.5, 50, 600, -4), t)
    hauteurs = [(0, 700), (0.2, 1500), (0.4, 750), (0.6, 1450), (0.8, 700), (1.0, 1350), (1.2, 650)]
    poser(s["hennissement"], glissade(hauteurs, -22, 4), 1.7)
    for t, db in ((0.6, -18), (3.2, -24)):
        for decale in (0.0, 0.33):
            forme = [(0, 1600), (0.06, 3600), (0.2, 4700), (0.3, 5000), (0.45, 4200), (0.6, 1700)]
            poser(s["arche"], glissade(forme, db), t + decale)
    for t, db in ((1.4, -30), (3.7, -34)):
        poser(s["froissement"], choc(rng, 0.03, 0.05, 1000, 11_000, db), t)
    for t in (0.5, 1.6, 2.7, 3.8):
        poser(s["traits"], glissade([(0, 1150), (0.25, 1050)], -42, 3), t)
    return s


TITRES = {
    "tir": "Repère : tir dessiné\ncoup, puis grave qui traîne",
    "claquement": "Claquement bref isolé\ndans un souffle continu",
    "serie": "Claquements en série\ndans un souffle continu",
    "bouffee": "Bouffées larges\net longues",
    "hennissement": "Repère : hennissement\ndessiné, d'atèle de Geoffroy",
    "arche": "Arches sifflées\nde 1,5 à 5 kHz",
    "froissement": "Froissements brefs",
    "traits": "Traits fins répétés",
}


def commande_images() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 4, figsize=(11, 5.4), sharex=True, sharey=True,
                             layout="constrained")  # fmt: skip
    for ax, (nom, x) in zip(axes.flat, synthese().items(), strict=True):
        dessiner(ax, x, 0.0)
        ax.set(xlim=(0, FENETRE_S), ylim=(0, 10), yticks=range(0, 11, 2))
        ax.set_title(TITRES[nom], loc="left", fontsize=10.5, fontweight="bold")
        ax.text(0.02, 0.97, "son de synthèse", va="top", fontsize=8, transform=ax.transAxes,
                bbox={"fc": "white", "ec": "none", "pad": 1.5})  # fmt: skip
    for ax in axes[1]:
        ax.set_xlabel("secondes")
    axes[0, 0].set_ylabel("File des tirs\nfréquence (kHz)")
    axes[1, 0].set_ylabel("File du kwata\nfréquence (kHz)")
    GUIDE.mkdir(parents=True, exist_ok=True)
    fig.savefig(GUIDE / "formes.png", dpi=120, facecolor="white")
    plt.close(fig)


def commande_ecouter(nom: str) -> int:
    sys.path.insert(0, str(Path(__file__).parent))
    from pluie import jouer

    s = synthese()
    if nom not in s:
        print(f"« {nom} » inconnu. Possible : {', '.join(s)}")
        return 2
    print("Son de synthèse, pas un enregistrement.")
    jouer(0.3 * s[nom] / np.abs(s[nom]).max(), SR)
    return 0


COMMANDES = {
    "choisir": commande_choisir,
    "stock": commande_stock,
    "pluie": commande_pluie,
    "publics": commande_publics,
    "bilan": commande_bilan,
    "galerie": commande_galerie,
    "tirage": commande_tirage,
    "arches": commande_arches,
    "images": commande_images,
}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("quoi", choices=list(COMMANDES) + ["mesurer", "ecouter"])
    p.add_argument("nom", nargs="?", default="")
    p.add_argument("--minutes", type=float, default=8.0)
    a = p.parse_args(argv)
    if a.quoi == "ecouter":
        return commande_ecouter(a.nom)
    if a.quoi == "mesurer":
        commande_mesurer(a.minutes)
    else:
        COMMANDES[a.quoi]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
