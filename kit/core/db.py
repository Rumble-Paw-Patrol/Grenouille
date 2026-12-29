"""SQLite : schéma (§13.3), migrations par `PRAGMA user_version`, identifiants."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

from kit.inputs.labels import TARGET_CODES

# Cible à qui reviennent les débuts de notes calculés avant qu'ils ne dépendent de la cible
# (migration 9) : la première du `cibles.yaml` du détecteur (A. blanci pour Blanci).
_FIRST_TARGET = TARGET_CODES[0].replace("'", "''")

# Une entrée par version ; ne jamais modifier une entrée publiée, en ajouter une.
MIGRATIONS = [
    """
    CREATE TABLE recordings (
        recording_id TEXT PRIMARY KEY,
        path         TEXT UNIQUE NOT NULL,   -- relatif à paths.raw, séparateurs POSIX
        dataset      TEXT NOT NULL,
        site         TEXT,
        mic_id       TEXT,
        start_utc    TEXT,
        duration_s   REAL,
        sample_rate  INTEGER,
        channels     INTEGER,
        sha256       TEXT,
        qc_flags     TEXT                    -- JSON : rain, saturation, muffled, silent, indices
    );
    CREATE INDEX recordings_site_mic ON recordings(dataset, site, mic_id);

    CREATE TABLE windows (
        window_id    TEXT PRIMARY KEY,
        recording_id TEXT NOT NULL REFERENCES recordings(recording_id),
        offset_s     REAL NOT NULL,
        dur_s        REAL NOT NULL
    );
    CREATE INDEX windows_recording ON windows(recording_id);

    CREATE TABLE labels (
        label_id   INTEGER PRIMARY KEY,
        window_id  TEXT NOT NULL REFERENCES windows(window_id),
        label      TEXT NOT NULL,
        quality    TEXT,
        species    TEXT,
        conditions TEXT,                     -- JSON : tags, co_occurring, comment, ...
        annotator  TEXT,
        source     TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE INDEX labels_window ON labels(window_id);

    -- Labels en ajout seul (§13.7) : une correction est une nouvelle ligne.
    CREATE TRIGGER labels_no_update BEFORE UPDATE ON labels
    BEGIN SELECT RAISE(ABORT, 'labels are append-only'); END;
    CREATE TRIGGER labels_no_delete BEFORE DELETE ON labels
    BEGIN SELECT RAISE(ABORT, 'labels are append-only'); END;

    CREATE TABLE models (
        model_id    TEXT PRIMARY KEY,
        kind        TEXT NOT NULL,           -- encoder, head, fusion, threshold
        name        TEXT NOT NULL,
        version     TEXT NOT NULL,
        sha256      TEXT,
        params_json TEXT,
        created_at  TEXT NOT NULL
    );

    CREATE TABLE scores (
        window_id TEXT NOT NULL,
        model_id  TEXT NOT NULL,
        score     REAL NOT NULL,
        PRIMARY KEY (window_id, model_id)
    );

    CREATE TABLE decisions (
        recording_id TEXT NOT NULL,
        encoder_id   TEXT NOT NULL,
        head_version TEXT NOT NULL,
        threshold_id TEXT NOT NULL,
        fraction     REAL,
        status       TEXT NOT NULL,
        created_at   TEXT NOT NULL
    );

    -- Fichiers d'annotation déjà importés (supprimée par la migration 4).
    CREATE TABLE imports (
        file_sha256 TEXT PRIMARY KEY,
        path        TEXT NOT NULL,
        n_labels    INTEGER NOT NULL,
        imported_at TEXT NOT NULL
    );
    """,
    # 2 — débuts de notes par enregistrement (traitement du signal, §3), calculés une fois.
    """
    CREATE TABLE onsets (
        recording_id TEXT PRIMARY KEY REFERENCES recordings(recording_id),
        channel      TEXT NOT NULL,          -- micro lu (0, 1 ou mean)
        onsets_json  TEXT NOT NULL,          -- secondes depuis le début, liste JSON
        computed_at  TEXT NOT NULL
    );
    """,
    # 3 — annotation par intervalles (§5.6, DECISIONS n° 182) : un extrait écouté (span) et
    # les intervalles où A. blanci chante. Les labels des fenêtres de n'importe quelle grille
    # s'en déduisent (`dataset.interval_labels`). Ajout seul, comme `labels` : réécouter un
    # extrait ajoute un span, le plus récent qui couvre un intervalle l'emporte. `other_label` :
    # le label des fenêtres sans la cible (« rien »…) ; `label` d'un intervalle : le code d'une
    # cible, <code>_chorus, <code>_uncertain ou false_friend (n° 186). Dit ici, pas dans le SQL :
    # SQLite garderait ces commentaires dans la base de chaque projet.
    """
    CREATE TABLE spans (
        span_id      INTEGER PRIMARY KEY,
        recording_id TEXT NOT NULL REFERENCES recordings(recording_id),
        start_s      REAL NOT NULL,
        end_s        REAL NOT NULL,
        other_label  TEXT NOT NULL,
        classes      TEXT,                   -- JSON : toutes les classes entendues
        quality      TEXT,
        species      TEXT,
        conditions   TEXT,                   -- JSON : commentaire, canal écouté, raison…
        annotator    TEXT,
        source       TEXT NOT NULL,
        created_at   TEXT NOT NULL
    );
    CREATE INDEX spans_recording ON spans(recording_id);

    CREATE TABLE intervals (
        interval_id INTEGER PRIMARY KEY,
        span_id     INTEGER NOT NULL REFERENCES spans(span_id),
        start_s     REAL NOT NULL,
        end_s       REAL NOT NULL,
        label       TEXT NOT NULL
    );
    CREATE INDEX intervals_span ON intervals(span_id);

    CREATE TRIGGER spans_no_update BEFORE UPDATE ON spans
    BEGIN SELECT RAISE(ABORT, 'spans are append-only'); END;
    CREATE TRIGGER spans_no_delete BEFORE DELETE ON spans
    BEGIN SELECT RAISE(ABORT, 'spans are append-only'); END;
    CREATE TRIGGER intervals_no_update BEFORE UPDATE ON intervals
    BEGIN SELECT RAISE(ABORT, 'intervals are append-only'); END;
    CREATE TRIGGER intervals_no_delete BEFORE DELETE ON intervals
    BEGIN SELECT RAISE(ABORT, 'intervals are append-only'); END;
    """,
    # 4 — l'import de tableaux d'annotations reçus est retiré (DECISIONS n° 188).
    """
    DROP TABLE IF EXISTS imports;
    """,
    # 5 — qualité (A, B, C) propre à chaque intervalle : un même extrait mêle des chants nets et
    # des chants lointains. NULL : pas dite à l'intervalle, la qualité de l'extrait s'applique.
    """
    ALTER TABLE intervals ADD COLUMN quality TEXT;
    """,
    # 6 — piste lue pour chaque enregistrement d'un stock d'embeddings (`embedding/channels.py`) :
    # une règle de piste changée (micro sourd, gain inversé, son étouffé) se juge contre elle.
    """
    CREATE TABLE stock_channels (
        encoder_id   TEXT NOT NULL,          -- identifiant du stock (models.model_id)
        recording_id TEXT NOT NULL,
        channel      TEXT NOT NULL,          -- 0, 1 ou mean ; 0 pour un fichier mono
        PRIMARY KEY (encoder_id, recording_id)
    );
    """,
    # 7 — piste écoutée quand l'intervalle a été placé (0 : micro 1, 1 : micro 2) : celle où le
    # chant a été entendu, sur laquelle encoder l'enregistrement. NULL : pas dite à l'intervalle
    # (avant la migration, import d'un ancien export), celle de l'envoi s'applique
    # (`spans.conditions.channel_listened`).
    """
    ALTER TABLE intervals ADD COLUMN channel INTEGER;
    """,
    # 8 — fenêtres temps-fréquence (le terme « fenêtre » remplace « intervalle » dans le poste) :
    # bande de fréquences de la fenêtre (NULL : toute la hauteur, fenêtre en temps seulement),
    # fréquence du maximum d'énergie (FME) mesurée sur la fenêtre et dans sa bande, à l'envoi,
    # sur la piste écoutée ; commentaire propre à la fenêtre (positif, doute, faux ami, autre
    # espèce…), à côté de celui de l'extrait (`spans.conditions.comment`).
    """
    ALTER TABLE intervals ADD COLUMN f_min_hz REAL;
    ALTER TABLE intervals ADD COLUMN f_max_hz REAL;
    ALTER TABLE intervals ADD COLUMN fme_hz REAL;
    ALTER TABLE intervals ADD COLUMN comment TEXT;
    """,
    # 9 — débuts de notes par cible du détecteur : ils dépendent de la bande et de la durée des
    # notes de chacune (`labels.signal_of`). Les lignes déjà calculées reviennent à la première
    # cible, dont elles suivaient les réglages ; aucune n'est recalculée ni perdue.
    f"""
    CREATE TABLE onsets_by_target (
        recording_id TEXT NOT NULL REFERENCES recordings(recording_id),
        target       TEXT NOT NULL,          -- code de la cible (config/cible.yaml)
        channel      TEXT NOT NULL,          -- micro lu (0, 1 ou mean)
        onsets_json  TEXT NOT NULL,          -- secondes depuis le début, liste JSON
        computed_at  TEXT NOT NULL,
        PRIMARY KEY (recording_id, target)
    );
    INSERT INTO onsets_by_target
        SELECT recording_id, '{_FIRST_TARGET}', channel, onsets_json, computed_at FROM onsets;
    DROP TABLE onsets;
    ALTER TABLE onsets_by_target RENAME TO onsets;
    """,
]


def sqlite_uri(path: Path | str, **params: str | int) -> str:
    """URI `file:` d'une base pour `sqlite3.connect(…, uri=True)` (B35, B36 de l'audit de
    portabilité) : chemin absolu sans résoudre les lecteurs (`os.path.abspath` : un lecteur
    réseau U: reste U:, `resolve()` le changeait en chemin UNC), en « / », caractères cités
    (« # », « % », « ? », espace : sinon « Projet #2 » ouvrait « Projet » en écriture) ; un
    chemin UNC (\\\\serveur\\partage\\…) devient `file:////serveur/partage/…`, la seule
    forme que SQLite accepte (une autorité `file://serveur/` est refusée). `params` : la
    requête (`mode="ro"`, `immutable=1`)."""
    from urllib.parse import quote

    full = os.path.abspath(os.fspath(path)).replace("\\", "/")
    if full.startswith("//"):  # UNC : autorité vide, le chemin garde ses deux « / »
        uri = "file://" + quote(full, safe="/:$")
    elif len(full) > 1 and full[1] == ":":  # lecteur Windows
        uri = "file:///" + quote(full, safe="/:$")
    else:
        uri = "file://" + quote(full, safe="/")
    query = "&".join(f"{k}={v}" for k, v in params.items())
    return f"{uri}?{query}" if query else uri


def connect(path: Path) -> sqlite3.Connection:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # `embed` et le poste d'annotation écrivent dans la même base : on attend le verrou
    # d'écriture plutôt que d'échouer au bout des 5 s par défaut.
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    migrate(con)
    return con


DB_SUFFIXES = (".sqlite", ".sqlite3", ".db")  # nom de fichier admis pour une copie


def copy_database(source: Path, target: Path) -> Path:
    """Copie complète de la base `source`, ce que son `-wal` contient compris, dans le seul
    fichier `target` (un dossier : `<target>/<nom de la source>`), même pendant qu'une commande
    ou le poste écrit (API de sauvegarde de SQLite). Reste de D17 de l'audit de portabilité :
    copier `detecteur.sqlite` seul perdait les dernières écritures sans rien dire. La source est
    ouverte en lecture seule ; la copie est écrite à côté (`.partiel`), vérifiée
    (`PRAGMA quick_check`), puis renommée. `FileNotFoundError` : source ou dossier de destination
    absent (rien n'est créé sur un disque débranché), dont une destination qui n'existe pas et ne
    finit pas par un de `DB_SUFFIXES` (`…/sauvegardes` : un dossier oublié, pas un fichier) ;
    `FileExistsError` : destination prise, jamais remplacée ; `OSError` : place insuffisante."""
    source, target = Path(source), Path(target)
    if not source.is_file():
        raise FileNotFoundError(f"base introuvable : {source}")
    as_folder = target.is_dir()
    if as_folder:
        target = target / source.name
    if not target.parent.is_dir():
        raise FileNotFoundError(f"dossier de destination absent : {target.parent}")
    if any(target.with_name(target.name + end).exists() for end in ("", "-wal", "-shm")):
        raise FileExistsError(f"{target} existe déjà (ou son -wal, son -shm) : rien n'est écrit")
    if not as_folder and target.suffix.lower() not in DB_SUFFIXES:
        raise FileNotFoundError(
            f"dossier absent : {target} ; le créer d'abord, ou donner un nom de fichier en .sqlite"
        )
    wal = source.with_name(source.name + "-wal")
    needed = source.stat().st_size + (wal.stat().st_size if wal.exists() else 0)
    free = shutil.disk_usage(target.parent).free
    if free < needed:
        raise OSError(
            f"place insuffisante sous {target.parent} : {needed / 1e9:.1f} Go à écrire, "
            f"{free / 1e9:.1f} Go libres"
        )
    partial = target.with_name(target.name + ".partiel")
    partial.unlink(missing_ok=True)
    try:
        reader = sqlite3.connect(sqlite_uri(source, mode="ro"), uri=True, timeout=30)
        try:
            writer = sqlite3.connect(partial)
            try:
                reader.backup(writer)
                writer.execute("PRAGMA journal_mode = DELETE")  # un seul fichier, sans -wal
                state = writer.execute("PRAGMA quick_check").fetchone()[0]
            finally:
                writer.close()
        finally:
            reader.close()
        if state != "ok":
            raise sqlite3.DatabaseError(f"copie de {source} invalide : {state}")
        partial.rename(target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def migrate(con: sqlite3.Connection) -> None:
    """Applique les migrations manquantes, chacune dans une transaction avec son numéro de
    version : un échec ne laisse pas de demi-migration, et si un autre processus a migré entre
    la lecture de la version et la prise du verrou, on repart de sa version."""
    while (version := _user_version(con)) < len(MIGRATIONS):
        try:
            con.executescript(
                f"BEGIN IMMEDIATE;\n{MIGRATIONS[version]}\n"
                f"PRAGMA user_version = {version + 1};\nCOMMIT;"
            )
        except sqlite3.OperationalError:
            con.rollback()
            if _user_version(con) == version:
                raise


def _user_version(con: sqlite3.Connection) -> int:
    return con.execute("PRAGMA user_version").fetchone()[0]


def model_params(con: sqlite3.Connection, model_id: str, kind: str | None = None) -> dict:
    """Paramètres JSON d'un modèle enregistré."""
    sql = "SELECT params_json FROM models WHERE model_id = ?"
    args: tuple = (model_id,)
    if kind is not None:
        sql += " AND kind = ?"
        args += (kind,)
    row = con.execute(sql, args).fetchone()
    if row is None:
        label = f"{kind} " if kind else ""
        raise ValueError(f"{label}inconnu dans la table models : {model_id}")
    return json.loads(row["params_json"])


def encoder_params(con: sqlite3.Connection, encoder_id: str) -> dict:
    """Paramètres enregistrés par `embed` : f_e, fenêtre, pas, dimension, débit mesuré."""
    try:
        return model_params(con, encoder_id, kind="encoder")
    except ValueError as exc:
        raise ValueError(
            f"encodeur inconnu : {encoder_id} (lancer `kit <détecteur> embed`)"
        ) from exc


def register_model(
    con: sqlite3.Connection,
    model_id: str,
    kind: str,
    name: str,
    version: str,
    params: dict,
    sha256: str | None = None,
) -> None:
    """Ajoute ou met à jour une ligne du registre (§13.3)."""
    con.execute(
        "INSERT INTO models (model_id, kind, name, version, sha256, params_json, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(model_id) DO UPDATE SET "
        "params_json = excluded.params_json, sha256 = excluded.sha256",
        (model_id, kind, name, version, sha256, json.dumps(params), utc_now()),
    )
    con.commit()


def next_version(con: sqlite3.Connection, kind: str, name: str) -> str:
    """Version suivante d'un modèle : v1, v2, … Les versions précédentes restent en base."""
    versions = [
        int(row["version"][1:])
        for row in con.execute(
            "SELECT version FROM models WHERE kind = ? AND name = ?", (kind, name)
        )
        if str(row["version"]).startswith("v") and str(row["version"])[1:].isdigit()
    ]
    return f"v{max(versions, default=0) + 1}"


# Identité d'un enregistrement (`recorder.recording_id`) : `name`, le nom du fichier (Song Meter,
# Blanci : comportement d'avant le template) ; `path`, le chemin relatif à `paths.raw` (AudioMoth
# et tout enregistreur dont le nom ne dit pas le micro).
RECORDING_ID_MODES = ("name", "path")


def recording_id_mode(cfg: dict | None) -> str:
    """`recorder.recording_id` de la configuration (`name` si absent) ; `ValueError` sinon."""
    mode = ((cfg or {}).get("recorder") or {}).get("recording_id") or "name"
    if mode not in RECORDING_ID_MODES:
        raise ValueError(
            f"recorder.recording_id : {mode!r} inconnu (attendus : {', '.join(RECORDING_ID_MODES)})"
        )
    return str(mode)


def recording_key(path: str, mode: str = "name") -> str:
    """Identité d'un enregistrement, en minuscules et sans extension.

    `name` : son nom sans dossier. `<série>_<AAAAMMJJ>_<HHMMSS>` est unique pour un
    enregistreur donné et survit à la copie sur un autre disque, à une réorganisation des
    dossiers et au passage WAV ↔ FLAC.

    `path` : son chemin relatif à `paths.raw`, séparateurs « / », en Unicode NFC (le même
    dossier accentué lu sous macOS, en NFD, et sous Windows, en NFC, donne la même clé). Sûr
    quand le nom ne suffit pas (AudioMoth : `AAAAMMJJ_HHMMSS`, le même sur chaque carte) ; survit
    au passage WAV ↔ FLAC, pas à un déplacement de dossier (l'enregistrement devient un autre).
    """
    posix = path.replace("\\", "/")
    if mode == "name":
        return Path(posix).stem.lower()
    if mode != "path":
        raise ValueError(f"mode d'identifiant inconnu : {mode!r} (attendus : {RECORDING_ID_MODES})")
    folder, _, name = posix.strip("/").rpartition("/")
    stem = Path(name).stem
    key = f"{folder}/{stem}" if folder else stem
    return unicodedata.normalize("NFC", key).lower()


def recording_id_for(path: str, mode: str = "name") -> str:
    """Identifiant stable : SHA-256 de `recording_key` (16 premiers caractères). En mode `name`,
    indépendant du dossier et de la machine ; en mode `path`, du disque seulement."""
    return hashlib.sha256(recording_key(path, mode).encode("utf-8")).hexdigest()[:16]


# Durée des premières fenêtres annotées et de la grille w3 : leur identifiant garde la forme
# historique « <enregistrement>:<décalage> ». Toute autre durée est écrite dans l'identifiant.
LEGACY_WINDOW_S = 3.0


def window_id_for(recording_id: str, offset_s: float, dur_s: float = LEGACY_WINDOW_S) -> str:
    """Identifiant d'une fenêtre : enregistrement, décalage et durée (DECISIONS n° 65).

    Sans la durée, une fenêtre de 5 s (grille de beats) et une annotation de 3 s au même
    décalage, ou un label d'enregistrement entier (0 s, 120 s) et la fenêtre de 3 s à 0 s,
    partageraient la même ligne de `windows`, et la seconde hériterait de la durée de la
    première.
    """
    base = f"{recording_id}:{offset_s:.2f}"
    return base if abs(dur_s - LEGACY_WINDOW_S) < 1e-6 else f"{base}/{dur_s:.2f}"


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
