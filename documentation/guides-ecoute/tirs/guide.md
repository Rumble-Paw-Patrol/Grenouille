# Reconnaître un coup de feu à l'écoute

Pour les 160 extraits de la file des tirs. Ce guide résume le protocole d'écoute (`protocole.md`, dépôt interne), qui fait foi. Ensuite, [dix extraits pour s'entraîner](planche.md) (fichier `planche.md`), puis, avant d'ouvrir la file, [les formes qui trompent Perch dans nos forêts](../pieges/guide.md) (fichier `../pieges/guide.md`). **La file peut ne contenir aucun tir** : ne rien trouver est un résultat.

## À quoi ressemble un tir

Dans ces images, le temps va de gauche à droite, le grave est en bas, et le plus noir est le plus fort. Flèche : le moment le plus fort. Pour entendre T1 (disque des jeux branché) : `uv run --no-sync python scripts/guides_ecoute/tirs.py ecouter T1`.

![Huit tirs : savane à 10, 50, 150 et 350 mètres, Vietnam, puis Belize fort, moyen et faible](tirs.png)

*T1 à T4 : fusil de chasse en savane, à distance connue (Wirén et Nordenram 2025). T5 : forêt du Vietnam (Vu et al. 2024). T6 à T8 : forêt du Belize (Katsis et al. 2022), distance inconnue, rien au-dessus de 4 kHz. Tous sous licence CC BY 4.0. [Sources](sources.md).*

- **L'attaque, toujours nécessaire.** Le son passe d'un coup du calme au fort : un trait vertical. Il est net de près ; de loin, il est plus grave et adouci, et dans le bruit il ressort à peine (T8). Une attaque peu nette reste une attaque. Sans aucune attaque, ce n'est pas un tir.
- **La queue.** Le noir s'éteint peu à peu, en une seconde environ ; l'aigu disparaît le premier, le grave traîne.
- **De près (T1, T2)**, le trait monte jusqu'en haut : le tir claque, puis roule. **De loin (T4)**, l'aigu faiblit et il reste surtout du grave : un « boum » sourd et court. T7, à distance inconnue, n'a presque que du grave et se voit à peine.
- **Plusieurs attaques.** T4 en montre deux de même force : deux intervalles. Un retour plus faible et plus grave est un écho : on ne le trace pas à part.

## Sous la pluie

![Le tir T5 mêlé à la même averse, à 20, 10 et 0 décibels au-dessus d'elle](pluie.png)

*Montage fait par ordinateur : le tir T5 et une forte pluie d'Amazonie brésilienne (Metcalf et al. 2020), tous deux CC BY 4.0. L'écart est celui des 20 millisecondes les plus fortes du tir, entre 50 et 2 000 Hz. Une vraie pluie change aussi le son du tir en route : ces images ne le montrent pas.*

La pluie cache d'abord la queue, puis l'attaque. À 10 dB (P2), il reste un trait grave et court ; à 0 dB (P3), on ne voit plus rien. Quand la pluie gêne, écrivez « pluie » en commentaire **de l'extrait**. N'y écrivez jamais « pas de pluie », que le poste lit comme « pluie », ni « ? », « dans le sac » ou « à supprimer », qui écarteraient l'enregistrement pour *A. blanci*.

## Ce qui trompe

| Ce qu'on entend | Ce qui le distingue d'un tir | Code |
|---|---|---|
| Tonnerre (S1) | roule longtemps, très grave, mais peut partir d'un coup : le cas le plus dur | `tonnerre` |
| Pétard, artifice (S4, S5) | sifflement, crépitement, chapelet ; pour un pétard seul, voir plus bas | `detonation` |
| Branche qui casse (pas d'image) | craquement et feuillage, étalés sur une à plusieurs secondes | `branche` |
| Pic (pas d'image) | série rapide et régulière, ou double coup, sans queue ; S6 en donne une idée | `pic` |
| Porte, marteau (S6) | attaque nette, pas de queue | `claquement` |
| Goutte (S7), insecte | clic très bref, qui monte jusqu'en haut | `gouttes`, `insecte` |
| Moteur, aéronef (S8, S9) | son continu, sans attaque | `moteur`, `aeronef` |
| Équipe près du micro | chocs irréguliers, froissements, voix | `equipe` |
| Vent, défaut d'un micro | souffle et chocs graves ; clics d'un seul micro | `vent`, `artefact` |

Autres codes : `fruit`, `animal`, `oiseau_mecanique`, `machette`, `anoure`, `autre`.

![Neuf sons qui ne sont pas des tirs, du tonnerre à l'hélicoptère](sosies.png)

*S1, S5 à S9 : ESC-50 (Piczak 2015), CC BY-NC 3.0, prises rapprochées ; auteurs dans les [sources](sources.md). S2 : Wirén et Nordenram 2025, extrait d'un long enregistrement d'orage et de pluie ; ses auteurs ne disent pas s'il contient du tonnerre. S3 : Katsis et al. 2022. S4 : Villame et Guirnaldo 2024. Ces trois-là sont sous CC BY 4.0.*

**Un pétard seul ressemble à un tir (S4)**, avec attaque et queue. Si une détonation isolée peut être un pétard : `coup de feu douteux`, commentaire `detonation`. S3 a une attaque et une queue courte, mais ses auteurs le classent « sans tir » : l'image seule ne suffit pas.

## Que faire, et que faire dans le doute

1. **Au casque**, sans le filtre « Bande seule », sur la piste que la file impose. Volume modéré d'abord : un tir proche est fort.
2. **Écoutez tout l'extrait.** Regardez d'abord tout le spectre, puis de 0 à 4 kHz pour voir la queue.
3. **Décidez :**

| Lisez de haut en bas, et arrêtez-vous à la première ligne qui convient | Étiquette |
|---|---|
| Aucune attaque, même adoucie ou presque noyée dans le bruit ; si vous hésitez, lisez la suite | pas un tir ; « faux ami » s'il trompe |
| Une attaque, mais vous reconnaissez un son du tableau ci-dessus (clics, tonnerre…) | « faux ami » et son code |
| Une attaque, nette ou adoucie ; le reste va avec un tir ; aucun signe de pétard | `coup de feu` |
| Une attaque, mais un signe manque ou contredit ; ou un pétard seul est possible | `coup de feu douteux` |

4. **Vous hésitez encore après avoir réécouté ? `coup de feu douteux`.** C'est une vraie réponse : une deuxième personne réécoutera ces extraits, et l'estimation se fait avec et sans eux. N'écrivez pas « coup de feu ? » : le poste enlève le « ? » et compterait un tir sûr. Deux détonations ne rendent pas sûr un son douteux.
5. **Tracez** un intervalle par détonation, de l'attaque à la fin de la queue, 1,5 s au plus. Un faux ami se trace aussi : étiquette « faux ami », et un seul code en commentaire **de l'intervalle**. Qualité : A, attaque et queue nettes ; B, sourd mais sûr ; C, à peine audible. **Tracez aussi chaque *A. blanci* entendu** : sinon l'extrait compterait comme « sans *A. blanci* ».
6. **Dans l'ordre, sans rien sauter.** Décidez avant de commencer où vous vous arrêterez (50, 100 ou 160 extraits). N'ouvrez ni `tirage.csv` ni « Informations sur cette file d'écoute », qui influenceraient votre réponse.

**Limites.** Les étiquettes de ces images sont celles des auteurs des jeux : nous ne les avons pas réécoutées. Aucun son ne vient de Guyane ni de nos enregistreurs ; vos tirs peuvent sonner autrement. Lieu et date d'un tir entendu restent entre nous et l'ONF.
