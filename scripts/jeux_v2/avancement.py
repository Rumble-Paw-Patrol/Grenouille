"""Où en est l'écoute, sans rien dévoiler : pilote, complément du test, réécoutes.

    uv run --no-sync python scripts/jeux_v2/avancement.py
    uv run --no-sync python scripts/jeux_v2/avancement.py --reecoutes-depuis 2027-01-04

Lecture seule. N'ouvre que les files d'écoute (`candidats.csv`) et la base : ni `tirage.csv`, ni
`cadre.parquet`, ni un score. Ne lit pas le verrou du jugement et ne juge rien.

Pour le pilote écouté en entier, donne le nombre d'enregistrements positifs, douteux et négatifs,
avec la règle du jugement (`commun_jeux.verite_extraits` : intervalle encore valable, A. blanci
sûr). Pour le reste du complément, seulement ce qui reste à écouter. Un enregistrement est écouté
quand ses 2 minutes sont couvertes par des réponses, comme dans `mesurer.py`.

Réécoutes : un extrait est refait quand Léonard l'a renvoyé en entier depuis la date donnée (jour
de Guyane). Le poste, lui, marque déjà ces extraits comme écoutés avant la réécoute.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import commun_jeux as J
import mesurer as M
import pandas as pd

PILOTE, SUITE = "test_v2_pilote", "test_v2"
REECOUTES = J.ROOT / "rapports" / "autonomie-noel" / "reecoutes" / "file"
FUSEAU = "America/Cayenne"


def lire(chemin: Path) -> pd.DataFrame | None:
    """La file, ou None si elle n'est pas encore copiée."""
    return pd.read_csv(chemin, dtype={"recording_id": str}) if chemin.is_file() else None


def manquants(file: pd.DataFrame, lus: pd.DataFrame) -> list[int]:
    """Numéros (dès 1, ceux du poste) des extraits de la file que les réponses ne couvrent pas en
    entier. Comme `mesurer.py`, ne compte que les files tirées par plan (`source` = « plan »)."""
    plan = lus[lus["source"] == "plan"]
    par = dict(list(plan.groupby("recording_id")))
    out = []
    for i, x in enumerate(file.itertuples(), 1):
        g = par.get(x.recording_id)
        if g is None:
            out.append(i)
            continue
        debut, fin = x.offset_s, x.offset_s + x.dur_s
        # ramené au début de l'extrait : `secondes_ecoutees` compte à partir de 0
        g = g.assign(
            start_s=g["start_s"].clip(debut, fin) - debut, end_s=g["end_s"].clip(debut, fin) - debut
        )
        if M.secondes_ecoutees(g)[x.recording_id] < x.dur_s - M.TOLERANCE_S:
            out.append(i)
    return out


def verites(file: pd.DataFrame, lus: pd.DataFrame, iv: pd.DataFrame) -> pd.Series:
    """1, 0 ou -1 (douteux) par enregistrement de la file : la règle du jugement."""
    e = J.en_extraits(file["recording_id"].unique())
    return J.reunir_extraits(pd.Series(J.verite_extraits(e, lus, iv)), e["recording_id"])


def refaits(file: pd.DataFrame, lus: pd.DataFrame, depuis: str) -> list[bool]:
    """Pour chaque extrait : Léonard l'a-t-il renvoyé en entier depuis ce jour ?"""
    quand = pd.to_datetime(lus["created_at"], utc=True, format="mixed")
    siens = lus["annotator"].fillna("").str.casefold() == "léonard"
    g = lus[siens & (quand >= pd.Timestamp(depuis, tz=FUSEAU))]
    return [
        bool(
            (
                (g["recording_id"] == x.recording_id)
                & (g["start_s"] <= x.offset_s + 0.05)
                & (g["end_s"] >= x.offset_s + x.dur_s - 0.05)
            ).any()
        )
        for x in file.itertuples()
    ]


def _numeros(n: list[int], montres: int = 12) -> str:
    return ", ".join(map(str, n[:montres])) + (" …" if len(n) > montres else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reecoutes-depuis", metavar="AAAA-MM-JJ",
                    help="compter les réécoutes faites depuis ce jour")  # fmt: skip
    args = ap.parse_args()
    _, con = J.ouvrir()
    lus, iv = J.annotations(con)
    for nom in (PILOTE, SUITE):
        file = lire(J.ANNOTATIONS / "files_ecoute" / nom / "candidats.csv")
        if file is None:
            print(f"{nom} : pas encore copiée dans files_ecoute/")
            continue
        reste = manquants(file, lus)
        print(f"{nom} : {len(file) - len(reste)} extraits écoutés sur {len(file)}")
        if reste:
            print(f"  à écouter, numéros du poste : {_numeros(reste)}")
        elif nom == PILOTE:
            y = verites(file, lus, iv)
            print(
                f"  pilote terminé. Enregistrements positifs : {(y == 1).sum()}, "
                f"douteux : {(y == -1).sum()}, négatifs : {(y == 0).sum()} "
                "(intervalle encore valable, A. blanci sûr ; douteux : « A. blanci ? » seul)"
            )
        else:
            print("  file terminée")
    if args.reecoutes_depuis:
        for nom in ("reecoutes_entrainement", "reecoutes_test"):
            file = lire(REECOUTES / nom / "candidats.csv")
            if file is None:
                print(f"{nom} : file introuvable")
                continue
            fait = refaits(file, lus, args.reecoutes_depuis)
            reste = [i for i, f in enumerate(fait, 1) if not f]
            print(f"{nom} : {sum(fait)} extraits refaits sur {len(file)}")
            if reste:
                print(f"  à refaire, numéros du poste : {_numeros(reste)}")


if __name__ == "__main__":
    main()
