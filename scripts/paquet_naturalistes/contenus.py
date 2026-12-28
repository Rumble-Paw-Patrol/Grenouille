"""Le texte d'un fichier qui n'en est pas un : base SQLite, table Parquet, archive NumPy, graphe
ONNX. Un nom de trois lettres se trouve par hasard dans des octets quelconques ; dans le texte
extrait, il ne s'y trouve que s'il a été écrit. `controle.py` et `essayer.py` cherchent là."""

from __future__ import annotations

import io
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any


def texte(fichier: Path, octets: bytes) -> bytes | None:
    """Tout le texte du fichier en UTF-8, noms de tables, de colonnes et de nœuds compris ; les
    nombres sont laissés de côté. `None` si l'on ne sait pas le lire (une image, par exemple)."""
    if fichier.name.endswith(("-wal", "-shm")):
        return b""  # journal d'une base ouverte : lu avec elle
    if octets.startswith(b"SQLite format 3\0"):
        lire = _sqlite
    elif octets.startswith(b"PAR1"):
        lire = _parquet
    elif octets.startswith(b"PK\3\4") and fichier.suffix == ".npz":
        lire = _npz
    elif fichier.suffix == ".onnx":
        lire = _onnx
    else:
        try:
            octets.decode("utf-8")
        except UnicodeDecodeError:
            return None
        return octets
    try:
        return "\n".join(lire(fichier, octets)).encode("utf-8", "replace")
    except Exception:  # abîmé : chaque bibliothèque a ses propres erreurs
        return None


def _mots(valeur: Any) -> list[str]:
    if isinstance(valeur, bytes):
        try:
            return [valeur.decode("utf-8")]
        except UnicodeDecodeError:
            return []
    if isinstance(valeur, dict):
        return [m for paire in valeur.items() for v in paire for m in _mots(v)]
    if isinstance(valeur, (list, tuple)):
        return [m for v in valeur for m in _mots(v)]
    return [valeur] if isinstance(valeur, str) else []


def _sqlite(fichier: Path, octets: bytes) -> list[str]:
    dits: list[str] = []
    with closing(sqlite3.connect(f"{fichier.resolve().as_uri()}?mode=ro", uri=True)) as con:
        objets = con.execute("SELECT type, name, sql FROM sqlite_master").fetchall()
        for genre, nom, sql in objets:
            dits += _mots([nom, sql])
            if genre == "table":
                cite = nom.replace('"', '""')
                for ligne in con.execute(f'SELECT * FROM "{cite}"'):
                    dits += _mots(ligne)
    return dits


def _parquet(fichier: Path, octets: bytes) -> list[str]:
    import pyarrow.parquet as pq

    table = pq.read_table(io.BytesIO(octets))
    dits = [*table.column_names, *_mots(table.schema.metadata or {})]
    for colonne in table.columns:
        if any(genre in str(colonne.type) for genre in ("string", "binary")):
            dits += _mots(colonne.unique().to_pylist())
    return dits


def _npz(fichier: Path, octets: bytes) -> list[str]:
    import numpy as np

    dits: list[str] = []
    with np.load(io.BytesIO(octets), allow_pickle=False) as archive:  # un objet Python : refusé
        for nom in archive.files:
            dits += [nom, *map(str, archive[nom].dtype.names or ())]
            if archive[nom].dtype.kind in "US":
                dits += _mots(archive[nom].ravel().tolist())
    return dits


def _onnx(fichier: Path, octets: bytes) -> list[str]:
    import onnx

    dits: list[str] = []

    def parcourir(message: Any) -> None:
        """Tous les textes du graphe, à toute profondeur, sauf les octets des poids."""
        for champ, valeur in message.ListFields():
            if champ.name == "raw_data":
                continue
            repete = not isinstance(valeur, (str, bytes)) and hasattr(valeur, "__len__")
            if champ.message_type is not None:
                for v in valeur if repete else [valeur]:
                    parcourir(v)
            elif champ.type in (champ.TYPE_STRING, champ.TYPE_BYTES):
                dits.extend(_mots(list(valeur) if repete else valeur))

    modele = onnx.load_model_from_string(octets)
    if not modele.graph.node:
        raise ValueError("pas un graphe")
    parcourir(modele)
    return dits
