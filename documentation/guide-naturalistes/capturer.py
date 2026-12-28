"""Refait les images de `documentation/guide-naturalistes.md`, en suivant le guide dans la vraie
application, sur les projets d'exemple seulement (sons, lieux, positions et écoutes inventés) :

    uv run --offline --no-sync --with playwright python \
        documentation/guide-naturalistes/capturer.py --maison <dossier vide>

`--maison` remplace `~/.kit/` : un dossier vide hors du dépôt, à soi, que le script ne supprime pas.
Les exemples s'y fabriquent au premier passage (dix minutes) ; un second passage les reprend, mais
des images changent alors, car le script répond, analyse et importe des positions pour de vrai.
`--etapes` n'en refait que quelques-unes.

Les gestes et l'attente viennent de `kit.naturaliste.capture`. Deux détours, dits ici parce que le
guide ne les montre pas :

- la fenêtre « Choisir un dossier » est celle de l'ordinateur, qu'un navigateur piloté ne remplit
  pas : le script la ferme, l'application propose alors d'écrire le chemin, et c'est ce qu'il fait ;
- « Nouveau projet » n'existe pas dans les exemples. Une seconde application, ouverte sur un exemple
  sans `--demo`, le montre, avec un dossier `detecteurs/` vide et à part (`sitecustomize.py`) :
  aucun vrai projet n'est lu, ni montré, et rien n'est créé dans le dépôt.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import psutil

from kit.core.detecteurs import PROJECT_ROOT
from kit.naturaliste import demo
from kit.naturaliste.capture import LOCALES, _attendre, _geste

IMAGES = Path(__file__).resolve().parent
LARGEUR, HAUTEUR = 1280, 720
GRENOUILLE = demo.EXEMPLES[0].nom
LIEU_NOUVEAU = (-0.05, 0.05)  # Parcelle G, que l'exemple laisse sans position
A_PART = """import os
from pathlib import Path
from kit.core import detecteurs
detecteurs.DETECTORS_DIR = Path(os.environ["GUIDE_DETECTEURS"])
"""


class Page:
    """Une page du navigateur, et ce que le guide y fait."""

    def __init__(self, navigateur, port: int, maison: Path) -> None:
        self.port, self.maison, self.dehors = port, maison, set()
        self.page = navigateur.new_page(
            viewport={"width": LARGEUR, "height": HAUTEUR}, locale="fr-FR", accept_downloads=True
        )
        self.page.set_default_timeout(60_000)
        self.page.on("request", self._noter)

    def _noter(self, requete) -> None:
        from urllib.parse import urlsplit

        adresse = urlsplit(requete.url)
        if adresse.scheme in ("http", "https", "ws") and adresse.hostname not in LOCALES:
            self.dehors.add(requete.url)

    def aller(self, adresse: str = "") -> None:
        self.page.goto(f"http://localhost:{self.port}/{adresse}")
        _attendre(self.page, 120)

    def onglet(self, nom: str) -> None:
        """Change d'onglet comme le lecteur : sans recharger la page, qui oublierait ses filtres et
        le point ouvert."""
        if not self.page.url.startswith("http"):
            self.aller()
        self.page.get_by_role("link", name=nom, exact=True).first.click()
        self.page.wait_for_timeout(600)
        _attendre(self.page, 120)

    def clic(self, texte: str) -> None:
        """Clique sur ce texte exact, dès qu'il répond."""
        self.voir(texte)
        _geste(self.page, f"clic:{texte}", 120)

    def voir(self, *textes: str, delai_s: float = 120) -> None:
        """Attend l'un de ces textes."""
        self.page.wait_for_function(
            "t => t.some(x => document.body.innerText.includes(x))",
            arg=list(textes),
            timeout=1000 * delai_s,
        )
        _attendre(self.page, 120)

    def image(self, nom: str, cadre: dict | None = None) -> None:
        """`cadre` : {x, y, width, height} pour ne garder qu'une partie de l'écran."""
        fichier = IMAGES / f"{nom}.png"
        self.page.screenshot(path=str(fichier), **({"clip": cadre} if cadre else {}))
        print(fichier.name, flush=True)

    def point(self, nom: str) -> None:
        """Clique sur le signe d'un point de la carte ; `nom` : « Parcelle A, E01 »."""
        endroit = self.page.evaluate(
            """nom => {
              const d = document.querySelector('.js-plotly-plot'), f = d._fullLayout;
              const cadre = d.getBoundingClientRect(), n = t => t.replace(/\\s/g, ' ');
              const k = d._fullData.findIndex(t => Array.isArray(t.hovertext));
              const i = d._fullData[k].hovertext.findIndex(t => n(t).includes(nom));
              const c = d.calcdata[k][i];
              return c && [cadre.x + f.xaxis._offset + f.xaxis.l2p(c.x),
                           cadre.y + f.yaxis._offset + f.yaxis.l2p(c.y)];
            }""",
            nom,
        )
        if endroit is None:
            raise SystemExit(f"Erreur : pas de point « {nom} » sur la carte")
        self.page.mouse.click(*endroit)
        self.page.wait_for_timeout(600)
        _attendre(self.page, 120)

    def ecouter_tout(self) -> None:
        """Lance le son et attend qu'il soit joué jusqu'au bout."""
        self.page.get_by_role("button", name="Écouter", exact=True).last.click()
        self.page.wait_for_function(
            """() => [...document.querySelectorAll('button')].some(
              b => b.innerText.trim().startsWith('Rien') && !b.disabled)""",
            timeout=60_000,
        )
        _attendre(self.page, 120)

    def dossier(self, chemin: Path) -> None:
        """« Choisir un dossier » : ferme la fenêtre de l'ordinateur, puis écrit le chemin."""
        self.clic("Choisir un dossier")
        fin = time.time() + 60
        while time.time() < fin and not (fenetres := _fenetres()):
            time.sleep(0.5)
        time.sleep(2)
        for fenetre in fenetres:
            with contextlib.suppress(psutil.Error):
                fenetre.kill()
        self.voir("La fenêtre n’a pas pu s’ouvrir")
        self.page.get_by_role("textbox").last.fill(str(chemin))
        self.clic("Lire ce dossier")


def _fenetres() -> list[psutil.Process]:
    """Les fenêtres de choix ouvertes par l'application lancée ici, et elles seules."""
    trouvees = []
    for p in psutil.Process().children(recursive=True):
        with contextlib.suppress(psutil.Error):
            if "kit.naturaliste.machine" in p.cmdline():
                trouvees.append(p)
    return trouvees


# --- Les étapes, dans l'ordre du guide ------------------------------------------------------------


def exemples(p: Page) -> None:
    p.aller()
    p.clic(GRENOUILLE)
    p.image("01-exemples")


def carte(p: Page) -> None:
    p.aller()
    p.image("02-carte")
    p.point("Parcelle F, E13")
    p.image("03-point")


def fiche(p: Page) -> None:
    p.aller()
    p.point("Parcelle E, E11")
    p.clic("Voir la fiche du point")
    p.image("04-fiche")
    # Les deux courbes arrivent après le texte, et la page remonte d'elle-même en s'ouvrant : on
    # descend jusqu'à ce qu'elles soient dans l'écran, et y restent.
    p.page.wait_for_function("""async () => {
      const c = document.querySelector('.st-key-nat_fiche_courbes');
      if (!c || c.querySelectorAll('.js-plotly-plot .main-svg').length < 2) return false;
      const vues = () => { const r = c.getBoundingClientRect();
        return r.height > 300 && r.top > 0 && r.bottom < innerHeight; };
      c.scrollIntoView({block: 'center'});
      await new Promise(f => setTimeout(f, 1500));
      return vues();
    }""", polling=500)  # fmt: skip
    p.image("05-courbes")


def ecoute(p: Page) -> None:
    p.aller()
    p.point("Parcelle F, E13")
    p.clic("Écouter les détections")
    p.voir("Votre nom", "Continuer avec")
    if p.page.get_by_text("Votre nom", exact=True).count():
        p.page.get_by_role("textbox").fill(demo.AUTEUR)
        p.clic("Commencer")
    else:
        p.clic(f"Continuer avec {demo.AUTEUR}")
    p.ecouter_tout()
    p.image("06-ecoute")
    p.clic("Entendu")
    p.voir("quel moment")
    p.page.wait_for_timeout(1000)
    p.image("07-moment")
    p.clic("C’est là")
    p.voir("Présence confirmée")


def analyse(p: Page) -> None:
    p.aller("analyser")
    p.image("08-analyser")
    p.dossier(p.maison / "demonstration" / demo.CARTES / GRENOUILLE)
    p.voir("Lancer l’analyse")
    p.image("09-verifier")
    p.clic("Lancer l’analyse")
    p.page.wait_for_function("() => /Encore|premier résultat|Estimation/.test("
                             "document.body.innerText)")  # fmt: skip
    p.image("10-en-cours")
    p.voir("Analyse terminée", delai_s=600)
    p.image("11-resultat")
    p.clic("Voir sur la carte")
    p.voir("Tout afficher")
    p.image("12-lieu-nouveau")
    p.clic("Tout afficher")
    p.page.get_by_text("Tout afficher", exact=True).wait_for(state="detached")
    p.clic("Fermer")


def export(p: Page) -> None:
    """Après `positions` : une carte limitée à un point sans position n'a pas « Pour QGIS »."""
    p.onglet("Carte")
    p.clic("Exporter")
    p.voir("Pour QGIS")
    p.image("14-exporter")
    for mots in ("Pour QGIS", "Pour Excel"):
        with p.page.expect_download() as recu:
            p.page.get_by_text(mots, exact=True).click()
        recu.value.save_as(p.maison / recu.value.suggested_filename)


def positions(p: Page) -> None:
    """La table à remplir, remplie de positions inventées, en plein océan : celles de l'exemple,
    décalées d'un kilomètre (les mêmes resteraient marquées « inventées »), et une pour le lieu
    nouveau."""
    ou = {(q.site, q.micro): q.lieu for q in demo.GRENOUILLE.poses}
    ou[demo.GRENOUILLE.carte.site, demo.GRENOUILLE.carte.micro] = LIEU_NOUVEAU
    p.onglet("Carte")
    p.clic("Importer les positions")
    with p.page.expect_download() as recu:
        p.page.get_by_text("Télécharger la table à remplir", exact=True).click()
    table = p.maison / recu.value.suggested_filename
    recu.value.save_as(table)
    entete, *lignes = table.read_text(encoding="utf-8-sig").splitlines()
    colonnes = entete.split(";")
    remplies = []
    for ligne in lignes:
        cases = ligne.split(";")
        lieu = ou[cases[colonnes.index("site")], cases[colonnes.index("enregistreur")]]
        for nom, base, ecart in zip(("latitude", "longitude"), (2.01, -33.01), lieu, strict=True):
            cases[colonnes.index(nom)] = f"{base + ecart:.4f}".replace(".", ",")
        remplies.append(";".join(cases))
    texte = "\r\n".join([entete, *remplies])
    table.write_text(texte, encoding="utf-8-sig")
    p.page.locator('input[type="file"]').set_input_files(str(table))
    p.voir("Enregistrer les positions")
    p.image("13-positions")
    p.clic("Enregistrer les positions")
    p.page.get_by_role("dialog").wait_for(state="detached")


def modeles(p: Page) -> None:
    p.onglet("Modèles")
    p.image("16-modeles")
    p.clic("Comparer")
    p.voir("Garder Modèle 2")
    p.image("17-comparer")


def creer(p: Page) -> None:
    p.aller()
    p.clic(GRENOUILLE)
    p.clic("Nouveau projet")
    p.page.get_by_label("Nom du projet").fill("Coups de feu 2027")
    p.page.get_by_label("Son cherché").fill("coup de feu")
    p.page.get_by_label("Son cherché").press("Tab")
    p.page.wait_for_timeout(800)
    p.image("15-nouveau-projet")
    p.clic("Créer le projet")
    p.voir("Aucun enregistrement pour l’instant.")


ETAPES = {
    "exemples": exemples, "carte": carte, "fiche": fiche, "ecoute": ecoute, "analyse": analyse,
    "positions": positions, "export": export, "modeles": modeles, "creer": creer,
}  # fmt: skip


# --- L'application --------------------------------------------------------------------------------


def _arreter(processus: subprocess.Popen) -> None:
    """Le superviseur et ses enfants, et eux seuls."""
    with contextlib.suppress(psutil.Error):
        pere = psutil.Process(processus.pid)
        for enfant in [*pere.children(recursive=True), pere]:
            with contextlib.suppress(psutil.Error):
                enfant.kill()


@contextlib.contextmanager
def application(maison: Path, port: int, *options: str, a_part: bool = False) -> Iterator[None]:
    env = {**os.environ, "KIT_NATURALISTE_MAISON": str(maison), "PYTHONIOENCODING": "utf-8",
           "KIT_PORTS": str(maison / "ports")}  # fmt: skip
    if a_part:
        lieu = maison / "a_part"
        (lieu / "detecteurs").mkdir(parents=True, exist_ok=True)
        (lieu / "sitecustomize.py").write_text(A_PART, encoding="utf-8")
        env |= {"PYTHONPATH": str(lieu), "GUIDE_DETECTEURS": str(lieu / "detecteurs")}
    with (maison / f"serveur_{port}.log").open("w", encoding="utf-8") as journal:
        processus = subprocess.Popen(
            [sys.executable, "-m", "kit.naturaliste", "--sans-navigateur", "--port", str(port),
             *options], cwd=PROJECT_ROOT, env=env, stdin=subprocess.DEVNULL, stdout=journal,
            stderr=journal,
        )  # fmt: skip
        try:
            _repond(port)
            yield
        finally:
            _arreter(processus)


def _repond(port: int) -> None:
    for _ in range(120):
        with contextlib.suppress(OSError), urllib.request.urlopen(
            f"http://localhost:{port}/_stcore/health", timeout=2
        ):  # fmt: skip
            return
        time.sleep(1)
    raise SystemExit("Erreur : l'application ne répond pas")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--maison", type=Path, required=True)
    parser.add_argument("--port", type=int, default=8655)
    parser.add_argument("--etapes", nargs="+", choices=ETAPES, default=list(ETAPES))
    args = parser.parse_args()
    maison = args.maison.resolve()
    if maison.is_relative_to(PROJECT_ROOT) or maison == (Path.home() / ".kit").resolve():
        raise SystemExit("Erreur : choisir un dossier d'essai, hors du dépôt et de ~/.kit")
    maison.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright

    demo.fabriquer(maison / "demonstration")
    with sync_playwright() as jeu:
        navigateur = jeu.chromium.launch(channel="msedge")
        dehors: set[str] = set()
        for a_part in (False, True):
            voulues = [n for n in args.etapes if (n in A_PART_ETAPES) == a_part]
            if not voulues:
                continue
            exemple = maison / "demonstration" / GRENOUILLE
            options = ["--projet", str(exemple)] if a_part else ["--demo", "--projet", str(exemple)]
            with application(maison, args.port + a_part, *options, a_part=a_part):
                p = Page(navigateur, args.port + a_part, maison)
                for nom in voulues:
                    print(f"[{nom}]", flush=True)
                    try:
                        ETAPES[nom](p)
                    except BaseException:
                        p.page.screenshot(path=str(maison / f"echec_{nom}.png"))
                        raise
                dehors |= p.dehors
        navigateur.close()
    print(f"Requêtes sorties de la machine : {', '.join(sorted(dehors)) or 'aucune'}")
    raise SystemExit(1 if dehors else 0)


A_PART_ETAPES = ("creer",)

if __name__ == "__main__":
    main()
