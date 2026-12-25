# ruff: noqa: E501  (textes du rapport sur une ligne)
"""Comparaison des modèles du registre sur test_v1, avec BlanciNet : écrit
`documentation/modeles/comparaison.md`.

Modèles : ceux du registre (`documentation/modeles/registre.yaml`) dont les sorties sont dans
`<reports>/comparaison_biophonia/<dossier>/` (`test.parquet` : fenêtres de 3 s de la grille de
BlanciNet ; `test_natif.parquet` : fenêtres propres à l'encodeur ; écrits par
`scripts/comparaison_biophonia/blancibird_v0_1.py`).

Vérité : les intervalles annotés par Léonard dans test_v1. Unités :
1. fenêtre de 3 s (débuts 0, 3, 6… s : celles de BlanciNet). Un modèle à fenêtres de 5 s y prend
   le maximum de ses fenêtres qui en recouvrent au moins 1,5 s (biais : il voit plus de contexte) ;
2. extrait de 30 s et enregistrement de 2 min : positif s'il contient une fenêtre chantée ; score =
   maximum des fenêtres de 3 s qu'il contient. Mêmes unités pour tous, sans conversion ;
3. fenêtres natives : chaque modèle sur sa propre grille (BirdNET 3 s au pas de 1,5 s, Perch 5 s au
   pas de 2,5 s), étiquetées par la même règle des intervalles ; ni BlanciNet ni même unité.
Fausses alarmes à RNRT (site sans A. blanci) **à rappel égal** : pour chaque modèle, le seuil qui
trouve la part voulue des chants (sur les mêmes unités chantées pour tous), puis le nombre
d'unités de RNRT au-dessus. Ces seuils sont lus sur le test : outil de comparaison, pas seuil
d'usage. Seules les unités notées par tous les modèles comparés sont gardées.

Propre à Blanci (registre, test_v1, BlanciNet) : refusé, avec un message, pour un autre détecteur
(`KIT_DETECTEUR`) ou sans aucun modèle du registre dans ses rapports (F48 de l'audit de
portabilité) ; un autre détecteur compare ses concurrents avec `scripts/tirs_pluie_kwata/comparer.py`.

    uv run python scripts/modeles/comparer.py
"""

from __future__ import annotations

import os
import re
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.metrics import average_precision_score, roc_auc_score

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import config_path, default_user_config, load_config

RACINE = Path(__file__).resolve().parents[2]
REGISTRE = RACINE / "documentation" / "modeles" / "registre.yaml"
SORTIE = REGISTRE.with_name("comparaison.md")
RAPPELS = (0.5, 0.8, 0.9, 0.95, 1.0)
BN = "BlanciNet"


def modeles(reports: Path) -> list[tuple[str, Path]]:
    reg = yaml.safe_load(REGISTRE.read_text(encoding="utf-8"))
    out = []
    for m in reg["modeles"]:
        sortie = str(m["artefacts"].get("sorties", ""))
        trouve = re.search(r"comparaison_biophonia/(\w+)", sortie)
        if trouve and (reports / "comparaison_biophonia" / trouve[1] / "test.parquet").exists():
            out.append((m["nom"], reports / "comparaison_biophonia" / trouve[1]))
    return out


def table_3s(liste) -> pd.DataFrame:
    """Une ligne par fenêtre de 3 s notée par tous les modèles, une colonne par modèle."""
    t = None
    for nom, dossier in liste:
        d = pd.read_parquet(dossier / "test.parquet")
        if t is None:
            t = d[["window_id", "recording_id", "span_id", "niveau", "point", "y", "statut_bn",
                   "blancinet"]].rename(columns={"blancinet": BN})  # fmt: skip
        t = t.merge(d[["window_id", "modele"]].rename(columns={"modele": nom}), on="window_id")
    return t.dropna(subset=[n for n, _ in liste]).reset_index(drop=True)


def unites(t: pd.DataFrame, cle: str | None, cols: list[str]) -> pd.DataFrame:
    if cle is None:
        return t
    agg = {"y": ("y", "max"), "niveau": ("niveau", "first"), "point": ("point", "first"),
           "statut_bn": ("statut_bn", "first")} | {c: (c, "max") for c in cols}  # fmt: skip
    return t.groupby(cle).agg(**agg).reset_index()


def mesures(d: pd.DataFrame, cols: list[str]) -> dict:
    y = d["y"].to_numpy()
    out = {"unités": len(d), "chantées": int(y.sum()),
           "points chantés": int(d.loc[d["y"] == 1, "point"].nunique())}  # fmt: skip
    for c in cols:
        ok = 0 < y.sum() < len(y)
        out[f"AP {c}"] = average_precision_score(y, d[c]) if ok else np.nan
        out[f"AUC {c}"] = roc_auc_score(y, d[c]) if ok else np.nan
    return out


def alarmes(chants: pd.DataFrame, rnrt: pd.DataFrame, cols: list[str]) -> list[dict]:
    """Unités de RNRT au-dessus du seuil qui trouve la part `r` des unités chantées."""
    out = []
    for r in RAPPELS:
        ligne = {"rappel": r}
        for c in cols:
            s = np.sort(chants[c].to_numpy())[::-1]
            seuil = s[int(np.ceil(r * len(s))) - 1]
            if c == BN and seuil <= 0:  # sous 0,1 : BlanciNet n'a pas de score
                ligne[c] = "impossible"
                continue
            n = int((rnrt[c] >= seuil).sum())
            ligne[c] = f"{n} ({100 * n / len(rnrt):.1f} %)".replace(".", ",")
        out.append(ligne)
    return out


def fr(x) -> str:
    if isinstance(x, float):
        return "—" if np.isnan(x) else f"{x:.2f}".replace(".", ",")
    return f"{x:,}".replace(",", " ") if isinstance(x, int) else str(x)


def md_table(rows: list[dict]) -> list[str]:
    cols = list(rows[0])
    return ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols),
            *["| " + " | ".join(fr(r[c]) for c in cols) + " |" for r in rows]]  # fmt: skip


AUTRE_DETECTEUR = (
    "comparez ses concurrents avec uv run python scripts/tirs_pluie_kwata/comparer.py "
    "--detecteur <nom ou chemin>"
)


def main() -> None:
    cfg = load_config(default_user_config())
    nom = cfg["detecteur"]["nom"]
    if nom != "Blanci":  # F48 : registre, test_v1 et BlanciNet sont ceux de Blanci
        raise SystemExit(
            f"{nom} : ce script compare les modèles du registre de Blanci sur test_v1 ; "
            + AUTRE_DETECTEUR
        )
    reports = config_path(cfg, "reports")
    liste = modeles(reports)
    if not liste:
        raise SystemExit(
            f"aucun modèle du registre ({REGISTRE.relative_to(RACINE).as_posix()}) n'a ses "
            f"sorties sous {reports / 'comparaison_biophonia'} (test.parquet) : lancer "
            "scripts/comparaison_biophonia/blancibird_v0_1.py d'abord ; pour un autre "
            "détecteur, " + AUTRE_DETECTEUR
        )
    noms = [n for n, _ in liste]
    t = table_3s(liste)
    perim = t["statut_bn"] != "hors_perimetre"
    out = [
        "# Comparaison des modèles sur test_v1",
        "",
        f"Généré le {date.today():%d/%m/%Y} par `uv run python scripts/modeles/comparer.py` (ne pas éditer). Vérité : les intervalles annotés par Léonard dans test_v1, jamais appris par les modèles du projet comparés ici ; les données d'entraînement de BlanciNet ne sont pas connues. AP = précision moyenne (aire sous la courbe précision-rappel) : aucune notion de seuil, elle résume le classement des scores. Seules les unités notées par tous les modèles sont gardées. Modèles : {', '.join(noms)} ; BlanciNet seulement dans son périmètre (relevés qu'il a traités, niveaux 1 et 2), score 0 sous 0,1.",
        "",
        "**Réserve générale** : dans le périmètre de BlanciNet, les chants ne viennent que de 2 micros de Mataroni ; sur tout test_v1, de quelques points (colonne « points chantés »). Les écarts entre modèles proches n'y sont pas démontrables.",
        "",
    ]
    for titre, cle, note in (
        (
            "Fenêtres de 3 s",
            None,
            "Débuts 0, 3, 6… s. **Biais** : Blanciperch (fenêtres de 5 s) y prend le maximum de ses fenêtres qui recouvrent au moins 1,5 s de la fenêtre de 3 s, donc voit plus de contexte que les autres.",
        ),
        (
            "Extraits de 30 s",
            "span_id",
            "Un extrait est chanté s'il contient une fenêtre chantée ; score = maximum de ses fenêtres. Mêmes unités pour tous.",
        ),
        (
            "Enregistrements de 2 min",
            "recording_id",
            "Un enregistrement de test_v1 est écouté en entier (quatre extraits) ; chanté s'il contient une fenêtre chantée ; score = maximum.",
        ),
    ):
        out += [f"## {titre}", "", note, ""]
        rows = []
        for portee, d, cols in (("test_v1 complet", t, noms),
                                ("périmètre BlanciNet", t[perim], [*noms, BN])):  # fmt: skip
            u = unites(d, cle, cols)
            for niveau, g in [("tous niveaux", u), *u.groupby("niveau")]:
                m = mesures(g, cols)
                if m["chantées"] == 0:
                    continue
                rows.append({"jeu": portee, "niveau": niveau, "unités": m["unités"],
                             "chantées": m["chantées"], "points chantés": m["points chantés"],
                             **{f"AP {c}": m[f"AP {c}"] for c in cols}})  # fmt: skip
        cols_all = list(dict.fromkeys(k for r in rows for k in r))
        out += [*md_table([{c: r.get(c, "—") for c in cols_all} for r in rows]), ""]
        out += [f"### Fausses alarmes à RNRT à rappel égal ({titre.lower()})", ""]
        out += [
            "Pour chaque modèle, seuil qui trouve la part indiquée des unités chantées, puis nombre d'unités de RNRT (aucun chant) au-dessus. BlanciNet : chants du niveau 1 dans son périmètre ; au-delà de la part qu'il note à 0,1 ou plus, impossible. Les modèles seuls : tous les chants de test_v1.",
            "",
        ]
        u = unites(t, cle, [*noms, BN])
        rnrt = u[u["niveau"] == "niveau2"]
        avec_bn = u[(u["y"] == 1) & (u["statut_bn"] != "hors_perimetre")]
        out += [f"Avec BlanciNet ({len(avec_bn)} unités chantées, {len(rnrt)} unités à RNRT) :", ""]
        out += [*md_table(alarmes(avec_bn, rnrt, [*noms, BN])), ""]
        tous = u[u["y"] == 1]
        out += [
            f"Modèles du projet, tous les chants de test_v1 ({len(tous)} unités chantées) :",
            "",
        ]
        out += [*md_table(alarmes(tous, rnrt, noms)), ""]

    out += [
        "## Fenêtres natives",
        "",
        "Chaque modèle sur sa propre grille, sans conversion : BirdNET fenêtres de 3 s au pas de 1,5 s, Perch fenêtres de 5 s au pas de 2,5 s. Même vérité (règle des intervalles). Les unités ne sont pas les mêmes d'un encodeur à l'autre : une fenêtre de 5 s contient plus souvent un bout de chant (part de fenêtres chantées plus haute, AP du hasard plus haute). Comparer avec cette réserve.",
        "",
    ]
    rows = []
    for nom, dossier in liste:
        n = dossier / "test_natif.parquet"
        if not n.exists():
            continue
        d = pd.read_parquet(n).dropna(subset=["modele"])
        for niveau, g in [("tous niveaux", d), *d.groupby("niveau")]:
            if g["y"].sum() == 0:
                continue
            m = mesures(g, ["modele"])
            rows.append({"modèle": nom, "niveau": niveau, "fenêtres": m["unités"],
                         "chantées": m["chantées"],
                         "part chantée (AP du hasard)": f"{100 * g['y'].mean():.1f} %".replace(".", ","),
                         "AP": m["AP modele"], "AUC": m["AUC modele"]})  # fmt: skip
    out += [*md_table(rows), ""]
    SORTIE.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"écrit : {SORTIE}")


if __name__ == "__main__":
    main()
