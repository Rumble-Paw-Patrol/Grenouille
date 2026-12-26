"""Ce que montre le tableau de bord, lu dans les fichiers du détecteur ou recalculé par les
fonctions du dépôt, toujours en lecture seule. Aucun chiffre n'est écrit ici à la main.

Par onglet, la source et la fonction :
- têtes par encodeur : `<reports>/tetes_<stock>.csv`, `_comparaisons.csv` et `.md` (écrits par
  `kit … heads` et l'étape `tetes`), `head_report` ;
- encodeurs comparés : scores hors fold (`<reports>/oof/`) et base en lecture seule,
  `compare_encoders` → `evaluation.full_benchmark.run_full_benchmark` ; plusieurs cibles : une
  à la fois ;
- coût et stocks : `<reports>/debit.csv` (`kit … throughput`), table `models`, partitions des
  stocks, `throughput` et `stocks` ;
- licences : `kit/tableau/licences.yaml`, `licence_table` ;
- logits : `<data>/logits/<stock>/lot_*.parquet` (scripts/encodage/logits_perch_v2.py) et la
  table `scores` (`<encodeur>:logit:<classe>`), `read_logits`, `logit_summary`,
  `logit_share_by`, `classifier_logits`.

Comparaisons : celles des rapports (IC par tirage avec remise des micros, Holm contre
la tête de référence),
et celle des encodeurs, recalculée ici sur les mêmes enregistrements avec la tête de référence
de chacun (`head.reference`) : une comparaison par encodeur contre l'encodeur de référence,
fixé d'avance par la config (`benchmark.reference`, sinon le premier de
`pipeline.score_encoders`, puis de `pipeline.encoders`). Sinon, la meilleure AP, dite choisie
après coup.
"""

from __future__ import annotations

import json
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from kit.core.config import config_path, read_yaml

LICENCES_FILE = Path(__file__).with_name("licences.yaml")
# Valeurs permises de `usage_commercial` (licences.yaml), dans l'ordre d'affichage, avec leur
# libellé (le symbole ne porte jamais seul le sens : le texte le dit aussi).
COMMERCIAL_USES = {
    "oui": "✓ oui",
    "sous_reserve": "! sous réserve",
    "non": "✗ non",
    "non_relevee": "? non relevée",
}
LICENCE_FIELDS = ("licence", "usage_commercial", "conditions", "source", "releve")
HEAD_PREFIX = "tetes_"
HEAD_COLUMNS = {"head", "level", "n_pos", "n_neg", "ap", "ap_lo", "ap_hi"}
LEVELS = {"recording": "enregistrement", "window": "fenêtre"}
THROUGHPUT_FILE = "debit.csv"
# Lots de logits (scripts/encodage/logits_perch_v2.py) : colonnes de clé, le reste est une
# classe par colonne.
LOGIT_KEYS = ("recording_id", "rang", "window_id", "offset_s")
LOGIT_LOTS = "lot_*.parquet"
LOGIT_QUANTILES = (0.5, 0.9, 0.99, 0.999, 0.9999)
LOGIT_THRESHOLDS = (0.0, 2.0, 4.0)
ALPHA = 0.05


# --- Lieux -------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Places:
    """Où le tableau de bord lit : rapports, stocks d'embeddings, base, dossiers de logits
    possibles (le premier qui existe gagne)."""

    reports: Path
    embeddings: Path
    db: Path
    logits: tuple[Path, ...]


def places(cfg: dict[str, Any]) -> Places:
    """Chemins du détecteur. Logits : `paths.logits`, là où les écrit
    scripts/encodage/logits_perch_v2.py (B20 de l'audit de portabilité ; Blanci : data/logits du
    dépôt) ; puis, pour des logits calculés avant ce réglage, à côté du dossier des stocks et
    au-dessus de celui de la base."""
    db = config_path(cfg, "db")
    embeddings = config_path(cfg, "embeddings")
    # Base à la racine d'un disque (E:/detecteur.sqlite) : pas de dossier au-dessus du sien.
    above = db.parents[1] if len(db.parents) > 1 else db.parent
    own = [config_path(cfg, "logits")] if (cfg.get("paths") or {}).get("logits") else []
    candidates = [*own, embeddings.parent / "logits", above / "logits"]
    logits = tuple(dict.fromkeys(candidates))  # sans doublon, ordre gardé
    return Places(config_path(cfg, "reports"), config_path(cfg, "embeddings"), db, logits)


def open_database(cfg: dict[str, Any]) -> sqlite3.Connection | None:
    """Base du détecteur en lecture seule (`pipeline.read_only_database` : ni `-wal` ni `-shm`
    créés à côté d'une base fermée), ou None si elle n'existe pas."""
    from kit.pipeline import read_only_database

    return read_only_database(cfg)


def modified(path: Path) -> float:
    """Date de modification d'un fichier ou d'un dossier (0 s'il manque) : clé de cache, pour
    qu'un rapport réécrit soit relu."""
    try:
        return path.stat().st_mtime
    except OSError:
        return 0.0


# --- Licences ----------------------------------------------------------------------------------


def read_licences(path: Path = LICENCES_FILE) -> dict[str, dict[str, str]]:
    """Le registre des licences, contrôlé : chaque entrée a tous les champs de
    `LICENCE_FIELDS`, et `usage_commercial` est une valeur de `COMMERCIAL_USES` ; sinon
    `ValueError` (une faute de frappe ne doit pas afficher un encodeur libre par erreur). Un
    encodeur écrit deux fois est refusé aussi (`config.read_yaml`)."""
    raw = read_yaml(path)
    out = {}
    for name, entry in raw.items():
        missing = [f for f in LICENCE_FIELDS if f not in (entry or {})]
        if missing:
            raise ValueError(f"licence de {name} : champs manquants {missing}")
        if entry["usage_commercial"] not in COMMERCIAL_USES:
            raise ValueError(
                f"licence de {name} : usage_commercial {entry['usage_commercial']!r} inconnu "
                f"(attendu : {', '.join(COMMERCIAL_USES)})"
            )
        out[str(name)] = {f: str(entry[f]) for f in LICENCE_FIELDS}
    return out


def used_encoders(cfg: dict[str, Any], stock_names: list[str] | None = None) -> list[str]:
    """Encodeurs du détecteur : ceux de `pipeline.encoders` et `pipeline.score_encoders`, puis
    ceux dont il a un stock en base (`stock_names`), sans doublon, dans cet ordre."""
    settings = cfg.get("pipeline") or {}
    names: list[str] = []
    for key in ("encoders", "score_encoders"):
        value = settings.get(key) or []
        names += [value] if isinstance(value, str) else list(value)
    names += list(stock_names or [])
    return list(dict.fromkeys(n for n in names if n))


def licence_table(
    cfg: dict[str, Any],
    licences: dict[str, dict[str, str]] | None = None,
    stock_names: list[str] | None = None,
) -> pd.DataFrame:
    """Une ligne par encodeur déclaré (`encoders.models`) : licence, usage commercial (code et
    libellé), conditions, source, date du relevé, et `detecteur` (vrai s'il sert à ce détecteur,
    `used_encoders`). Un encodeur absent du registre : « non relevée ». Les encodeurs du
    détecteur d'abord, puis l'ordre de la config."""
    licences = read_licences() if licences is None else licences
    used = used_encoders(cfg, stock_names)
    declared = list((cfg.get("encoders") or {}).get("models") or {})
    rows = []
    for name in list(dict.fromkeys(used + declared)):
        entry = licences.get(name) or {
            "licence": "non relevée",
            "usage_commercial": "non_relevee",
            "conditions": "absent de kit/tableau/licences.yaml",
            "source": "",
            "releve": "",
        }
        rows.append(
            {
                "encodeur": name,
                "detecteur": name in used,
                **entry,
                "usage": COMMERCIAL_USES[entry["usage_commercial"]],
            }
        )
    return pd.DataFrame(rows)


# --- Rapports de têtes -------------------------------------------------------------------------


@dataclass
class HeadReport:
    """Rapport du benchmark des têtes d'un stock : tableau (une ligne par tête et niveau),
    comparaisons à la tête de référence (enregistrements, Holm), verdict de la sélection
    honnête (R74, R80) s'il y en a un, date du fichier."""

    stock: str
    table: pd.DataFrame
    comparisons: pd.DataFrame
    selection: str | None
    written: datetime


def head_report_stocks(reports: Path) -> list[str]:
    """Stocks qui ont un rapport `tetes_<stock>.csv` lisible (les colonnes `HEAD_COLUMNS`)."""
    out = []
    for path in sorted(reports.glob(f"{HEAD_PREFIX}*.csv")):
        if path.stem.endswith("_comparaisons"):
            continue
        try:
            columns = set(pd.read_csv(path, nrows=0).columns)
        except (OSError, ValueError):
            continue
        if HEAD_COLUMNS <= columns:
            out.append(path.stem[len(HEAD_PREFIX) :])
    return out


def report_label(stock: str) -> str:
    """Nom affiché d'un rapport de `head_report_stocks` : le stock ; à plusieurs cibles, celle du
    rapport à part (`tetes_<stock>_<cible>.csv` : « <stock> (cible strix) », pas un stock
    « <stock>_strix » ; reste de S39 de l'audit de portabilité)."""
    from kit.inputs.labels import TARGET_CODES

    if len(TARGET_CODES) > 1:
        for code in sorted(TARGET_CODES, key=len, reverse=True):
            if stock.endswith(f"_{code}"):
                return f"{stock.removesuffix(f'_{code}')} (cible {code})"
    return stock


def _section(markdown: str, title: str) -> str | None:
    """Paragraphe sous `## <title>` d'un rapport Markdown, ou None."""
    match = re.search(rf"^## {re.escape(title)}\s*\n(.*?)(?=^## |\Z)", markdown, re.M | re.S)
    text = match.group(1).strip() if match else ""
    return text or None


def _comparisons(path: Path) -> pd.DataFrame:
    """CSV des comparaisons à la tête de référence ; vide s'il manque ou s'il n'a pas même
    d'en-tête : un benchmark d'une seule tête (`pipeline.heads: [logistic]`, le défaut d'un
    détecteur neuf) n'avait rien à comparer, et les rapports d'avant le correctif écrivaient un
    fichier sans colonnes, que `read_csv` refuse (EmptyDataError)."""
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def head_report(reports: Path, stock: str) -> HeadReport:
    """Le rapport `tetes_<stock>` : CSV des têtes (trié par niveau puis AP décroissante), CSV des
    comparaisons (vide s'il manque), section « Sélection honnête » du Markdown."""
    stem = f"{HEAD_PREFIX}{stock}"  # pas de with_suffix : « bacpipe1.3.5 » a des points
    csv = reports / f"{stem}.csv"
    table = pd.read_csv(csv)
    table = table.sort_values(["level", "ap"], ascending=[True, False], kind="stable")
    comparisons = _comparisons(reports / f"{stem}_comparaisons.csv")
    markdown_path = reports / f"{stem}.md"
    selection = None
    if markdown_path.exists():
        selection = _section(
            markdown_path.read_text(encoding="utf-8"), "Sélection honnête (R74, R80)"
        )
    return HeadReport(
        stock,
        table.reset_index(drop=True),
        comparisons,
        selection,
        datetime.fromtimestamp(modified(csv)),
    )


# --- Encodeurs comparés ------------------------------------------------------------------------


def encoder_names(con: sqlite3.Connection | None) -> dict[str, str]:
    """Stock → nom de l'encodeur (`models.name`, sorte `encoder`)."""
    if con is None:
        return {}
    try:
        rows = con.execute("SELECT model_id, name FROM models WHERE kind = 'encoder'").fetchall()
    except sqlite3.Error:
        return {}
    return {str(model_id): str(name) for model_id, name in rows}


def _name_of(stock: str, names: dict[str, str]) -> str:
    """Nom d'encodeur d'un stock : la base, sinon le début du stock (`birdnet-bacpipe1.3.5`,
    `perch_v2@o70` → `birdnet`, `perch_v2`)."""
    return names.get(stock) or re.split(r"[-@]", stock, maxsplit=1)[0]


def reference_sources(sources: pd.DataFrame, head: str) -> list[str]:
    """Sources hors fold `<stock>/<head>` de la sorte `encoder_head` : la tête de référence de
    chaque stock qui en a une."""
    if sources.empty:
        return []
    part = sources[sources["kind"] == "encoder_head"]
    return sorted(s for s in part["source"] if s.split("/", 1)[-1] == head)


def reference_source(
    cfg: dict[str, Any], candidates: list[str], names: dict[str, str], suffix: str = ""
) -> str | None:
    """Source de référence fixée d'avance : `benchmark.reference` si elle est parmi les
    candidates (ou avec `suffix`, « :<cible> » : référence commune, à sa cible), sinon celle du
    premier encodeur de `pipeline.score_encoders`, puis de `pipeline.encoders`, qui en a une.
    None : rien de fixé d'avance (la meilleure AP sera prise, et dite choisie après coup)."""
    wanted = (cfg.get("benchmark") or {}).get("reference")
    for source in (wanted, f"{wanted}{suffix}"):
        if source in candidates:
            return source
    settings = cfg.get("pipeline") or {}
    for key in ("score_encoders", "encoders"):
        value = settings.get(key) or []
        for encoder in [value] if isinstance(value, str) else value:
            for source in candidates:
                if _name_of(source.split("/", 1)[0], names) == encoder:
                    return source
    return None


def holm_needs(n_comparisons: int, alpha: float = ALPHA) -> int:
    """Tirages avec remise qu'il faut au minimum pour que Holm puisse conclure sur
    `n_comparisons` comparaisons : la plus petite p, 2/(n + 1), doit passer sous α/M, d'où
    n ≥ 2M/α (config/default.yaml, section head ; le dixième de ce que la config conseille)."""
    return int(np.ceil(2 * max(n_comparisons, 1) / alpha))


def compare_encoders(
    con: sqlite3.Connection, cfg: dict[str, Any], target: str | None = None
) -> dict[str, Any] | None:
    """Encodeurs comparés sur les mêmes enregistrements : la tête de référence de chacun
    (`head.reference`), scores hors fold, niveau enregistrement, AP [IC par tirage avec
    remise des micros],
    rappel aux précisions plancher [Wilson], écart apparié à l'encodeur de référence avec Holm
    (`run_full_benchmark`, `common=True`). None s'il y a moins de deux stocks à comparer.
    Ajoute : la tête, les noms d'encodeurs, le nombre de tirages et le minimum pour Holm.
    Plusieurs cibles : celle de `target` (obligatoire, `labels.resolve_target`), par ses seules
    sources `<stock>/<tête>:<cible>`, comme `benchmark-all` (S39 de l'audit de portabilité).
    Garde du jeu de test : une source qui a utilisé des points d'écoute de test n'est pas
    comparée (`reserved`) ; ValueError qui les nomme s'il reste moins de deux encodeurs."""
    from kit.evaluation.full_benchmark import run_full_benchmark
    from kit.evaluation.oof import list_sources, load_oof
    from kit.inputs.frozen import reserved_message, reserved_sources
    from kit.inputs.labels import target_part

    suffix = target_part(target)
    head = (cfg.get("head") or {}).get("reference", "logistic")
    candidates = reference_sources(list_sources(cfg), f"{head}{suffix}")
    if len(candidates) < 2:
        return None
    used = reserved_sources(cfg, load_oof(cfg, candidates))
    kept = len(candidates) - len(used)
    if kept < 2:  # dit avant le calcul, long
        raise ValueError(
            f"il faut deux encodeurs, {kept} utilisable ; sources {reserved_message(used)}"
        )
    names = encoder_names(con)
    reference = reference_source(cfg, candidates, names, suffix)
    out = run_full_benchmark(con, cfg, candidates, reference, common=True, target=target)
    n_boot = int(cfg["benchmark"]["n_boot"])
    m = kept - 1
    out |= {
        "head": head,
        "names": {s: _name_of(s.split("/", 1)[0], names) for s in candidates},
        "n_boot": n_boot,
        "n_boot_holm": holm_needs(m),
        "n_comparisons": m,
        "p_floor": 2 / (n_boot + 1),
    }
    return out


def oof_sources(cfg: dict[str, Any]) -> pd.DataFrame:
    """Sources du stock de scores hors fold (`oof.list_sources`), vide s'il n'y en a pas."""
    from kit.evaluation.oof import list_sources

    try:
        return list_sources(cfg)
    except (OSError, ValueError):
        return pd.DataFrame(columns=["source", "kind", "n_windows", "n_recordings", "n_pos"])


# --- Coût et stocks ----------------------------------------------------------------------------


def throughput(reports: Path) -> tuple[pd.DataFrame, str | None]:
    """Débit mesuré (`<reports>/debit.csv`, `kit … throughput`) et la machine de la mesure
    (ligne « Machine : » de `debit.md`). Vide si la mesure n'a pas été faite."""
    path = reports / THROUGHPUT_FILE
    if not path.exists():
        return pd.DataFrame(), None
    table = pd.read_csv(path)
    machine = None
    markdown = path.with_suffix(".md")
    if markdown.exists():
        for line in markdown.read_text(encoding="utf-8").splitlines():
            if line.startswith("Machine"):
                machine = line.strip()
                break
    if "windows_per_s" in table:
        table = table.sort_values("windows_per_s", ascending=False, kind="stable")
    return table.reset_index(drop=True), machine


def stock_files(root: Path, stock: str) -> tuple[int, int, float]:
    """(partitions, fenêtres, Go) d'un stock sur disque : fenêtres lues dans les métadonnées des
    fichiers Parquet, sans lire les données (morceaux pas encore fondus compris). (0, 0, 0) si le
    dossier manque."""
    import pyarrow.parquet as pq

    from kit.embedding.store import EmbeddingStore

    store = EmbeddingStore(root, stock)
    if not store.directory.is_dir():
        return 0, 0, 0.0
    files = rows = size = 0
    for path in store.fragments():
        files += 1
        size += path.stat().st_size
        rows += pq.ParquetFile(path).metadata.num_rows
    return files, rows, size / 1e9


def encode_mode(cfg: dict[str, Any]) -> str:
    """Ce qu'encode le clic 2 (`pipeline.encode`) : « annotated » ou « all »."""
    return str((cfg.get("pipeline") or {}).get("encode", "all"))


def encodable_durations(
    con: sqlite3.Connection, cfg: dict[str, Any], *, annotated: bool = False
) -> pd.Series:
    """Durées (s) des enregistrements encodables du détecteur : l'inventaire moins ceux que ses
    drapeaux écartent (`embed.select_recordings`, `qc.excluding_flags`), comme `kit … embed`.
    `annotated` : les seuls annotés (`dataset.benchmark_subset`), ceux qu'encode le clic 2 en
    `pipeline.encode: annotated` (F70 de l'audit de portabilité ; la jauge choisit entre les
    deux, `gauge_reference`)."""
    from kit.embedding.embed import select_recordings
    from kit.inputs.dataset import benchmark_subset
    from kit.inputs.qc import excluding_flags

    recordings = select_recordings(con, exclude_flags=excluding_flags(cfg))
    if annotated:
        try:
            kept = set(benchmark_subset(con, cfg)["recording_id"])
        except ValueError:  # rien d'annoté
            kept = set()
        recordings = recordings[recordings["recording_id"].isin(kept)]
    return recordings["duration_s"]


def expected_windows(durations: pd.Series, window_s: float, hop_s: float) -> int:
    """Fenêtres que la grille d'un stock (`grid.window_grid` : fenêtre, pas) donne pour ces
    durées : ce que le stock contiendrait s'il couvrait tous ces enregistrements."""
    from kit.embedding.grid import window_grid

    counts = durations.dropna().round(2).value_counts()
    return int(sum(n * len(window_grid(float(d), window_s, hop_s)) for d, n in counts.items()))


def gauge_reference(on_disk: Any, corpus: Any, annotated: Any) -> str:
    """À quoi se rapporte la jauge d'un stock : « annotés » (ce qu'encode le clic 2 en
    `pipeline.encode: annotated`) tant que ses fenêtres sur disque restent sous la moyenne
    géométrique des fenêtres attendues des annotés et du corpus, « corpus » au-delà (stock
    étendu par le clic 3 ou un script), sans annotés attendus, ou en mode `all` (`annotated`
    None). Le stock est ainsi jugé contre la plus proche des deux, en rapport : quelques
    fenêtres d'enregistrements écartés depuis ne font pas passer au corpus un stock des
    annotés, un stock du corpus presque complet ne passe pas aux annotés. F70 de l'audit de
    portabilité, repris le 21/12/2026 : rapportée aux seuls annotés, la jauge de Blanci, dont
    les stocks couvrent le corpus, affichait ≈ 11 800 %."""
    if any(v is None or pd.isna(v) for v in (on_disk, corpus, annotated)) or not annotated:
        return "corpus"
    return "corpus" if float(on_disk) ** 2 > float(annotated) * float(corpus) else "annotés"


def stocks(
    con: sqlite3.Connection | None,
    cfg: dict[str, Any],
    *,
    disk: bool = True,
    durations: pd.Series | None = None,
    annotated: pd.Series | None = None,
) -> pd.DataFrame:
    """Une ligne par stock d'encodeur en base (table `models`) : nom, fenêtre, pas, dimension,
    débit du dernier passage, cumul de tous les passages (`totals` : enregistrements, fenêtres,
    heures de calcul ; absent pour un stock encodé avant le cumul), et avec `disk` : partitions,
    fenêtres et taille sur disque (`stock_files` ; quelques secondes par stock sur un disque
    externe). Avec `durations` (`encodable_durations`, le corpus) : `encodables`, le même pour
    tous, et `fenetres_corpus`, ce que la grille de chaque stock donne sur ces enregistrements
    (`expected_windows`) ; avec `annotated` (les seuls annotés, mode `pipeline.encode:
    annotated`) : `encodables_annotes` et `fenetres_annotes`. `reference` (`gauge_reference`)
    dit lequel des deux la jauge prend, `fenetres_attendues` est le sien."""
    columns = [
        "stock", "encodeur", "window_s", "hop_s", "dim", "fenetres_par_s", "temps_reel",
        "enregistrements_cumul", "fenetres_cumul", "heures_calcul", "passages",
        "partitions", "fenetres_disque", "go", "encodables", "encodables_annotes",
        "fenetres_corpus", "fenetres_annotes", "reference", "fenetres_attendues",
    ]  # fmt: skip
    if con is None:
        return pd.DataFrame(columns=columns)
    try:
        rows = con.execute(
            "SELECT model_id, name, params_json FROM models WHERE kind = 'encoder' "
            "ORDER BY model_id"
        ).fetchall()
    except sqlite3.Error:
        return pd.DataFrame(columns=columns)
    root = config_path(cfg, "embeddings")
    encodables = None if durations is None else len(durations)
    out = []
    for model_id, name, params in rows:
        p = json.loads(params or "{}")
        last = p.get("last_run") or {}
        totals = p.get("totals") or {}
        files, windows, size = stock_files(root, model_id) if disk else (None, None, None)
        grid = (p["window_s"], p["hop_s"]) if p.get("window_s") and p.get("hop_s") else None
        corpus = expected_windows(durations, *grid) if grid and durations is not None else None
        heard = expected_windows(annotated, *grid) if grid and annotated is not None else None
        reference = None if corpus is None else gauge_reference(windows, corpus, heard)
        out.append(
            {
                "stock": model_id,
                "encodeur": name,
                "window_s": p.get("window_s"),
                "hop_s": p.get("hop_s"),
                "dim": p.get("dim"),
                "fenetres_par_s": last.get("windows_per_s"),
                "temps_reel": last.get("realtime_factor"),
                "enregistrements_cumul": totals.get("recordings"),
                "fenetres_cumul": totals.get("windows"),
                "heures_calcul": (totals["wall_s"] / 3600) if "wall_s" in totals else None,
                "passages": totals.get("runs"),
                "partitions": files,
                "fenetres_disque": windows,
                "go": size,
                "encodables": encodables,
                "encodables_annotes": None if annotated is None else len(annotated),
                "fenetres_corpus": corpus,
                "fenetres_annotes": heard,
                "reference": reference,
                "fenetres_attendues": heard if reference == "annotés" else corpus,
            }
        )
    return pd.DataFrame(out, columns=columns)


def stock_recording_count(cfg: dict[str, Any], stock: str) -> int:
    """Enregistrements distincts d'un stock (`pipeline.stock_recordings` : la colonne
    recording_id de toutes les partitions, lente sur un gros stock), pour remplacer le cumul
    des passages, qui compte deux fois un enregistrement réencodé."""
    from kit.pipeline import stock_recordings

    return len(stock_recordings(cfg, stock))


# --- Logits ------------------------------------------------------------------------------------


def logit_stocks(cfg: dict[str, Any]) -> list[Path]:
    """Dossiers de logits du détecteur (`<data>/logits/<stock>/` avec des `lot_*.parquet`),
    dans le premier dossier de `Places.logits` qui en a."""
    for folder in places(cfg).logits:
        if folder.is_dir():
            found = sorted(p for p in folder.iterdir() if p.is_dir() and any(p.glob(LOGIT_LOTS)))
            if found:
                return found
    return []


def logit_lots(stock: Path) -> list[Path]:
    return sorted(stock.glob(LOGIT_LOTS))


def logit_classes(stock: Path) -> list[str]:
    """Classes d'un stock de logits : les colonnes du premier lot, clés exceptées."""
    import pyarrow.parquet as pq

    lots = logit_lots(stock)
    if not lots:
        return []
    names = pq.ParquetFile(lots[0]).schema_arrow.names
    return [n for n in names if n not in LOGIT_KEYS]


def default_logit_classes(stock: Path | str, classes: list[str]) -> list[str]:
    """Classes cochées à l'ouverture de l'onglet Logits : celle de chaque cible que déclare
    `cibles.yaml` pour ce modèle (`labels.foundation_classes`, bloc `modeles_fondation`), si le
    stock l'a, trois au plus ; sinon la première colonne. F71 de l'audit de portabilité : Rain
    et Kwata s'ouvraient sur Gunshot_and_gunfire, première des 60 colonnes de leur stock."""
    from kit.inputs.labels import TARGET_CODES, foundation_classes

    name = Path(stock).name
    wanted = [(foundation_classes(name, code) or {}).get("classe") for code in TARGET_CODES]
    found = [c for c in dict.fromkeys(wanted) if c in classes]
    return found[:3] or classes[:1]


def read_logits(stock: Path, classes: list[str]) -> pd.DataFrame:
    """Logits des classes demandées, une ligne par fenêtre : recording_id (catégoriel),
    offset_s, puis une colonne par classe (float32). Seules ces colonnes sont lues."""
    import pyarrow.dataset as ds

    lots = logit_lots(stock)
    if not lots or not classes:
        return pd.DataFrame(columns=["recording_id", "offset_s", *classes])
    table = ds.dataset([str(p) for p in lots], format="parquet").to_table(
        columns=["recording_id", "offset_s", *classes]
    )
    frame = table.to_pandas()
    frame["recording_id"] = frame["recording_id"].astype("category")
    return frame


def logit_summary(
    frame: pd.DataFrame,
    classes: list[str],
    quantiles: tuple[float, ...] = LOGIT_QUANTILES,
    thresholds: tuple[float, ...] = LOGIT_THRESHOLDS,
) -> pd.DataFrame:
    """Par classe : fenêtres, enregistrements, minimum, moyenne, quantiles, maximum, part des
    fenêtres au-dessus de chaque seuil. Un logit n'est pas une probabilité : un quantile dit où
    une fenêtre se range dans le stock, pas si la classe y est."""
    rows = []
    n_recordings = int(frame["recording_id"].nunique()) if len(frame) else 0
    for name in classes:
        values = frame[name].to_numpy(dtype=float)
        values = values[np.isfinite(values)]
        row: dict[str, Any] = {
            "classe": name,
            "fenetres": len(values),
            "enregistrements": n_recordings,
        }
        if len(values):
            row |= {"min": values.min(), "moyenne": values.mean()}
            for q, v in zip(quantiles, np.quantile(values, quantiles), strict=True):
                row[f"q{q * 100:g}"] = float(v)
            row["max"] = values.max()
            for t in thresholds:
                row[f"part_sup_{t:g}"] = float((values > t).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def recording_context(
    con: sqlite3.Connection | None, recording_ids: pd.Series | None = None
) -> pd.DataFrame:
    """Jeu, site et début (UTC) des enregistrements, lus dans la base (`recordings`)."""
    if con is None:
        return pd.DataFrame(columns=["recording_id", "dataset", "site", "start_utc"])
    frame = pd.read_sql_query(
        "SELECT recording_id, dataset, site, start_utc FROM recordings", con
    )
    if recording_ids is not None:
        frame = frame[frame["recording_id"].isin(set(recording_ids.astype(str)))]
    return frame.reset_index(drop=True)


def logit_share_by(
    frame: pd.DataFrame,
    name: str,
    context: pd.DataFrame,
    by: str,
    quantile: float = 0.999,
    utc_offset_h: float = 0.0,
) -> pd.DataFrame:
    """Part des ENREGISTREMENTS dont au moins une fenêtre dépasse le quantile `quantile` de la
    classe (calculé sur tout le stock), par heure locale de la fenêtre (`by="heure"`,
    `recorder.filename_utc_offset_h`) ou par site (`by="site"`), avec l'intervalle de Wilson à
    95 %. L'enregistrement, pas la fenêtre, est l'unité : les fenêtres d'un même enregistrement
    ne sont pas indépendantes. Un enregistrement à cheval sur deux heures compte dans chacune.
    Une colonne `utc_offset_h` de `context` (`core.heures.utc_offsets`, décalage du site de
    chaque jeu) l'emporte sur `utc_offset_h`. Un enregistrement sans heure de début n'entre pas
    dans la lecture par heure : `logit_hours_coverage` les compte.
    Colonnes : groupe, enregistrements, au_dessus, part, part_lo, part_hi, seuil."""
    from kit.evaluation.evaluate import wilson_interval

    if by not in ("heure", "site"):
        raise ValueError(f"regroupement inconnu : {by!r} (heure ou site)")
    empty = pd.DataFrame(
        columns=[by, "enregistrements", "au_dessus", "part", "part_lo", "part_hi", "seuil"]
    )
    values = frame[name].to_numpy(dtype=float)
    if not len(values) or context.empty:
        return empty
    threshold = float(np.nanquantile(values, quantile))
    # Calcul sur les codes des enregistrements (une catégorie par enregistrement) : 2,5 millions
    # de fenêtres se regroupent en une seconde, là où une jointure sur le texte en prend vingt.
    ids = frame["recording_id"].astype("category")
    codes = ids.cat.codes.to_numpy()
    known = context.drop_duplicates("recording_id").set_index("recording_id")
    known = known.reindex(ids.cat.categories.astype(str))
    if by == "heure":
        start = pd.to_datetime(known["start_utc"], utc=True, errors="coerce")
        start_s = np.where(
            start.isna(), np.nan, start.to_numpy(dtype="datetime64[ns]").astype("int64") / 1e9
        )
        if "utc_offset_h" in known:
            shift = known["utc_offset_h"].to_numpy(dtype=float)[codes] * 3600
        else:
            shift = utc_offset_h * 3600
        local_s = start_s[codes] + frame["offset_s"].to_numpy(dtype=float) + shift
        valid = np.isfinite(local_s) & (codes >= 0)
        group = np.floor(np.nan_to_num(local_s) / 3600).astype(np.int64) % 24
        labels = None
    else:
        site_codes, labels = pd.factorize(known["site"])
        group = site_codes[codes]
        valid = (codes >= 0) & (group >= 0)
    pairs = pd.DataFrame({"g": group[valid], "r": codes[valid], "a": (values >= threshold)[valid]})
    if pairs.empty:
        return empty
    per = pairs.groupby(["g", "r"], sort=True)["a"].max().reset_index()
    rows = []
    for key, part in per.groupby("g", sort=True):
        n, k = len(part), int(part["a"].sum())
        lo, hi = wilson_interval(k, n)
        rows.append(
            {
                by: int(key) if labels is None else labels[int(key)],
                "enregistrements": n,
                "au_dessus": k,
                "part": k / n,
                "part_lo": lo,
                "part_hi": hi,
                "seuil": threshold,
            }
        )
    out = pd.DataFrame(rows, columns=empty.columns)
    return out.sort_values(by, kind="stable").reset_index(drop=True)


def logit_hours_coverage(frame: pd.DataFrame, context: pd.DataFrame) -> dict[str, int]:
    """Enregistrements du stock de logits : `enregistrements` (distincts), `en_base` (connus de
    `recordings`), `dates` (en base, avec une heure de début). L'onglet Logits sépare ainsi
    « absents de la base » et « sans heure de début » : des clips non datés gardent la lecture
    par site."""
    ids = set(frame["recording_id"].astype(str)) if "recording_id" in frame else set()
    known = context[context["recording_id"].astype(str).isin(ids)].drop_duplicates(
        "recording_id"
    )
    start = pd.to_datetime(known["start_utc"], utc=True, errors="coerce")
    return {
        "enregistrements": len(ids),
        "en_base": int(len(known)),
        "dates": int(start.notna().sum()),
    }


def logit_hours_shown(coverage: dict[str, int], minimum: int) -> bool:
    """La lecture par heure de l'onglet Logits se trace-t-elle ? Non sans aucun enregistrement
    daté, ni quand des enregistrements sans heure de début laissent moins de `minimum` datés ;
    un stock tout daté, même petit, se trace (même règle que `activity.min_dated`).
    `coverage` : `logit_hours_coverage`."""
    if not coverage["dates"]:
        return False
    return coverage["dates"] >= coverage["en_base"] or coverage["dates"] >= minimum


def logit_zone(frame: pd.DataFrame, context: pd.DataFrame, default: float) -> str:
    """Fuseau des heures locales de l'onglet Logits, d'après les seuls enregistrements du stock
    (colonne `utc_offset_h` de `context`, `core.heures.utc_offsets`) : « UTC-6 » s'ils sont
    tous au même décalage, celui de leur jeu ; `default` (`recorder.filename_utc_offset_h`) si
    aucun n'est en base ; sinon « heure locale du site de chaque jeu »."""
    ids = set(frame["recording_id"].astype(str)) if "recording_id" in frame else set()
    if "utc_offset_h" in context:
        mine = context.loc[context["recording_id"].astype(str).isin(ids), "utc_offset_h"]
        zones = sorted(set(mine.dropna().astype(float)))
    else:
        zones = []
    if len(zones) > 1:
        return "heure locale du site de chaque jeu"
    return f"UTC{(zones[0] if zones else float(default)):+g}"


def classifier_logits(con: sqlite3.Connection | None) -> pd.DataFrame:
    """Classifieurs d'origine gardés à l'encodage (`logit_classes` d'un encodeur, rangés dans
    `scores` sous `<stock>:logit:<classe>`) : une ligne par classe, fenêtres, min, moyenne,
    max. Vide pour un détecteur qui n'en a pas gardé."""
    columns = ["source", "fenetres", "min", "moyenne", "max"]
    if con is None:
        return pd.DataFrame(columns=columns)
    try:
        rows = con.execute(
            "SELECT model_id, COUNT(*), MIN(score), AVG(score), MAX(score) FROM scores "
            "WHERE model_id LIKE '%:logit:%' GROUP BY model_id ORDER BY model_id"
        ).fetchall()
    except sqlite3.Error:
        return pd.DataFrame(columns=columns)
    return pd.DataFrame([tuple(r) for r in rows], columns=columns)
