"""Mesures simples et image d'un extrait à réécouter. Aucune ne dit l'espèce.

- **Relief** : puissance de chaque fréquence, rapportée à son niveau habituel dans l'extrait (la
  médiane dans le temps), lissée sur 0,1 s et 140 Hz. Un insecte continu disparaît, une note
  reste. 0 dB : le niveau du fond.
- **Fréquence dominante d'une note** : la fréquence où son relief est le plus haut, cherchée entre
  3,5 et 6 kHz, plus large que la bande d'A. blanci (4,48 à 5,41 kHz) pour pouvoir en sortir.
- **Rapport signal sur bruit** : ce relief maximal, en décibels. Un maximum pris sur du bruit seul
  n'est pas nul : `niveau_au_hasard` donne ce que le même calcul rend à des instants tirés au
  hasard dans l'extrait, hors des notes (95e centile).
- **Intervalle entre notes** : écart entre deux débuts de notes successifs, comparé à la plage
  d'A. blanci (`signal.ioi_range_s` du détecteur : 1,2 à 1,9 s). Cette plage vaut pour un chanteur
  seul dont toutes les notes sont connues. Des A. blanci sûrs en sortent souvent avec ce calcul,
  surtout quand les notes sont tracées une à une (`preparer.reperes`) : en sortir ne dit rien
  contre l'espèce.

Les notes viennent des tracés quand ils encadrent une note (0,6 s au plus). Dans un tracé plus
long, ou sans tracé, elles sont cherchées ici (`chercher_notes`) : `detect_onsets` du kit, réglé
sur un chanteur seul et un fond calme, n'en trouvait que 2 sur une quinzaine de visibles dans un
extrait à plusieurs chanteurs.
"""

from __future__ import annotations

import io

import numpy as np

BANDE = (3000.0, 7000.0)
RECHERCHE = (3500.0, 6000.0)
BANDE_BLANCI = (4480.0, 5410.0)  # note d'A. blanci
NOTE_LONGUE_S = 0.6
LISSAGE_S, LISSAGE_HZ = 0.1, 140.0
SEUIL_NOTE_DB = 8.0  # relief d'une note trouvée, au-dessus de la bande au même instant
ECART_MIN_S = 0.5  # deux notes plus proches n'en font qu'une, la plus forte
NOTE_MAX_S = 0.45  # largeur du relief lissé : un sifflement plus long n'est pas une note
N_FFT = 1024
COULEURS = {  # étiquette : (nom affiché, couleur, trait) ; lisibles par un daltonien
    "blanci": ("A. blanci (sûr)", "#56B4E9", "-"),
    "blanci_chorus": ("chœur d'A. blanci (sûr)", "#0072B2", "-"),
    "blanci_uncertain": ("« A. blanci ? »", "#E69F00", "--"),
    "false_friend": ("faux ami", "#CC79A7", ":"),
    "blancinet": ("détection de BlanciNet", "#009E73", "-."),
    "modele": ("fenêtre la mieux notée par un encodeur", "#F0E442", "-."),
}


def spectrogramme(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fréquences, instants, puissance), fenêtre de Hann de 21 ms, pas de 5 ms à 48 kHz."""
    from scipy.signal import spectrogram

    pas = max(1, round(0.005 * sr))
    f, t, p = spectrogram(
        x, sr, window="hann", nperseg=N_FFT, noverlap=N_FFT - pas, scaling="density", mode="psd"
    )
    return f, t, p


def relief(f: np.ndarray, t: np.ndarray, p: np.ndarray, bande=RECHERCHE):
    """(fréquences de la bande, relief lissé en rapport de puissances)."""
    from scipy.ndimage import uniform_filter

    raies = (f >= bande[0]) & (f <= bande[1])
    # à la médiane d'un bruit correspond une moyenne plus forte d'un facteur 1 / ln 2
    fond = np.median(p[raies], axis=1, keepdims=True) / np.log(2)
    taille = (max(1, round(LISSAGE_HZ / (f[1] - f[0]))), max(1, round(LISSAGE_S / (t[1] - t[0]))))
    return f[raies], uniform_filter(p[raies] / np.maximum(fond, 1e-30), taille, mode="nearest")


def mesurer_note(fr: np.ndarray, t: np.ndarray, r: np.ndarray, debut: float, fin: float):
    """(fréquence dominante en Hz, rapport signal sur bruit en dB) d'une note, `r` : `relief`."""
    ici = np.flatnonzero((t >= debut) & (t <= fin))
    if not len(ici):
        ici = np.array([np.argmin(np.abs(t - (debut + fin) / 2))])
    k, j = np.unravel_index(np.argmax(r[:, ici]), (len(fr), len(ici)))
    return float(fr[k]), float(10 * np.log10(max(r[k, ici[j]], 1e-30)))


def niveau_au_hasard(fr, t, r, notes, tirages: int = 200, seed: int = 0) -> float:
    """95e centile du rapport signal sur bruit d'instants tirés au hasard hors des notes, chacun
    de la durée médiane des notes. nan si les notes ne laissent pas de place."""
    if not notes:
        return float("nan")
    duree = float(np.median([b - a for a, b in notes]))
    debuts = np.random.default_rng(seed).uniform(t[0], max(t[0], t[-1] - duree), tirages)
    marge = LISSAGE_S
    libres = [d for d in debuts if all(d + duree < a - marge or d > b + marge for a, b in notes)]
    if len(libres) < 20:
        return float("nan")
    return float(np.percentile([mesurer_note(fr, t, r, d, d + duree)[1] for d in libres], 95))


def chercher_notes(fr: np.ndarray, t: np.ndarray, r: np.ndarray) -> list[tuple[float, float]]:
    """(début, fin) des sons brefs et étroits en fréquence, 0,5 s au moins de l'un à l'autre.

    Le relief est comparé à celui de toute la bande au même instant, et la moitié au moins de ce qui
    dépasse le fond doit tenir à 250 Hz du sommet : une goutte ou un craquement monte partout à la
    fois et ne compte pas."""
    from scipy.signal import find_peaks

    niveau = 10 * np.log10(np.maximum(r.max(axis=0) / np.maximum(np.median(r, axis=0), 1.0), 1e-30))
    pas = t[1] - t[0]
    pics, infos = find_peaks(
        niveau, height=SEUIL_NOTE_DB, distance=max(1, round(ECART_MIN_S / pas)),
        width=(None, NOTE_MAX_S / pas), rel_height=0.5,
    )  # fmt: skip
    notes = []
    for j, g, d in zip(pics, infos["left_ips"], infos["right_ips"], strict=True):
        reste = np.maximum(r[:, j] - 1, 0)
        pres = np.abs(fr - fr[np.argmax(r[:, j])]) <= 250
        if reste[pres].sum() >= 0.5 * reste.sum():
            notes.append((float(t[0] + g * pas), float(t[0] + d * pas)))
    return notes


def notes_de(traces: list[tuple], x: np.ndarray, sr: int, origine: float) -> list[tuple]:
    """(début, fin, origine de la note) de chaque note de l'extrait, en secondes de
    l'enregistrement. `traces` : (début, fin, étiquette). Les faux amis tracés sont mesurés
    seulement si l'extrait n'a aucun autre tracé ; sans tracé du tout, notes cherchées partout."""
    cibles = [i for i in traces if i[2] != "false_friend"] or list(traces)
    courts = [(a, b, "tracé") for a, b, _ in cibles if b - a <= NOTE_LONGUE_S]
    longs = [(a, b) for a, b, _ in cibles if b - a > NOTE_LONGUE_S]
    if not cibles:
        longs = [(origine, origine + len(x) / sr)]
    trouves = []
    if longs:
        f, t, p = spectrogramme(x, sr)
        fr, r = relief(f, t, p)
        for a, b in chercher_notes(fr, t, r):
            a, b = a + origine, b + origine
            milieu = (a + b) / 2
            if any(g <= milieu <= d for g, d in longs) and not any(
                c[0] - 0.1 <= milieu <= c[1] + 0.1 for c in courts
            ):
                trouves.append((a, b, "trouvée"))
    return sorted(courts + trouves)


def origine_des_notes(n_notes: int, notes_tracees: int) -> str:
    """D'où viennent les notes d'un extrait ; les intervalles se comparent à origine égale."""
    if notes_tracees == n_notes:
        return "tracées"
    return "trouvées" if notes_tracees == 0 else "tracées et trouvées"


def mesurer(notes: list[tuple], x: np.ndarray, sr: int, origine: float, plage) -> dict:
    """Résumé des notes d'un extrait (médianes, étendue, intervalles)."""
    vide = float("nan")
    out = {
        "n_notes": len(notes), "notes_tracees": sum(n[2] == "tracé" for n in notes),
        "freq_mediane_hz": vide, "freq_min_hz": vide, "freq_max_hz": vide,
        "rsb_median_db": vide, "rsb_max_db": vide, "rsb_au_hasard_db": vide,
        "n_au_dessus_du_hasard": 0,
        "intervalle_median_s": vide, "n_intervalles": 0, "n_intervalles_dans_plage": 0,
    }  # fmt: skip
    if not notes:
        return out
    f, t, p = spectrogramme(x, sr)
    fr, r = relief(f, t, p)
    bornes = [(a - origine, b - origine) for a, b, _ in notes]
    m = np.array([mesurer_note(fr, t, r, a, b) for a, b in bornes])
    hasard = niveau_au_hasard(fr, t, r, bornes)
    out |= {
        "freq_mediane_hz": float(np.median(m[:, 0])),
        "freq_min_hz": float(m[:, 0].min()), "freq_max_hz": float(m[:, 0].max()),
        "rsb_median_db": float(np.median(m[:, 1])), "rsb_max_db": float(m[:, 1].max()),
        "rsb_au_hasard_db": hasard, "n_au_dessus_du_hasard": int((m[:, 1] > hasard).sum()),
    }  # fmt: skip
    ecarts = np.diff([a for a, _, _ in notes])
    if len(ecarts):
        out |= {
            "intervalle_median_s": float(np.median(ecarts)), "n_intervalles": len(ecarts),
            "n_intervalles_dans_plage": int(((ecarts >= plage[0]) & (ecarts <= plage[1])).sum()),
        }  # fmt: skip
    return out


def instant_du_detail(traces: list[tuple], notes: list[tuple], debut: float, fin: float) -> float:
    """Centre de la vue rapprochée : la première note tracée qui n'est pas un faux ami, sinon la
    première note trouvée, sinon le premier tracé, sinon le milieu de l'extrait."""
    courts = [i for i in traces if i[1] - i[0] <= NOTE_LONGUE_S and i[2] != "false_friend"]
    choix = courts or [n for n in notes if debut <= n[0] <= fin] or list(traces)
    return (choix[0][0] + min(choix[0][1], choix[0][0] + 1)) / 2 if choix else (debut + fin) / 2


def dessiner(
    x: np.ndarray, sr: int, origine: float, debut: float, fin: float, traces: list[tuple],
    notes: list[tuple], titre: str, centre: float | None = None,
) -> bytes:  # fmt: skip
    """Image WebP : vue large (0 à 12 kHz), bande 3 à 7 kHz, et 8 secondes rapprochées.

    Bande et vue rapprochée : niveau au-dessus de la médiane de chaque fréquence, pour qu'un
    chant faible ressorte d'un fond continu ; elles ne disent donc pas le niveau absolu.
    `centre` : milieu de la vue rapprochée (défaut : `instant_du_detail`)."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MultipleLocator

    f, t, p = spectrogramme(x, sr)
    t = t + origine
    db = 10 * np.log10(p + 1e-16)
    ici = (t >= debut) & (t <= fin)
    centre = instant_du_detail(traces, notes, debut, fin) if centre is None else centre
    z0 = min(max(centre - 4, debut), max(debut, fin - 8))
    z1 = min(fin, z0 + 8)
    fig, axes = plt.subplots(
        3, 1, figsize=(14, 10.4), dpi=100, height_ratios=(2.6, 3.4, 3.4), layout="constrained"
    )
    releve = db - np.median(db[:, ici], axis=1, keepdims=True)
    vues = (
        (axes[0], db, (debut, fin), (0, min(12000, sr / 2)), "vue large"),
        (axes[1], releve, (debut, fin), BANDE, "bande 3 à 7 kHz, fond retiré"),
        (axes[2], releve, (z0, z1), BANDE, "vue rapprochée, fond retiré"),
    )
    vus = {}
    for ax, image, (a, b), (bas, haut), nom in vues:
        cols, raies = (t >= a) & (t <= b), (f >= bas) & (f <= haut)
        morceau = image[np.ix_(raies, cols)]
        lo, hi = np.percentile(morceau, (5, 99.8)) if image is db else (0.0, None)
        if hi is None:
            hi = max(12.0, float(np.percentile(morceau, 99.7)))
        ax.imshow(
            morceau, origin="lower", aspect="auto", cmap="magma", vmin=lo, vmax=hi,
            extent=(a, b, bas / 1000, haut / 1000), interpolation="nearest",
        )  # fmt: skip
        for i0, i1, label in traces:
            if i1 < a or i0 > b:
                continue
            texte, couleur, trait = COULEURS.get(label, (label, "#FFFFFF", "-"))
            vus[texte] = (couleur, trait)
            g, d = max(i0, a), min(i1, b)
            ax.plot([g, d], [haut / 1000 * 0.985] * 2, color=couleur, lw=5, solid_capstyle="butt")
            for bord in (i0, i1):
                if a <= bord <= b:
                    ax.axvline(bord, color=couleur, ls=trait, lw=1.2, alpha=0.9)
        if image is not db:
            for n0, _, quoi in notes:
                if quoi != "tracé" and a <= n0 <= b:
                    ax.plot(n0, bas / 1000 + 0.06, marker="^", color="white", ms=5)
        ax.set(xlim=(a, b), ylim=(bas / 1000, haut / 1000), ylabel="Fréquence (kHz)")
        ax.xaxis.set_major_locator(MultipleLocator(1 if b - a <= 10 else 2))
        ax.yaxis.set_major_locator(MultipleLocator(2 if image is db else 1))
        ax.set_title(nom, loc="left", fontsize=11)
    axes[2].set_xlabel("Temps dans l'enregistrement (s)")
    legende = [Line2D([], [], color=c, ls=s, lw=3, label=n) for n, (c, s) in vus.items()]
    if any(n[2] != "tracé" for n in notes):
        legende.append(
            Line2D([], [], color="black", marker="^", mfc="white", ls="",
                   label="note trouvée par le calcul")
        )  # fmt: skip
    fig.suptitle(titre, x=0.01, ha="left", fontsize=12)
    if legende:
        fig.legend(handles=legende, loc="outside lower left", ncols=4, frameon=False, fontsize=10)
    tampon = io.BytesIO()
    fig.savefig(tampon, format="webp", pil_kwargs={"quality": 82, "method": 4})
    plt.close(fig)
    return tampon.getvalue()


def son(x: np.ndarray, sr: int, sr_sortie: int = 16000) -> tuple[bytes, float]:
    """(FLAC mono 16 bits, gain appliqué en dB). FLAC : sans perte, un codage du type MP3 efface
    d'abord ce qui est faible, donc les chants lointains. 16 kHz : rien au-dessus de 8 kHz, bien
    plus haut que les chants cherchés, pour une page moins lourde.
    Le gain amène le maximum à −1 dBFS."""
    import soundfile as sf
    from scipy.signal import resample_poly

    if sr != sr_sortie:
        g = np.gcd(int(sr), int(sr_sortie))
        x = resample_poly(x, sr_sortie // g, sr // g)
    x = x - x.mean()
    gain = 10 ** (-1 / 20) / max(float(np.abs(x).max()), 1e-9)
    tampon = io.BytesIO()
    sf.write(tampon, x * gain, sr_sortie, format="FLAC", subtype="PCM_16")
    return tampon.getvalue(), float(20 * np.log10(gain))
