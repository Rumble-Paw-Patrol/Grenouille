"""Ce que ferait une personne avec l'application du paquet. Lancé par `essayer.py` avec le Python du
paquet : `scenario.py creer|analyser <paquet> <encodeur> <dossier de travail>`."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

F_E, DUREE_S = 48_000, 15


def fabriquer_les_sons(dossier: Path) -> None:
    """Douze sons : deux lieux, un sur deux avec trois notes entre 3 et 4 kHz sur du bruit."""
    import numpy as np
    import soundfile as sf

    rng = np.random.default_rng(1)
    t = np.arange(int(0.4 * F_E)) / F_E
    note = np.sin(2 * np.pi * (3000 * t + 1250 * t**2)) * np.hanning(len(t))
    for lieu in ("Crique", "Forêt"):
        (dossier / lieu / "M1").mkdir(parents=True)
        for i in range(6):
            x = 0.01 * rng.standard_normal(DUREE_S * F_E)
            if i % 2 == 0:
                for debut in (2, 6.5, 11):
                    a = int(debut * F_E)
                    x[a : a + len(note)] += 0.3 * note
            sf.write(dossier / lieu / "M1" / f"20300101_{i + 5:02d}0000.wav", x, F_E, "PCM_16")


def creer(encodeur: str, travail: Path) -> dict:
    from kit.core import detecteurs
    from kit.core.reglages import write_settings
    from kit.naturaliste import creation

    sons = [creation.SonCherche("Note qui monte", 2500, 4500)]
    projet = creation.creer(f"Essai {encodeur}", sons, -3)
    attendu = Path(os.environ["USERPROFILE"]) / "Projets acoustiques"
    assert projet.parent == attendu, projet
    # L'application prend le premier encodeur installé : ici, on en choisit un.
    write_settings(projet / detecteurs.CONFIG_NAME, {"pipeline.encoders": [encodeur]}, "essai")
    fabriquer_les_sons(travail / f"Sons {encodeur}")
    return {"fichiers_du_projet": sorted(p.name for p in projet.iterdir())}


def attendre(condition, quoi: str, delai_s: float = 600) -> None:
    fin = time.monotonic() + delai_s
    while not condition():
        if time.monotonic() > fin:
            raise SystemExit(f"trop long : {quoi}")
        time.sleep(0.5)


def analyser(encodeur: str, travail: Path) -> dict:
    from kit.naturaliste import analyse, donnees, dossiers, ecoute, entrainement, modeles
    from kit.naturaliste.projet import ouvrir

    dossier = Path(os.environ["KIT_DETECTEUR"])
    projet = ouvrir(dossier)
    code = projet.cibles[0].code

    def analyser_dossier(sons: Path) -> dict:
        dossiers.lancer_bilan(projet, sons)
        attendre(lambda: not ((x := dossiers.lecture(projet)) and x.en_cours), "lecture")
        assert dossiers.lecture(projet) is None, dossiers.lecture(projet).erreur
        b = dossiers.bilan(projet)
        analyse.lancer(projet, b)
        attendre(lambda: not analyse.analyses(projet)[0].en_cours, "analyse")
        a = analyse.analyses(projet)[0]
        assert a.etat == analyse.FINIE, (a.etat, a.erreur)
        return {"trouves": b.trouves, "analyses": b.a_analyser}

    premiere = analyser_dossier(travail / f"Sons {encodeur}")
    assert premiere == {"trouves": 12, "analyses": 12}, premiere

    # Écouter : la bonne réponse est connue, les sons sont fabriqués.
    vue = donnees.charger(projet, code)
    ecoutes = 0
    for r in vue.enregistrements.itertuples():
        heure = int(ecoute.chemin(projet, r.id).stem.split("_")[1][:2])
        present = heure % 2 == 1  # `fabriquer_les_sons` : 5 h, 7 h et 9 h
        assert ecoute.son(projet, r.id, 0.0, DUREE_S)
        passage = {"id": r.id, "objectif": "parcourir", "debut_s": 0.0, "fin_s": float(DUREE_S)}
        dit = {code: "entendu" if present else "rien"}
        ecoute.repondre(projet, passage, dit, "Zoé", (2.0, 11.4) if present else None)
        ecoutes += 1

    entrainement.entrainer(projet, code)
    attendre(lambda: not _calcul_en_cours(projet), "entraînement")
    modele = modeles.lister(projet, code)[0]
    if modeles.en_service(projet, code) is None:
        entrainement.mettre_en_service(projet, modele, "Zoé")
    entrainement.passer(projet, modele)
    attendre(lambda: not _calcul_en_cours(projet), "passage du modèle")
    vue = donnees.charger(projet, code)
    notes = int(vue.enregistrements["note"].notna().sum())
    assert notes == 12, notes
    return {"premiere_analyse": premiere, "ecoutes": ecoutes, "modele": modele.nom,
            "encodeur": modele.encodeur, "enregistrements_notes": notes,
            "ecran": afficher()}  # fmt: skip


def _calcul_en_cours(projet) -> bool:
    from kit.application import calculs
    from kit.application.donnees import jobs_folder
    from kit.naturaliste.entrainement import GENRE

    etat = calculs.status(jobs_folder(projet.cfg), GENRE)
    return etat is not None and etat.state == calculs.RUNNING


def afficher() -> str:
    """Joue la page entière, comme un navigateur ; ses erreurs feraient échouer l'essai."""
    from streamlit.testing.v1 import AppTest

    import kit.naturaliste

    app = Path(kit.naturaliste.__file__).with_name("app.py")
    page = AppTest.from_file(app, default_timeout=300)
    page.run()
    assert not page.exception, page.exception
    return "sans erreur"


def tout_vient_du_paquet(paquet: Path) -> int:
    """Aucun module chargé d'ailleurs : ni du dépôt, ni d'un autre Python."""
    ailleurs, vus = [], 0
    for nom, module in list(sys.modules.items()):
        fichier = getattr(module, "__file__", None)
        if fichier and nom not in ("__main__", "__mp_main__"):
            vus += 1
            if not Path(fichier).resolve().is_relative_to(paquet):
                ailleurs.append(f"{nom} : {fichier}")
    assert not ailleurs, ailleurs[:5]
    return vus


def main() -> None:
    etape, paquet, encodeur, travail = sys.argv[1], *map(str, sys.argv[2:5])
    paquet, travail = Path(paquet).resolve(), Path(travail)
    sys.path.insert(1, str(paquet / "moteur"))
    import demarrer

    os.environ.update(demarrer.preparer())
    if etape == "creer":
        dit = creer(encodeur, travail)
    else:
        nom = f"Essai_{encodeur}"
        os.environ["KIT_DETECTEUR"] = str(Path(os.environ["KIT_PROJETS"]) / nom)
        dit = analyser(encodeur, travail)
        dit["modules_charges"] = tout_vient_du_paquet(paquet)
    print("RESULTAT" + json.dumps(dit, ensure_ascii=False))


if __name__ == "__main__":
    main()
