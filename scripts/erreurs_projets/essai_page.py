"""Essai de la page de réécoute dans Edge, sans fenêtre : ce qu'un auditeur ferait, et rien de plus.

    uv run --offline --no-sync --with playwright python scripts/erreurs_projets/essai_page.py \
        --page <.../page/index.html> --images <dossier>

Contrôle : aucune requête ne sort de la machine, chaque son et chaque image se chargent, l'étiquette
n'est ni à l'écran ni dans le code de la page avant la réponse, elle est celle de liste.csv après,
la première réponse est gardée quand on change d'avis, les réponses survivent à un rechargement et
se téléchargent, rien ne déborde en petit écran. Playwright n'est pas une dépendance du dépôt (voir
kit/naturaliste/capture.py). Les réponses de l'essai restent dans un profil jetable : elles ne se
mêlent pas à celles d'un auditeur.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import page_reecoute as PG


def essayer(adresse: Path, images: Path) -> list[str]:
    """Liste des défauts trouvés (vide : tout va bien)."""
    from playwright.sync_api import sync_playwright

    defauts: list[str] = []

    def exiger(vrai: bool, quoi: str) -> None:
        if not vrai:
            defauts.append(quoi)

    with open(adresse.with_name("liste.csv"), encoding="utf-8-sig", newline="") as f:
        liste = {int(x["numero"]): x for x in csv.DictReader(f)}
    images.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        navigateur = p.chromium.launch(channel="msedge")
        contexte = navigateur.new_context(viewport={"width": 1366, "height": 900},
                                          accept_downloads=True)  # fmt: skip
        page = contexte.new_page()
        page.on("request", lambda r: exiger(r.url.startswith(("file:", "blob:", "data:")),
                                            f"requête vers {r.url}"))  # fmt: skip
        page.on("pageerror", lambda e: defauts.append(f"erreur de script : {e}"))
        page.goto(adresse.resolve().as_uri())
        d = json.loads(page.text_content("#donnees"))
        extraits = d["extraits"]
        vraies = [PG.etiquette(d["projet"], int(liste[x["numero"]]["y"])) for x in extraits]
        reponses = [*{PG.etiquette(d["projet"], y) for y in (0, 1)}, *PG.GROUPES.values()]
        reponses += [x["recording_id"] for x in liste.values()]
        source = adresse.read_text("utf-8")
        exiger(not any(t in source for t in reponses), "réponse en clair dans le code source")
        exiger(0 < len(extraits) <= 40, f"{len(extraits)} extraits")
        for i, x in enumerate(extraits):
            page.wait_for_function(
                "() => { const s = document.getElementById('son'), i = "
                "document.getElementById('image'); return (s.readyState >= 1 || s.error) "
                "&& i.complete }", timeout=30_000,
            )  # fmt: skip
            etat = page.evaluate(
                "() => [document.getElementById('son').error ? 0 : "
                "document.getElementById('son').duration, "
                "document.getElementById('image').naturalWidth]"
            )
            exiger(bool(etat[0]) and etat[1] > 0, f"extrait {i + 1} : son ou image illisible")
            ecran = page.inner_text("main")
            exiger(not any(t in ecran for t in reponses) and not page.is_visible("#apres"),
                   f"extrait {i + 1} : étiquette visible avant la réponse")  # fmt: skip
            if i == 0:
                page.screenshot(path=images / "avant_reponse.png", full_page=True)
                page.click("[data-r=present]")
                exiger(vraies[0] in page.inner_text("main"), "étiquette absente après réponse")
                page.click("[data-r=doute]")
                page.screenshot(path=images / "apres_reponse.png", full_page=True)
            if i + 1 < len(extraits):
                page.click("#suivant")
            lu = page.evaluate("i => lire(E[i])", i)
            exiger(lu["etiquette"] == vraies[i]
                   and lu["groupe"] == PG.GROUPES[liste[x["numero"]]["groupe"]]
                   and liste[x["numero"]]["recording_id"] in lu["detail"],
                   f"extrait {i + 1} : réponse mal relue")  # fmt: skip
        page.reload()
        exiger(page.inner_text("#titre").startswith("Extrait 2 "), "la page ne reprend pas")
        with page.expect_download() as attente:
            page.click("#telecharger")
        r = json.loads(Path(attente.value.path()).read_text("utf-8"))["reponses"]
        un = r.get(str(extraits[0]["numero"]), {})
        exiger(len(r) == 1 and un.get("premiere") == "present" and un.get("reponse") == "doute",
               f"réponses téléchargées : {r}")  # fmt: skip
        page.keyboard.press("2")
        exiger(page.get_attribute("[data-r=absent]", "aria-pressed") == "true", "touche 2 muette")
        page.set_viewport_size({"width": 390, "height": 800})
        exiger(page.evaluate("document.documentElement.scrollWidth <= innerWidth"),
               "débordement à 390 points de large")  # fmt: skip
        page.screenshot(path=images / "petit_ecran.png", full_page=True)
        page.emulate_media(color_scheme="dark")
        page.set_viewport_size({"width": 1366, "height": 900})
        page.screenshot(path=images / "sombre.png", full_page=True)
        navigateur.close()
    return defauts


def main(argv: list[str] | None = None) -> int:
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--page", type=Path, required=True)
    a.add_argument("--images", type=Path, required=True, help="dossier des captures")
    o = a.parse_args(argv)
    for flux in (sys.stdout, sys.stderr):
        flux.reconfigure(encoding="utf-8", errors="replace")
    defauts = essayer(o.page, o.images)
    print("\n".join(defauts) or "Page essayée dans Edge : aucun défaut.")
    return 1 if defauts else 0


if __name__ == "__main__":
    sys.exit(main())
