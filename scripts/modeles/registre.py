"""Registre des modèles : contrôle `documentation/modeles/registre.yaml` et en écrit la lecture
humaine, `documentation/modeles/README.md` (tableau de comparaison sur test_v1, puis une fiche
par version).

Contrôles : identifiants uniques, parent connu, champs obligatoires présents, chaque évaluation
dit si elle est valide (et pourquoi pas sinon), jeux d'évaluation connus ou décrits en clair.
Le README est réécrit à chaque appel : ne jamais l'éditer à la main, éditer le YAML.

    uv run python scripts/modeles/registre.py
"""

from __future__ import annotations

from pathlib import Path

from kit.core.config import read_yaml

RACINE = Path(__file__).resolve().parents[2]
REGISTRE = RACINE / "documentation" / "modeles" / "registre.yaml"
README = REGISTRE.with_name("README.md")
OBLIGATOIRES = ("id", "nom", "statut", "date", "resume", "encodeur", "tete", "entrainement",
                "seuil", "artefacts", "evaluations")  # fmt: skip


def _phrases(items: list, ou: str) -> None:
    """Une puce de liste doit rester une phrase : « clé : valeur » non cité devient un dict."""
    for x in items:
        if not isinstance(x, str):
            raise SystemExit(f"{ou} : puce lue comme {type(x).__name__}, citer la phrase : {x}")


def controler(reg: dict) -> None:
    ids = [m["id"] for m in reg["modeles"]]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"identifiants en double : {ids}")
    for m in reg["modeles"]:
        manque = [k for k in OBLIGATOIRES if k not in m]
        if manque:
            raise SystemExit(f"{m.get('id')} : champs manquants {manque}")
        if m.get("parent") and m["parent"] not in ids:
            raise SystemExit(f"{m['id']} : parent inconnu {m['parent']}")
        for cle in ("particularites",):
            _phrases(m.get(cle, []), f"{m['id']}.{cle}")
        _phrases(m["entrainement"].get("details", []), f"{m['id']}.details")
        for ev in m["evaluations"]:
            if "valide" not in ev:
                raise SystemExit(f"{m['id']} : évaluation sans « valide » ({ev.get('jeu')})")
            if ev["valide"] is False and not ev.get("raison"):
                raise SystemExit(f"{m['id']} : évaluation non valide sans raison ({ev['jeu']})")


def nombre(x, d: int = 2) -> str:
    if x is None or x == "":
        return "—"
    if isinstance(x, float):
        return f"{x:.{d}f}".replace(".", ",").replace("-", "−")
    if isinstance(x, int):
        return f"{x:,}".replace(",", " ")
    return str(x)


def evaluation(m: dict, jeu: str):
    for ev in m["evaluations"]:
        if ev["jeu"] == jeu and ev["valide"] is True:
            return ev
    return None


def tableau_comparaison(reg: dict) -> list[str]:
    lignes = [
        "| Modèle | Statut | Entraînement | AP test_v1 | AP niveau 1 | AP niveau 3 | Alarmes RNRT au seuil | AP périmètre BlanciNet | AP BlanciNet, mêmes fenêtres |",  # noqa: E501
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for m in reg["modeles"]:
        t, p = evaluation(m, "test_v1"), evaluation(m, "test_v1_perimetre_blancinet")
        niv = (t or {}).get("par_niveau", {})
        bn = (p or {}).get("comparaison_blancinet", {})
        e = m["entrainement"]
        lignes.append(
            f"| {m['nom']} | {m['statut']} | {e['jeu']}, {nombre(e['fenetres'])} fenêtres, "
            f"{nombre(e['positives'])} chants | {nombre((t or {}).get('metriques', {}).get('ap'))} "
            f"| {nombre(niv.get('niveau1', {}).get('ap'))} | {nombre(niv.get('niveau3', {}).get('ap'))} "  # noqa: E501
            f"| {nombre(niv.get('niveau2', {}).get('fausses_alarmes_au_seuil'))} "
            f"| {nombre((p or {}).get('metriques', {}).get('ap'))} | {nombre(bn.get('ap'))} |"
        )
    return lignes


def liste(d: dict, retrait: str = "") -> list[str]:
    out = []
    for k, v in d.items():
        if isinstance(v, dict):
            out.append(f"{retrait}- **{k}** :")
            out += liste(v, retrait + "  ")
        elif isinstance(v, list) and v and not all(isinstance(x, (int, float)) for x in v):
            out.append(f"{retrait}- **{k}** :")
            out += [f"{retrait}  - {x}" for x in v]
        else:
            if isinstance(v, list):
                v = "[" + " ; ".join(nombre(x, 3) for x in v) + "]"
            out.append(f"{retrait}- **{k}** : {nombre(v, 3)}")
    return out


def fiche(m: dict) -> list[str]:
    out = [f"## {m['nom']} (`{m['id']}`)", ""]
    out.append(f"**{m['statut']}** — {m['date']} — parent : {m.get('parent') or 'aucun'}")
    out += ["", " ".join(m["resume"].split()), ""]
    for titre, cle in (("Encodeur", "encodeur"), ("Tête", "tete"), ("Entraînement", "entrainement"),
                       ("Seuil", "seuil"), ("Artefacts", "artefacts")):  # fmt: skip
        out += [f"### {titre}", "", *liste(m[cle]), ""]
    if m.get("particularites"):
        out += ["### Particularités", "", *[f"- {p}" for p in m["particularites"]], ""]
    out += ["### Évaluations", ""]
    for ev in m["evaluations"]:
        etat = "valide" if ev["valide"] is True else f"**non valide** : {ev.get('raison')}"
        out.append(f"- **{ev['jeu']}** — {ev.get('protocole', '')} — {etat} — {ev.get('date', '')}"
                   + (f", commit `{ev['commit']}`" if ev.get("commit") else ""))  # fmt: skip
        reste = {k: v for k, v in ev.items()
                 if k in ("metriques", "par_niveau", "comparaison_blancinet")}  # fmt: skip
        out += liste(reste, "  ")
    return out + [""]


def main() -> None:
    reg = read_yaml(REGISTRE)
    controler(reg)
    out = [
        "# Registre des modèles",
        "",
        "Fichier généré par `uv run python scripts/modeles/registre.py` depuis [registre.yaml](registre.yaml) : ne pas l'éditer à la main. Une fiche par version, jamais effacée ; une évaluation non valide (le modèle avait vu le jeu) reste notée avec sa raison.",  # noqa: E501
        "",
        "Les modèles des tirs, de la pluie et du kwata ont leurs propres fiches : [projets/README.md](projets/README.md).",  # noqa: E501
        "",
        "## Comparaison sur le jeu de test",
        "",
        "Comparaison détaillée (fenêtres de 3 s, extraits de 30 s, enregistrements de 2 min, fenêtres natives, fausses alarmes à RNRT à rappel égal) : [comparaison.md](comparaison.md), générée par `uv run python scripts/modeles/comparer.py`. Résumé ci-dessous.",  # noqa: E501
        "",
        "Évaluations valides seulement. test_v1 : tiré au hasard sur des points jamais vus (niveau 1 : nouveaux points de sites connus ; niveau 2 : RNRT, sans A. blanci, d'où les alarmes ; niveau 3 : stations 2023-2024). Périmètre BlanciNet : niveaux 1 et 2 dans les relevés qu'il a traités, 87 fenêtres chantées sur 2 micros seulement. AP par fenêtre de 3 s.",  # noqa: E501
        "",
        *tableau_comparaison(reg),
        "",
        "## Jeux d'évaluation",
        "",
        *[f"- **{k}** : {' '.join(v['description'].split())}" for k, v in reg["jeux"].items()],
        "",
    ]
    for m in reg["modeles"]:
        out += fiche(m)
    out += ["## Références externes", ""]
    for r in reg.get("references_externes", []):
        _phrases(r.get("reserves", []), f"{r['id']}.reserves")
        out += [f"### {r['nom']}", "", " ".join(r["description"].split()), ""]
        out += [f"- {x}" for x in r.get("reserves", [])] + [""]
        for ev in r["evaluations"]:
            out.append(f"- **{ev['jeu']}** — valide : {ev['valide']} — {ev.get('date', '')}")
            out += liste({"metriques": ev["metriques"]}, "  ")
        out.append("")
    if reg.get("corrections"):
        out += ["## Corrections", "", *[f"- {c}" for c in reg["corrections"]], ""]
    README.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(f"écrit : {README} ({len(reg['modeles'])} modèles)")


if __name__ == "__main__":
    main()
