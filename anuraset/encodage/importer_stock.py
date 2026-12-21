"""Importe le stock d'un encodeur depuis son tag de données, sans écraser la base locale :
les fichiers du stock sont extraits dans `paths.embeddings` du banc, et son modèle (table
`models`) et ses fenêtres (table `windows`) sont ajoutés à la base du banc (`paths.db`), qui
doit déjà exister (anuraset prepare ou un stock importé avant). Les deux chemins se lisent dans
anuraset/anuraset.yaml (`config_path` : B18 de l'audit de portabilité ; avant, le `data/` du
dossier courant), les commandes git tournent dans le dépôt.

Usage : importer_stock.py <encodeur> [<tag>]   (tag : donnees-anuraset-<encodeur> ;
perch_v2 : donnees-anuraset)
"""

import io
import os
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

os.environ.setdefault("KIT_DETECTEUR", "Blanci")  # détecteur du script (n° 228)
from kit.core.config import PROJECT_ROOT, config_path, load_config  # noqa: E402

cfg = load_config(Path(__file__).resolve().parents[1] / "anuraset.yaml")
db, embeddings = config_path(cfg, "db"), config_path(cfg, "embeddings")
name = sys.argv[1]
tag = sys.argv[2] if len(sys.argv) > 2 else f"donnees-anuraset-{name}"
if not db.exists():
    raise SystemExit(f"{db} absent : lancer anuraset prepare d'abord")
subprocess.run(["git", "fetch", "--no-tags", "origin", "tag", tag], check=True, cwd=PROJECT_ROOT)
archive = subprocess.run(
    ["git", "archive", tag, "data/embeddings_anuraset"],
    check=True,
    capture_output=True,
    cwd=PROJECT_ROOT,
)
with tempfile.TemporaryDirectory() as tmp:
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:  # pas `tar -C C:\…`
        tar.extractall(tmp, filter="data")
    shutil.copytree(Path(tmp) / "data" / "embeddings_anuraset", embeddings, dirs_exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    theirs = Path(tmp) / "anuraset.sqlite"
    theirs.write_bytes(
        subprocess.run(
            ["git", "show", f"{tag}:data/db/anuraset.sqlite"],
            check=True,
            capture_output=True,
            cwd=PROJECT_ROOT,
        ).stdout
    )
    con, other = sqlite3.connect(db), sqlite3.connect(theirs)
    mine = con.execute("SELECT recording_id, path FROM recordings ORDER BY recording_id")
    if (
        mine.fetchall()
        != other.execute(
            "SELECT recording_id, path FROM recordings ORDER BY recording_id"
        ).fetchall()
    ):
        raise SystemExit("inventaires différents : enregistrements non alignés, rien importé")
    rows = other.execute("SELECT window_id, recording_id, offset_s, dur_s FROM windows").fetchall()
    con.executemany("INSERT OR IGNORE INTO windows VALUES (?, ?, ?, ?)", rows)
    models = other.execute("SELECT * FROM models WHERE kind = 'encoder'").fetchall()
    width = len(models[0]) if models else 0
    con.executemany(f"INSERT OR REPLACE INTO models VALUES ({','.join('?' * width)})", models)
    con.commit()
print(f"importé depuis {tag} : {[m[0] for m in models]}")
