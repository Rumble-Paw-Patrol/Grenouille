"""Jetons lus sur disque à la demande (B6 de l'audit de portabilité).

Un stock de jetons peut dépasser la mémoire : Rain, ≈ 5,3 Go en float16, demandait ≈ 18 Go
pendant l'apprentissage d'une tête (stock, sélection du fold, copie float32 du fold). Au-delà de
`DISK_TOKENS_BYTES`, `attentive.TokenStore.load` rend un `DiskTokens` au lieu d'un tableau : les
lots `.npz` du stock sont projetés en mémoire (`np.memmap`, pages rendues au système quand il en
manque), et rien n'est copié avant la copie float32 du fold. Mêmes valeurs, mêmes têtes.
"""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

import numpy as np

DISK_TOKENS_BYTES = 1024**3  # jetons demandés (float16) au-delà desquels ils restent sur disque
BLOCK_VALUES = 1 << 24  # valeurs converties à la fois : 64 Mio en float32, 128 en float64


def block_rows(tokens: Any) -> int:
    """Fenêtres à convertir à la fois. Compté en valeurs, pas en fenêtres : 4 096 fenêtres de
    perch_v2 (64 jetons × 1 536) font déjà 3,2 Go en float64."""
    return max(1, BLOCK_VALUES // max(1, int(np.prod(tokens.shape[1:]))))


def mapped_member(path: Path, name: str) -> np.ndarray:
    """Tableau `name` d'un `.npz` de `np.savez` (non compressé), projeté depuis le fichier ; lu
    en mémoire s'il est compressé."""
    with zipfile.ZipFile(path) as archive:
        info = archive.getinfo(f"{name}.npy")
        if info.compress_type != zipfile.ZIP_STORED:
            with np.load(path) as data:
                return data[name]
        with path.open("rb") as f:
            f.seek(info.header_offset)
            header = f.read(30)  # en-tête local : tailles du nom et du champ « extra » à la fin
            f.seek(int.from_bytes(header[26:28], "little"), 1)
            f.seek(int.from_bytes(header[28:30], "little"), 1)
            version = np.lib.format.read_magic(f)
            read = (
                np.lib.format.read_array_header_1_0
                if version == (1, 0)
                else np.lib.format.read_array_header_2_0
            )
            shape, fortran, dtype = read(f)
            offset = f.tell()
    order = "F" if fortran else "C"
    return np.memmap(path, dtype=dtype, mode="r", offset=offset, shape=shape, order=order)


class DiskTokens:
    """Jetons (fenêtres, …, dim) en float16, laissés dans les lots du stock.

    `x[a:b]` lit ces fenêtres (un tableau numpy) ; `x[indices]` ou `x[masque]` rend un autre
    `DiskTokens`, sans rien lire : la sélection d'un fold ne coûte que ses indices.
    `np.asarray(x)` lit tout. `freq_major` : (fréquence, temps) des jetons rangés par bande,
    remis dans l'ordre du temps à la lecture (`grid`)."""

    dtype = np.dtype(np.float16)

    def __init__(
        self,
        parts: list[np.ndarray],
        part: np.ndarray,
        row: np.ndarray,
        tail: tuple[int, ...],
        freq_major: tuple[int, int] | None = None,
    ):
        self._parts, self._part, self._row, self._tail = parts, part, row, tuple(tail)
        self._freq_major = freq_major

    @property
    def shape(self) -> tuple[int, ...]:
        return (len(self._row), *self._tail)

    @property
    def ndim(self) -> int:
        return len(self.shape)

    @property
    def size(self) -> int:
        return int(np.prod(self.shape))

    def __len__(self) -> int:
        return len(self._row)

    def __getitem__(self, key: Any) -> np.ndarray | DiskTokens:
        if isinstance(key, slice):
            return self._read(self._part[key], self._row[key])
        if isinstance(key, (int, np.integer)):
            return self._read(self._part[[key]], self._row[[key]])[0]
        part, row = self._part[key], self._row[key]
        return DiskTokens(self._parts, part, row, self._tail, self._freq_major)

    def _read(self, part: np.ndarray, row: np.ndarray) -> np.ndarray:
        out = np.empty((len(row), *self._tail), dtype=self.dtype)
        for p in np.unique(part):
            rows = np.flatnonzero(part == p)
            read = self._parts[p][row[rows]]
            if self._freq_major:
                read = read.reshape(len(rows), *self._freq_major, -1).transpose(0, 2, 1, 3)
            out[rows] = read.reshape(len(rows), *self._tail)
        return out

    def grid(self, time: int, freq: int, freq_major: bool = False) -> DiskTokens:
        """(fenêtres, temps × fréquence, dim) → (fenêtres, temps, fréquence, dim), sans rien
        lire (`pooling.as_grid`)."""
        tail = (time, freq, self._tail[-1])
        stored = (freq, time) if freq_major else None
        return DiskTokens(self._parts, self._part, self._row, tail, stored)

    def flat(self) -> DiskTokens:
        """(fenêtres, temps, fréquence, dim) → (fenêtres, temps × fréquence, dim)."""
        tail = (int(np.prod(self._tail[:-1])), self._tail[-1])
        return DiskTokens(self._parts, self._part, self._row, tail, self._freq_major)

    def mean(self, axis: int = 1) -> np.ndarray:
        """Moyenne des jetons de chaque fenêtre, par blocs."""
        if axis != 1 or self.ndim != 3:
            raise ValueError("moyenne sur les jetons (axe 1) de jetons en 3 dimensions seulement")
        if not len(self):
            return np.zeros((0, self._tail[-1]), dtype=self.dtype)
        block = block_rows(self)
        starts = range(0, len(self), block)
        return np.concatenate([self[i : i + block].mean(axis=1) for i in starts])

    def __array__(self, dtype: Any = None, copy: bool | None = None) -> np.ndarray:
        out = self[:]
        return out if dtype is None else out.astype(dtype, copy=False)


def as_tokens(x: Any) -> np.ndarray | DiskTokens:
    """`np.asarray(x)`, sauf pour des `DiskTokens`, gardés sur disque."""
    return x if isinstance(x, DiskTokens) else np.asarray(x)
