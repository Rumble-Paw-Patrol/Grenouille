"""Images et tables du guide d'écoute du kwata (`documentation/guides-ecoute/kwata/`).

    uv run --no-sync python scripts/guides_ecoute/kwata.py --sons F:/data/external/kwata
    uv run --no-sync python scripts/guides_ecoute/kwata.py --pdf

Le premier appel dessine les planches et écrit `sources.md`, `planche.md` et `reponses.md` ; le
second met `guide.md` en page (PDF, Edge sans fenêtre). Les sons sont lus et jamais copiés.

Il faut la table des sons de l'étude du kwata (`scripts/etude_kwata/audit.py`) et ses M4A décodés
(`decoder_m4a.ps1`), dans `rapports/swarm-janvier/etude-kwata/`.

Règle de choix, la même pour tous les sons :

1. garder les sons dont la fiche nomme l'espèce, sans les copies ni les espèces douteuses, dont la
   licence permet de diffuser une image tirée du son (pas de clause « ND »), et qui durent au moins
   autant que l'extrait ;
2. préférer dans l'ordre : le terrain au zoo, une espèce confirmée par la communauté du site, un son
   du plateau des Guyanes, puis le plus petit numéro ; un seul son par auteur et par espèce ;
3. écarter les extraits où le grave (60 à 250 Hz) monte de 10 dB au-dessus de sa médiane pendant
   plus de 5 % du temps : voix, vent, micro manipulé (si tous le font, garder ceux qui le font le
   moins) ;
4. parmi ceux qui restent, prendre le plus chargé : celui où le plus de points de l'image, dans la
   bande de l'animal (`BANDES`), dépassent de 10 dB le niveau médian de leur fréquence dans ce son.
   Pour le hurleur, dont le rugissement dure des minutes et fait donc lui-même la médiane, c'est
   l'extrait le plus fort dans sa bande, sans l'étape 3 (il rugit aussi dans le grave).

Les étapes 1 et 2 datent d'avant les images. L'étape 3, la bande par animal et le cas du hurleur ont
été ajoutés après un premier passage, qui montrait des insectes à la place d'un hurleur et
sans doute des voix humaines. Aucun son n'a été choisi ni retiré à la main.

La règle ne sait pas ce qui crie : aucun cri n'est daté dans ces jeux et personne du projet n'a
écouté ces sons. L'extrait peut montrer un autre animal, ou la voix de l'observateur.
"""

from __future__ import annotations

import argparse
import base64
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

DEPOT = Path(__file__).resolve().parents[2]
SORTIE = DEPOT / "documentation" / "guides-ecoute" / "kwata"
ETUDE = DEPOT / "rapports" / "swarm-janvier" / "etude-kwata"
GRAINE = 20270101
DUREE, DUREE_QUIZ = 5.0, 4.0  # secondes ; 4 s : le plus court des kwatas restants tient dedans
BANDE = (300.0, 10_000.0)  # l'image monte à 10 kHz ; bande d'un animal absent de BANDES
HENNISSEMENT = (300.0, 5_300.0)  # Ordóñez-Gómez et al. 2019, A. geoffroyi
# Haut : do Nascimento et al. 2021, fréquence la plus haute 2 495 (jour) et 2 569 Hz (nuit). Bas :
# choix du guide, celui de la bande du hennissement ; l'article ne donne pas de limite basse (ses
# 457 Hz sont la moyenne du premier pic d'énergie).
RUGISSEMENT = (300.0, 2_600.0)
BANDES = {"Ateles": HENNISSEMENT, "Alouatta": RUGISSEMENT}  # par genre
GRAVE = (60.0, 250.0)
SEUIL_DB, PART_GRAVE = 10.0, 0.05
PLATEAU = ("French-Guiana", "Guyana", "Suriname")

KWATA = "Ateles paniscus"
NOMS = {
    "Ateles paniscus": "kwata",
    "Ateles geoffroyi": "atèle de Geoffroy, PAS un kwata",
    "Alouatta macconnelli": "hurleur roux",
    "Sapajus apella": "capucin brun",
    "Cebus olivaceus": "capucin olivâtre",
    "Pithecia pithecia": "saki à face pâle",
    "Chiropotes sagulatus": "saki satan",
    "Saimiri sciureus": "saïmiri",
    "Saguinus midas": "tamarin à mains dorées",
}
SOSIES = [e for e in NOMS if not e.startswith("Ateles")]
# Ce que le texte libre des fiches de Berlin (en allemand) ajoute, par son : traduction pour
# sources.md, puis avertissement écrit sous l'image. Un son choisi sans entrée ici arrête le script.
FICHES_LUES = {
    "TSA:Ateles_geoffroyi_V_1321_8_2": (
        "cris divers pendant qu'un homme passe avec un chien de berger, à 5 m environ ; longue "
        "série de cris, sans dire lesquels. Un aboiement du chien n'est donc pas exclu",
        "Un chien passait à 5 m",
    ),
    "TSA:Ateles_geoffroyi_V_1775_31_1": (
        "cris dans le groupe au passage du gardien de nuit, et, au milieu, un capucin. Le cri "
        "montré peut donc être celui du capucin",
        "Un capucin crie aussi",
    ),
    "TSA:Cebus_olivaceus_V_1864_10_1": (
        "cris dans le groupe, courts, longs et en séries",
        "",
    ),
    "TSA:Pithecia_pithecia_V_2051_6_1": ("trille aigu", ""),
}
# Composition de la planche d'exercice : espèce, nombre de sons
QUIZ = {
    "Ateles paniscus": 2,
    "Ateles geoffroyi": 1,
    "Alouatta macconnelli": 2,
    "Sapajus apella": 2,
    "Saimiri sciureus": 2,
    "Saguinus midas": 1,
}


# --- Choix des sons --------------------------------------------------------------------------


def table_sons(sons: Path, etude: Path = ETUDE) -> pd.DataFrame:
    """Une ligne par son utilisable : espece, chemin, auteur, licence, liens, terrain, duree_s."""
    t = pd.read_csv(etude / "fichiers.csv")
    t["numero"] = [_numero(c) for c in t["chemin"]]
    inat = pd.concat(
        [
            pd.read_csv(sons / d / "observations.csv")
            for d in ("inat_ateles_paniscus", "inat_ateles", "inat_confusions")
        ]
    )
    inat = inat.assign(numero=inat["son_id"], licence=inat["licence_son"].map(nom_licence))
    inat = inat.rename(columns={"url_observation": "fiche", "url_son": "ecoute"})
    tsa = pd.read_csv(sons / "tierstimmenarchiv" / "fiches.csv")
    tsa = tsa.assign(licence=tsa["licence"].map(nom_licence))
    tsa = tsa.rename(
        columns={"author": "auteur", "url_fiche": "fiche", "url_audio": "ecoute",
                 "description": "texte_fiche"}
    )  # fmt: skip
    cols = ["licence", "fiche", "auteur"]
    terrain = t[t["jeu"] == "inaturalist"].drop(columns="auteur")
    terrain = terrain.merge(
        inat[["numero", "ecoute", *cols]], on="numero", validate="one_to_one"
    ).assign(terrain=True, source="iNaturalist")
    terrain["numero"] = terrain["numero"].astype(int)
    zoo = t[t["jeu"] == "tierstimmenarchiv"].drop(columns=["auteur", "numero"])
    zoo = zoo.merge(
        tsa[["uid", "ecoute", "texte_fiche", *cols]], on="uid", validate="one_to_one"
    ).assign(terrain=False, source="Tierstimmenarchiv, Berlin")
    zoo["numero"] = zoo["uid"]
    t = pd.concat([terrain, zoo], ignore_index=True)
    t["auteur"] = [re.sub(r"\s*\(.*\)$", "", str(a)) for a in t["auteur"]]
    return t


def _numero(chemin: str) -> float:
    m = re.search(r"son(\d+)\.\w+$", str(chemin))
    return float(m.group(1)) if m else float("nan")


def nom_licence(code: str) -> str:
    """« cc-by-nc-sa » ou « CC BY-NC-SA, no commercial use » -> « CC BY-NC-SA »."""
    c = str(code).split(",")[0].strip().upper()
    return "CC0" if c.startswith("CC0") else c.replace("CC-", "CC ", 1)


def utilisables(t: pd.DataFrame, duree: float) -> pd.DataFrame:
    """Étape 1 de la règle, puis rangement par l'étape 2."""
    bons = (
        t["label_corrige"].ne("doublon")
        & ~t["label_corrige"].astype(str).str.endswith("_uncertain")
        & t["licence"].str.startswith("CC")
        & ~t["licence"].str.contains("ND")
        & t["duree_s"].ge(duree)
    )
    t = t[bons].copy()
    t["_zoo"] = ~t["terrain"].astype(bool)
    t["_confirme"] = t["qualite"].ne("research")
    t["_loin"] = [str(g).split("/")[0] not in PLATEAU for g in t["groupe"]]
    t["_n"] = [(0, int(n), "") if str(n).isdigit() else (1, 0, str(n)) for n in t["numero"]]
    t = t.sort_values(["_zoo", "_confirme", "_loin", "_n"], kind="stable")
    return t.drop(columns=["_zoo", "_confirme", "_loin", "_n"])


def choisir(t: pd.DataFrame, espece: str, n: int, duree: float, sauf=(), cri=None) -> pd.DataFrame:
    """Les `n` premiers sons de l'espèce selon la règle, un par auteur. `sauf` : numéros déjà
    pris ; `cri` : mot que la fiche doit contenir."""
    c = utilisables(t, duree)
    c = c[c["espece"].eq(espece) & ~c["numero"].isin(list(sauf))]
    if cri:
        c = c[c["sound"].fillna("").str.contains(cri)]
    c = c.drop_duplicates("auteur").head(n)
    if len(c) < n:
        raise ValueError(f"{espece} : {len(c)} sons pour {n} demandés")
    return c


# --- Image -----------------------------------------------------------------------------------


def spectrogramme(x: np.ndarray, sr: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(fréquences, instants, dB) ; fenêtre de Hann de 32 ms, pas de 8 ms, 0 à 10 kHz."""
    from scipy.signal import spectrogram

    n, pas = round(0.032 * sr), round(0.008 * sr)
    f, i, s = spectrogram(x, sr, window="hann", nperseg=n, noverlap=n - pas, mode="psd")
    k = f <= BANDE[1]
    return f[k], i, 10 * np.log10(s[k] + 1e-14)


def debut_choisi(x: np.ndarray, sr: int, duree: float, genre: str = "") -> float:
    """Étapes 3 et 4 de la règle : début (s) de l'extrait, le premier en cas d'égalité."""
    f, i, db = spectrogramme(x, sr)
    bas, haut = BANDES.get(genre, BANDE)
    k = (f >= bas) & (f <= haut)
    pas = i[1] - i[0]
    large = min(round(duree / pas), len(i))

    def moyenne(v: np.ndarray) -> np.ndarray:
        return np.round(np.convolve(v, np.ones(large) / large, "valid"), 9)

    if genre == "Alouatta":
        note = moyenne(10 * np.log10((10 ** (db[k] / 10)).sum(axis=0)))
    else:
        note = moyenne((db[k] > np.median(db[k], axis=1, keepdims=True) + SEUIL_DB).mean(axis=0))
        g = (f >= GRAVE[0]) & (f <= GRAVE[1])
        niveau = 10 * np.log10((10 ** (db[g] / 10)).sum(axis=0))
        bruit = moyenne((niveau > np.median(niveau) + SEUIL_DB).astype(float))
        note = np.where(bruit <= max(PART_GRAVE, bruit.min()), note, -np.inf)
    fin = max(len(x) / sr - duree, 0.0)
    return float(min(np.argmax(note) * pas, fin))


def extraire(ligne, duree: float) -> dict:
    import soundfile as sf

    x, sr = sf.read(ligne.chemin, dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    debut = debut_choisi(x, sr, duree, ligne.espece.split()[0])
    a = round(debut * sr)
    morceau = x[a : a + round(duree * sr)]
    return {**ligne._asdict(), "x": morceau, "sr": sr, "debut": debut, "duree": duree}


def dessiner(ax, e: dict, titre: str, dessous: str = "") -> None:
    f, i, db = spectrogramme(e["x"], e["sr"])
    # Fond médian de l'extrait en blanc, son le plus fort en noir : échelle propre à l'image
    bas, haut = np.median(db), np.quantile(db, 0.9995)
    ax.pcolormesh(i, f / 1000, db, cmap="gray_r", vmin=bas, vmax=haut, rasterized=True)
    if e["sr"] / 2 < BANDE[1]:  # fichier coupé plus bas que l'image
        ax.axhspan(e["sr"] / 2000, BANDE[1] / 1000, color="#dddddd", lw=0)
    for h in HENNISSEMENT:
        ax.axhline(h / 1000, color="#c04000", lw=0.8, ls="--")
    graduer(ax, e["duree"])
    ax.set_title(titre, fontsize=9, loc="left", pad=3)
    if dessous:
        ax.text(0, -0.2, dessous, transform=ax.transAxes, fontsize=7.5, va="top")


def graduer(ax, duree: float) -> None:
    n = int(duree)
    ax.set(xlim=(0, duree), ylim=(0, BANDE[1] / 1000))
    ax.set_xticks(range(n + 1), [*map(str, range(n)), f"{n} s"])
    ax.set_yticks([0, 2, 4, 6, 8, 10])
    ax.tick_params(labelsize=8, length=2)


def credit(e: dict) -> str:
    lieu = "terrain" if e["terrain"] else "zoo"
    texte = f"Fiche : {e['espece']}, {lieu}\n{e['auteur']}, {e['licence']}\n{e['source']}"
    alerte = fiche_lue(e)[1]
    return f"{texte}\n{alerte}" if alerte else texte


def fiche_lue(e: dict) -> tuple[str, str]:
    """(traduction, avertissement) du texte libre de la fiche ; vides si elle n'en a pas."""
    if not isinstance(e.get("texte_fiche"), str):
        return "", ""
    if e["numero"] not in FICHES_LUES:
        raise ValueError(f"{e['numero']} : lire la fiche, puis la traduire dans FICHES_LUES")
    return FICHES_LUES[e["numero"]]


def planche(extraits: list[dict], titres: list[str], sortie: Path, colonnes: int,
            credits: bool = True, schema: bool = False, note: str = "") -> None:  # fmt: skip
    """Grille d'images aux mêmes axes. `schema` : première case prise par le hennissement type ;
    `note` : texte de la première case vide."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    cases = len(extraits) + schema
    lignes = -(-cases // colonnes)
    haut = 2.15 if credits else 1.75
    fig, axes = plt.subplots(
        lignes, colonnes, figsize=(2.55 * colonnes, haut * lignes), squeeze=False,
        layout="constrained",
    )  # fmt: skip
    fig.get_layout_engine().set(h_pad=0.05, w_pad=0.04)
    plats = list(axes.flat)
    if schema:
        dessiner_schema(plats.pop(0))
    for ax, e, titre in zip(plats, extraits, titres, strict=False):
        dessiner(ax, e, titre, credit(e) if credits else "")
    for ax in plats[len(extraits) :]:
        ax.axis("off")
        ax.text(0, 0.95, note, transform=ax.transAxes, fontsize=8.5, va="top")
        note = ""
    for ligne in axes:
        ligne[0].set_ylabel("kHz", fontsize=8)
    fig.savefig(sortie, dpi=170, metadata={"Software": None})
    plt.close(fig)


def dessiner_schema(ax) -> None:
    """Hennissement dessiné d'après la définition publiée : ce n'est pas un enregistrement. Seules
    la durée, la bande et les trois modulations au moins sont publiées ; la hauteur et la place des
    traits à l'intérieur de la bande sont libres."""
    t = np.linspace(1.0, 2.6, 400)
    base = 0.9 + 0.22 * np.sin(2 * np.pi * (t - 1.0) / 0.4) - 0.1 * (t - 1)
    for k, gris in ((1, "0.1"), (2, "0.35"), (3, "0.55"), (4, "0.7")):
        ax.plot(t, k * base, color=gris, lw=1.8 - 0.25 * k)
    for h in HENNISSEMENT:
        ax.axhline(h / 1000, color="#c04000", lw=0.8, ls="--")
    ax.annotate("", (1.0, 6.0), (2.6, 6.0), arrowprops={"arrowstyle": "<->", "lw": 0.8})
    ax.text(1.8, 6.3, "0,4 à 3,5 s", ha="center", fontsize=8)
    ax.text(0.15, 7.9, "au moins 3 montées\nou descentes", fontsize=8)
    graduer(ax, DUREE)
    ax.set_title("a. DESSIN du hennissement", fontsize=9, loc="left", pad=3)
    ax.text(0, -0.2, "Pas un enregistrement.\nD'après Ordóñez-Gómez et al. 2019\n"
            "(atèle de Geoffroy)", transform=ax.transAxes, fontsize=7.5, va="top")  # fmt: skip


# --- Tables ----------------------------------------------------------------------------------


def virgule(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def ligne_source(nom: str, e: dict) -> str:
    cri = e["sound"] if isinstance(e["sound"], str) else "non dit"
    moment = f"{virgule(e['debut'])} à {virgule(e['debut'] + e['duree'])} s"
    etat = {"research": "confirmée", "needs_id": "à confirmer", "casual": "hors contrôle"}
    espece = etat.get(e["qualite"], "d'après l'archive")
    son = e["numero"] if e["terrain"] else "écouter"  # une fiche iNaturalist peut avoir deux sons
    return (
        f"| {nom} | *{e['espece']}* ({NOMS[e['espece']]}) | {espece} | {cri} | {e['auteur']} | "
        f"{e['licence']} | [{e['source']}]({e['fiche']}) | [{son}]({e['ecoute']}) | {moment} |"
    )


ENTETE = (
    "| image | espèce de la fiche | identification | cri nommé par la fiche | auteur | licence | "
    "fiche | son | moment montré |\n|---|---|---|---|---|---|---|---|---|"
)


def une_ligne(texte: str) -> str:
    """Un paragraphe = une ligne (règle du dépôt) ; un tableau garde ses lignes."""
    blocs = re.split(r"\n{2,}", texte.strip())
    return "\n\n".join(b if b.startswith("|") else " ".join(b.split("\n")) for b in blocs)


def ecrire(chemin: Path, texte: str) -> None:
    texte = une_ligne(texte)
    chemin.write_text(texte.rstrip() + "\n", encoding="utf-8", newline="\n")


def construire(sons: Path, sortie: Path = SORTIE) -> None:
    t = table_sons(sons)
    lettres = "abcdefghij"

    def lot(lignes: pd.DataFrame, duree: float = DUREE) -> list[dict]:
        return [extraire(r, duree) for r in lignes.itertuples(index=False)]

    kwatas = lot(choisir(t, KWATA, 6, DUREE))
    geof = "Ateles geoffroyi"
    autres = [
        choisir(t, geof, 1, DUREE),
        choisir(t, geof, 1, DUREE, cri="barking"),
        choisir(t, geof, 1, DUREE, cri="scream"),
    ]
    autres = lot(pd.concat(autres))
    sosies = lot(pd.concat([choisir(t, e, 1, DUREE) for e in SOSIES]))
    figures = {"1": kwatas, "2": autres, "3": sosies}
    planche(kwatas, [f"{x}. kwata" for x in lettres[:6]], sortie / "fig1-kwata.png", 3)
    titres = ["b. cri non précisé", "c. fiche : « barking »", "d. fiche : « scream »"]
    planche(autres, titres, sortie / "fig2-types-de-cris.png", 4, schema=True)
    titres = [f"{x}. {NOMS[e['espece']]}" for x, e in zip(lettres, sosies, strict=False)]
    planche(sosies, titres, sortie / "fig3-sosies.png", 4, note=SANS_SON)

    pris = [e["numero"] for lot_ in figures.values() for e in lot_]
    c = t[t["terrain"]]
    quiz = pd.concat([choisir(c, e, n, DUREE_QUIZ, sauf=pris) for e, n in QUIZ.items()])
    quiz = lot(quiz.sample(frac=1, random_state=GRAINE), DUREE_QUIZ)
    planche(quiz, [f"{k}" for k in range(1, 11)], sortie / "planche.png", 5, credits=False)

    texte = [ENTETE]
    for fig, es in figures.items():
        depart = 1 if fig == "2" else 0
        texte += [ligne_source(f"{fig}{x}", e) for x, e in zip(lettres[depart:], es, strict=False)]
    lues = [
        f"{fig}{x} : {fiche_lue(e)[0]}"
        for fig, es in figures.items()
        for x, e in zip(lettres[fig == "2" :], es, strict=False)
        if fiche_lue(e)[0]
    ]
    ecrire(sortie / "sources.md", SOURCES.format(table="\n".join(texte), lues=" ; ".join(lues)))
    liens = "\n".join(
        f"| {k} | [écouter]({e['ecoute']}) | {virgule(e['debut'])} à "
        f"{virgule(e['debut'] + e['duree'])} s | |"
        for k, e in enumerate(quiz, 1)
    )
    ecrire(sortie / "planche.md", PLANCHE.format(table=liens))
    lignes = "\n".join(ligne_source(str(k), e) for k, e in enumerate(quiz, 1))
    ecrire(
        sortie / "reponses.md",
        REPONSES.format(table=f"{ENTETE}\n{lignes}", communes=fiches_communes(quiz, figures)),
    )


def fiches_communes(quiz: list[dict], figures: dict[str, list[dict]]) -> str:
    """Dit quels numéros de la planche viennent d'une fiche déjà montrée dans le guide."""
    vues = {
        e["fiche"]: f"{fig}{x}"
        for fig, es in figures.items()
        for x, e in zip("abcdefghij"[fig == "2" :], es, strict=False)
    }
    return " ".join(
        f"Le n° {k} est un autre son de la même fiche que la figure {vues[e['fiche']]} : même "
        "auteur et même rencontre, ce n'est donc pas un exemple indépendant."
        for k, e in enumerate(quiz, 1)
        if e["fiche"] in vues
    )


def mettre_en_page(sortie: Path = SORTIE) -> int:
    """`guide.md` en PDF A4 par Edge sans fenêtre ; rend le nombre de pages. Les liens vers les
    fichiers voisins mènent au dépôt public : le PDF porterait sinon le chemin de ce poste."""
    html = page_html((sortie / "guide.md").read_text(encoding="utf-8"))
    for image in sortie.glob("fig*.png"):
        donnees = base64.b64encode(image.read_bytes()).decode()
        html = html.replace(f'src="{image.name}"', f'class="{image.stem}" '
                            f'src="data:image/png;base64,{donnees}"')  # fmt: skip
    with tempfile.TemporaryDirectory(prefix="guide_kwata_", ignore_cleanup_errors=True) as d:
        page, essai = Path(d) / "guide.html", Path(d) / "guide.pdf"
        page.write_text(html, encoding="utf-8")
        subprocess.run(
            [str(EDGE), "--headless", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
             "--disable-background-networking", f"--user-data-dir={Path(d) / 'profil'}",
             f"--print-to-pdf={essai}", page.as_uri()],
            check=True, timeout=300, capture_output=True,
        )  # fmt: skip
        (sortie / "guide.pdf").write_bytes(essai.read_bytes())
    return nombre_de_pages(sortie / "guide.pdf")


def page_html(texte: str) -> str:
    import markdown

    corps = markdown.markdown(texte, extensions=["tables"])
    # Adresse du dépôt public, et nom du fichier en toutes lettres pour qui lit sur papier
    lien = rf'<a href="{EN_LIGNE}\1">\2</a> (fichier \1)'
    corps = re.sub(r'<a href="(?!https?:)([^"]*)">(.*?)</a>', lien, corps)
    corps += f'<p><strong>Fichiers cités.</strong> <a href="{EN_LIGNE}">{EN_LIGNE}</a></p>'
    corps = re.sub(r"(?<=«) | (?=[»;:?!%])", "\u00a0", corps)  # jamais en début de ligne
    corps = re.sub(r"(?<=\d) (?=\d{3}\b)", "\u00a0", corps)  # 5 300 reste entier
    titre = "Reconnaître un kwata à l'oreille"
    return (
        f"<!doctype html><html lang=fr><meta charset=utf-8><title>{titre}</title>"
        f"<style>{STYLE}</style>{corps}"
    )


def nombre_de_pages(pdf: Path) -> int:
    return len(re.findall(rb"/Type\s*/Page\b", pdf.read_bytes()))


EN_LIGNE = (
    "https://github.com/Rumble-Paw-Patrol/Grenouille/blob/main/documentation/guides-ecoute/kwata/"
)
EDGE = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
STYLE = """
@page { size: A4; margin: 10mm 12mm }
body { font: 9.3pt/1.28 "Segoe UI", sans-serif; margin: 0; color: #111 }
h1 { font-size: 15pt; margin: 0 0 3pt } h2 { font-size: 11pt; margin: 6pt 0 2pt }
p, ul { margin: 2pt 0 } ul { padding-left: 14pt } a { color: inherit }
img { display: block; margin: 2pt auto; max-width: 100% }
img.fig1-kwata { width: 150mm } img.fig2-types-de-cris, img.fig3-sosies { width: 186mm }
h2:nth-of-type(2) { break-before: page } tr { break-inside: avoid }
table { border-collapse: collapse; width: 100%; font-size: 8.3pt; line-height: 1.2 }
td:last-child { min-width: 27mm }
td, th { border: .4pt solid #999; padding: 1.5pt 3pt; text-align: left; vertical-align: top }
"""
SANS_SON = (
    "Toucans et perroquets :\naucun son d'oiseau dans\nnos jeux, donc pas d'image.\n"
    "À écouter sur\nxeno-canto.org."
)
LIMITE = (
    "La fiche dit quel animal est quelque part dans le son. Elle ne dit pas à quel moment : aucun "
    "cri n'est daté, et personne du projet n'a écouté ces sons. L'extrait montré est choisi par un "
    "programme ; il peut contenir un autre animal ou une voix."
)
SOURCES = f"""# Sources des images du guide

Page écrite par `scripts/guides_ecoute/kwata.py`, ne pas la modifier à la main. Pour écouter un
extrait : ouvrir le lien de la colonne « son », puis aller au moment montré. N'ouvrir la fiche
qu'après avoir fait la planche : elle peut contenir un autre son que celui de l'image. Aucun son
n'est copié dans le dépôt.

{{table}}

**Ce que les fiches de Berlin ajoutent** (texte en allemand, traduit). {{lues}}.

**Limite.** {LIMITE} Un atèle de Geoffroy (*Ateles geoffroyi*) n'est pas un kwata : même genre,
autre espèce, d'Amérique centrale.

**Licences.** Chaque image est tirée du son et suit sa licence : citer l'auteur ; « NC », pas
d'usage commercial ; « SA », partage sous la même licence. Les sons « ND » (pas de version
modifiée) ont été écartés. Textes : <https://creativecommons.org/licenses/> ; l'archive de Berlin
est en version 3.0. iNaturalist (<https://www.inaturalist.org>) a été consulté le 03/12/2026.

**Règle de choix.** (1) L'espèce est nommée, le fichier n'est ni une copie ni une espèce douteuse,
la licence permet l'image, et le son dure au moins autant que l'extrait. (2) Dans l'ordre : le
terrain avant le zoo, une identification confirmée par la communauté du site, le plateau des
Guyanes, puis le plus petit numéro ; un seul son par auteur et par espèce. (3) Les moments où le
grave (60 à 250 Hz) monte nettement sont écartés : voix, vent, micro manipulé. (4) Reste l'extrait
le plus chargé dans la bande de l'animal : 300 à 5 300 Hz pour les atèles, 300 à 10 000 Hz pour
les autres ; pour le hurleur, l'extrait le plus fort entre 300 et 2 600 Hz (le haut vient de
l'article cité dans le guide ; le bas est notre choix, car l'article n'en donne pas). Les points 1
et 2 ont été fixés avant de voir les images. Le point 3, la bande par animal et le cas du
hurleur ont été ajoutés après un premier passage, qui montrait des insectes à la place du hurleur
et sans doute des voix humaines. Aucun son n'a été choisi ni retiré à la main.

**Image.** Le temps va de gauche à droite et la hauteur du son de bas en haut (fenêtre de 32 ms,
pas de 8 ms). Blanc : niveau médian de l'extrait ; noir : son le plus fort de l'extrait. Chaque
image a donc sa propre échelle de gris, et deux noirs ne se comparent pas. Gris uni en haut : le
fichier ne contient pas ces fréquences.
"""
PLANCHE = """# Dix extraits pour s'exercer

Page écrite par `scripts/guides_ecoute/kwata.py`, ne pas la modifier à la main. À faire après le
[guide](guide.md). Les réponses sont [à part](reponses.md).

Pour chaque numéro, écoutez le son au moment indiqué, regardez l'image, puis écrivez votre réponse
: **atèle**, **autre primate** (lequel ?) ou **je ne sais pas**. « Je ne sais pas » est une bonne
réponse quand on hésite. Les traits rouges sont à 300 et 5 300 Hz, la bande du hennissement.

![Dix images de sons numérotées, sans nom d'animal](planche.png)

| n° | son | moment | votre réponse |
|---|---|---|---|
{table}

Les liens mènent au fichier sonore seul, sans le nom de l'animal. N'ouvrez pas la fiche du son
avant d'avoir répondu.
"""
REPONSES = f"""# Réponses de la planche

Page écrite par `scripts/guides_ecoute/kwata.py`, ne pas la modifier à la main.

{{table}}

**Ces réponses sont celles des fiches, pas d'une écoute.** {LIMITE} Avant de noter quelqu'un avec
cette planche, la personne qui connaît l'espèce doit l'écouter et retirer les numéros où l'animal
ne s'entend pas.

**À vérifier en premier : les n° 2, 5 et 6.** Sur l'image, aucun cri net n'y apparaît dans la
bande de l'animal.

**Composition.** Deux kwatas, un atèle de Geoffroy et sept autres primates, pris par la même règle
que les images du guide (voir [les sources](sources.md)), parmi les sons de terrain d'iNaturalist
que le guide n'a pas utilisés ; l'ordre est tiré au hasard, graine {GRAINE}. Les deux kwatas
viennent d'auteurs déjà présents dans le guide : il n'y a que huit sons de terrain de l'espèce
dans nos jeux. {{communes}}

**Compter.** Répondre « atèle » pour l'atèle de Geoffroy est juste ici : rien de publié ne dit
comment le séparer du kwata à l'oreille. En Guyane, le kwata est le seul atèle. Dix extraits ne
mesurent pas une compétence : avec 8 bonnes réponses sur 10, le vrai taux peut aller de 44 à 97 %
(intervalle exact de Clopper et Pearson à 95 %).
"""


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--sons", type=Path, help="dossier des jeux publics téléchargés")
    p.add_argument("--sortie", type=Path, default=SORTIE)
    p.add_argument("--pdf", action="store_true", help="mettre guide.md en page")
    a = p.parse_args()
    if not (a.sons or a.pdf):
        p.error("donner --sons <dossier>, --pdf ou les deux")
    if a.sons:
        construire(a.sons, a.sortie)
    if a.pdf:
        print(f"guide.pdf : {mettre_en_page(a.sortie)} pages")


if __name__ == "__main__":
    main()
