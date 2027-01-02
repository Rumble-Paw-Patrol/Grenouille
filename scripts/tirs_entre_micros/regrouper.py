"""Réunit en événements les tirs entendus par plusieurs enregistreurs.

Entrée : une table de détections (`micro`, `t` en secondes à l'horloge du micro, `niveau` en dB) et
les distances entre micros. Sortie : la même table avec un numéro d'événement ; compter les
événements, c'est compter les tirs une seule fois.

1. `caler` estime le décalage et la dérive de chaque horloge sur les sons que deux micros ont en
   commun (tirs, mais aussi tonnerre, chutes d'arbres). Un calage que le hasard expliquerait est
   refusé : la fenêtre s'élargit alors de toute l'incertitude des horloges.
2. `regrouper` réunit deux détections si leur écart ne dépasse pas le trajet du son entre les deux
   micros, plus les tolérances. Dans une rafale, tous les tirs viennent du même endroit : le
   décalage entre deux micros est le même pour tous. On cherche donc un seul décalage par rafale.
3. Un écho n'a pas ce décalage commun (il dépend des obstacles autour de chaque micro) : une
   détection nettement plus faible que celle qui la précède, et dont aucun autre micro ne confirme
   l'intervalle, est un écho.

Aucune position de tireur n'est calculée : hors sujet et sensible. Outil d'étude, rien n'est écrit.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

VITESSE_SON = 346.7  # m/s dans l'air sec à 26 °C : 331,3 × racine(1 + 26 / 273,15)


@dataclass(frozen=True)
class Reglages:
    """Valeurs de départ ; la dérive est passée de 40 à 60 ppm après lecture de la savane."""

    precision_s: float = 0.05  # écart toléré entre deux micros pour l'intervalle de deux tirs
    calage_s: float = 1.0  # marge la plus grande d'un calage réussi, en plus du trajet
    incertitude_s: float = 60.0  # décalage possible entre deux micros au premier son, sans calage
    derive_ppm: float = 60.0  # dérive relative possible : 36 mesurés en savane, 40 attendus
    rafale_s: float = 10.0  # deux tirs d'un même micro plus proches partagent leur décalage
    episode_s: float = 60.0  # sons réunis en un seul indice pour juger un calage
    risque: float = 0.01  # probabilité qu'un calage accepté soit dû au hasard
    echo_s: float = 1.5  # un écho suit le tir de moins que cela
    echo_db: float = 6.0  # et il est plus faible d'au moins cela


@dataclass(frozen=True)
class Calage:
    """t_b = t_a + decalage + derive × (t_a − origine)."""

    decalage: float
    derive: float
    origine: float
    communs: int  # épisodes distincts communs aux deux micros
    attendus: float  # nombre qu'un décalage au hasard donnerait
    p: float
    residu_s: float  # écart médian après calage
    debut: float = 0.0  # premier et dernier sons communs : hors de là, la droite est prolongée
    fin: float = 0.0
    derive_err: float = 0.0  # erreur possible sur la dérive, en valeur absolue


def _episodes(t: np.ndarray, ecart: float) -> np.ndarray:
    """Numéro d'épisode de chaque instant trié : un nouveau commence après `ecart` s de silence."""
    return np.r_[0, np.cumsum(np.diff(t) > ecart)] if len(t) else np.zeros(0, int)


def caler_paire(a, b, trajet_s: float, r: Reglages = Reglages()) -> Calage | None:  # noqa: B008
    """Décalage et dérive de `b` par rapport à `a`, ou None si rien ne se distingue du hasard.

    Toutes les paires d'instants votent pour un décalage, à chaque dérive d'une grille ; on garde le
    vote qui réunit le plus d'épisodes distincts. Une rafale de dix tirs ne vote qu'une fois. La
    probabilité est celle d'une loi de Poisson dont la moyenne est le nombre d'épisodes trouvés aux
    autres décalages, multipliée par le nombre de décalages et de dérives essayés.
    """
    from scipy.stats import poisson

    a, b = np.sort(np.asarray(a, float)), np.sort(np.asarray(b, float))
    if not len(a) or not len(b):
        return None
    origine, duree = float(a[0]), float(max(a[-1] - a[0], 1.0))
    demi = trajet_s + r.precision_s  # deux tirs venus de deux endroits diffèrent de 2 trajets
    portee = r.incertitude_s + trajet_s
    pente_max = r.derive_ppm * 1e-6
    bord = portee + pente_max * duree
    i = np.repeat(np.arange(len(a)), np.searchsorted(b, a + bord, "right")
                  - np.searchsorted(b, a - bord))  # fmt: skip
    if not len(i):
        return None
    j = np.concatenate(
        [
            np.arange(g, d)
            for g, d in zip(
                np.searchsorted(b, a - bord), np.searchsorted(b, a + bord, "right"), strict=True
            )
        ]
    )
    ecart, age = b[j] - a[i], a[i] - origine
    ea, eb = _episodes(a, r.episode_s)[i], _episodes(b, r.episode_s)[j]
    n_pentes = 2 * int(np.ceil(pente_max * duree / demi)) + 1
    pentes = np.linspace(-pente_max, pente_max, n_pentes) if n_pentes > 1 else np.zeros(1)
    meilleur, total = None, 0.0
    for pente in pentes:
        reste = ecart - pente * age
        ordre = np.argsort(reste)
        trie = reste[ordre]
        dans = np.abs(trie) <= portee
        ordre, trie = ordre[dans], trie[dans]
        if not len(trie):
            continue
        fin = np.searchsorted(trie, trie + 2 * demi, "right")
        # Une paire d'épisodes vote pour une largeur de 2 × demi sur les 2 × portee possibles.
        total += len(np.unique(ea[ordre] * (eb.max() + 1) + eb[ordre])) * demi / portee
        taille = fin - np.arange(len(trie))
        for k in np.argsort(-taille, kind="stable")[:30]:
            if meilleur is not None and taille[k] < meilleur[0][0]:
                break  # moins de paires que d'épisodes déjà réunis
            o = ordre[k : fin[k]]
            n = min(len(np.unique(ea[o])), len(np.unique(eb[o])))
            if meilleur is not None and (n, len(o)) < meilleur[0][:2]:
                continue
            serre = -float(np.std(reste[o]))
            if meilleur is None or (n, len(o), serre) > meilleur[0]:
                meilleur = ((n, len(o), serre), o, pente)
    if meilleur is None:
        return None
    (communs, _, _), o, _ = meilleur
    attendus = total / len(pentes)
    essais = len(pentes) * max(portee / demi, 1.0)
    p = float(min(1.0, essais * poisson.sf(communs - 1, attendus)))
    if p > r.risque or communs < 2:
        return None
    # Dans une rafale, chaque tir vote aussi avec les mauvais : un seul écart par épisode, le plus
    # proche de la valeur la plus fréquente, puis la droite de Theil et Sen (médiane des pentes).
    reste = np.sort(ecart[o] - meilleur[2] * age[o])
    k = int(np.argmax(np.searchsorted(reste, reste + 2 * r.precision_s, "right")
                      - np.arange(len(reste))))  # fmt: skip
    mode = reste[k] + r.precision_s
    o = o[np.argsort(np.abs(ecart[o] - meilleur[2] * age[o] - mode), kind="stable")]
    o = o[np.unique(ea[o], return_index=True)[1]]
    pente = float(meilleur[2])  # à deux ou trois sons, celle de la grille qui les a réunis
    if communs >= 4:
        u, v = np.triu_indices(len(o), 1)
        loin = np.abs(age[o][u] - age[o][v]) > 0.2 * np.ptp(age[o])
        pentes_vues = (ecart[o][u] - ecart[o][v])[loin] / (age[o][u] - age[o][v])[loin]
        pente = float(np.clip(np.median(pentes_vues), -pente_max, pente_max))
    decalage = float(np.median(ecart[o] - pente * age[o]))
    residu = float(np.median(np.abs(ecart[o] - pente * age[o] - decalage)))
    # Le trajet fausse chaque bout de la droite de `demi` au plus : des sons communs serrés dans le
    # temps laissent la dérive presque libre, dans la limite de ce qu'une horloge peut faire.
    debut, fin = float(a[i[o]].min()), float(a[i[o]].max())
    err = min(2 * demi / max(fin - debut, 1.0), pente_max + abs(pente))
    return Calage(decalage, pente, origine, int(communs), float(attendus), p, residu,
                  debut, fin, err)  # fmt: skip


@dataclass
class Horloges:
    """Heure commune : t → (t − b) / a. Deux micros de même `groupe` sont calés l'un sur l'autre."""

    a: dict[str, float]
    b: dict[str, float]
    groupe: dict[str, int]
    calages: dict[tuple[str, str], Calage]
    suivis: list[tuple[str, str]] = field(default_factory=list)  # calages qui ont servi

    def heure_commune(self, micro: str, t):
        return (np.asarray(t, float) - self.b[micro]) / self.a[micro]


def caler(reperes: pd.DataFrame, distances: pd.DataFrame,
          r: Reglages = Reglages()) -> Horloges:  # noqa: B008  # fmt: skip
    """Cale tous les micros par paires, en suivant d'abord les calages aux sons communs nombreux."""
    micros = list(distances.index)
    par = {m: reperes.loc[reperes["micro"] == m, "t"].to_numpy(float) for m in micros}
    calages = {}
    for k, m in enumerate(micros):
        for n in micros[k + 1 :]:
            c = caler_paire(par[m], par[n], float(distances.loc[m, n]) / VITESSE_SON, r)
            if c is not None:
                calages[m, n] = c
    h = Horloges(dict.fromkeys(micros, 1.0), dict.fromkeys(micros, 0.0),
                 {m: k for k, m in enumerate(micros)}, calages)  # fmt: skip
    for (m, n), c in sorted(calages.items(), key=lambda x: (-x[1].communs, x[1].residu_s)):
        if h.groupe[m] == h.groupe[n]:
            continue
        # t_n = pente × t_m + cst ; tout le groupe de n passe à l'heure commune du groupe de m.
        pente = 1 + c.derive
        cst = c.decalage - c.derive * c.origine
        a = h.a[n] / (pente * h.a[m])
        b = (h.b[n] - cst - pente * h.b[m]) / (pente * h.a[m])
        h.suivis.append((m, n))
        ancien = h.groupe[n]
        for x in micros:
            if h.groupe[x] == ancien:
                h.a[x], h.b[x] = h.a[x] / a, h.b[x] - h.a[x] * b / a
                h.groupe[x] = h.groupe[m]
    return h


def _prolongements(h: Horloges, debut: float, fin: float) -> pd.DataFrame:
    """Erreur possible de chaque paire aux bouts de `debut`-`fin`, hors des sons communs (s).

    Entre deux micros réglés par un troisième, les erreurs s'ajoutent le long du chemin.
    """
    noms = list(h.groupe)
    e = pd.DataFrame(np.where(np.eye(len(noms)) > 0, 0.0, np.inf), noms, noms)
    for m, n in h.suivis:
        c = h.calages[m, n]
        e.loc[m, n] = e.loc[n, m] = c.derive_err * max(c.debut - debut, fin - c.fin, 0.0)
    for k in noms:  # les calages suivis forment un arbre : un seul chemin par paire
        e = np.minimum(e, np.add.outer(e[k].to_numpy(), e.loc[k].to_numpy()))
    return e.where(np.isfinite(e), 0.0)


def fenetres(distances: pd.DataFrame, h: Horloges, r: Reglages = Reglages(),  # noqa: B008
             debut: float = 0.0, fin: float = 0.0) -> pd.DataFrame:  # fmt: skip
    """Écart de temps maximal permis entre deux micros pour un même tir, de `debut` à `fin`.

    Deux trajets et non un : le décalage estimé contient déjà le trajet des sons qui ont servi au
    calage, au pire d'un bout à l'autre ; un tir venu du côté opposé s'en écarte du double. La marge
    d'un calage baisse avec son résidu : trop large, elle laisse une rafale bruitée se décaler. Elle
    augmente si les sons communs ne couvrent pas toute la période : la dérive est alors prolongée.
    Sans calage, on ajoute le décalage possible au départ et la dérive accumulée.
    """
    f = 2 * distances / VITESSE_SON
    plus = _prolongements(h, debut, fin)
    for m in f.index:
        for n in f.columns:
            c = h.calages.get((m, n)) or h.calages.get((n, m))
            if h.groupe[m] != h.groupe[n]:
                f.loc[m, n] += r.incertitude_s + r.derive_ppm * 1e-6 * (fin - debut)
            elif c is None:
                f.loc[m, n] += r.calage_s + plus.loc[m, n]
            else:
                f.loc[m, n] += min(r.calage_s, 0.2 + 2 * c.residu_s) + plus.loc[m, n]
    return f


def _paquets(t: np.ndarray, micro: np.ndarray, f: np.ndarray, rafale_s: float) -> np.ndarray:
    """Détections reliées de proche en proche ; `t` trié."""
    chef = np.arange(len(t))

    def racine(x: int) -> int:
        while chef[x] != x:
            chef[x] = chef[chef[x]]
            x = chef[x]
        return x

    large = max(float(f.max()), rafale_s)
    for i in range(len(t)):
        k = i + 1
        while k < len(t) and t[k] - t[i] <= large:
            if t[k] - t[i] <= (rafale_s if micro[i] == micro[k] else f[micro[i], micro[k]]):
                chef[racine(k)] = racine(i)
            k += 1
    return np.array([racine(i) for i in range(len(t))])


def _suspects(t: np.ndarray, micro: np.ndarray, niveau: np.ndarray, r: Reglages) -> dict[int, int]:
    """Échos possibles : détection → son plus fort du même micro qui la précède de peu."""
    out: dict[int, int] = {}
    for m in np.unique(micro):
        k = np.flatnonzero(micro == m)
        for x, i in enumerate(k):
            avant = [j for j in k[:x][::-1] if 0 < t[i] - t[j] <= r.echo_s
                     and niveau[j] - niveau[i] >= r.echo_db and j not in out]  # fmt: skip
            if avant:
                out[i] = avant[0]
    return out


def _meilleur_decalage(t: np.ndarray, libres: list[int], evenements: list[dict], m: int,
                       f: np.ndarray, precision: float, suspects: dict[int, int]):  # fmt: skip
    """Décalage qui fait correspondre le plus de détections de `m` à des événements sans `m`.

    À nombre égal, celui qui réunit le moins d'échos possibles, puis le plus petit.
    """
    paires = [(i, e, t[i] - ev["t"]) for i in libres for e, ev in enumerate(evenements)
              if m not in ev["qui"]
              and all(abs(t[i] - t[j]) <= f[m, n] for n, j in ev["qui"].items())]  # fmt: skip
    meilleur = None
    for delta in sorted({p[2] for p in paires}):
        pris, vus, liens, erreur = set(), set(), [], 0.0
        for i, e, d in sorted(paires, key=lambda p: abs(p[2] - delta)):
            if abs(d - delta) > precision:
                break
            if i not in pris and e not in vus:
                pris.add(i)
                vus.add(e)
                liens.append((i, e))
                erreur += abs(d - delta)
        douteux = sum((i in suspects) + evenements[e]["douteux"] for i, e in liens)
        cle = (-len(liens), douteux, round(abs(delta), 6), erreur)
        if meilleur is None or cle < meilleur[0]:
            meilleur = (cle, delta, liens)
    return meilleur


def _evenements_du_paquet(t, micro, ids, f, r: Reglages, suspects: dict[int, int]) -> list[dict]:
    """Un événement : `t` (heure au micro de référence), `qui` (micro → détection), `douteux`.

    Un événement est douteux tant qu'il ne contient que des échos possibles et qu'aucun second micro
    n'a donné le même intervalle avec le reste de la rafale.
    """
    par = {m: [i for i in ids if micro[i] == m] for m in {micro[i] for i in ids}}
    ordre = sorted(par, key=lambda m: (-sum(i not in suspects for i in par[m]), m))

    def neuf(m: int, i: int, decale: float) -> dict:
        return {"t": t[i] - decale, "qui": {m: i}, "douteux": i in suspects}

    evenements = [neuf(ordre[0], i, 0.0) for i in par[ordre[0]]]
    for m in ordre[1:]:
        libres, premier = list(par[m]), None
        while True:
            # Au premier tour, toute la rafale partage son décalage ; ensuite chaque son restant
            # peut prendre le sien, sauf les échos possibles, qui s'accrocheraient à n'importe quoi.
            if premier is None:
                trouve = _meilleur_decalage(t, libres, evenements, m, f, r.precision_s, suspects)
            else:
                surs = [i for i in libres if i not in suspects]
                ouverts = [e for e in evenements if not e["douteux"]]
                trouve = _meilleur_decalage(t, surs, ouverts, m, f, r.precision_s, suspects)
            if trouve is None:
                break
            _, delta, liens = trouve
            cibles = evenements if premier is None else ouverts
            premier = delta if premier is None else premier
            for i, e in liens:
                cibles[e]["qui"][m] = i
                cibles[e]["douteux"] &= i in suspects and len(liens) < 2
                libres.remove(i)
        evenements += [neuf(m, i, premier or 0.0) for i in libres]
    return sorted(evenements, key=lambda e: e["t"])


def regrouper(detections: pd.DataFrame, distances: pd.DataFrame, h: Horloges,
              r: Reglages = Reglages()) -> pd.DataFrame:  # noqa: B008  # fmt: skip
    """`detections` avec `heure` (commune), `evenement` et `echo` (rattaché au tir d'origine)."""
    noms = {m: k for k, m in enumerate(distances.index)}
    inconnus = set(detections["micro"]) - set(noms)
    if inconnus:
        raise ValueError(f"micros sans distance : {sorted(inconnus)}")
    d = detections.copy()
    d["heure"] = [float(h.heure_commune(m, t)) for m, t in zip(d["micro"], d["t"], strict=True)]
    d = d.sort_values(["heure", "micro"], kind="stable")
    t, micro = d["heure"].to_numpy(), d["micro"].map(noms).to_numpy(int)
    niveau = d["niveau"].to_numpy(float) if "niveau" in d else np.zeros(len(d))
    bouts = (float(t[0]), float(t[-1])) if len(t) else (0.0, 0.0)
    f = fenetres(distances, h, r, *bouts).to_numpy()
    numero, echo = np.full(len(d), -1), np.zeros(len(d), bool)
    n = 0
    paquet = _paquets(t, micro, f, r.rafale_s)
    suspects = _suspects(t, micro, niveau, r)
    for ids in pd.Series(range(len(d))).groupby(paquet).apply(list):
        evs = _evenements_du_paquet(t, micro, ids, f, r, suspects)
        for e in evs:
            if not e["douteux"]:
                numero[list(e["qui"].values())] = n
                n += 1
        for e in evs:
            if e["douteux"]:
                for i in e["qui"].values():
                    numero[i], echo[i] = numero[suspects[i]], True
    d["evenement"], d["echo"] = numero, echo
    return d


def episodes(heures, silence_s: float = 600.0) -> int:
    """Nombre d'épisodes de tir : un nouveau commence après `silence_s` secondes sans tir."""
    t = np.sort(np.asarray(heures, float))
    return int(_episodes(t, silence_s)[-1]) + 1 if len(t) else 0


def fenetre_fixe(detections: pd.DataFrame, largeur_s: float) -> np.ndarray:
    """Témoin simple : un événement s'ouvre, puis prend le premier son de chaque autre micro."""
    d = detections.reset_index(drop=True).sort_values("t", kind="stable")
    numero = np.full(len(d), -1)
    ouverts: list[tuple[float, set, int]] = []
    n = 0
    for i, m, t in zip(d.index, d["micro"], d["t"], strict=True):
        ouverts = [o for o in ouverts if t - o[0] <= largeur_s]
        libre = next((o for o in ouverts if m not in o[1]), None)
        if libre is None:
            libre = (t, set(), n)
            ouverts.append(libre)
            n += 1
        libre[1].add(m)
        numero[i] = libre[2]
    return numero


def erreurs(evenement, vrai) -> dict[str, int]:
    """Compare des événements à la vérité ; `vrai` < 0 : fausse détection, sans tir.

    `doubles` : événements en trop pour un même tir. `fusions` : tirs perdus dans l'événement d'un
    autre. Donc tirs comptés = tirs audibles + doubles − fusions. Un événement fait seulement de
    fausses détections n'est PAS compté ici : c'est le compte après une écoute qui les retire.
    """
    g = pd.DataFrame({"e": np.asarray(evenement), "v": np.asarray(vrai)})
    g = g[g["v"] >= 0].drop_duplicates()
    return {"audibles": g["v"].nunique(), "comptes": g["e"].nunique(),
            "doubles": int((g.groupby("v")["e"].nunique() - 1).sum()),
            "fusions": int((g.groupby("e")["v"].nunique() - 1).sum())}  # fmt: skip
