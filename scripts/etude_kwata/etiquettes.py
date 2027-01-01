"""Volet 2 : l'étiquette posée sur le fichier entier. Combien de fenêtres dites positives n'ont
aucun cri plausible, et qu'est-ce que cela change à l'apprentissage et à l'AP ?

Aucune étiquette n'est inventée : « plausible » est une hypothèse de calcul, jamais une écoute.

- signal : la fenêtre a au moins 0,3 s continue où l'énergie de 300 à 5 300 Hz dépasse de 6 dB
  (large) ou de 12 dB (strict) le fond du fichier (son centile 20) ;
- mélange : si les fenêtres sans cri d'un fichier positif se comportent comme celles des
  fichiers négatifs, la part p de fenêtres avec cri vérifie, à tout seuil,
  p >= (F+ - F-) / (1 - F-), F+ et F- étant les parts au-dessus du seuil (Blanchard, Lee et
  Scott 2010, « Semi-supervised novelty detection », JMLR 11). Elle se calcule sur l'évènement
  d'énergie comme sur le logit Ateles de Perch, jeu par jeu. Borne basse seulement si
  l'hypothèse tient ; or Perch a appris ces sons mêmes, étiquetés eux aussi par fichier entier :
  son logit peut monter sur le décor d'un fichier positif, et la borne serait alors trop haute.

    uv run --no-sync python scripts/etude_kwata/etiquettes.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import soundfile as sf
from commun import GRAINE, SORTIE, ap, fenetres_perch, fmt, intervalle, logistique, tirages_groupes
from scipy.signal import butter, sosfilt

TRAME_S = 0.05
CRI_MIN_S = 0.3  # sous la durée du cri le plus court publié (0,4 s, A. geoffroyi)
SEUILS_DB = (6.0, 12.0)
NEG_MAX = 40  # fenêtres d'apprentissage gardées par fichier négatif (sons de 2 à 44 min)


def niveau_bande(chemin: str, bas: float = 300.0, haut: float = 5300.0) -> np.ndarray:
    """Énergie de la bande du cri, en dB, par trames de 50 ms (piste 0), lue par blocs."""
    with sf.SoundFile(chemin) as f:
        sr, n = f.samplerate, round(f.samplerate * TRAME_S)
        sos = butter(4, [bas, min(haut, 0.45 * sr)], "bandpass", fs=sr, output="sos")
        zi, out = np.zeros((sos.shape[0], 2)), []
        for bloc in f.blocks(blocksize=n * 400, dtype="float32", always_2d=True):
            y, zi = sosfilt(sos, bloc[:, 0], zi=zi)
            k = len(y) // n
            if k:
                out.append((y[: k * n].reshape(k, n) ** 2).mean(1))
    return 10 * np.log10(np.concatenate(out) + 1e-12)


def evenement_continu(niveau: np.ndarray, seuil: float) -> np.ndarray:
    """Trames qui appartiennent à une suite d'au moins `CRI_MIN_S` au-dessus de `seuil`."""
    haut = np.concatenate([[False], niveau > seuil, [False]])
    bords = np.flatnonzero(np.diff(haut.astype(int)))
    out = np.zeros(len(niveau), dtype=bool)
    for a, b in zip(bords[::2], bords[1::2], strict=True):
        if (b - a) * TRAME_S >= CRI_MIN_S - 1e-9:
            out[a:b] = True
    return out


def mesurer(chemin: str, debuts: np.ndarray, duree: float = 5.0) -> pd.DataFrame:
    """Par fenêtre : plus haut niveau au-dessus du fond, et « évènement » à chaque seuil."""
    n = niveau_bande(chemin)
    fond = np.percentile(n, 20)
    ev = {s: evenement_continu(n, fond + s) for s in SEUILS_DB}
    lignes = []
    for o in debuts:
        i = slice(int(o / TRAME_S), max(int(o / TRAME_S) + 1, int((o + duree) / TRAME_S)))
        bout = n[i] if len(n[i]) else n[-1:]
        lignes.append([bout.max() - fond] + [
            ev[s][i].sum() * TRAME_S >= CRI_MIN_S - 1e-9 for s in SEUILS_DB])  # fmt: skip
    return pd.DataFrame(lignes, columns=["exces_db", "ev6", "ev12"])


def mesures(w: pd.DataFrame, chemins: pd.Series) -> pd.DataFrame:
    """`mesurer` pour toutes les fenêtres, gardé dans `mesures.parquet` (8 h d'audio à relire)."""
    garde = SORTIE / "mesures.parquet"
    faites = pd.read_parquet(garde) if garde.exists() else pd.DataFrame({"fid": []})
    lots = [faites]
    for f, g in w[~w["fid"].isin(faites["fid"])].groupby("fid"):
        m = mesurer(chemins[f], g["offset_s"].to_numpy())
        lots.append(m.assign(fid=f, offset_s=g["offset_s"].to_numpy()))
    if len(lots) > 1:
        faites = pd.concat([x for x in lots if len(x)], ignore_index=True)
        faites.to_parquet(garde)
    out = w[["fid", "offset_s"]].merge(faites, on=["fid", "offset_s"], how="left", validate="1:1")
    return out[["exces_db", "ev6", "ev12"]].set_index(w.index)


def borne_melange(pos: np.ndarray, neg: np.ndarray) -> float:
    """Plus haute borne basse de la part de fenêtres avec cri, aux seuils des centiles 50 à 95
    des négatives (au-delà, trop peu de fenêtres négatives)."""
    return max(0.0, max(
        ((pos > s).mean() - (neg > s).mean()) / (1 - (neg > s).mean())
        for s in np.quantile(neg, np.arange(0.5, 0.96, 0.05))))  # fmt: skip


def borne_evenement(pos: np.ndarray, neg: np.ndarray) -> float:
    """La même borne pour un indicateur vrai ou faux (évènement d'énergie) : part minimale des
    fenêtres positives qui ont un cri, 0 si les négatives en déclenchent autant."""
    fp, fn = np.mean(pos), np.mean(neg)
    return max(0.0, float((fp - fn) / (1 - fn))) if fn < 1 else 0.0


def variantes(w: pd.DataFrame, rng: np.random.Generator) -> dict[str, tuple[np.ndarray, bool]]:
    """{hypothèse : (rangs des fenêtres positives apprises, un fichier = un poids)}."""
    pos = w[w["y"] == 1]
    meilleure = lambda col: pos.groupby("fid")[col].idxmax().to_numpy()  # noqa: E731
    strict = np.union1d(pos.index[pos["ev12"]], meilleure("exces_db"))
    v = {
        "toutes, une fenêtre = un poids (le kit)": (pos.index.to_numpy(), False),
        "toutes, un fichier = un poids": (pos.index.to_numpy(), True),
        "évènement de 12 dB (ou la plus forte)": (strict, True),
        "la plus forte du fichier": (meilleure("exces_db"), True),
        "le plus haut logit Ateles du fichier": (meilleure("logit"), True),
    }
    for k in range(10):
        hasard = pos.assign(h=rng.random(len(pos))).groupby("fid")["h"].idxmax().to_numpy()
        v[f"une au hasard #{k}"] = (hasard, True)
    return v


def scores_hors_jeu(w, X, positives, par_fichier, c=None):
    """Scores de chaque jeu (iNaturalist, Tierstimmenarchiv) par la logistique apprise sans lui ;
    les autres jeux, sans positif, restent toujours à l'apprentissage."""
    s, cs = np.full(len(w), np.nan), {}
    for jeu in ("inaturalist", "tierstimmenarchiv"):
        i = np.concatenate([positives, w.index[(w["y"] == 0) & w["neg_appris"]]])
        i = i[(w["jeu"].to_numpy() != jeu)[i]]
        a = w.loc[i]
        poids = 1 / a.groupby("fid")["fid"].transform("size") if par_fichier else None
        m, cs[jeu] = logistique(X[i], a["y"], a["groupe"], poids, None if c is None else c[jeu])
        test = (w["jeu"] == jeu).to_numpy()
        s[test] = m.decision_function(X[test])
    return s, cs


def main() -> None:
    t = pd.read_csv(SORTIE / "fichiers.csv", low_memory=False)
    w, X = fenetres_perch(t)
    chemins = t.set_index("fid")["chemin"]
    w = pd.concat([w, mesures(w, chemins)], axis=1)
    rng = np.random.default_rng(GRAINE)
    tirage = pd.Series(rng.random(len(w)), index=w.index).groupby(w["fid"]).rank()
    w["neg_appris"] = tirage <= NEG_MAX
    w.to_parquet(SORTIE / "fenetres_perch.parquet")

    print("== Part des fenêtres de 5 s sans évènement plausible")
    lignes = []
    groupes = {"positifs iNat": (w.y == 1) & (w.jeu == "inaturalist"),
               "positifs zoo": (w.y == 1) & (w.jeu == "tierstimmenarchiv"),
               "positifs": w.y == 1, "négatifs": w.y == 0}  # fmt: skip
    for nom, lesquelles in groupes.items():
        g = w[lesquelles]
        par_f = g.groupby("fid")[["ev6", "ev12"]].mean()
        ligne = {"": nom, "fichiers": len(par_f), "fenêtres": len(g)}
        for c, s in (("ev6", "6 dB"), ("ev12", "12 dB")):
            avec = g["fid"].isin(par_f.index[par_f[c] > 0])
            ligne[f"sans {s}"] = 1 - g[c].mean()
            ligne[f"sans {s}, moyenne des fichiers"] = 1 - par_f[c].mean()
            ligne[f"fichiers sans rien à {s}"] = int((par_f[c] == 0).sum())
            ligne[f"sans {s}, fichiers qui en ont"] = 1 - g.loc[avec, c].mean()
        lignes.append(ligne)
    print(pd.DataFrame(lignes).round(3).set_index("").T.to_string())
    for jeu in ("inaturalist", "tierstimmenarchiv", "tous jeux"):
        g = w if jeu == "tous jeux" else w[w["jeu"] == jeu]
        for ev in ("ev6", "ev12"):
            f = lambda y, s: borne_evenement(s[y == 1], s[y == 0]) if 0 < y.mean() < 1 else np.nan  # noqa: E731
            y, s = g["y"].to_numpy(), g[ev].to_numpy(float)
            lo, hi = intervalle(f, y, s, g["groupe"].to_numpy(), 500)
            print(f"borne de mélange, évènement {ev}, {jeu} : au moins {fmt(f(y, s))} [{fmt(lo)} "
                  f"; {fmt(hi)}] des fenêtres positives ont un cri (F+ {fmt(s[y == 1].mean(), 3)}, "
                  f"F- {fmt(s[y == 0].mean(), 3)})")  # fmt: skip
    for jeu in ("inaturalist", "tierstimmenarchiv"):
        g = w[w["jeu"] == jeu].reset_index(drop=True)
        f = lambda y, s: borne_melange(s[y == 1], s[y == 0]) if 0 < y.mean() < 1 else np.nan  # noqa: E731
        y, s = g["y"].to_numpy(), g["logit"].to_numpy()
        lo, hi = intervalle(f, y, s, g["groupe"].to_numpy(), 500)
        print(f"borne de mélange, logit Ateles, {jeu} : au moins {fmt(f(y, s))} [{fmt(lo)} ; "
              f"{fmt(hi)}] des fenêtres positives ont un cri")  # fmt: skip

    print("\n== Apprentissage sous chaque hypothèse, jeu tenu à l'écart (AP par fichier)")
    res, c_hasard, n_app = {}, None, {}
    for nom, (rangs, par_fichier) in variantes(w, rng).items():
        au_hasard = nom.startswith("une au hasard")
        s, c = scores_hors_jeu(w, X, rangs, par_fichier, c_hasard if au_hasard else None)
        if au_hasard and c_hasard is None:
            c_hasard = c
        res[nom], n_app[nom] = s, len(rangs)
        if not au_hasard:
            print(nom, "C =", c, flush=True)
    scores = w[["fid", "jeu", "groupe", "y", "ev6", "ev12", "logit"]].assign(**res)
    scores.to_parquet(SORTIE / "scores_etiquettes.parquet")
    hasards = [n for n in res if n.startswith("une au hasard")]
    ref = "toutes, un fichier = un poids"
    lignes = []
    for jeu in ("inaturalist", "tierstimmenarchiv"):
        g = scores[scores["jeu"] == jeu]
        f = g.groupby("fid").agg({"y": "max", "groupe": "first", **dict.fromkeys(res, "max")})
        y = f["y"].to_numpy()
        tirs = tirages_groupes(f["groupe"].to_numpy(), 1000, np.random.default_rng(GRAINE))
        for nom in [n for n in res if n not in hasards]:
            a, b = f[nom].to_numpy(), f[ref].to_numpy()
            d = np.array([ap(y[i], a[i]) - ap(y[i], b[i]) for i in tirs])
            lo, hi = np.nanquantile(d, [0.025, 0.975])
            lignes.append((jeu, nom, n_app[nom], ap(y, a), ap(y, a) - ap(y, b), lo, hi))
        aps = [ap(y, f[n].to_numpy()) for n in hasards]
        lignes.append((jeu, "une au hasard (10 tirages : moyenne, étendue)", n_app[hasards[0]],
                       np.mean(aps), np.mean(aps) - ap(y, f[ref]), min(aps), max(aps)))  # fmt: skip
    r = pd.DataFrame(lignes, columns=["jeu", "hypothèse", "positives apprises", "AP",
                                      "écart à « toutes, un fichier »", "bas", "haut"])  # fmt: skip
    print(r.round(3).to_string())
    print(r.groupby("hypothèse", sort=False)["AP"].mean().round(3).to_string())
    r.to_csv(SORTIE / "etiquettes.csv", index=False)

    print("\n== AP par fenêtre selon ce qu'on tient pour positif (même tête, même scores)")
    for jeu in ("inaturalist", "tierstimmenarchiv"):
        g = scores[scores["jeu"] == jeu]
        for score in (ref, "logit"):
            s = g[score].to_numpy()
            tout = ap(g["y"], s)
            o = {}
            for ev in ("ev6", "ev12"):
                vrai = (g["y"] == 1) & g[ev]
                hors = (g["y"] == 1) & ~g[ev]
                o[ev] = (ap(vrai, s), ap(vrai[~hors], s[~hors.to_numpy()]), hors.mean())
            print(f"{jeu} | {score} | toutes positives {fmt(tout)} | " + " | ".join(
                f"{ev} : sans évènement = négatives {fmt(a)}, = écartées {fmt(b)}"
                for ev, (a, b, _) in o.items()))  # fmt: skip


if __name__ == "__main__":
    main()
