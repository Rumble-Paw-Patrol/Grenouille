"""Distances de détection, poids des hypothèses, fourchette, confrontation, effectif de l'essai.

    uv run --no-sync python scripts/portee_detecteurs/portee_calculer.py   (5 minutes environ)

Sorties : `rapports/swarm-janvier/portee-detecteurs/*.csv` et `portee.png` à côté du script.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import portee_mesurer as P  # fixe aussi le chemin de inj_commun
import portee_modele as M
from portee_mesurer import SORTIE, I

D = np.geomspace(10, 10_000, 121)
GAIN_DB = 6.0  # piste 0, en-tête de six fichiers, deux par point d'écoute
TIRAGES = 2000
DEBITS = (1.0, 10.0)
KS = {"tirs": (0, 8, 16, 32, 48, 64), "kwata": (0, 4, 12)}
NIVEAUX = {"tirs": (0, 10, 20, 30, 40), "kwata": (0, 10, 20, 30)}
GENRE = {"tirs": "tir", "kwata": "cri"}
CENTRE = {
    "tirs": M.Hypotheses(source_db=155, perte_fixe_db=8),
    "kwata": M.Hypotheses(source_db=95, perte_fixe_db=3),
}
# (champ ou champs, défavorable, favorable)
BORNES = {
    "tirs": {
        "source_db": (145, 161),
        "duree_ms": (0.3, 1.0),
        "a0": (0.030, 0.010),
        "perte_fixe_db": (16, 0),
        "micro_db": (4, -4),
        "air": ((32, 60), (24, 95)),
    },
    "kwata": {
        "source_db": (85, 105),
        "a0": (0.030, 0.010),
        "perte_fixe_db": (8, 0),
        "micro_db": (4, -4),
        "air": ((32, 60), (24, 95)),
    },
}
NOMS = {
    "source_db": "Niveau à 1 m",
    "duree_ms": "Durée de l'onde",
    "a0": "Perte de la forêt",
    "perte_fixe_db": "Sol et échos",
    "micro_db": "Étalonnage du micro",
    "air": "Air",
}


def changer(h: M.Hypotheses, champ: str, v) -> M.Hypotheses:
    if champ == "air":
        return replace(h, temperature=v[0], humidite=v[1])
    return replace(h, **{champ: v})


def scores(quoi: str) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """(couples, scores couple × k × niveau, score du fond seul). Le son entier (k = 0) vient de
    l'étude précédente, sauf à 40 dB."""
    p = pd.read_parquet(SORTIE / f"couples_{quoi}.parquet")
    dossier = I.SORTIE / "melanges"

    def ancien(nom: str) -> np.ndarray:
        with np.load(dossier / f"{quoi}_{nom}.npz") as z:
            return z["tir"] if quoi == "tirs" else z["ateles"].max(axis=1)

    s = np.full((len(p), len(KS[quoi]), len(NIVEAUX[quoi])), np.nan)
    for i, k in enumerate(KS[quoi]):
        for j, r in enumerate(NIVEAUX[quoi]):
            f = SORTIE / "melanges" / f"{quoi}_k{k}_r{r}.npz"
            if f.exists():
                with np.load(f) as z:
                    s[:, i, j] = z["score"]
            elif k == 0:
                for jeu, g in p.groupby("jeu"):
                    s[g.index, i, j] = ancien(f"{jeu}_{r}")[g["rang"]]
            else:
                raise SystemExit(f"mélange manquant : {f.name}")
    seuls = ancien("tous_aucun")
    if quoi == "tirs":
        seul = seuls[p["fond"]]
    else:
        ordre = pd.read_parquet(I.SORTIE / f"plan_{quoi}.parquet")["fond"].unique()
        seul = seuls[pd.Series(range(len(ordre)), ordre).loc[p["fond"]].to_numpy()]
    return p, s, seul


def reference(quoi: str) -> tuple[dict[float, float], np.ndarray]:
    """(seuil par débit, niveaux du fond en dB SPL) sur les 30 h de fond de référence."""
    ids = pd.read_parquet(I.SORTIE / "reference.parquet")["recording_id"]
    with np.load(I.SORTIE / "reference_stock.npz") as z:
        ici = np.isin(z["recording_id"], ids.to_numpy(str))
        s = z["tir" if quoi == "tirs" else "kwata"][ici]
    fond = []
    for r in ids:
        with np.load(I.SORTIE / "audio" / f"{r}.npz") as z:
            fond.append(z[f"fond_{GENRE[quoi]}"])
    fond = np.concatenate(fond)
    return {d: I.seuil(s, d) for d in DEBITS}, M.fond_spl(fond[np.isfinite(fond)], GAIN_DB)


def table(s: np.ndarray, seul: np.ndarray, jeux: np.ndarray, seuil: float, w=None) -> np.ndarray:
    """Part retrouvée k × niveau, jeux à poids égal, nette des fenêtres que le fond seul
    déclenche ; une colonne de zéros est ajoutée 10 dB sous le plus bas niveau."""
    w = np.ones(len(s)) if w is None else w
    parts = []
    for jeu in np.unique(jeux):
        ici = jeux == jeu
        if w[ici].sum() == 0:
            continue
        brut = np.average(s[ici] > seuil, axis=0, weights=w[ici])
        base = np.average(seul[ici] > seuil, weights=w[ici])
        parts.append(np.clip((brut - base) / max(1 - base, 1e-9), 0, 1))
    t = np.mean(parts, axis=0)
    return np.column_stack([np.zeros(len(t)), t])


def courbe(quoi, h, t, fond, spectre=None, filtre=True) -> np.ndarray:
    """Part retrouvée à chaque distance de D, moyenne sur les niveaux du fond."""
    recu = M.niveau_recu(D, h, GENRE[quoi], spectre)
    k = M.force_filtre(D, h, GENRE[quoi]) if filtre else np.zeros(len(D))
    r = recu[:, None] - (fond + h.micro_db)[None, :]
    niveaux = (NIVEAUX[quoi][0] - 10, *NIVEAUX[quoi])
    return M.interpoler(t, KS[quoi], niveaux, k[:, None], r).mean(axis=1)


def resume(part: np.ndarray) -> dict:
    return {
        "moitie_m": M.distance_pour(D, part, 0.5),
        "dixieme_m": M.distance_pour(D, part, 0.1),
        "efficace_m": M.portee_efficace(D, part),
        "maximum": part.max(),
    }


def spectre_cris() -> tuple[np.ndarray, np.ndarray]:
    """Spectre moyen, dans la bande des cris, des sons d'atèles ramenés à la même énergie."""
    with np.load(I.SORTIE / "cibles_kwata.npz") as z:
        x = z["x"]
    f = np.fft.rfftfreq(x.shape[1], 1 / I.SR)
    ici = (f >= M.BANDES["cri"][0]) & (f <= M.BANDES["cri"][1])
    e = np.abs(np.fft.rfft(x, axis=1)[:, ici]) ** 2
    e = (e / e.sum(axis=1, keepdims=True)).mean(axis=0)
    n = len(e) // 200 * 200
    return f[ici][:n].reshape(200, -1).mean(1), e[:n].reshape(200, -1).sum(1)


def etudier(quoi: str, spectre) -> dict:
    p, s, seul = scores(quoi)
    jeux, seuils, h0 = p["jeu"].to_numpy(), *reference(quoi)[:1], CENTRE[quoi]
    fond = reference(quoi)[1]
    fq = np.quantile(fond, (np.arange(100) + 0.5) / 100)
    print(f"\n{quoi} : fond (dB SPL) 5, 50, 95 % : {np.quantile(fond, [0.05, 0.5, 0.95]).round(1)}")
    blocs = pd.read_parquet(I.SORTIE / "melanges.parquet")["bloc"].to_numpy()[p["fond"]]
    _, no = np.unique(blocs, return_inverse=True)
    rng, lignes, tous = np.random.default_rng(I.GRAINE), [], {}
    for debit, seuil in seuils.items():
        t = table(s, seul, jeux, seuil)
        pd.DataFrame(t[:, 1:], KS[quoi], NIVEAUX[quoi]).to_csv(
            SORTIE / f"table_{quoi}_{debit:.0f}.csv", index_label="k_db_par_khz"
        )
        centre = courbe(quoi, h0, t, fq, spectre)
        lignes.append({"cas": "centre", "sens": "", "debit": debit, **resume(centre)})
        for champ, bornes in BORNES[quoi].items():
            for sens, v in zip(("défavorable", "favorable"), bornes, strict=True):
                c = courbe(quoi, changer(h0, champ, v), t, fq, spectre)
                lignes.append({"cas": champ, "sens": sens, "debit": debit, **resume(c)})
        for cas, c in (
            ("sans filtre", courbe(quoi, h0, t, fq, spectre, filtre=False)),
            ("feuillage ISO", courbe(quoi, replace(h0, feuillage_iso=True), t, fq, spectre)),
            (
                "a0 0,011, enregistreur en Guyane",
                courbe(quoi, replace(h0, a0=0.011), t, fq, spectre),
            ),
            ("a0 0,020", courbe(quoi, replace(h0, a0=0.020), t, fq, spectre)),
            ("fond du Belize, 33 à 55 dB", courbe(quoi, h0, t, np.linspace(33, 55, 45), spectre)),
            ("fond calme (5 %)", courbe(quoi, h0, t, np.quantile(fond, [0.05]), spectre)),
            ("fond bruyant (95 %)", courbe(quoi, h0, t, np.quantile(fond, [0.95]), spectre)),
            *(
                (
                    f"jeu {j}",
                    courbe(
                        quoi,
                        h0,
                        table(s[jeux == j], seul[jeux == j], jeux[jeux == j], seuil),
                        fq,
                        spectre,
                    ),
                )
                for j in np.unique(jeux)
            ),
        ):
            lignes.append({"cas": cas, "sens": "", "debit": debit, **resume(c)})
            if "Belize, 33" in cas and quoi == "tirs":
                for nom, v in ((cas, c), ("notre fond", centre)):
                    vu = np.interp(np.log([300, 500, 1000, 1200]), np.log(D), v).round(2)
                    print(f"{debit:.0f} par heure, {nom}, à 300, 500, 1000, 1200 m : {vu}")
        parts, hors = np.zeros((TIRAGES, len(D))), np.zeros(TIRAGES, bool)
        for b in range(TIRAGES):
            h = h0
            for champ, (bas, haut) in BORNES[quoi].items():
                if champ == "air":
                    u = rng.random()
                    v = tuple(a + u * (c - a) for a, c in zip(bas, haut, strict=True))
                else:
                    v = rng.triangular(min(bas, haut), getattr(h0, champ), max(bas, haut))
                h = changer(h, champ, v)
            w = np.bincount(rng.integers(0, no.max() + 1, no.max() + 1), minlength=no.max() + 1)
            parts[b] = courbe(quoi, h, table(s, seul, jeux, seuil, w[no]), fq[::5], spectre)
            # la portée efficace de ce tirage tombe-t-elle au-delà du filtre le plus fort mesuré ?
            loin = M.portee_efficace(D, parts[b])
            hors[b] = M.force_filtre(loin, h, GENRE[quoi])[0] > KS[quoi][-1]
        print(f"{debit:.0f} par heure : {hors.mean():.1%} des portées efficaces hors de la grille")
        r = pd.DataFrame([resume(x) for x in parts]).assign(debit=debit)
        for q in (0.05, 0.5, 0.95):
            v = r[["moitie_m", "dixieme_m", "efficace_m"]].quantile(q, interpolation="nearest")
            lignes.append({"cas": f"tirages {q:.0%}", "sens": "", "debit": debit, **v.to_dict()})
        tous[debit] = (centre, np.quantile(parts, [0.05, 0.95], axis=0))
    t = pd.DataFrame(lignes)
    t.to_csv(SORTIE / f"portee_{quoi}.csv", index=False)
    print(t.round(2).to_string(index=False))
    return {"courbes": tous, "portee": t}


def confronter(portee: pd.DataFrame) -> None:
    """Les deux critères du protocole. L'article du Belize ne dit pas ce que mesurent ses 60 dB :
    le premier est donc lu de trois façons (moyenne sur 20 ms, sur 125 ms, crête à la source)."""
    h, d = CENTRE["tirs"], np.geomspace(10, 10_000, 4001)
    recu = M.niveau_recu(d, h, "tir")
    ecarts = {
        "moyenne sur 20 ms": 0.0,
        "moyenne sur 125 ms": 10 * np.log10(M.DUREE_TIR_S / 0.125),
        "crête": h.source_db - M.niveau_tir_1m(h.source_db, h.duree_ms),
    }
    print()
    for nom, e in ecarts.items():
        a = M.distance_pour(d, (recu + e >= 60).astype(float), 0.5)
        print(f"60 dB, {nom} ({e:+.1f} dB), à {a:.0f} m (attendu 400-1200) : {400 <= a <= 1200}")
    b = portee.query("cas == 'centre' and debit == 10")["moitie_m"].item()
    print(f"moitié, dix alarmes par heure, {b:.0f} m (attendu 400-1500) : {400 <= b <= 1500}")
    print("filtre (dB/kHz) à 1200, 1500, 2400 m :", M.force_filtre([1200, 1500, 2400], h, "tir"))
    print("niveau reçu à 300, 500, 1000, 1200 m :", M.niveau_recu([300, 500, 1000, 1200], h, "tir"))


def essai() -> pd.DataFrame:
    """Précision de la distance de moitié selon le nombre de lignes de marche et de diffusions.
    Simulation : perte centrale du modèle ; écart-type posé entre lignes (3, 6 ou 10 dB) et entre
    diffusions d'une même place (5 dB) ; vraie distance de moitié de 400 m."""
    rng, lignes = np.random.default_rng(I.GRAINE), []
    d = np.array([50, 100, 200, 400, 800, 1200.0])
    marge = M.niveau_recu(d, CENTRE["tirs"], "tir") - M.niveau_recu(400, CENTRE["tirs"], "tir")
    x = np.log2(d / 400)
    cas = [(e, n, 3) for e in (3, 6, 10) for n in (4, 8, 12, 20, 30)]
    for e, n, m in cas + [(6, n, 10) for n in (4, 8, 12, 20, 30)]:
        est = []
        for _ in range(1000):
            u = rng.normal(0, e, (n, 1, 1)) + rng.normal(0, 5, (n, len(d), m))
            y = (marge[None, :, None] + u > 0).mean(axis=(0, 2))
            est.append(400 * 2 ** moitie_logistique(x, y, n * m))
        bas, haut = np.quantile(est, [0.025, 0.975])
        lignes.append(
            {"ecart_lignes_db": e, "lignes": n, "diffusions": m, "bas_m": bas, "haut_m": haut}
        )
    t = pd.DataFrame(lignes)
    t.to_csv(SORTIE / "essai.csv", index=False)
    print("\n", t.round(0).to_string(index=False))
    return t


def moitie_logistique(x: np.ndarray, y: np.ndarray, n: int) -> float:
    """Abscisse où une régression logistique (Newton, légère pénalité) vaut 1/2."""
    X, b = np.column_stack([np.ones(len(x)), x]), np.array([0.0, -1.0])
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30)))
        H = (X * (n * p * (1 - p))[:, None]).T @ X + 0.1 * np.eye(2)
        pas = np.linalg.solve(H, n * X.T @ (y - p) - 0.1 * b)
        b = b + np.clip(pas, -2, 2)
    return float(np.clip(-b[0] / b[1], x[0], x[-1]))


def figure(res: dict) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5), height_ratios=[1.15, 1])
    titres = {"tirs": "Tir de calibre 12", "kwata": "Cri d'atèle (niveau à 1 m supposé)"}
    for j, quoi in enumerate(res):
        ax, c = axes[0, j], res[quoi]["courbes"]
        for debit, coul in ((10.0, "#2a78d6"), (1.0, "#eb6834")):
            centre, (bas, haut) = c[debit]
            nom = f"{debit:.0f} fausse{'s' if debit > 1 else ''} alarme{'s' if debit > 1 else ''}/h"
            ax.fill_between(D, 100 * bas, 100 * haut, color=coul, alpha=0.15, lw=0)
            ax.plot(D, 100 * centre, color=coul, lw=2, label=nom)
        if quoi == "tirs":
            d = np.arange(100, 1001, 100)
            n = np.array([12, 22, 34, 34, 49, 18, 31, 21, 13, 18])
            v = np.array([12, 22, 33, 29, 23, 5, 14, 0, 9, 1])
            ax.scatter(
                d,
                100 * v / n,
                s=18 + n,
                color="#52514e",
                zorder=3,
                label="Belize, tirs d'essai (Prince 2019)",
            )
        ax.set(
            xscale="log",
            xlim=(20, 5000) if quoi == "tirs" else (10, 2000),
            ylim=(0, 102),
            title=titres[quoi],
            xlabel="Distance (m)",
            ylabel="Sons retrouvés (%)",
        )
        a, b = ax.get_xlim()
        ax.set_xticks([x for x in (10, 30, 100, 300, 1000, 3000) if a <= x <= b])
        ax.xaxis.set_major_formatter("{x:.0f}")
        ax.minorticks_off()
        ax.legend(frameon=False, fontsize=8, loc="lower left" if quoi == "tirs" else "upper right")
        ax, t = axes[1, j], res[quoi]["portee"].query("debit == 10")
        milieu = t.loc[t["cas"] == "centre", "efficace_m"].item()
        e = t[t["cas"].isin(NOMS)].pivot(index="cas", columns="sens", values="efficace_m")
        e = e.assign(large=(e["favorable"] - e["défavorable"]).abs()).sort_values("large")
        for i in range(len(e)):
            lo, hi = sorted((e["défavorable"].iloc[i], e["favorable"].iloc[i]))
            ax.barh(i, hi - lo, left=lo, height=0.5, color="#2a78d6")
            ax.text(hi, i, f"  {lo:.0f} à {hi:.0f} m", va="center", fontsize=8, color="#52514e")
        ax.axvline(milieu, color="#0b0b0b", lw=1)
        ax.set_yticks(range(len(e)), [NOMS[c] for c in e.index])
        ax.set(
            xlabel="Portée efficace (m) à 10 fausses alarmes/h",
            xlim=(0, 1.35 * e[["favorable", "défavorable"]].to_numpy().max()),
        )
    for ax in axes.flat:
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(Path(__file__).with_name("portee.png"), dpi=130)


if __name__ == "__main__":
    assert P.CASES["tirs"][0] == (0, 40)
    cris = spectre_cris()
    res = {"tirs": etudier("tirs", None), "kwata": etudier("kwata", cris)}
    confronter(res["tirs"]["portee"])
    essai()
    figure(res)
