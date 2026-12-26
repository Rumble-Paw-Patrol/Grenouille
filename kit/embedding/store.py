"""Stockage des embeddings : Parquet partitionné <encodeur>/<jeu>/<site>/<aaaamm>.parquet (§13.3).

Colonnes : window_id, recording_id, offset_s, emb (liste de taille fixe float16[dim]) ; `gated`
(booléen) dans un stock encodé avec des portes : une fenêtre arrêtée a un embedding nul, jamais
appris, et le score le plus bas (traitement du signal en amont,
`kit/heads/signal_processing.py`).

Pendant un encodage, les fenêtres arrivent par morceaux `<aaaamm>.part-<n>.parquet` (`append`),
lus comme leur partition et fondus dans son fichier en fin de partition (`consolidate`).
"""

from __future__ import annotations

import os
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

META_COLUMNS = ["window_id", "recording_id", "offset_s"]
GATED = "gated"  # colonne optionnelle : fenêtre arrêtée par une porte (seuillage en amont)
PARTITION_KEYS = ("dataset", "site", "month")
PART_MARK = ".part-"  # <aaaamm>.part-<n>.parquet : morceau en attente de `consolidate`
# Dictionnaire pour les identifiants seulement : sur les embeddings (presque tous distincts),
# il ralentit l'écriture d'un tiers et la lecture d'un facteur 4 sans rien gagner en taille.
WRITE_OPTIONS = {"use_dictionary": ["window_id", "recording_id"]}


LOCK_NAME = ".encodage.verrou"  # S96 : un seul encodage à la fois par stock


class StockBusy(RuntimeError):
    """Un autre processus vivant encode déjà ce stock (`stock_lock`)."""


def _holder(path: Path) -> tuple[int, str] | None:
    """(PID, heure) écrits dans un verrou, None s'il ne se lit pas."""
    try:
        pid, _, since = path.read_text(encoding="utf-8").strip().partition(" ")
        return int(pid), since
    except (OSError, ValueError):
        return None


def _alive(pid: int) -> bool:
    """Le processus `pid` existe-t-il ? Sans psutil : tenu pour vivant (rien n'est repris)."""
    try:
        import psutil
    except ImportError:
        return True
    return psutil.pid_exists(pid)


@contextmanager
def stock_lock(directory: Path) -> Iterator[Path]:
    """Verrou exclusif d'un stock pendant un encodage (S96 de l'audit de portabilité : deux
    `embed` du même stock, lanceur double-cliqué ou `lancer.py` pendant la chaîne, laissaient
    un morceau déjà fondu, compté deux fois au score). Fichier `<stock>/.encodage.verrou` créé
    en exclusif, qui porte le PID et l'heure ; un verrou dont le processus est mort (coupure,
    fenêtre fermée) est repris. Tenu par un processus vivant : `StockBusy`, qui le nomme.
    Retiré à la sortie, erreur comprise."""
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / LOCK_NAME
    for _ in range(3):
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            holder = _holder(path)
            if holder is None or _alive(holder[0]):
                pid, since = holder or ("?", "?")
                raise StockBusy(
                    f"stock {directory.name} : un encodage est déjà en cours (processus {pid}, "
                    f"depuis {since}). Attendre sa fin ; si aucun encodage ne tourne plus, "
                    f"effacer {path}"
                ) from None
            path.unlink(missing_ok=True)  # processus mort : verrou repris
            continue
        stamp = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(f"{os.getpid()} {stamp}\n")
        break
    else:
        raise StockBusy(f"stock {directory.name} : verrou {path} impossible à prendre")
    try:
        yield path
    finally:
        path.unlink(missing_ok=True)


def gated_mask(meta: pd.DataFrame) -> np.ndarray:
    """Fenêtres arrêtées par une porte (toutes à False dans un stock sans portes)."""
    if GATED not in meta:
        return np.zeros(len(meta), dtype=bool)
    return meta[GATED].astype("boolean").fillna(False).to_numpy(dtype=bool)


def _as_set(value: str | list[str] | None) -> set[str] | None:
    if value is None:
        return None
    return {value} if isinstance(value, str) else set(value)


def _table(meta: pd.DataFrame, emb: np.ndarray) -> pa.Table:
    values = pa.array(emb.reshape(-1), type=pa.float16())
    return pa.Table.from_pandas(meta, preserve_index=False).append_column(
        "emb", pa.FixedSizeListArray.from_arrays(values, emb.shape[1])
    )


REPLACE_WAIT_S = 5.0  # durée des nouveaux essais de `_insist`
REPLACE_PAUSE_S = 0.1  # entre deux essais


def _insist(action: Callable[[], object]) -> None:
    """Remplace ou efface un fichier du stock. Sous Windows, c'est refusé (`PermissionError`)
    tant qu'un autre programme le lit (score, tableau de bord) : nouveaux essais pendant
    `REPLACE_WAIT_S`, puis l'erreur. Rien n'est perdu alors : la reprise refait la fonte."""
    end = time.monotonic() + REPLACE_WAIT_S
    while True:
        try:
            action()
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(REPLACE_PAUSE_S)


def _write_atomic(table: pa.Table, path: Path) -> None:
    """Écriture atomique : pas de fichier à moitié écrit."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".parquet.tmp")
    pq.write_table(table, tmp, **WRITE_OPTIONS)
    _insist(partial(tmp.replace, path))


def _merged(
    old: tuple[pd.DataFrame, np.ndarray], new: tuple[pd.DataFrame, np.ndarray]
) -> tuple[pd.DataFrame, np.ndarray]:
    """`old` suivi de `new` ; une fenêtre de `old` reprise dans `new` est remplacée."""
    (old_meta, old_emb), (meta, emb) = old, new
    keep = ~old_meta["window_id"].isin(meta["window_id"]).to_numpy()
    meta = pd.concat([old_meta[keep], meta], ignore_index=True)
    if GATED in meta:
        meta[GATED] = meta[GATED].astype("boolean").fillna(False).astype(bool)
    return meta, np.concatenate([old_emb[keep], emb]).astype(np.float16, copy=False)


@dataclass
class EmbeddingStore:
    root: Path  # data/embeddings
    encoder_id: str

    @property
    def directory(self) -> Path:
        return Path(self.root) / self.encoder_id

    def partition_path(self, dataset: str, site: str, month: str) -> Path:
        return self.directory / dataset / site / f"{month}.parquet"

    def write(
        self, meta: pd.DataFrame, emb: np.ndarray, dataset: str, site: str, month: str
    ) -> Path:
        """Ajoute des fenêtres à une partition ; une fenêtre déjà présente est remplacée."""
        if len(meta) != len(emb):
            raise ValueError("meta et emb n'ont pas le même nombre de lignes")
        path = self.partition_path(dataset, site, month)
        columns = META_COLUMNS + ([GATED] if GATED in meta else [])
        meta = meta[columns].reset_index(drop=True)
        emb = np.asarray(emb, dtype=np.float16)
        if path.exists():
            meta, emb = _merged(self.read(path), (meta, emb))
        _write_atomic(_table(meta, emb), path)
        return path

    def part_paths(self, dataset: str, site: str, month: str) -> list[Path]:
        """Morceaux d'une partition pas encore fondus dans son fichier, dans l'ordre d'écriture."""
        directory = self.partition_path(dataset, site, month).parent
        return sorted(directory.glob(f"{month}{PART_MARK}*.parquet"))

    def append(
        self, meta: pd.DataFrame, emb: np.ndarray, dataset: str, site: str, month: str
    ) -> Path:
        """Ajoute des fenêtres à une partition sans la relire : elles vont dans un morceau
        `<aaaamm>.part-<n>.parquet`, à côté de son fichier.

        `write` relit et réécrit toute la partition : 42 s et 8 Go de mémoire pour ajouter 50
        enregistrements à une partition de 0,9 Go (Mataroni, janvier 2026, à mi-encodage), contre
        0,2 s ici. Un morceau se lit comme la partition (`fragments`) ; `consolidate` les fond
        dans son fichier.
        """
        if len(meta) != len(emb):
            raise ValueError("meta et emb n'ont pas le même nombre de lignes")
        columns = META_COLUMNS + ([GATED] if GATED in meta else [])
        parts = self.part_paths(dataset, site, month)
        number = int(parts[-1].stem.split(PART_MARK)[1]) + 1 if parts else 1
        base = self.partition_path(dataset, site, month)
        base.parent.mkdir(parents=True, exist_ok=True)
        # S96 : numéro pris par création exclusive, jamais deux fois le même. La réservation
        # porte un nom que ni `fragments` ni `part_paths` ne lisent (`.reserve`, pas `.parquet`) :
        # un lecteur ou une reprise après coupure ne voit jamais de morceau vide ou à moitié
        # écrit. Une réservation laissée par une coupure (0 octet) fait seulement sauter son numéro.
        while True:
            path = base.with_name(f"{month}{PART_MARK}{number:06d}.parquet")
            reserve = path.with_suffix(".reserve")
            try:
                os.close(os.open(reserve, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            except FileExistsError:
                number += 1
                continue
            if not path.exists():  # un autre passage a publié ce numéro, puis libéré sa réserve
                break
            reserve.unlink(missing_ok=True)
            number += 1
        table = _table(meta[columns].reset_index(drop=True), np.asarray(emb, dtype=np.float16))
        try:
            _write_atomic(table, path)
        finally:
            reserve.unlink(missing_ok=True)
        return path

    def consolidate(self, dataset: str, site: str, month: str) -> Path:
        """Fond les morceaux d'une partition dans son fichier, puis les supprime.

        Sans doublon de `window_id` (cas normal : la reprise saute ce qui est fait), les fichiers
        sont recopiés groupe de lignes par groupe de lignes, sans charger la partition. Sinon,
        comme `write` : la dernière écriture d'une fenêtre l'emporte. Interrompue, la fonte se
        refait à l'identique : le fichier est remplacé d'un coup, les morceaux supprimés après.
        Un morceau qui reste (coupure, ou lu ailleurs plus de `REPLACE_WAIT_S`) est lu en double
        jusqu'à la fonte suivante.
        """
        path = self.partition_path(dataset, site, month)
        parts = self.part_paths(dataset, site, month)
        if not parts:
            return path
        files = ([path] if path.exists() else []) + parts
        ids = pd.concat(
            [pq.read_table(f, columns=["window_id"]).to_pandas() for f in files], ignore_index=True
        )["window_id"]
        schemas = [pq.read_schema(f) for f in files]
        tmp = path.with_suffix(".parquet.tmp")
        if ids.is_unique and all(s.equals(schemas[0]) for s in schemas[1:]):
            with pq.ParquetWriter(tmp, schemas[0], **WRITE_OPTIONS) as writer:
                for f in files:
                    with pq.ParquetFile(f) as source:
                        for group in range(source.num_row_groups):
                            writer.write_table(source.read_row_group(group))
            _insist(partial(tmp.replace, path))
        else:
            meta, emb = self.read(files[0])
            for f in files[1:]:
                meta, emb = _merged((meta, emb), self.read(f))
            _write_atomic(_table(meta, emb), path)
        for part in parts:
            # missing_ok, S96 : déjà fondu et effacé par un autre passage
            _insist(partial(part.unlink, missing_ok=True))
        return path

    def read_meta(self, path: Path) -> pd.DataFrame:
        """Métadonnées seules : évite de charger les embeddings pour savoir ce qui est déjà fait."""
        return pq.read_table(path, columns=META_COLUMNS).to_pandas()

    def read(self, path: Path) -> tuple[pd.DataFrame, np.ndarray]:
        table = pq.read_table(path)
        column = table.column("emb").combine_chunks()
        dim = column.type.list_size
        emb = column.flatten().to_numpy(zero_copy_only=False).reshape(-1, dim)
        return table.drop(["emb"]).to_pandas(), emb

    def placed_recordings(self) -> dict[str, tuple[str, str, str]]:
        """{recording_id : (jeu, site, mois)} de la partition où chaque enregistrement du stock
        est rangé (morceaux compris ; la première dans l'ordre des fichiers). Sert à ne pas
        réencoder un enregistrement dont le mois ou le site a changé depuis (S92 de l'audit de
        portabilité). Lit la seule colonne `recording_id`."""
        out: dict[str, tuple[str, str, str]] = {}
        if not self.directory.is_dir():
            return out
        for path in self.fragments():
            key = (path.parent.parent.name, path.parent.name, path.stem.split(PART_MARK)[0])
            column = pq.read_table(path, columns=["recording_id"]).column(0)
            for rid in column.unique().to_pylist():
                out.setdefault(rid, key)
        return out

    def fragments(self, filters: dict | None = None) -> Iterator[Path]:
        """Partitions retenues par les filtres {dataset, site, month} (valeur ou liste)."""
        filters = filters or {}
        unknown = set(filters) - set(PARTITION_KEYS)
        if unknown:
            raise ValueError(f"filtres inconnus : {sorted(unknown)} (attendus : {PARTITION_KEYS})")
        wanted = {key: _as_set(filters.get(key)) for key in PARTITION_KEYS}
        for path in sorted(self.directory.glob("*/*/*.parquet")):
            month = path.stem.split(PART_MARK)[0]  # un morceau est lu comme sa partition
            parts = (path.parent.parent.name, path.parent.name, month)
            values = dict(zip(PARTITION_KEYS, parts, strict=True))
            if all(wanted[k] is None or values[k] in wanted[k] for k in PARTITION_KEYS):
                yield path

    def load_meta(self, filters: dict | None = None) -> tuple[list[Path], pd.DataFrame]:
        """Métadonnées des partitions retenues (sans embeddings), dans l'ordre de `load`."""
        paths = list(self.fragments(filters))
        metas = []
        for path in paths:
            names = [n for n in pq.read_schema(path).names if n != "emb"]
            metas.append(pq.read_table(path, columns=names).to_pandas())
        if not metas:
            return paths, pd.DataFrame(columns=META_COLUMNS)
        return paths, pd.concat(metas, ignore_index=True)

    def load_rows(self, paths: list[Path], rows: np.ndarray) -> np.ndarray:
        """Embeddings (float32) des lignes `rows` de la concaténation des partitions `paths`
        (indices de `load_meta`), dans l'ordre demandé, sans charger tout le stock d'un bloc."""
        rows = np.asarray(rows)
        out = None
        offset = 0
        for path in paths:
            n = pq.ParquetFile(path).metadata.num_rows
            local = np.flatnonzero((rows >= offset) & (rows < offset + n))
            if len(local):
                column = pq.read_table(path, columns=["emb"]).column("emb").combine_chunks()
                dim = column.type.list_size
                emb = column.flatten().to_numpy(zero_copy_only=False).reshape(-1, dim)
                if out is None:
                    out = np.empty((len(rows), emb.shape[1]), dtype=np.float32)
                out[local] = emb[rows[local] - offset]
            offset += n
        return out if out is not None else np.zeros((0, 0), dtype=np.float32)

    def load(self, filters: dict | None = None) -> tuple[pd.DataFrame, np.ndarray]:
        parts = [self.read(path) for path in self.fragments(filters)]
        if not parts:
            return pd.DataFrame(columns=META_COLUMNS), np.zeros((0, 0), dtype=np.float16)
        return (
            pd.concat([m for m, _ in parts], ignore_index=True),
            np.concatenate([e for _, e in parts]),
        )

    def sample(
        self, n: int, filters: dict | None = None, seed: int = 0
    ) -> tuple[pd.DataFrame, np.ndarray]:
        """`n` fenêtres tirées au hasard, réparties entre partitions au prorata de leur taille.

        Une partition à la fois en mémoire : l'échantillon d'un stock de plusieurs millions de
        fenêtres (clustering C0, §5 bis) tient dans la mémoire du portable.
        """
        rng = np.random.default_rng(seed)
        paths = list(self.fragments(filters))
        sizes = np.array([pq.ParquetFile(p).metadata.num_rows for p in paths], dtype=float)
        if not len(paths) or sizes.sum() == 0:
            return pd.DataFrame(columns=META_COLUMNS), np.zeros((0, 0), dtype=np.float16)
        n = min(n, int(sizes.sum()))
        quota = np.floor(n * sizes / sizes.sum()).astype(int)
        for i in rng.choice(len(paths), n - quota.sum(), replace=False, p=sizes / sizes.sum()):
            quota[i] += 1
        metas, embs = [], []
        for path, k in zip(paths, quota, strict=True):
            if k == 0:
                continue
            meta, emb = self.read(path)
            rows = np.sort(rng.choice(len(meta), size=min(k, len(meta)), replace=False))
            metas.append(meta.iloc[rows])
            embs.append(emb[rows])
        return pd.concat(metas, ignore_index=True), np.concatenate(embs)
