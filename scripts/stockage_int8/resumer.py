"""Étape 3 : tableaux du rapport, tirés des seuls fichiers de résultats (`resultats/<encodeur>/`).

Écrit `resultats/tableaux.md` : tailles, fidélité géométrique, effet sur la tête. Taille d'un
format = octets après zstd sur les blocs tirés (`tailles.csv`), rapportés au float16 brut des
mêmes blocs ; « / Parquet » rapporte ce même ratio à celui du Parquet actuel du stock entier
(octets de la colonne `emb`, `partitions.csv`) ; « Go (stock) » l'extrapole au stock entier.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

ORDER = (
    "f16", "f16_m7", "f16_m5", "f16_m3", "int8_dim", "int8_vec", "int6_dim", "int5_dim",
    "int4_dim", "int4_vec", "pca512", "pca256", "pca128", "pca64",
)  # fmt: skip


def pct(x: float) -> str:
    return f"{100 * x:.0f} %" if np.isfinite(x) else "—"


def num(x: float, d: int = 3) -> str:
    return f"{x:.{d}f}".replace(".", ",") if np.isfinite(x) else "—"


def interval(r: pd.Series) -> str:
    if not np.isfinite(r.get("diff", np.nan)):
        return "—"
    s = f"{r['diff']:+.3f} [{r['lo']:+.3f} ; {r['hi']:+.3f}]"
    return s.replace(".", ",")


def sizes(folder: Path, dim: int) -> pd.DataFrame:
    t = pd.read_csv(folder / "tailles.csv")
    parts = pd.read_csv(folder / "partitions.csv")
    raw_stock = float(parts["n"].sum()) * dim * 2
    parquet_ratio = parts["emb_parquet_bytes"].sum() / raw_stock
    per_block = t[t["format"] == "f16"].groupby("level")["n"].sum().iloc[0] * dim * 2
    out = []
    for name in ORDER:
        sub = t[t["format"] == name]
        if sub.empty:
            continue
        row = {"format": name}
        for level, g in sub.groupby("level"):
            r = g["bytes"].sum() / per_block
            row[f"zstd{level}"] = r
            row[f"zstd{level}_parquet"] = r / parquet_ratio
            row[f"zstd{level}_go"] = r * raw_stock / 1e9
        row["colonne"] = bool(sub["layout"].mean() > 0.5)
        out.append(row)
    df = pd.DataFrame(out)
    df.attrs |= {"parquet_ratio": parquet_ratio, "parquet_go": parquet_ratio * raw_stock / 1e9}
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--resultats", required=True, type=Path)
    args = ap.parse_args()
    lines = ["# Tableaux générés par resumer.py (ne pas éditer à la main)", ""]
    for folder in sorted(p for p in args.resultats.iterdir() if p.is_dir()):
        info = json.loads((folder / "extraction.json").read_text("utf-8"))
        run = json.loads((folder / "execution.json").read_text("utf-8"))
        dim = int(info["dim"])
        lines += [f"## {folder.name}", ""]
        lines += [
            f"Stock : {info['n_fenetres_stock']} fenêtres en {info['n_partitions']} partitions, "
            f"dimension {dim}. Empreinte des labels {info['empreinte_labels']}, commit "
            f"{info['commit'][:7]}, versions {info['versions']}. Tirage avec remise de "
            f"micros : {run['n_boot']} tirages ; précision plancher {run['precision_plancher']}.",
            "",
        ]
        sz = sizes(folder, dim)
        lines += [
            f"### Tailles (Parquet actuel : {pct(sz.attrs['parquet_ratio'])} du float16 brut, "
            f"{num(sz.attrs['parquet_go'], 1)} Go de colonne `emb`)",
            "",
            "| Format | zstd 3 / brut | zstd 3 / Parquet | zstd 19 / brut | zstd 19 / Parquet "
            "| zstd 19, Go (stock) | Disposition |",
            "|---|---|---|---|---|---|---|",
        ]
        for _, r in sz.iterrows():
            lines.append(
                f"| {r['format']} | {pct(r['zstd3'])} | {pct(r['zstd3_parquet'])} | "
                f"{pct(r['zstd19'])} | {pct(r['zstd19_parquet'])} | {num(r['zstd19_go'], 1)} | "
                f"{'colonne' if r['colonne'] else 'ligne'} |"
            )
        fid = pd.read_csv(folder / "fidelite.csv").set_index("format")
        lines += [
            "",
            "### Fidélité géométrique (échantillon aléatoire du stock)",
            "",
            "| Format | n | cos min | cos c1 | cos c5 | cos médian | cos min (étiquetées) "
            "| écart de norme médian | c99 | max | 10 voisins gardés | variance gardée |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for name in [n for n in ORDER if n in fid.index]:
            r = fid.loc[name]
            lines.append(
                f"| {name} | {int(r['n_echantillon'])} | {num(r['cos_min'], 5)} | "
                f"{num(r['cos_p1'], 5)} | {num(r['cos_p5'], 5)} | {num(r['cos_p50'], 5)} | "
                f"{num(r['cos_min_etiquetees'], 5)} | {pct(r['norme_err_p50'])} | "
                f"{num(100 * r['norme_err_p99'], 2)} % | {num(100 * r['norme_err_max'], 2)} % | "
                f"{pct(r['knn10'])} | {pct(r.get('variance_gardee', np.nan))} |"
            )
        t = pd.read_csv(folder / "tetes.csv")
        for split, title in (("cv", "validation croisée groupée par micro"), ("test", "test_v1")):
            lines += [
                "",
                f"### Tête logistique, {title} (différence avec le float16, intervalle à 95 %)",
                "",
                "| Format | Cas | AP fenêtre | Δ AP fenêtre | AP enregistrement "
                "| Δ AP enregistrement | Rappel | Δ rappel |",
                "|---|---|---|---|---|---|---|---|",
            ]
            sub = t[t["jeu"] == split]
            for name in [n for n in ORDER if n in set(sub["format"])]:
                for case in ("reduit", "transfert"):
                    g = sub[(sub["format"] == name) & (sub["cas"] == case)].set_index("metrique")
                    if g.empty:
                        continue
                    lines.append(
                        f"| {name} | {case} | {num(g.loc['ap_fenetre', 'valeur'])} | "
                        f"{interval(g.loc['ap_fenetre'])} | "
                        f"{num(g.loc['ap_enregistrement', 'valeur'])} | "
                        f"{interval(g.loc['ap_enregistrement'])} | "
                        f"{num(g.loc['rappel', 'valeur'])} | {interval(g.loc['rappel'])} |"
                    )
            if split == "cv":
                d = t[(t["jeu"] == "cv") & (t["metrique"] == "decisions_changees")]
                pos = t[(t["jeu"] == "cv") & (t["metrique"] == "ap_fenetre")]
                n = int(pos["n_micros"].dropna().iloc[0]) if len(pos) else 0
                lines += [
                    "",
                    f"Micros tirés : {n}. Décisions changées au seuil (fenêtres, cv) : "
                    + ", ".join(
                        f"{r['format']}/{r['cas']} {int(r['valeur'])}" for _, r in d.iterrows()
                    ),
                ]
        lines.append("")
    (args.resultats / "tableaux.md").write_text("\n".join(lines), "utf-8")
    print(f"écrit : {args.resultats / 'tableaux.md'}")


if __name__ == "__main__":
    main()
