"""Formats réduits d'embeddings pour la copie de secours : codage, reconstruction, taille.

Chaque format est une fonction pure de la matrice float16 d'une partition du stock (un fichier
Parquet `<jeu>/<site>/<aaaamm>.parquet`) et, pour les formats à échelle par dimension, de son
minimum et de son maximum **dans cette partition** : c'est ce que ferait le script de sauvegarde,
un fichier à la fois, sans relire tout le stock.

Formats (`FORMATS`) :

- `f16` : l'original (référence).
- `f16_m<k>` : float16 arrondi à k bits de mantisse sur 10 (arrondi au plus proche, pair en cas
  d'égalité). k = 7 a la précision du bfloat16 (sans sa plage, inutile ici : les embeddings
  tiennent dans celle du float16), k = 3 celle du float8 E4M3. Toujours 16 bits par valeur : le
  gain ne vient que de la compression (les bits mis à zéro).
- `int<b>_dim` : entier sur b bits, échelle min-max par dimension sur la partition
  (2 × dim float32 par fichier, négligeable).
- `int<b>_vec` : entier sur b bits, échelle min-max par vecteur (2 float32 par fenêtre, soit
  8 octets, 0,5 % d'un vecteur int8 de dimension 1536).
- `pca<k>` : projection sur les k premières composantes principales d'un échantillon du stock,
  gardées en float16 (la base, k × dim float32, une fois par stock).

Taille (`compressed_size`) : octets après zstd, au niveau demandé. Les formats float16 sont
d'abord découpés octet par octet (BYTE_STREAM_SPLIT de Parquet, octets de poids fort ensemble,
de poids faible ensemble) ; les codes entiers sont essayés en ligne (fenêtre par fenêtre) et en
colonne (dimension par dimension, layout « transposé »), le plus petit est gardé. Les codes sur
moins de 8 bits sont comprimés un code par octet : zstd code l'entropie des octets, les bits
inutilisés ne coûtent presque rien (borne : `raw_bits`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
import pyarrow as pa

FORMATS = (
    "f16",
    "f16_m7",
    "f16_m5",
    "f16_m3",
    "int8_dim",
    "int8_vec",
    "int6_dim",
    "int5_dim",
    "int4_dim",
    "int4_vec",
    "pca512",
    "pca256",
    "pca128",
    "pca64",
)

_INT = re.compile(r"int(\d)_(dim|vec)")
_MANT = re.compile(r"f16_m(\d+)")
_PCA = re.compile(r"pca(\d+)")


@dataclass
class Pca:
    """Base d'une ACP : moyenne (dim,) et composantes (k_max, dim), float32."""

    mean: np.ndarray
    components: np.ndarray

    @classmethod
    def fit(cls, X: np.ndarray, k_max: int) -> Pca:
        X = np.asarray(X, dtype=np.float64)
        mean = X.mean(axis=0)
        # SVD de la matrice centrée : composantes triées par variance décroissante
        _, _, vt = np.linalg.svd(X - mean, full_matrices=False)
        return cls(mean.astype(np.float32), vt[:k_max].astype(np.float32))

    def explained(self, X: np.ndarray, k: int) -> float:
        """Part de la variance de X (autour de la moyenne de la base) gardée par k composantes."""
        Xc = np.asarray(X, dtype=np.float64) - self.mean
        Z = Xc @ self.components[:k].T.astype(np.float64)
        return float((Z**2).sum() / (Xc**2).sum())


def round_mantissa(X16: np.ndarray, bits: int) -> np.ndarray:
    """float16 arrondi à `bits` bits de mantisse (au plus proche, pair en cas d'égalité)."""
    if not 0 <= bits <= 10:
        raise ValueError(f"bits de mantisse entre 0 et 10 : {bits}")
    u = np.ascontiguousarray(X16, dtype=np.float16).view(np.uint16).astype(np.uint32)
    drop = 10 - bits
    if drop == 0:
        return np.asarray(X16, dtype=np.float16).copy()
    half = 1 << (drop - 1)
    odd = (u >> drop) & 1  # bit gardé de plus faible poids : départage pair
    rounded = (u + half - 1 + odd) & ~np.uint32((1 << drop) - 1)
    # Un dépassement de mantisse passe à l'exposant suivant, ce qui est l'arrondi correct ;
    # aucune valeur d'un embedding n'approche 65 504 (le dernier float16 fini).
    return rounded.astype(np.uint16).view(np.float16)


def int_levels(bits: int) -> int:
    return (1 << bits) - 1


def quantize_dim(X: np.ndarray, lo: np.ndarray, hi: np.ndarray, bits: int) -> np.ndarray:
    """Codes 0…2^b − 1, échelle min-max par dimension (lo, hi : minimum et maximum de la
    partition). Une dimension constante (hi = lo) a le code 0."""
    span = np.where(hi > lo, hi - lo, 1.0).astype(np.float32)
    q = np.rint((np.asarray(X, dtype=np.float32) - lo) / span * int_levels(bits))
    return np.clip(q, 0, int_levels(bits)).astype(np.uint8)


def dequantize_dim(q: np.ndarray, lo: np.ndarray, hi: np.ndarray, bits: int) -> np.ndarray:
    span = np.where(hi > lo, hi - lo, 0.0).astype(np.float32)
    return lo.astype(np.float32) + q.astype(np.float32) * (span / int_levels(bits))


def quantize_vec(X: np.ndarray, bits: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(codes, minimum, maximum) avec une échelle min-max par vecteur."""
    X = np.asarray(X, dtype=np.float32)
    lo, hi = X.min(axis=1, keepdims=True), X.max(axis=1, keepdims=True)
    span = np.where(hi > lo, hi - lo, 1.0)
    q = np.clip(np.rint((X - lo) / span * int_levels(bits)), 0, int_levels(bits))
    return q.astype(np.uint8), lo, hi


def dequantize_vec(q: np.ndarray, lo: np.ndarray, hi: np.ndarray, bits: int) -> np.ndarray:
    span = np.where(hi > lo, hi - lo, 0.0)
    return lo + q.astype(np.float32) * (span / int_levels(bits))


def encode(
    name: str,
    X16: np.ndarray,
    lo: np.ndarray | None = None,
    hi: np.ndarray | None = None,
    pca: Pca | None = None,
) -> dict[str, np.ndarray]:
    """Ce que la sauvegarde écrirait pour le format `name` : tableaux nommés (codes, échelles).

    `lo`, `hi` : minimum et maximum par dimension de la partition (formats `_dim`)."""
    X16 = np.asarray(X16, dtype=np.float16)
    if name == "f16":
        return {"emb": X16}
    if m := _MANT.fullmatch(name):
        return {"emb": round_mantissa(X16, int(m.group(1)))}
    if m := _INT.fullmatch(name):
        bits, scale = int(m.group(1)), m.group(2)
        if scale == "dim":
            if lo is None or hi is None:
                raise ValueError(f"{name} : minimum et maximum de la partition requis")
            return {"codes": quantize_dim(X16, lo, hi, bits), "lo": lo, "hi": hi}
        q, vlo, vhi = quantize_vec(X16, bits)
        return {"codes": q, "lo_vec": vlo.astype(np.float32), "hi_vec": vhi.astype(np.float32)}
    if m := _PCA.fullmatch(name):
        if pca is None:
            raise ValueError(f"{name} : base de l'ACP requise")
        k = int(m.group(1))
        Z = (np.asarray(X16, dtype=np.float32) - pca.mean) @ pca.components[:k].T
        return {"emb": Z.astype(np.float16)}
    raise ValueError(f"format inconnu : {name}")


def decode(name: str, coded: dict[str, np.ndarray], pca: Pca | None = None) -> np.ndarray:
    """Reconstruction float32 de ce qu'`encode` a écrit."""
    if name == "f16" or _MANT.fullmatch(name):
        return coded["emb"].astype(np.float32)
    if m := _INT.fullmatch(name):
        bits, scale = int(m.group(1)), m.group(2)
        if scale == "dim":
            return dequantize_dim(coded["codes"], coded["lo"], coded["hi"], bits)
        return dequantize_vec(coded["codes"], coded["lo_vec"], coded["hi_vec"], bits)
    if m := _PCA.fullmatch(name):
        if pca is None:
            raise ValueError(f"{name} : base de l'ACP requise")
        k = int(m.group(1))
        return coded["emb"].astype(np.float32) @ pca.components[:k] + pca.mean
    raise ValueError(f"format inconnu : {name}")


def reconstruct(
    name: str,
    X16: np.ndarray,
    lo: np.ndarray | None = None,
    hi: np.ndarray | None = None,
    pca: Pca | None = None,
) -> np.ndarray:
    return decode(name, encode(name, X16, lo, hi, pca), pca)


def raw_bits(name: str, dim: int) -> float:
    """Bits par fenêtre, sans compression et sans les échelles (codes empaquetés)."""
    if name == "f16" or _MANT.fullmatch(name):
        return 16.0 * dim
    if m := _INT.fullmatch(name):
        return float(int(m.group(1)) * dim) + (64.0 if m.group(2) == "vec" else 0.0)
    if m := _PCA.fullmatch(name):
        return 16.0 * int(m.group(1))
    raise ValueError(f"format inconnu : {name}")


def _zstd(buffer: np.ndarray, level: int) -> int:
    data = np.ascontiguousarray(buffer).view(np.uint8).reshape(-1)
    return pa.Codec("zstd", compression_level=level).compress(data, asbytes=False).size


def byte_split(X16: np.ndarray) -> np.ndarray:
    """Octets des float16 regroupés par rang (BYTE_STREAM_SPLIT de Parquet)."""
    b = np.ascontiguousarray(X16, dtype=np.float16).view(np.uint8).reshape(-1, 2)
    return np.ascontiguousarray(b.T)


def compressed_size(coded: dict[str, np.ndarray], level: int) -> dict[str, int]:
    """Octets après zstd : `bytes` (meilleure disposition) et `layout` (0 : ligne ou octets
    séparés pour le float16, 1 : colonne), échelles comprises (comprimées à part)."""
    extra = sum(_zstd(v, level) for k, v in coded.items() if k not in ("emb", "codes"))
    if "emb" in coded:
        return {"bytes": _zstd(byte_split(coded["emb"]), level) + extra, "layout": 0}
    codes = coded["codes"]
    row = _zstd(codes, level)
    col = _zstd(np.ascontiguousarray(codes.T), level)
    return {"bytes": min(row, col) + extra, "layout": int(col < row)}


def cosine(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Cosinus ligne à ligne (float64) ; NaN si l'un des deux vecteurs est nul."""
    a, b = np.asarray(a, dtype=np.float64), np.asarray(b, dtype=np.float64)
    na, nb = np.linalg.norm(a, axis=1), np.linalg.norm(b, axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return (a * b).sum(axis=1) / (na * nb)


def relative_norm_error(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """|‖b‖ − ‖a‖| / ‖a‖, a l'original."""
    na = np.linalg.norm(np.asarray(a, dtype=np.float64), axis=1)
    nb = np.linalg.norm(np.asarray(b, dtype=np.float64), axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.abs(nb - na) / na
