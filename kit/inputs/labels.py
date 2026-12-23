"""Schéma de labels (§5) et analyse des commentaires libres.

Les cibles du détecteur (une ou plusieurs espèces, ou taxons) viennent du `cibles.yaml` de son
dossier (`detecteurs/<Nom>/cibles.yaml`, `core/detecteurs.targets_file`), lu à l'import : le
détecteur du processus doit donc être connu avant (`kit <détecteur> …`, variable
`KIT_DETECTEUR`). Pour chaque cible : code, nom, nom court, zones tampons de l'apprentissage et
réglages du signal (bande, durée des notes, rythme : `signal_of`). Les labels qui les disent en
dérivent (`POSITIVE_LABELS`, `CHORUS_LABELS`, `UNCERTAIN_LABELS`, `target_of`). Pour en étudier
d'autres, on change ce fichier et la base annotée, pas le code.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from kit.core import detecteurs

TARGET_FILE = detecteurs.targets_file()
# Zones tampons d'une cible qui n'en donne pas (`tampons_s` de cibles.yaml), en secondes ; un
# détecteur sans cibles.yaml est une erreur (`read_targets`).
_EDGES_DEFAULT = {"debut": 0.07, "fin": 0.2}
# Étiquettes hors cibles (faux amis, autres taxons, fond…) : aucun code de cible ne doit en
# produire une (`check_target_code`).
OTHER_LABELS = (
    "bird",
    "amphibian",
    "orthoptera",
    "amphibian_contact_call",
    "false_friend",
    "rain",
    "artefact_muffled",
    "artefact_in_bag",  # ancien nom de artefact_muffled (n° 203), encore lu
    "background",
    "other",
    "uncertain",
)
# Étiquette d'intervalle reçue que rien ne reconnaît (`externes.label_resolver`) :
# `inconnu_<nom simplifié>`, écartée de l'apprentissage comme un doute sur toutes les cibles
# (`dataset.interval_labels`) tant qu'une correspondance ne la rattache pas (S99 de l'audit de
# portabilité : rangée en `custom_…`, elle était un négatif dur, même pour un nom de la cible
# mal écrit). Une étiquette ajoutée dans le poste (`custom_…`) reste un négatif nommé.
UNKNOWN_PREFIX = "inconnu_"


def is_unknown(label: Any) -> bool:
    """Étiquette reçue non reconnue (`UNKNOWN_PREFIX`) ?"""
    return isinstance(label, str) and label.startswith(UNKNOWN_PREFIX)


# Pseudo-étiquettes de la chaîne : `edge` = fenêtre au bord d'un intervalle tracé, mise de côté
# (`workbench.interval_labels`).
PSEUDO_LABELS = ("edge",)
# Colonnes de comptage déjà prises (`n_<x>` des exports, descripteurs, accords, rapports) : la
# colonne `n_<code>` d'une cible ne doit pas en être une (n_positive, n_edge, n_windows…).
RESERVED_COUNTS = (
    "pos",
    "neg",
    "positive",
    "negative",
    "positive_first",
    "positive_second",
    "windows",
    "recordings",
    "mics",
    "sites",
    "calls",
    "isolated",
    "gaps",
    "edge",
    "boot",
    "splits",
    "targets",
    "species",
    "listened",
    "labelled",
    "verified",
    "unknown",
    "missing",
    "normal",
    "tokens",
    "slots",
    "inputs",
    "clusters",
)
# Clés de `recordings.qc_flags` (drapeaux, `inputs/qc.py`, qui importe ce module : la liste est
# donc tenue ici, et un test vérifie qu'elle contient tous ceux de qc.py). Un code de cible égal
# à l'une d'elles (« rain », « muffled »…) mêlerait l'étiquette et le drapeau.
FLAG_NAMES = (
    "silent",
    "muffled",
    "muffled_0",
    "muffled_1",
    "in_bag",
    "duration_off",
    "off_campaign",
    "clock_off",
    "clock_corrected",
    "survey_edge",
    "rain",
    "discard",  # enregistrement dit inutilisable à l'écoute (« poubelle », « micro dans le sac »)
    "lossy_source",  # WAV converti depuis un format avec perte (`kit … convertir`)
    "keep",
    "annotated",
    "confirmed_muffled",
    "confirmed_duration_off",
    "confirmed_off_campaign",
)
# Codes de remplacement proposés quand un code de cible est pris (ex. « rain » : déjà une
# étiquette hors cibles et un drapeau d'écoute → « pluie », le code du détecteur Rain).
_SUGGESTIONS = {"rain": "pluie", "background": "fond", "other": "autre", "bird": "oiseau"}


def _short(name: str) -> str:
    """« Anomaloglossus blanci » → « A. blanci » : seul un binôme latin est abrégé, tout autre
    nom reste entier (`nouveau.short_name`, F43 de l'audit de portabilité)."""
    from kit.nouveau import short_name

    return short_name(name)


def target_labels(code: str) -> tuple[str, ...]:
    """Les étiquettes qu'un code de cible produit : chant, ancien label de fenêtre, chœur,
    douteux."""
    return (code, f"{code}_solo", f"{code}_chorus", f"{code}_uncertain")


# Forme d'un code de cible (F42 de l'audit de portabilité) : il entre dans le nom du dossier
# d'une tête (« a:b » refusé par Windows à l'enregistrement, après tout le calcul ; « x/y » un
# sous-dossier) ; préfixes des classes hors cibles (`custom_`, `inconnu_`) refusés.
CODE_PATTERN = re.compile(r"[a-z][a-z0-9_]*")
RESERVED_PREFIXES = ("custom_", UNKNOWN_PREFIX)


def check_target_code(code: str, taken: set[str] | frozenset[str] = frozenset()) -> None:
    """ValueError si le code n'a pas la forme `CODE_PATTERN` ou commence par un préfixe de
    `RESERVED_PREFIXES` (le message propose `nouveau.code_from(code)`), si une étiquette du
    code `code` (`target_labels`) est déjà une étiquette hors cibles (`OTHER_LABELS`), une
    pseudo-étiquette (`PSEUDO_LABELS`), un drapeau (`FLAG_NAMES`) ou une étiquette d'une autre
    cible (`taken`), ou si sa colonne `n_<code>` est déjà prise (`RESERVED_COUNTS`) ; le message
    propose un autre code."""
    if not CODE_PATTERN.fullmatch(code) or code.startswith(RESERVED_PREFIXES):
        from kit.nouveau import code_from

        try:
            proposed = code_from(code.removeprefix("custom_").removeprefix(UNKNOWN_PREFIX))
        except ValueError:
            proposed = "cible"
        raise ValueError(
            f"code de cible {code!r} refusé : une minuscule, puis des minuscules sans accent, "
            "chiffres ou _ (il entre dans les noms de dossiers, de colonnes et d'étiquettes ; "
            f"ni « : », ni « / », ni espace), sans les préfixes {', '.join(RESERVED_PREFIXES)} "
            f"des classes hors cibles. Par exemple {proposed!r}."
        )
    other = _SUGGESTIONS.get(code.lower(), f"{code}_cible")
    if code.lower() in RESERVED_COUNTS:
        raise ValueError(
            f"code de cible {code!r} refusé : sa colonne n_{code} est déjà un comptage de la "
            f"chaîne (n_positive, n_windows, n_edge…). Choisir un autre code, par exemple "
            f"{other!r}."
        )
    for label in target_labels(code):
        clash = label.lower()
        if clash in taken:
            what = "une étiquette d'une autre cible"
        elif clash in OTHER_LABELS:
            what = "une étiquette hors cibles"
        elif clash in PSEUDO_LABELS:
            what = "une pseudo-étiquette de la chaîne"
        elif clash in FLAG_NAMES:
            what = "un drapeau du contrôle qualité"
        else:
            continue
        raise ValueError(
            f"code de cible {code!r} refusé : son étiquette {label!r} est déjà {what} "
            f"(étiquettes hors cibles : {', '.join(OTHER_LABELS)} ; drapeaux : "
            f"{', '.join(FLAG_NAMES)}). Choisir un autre code, par exemple {other!r}."
        )


# Combinaisons de logits d'une variante (`modeles_fondation`, clé `variante`) : le plus haut des
# logits, ou le premier moins le plus haut des suivants (pluie moins cours d'eau).
FOUNDATION_FORMULAS = ("max", "difference")


def _foundation_block(code: str, block: Any) -> dict[str, dict]:
    """Bloc `modeles_fondation` d'une cible, contrôlé : {encodeur : {classe, variante,
    voisines}}. `classe` (obligatoire) : la sortie du modèle qui dit la cible ; `variante`
    (facultative) : {max | difference : [≥ 2 classes]} ; `voisines` (facultatif) : sosies et
    classes proches, pour mémoire. Encodeur absent : le modèle n'a aucune classe de la cible.
    ValueError pour une forme inattendue : une faute de frappe ne doit pas faire lire un autre
    logit sans le dire."""
    out: dict[str, dict] = {}
    for encoder, spec in (block or {}).items():
        where = f"cible {code}, modeles_fondation.{encoder}"
        if not isinstance(spec, dict) or not str(spec.get("classe") or "").strip():
            raise ValueError(f"{where} : `classe` manquante (la sortie du modèle pour la cible)")
        entry: dict[str, Any] = {"classe": str(spec["classe"]).strip()}
        variant = spec.get("variante")
        if variant is not None:
            if not isinstance(variant, dict) or len(variant) != 1:
                raise ValueError(
                    f"{where}.variante : une seule clé, {' ou '.join(FOUNDATION_FORMULAS)}"
                )
            ((formula, classes),) = variant.items()
            if (
                formula not in FOUNDATION_FORMULAS
                or not isinstance(classes, list)
                or len(classes) < 2
            ):
                raise ValueError(
                    f"{where}.variante : {formula!r} sur {classes!r} (attendu : "
                    f"{' ou '.join(FOUNDATION_FORMULAS)} sur une liste d'au moins 2 classes)"
                )
            entry["variante"] = {"formule": formula, "classes": [str(c) for c in classes]}
        entry["voisines"] = [str(c) for c in spec.get("voisines") or []]
        out[str(encoder)] = entry
    return out


# Clés d'une cible dans `cibles.yaml` ; une autre est refusée (S44 de l'audit de portabilité :
# `peak_hours_local` écrit sous une cible était perdu sans un mot).
TARGET_KEYS = (
    "code", "espece", "nom_court", "tampons_s", "signal", "modeles_fondation", "ecologie",
    "synonymes", "cherchee_depuis",
)  # fmt: skip
# Bloc `ecologie` d'une cible : ses heures de pic, sa référence d'activité, sa phénologie, le
# rayon de ses trous (`signal_processing.gap_radius_s` : cris espacés), qui remplacent pour elle
# ceux de la configuration (`config_for`) ; le reste de la config vaut pour toutes les cibles.
ECOLOGY_KEYS = ("peak_hours_local", "activity", "phenology", "gap_radius_s")


def _ecology_block(code: str, block: Any) -> dict[str, Any]:
    """Bloc `ecologie` d'une cible, contrôlé : seules les clés `ECOLOGY_KEYS`, plages d'heures
    valides (`core.heures.check_ranges`), `activity` et `phenology` des dictionnaires,
    `gap_radius_s` un nombre de secondes > 0."""
    from kit.core.heures import check_ranges

    if block is None:
        return {}
    if not isinstance(block, dict):
        raise ValueError(f"cible {code}, ecologie : un dictionnaire attendu, pas {block!r}")
    unknown = sorted(set(map(str, block)) - set(ECOLOGY_KEYS))
    if unknown:
        raise ValueError(
            f"cible {code}, ecologie : clé(s) inconnue(s) {', '.join(unknown)} (clés possibles : "
            f"{', '.join(ECOLOGY_KEYS)})"
        )
    out = dict(block)
    if "peak_hours_local" in out:
        out["peak_hours_local"] = check_ranges(
            out["peak_hours_local"], f"cible {code}, ecologie.peak_hours_local"
        )
    for key in ("activity", "phenology"):
        if key in out and not isinstance(out[key], dict):
            raise ValueError(f"cible {code}, ecologie.{key} : un dictionnaire attendu")
    if "gap_radius_s" in out:
        radius = out["gap_radius_s"]
        if isinstance(radius, bool) or not isinstance(radius, (int, float)) or not radius > 0:
            raise ValueError(
                f"cible {code}, ecologie.gap_radius_s : {radius!r} (attendu : des secondes, > 0)"
            )
        out["gap_radius_s"] = float(radius)
    reference = (out.get("activity") or {}).get("reference") or {}
    check_ranges(reference.get("peak_hours"), f"cible {code}, ecologie.activity.reference")
    check_ranges(
        (out.get("phenology") or {}).get("priority_hours"),
        f"cible {code}, ecologie.phenology.priority_hours",
    )
    return out


def _synonyms(value: Any) -> list[str]:
    """Liste `synonymes` d'une cible (un nom seul accepté), sans vides."""
    items = [value] if isinstance(value, str) else list(value or [])
    return [str(x).strip() for x in items if str(x).strip()]


def _since(code: str, value: Any) -> str | None:
    """`cherchee_depuis` d'une cible, « AAAA-MM-JJ » (YAML en fait une date), None si absente."""
    if value is None:
        return None
    text = str(value).strip()
    try:
        if len(text) != 10:
            raise ValueError
        return date.fromisoformat(text).isoformat()
    except ValueError:
        raise ValueError(
            f"cible {code}, cherchee_depuis : {text!r} (attendu : une date AAAA-MM-JJ, le premier "
            "jour où les écoutes l'ont cherchée)"
        ) from None


def read_targets(path: Path | None = None, detecteur: str | Path | None = None) -> dict:
    """Les cibles du détecteur (`cibles.yaml` ; défaut : celui du détecteur `detecteur`, sinon du
    processus) : {"tampons_s" : par défaut, "cibles" : [{espece, code, nom_court, tampons_s,
    signal}, …]}, chaque cible complétée (nom : son code ; nom court : tiré du nom ; tampons :
    ceux par défaut ; signal : les seules clés qu'elle donne, le reste venant de la config,
    `signal_of` ; écologie : son bloc `ecologie`, `config_for` ; `cherchee_depuis` : date ou
    None, `searched_on`). Une clé inconnue d'une cible
    est refusée (ValueError, S44). Fichier manquant ou sans cible : FileNotFoundError ou
    ValueError, pour tout détecteur (jamais une cible d'emprunt). Un code en
    collision avec une étiquette hors cibles ou un drapeau est refusé (`check_target_code`).
    L'ancien format, une seule cible à la racine (`code`, `espece`…), est relu."""
    import yaml

    if path is None:
        path = TARGET_FILE if detecteur is None else detecteurs.targets_file(detecteur)
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    except OSError as error:
        raise FileNotFoundError(
            f"cibles du détecteur {detecteurs.detector_name(detecteur)} introuvables : "
            f"{path} (liste `cibles:` de {{espece, code}} ; `kit <nom> nouveau` en écrit une)"
        ) from error
    edges = {**_EDGES_DEFAULT, **(data.get("tampons_s") or {})}
    items = data.get("cibles")
    if items is None and data.get("code"):
        items = [data]
    if not items:
        raise ValueError(f"aucune cible dans {path} (liste `cibles:` de {{espece, code}})")
    targets = []
    taken: set[str] = set()
    for number, item in enumerate(items, start=1):
        code = str(item.get("code") or "").strip()
        if not code:  # S17 : avant, sautée sans un mot (le README la listait)
            raise ValueError(f"{path} : cible n° {number} sans code (`code:` vide ou absent)")
        same = [i for i, t in enumerate(targets, start=1) if t["code"].lower() == code.lower()]
        if same:  # S17 : avant, la seconde sautée ; ses cris devenaient des négatifs
            raise ValueError(
                f"{path} : cible n° {number}, code {code!r} déjà pris par la cible n° {same[0]} "
                "(casse ignorée) : un code par cible ; un taxon qui regroupe plusieurs espèces "
                "est une seule cible (ses autres noms : `synonymes`)"
            )
        unknown = sorted(set(map(str, item)) - set(TARGET_KEYS))
        if unknown:
            ecology = [k for k in unknown if k in (*ECOLOGY_KEYS, "activite")]
            hint = (
                f" ; {', '.join(ecology)} d'une cible : dans son bloc `ecologie` "
                f"({', '.join(ECOLOGY_KEYS)})"
                if ecology
                else ""
            )
            raise ValueError(
                f"{path} : cible {code}, clé(s) inconnue(s) {', '.join(unknown)} (clés d'une "
                f"cible : {', '.join(TARGET_KEYS)}){hint}"
            )
        check_target_code(code, taken)
        taken |= {label.lower() for label in target_labels(code)}
        name = str(item.get("espece") or code).strip()
        targets.append(
            {
                "code": code,
                "espece": name,
                "nom_court": str(item.get("nom_court") or _short(name)).strip(),
                "tampons_s": {**edges, **(item.get("tampons_s") or {})},
                "signal": dict(item.get("signal") or {}),
                "modeles_fondation": _foundation_block(code, item.get("modeles_fondation")),
                # S99 : autres noms de la cible dans les tables reçues (`externes`).
                "synonymes": _synonyms(item.get("synonymes")),
                "ecologie": _ecology_block(code, item.get("ecologie")),
                "cherchee_depuis": _since(code, item.get("cherchee_depuis")),
            }
        )
    if not targets:
        raise ValueError(
            f"aucune cible avec un code dans {path} (liste `cibles:` de {{espece, code}})"
        )

    return {"tampons_s": edges, "cibles": targets}


TARGETS_FILE = read_targets()
TARGETS = TARGETS_FILE["cibles"]
TARGET_CODES = tuple(t["code"] for t in TARGETS)  # (« blanci », …) : le chant de chaque cible
TARGET_NAMES = tuple(t["nom_court"] for t in TARGETS)  # (« A. blanci », …)
# Les cibles en un texte, pour les libellés : « A. blanci », « A. blanci, Kwata »…
TARGETS_TEXT = ", ".join(TARGET_NAMES)
CHORUS_LABELS = tuple(f"{c}_chorus" for c in TARGET_CODES)  # plusieurs individus
UNCERTAIN_LABELS = tuple(f"{c}_uncertain" for c in TARGET_CODES)  # douteux : écartés
POSITIVE_LABELS = tuple(x for c in TARGET_CODES for x in (c, f"{c}_solo", f"{c}_chorus"))
# Intervalles qui disent où une cible a été entendue (les faux amis et autres taxons non).
TARGET_INTERVAL_LABELS = tuple(
    x for c in TARGET_CODES for x in (c, f"{c}_chorus", f"{c}_uncertain")
)
# Zones tampons de l'apprentissage : par défaut, et celles de chaque cible (début, fin), en s.
DEFAULT_EDGES_S = (
    float(TARGETS_FILE["tampons_s"]["debut"]),
    float(TARGETS_FILE["tampons_s"]["fin"]),
)
TARGET_EDGES_S = {
    t["code"]: (float(t["tampons_s"]["debut"]), float(t["tampons_s"]["fin"])) for t in TARGETS
}
# Réglages du signal propres à chaque cible (`cibles.yaml`, bloc `signal`) : les seules clés
# données ; les autres viennent de la section `signal` de la config (`signal_of`).
TARGET_SIGNALS = {t["code"]: dict(t["signal"]) for t in TARGETS}
# Classes des modèles de fondation qui disent chaque cible (`cibles.yaml`, bloc
# `modeles_fondation` ; `foundation_classes`).
TARGET_FOUNDATION = {t["code"]: t["modeles_fondation"] for t in TARGETS}
# Écologie propre à chaque cible (`cibles.yaml`, bloc `ecologie` : heures de pic, activité,
# phénologie), qui remplace pour elle celle de la configuration (`config_for`).
TARGET_ECOLOGY = {t["code"]: t["ecologie"] for t in TARGETS}
# Premier jour où chaque cible a été cherchée (`cibles.yaml`, `cherchee_depuis`), pour les seules
# cibles qui le disent : ajoutées à un détecteur déjà écouté (`searched_on`).
TARGET_SINCE = {t["code"]: t["cherchee_depuis"] for t in TARGETS if t["cherchee_depuis"]}
_TARGET_OF = {x: c for c in TARGET_CODES for x in (c, f"{c}_solo", f"{c}_chorus", f"{c}_uncertain")}


def target_of(label) -> str | None:
    """Code de la cible qu'une étiquette dit (« blanci_chorus » → « blanci »), None pour une
    étiquette hors cibles (faux ami, autre taxon, fond…)."""
    return _TARGET_OF.get(str(label)) if label is not None else None


def searched_on(created_at: Any) -> list[str] | None:
    """Cibles cherchées par une écoute du jour `created_at` (date ISO) qui ne le dit pas : celles
    dont `cherchee_depuis` n'est pas postérieur. None : toutes, ou aucune (dates qui se
    contredisent) (reste de S37 de l'audit de portabilité : une cible ajoutée à un détecteur déjà
    écouté prenait toutes les écoutes d'avant pour ses négatifs)."""
    day = str(created_at)[:10]
    found = [c for c in TARGET_CODES if day >= TARGET_SINCE.get(c, "")]
    return found if 0 < len(found) < len(TARGET_CODES) else None


def resolve_target(target: str | None = None) -> str:
    """La cible visée : `target`, ou la seule cible du détecteur s'il n'en a qu'une. ValueError
    si `target` n'est pas une cible, ou si le détecteur en a plusieurs et qu'aucune n'est dite
    (jamais de cible choisie à la place de l'utilisateur)."""
    if target is None:
        if len(TARGET_CODES) == 1:
            return TARGET_CODES[0]
        raise ValueError(
            f"plusieurs cibles ({', '.join(TARGET_CODES)}) : préciser laquelle (--cible)"
        )
    if target not in TARGET_CODES:
        raise ValueError(f"cible inconnue : {target} (cibles : {', '.join(TARGET_CODES)})")
    return target


def target_part(target: str | None, sep: str = ":") -> str:
    """Suffixe d'identifiant d'une cible (« :kwata ») : vide s'il n'y a qu'une cible, pour que
    les identifiants d'avant les cibles au pluriel restent valables."""
    return "" if len(TARGET_CODES) == 1 else f"{sep}{resolve_target(target)}"


def signal_of(cfg: dict, target: str | None = None) -> dict:
    """Réglages du signal d'une cible (bande, durée des notes, intervalles entre notes, seuil des
    débuts de notes) : la section `signal` de la config (`config/default.yaml`, surchargée par
    le `detecteur.yaml` du détecteur), remplacée clé par clé par le bloc `signal` de la cible
    dans son `cibles.yaml`. `target` facultatif s'il n'y a qu'une cible (`resolve_target`)."""
    code = resolve_target(target)
    return {**(cfg.get("signal") or {}), **TARGET_SIGNALS.get(code, {})}


def foundation_classes(encoder: str, target: str | None = None) -> dict | None:
    """Classes du modèle de fondation `encoder` qui disent la cible (`cibles.yaml`, bloc
    `modeles_fondation`) : {classe, variante, voisines}, ou None si le modèle n'en a aucune.
    `encoder` : nom de `encoders.models` (« perch_v2 ») ou identifiant de stock, dont seul le
    nom compte (« perch_v2-…@o70 » → « perch_v2 »). `target` facultatif s'il n'y a qu'une
    cible (`resolve_target`)."""
    name = str(encoder).split("@")[0].split("+")[0].split("-")[0]
    return TARGET_FOUNDATION.get(resolve_target(target), {}).get(name)


def config_for(cfg: dict, target: str | None = None) -> dict:
    """La configuration vue par une cible (S44 de l'audit de portabilité) : `cfg`, où le bloc
    `ecologie` de la cible dans `cibles.yaml` remplace les heures de pic (`peak_hours_local`),
    complète clé par clé la section `activity` (sa référence publiée, `min_dated`…), remplace
    `selection.phenology` et `signal_processing.gap_radius_s`. Sans bloc (Blanci, et toute cible
    qui n'en donne pas) : `cfg` tel quel, le même objet. `target` facultatif s'il n'y a qu'une
    cible (`resolve_target`)."""
    ecology = TARGET_ECOLOGY.get(resolve_target(target)) or {}
    if not ecology:
        return cfg
    out = dict(cfg)
    if "peak_hours_local" in ecology:
        out["peak_hours_local"] = ecology["peak_hours_local"]
    if "activity" in ecology:
        out["activity"] = {**(cfg.get("activity") or {}), **ecology["activity"]}
    if "phenology" in ecology:
        out["selection"] = {**(cfg.get("selection") or {}), "phenology": ecology["phenology"]}
    if "gap_radius_s" in ecology:
        radius = {"gap_radius_s": ecology["gap_radius_s"]}
        out["signal_processing"] = {**(cfg.get("signal_processing") or {}), **radius}
    return out


def signals_of(cfg: dict) -> dict[str, dict]:
    """{code : réglages du signal} de toutes les cibles, dans l'ordre de `cibles.yaml`."""
    return {code: signal_of(cfg, code) for code in TARGET_CODES}


def edges_of(label) -> tuple[float, float]:
    """Zones tampons (début, fin) de l'apprentissage pour un intervalle de cette étiquette :
    celles de sa cible, celles par défaut hors cibles."""
    return TARGET_EDGES_S.get(target_of(label), DEFAULT_EDGES_S)


LABELS = POSITIVE_LABELS + UNCERTAIN_LABELS + OTHER_LABELS
QUALITIES = ("A", "B", "C")
# Origine d'un label = méthode de sélection qui a proposé la fenêtre (DECISIONS n° 99) : les
# tours d'annotation se comparent par source (lesquels trouvent des positifs, lesquels des
# négatifs durs). « bulk » : label propagé sans écoute à tout un groupe homogène (étiquetage en
# bloc, `selection.label_cluster`) ; les fenêtres écoutées de ce groupe restent « cluster ».
# « gap » : faux négatif suspect, fenêtre négative encadrée de positives (n° 102).
# « flag » : enregistrement écarté par un drapeau (horloge douteuse…), écouté pour juger
# ce qu'il vaut (n° 154) ; jamais mêlé à l'audit aléatoire, qui mesure le rappel.
# « external » : réponse d'un outil externe (Raven, Audacity, YAPAT…) sur des extraits exportés
# (import retiré, encore lu dans la base).
# « plan » : lot 1 et jeu de test tirés par plan, sans détecteur (`annotation.plan`, n° 196).
SOURCES = (
    "positive_mining",
    "active",
    "random",
    "audit",
    "mining",
    "phenology",
    "suspect",
    "coverage",
    "cluster",
    "bulk",
    "gap",
    "external",
    "flag",
    "plan",
)


def normalize(text: str) -> str:
    """Minuscules, sans accents ni espaces multiples."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text.lower()).strip()


@dataclass(frozen=True)
class SpeciesRule:
    pattern: str  # sur texte normalisé
    family: str  # label
    name: str
    genus: str | None = None
    generic: bool = False  # « Genre sp. », écarté si une espèce du même genre est citée


# Faux amis relevés lors de l'annotation (H14). Noms d'oiseaux vernaculaires [À VÉRIFIER].
SPECIES_RULES = (
    SpeciesRule(r"fourmilier tachete", "bird", "Fourmilier tacheté"),
    SpeciesRule(r"moucherolle manakin", "bird", "Moucherolle manakin"),
    SpeciesRule(r"tangara mordore", "bird", "Tangara mordoré"),
    SpeciesRule(r"pigeon plombe", "bird", "Pigeon plombé"),
    SpeciesRule(r"eveque de rothschild", "bird", "Évêque de Rothschild"),
    SpeciesRule(r"scleru?r?e a bec court", "bird", "Sclérure à bec court"),
    SpeciesRule(r"scleru?r?e obscure", "bird", "Sclérure obscure"),
    SpeciesRule(r"myrmidon", "bird", "Myrmidon"),
    SpeciesRule(r"psittacide", "bird", "Psittacidae"),
    SpeciesRule(r"pic a cou rouge", "bird", "Pic à cou rouge"),
    SpeciesRule(r"\bmartinet\b", "bird", "Martinet"),
    SpeciesRule(
        r"\bpiau\b", "bird", "Piauhau hurleur"
    ),  # « piau » : Lipaugus vociferans ? [À VÉRIFIER]
    SpeciesRule(r"(?:adenomera |a\. ?)?andreae", "amphibian", "Adenomera andreae"),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?cappellei",
        "amphibian",
        "Hyalinobatrachium cappellei",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?mondolfii",
        "amphibian",
        "Hyalinobatrachium mondolfii",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"(?:hyalinobatrachium |h\. ?)?iaspidiense",
        "amphibian",
        "Hyalinobatrachium iaspidiense",
        "Hyalinobatrachium",
    ),
    SpeciesRule(
        r"hyalinobatrachium", "amphibian", "Hyalinobatrachium sp.", "Hyalinobatrachium", True
    ),
    # « A. hahneli » : Ameerega hahneli (Dendrobatidae) ; la feuille de route
    # écrit Allobates. [À VÉRIFIER]
    SpeciesRule(r"(?:ameerega |a\. ?)?hahneli", "amphibian", "Ameerega hahneli"),
    SpeciesRule(r"(?:allobates |a\.? ?)?femoralis", "amphibian", "Allobates femoralis"),
    SpeciesRule(r"(?:amazophrynella )?\bteko\b", "amphibian", "Amazophrynella teko"),
    SpeciesRule(r"otophryne", "amphibian", "Otophryne sp."),
)

CONDITION_TAGS = {
    "second_plan": re.compile(r"second plan|arriere[- ]plan"),
    "distant": re.compile(r"lointaine?s?\b"),
    "rain": re.compile(r"\bpluie\b"),
    "noise": re.compile(r"bruits? parasites?|bruite"),
    "uncertain_mention": re.compile(r"\?"),
    # Enregistrement inutilisable dit à l'écoute (« poubelle », « micro dans sac », « muffled
    # sur les deux pistes », « en train d'être posé par l'équipe »…) : drapeau `discard`, qui
    # écarte du corpus pour tout détecteur (`qc.CONDITION_FLAGS`, `qc.excluding_flags`), relu
    # à chaque fois dans le commentaire.
    "discard": re.compile(
        r"poubelle|\bdans (?:le |un |la |une )?(?:sac|voiture)\b|"
        r"(?:muffled|etouffee?s?|cassee?s?) (?:sur )?(?:les )?(?:deux|2) (?:pistes|micros)|"
        r"(?:deux|2) (?:pistes|micros) (?:muffled|etouffee?s?|cassee?s?)|"
        r"\ba (?:supprimer|ecarter|degager)\b|en train d.etre pose|en cours de manipulation"
    ),
}


def find_species(norm: str) -> list[SpeciesRule]:
    """Espèces citées, dans l'ordre d'apparition dans le texte."""
    found: list[tuple[int, SpeciesRule]] = []
    taken: list[tuple[int, int]] = []
    for rule in SPECIES_RULES:
        for m in re.finditer(rule.pattern, norm):
            if any(m.start() < end and start < m.end() for start, end in taken):
                continue
            taken.append((m.start(), m.end()))
            found.append((m.start(), rule))
    found.sort(key=lambda item: item[0])
    rules = [rule for _, rule in found]
    specific_genera = {r.genus for r in rules if r.genus and not r.generic}
    rules = [r for r in rules if not (r.generic and r.genus in specific_genera)]
    return list(dict.fromkeys(rules))


def comment_fields(comment: str | None) -> dict[str, Any]:
    """Champs tirés d'un commentaire libre, sans rien décider du label : conditions (pluie,
    lointain, second plan, bruit…) et espèces citées. Sert au poste d'annotation, où le label
    est choisi par l'annotateur et le commentaire écrit à côté."""
    if not comment or not str(comment).strip():
        return {}
    norm = normalize(comment)
    fields: dict[str, Any] = {
        "tags": [tag for tag, pattern in CONDITION_TAGS.items() if pattern.search(norm)]
    }
    species = [rule.name for rule in find_species(norm)]
    if species:
        fields["co_occurring"] = species
    return fields
