"""Étape 4, après l'écoute : ce que disent les réponses téléchargées de la page (PROTOCOLE.md).

    uv run --no-sync python scripts/erreurs_projets/bilan_reecoute.py --reponses <fichier.json>

Lit la première réponse de chaque extrait. Par groupe : combien contredisent l'étiquette, parmi les
réponses tranchées (présent ou absent), avec l'intervalle de Clopper et Pearson à 95 % ; les doutes
sont comptés à part. Le taux des extraits sans problème dit l'accord de l'auditeur avec les auteurs
des jeux : une étiquette douteuse contredite ne pèse que si ce taux est bas. Un extrait plus
court que son fichier sort de la part, quelle que soit la réponse : « absent » n'y dit rien du reste
du fichier, et ne retirer que cette réponse fausserait la part. Ces extraits sont comptés à part
(`coupes`), avec ceux où l'on entend présent ce que l'étiquette dit absent (`coupes_contredites`).
N'écrit rien, ne change aucune étiquette.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
import scores_hors_jeu as S

sys.path.append(str(S.ROOT / "scripts" / "reecoutes"))
from suspects import intervalle_exact  # noqa: E402

NOMS = {"douteuse": "étiquettes douteuses", "erreur": "erreurs du détecteur",
        "temoin": "extraits sans problème"}  # fmt: skip


def bilan(reponses: dict, liste: pd.DataFrame) -> pd.DataFrame:
    if {reponses["version"]} != set(liste["version"]):
        raise ValueError("ces réponses viennent d'une autre version de la page")
    premiere = {int(n): r["premiere"] for n, r in reponses["reponses"].items()}
    d = liste.assign(reponse=liste["numero"].map(premiere)).dropna(subset="reponse")
    coupe = d["fin_s"] - d["debut_s"] < d["duree_s"] - 0.5
    d["tranchee"] = (d["reponse"] != "doute") & ~coupe
    d["contredite"] = d["tranchee"] & ((d["reponse"] == "present") != (d["y"] == 1))
    d["coupe"] = coupe
    d["coupe_contredite"] = coupe & (d["reponse"] == "present") & (d["y"] == 0)
    g = d.groupby("groupe")
    t = g.agg(ecoutes=("numero", "size"), tranchees=("tranchee", "sum"),
              contredites=("contredite", "sum"), coupes=("coupe", "sum"),
              coupes_contredites=("coupe_contredite", "sum"))  # fmt: skip
    b = [intervalle_exact(int(r.contredites), int(r.tranchees)) for r in t.itertuples()]
    t["part"] = (t["contredites"] / t["tranchees"].where(t["tranchees"] > 0)).round(3)
    t["part_bas"], t["part_haut"] = (([round(x[i], 3) for x in b]) for i in (0, 1))
    return t.rename(index=NOMS)


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--reponses", type=Path, required=True)
    a.add_argument("--liste", type=Path, help="liste.csv de la page (sinon : celle du projet)")
    o = a.parse_args(argv)
    r = json.loads(o.reponses.read_text(encoding="utf-8"))
    if r["projet"] not in S.P.PROJETS:
        raise SystemExit(f"projet inconnu : {r['projet']!r}")
    S.P.console_utf8()
    liste = o.liste or S.SORTIE / r["projet"] / "page" / "liste.csv"
    print(bilan(r, pd.read_csv(liste)).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
