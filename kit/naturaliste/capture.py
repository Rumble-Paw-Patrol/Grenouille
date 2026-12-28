"""Captures d'écran de l'application, pour juger les écrans sur l'image et non sur le code :

    uv run --offline --no-sync --with playwright python -m kit.naturaliste.capture \
        --port 8765 --sortie <dossier> carte modeles "carte > clic:Exemple grenouille"

Playwright n'est pas une dépendance du dépôt : `--offline` le prend dans le cache de uv, et il
pilote l'Edge de Windows. Un écran s'écrit `page?param=valeur`, puis des gestes séparés par ` > ` :
`clic:<texte>`, `survol:<texte>`, `touche:<nom>`, `attendre:<secondes>`, `bas` (page entière), et
`nom:<fichier>` pour nommer l'image. Chaque écran est pris à chaque taille. L'application doit
tourner ; les pages en cours de calcul sont attendues.

Contrôlés au passage, et dits à la fin : toute requête qui sort de la machine (code de sortie 1),
les erreurs de la console, le débordement horizontal.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urlsplit

TAILLES = ("1366x768", "1920x1080")
LOCALES = ("localhost", "127.0.0.1", "::1", "")
CALME = """() => {
  const app = document.querySelector('[data-testid="stApp"]');
  return app && app.getAttribute('data-test-script-state') === 'notRunning'
    && document.querySelector('[data-testid="stMainBlockContainer"]');
}"""


def _attendre(page, delai_s: float) -> None:
    page.wait_for_function(CALME, timeout=delai_s * 1000)
    page.wait_for_timeout(700)  # les dessins de Plotly et les transitions


def _geste(page, geste: str, delai_s: float) -> None:
    verbe, _, valeur = geste.partition(":")
    if verbe in ("clic", "survol"):
        # Un menu fermé est déjà dans la page, inerte : on ne prend que ce qui répond.
        libres = [
            e
            for e in page.get_by_text(valeur, exact=True).all()
            if e.is_visible() and not e.evaluate("e => !!e.closest('[inert]')")
        ]
        if not libres:
            raise SystemExit(f"Erreur : « {valeur} » n'est pas à l'écran")
        libres[-1].click() if verbe == "clic" else libres[-1].hover()
    elif verbe == "touche":
        page.keyboard.press(valeur)
    elif verbe == "attendre":
        page.wait_for_timeout(1000 * float(valeur))
        return
    else:
        raise SystemExit(f"Erreur : geste inconnu « {geste} »")
    page.wait_for_timeout(300)
    _attendre(page, delai_s)


def capturer(
    port: int, sortie: Path, ecrans: list[str], tailles: tuple[str, ...] = TAILLES,
    delai_s: float = 60,
) -> tuple[list[Path], list[str], list[str]]:  # fmt: skip
    """Prend les images et rend (images, requêtes sorties de la machine, remarques)."""
    from playwright.sync_api import sync_playwright

    sortie.mkdir(parents=True, exist_ok=True)
    images, dehors, remarques = [], [], []
    with sync_playwright() as p:
        navigateur = p.chromium.launch(channel="msedge")
        for taille in tailles:
            largeur, hauteur = map(int, taille.split("x"))
            for ecran in ecrans:
                adresse, *gestes = [m.strip() for m in ecran.split(" > ")]
                page = navigateur.new_page(
                    viewport={"width": largeur, "height": hauteur}, locale="fr-FR"
                )
                page.on("request", lambda r: urlsplit(r.url).scheme in ("http", "https", "ws",
                        "wss") and urlsplit(r.url).hostname not in LOCALES
                        and dehors.append(r.url))  # fmt: skip
                page.on("console", lambda m, e=ecran: m.type == "error" and "404" not in m.text
                        and remarques.append(f"{e} : console, {m.text[:200]}"))  # fmt: skip
                # L'écran par défaut n'a pas d'autre adresse que la racine.
                page.goto(f"http://localhost:{port}/{re.sub('^carte', '', adresse)}")
                _attendre(page, delai_s)
                nom, entiere = re.sub(r"[^\w-]+", "_", ecran).strip("_"), False
                for geste in gestes:
                    if geste == "bas":
                        entiere = True
                    elif geste.startswith("nom:"):
                        nom = geste[4:]
                    else:
                        _geste(page, geste, delai_s)
                if page.evaluate(
                    "document.documentElement.scrollWidth > document.documentElement.clientWidth"
                ):
                    remarques.append(f"{ecran} à {taille} : la page déborde en largeur")
                if page.locator('[data-testid="stException"]').count():
                    remarques.append(f"{ecran} : une trace Python est à l'écran")
                if entiere:  # Streamlit défile dans un cadre : on agrandit la fenêtre
                    haut = page.evaluate(
                        "document.querySelector('[data-testid=\"stMainBlockContainer\"]')"
                        ".scrollHeight"
                    )
                    page.set_viewport_size({"width": largeur, "height": max(hauteur, haut + 20)})
                    page.wait_for_timeout(500)
                image = sortie / f"{nom}_{taille}.png"
                page.screenshot(path=str(image))
                images.append(image)
                page.close()
        navigateur.close()
    return images, sorted(set(dehors)), remarques


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("ecrans", nargs="+")
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--sortie", type=Path, required=True)
    parser.add_argument("--taille", action="append", help="1366x768 et 1920x1080 par défaut")
    args = parser.parse_args()
    tailles = tuple(args.taille or TAILLES)
    images, dehors, remarques = capturer(args.port, args.sortie, args.ecrans, tailles)
    print(*images, *dict.fromkeys(remarques), sep="\n")
    print(f"Requêtes sorties de la machine : {', '.join(dehors) or 'aucune'}")
    raise SystemExit(1 if dehors else 0)


if __name__ == "__main__":
    main()
