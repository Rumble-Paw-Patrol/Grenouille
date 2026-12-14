"""Sites des sons du jeu `reference` qui ne se lisent pas dans leur dossier.

L'inventaire ne déduit pas de site sous `audio/reference/`, et les chants dirigés avaient hérité
du site de leur ancien dossier (`Trésor 20022024`). Ce script pose en base le site dit par le nom
du fichier et déplace les fenêtres déjà encodées : les stocks d'embeddings sont rangés par
`jeu/site/mois`, un site changé en base seul les ferait réencoder en double. Rejouable (après un
réinventaire `--force`, qui efface ces sites) ; sans `--appliquer`, rien n'est écrit.

    uv run python scripts/reference/sites.py [--appliquer]
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

os.environ.setdefault("KIT_DETECTEUR", "blanci")  # kit lit le détecteur à l'import

from kit.core.config import config_path, load_config  # noqa: E402
from kit.core.db import connect  # noqa: E402
from kit.embedding.channels import drop_from_partition  # noqa: E402
from kit.embedding.store import EmbeddingStore  # noqa: E402

FOLDER = "audio/reference/chants_diriges"
SITES = {
    "A blanci nlle station 1_Molokoi.WAV": "Molokoi",
    "Anomaloglossus blanci_Molokoi_nov 2023.WAV": "Molokoi",
    "Anomaloglossus blanci_Molokoi_nov 2023 2.WAV": "Molokoi",
    "Anomaloglossus blanci_Diamant 2022.wav": "Diamant",
    "A sp blanci Patawa DAT 03 prg 21a.wav": "Kaw",  # Patawa est à Kaw (Léonard, 14/12/2026)
}
OTHER_STOCKS = (Path("F:/data/embeddings"),)  # stocks hors de paths.embeddings


def move_windows(root: Path, targets: dict[str, str], apply: bool) -> None:
    """Passe les fenêtres de `targets` ({recording_id: site}) sous leur site, stock par stock."""
    for directory in sorted(p for p in root.iterdir() if (p / "reference").is_dir()):
        store = EmbeddingStore(root, directory.name)
        for path in list(store.fragments({"dataset": "reference"})):
            old, month = path.parent.name, path.stem.split(".part-")[0]
            meta, emb = store.read(path)
            for site in sorted(set(targets.values())):
                ids = [rid for rid, s in targets.items() if s == site and s != old]
                moved = meta["recording_id"].isin(ids).to_numpy()
                if not moved.any():
                    continue
                print(f"  {directory.name} : {moved.sum()} fenêtres {old} → {site} ({month})")
                if apply:
                    store.write(meta[moved], emb[moved], "reference", site, month)
                    drop_from_partition(store, "reference", old, month, ids)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--appliquer", action="store_true", help="sans elle, montre seulement")
    apply = parser.parse_args().appliquer
    cfg = load_config(detecteur="Blanci")
    con = connect(config_path(cfg, "db"))
    targets: dict[str, str] = {}
    for name, site in SITES.items():
        row = con.execute(
            "SELECT recording_id, site FROM recordings WHERE path = ?", (f"{FOLDER}/{name}",)
        ).fetchone()
        if row is None:
            raise SystemExit(f"pas en base : {FOLDER}/{name}")
        targets[row[0]] = site
        if row[1] != site:
            print(f"  base : {name} : {row[1]} → {site}")
    # Les fenêtres d'abord : interrompu, le site en base n'est pas encore changé et tout se refait.
    for root in (config_path(cfg, "embeddings"), *OTHER_STOCKS):
        if root.is_dir():
            move_windows(root, targets, apply)
    if apply:
        con.executemany(
            "UPDATE recordings SET site = ? WHERE recording_id = ?",
            [(site, rid) for rid, site in targets.items()],
        )
        con.commit()


if __name__ == "__main__":
    main()
