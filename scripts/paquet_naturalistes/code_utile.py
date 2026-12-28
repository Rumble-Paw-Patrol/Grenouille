"""Le code embarqué : les modules que l'application peut importer, sans commentaires ni docstrings.

Les commentaires du dépôt citent des sites, des enregistreurs et des personnes : ils n'ont rien à
faire sur une clé USB. Les enlever ne change pas un calcul (`alleger` le vérifie), et les numéros de
ligne restent ceux du dépôt, pour qu'un message d'erreur envoyé par un naturaliste s'y retrouve."""

from __future__ import annotations

import ast
import io
import sys
import tokenize
from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DEPART = "kit.naturaliste"

# Modules jamais chargés par l'application, que d'autres commandes du kit importent à la demande.
# Raison de chacun ; `essayer.py` montre que l'application s'en passe.
MODULES_ECARTES = {
    "kit.annotation.bandeau": "en-tête du poste d'annotation : sonagramme et chant du cas d'étude",
    "kit.annotation.paquet": "envoi de files d'écoute à un annotateur (poste d'annotation)",
    "kit.annotation.projets": "projets du poste d'annotation",
    "kit.annotation.viewer": "lecteur du poste d'annotation",
    "kit.application.__main__": "application de travail",
    "kit.application.pages": "application de travail",
    "kit.application.refaire": "application de travail",
    "kit.embedding.encoders.avex_encoder": "encodeurs de recherche",
    "kit.embedding.encoders.bacpipe_encoder": "encodeurs de recherche",
    "kit.embedding.encoders.birdnet3": "télécharge ses poids : le paquet a son graphe ONNX",
    "kit.embedding.encoders.export": "export depuis torch",
    "kit.embedding.encoders.openvino_session": "OpenVINO n'est pas embarqué",
    "kit.embedding.encoders.pruned": "prépare un graphe ONNX : déjà fait dans le paquet",
    "kit.evaluation.anuraset": "banc d'essai sur un corpus public",
    "kit.evaluation.full_benchmark": "banc d'essai",
    "kit.exploration.inventaire": "rapport d'inventaire du cas d'étude",
    "kit.naturaliste.capture": "copies d'écran pour la documentation (playwright)",
    "kit.tableau.graphiques": "tableau de bord",
    "kit.tableau.page": "tableau de bord",
}
# Ce que le code copie dans chaque projet neuf (`kit/nouveau.py`). Les fichiers du dépôt parlent de
# commandes et de lanceurs que le paquet n'a pas : les siens sont dans `modele/projet/`.
MODELE_DE_PROJET = {
    "kit/modele/README.md": "README.md",
    "kit/modele/detecteur.yaml": "detecteur.yaml",
    "kit/modele/audio/LISEZMOI.md": "LISEZMOI.md",
    "kit/modele/annotations_recues/LISEZMOI.md": "LISEZMOI.md",
}


def modules(racine: Path = RACINE) -> dict[str, Path]:
    trouves = {}
    for chemin in sorted((racine / "kit").rglob("*.py")):
        nom = ".".join(chemin.relative_to(racine).with_suffix("").parts)
        trouves[nom.removesuffix(".__init__")] = chemin
    return trouves


def imports(chemin: Path, nom: str) -> set[str]:
    """Tout ce que le module importe, même au milieu d'une fonction ; pas ce qui ne sert qu'aux
    annotations de type."""
    paquet = nom if chemin.name == "__init__.py" else nom.rpartition(".")[0]
    vus: set[str] = set()

    def lire(noeud: ast.AST) -> None:
        for enfant in ast.iter_child_nodes(noeud):
            if isinstance(enfant, ast.If) and "TYPE_CHECKING" in ast.unparse(enfant.test):
                continue
            if isinstance(enfant, ast.Import):
                vus.update(a.name for a in enfant.names)
            elif isinstance(enfant, ast.ImportFrom):
                base = enfant.module or ""
                if enfant.level:
                    haut = paquet.split(".")[: len(paquet.split(".")) - enfant.level + 1]
                    base = ".".join([*haut, *([base] if base else [])])
                vus.add(base)
                vus.update(f"{base}.{a.name}" for a in enfant.names)
            else:
                lire(enfant)

    lire(ast.parse(chemin.read_text(encoding="utf-8")))
    return vus


def choisir(racine: Path = RACINE) -> tuple[dict[str, Path], dict[str, list[str]]]:
    """Les modules à embarquer, et les bibliothèques qu'ils importent : {nom : modules}."""
    tous = modules(racine)
    if inconnus := set(MODULES_ECARTES) - set(tous):
        raise ValueError(f"MODULES_ECARTES nomme des modules disparus : {sorted(inconnus)}")
    pile = [n for n in tous if n == DEPART or n.startswith(f"{DEPART}.")]
    gardes: dict[str, Path] = {}
    dehors: dict[str, set[str]] = {}
    while pile:
        nom = pile.pop()
        if nom in gardes or nom in MODULES_ECARTES or nom not in tous:
            continue
        gardes[nom] = tous[nom]
        morceaux = nom.split(".")
        pile += [".".join(morceaux[:i]) for i in range(1, len(morceaux))]
        for importe in imports(tous[nom], nom):
            tete = importe.split(".")[0]
            if tete == "kit":
                pile.append(importe)
            elif tete and tete not in sys.stdlib_module_names:
                dehors.setdefault(tete, set()).add(nom)
    return dict(sorted(gardes.items())), {k: sorted(v) for k, v in sorted(dehors.items())}


# Où le code embarqué importe pourtant un module écarté, au milieu d'une fonction que l'application
# n'appelle pas : (module écarté, qui l'importe). Un nouveau couple se regarde avant de s'ajouter.
IMPORTS_JAMAIS_FAITS = {
    ("kit.annotation.bandeau", "kit.cli"),
    ("kit.annotation.paquet", "kit.cli"),
    ("kit.annotation.projets", "kit.cli"),
    ("kit.application.pages", "kit.application.etapes"),  # `page`, de l'application de travail
    # Encodeurs nommés par `backend` : ceux du paquet sont tous « onnx ».
    ("kit.embedding.encoders.avex_encoder", "kit.embedding.encoders"),
    ("kit.embedding.encoders.bacpipe_encoder", "kit.embedding.encoders"),
    ("kit.embedding.encoders.birdnet3", "kit.embedding.encoders"),
    ("kit.embedding.encoders.bacpipe_encoder", "kit.service"),  # `token_encoders`
    ("kit.evaluation.anuraset", "kit.cli"),
    ("kit.evaluation.full_benchmark", "kit.cli"),
    ("kit.evaluation.full_benchmark", "kit.tableau.donnees"),  # `compare_encoders`
    ("kit.exploration.inventaire", "kit.pipeline"),  # `write_inventory_report`
}


def imports_ecartes(gardes: dict[str, Path]) -> set[tuple[str, str]]:
    """Les couples (module écarté, module embarqué qui l'importe)."""
    return {(m, n) for n, p in gardes.items() for m in imports(p, n) & set(MODULES_ECARTES)}


def modele_de_projet() -> dict[str, str]:
    """{chemin sous `code/` : texte} des fichiers d'un projet neuf."""
    ici = Path(__file__).with_name("modele") / "projet"
    return {c: (ici / f).read_text(encoding="utf-8") for c, f in MODELE_DE_PROJET.items()}


# --- Alléger --------------------------------------------------------------------------------------


AVEC_DOCSTRING = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def _docstrings(arbre: ast.AST) -> list[tuple[ast.Expr, bool]]:
    """Les docstrings, et si leur bloc n'a rien d'autre (il lui faut alors un `pass`)."""
    trouvees = []
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, AVEC_DOCSTRING):
            continue
        premier = noeud.body[0] if noeud.body else None
        if (
            isinstance(premier, ast.Expr)
            and isinstance(premier.value, ast.Constant)
            and isinstance(premier.value.value, str)
        ):
            trouvees.append((premier, len(noeud.body) == 1 and not isinstance(noeud, ast.Module)))
    return trouvees


def _sans_docstrings(arbre: ast.Module) -> str:
    a_vider = {id(e) for e, _ in _docstrings(arbre)}
    for noeud in ast.walk(arbre):
        corps = getattr(noeud, "body", None)
        if isinstance(corps, list):
            noeud.body = [e for e in corps if id(e) not in a_vider and not isinstance(e, ast.Pass)]
    return ast.dump(arbre)


def alleger(texte: str) -> str:
    """Le même programme sans commentaires ni docstrings, ligne pour ligne. La docstring d'un
    module qui la lit (`__doc__`) est gardée. ValueError si le programme n'est plus le même."""
    arbre = ast.parse(texte)
    lignes = texte.splitlines(keepends=True)
    garde_module = "__doc__" in texte
    couper: list[tuple[int, int, int, int, str]] = []  # lignes depuis 0, colonnes en caractères
    for expr, seule in _docstrings(arbre):
        if garde_module and expr is arbre.body[0]:
            continue
        debut, fin = expr.lineno - 1, expr.end_lineno - 1
        col = len(lignes[debut].encode()[: expr.col_offset].decode())
        col_fin = len(lignes[fin].encode()[: expr.end_col_offset].decode())
        couper.append((debut, col, fin, col_fin, "pass" if seule else ""))
    for jeton in tokenize.generate_tokens(io.StringIO(texte).readline):
        if jeton.type == tokenize.COMMENT:
            (debut, col), (fin, col_fin) = jeton.start, jeton.end
            couper.append((debut - 1, col, fin - 1, col_fin, ""))
    for debut, col, fin, col_fin, a_la_place in sorted(couper, reverse=True):
        avant, apres = lignes[debut][:col], lignes[fin][col_fin:]
        lignes[debut : fin + 1] = [avant + a_la_place + apres] + ["\n"] * (fin - debut)
        if fin > debut and not lignes[debut].endswith("\n"):
            lignes[debut] += "\n"
    propre = "".join(ligne.rstrip() + "\n" if ligne.strip() else "\n" for ligne in lignes)
    # Une ligne vide dans une chaîne de plusieurs lignes est à la personne : ne rien y raboter.
    if _egal(texte, propre):
        return propre
    entier = "".join(lignes)
    if not _egal(texte, entier):
        raise ValueError("le code allégé n'est plus le même programme")
    return entier


def _egal(a: str, b: str) -> bool:
    try:
        return _sans_docstrings(ast.parse(a)) == _sans_docstrings(ast.parse(b))
    except SyntaxError:
        return False


# --- Retouches ------------------------------------------------------------------------------------

# (module, ligne du dépôt, ligne du paquet, variable). Les deux premières : des chemins que le kit
# met dans son propre dossier. Dans le paquet, ce dossier est jeté à chaque mise à jour, et peut
# être en lecture seule : le lanceur les donne par l'environnement. Le jour où le dépôt lit ces
# variables lui-même, elles y sont nommées, et la retouche se saute.
PROJETS_ENV, MACHINE_ENV = "KIT_PROJETS", "KIT_MACHINE"
LANCEURS = 'LAUNCHERS = tuple(f"{step}.{ext}" for step in STEPS for ext in ("cmd", "command"))'
RETOUCHES = (
    (
        "kit.core.detecteurs",
        'DETECTORS_DIR = PROJECT_ROOT / "detecteurs"',
        f'DETECTORS_DIR = Path(os.environ.get("{PROJETS_ENV}") or PROJECT_ROOT / "detecteurs")',
        PROJETS_ENV,
    ),
    (
        "kit.core.config",
        'MACHINE_CONFIG = PROJECT_ROOT / "config" / "machine.yaml"',
        f'MACHINE_CONFIG = Path(os.environ.get("{MACHINE_ENV}") or '
        'PROJECT_ROOT / "config" / "machine.yaml")',
        MACHINE_ENV,
    ),
    # Les lanceurs « 1_inventaire_qc.cmd »… demandent uv et le dépôt.
    ("kit.nouveau", LANCEURS, "LAUNCHERS = ()", None),
    # Les noms d'une personne ; vide, chacun n'a que le sien.
    ("kit.annotation.workbench", 'MY_NAMES = ("Léonard", "L")', "MY_NAMES = ()", None),
    # Deux commentaires dans le SQL : SQLite les garde dans la base de chaque projet neuf.
    (
        "kit.core.db",
        "        other_label  TEXT NOT NULL,          "
        "-- label des fenêtres sans A. blanci (« rien »…)",
        "        other_label  TEXT NOT NULL,",
        None,
    ),
    (
        "kit.core.db",
        "        label       TEXT NOT NULL            -- blanci, blanci_chorus, blanci_uncertain,",
        "        label       TEXT NOT NULL",
        None,
    ),
)
# En-tête du `cibles.yaml` d'un projet neuf. Celui du dépôt renvoie à des détecteurs du projet et à
# des commandes que le paquet n'a pas.
FONCTION_CIBLES = "_targets_yaml"
RETOUR_CIBLES = r"""    return (
        f"# Sons cherchés par le projet {name}, créé le {today}. Écrit par l'application.\n"
        "# code : le nom du son dans les écoutes ; le changer les rendrait illisibles.\n"
        f"{body}"
    )
"""


def _retoucher_les_cibles(texte: str) -> str:
    """`kit.nouveau` avec l'en-tête du paquet, sans décaler les lignes. ValueError si la fonction
    n'a plus la forme attendue."""
    rendus = [
        n.body[-1] for n in ast.parse(texte).body
        if isinstance(n, ast.FunctionDef) and n.name == FONCTION_CIBLES
    ]  # fmt: skip
    lus = {n.id for r in rendus for n in ast.walk(r) if isinstance(n, ast.Name)}
    if (
        len(rendus) != 1
        or not isinstance(rendus[0], ast.Return)
        or not {"name", "today", "body"} <= lus
    ):
        raise ValueError(f"kit.nouveau : {FONCTION_CIBLES} a changé, revoir RETOUR_CIBLES")
    debut, fin = rendus[0].lineno - 1, rendus[0].end_lineno
    lignes = texte.splitlines(keepends=True)
    vides = "\n" * (fin - debut - RETOUR_CIBLES.count("\n"))
    return "".join(lignes[:debut]) + RETOUR_CIBLES + vides + "".join(lignes[fin:])


def retoucher(nom: str, texte: str) -> str:
    """`texte` du module `nom`, prêt pour le paquet. ValueError si la ligne attendue n'y est plus :
    sans elle, les projets des naturalistes iraient dans le dossier de l'application."""
    for module, avant, apres, variable in RETOUCHES:
        if module != nom or (variable and variable in texte):
            continue
        if texte.count(f"\n{avant}\n") != 1:
            raise ValueError(f"{nom} : ligne introuvable, à revoir dans RETOUCHES : {avant}")
        texte = texte.replace(f"\n{avant}\n", f"\n{apres}\n")
    return _retoucher_les_cibles(texte) if nom == "kit.nouveau" else texte


def reglages(texte: str, encodeurs: dict[str, dict]) -> str:
    """`config/default.yaml` sans ses commentaires, avec les seuls encodeurs du paquet."""
    import yaml

    cfg = yaml.safe_load(texte)
    cfg["encoders"]["models"] = encodeurs
    cfg["pipeline"]["encoders"] = list(encodeurs)
    entete = "# Réglages par défaut de l'application. Remplacé à chaque version.\n"
    return entete + yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False)
