"""Textes de la page du comparatif (`rapport.py`) : En bref, Réserves, Méthode.

Chaque chiffre cité vient de `rapport.chiffres` (préréglages « tout » et « propre ») ou du jeu
d'analyse ; rien n'est recopié à la main.
"""

from __future__ import annotations

import pandas as pd


def fr(x: float, d: int = 2) -> str:
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def nb(x: int) -> str:
    return f"{x:,}".replace(",", " ")


def verdict(b: dict) -> str:
    if b["lo"] > 0:
        return "Blancibird V0 devant"
    if b["hi"] < 0:
        return "BlanciNet devant"
    return "pas d’écart significatif"


def ligne(t: dict, niveau: str) -> str:
    cle = "fenêtres" if niveau == "fenêtres" else "extraits"
    b = t[f"boot {cle}"]
    d = t[f"AP V0 {cle}"] - t[f"AP BlanciNet {cle}"]
    return (
        f"AP {fr(t[f'AP V0 {cle}'])} pour Blancibird V0 contre {fr(t[f'AP BlanciNet {cle}'])} "
        f"pour BlanciNet, écart {fr(d)} [IC 95 % {fr(b['lo'])} ; {fr(b['hi'])}] : "
        f"<b>{verdict(b)}</b>"
    )


def lecture(texte: dict, faits: dict) -> str:
    """Ce qu'on en retient (écrit pour les chiffres du 02/12/2026 ; `rapport.py` refuse de
    publier si le sens de l'écart change, il faudrait alors réécrire ce texte)."""
    propre, plus, bio = texte["propre"], faits["plus"]["propre"], faits["plus"]["biophonia"]
    tv0 = fr(faits["tv0"])
    return f"""
<h3>Ce qu’on en retient</h3>
<ol>
<li><b>BlanciNet classe mieux les chants que Blancibird V0 sur un point d’écoute nouveau.</b>
Les deux séparent globalement chants et non-chants à peu près aussi bien (AUC
{fr(propre["AUC V0 fenêtres"])} contre {fr(propre["AUC BlanciNet fenêtres"])}), mais V0 met plus de
non-chants en tête : à son seuil ({tv0}), {nb(plus["négatifs V0 au-dessus"])} fenêtres sans chant
sur {nb(plus["négatifs"])} le déclenchent, contre {nb(plus["négatifs BlanciNet au-dessus"])} pour
BlanciNet à 0,5. C’est ce que l’AP, qui pèse la tête du classement, sanctionne.</li>
<li><b>BlanciNet a un angle mort</b> : {nb(plus["positifs BlanciNet sous 0,1"])} des
{nb(propre["positives"])} fenêtres chantées sont sous 0,1 chez lui (il ne les verra à aucun
seuil) ; V0 en laisse {nb(plus["positifs V0 sous son seuil"])} sous son seuil, BlanciNet
{nb(plus["positifs BlanciNet sous 0,5"])} sous 0,5. Ces chants manqués sont à écouter (section 3) :
ils disent ce que BlanciNet n’a pas appris.</li>
<li><b>Le piège de l’en-échantillon.</b> Noté par sa tête finale, V0 passerait devant (AP
{fr(plus["AP V0 final fenêtres"])} contre {fr(propre["AP BlanciNet fenêtres"])}) : ce chiffre ne
vaut rien, V0 a appris ces fenêtres. La chute de {fr(plus["AP V0 final fenêtres"])} à
{fr(propre["AP V0 fenêtres"])} quand on lui retire le point d’écoute est la vraie leçon : V0
apprend le micro autant que le chant. C’est l’objet de l’étude des encodeurs et des têtes qui
mènera à la V1.</li>
<li><b>Les deux détecteurs ne voient pas tout à fait la même chose</b> : ρ =
{fr(propre["ρ BlanciNet ≥ 0,1"])} là où BlanciNet note au moins 0,1. Les zones de
désaccord (section 2) sont des candidats naturels pour les prochaines écoutes.</li>
<li><b>Sur les seules vérifications de Biophonia</b> ({nb(bio["n"])} fenêtres,
{nb(bio["positives"])} chants), V0 fait {fr(bio["AP V0"])} contre {fr(bio["AP BlanciNet"])}
pour BlanciNet. Rien à en tirer : ces fenêtres ont été choisies parce que BlanciNet les notait
haut, et V0 les a apprises.</li>
</ol>
"""


def bref(texte: dict, faits: dict) -> str:
    tout, propre = texte["tout"], texte["propre"]
    return f"""
<p><b>Sur les données annotées, préréglage « Le plus propre »</b> ({nb(propre["fenêtres annotées"])}
fenêtres de 3 s tirées par le plan, dont {nb(propre["positives"])} avec un chant, sur
{nb(propre["points"])} points d’écoute) :</p>
<ul>
<li>par fenêtre : {ligne(propre, "fenêtres")} ;</li>
<li>par extrait de 30 s ({nb(propre["extraits"])} extraits, {nb(propre["positifs extraits"])} avec
un chant) : {ligne(propre, "extraits")}.</li>
</ul>
<p><b>Avec toutes les données</b> (préréglage « Tout », vérifications de Biophonia et files ciblées
comprises : {nb(tout["fenêtres annotées"])} fenêtres, {nb(tout["positives"])} chants) : par
fenêtre, {ligne(tout, "fenêtres")} ; par extrait, {ligne(tout, "extraits")}.</p>
<p><b>Accord général</b> : corrélation de rang ρ = {fr(tout["ρ BlanciNet ≥ 0,1"])} sur les
fenêtres que BlanciNet a notées au moins 0,1 ; ρ = {fr(tout["ρ avec sous 0,1"])} en comptant ses
fenêtres sous 0,1 ({nb(tout["fenêtres (accord général)"])} fenêtres en tout).</p>
{lecture(texte, faits)}
<p class="small muted">Blancibird V0 est noté ici <b>hors point d’écoute</b> : chaque fenêtre par
une tête de validation croisée qui n’a jamais entendu son micro. C’est l’estimation de ce que V0
ferait sur un point nouveau. Résultats indicatifs : nos annotations n’ont pas encore reçu le feu
vert des experts, et on ne sait pas sur quelles données BlanciNet a été entraîné.</p>
"""


RESERVES = [
    ("Annotations pas encore validées par les experts",
     "Le feu vert d’Élodie et Benoît sur les annotations n’est pas encore donné : tout chiffre "
     "sur les données annotées est indicatif.", "aucun (concerne toute la vérité terrain)"),
    ("Exports BlanciNet tronqués à 0,1",
     "Biophonia n’a exporté que les fenêtres notées 0,1 ou plus. Sous 0,1, toutes ses fenêtres "
     "sont à égalité (score 0) : on ne sait pas les classer entre elles. Pour un enregistrement "
     "exporté, une fenêtre absente est sûrement sous 0,1 ; pour un enregistrement absent d’un "
     "relevé traité, elle l’est seulement si Biophonia a traité tout le relevé.",
     "« BlanciNet sous 0,1 : sûr / supposé »"),
    ("Périmètre de BlanciNet",
     "BlanciNet n’a tourné que sur quatre relevés : Mataroni (relevé 3, janvier 2026), CDR "
     "(relevé 1, décembre 2025), Patawa Ouest (relevé 2) et RNRT (relevé 5, février 2026). "
     "Presque tous les chants annotés de ce périmètre sont à Mataroni : les AP disent surtout "
     "ce qui se passe à Mataroni.", "« Sites »"),
    ("Blancibird V0 a vu une partie de ces données",
     "Il n’y a pas encore de jeu gelé : V0 a été entraîné sur toutes les annotations, test_v1 "
     "compris, sur __N_BIO__ vérifications de Biophonia et sur des négatifs présumés tirés "
     "près des chants. Sa tête finale est donc en-échantillon sur ces fenêtres et sur leurs "
     "voisines. Par défaut, la page note chaque fenêtre avec la tête de validation croisée qui "
     "n’a jamais vu son point d’écoute : c’est équitable pour V0, et un peu pessimiste (chaque "
     "tête de fold n’a vu que 80 % des points).",
     "« Score de Blancibird V0 » et « Fenêtres vues par V0 à l’entraînement »"),
    ("On ne sait pas sur quoi BlanciNet a été entraîné",
     "Si Biophonia a entraîné BlanciNet sur des enregistrements de ces relevés, ses scores y "
     "sont eux aussi en-échantillon, et rien ne permet de le corriger ici.",
     "aucun (à demander à Biophonia)"),
    ("Vérifications de Biophonia",
     "Biophonia n’a écouté que des fenêtres que BlanciNet notait haut : elles ne disent rien de "
     "ses chants manqués, et comme vérité elles le flattent sur le rappel.",
     "« Vérité terrain : vérifications de Biophonia »"),
    ("Extraits de files ciblées",
     "Hors du tirage du plan (lot1, test_v1), des extraits viennent de files choisies sur un "
     "drapeau QC (muffled_douteux, coupes_programme…) ou sur un score : blancinet_ecartes a été "
     "tiré sur BlanciNet ≥ 0,5. Ils ne représentent pas le terrain.", "« Origine des extraits »"),
    ("Échantillon stratifié, non repondéré",
     "Le plan tire par strates (site, tranche horaire, pics doublés). Les métriques ne sont pas "
     "repondérées : l’AP dépend de la part de positifs de l’échantillon, bien plus forte que sur "
     "le terrain. Elle compare les deux détecteurs entre eux sur le même échantillon ; sa valeur "
     "absolue ne vaut pas pour le terrain.", "aucun"),
    ("Fenêtres et points dépendants",
     "Les fenêtres d’un même enregistrement, et les enregistrements d’un même micro, se "
     "ressemblent. Les intervalles de l’écart d’AP viennent d’un bootstrap par point d’écoute ; "
     "avec peu de points porteurs de chants, ils restent larges. Les intervalles de Wilson du "
     "tableau des seuils, qui supposent l’indépendance, sont trop étroits.", "aucun"),
    ("Scores non calibrés",
     "Ni la probabilité de V0 (régression logistique apprise avec 20 négatifs présumés par "
     "positif) ni le score de BlanciNet ne sont des probabilités de terrain. Comparer « 0,5 "
     "contre 0,5 » n’a pas de sens : la page compare par l’AP, et aux seuils au même rappel, à la "
     "même précision ou au même nombre de détections.", "seuils réglables"),
    ("Seuils lus sur les mêmes données",
     "Les seuils de V0 « au rappel » ou « à la précision de BlanciNet » sont choisis sur les "
     "fenêtres qu’ils évaluent : optimistes pour V0.", "aucun"),
    ("Fenêtres sans score de V0",
     "__SANS_V0__ fenêtres n’ont pas d’embedding BirdNET (enregistrements non encodés) : elles "
     "sortent de toutes les comparaisons.", "aucun"),
    ("Enregistrements écartés par le QC",
     "Étouffés, horloge douteuse, hors campagne… : gardés par défaut. Les dates d’horloge fausse "
     "décalent l’heure locale, donc le graphique par heure.", "« Enregistrements »"),
    ("Incertains", "Les fenêtres « blanci_uncertain » et les bords d’intervalles n’ont pas de "
     "vérité : écartées par défaut.", "« Incertains »"),
]  # fmt: skip


def reserves(texte: dict, faits: dict, g: pd.DataFrame, r: pd.DataFrame) -> str:
    n_bio = int(((g["entrainement"] != "") & g["verif_biophonia"].notna()).sum())
    rows = []
    for titre, corps, filtre in RESERVES:
        corps = corps.replace("__N_BIO__", nb(n_bio)).replace("__SANS_V0__", nb(faits["sans_v0"]))
        rows.append(f"<tr><td><b>{titre}</b></td><td>{corps}</td><td>{filtre}</td></tr>")
    return (
        "<div class='scroll'><table><tr><th>Réserve</th><th>Ce qu’elle change</th>"
        f"<th>Filtre</th></tr>{''.join(rows)}</table></div>"
    )


def methode(texte: dict, faits: dict) -> str:
    return f"""
<ul>
<li><b>Fenêtres</b> : grille de 3 s de BlanciNet (débuts 0, 3, 6… s). La grille BirdNET de V0 (3 s
au pas de 1,5 s) la contient : les deux détecteurs notent exactement le même son.
{nb(faits["fenetres"])} fenêtres : toutes celles des enregistrements exportés par BlanciNet
({nb(faits["avec_bn"])} avec un
score), plus les fenêtres annotées des enregistrements absents des exports dans un relevé
traité.</li>
<li><b>Vérité</b> : nos extraits tracés, fenêtre par fenêtre, par la règle de l’entraînement (une
fenêtre est un chant si un intervalle de chant certain la couvre assez ; faux amis et autres
taxons sont des négatifs ; incertains et bords à part) ; à défaut, la vérification de Biophonia.
Chant = blanci, blanci_chorus.</li>
<li><b>Score de V0</b> : probabilité de la régression logistique (sigmoïde du logit arrondi au
centième). « Hors point » : la tête de validation croisée (5 folds groupés par point d’écoute,
mêmes folds et même choix de C que l’entraînement de V0) dont le fold contient le point de la
fenêtre ; pour un point jamais vu à l’entraînement, la tête finale. Contrôle : sur les fenêtres
d’entraînement, ces scores redonnent les scores hors-fold, et ceux-ci l’AP enregistrée pour V0.</li>
<li><b>Score de BlanciNet</b> : celui des exports (au centième) ; 0 sous 0,1.</li>
<li><b>AP</b> : précision moyenne, définition de scikit-learn (somme des gains de rappel × précision
à chaque seuil, ex æquo groupés). <b>AUC</b> : aire sous la courbe ROC (Mann-Whitney, rangs moyens).
<b>Extrait</b> : maximum des scores de ses fenêtres ; chant si une de ses fenêtres en est un.</li>
<li><b>Écart d’AP</b> : bootstrap apparié par point d’écoute (on tire les points avec remise et on
garde toutes leurs fenêtres ; 500 tirages dans la page, {1000} dans le texte « En bref ») ;
intervalle aux quantiles 2,5 et 97,5 % ; p bilatéral = 2 × la plus petite part des tirages de part
et d’autre de 0.</li>
<li><b>ρ</b> : corrélation de Spearman (rangs moyens). <b>κ</b> : kappa de Cohen sur les décisions
aux deux seuils.</li>
<li><b>Seuil de V0 par défaut</b> : {fr(faits["tv0"])}, celui que l’entraînement de V0 a calibré en
validation croisée pour une précision de 0,5 par enregistrement. Seuil de BlanciNet par défaut :
0,5.</li>
</ul>
"""
