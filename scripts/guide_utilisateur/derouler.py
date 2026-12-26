"""Déroule le guide de l'utilisateur dans la vraie application, et en prend les images.

    uv run --no-sync --with playwright python scripts/guide_utilisateur/derouler.py \
        <dossier de fabriquer.py> [étape…] [--images <dossier>] [--port <port>]

Étapes, dans l'ordre (toutes par défaut) : `projet`, `donnees`, `annoter`, `encodage`, `tetes`,
`scores`, `boucle`. Chacune part de l'état laissé sur le disque par la précédente : une étape
coupée se relance seule. L'application est ouverte par `Application.cmd`, comme un double-clic, et
fermée à la fin de chaque étape. Avec `--port`, elle est lancée par la commande que contient ce
fichier, sur le port donné : à utiliser quand quelqu'un travaille sur l'ordinateur, pour ne pas
prendre le port que sa propre application ouvrirait. Le poste d'annotation s'ouvre toujours sur le
port propre au projet d'essai (entre 20000 et 29999), jamais sur 8501. Le navigateur est Microsoft
Edge, sans fenêtre ; Playwright ne sert qu'à ce script et ne s'ajoute pas au projet.

Un clic qui n'aboutit pas ou un calcul en échec arrête le script : s'il finit, c'est que le guide
se déroule. Les textes affichés par chaque page vont dans `<dossier>/textes/`, pour vérifier que
le guide cite les vrais. Sur les images, le chemin du dossier d'essai est remplacé par
`C:\\Grenouille`, celui de l'utilisateur par `C:\\Users\\vous` ; rien d'autre n'est retouché.
"""

from __future__ import annotations

import argparse
import contextlib
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fabriquer import DEPOT, DUREE_S, JEU, NOUVEAU, enregistrements  # noqa: E402

PROJET = "Demo"
IMAGES = DEPOT / "documentation" / "guide-utilisateur"
ATTENTE_S = 420  # un premier démarrage sur un poste chargé dépasse deux minutes

CIBLE = """\
  signal:
    band_hz: [2500, 3500]
"""
REGLAGES = """
annotations:
  correspondances:
    rien: background
"""
DECISION = ("decision", "  unit: recording\n  max_false_positives: 5\n")

# Titre amené sous le bandeau du haut (60 pixels), qui cacherait sinon la première ligne.
CADRER = """(titre) => {
  document.querySelector('[data-testid="stMain"]').scrollBy(
    {top: titre.getBoundingClientRect().top - 75, behavior: 'instant'});
}"""

MASQUER_CHEMINS = """(paires) => {
  const noeuds = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (noeuds.nextNode()) {
    let texte = noeuds.currentNode.nodeValue;
    for (const [de, vers] of paires) texte = texte.split(de).join(vers);
    if (texte !== noeuds.currentNode.nodeValue) noeuds.currentNode.nodeValue = texte;
  }
}"""


def lancement(depot: Path, port: int | None = None) -> list[str]:
    """Commande qui ouvre l'application de la copie `depot` : son `Application.cmd` ou, avec
    `port`, la ligne que ce fichier lance, sur ce port et sans ouvrir d'onglet."""
    if port is None:
        return [str(depot / "Application.cmd")]
    return ["uv", "run", "--project", str(depot), "python", "-m", "kit.application",
            "--port", str(port), "--sans-navigateur"]  # fmt: skip


class Essai:
    """L'application ouverte sur le poste d'essai, et la page du navigateur qui la pilote."""

    def __init__(self, dossier: Path, images: Path, port: int | None = None) -> None:
        self.dossier, self.images, self.port = dossier.resolve(), images, port
        self.projet = self.dossier / "depot" / "detecteurs" / PROJET
        self.textes = self.dossier / "textes"
        self.textes.mkdir(exist_ok=True)
        self.images.mkdir(parents=True, exist_ok=True)
        self.verite = {Path(r["fichier"]).name: r["chants"] for r in enregistrements()}

    def __enter__(self) -> Essai:
        from playwright.sync_api import sync_playwright

        self.journal = open(self.dossier / "application.log", "w", encoding="utf-8")  # noqa: SIM115
        self.application = subprocess.Popen(
            ["cmd.exe", "/c", str(self.dossier / "essai.cmd"),
             *lancement(self.dossier / "depot", self.port)],
            stdin=subprocess.DEVNULL, stdout=self.journal, stderr=subprocess.STDOUT,
        )  # fmt: skip
        try:
            self.adresse = self._adresse()
            self.playwright = sync_playwright().start()
            self.navigateur = self.playwright.chromium.launch(channel="msedge")
            contexte = self.navigateur.new_context(
                color_scheme="light", locale="fr-FR", viewport={"width": 1300, "height": 900}
            )
            self.page = contexte.new_page()
            self.page.set_default_timeout(90_000)
            self.page.goto(self.adresse)
            self.attendre("Projets|Ce qui est déposé")
        except BaseException:
            self.__exit__()
            raise
        return self

    def __exit__(self, *_) -> None:
        for fermer in ("navigateur.close", "playwright.stop"):
            objet, methode = fermer.split(".")
            with contextlib.suppress(Exception):
                getattr(getattr(self, objet), methode)()
        # Seulement ce que ce script a lancé : l'arbre de sa propre invite de commandes.
        subprocess.run(["taskkill", "/PID", str(self.application.pid), "/T", "/F"],
                       capture_output=True, check=False)  # fmt: skip
        self.journal.close()

    def _adresse(self) -> str:
        fin = time.time() + ATTENTE_S
        while time.time() < fin:
            texte = (self.dossier / "application.log").read_text(encoding="utf-8", errors="replace")
            # Sans onglet à ouvrir (`--port`), Streamlit n'écrit que la seconde forme.
            if trouve := re.search(r"(?:URL: http://|started on )(localhost:\d+)", texte):
                return f"http://{trouve.group(1)}"
            if self.application.poll() is not None:
                raise RuntimeError(f"l'application s'est fermée :\n{texte}")
            time.sleep(1)
        raise TimeoutError("l'application ne s'est pas ouverte")

    # --- Gestes ---------------------------------------------------------------------------------

    def lire(self) -> str:
        with contextlib.suppress(Exception):  # page en train de changer
            return self.page.evaluate("document.body.innerText")
        return ""

    def attendre(self, motif: str, secondes: float = ATTENTE_S) -> str:
        fin = time.time() + secondes
        while time.time() < fin:
            if re.search(motif, texte := self.lire()):
                self.fermer_bulle()
                return texte
            time.sleep(0.5)
        raise TimeoutError(f"jamais affiché : {motif}\n{self.lire()[:3000]}")

    def calme(self) -> None:
        """Attend que la page ait fini de se redessiner."""
        time.sleep(1)
        with contextlib.suppress(Exception):
            self.page.wait_for_function(
                "!document.querySelector('[data-testid=stStatusWidget]')", timeout=60_000
            )
        time.sleep(1)

    def fermer_bulle(self) -> None:
        """Ferme la publicité de Streamlit, qui couvre le coin des pages."""
        bulle = self.page.locator('[data-testid="stSkillsNudge"]')
        with contextlib.suppress(Exception):
            if bulle.count():
                bulle.get_by_text("close").click(timeout=3000)

    def bouton(self, nom: str) -> None:
        self.page.get_by_role("button", name=nom).first.click()

    def aller(self, nom: str, motif: str) -> None:
        self.page.get_by_role("link", name=nom).click()
        self.attendre(motif)
        self.calme()

    def choisir(self, liste: str, option: str) -> None:
        self.page.get_by_label(liste).first.click()
        self.page.get_by_role("option", name=option).first.click()
        self.calme()

    def image(self, nom: str, hauteur: int = 900, haut: str | None = None) -> None:
        """Garde le texte de la page, puis sa capture, chemins de l'essai masqués. `haut` : le
        titre de la page à mettre en haut de l'image."""
        self.calme()
        self.fermer_bulle()
        (self.textes / f"{nom}.txt").write_text(self.lire(), encoding="utf-8")
        self.page.set_viewport_size({"width": 1300, "height": hauteur})
        time.sleep(2)
        if haut:
            self.page.get_by_role("heading", name=haut).first.evaluate(CADRER)
            time.sleep(1)
        paires = [
            [str(self.dossier / "depot"), r"C:\Grenouille"],
            [str(self.dossier), r"C:\Grenouille"],
            [str(DEPOT), r"C:\Grenouille"],
            [str(Path.home()), r"C:\Users\vous"],
        ]
        self.page.evaluate(MASQUER_CHEMINS, paires)
        self.page.screenshot(path=str(self.images / f"{nom}.png"))
        self.page.set_viewport_size({"width": 1300, "height": 900})

    def calcul(self, bouton: str, nom: str) -> str:
        """Lance le calcul d'une page, attend sa fin ; une erreur s'il n'est pas « terminé »."""
        avant = re.search(r"Dernier calcul : .*", self.lire())
        self.bouton(bouton)
        self.attendre("Calcul en cours")
        fin = time.time() + 3 * ATTENTE_S
        while time.time() < fin:
            bilan = re.search(r"Dernier calcul : .*", self.lire())
            if bilan and "Calcul en cours" not in self.lire():
                break
            time.sleep(1)
        self.calme()
        bilan = re.search(r"Dernier calcul : .*", self.lire())
        if not bilan or bilan == avant or ", terminé en" not in bilan.group(0):
            raise RuntimeError(f"calcul pas terminé : {bilan and bilan.group(0)}")
        print(f"  {bilan.group(0)}", flush=True)
        journal = max((self.projet / "data/reports/application").glob("calcul_*.log"))
        shutil.copyfile(journal, self.textes / f"calcul-{nom}.txt")
        return journal.read_text(encoding="utf-8")

    # --- Poste d'annotation ---------------------------------------------------------------------

    def ouvrir_poste(self) -> None:
        self.aller("Annoter", "Déjà annoté")
        self.bouton("Ouvrir le poste")
        self.attendre("Le poste est ouvert")
        adresse = self.page.get_by_role("link", name="Aller au poste").get_attribute("href")
        fin = time.time() + ATTENTE_S
        while True:
            try:
                self.page.goto(adresse, timeout=5000)
                break
            except Exception:
                if time.time() > fin:
                    raise
                time.sleep(2)
        self.attendre("(?i)mode de sélection")
        self.calme()

    def fermer_poste(self) -> None:
        self.page.goto(f"{self.adresse}/annoter")
        self.attendre("Déjà annoté")
        self.bouton("Fermer le poste")
        self.attendre("Fermeture du poste demandée")
        self.calme()

    def _spectrogramme(self):
        """Le cadre du spectrogramme, une fois dessiné (d'un extrait à l'autre, il disparaît)."""
        fin = time.time() + 60
        while time.time() < fin:
            for cadre in self.page.frames:
                with contextlib.suppress(Exception):
                    if cadre.locator("#c").count() and cadre.locator("#submit").is_visible():
                        return cadre
            time.sleep(0.5)
        raise RuntimeError("spectrogramme introuvable")

    def tracer(self, debut: float, fin: float) -> None:
        """Trace une fenêtre de 2,1 à 3,95 kHz, bien à l'écart des bords de la bande : un glissé
        qui part d'une ligne pointillée déplacerait la bande."""
        cadre = self._spectrogramme().locator("#c").bounding_box()
        largeur, hauteur = cadre["width"] - 53, cadre["height"] - 33

        def point(t: float, khz: float) -> tuple[float, float]:
            return (cadre["x"] + 45 + t / DUREE_S * largeur,
                    cadre["y"] + 9 + (10 - khz) / 10 * hauteur)  # fmt: skip

        self.page.mouse.move(*point(debut, 3.95))
        self.page.mouse.down()
        self.page.mouse.move(*point((debut + fin) / 2, 3), steps=4)
        self.page.mouse.move(*point(fin, 2.1), steps=4)
        self.page.mouse.up()
        time.sleep(1.5)

    def ecouter_file(self, image: str | None = None) -> int:
        """Répond à toute la file ouverte, comme quelqu'un qui entend juste ; rend le nombre
        d'extraits. `image` : capture prise à la première fenêtre tracée."""
        extraits, premier = 0, None
        while "File terminée" not in self.lire():
            texte = self.attendre(r"Extrait \d+ / \d+ · \S+\.wav")
            rang, nom = re.search(r"Extrait (\d+) / \d+ · (\S+\.wav)", texte).groups()
            premier = premier or rang
            time.sleep(1.5)
            for debut, fin in self.verite[nom]:
                self.tracer(max(debut - 0.3, 0.1), min(fin + 0.3, DUREE_S - 0.1))
                vu = self._spectrogramme().locator("#list").inner_text()
                if "Sifflet" not in vu:
                    raise RuntimeError(f"fenêtre pas tracée sur {nom} : {vu}")
                if image:
                    self.image(image, 1000)
                    image = None
            self._spectrogramme().locator("#submit").click()
            self.attendre(rf"File terminée|Extrait (?!{rang} /)\d+ / \d+ · ", 120)
            extraits += 1
        print(f"  {extraits} extraits écoutés, le premier : n° {premier}", flush=True)
        return extraits


def ajouter(fichier: Path, texte: str) -> None:
    """Ajoute `texte` à la fin d'un fichier de réglages, une seule fois."""
    present = fichier.read_text(encoding="utf-8")
    if texte.strip() not in present:
        fichier.write_text(present.rstrip("\n") + "\n" + texte, encoding="utf-8")


def regler(fichier: Path, section: str, lignes: str) -> None:
    """Ajoute `lignes` sous `section:`, écrite à la fin du fichier si elle n'y est pas encore :
    écrite deux fois, la section du haut serait perdue sans un mot."""
    present = fichier.read_text(encoding="utf-8")
    if lignes in present:
        return
    if re.search(rf"^{section}:[ \t]*$", present, re.M):
        present = re.sub(rf"^{section}:[ \t]*\n", f"{section}:\n{lignes}", present, flags=re.M)
    else:
        present = present.rstrip("\n") + f"\n\n{section}:\n{lignes}"
    fichier.write_text(present, encoding="utf-8")


# --- Étapes du guide --------------------------------------------------------------------------


def projet(e: Essai) -> None:
    e.page.get_by_text("Créer un projet").click()
    e.page.get_by_label("Nom du projet").fill(PROJET)
    e.page.get_by_label("Cible : nom scientifique").fill("Sifflet")
    e.page.get_by_role("spinbutton", name="Décalage horaire du site").fill("-3")
    e.page.keyboard.press("Tab")
    e.image("02-creer-un-projet", 1250, haut="Projets")
    e.bouton("Créer et ouvrir")
    e.attendre("Ce qui est déposé")
    ajouter(e.projet / "cibles.yaml", CIBLE)
    ajouter(e.projet / "detecteur.yaml", REGLAGES)
    shutil.copytree(e.dossier / "sons" / JEU, e.projet / "audio" / JEU)
    shutil.copy(e.dossier / "annotations_a_deposer" / "annotations_partenaire.csv",
                e.projet / "annotations_recues")  # fmt: skip


def donnees(e: Essai) -> None:
    e.attendre("Ce qui est déposé")
    e.image("03-donnees", 1300)
    e.calcul("Valider et lancer l'inventaire", "inventaire")
    e.image("04-enregistrements-ecartes", 1600, haut="1. Ce qui est déposé")
    e.bouton("Valider ces exclusions")
    e.attendre("Choix déjà écrits|Écrit dans detecteur.yaml")


def annoter(e: Essai) -> None:
    e.ouvrir_poste()
    if "Aucune file d'écoute" in e.lire():
        e.image("05-poste-accueil")
    if (e.projet / "annotations" / "annotateurs.txt").exists():  # séance coupée, puis reprise
        e.choisir("Annotateur", "Camille")
        e.ecouter_file()
    else:
        e.choisir("Annotateur", "Ajouter")
        e.page.get_by_label("Nom à ajouter").fill("Camille")
        e.page.get_by_role("button", name="Ajouter", exact=True).click()
        e.calme()
        e.choisir("Mode de sélection", "Extraits au hasard")
        e.page.get_by_label("Extraits (par groupe").fill("14")
        e.page.keyboard.press("Tab")
        e.calme()
        e.bouton("Générer la file")
        e.attendre(r"Extrait 1 / \d+")
        e.calme()
        e.ecouter_file("06-poste-fenetre")
    e.fermer_poste()
    e.image("08-annoter", 920)


def encodage(e: Essai) -> None:
    e.aller("Encodage", "Ce qui est encodé")
    for nom in ("perch_v2", "birdnet_v3_0", "audioprotopnet"):
        case = e.page.locator('[data-testid="stCheckbox"]').filter(has_text=re.compile(f"^{nom}$"))
        if case.locator("input").is_checked():
            case.locator("label").click()
            e.calme()
    e.image("09-encodage", 1060)
    e.calcul("Valider et lancer l'encodage", "encodage")


def tetes(e: Essai) -> None:
    e.aller("Têtes", "3. Résultats")
    e.calcul("Valider et lancer la comparaison", "tetes")
    e.page.get_by_text("Seuils de décision des têtes").click()
    e.image("10-tetes", 1500)


def scores(e: Essai) -> None:
    if not (e.projet / "audio" / NOUVEAU).exists():
        shutil.copytree(e.dossier / "sons" / NOUVEAU, e.projet / "audio" / NOUVEAU)
    e.aller("Données et contrôles", "Ce qui est déposé")
    e.calcul("Valider et lancer l'inventaire", "inventaire-2")
    e.aller("Scores", "3. Résultats")
    e.calcul("Valider et lancer les scores", "scores")
    e.image("11-scores", 1600, haut="2. Ce qui score tout le corpus")
    e.aller("Visualiser", "Vue d'ensemble")


def boucle(e: Essai) -> None:
    """Écouter la nouvelle campagne, changer la règle du seuil, réentraîner, scorer."""
    e.ouvrir_poste()
    e.choisir("Annotateur", "Camille")
    e.choisir("Mode de sélection", "File 60-20-20")
    e.page.get_by_label("Extraits (par groupe").fill("12")
    e.page.keyboard.press("Tab")
    e.calme()
    e.bouton("Générer la file")
    e.attendre(r"Extrait \d+ / \d+")
    e.calme()
    e.image("13-file-60-20-20", 1000)
    e.ecouter_file()
    e.fermer_poste()
    regler(e.projet / "detecteur.yaml", *DECISION)
    e.aller("Têtes", "3. Résultats")
    e.image("14-regle-par-enregistrement", 1100)
    e.calcul("Valider et lancer la comparaison", "tetes-2")
    e.aller("Scores", "3. Résultats")
    e.calcul("Valider et lancer les scores", "scores-2")
    e.image("15-scores-apres", 1600, haut="2. Ce qui score tout le corpus")


ETAPES = {f.__name__: f for f in (projet, donnees, annoter, encodage, tetes, scores, boucle)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dossier", type=Path)
    parser.add_argument("etapes", nargs="*", choices=[*ETAPES, []], metavar="étape")
    parser.add_argument("--images", type=Path, default=IMAGES)
    parser.add_argument("--port", type=int,
                        help="port de l'application (défaut : celui que prend Application.cmd)")
    args = parser.parse_args()
    for nom in args.etapes or ETAPES:
        depart = time.time()
        print(f"{nom} :", flush=True)
        with Essai(args.dossier, args.images, args.port) as essai:
            ETAPES[nom](essai)
        print(f"  fait en {time.time() - depart:.0f} s", flush=True)


if __name__ == "__main__":
    main()
