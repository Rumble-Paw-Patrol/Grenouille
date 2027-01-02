# Trois enregistrements d'une espèce : des templates, ou Perch ?

Écrit le 1er janvier 2027, en autonomie. Règles fixées avant les mesures : [PROTOCOLE.md](PROTOCOLE.md). Personne n'a écouté les sons pour cette étude.

## En bref

- **Le témoin par templates fait moins bien que Perch 2.0 utilisé sans aucun exemple.** À huit templates, sa précision moyenne (AP) est de 0,49 contre 0,78 sur les atèles, et de 0,42 contre 0,77 sur les tirs. Il n'est donc pas proposé comme détecteur.
- **À huit exemples, les mêmes pour les deux, la logistique sur Perch est devant (+0,16 dans les deux cas), mais l'écart n'est pas démontré** après correction (p = 0,15). À vingt exemples, l'écart est du même ordre ou plus grand (+0,19 sur les atèles, +0,16 sur les tirs) et son intervalle exclut zéro. Ce second résultat décrit seulement : il ne fait pas partie des comparaisons prévues pour décider, et il n'est pas corrigé.
- **Ajouter des templates n'aide presque pas** : de 1 à 20, l'AP passe de 0,48 à 0,53 sur les atèles et de 0,42 à 0,44 sur les tirs. La logistique, elle, passe de 0,57 à 0,72 et de 0,38 à 0,60.
- **Le choix des exemples compte beaucoup quand on en a peu** : avec un seul template, huit tirages sur dix donnent une AP entre 0,38 et 0,56 sur les atèles, entre 0,29 et 0,55 sur les tirs.
- **Le seuil ne se transporte pas d'un jeu à l'autre.** Un réglage prévu pour 10 % de fausses alarmes en donne de 1 à 38 % avec huit templates, et de 0 à 73 % avec Perch.

Les jeux sont publics, aucun ne vient de nos sites. Rien ici ne donne un nombre de fausses alarmes par jour en Guyane.

## Méthode

Un template est un morceau de spectrogramme (1 s pour un atèle, 0,4 s pour un tir). Le score d'un son est sa plus forte corrélation avec un template, à tous les instants et, pour les atèles, à ± 188 Hz près. Le programme n'utilise que numpy et scipy.

| Cible | Sons jugés | Positifs | Templates |
|---|---|---|---|
| Atèles | 202 | 85, sur 51 points | iNaturalist jugé avec des templates de zoo, puis l'inverse |
| Tirs | 3 866 tirés de 11 452 | 1 088 | chaque jeu jugé avec des templates des trois autres |

Les positifs sont comptés sur la dernière version de chaque écoute, intervalles encore valables, douteux exclus. L'AP vaut 1 si tous les positifs sont classés devant, et la part de positifs au hasard : 0,41 pour les atèles, 0,14 pour les tirs. Les AP des deux cibles ne se comparent donc pas entre elles. Les templates sont tirés au hasard 30 fois pour les atèles et 20 fois pour les tirs. L'intervalle à 95 % vient de 1 000 tirages avec remise des points, qui tirent aussi le choix des templates. La savane compte pour cinq points : deux séances de tir et trois dates d'orage. Pour les tirs, il repose sur 962 tirages : dans les 38 autres, un jeu n'avait plus que des tirs ou que des sons sans tir, et l'AP n'y a pas de sens.

## Résultats

![AP selon le nombre d'exemples](figures/ap.png)

Les barres montrent l'étendue de huit tirages d'exemples sur dix.

| AP, jeu tenu à l'écart | Atèles : 1 | 3 | 8 | 20 | Tirs : 1 | 3 | 8 | 20 |
|---|---|---|---|---|---|---|---|---|
| Templates | 0,48 | 0,49 | 0,49 | 0,53 | 0,42 | 0,43 | 0,42 | 0,44 |
| Ressemblance selon Perch, mêmes exemples | 0,57 | 0,59 | 0,59 | 0,62 | 0,41 | 0,55 | 0,58 | 0,57 |
| Logistique sur Perch, mêmes exemples | 0,57 | 0,62 | 0,65 | 0,72 | 0,38 | 0,54 | 0,58 | 0,60 |
| Perch sans exemple | 0,78 | | | | 0,77 | | | |
| Logistique, tous les exemples | 0,80 | | | | 0,57 | | | |

Les zoos n'ont que 18 positifs : « 20 » y veut dire 18, en un seul tirage.

**Les quatre comparaisons qui décident, à huit templates :**

| Templates contre | Cible | Écart d'AP [95 %] | p corrigée (Holm) | Verdict |
|---|---|---|---|---|
| Perch sans exemple | atèles | −0,29 [−0,43 ; −0,11] | 0,012 | moins bien |
| Perch sans exemple | tirs | −0,35 [−0,41 ; −0,22] | 0,008 | moins bien |
| logistique, mêmes exemples | atèles | −0,16 [−0,30 ; 0,02] | 0,15 | pas d'écart démontré |
| logistique, mêmes exemples | tirs | −0,16 [−0,26 ; 0,01] | 0,15 | pas d'écart démontré |

- **À vingt exemples, la logistique se détache davantage.** L'écart des templates est de −0,19 [−0,30 ; −0,07] sur les atèles (p = 0,006) et de −0,16 [−0,25 ; −0,03] sur les tirs (p = 0,017). Ces p ne sont pas corrigées et ces comparaisons ne décidaient pas : elles décrivent. Sur les atèles, « vingt » vaut 18 exemples et un seul tirage quand ils viennent des zoos.
- **Atèles : les templates dépassent à peine le hasard.** À trois templates, l'écart au hasard est de +0,08 [−0,02 ; 0,22] ; il n'est net qu'à vingt (+0,12 [0,05 ; 0,23]). Sur les huit *A. paniscus* de terrain, aucune méthode à trois exemples de zoo ne s'écarte nettement du hasard (chance de les classer devant un autre primate : 0,56 pour les templates, 0,63 pour la ressemblance selon Perch, 0,56 pour la logistique). Perch sans exemple fait 0,90.
- **Ce chiffre de Perch est optimiste sur les atèles** : il a sans doute appris ces enregistrements mêmes, avec leur nom d'espèce.
- **Tirs : ils dépassent nettement le hasard** (+0,30 [0,12 ; 0,43] à trois templates), surtout grâce au Vietnam (0,87). Albufera reste proche du hasard (0,29 pour 0,24).

**Variantes, décrites seulement.** Elles ont été regardées sur les mêmes données, donc leur gain est optimiste.

- Garder le fond de l'enregistreur aide les tirs : 0,59 au lieu de 0,42 à huit templates (+0,17 [0,08 ; 0,28]), autant que la logistique avec les mêmes exemples. Cela reste sous Perch sans exemple (−0,17 [−0,25 ; −0,06]). Sur les atèles, rien ne change. Notre choix de retirer le fond était donc mauvais pour les tirs.
- Un template de 2 s semble mieux convenir aux atèles que 1 s (0,57 contre 0,49 à huit templates), sans que l'écart soit démontré (+0,08 [−0,05 ; 0,19]).
- Prendre la moyenne des templates, ou ne garder que les sources fortes, ne change rien de net.

## Ce que fausse l'absence de cris datés

Aucune fiche d'atèle ne dit quand l'animal crie. Le template est donc la seconde la plus forte du fichier entre 300 et 5 300 Hz. Ce peut être un oiseau, une voix ou un choc.

- Le résultat est sans doute un plancher. Passos et al. 2026 ont trouvé 59 % des cris avec huit templates par type de cri, pris sur des cris connus. Notre résultat ne contredit pas le leur : ni les templates ni la mesure ne sont les mêmes.
- Cela pénalise aussi la ressemblance selon Perch et la logistique, qui reçoivent la fenêtre de 5 s du même instant. Une fenêtre de 5 s a toutefois plus de chances de contenir le cri qu'un morceau de 1 s : la comparaison est donc un peu sévère pour les templates.
- Dans 22 fichiers d'iNaturalist sur 67, la seconde la plus forte dépasse le fond de moins de 12 dB : le template y est surtout du bruit. Écarter ces fichiers n'a pourtant rien changé de net.
- Découper là où Perch est le plus sûr d'entendre un atèle n'a pas aidé non plus (0,46 contre 0,49). Cela ne remplace pas une oreille.

## Les sons d'archive répétés

Dix extraits montés du Tierstimmenarchiv ont leur bande d'origine dans le jeu. Un template tiré d'un extrait ressemble à sa propre bande à 0,59 à 0,99, et aux huit autres à 0,47 en moyenne, 0,69 au plus. Six de ces extraits sont des capucins, des saïmiris et un saki, quatre seulement des atèles : l'essai montre ce que vaut une copie, pas ce qu'elle aurait changé aux résultats. Ici, elle n'aurait rien ajouté de cette façon, car extraits et bandes sont du même jeu et le jeu jugé ne fournit aucun template. Le danger existe quand on valide à l'intérieur d'un seul jeu, ou quand on cherche dans ses propres archives. Les extraits sont tout de même retirés ; aucune corrélation d'au moins 0,95 n'a été trouvée entre un template et un son jugé.

**Ce seuil de 0,95 ne suffit pas à repérer une copie** : trois sur dix seulement l'atteignent. Comparer les bandes entre elles marche mieux, car neuf extraits sur dix ressemblent le plus à la leur. La vraie protection reste la fiche et le point d'écoute.

## Chants de synthèse : un essai de réglage

Les chants sont fabriqués à partir des mesures publiées, dans un bruit parfaitement régulier. Un échec est un défaut ; un succès ne dit rien du terrain. « Retrouvé » veut dire au-dessus du niveau que 5 % des bruits seuls dépassent. Dix templates par espèce, chacun tiré d'une note d'un seul chant, et 20 chants de 20 s par case.

| Part de chants retrouvés | −6 °C | 0 °C | +6 °C | 0 dB | 5 dB | 10 dB | 15 dB |
|---|---|---|---|---|---|---|---|
| *A. surinamensis* | 0,97 | 0,99 | 0,99 | 0,80 | 0,97 | 0,95 | 0,98 |
| *A. degranvillei* | 1,00 | 1,00 | 1,00 | 0,06 | 0,06 | 0,30 | 1,00 |
| *A. dewynteri* | 1,00 | 1,00 | 1,00 | 0,19 | 1,00 | 1,00 | 1,00 |
| *P. espedeus* | 1,00 | 1,00 | 1,00 | 0,04 | 0,09 | 0,88 | 1,00 |
| *A. blanci* | 0,89 | 0,95 | 0,90 | 0,80 | 0,90 | 0,89 | 0,93 |

Les températures sont essayées à 20 dB ; les niveaux, à 0 °C d'écart. L'effet de la température sur ces chants est une loi supposée (deux fois plus rapides pour 10 °C de plus), pas une mesure.

- **Une autre température ne gêne presque pas**, car le template ne contient qu'une note et ignore le rythme. L'étirer dans le temps n'apporte rien.
- **La tolérance en fréquence aide quand la hauteur varie d'un chanteur à l'autre** : sans elle, un template retrouve à peu près la moitié des chants d'*A. blanci* et d'*A. surinamensis* (0,56 et 0,49, à 20 dB et 0 °C), dont la bande publiée est large (930 et 800 Hz). Avec ± 470 Hz, il en retrouve 0,95 et 0,99. *P. espedeus* (160 Hz) y gagne aussi, de 0,65 à 0,88 à 10 dB.
- **Elle coûte quand la hauteur est fixe et le chant faible** : à 10 dB, *A. degranvillei* passe de 0,72 sans tolérance à 0,30 avec, et les dix templates y perdent. Chercher sur plus de hauteurs fait monter le score des bruits seuls, donc le niveau à dépasser (0,30 à 0,34), alors que celui des chants ne bouge presque pas (0,32 à 0,33). À 15 dB et plus, tout est retrouvé dans les deux cas. *A. dewynteri* (140 Hz) perd un peu à 0 dB (0,29 à 0,19) et gagne un peu à 5 dB (0,94 à 1,00). La bande d'*A. degranvillei* n'est que de 20 Hz parce que deux mâles seulement ont été mesurés : la vraie variation est peut-être plus grande, et le coût plus petit. Le tableau ci-dessus est donné avec la tolérance.
- **Le niveau limite est entre 0 et 15 dB selon l'espèce.** Le pire template d'*A. blanci* manque encore 30 % des chants à −3, +3 et +6 °C.
- **Un template d'une note ne reconnaît pas l'espèce.** Il prend 98 % des *A. surinamensis* pour des *A. blanci*, et l'inverse aussi ; il confond toujours *A. degranvillei* et *A. dewynteri* ; il prend 96 % des *A. baeobatrachus*, espèce commune, pour des *A. blanci*. Ces espèces chantent dans la même bande. C'est le rythme qui les sépare : les réglages de rythme du kit ne prennent aucun *A. blanci* pour un *A. surinamensis* sur les mêmes chants de synthèse (`scripts/grenouilles_sans_annotation`), mais ils supportent mal un écart de 6 °C. Chercher par template puis trier par le rythme est une suite possible, pas essayée.

## En pratique, avec trois enregistrements

1. **Regarder d'abord si Perch ou BirdNET a une classe pour l'espèce.** Si oui, trier nos sons sur cette sortie. C'est ce qui marche le mieux ici, pour les atèles comme pour les tirs, avant même d'utiliser un exemple. Et, puisque l'on a des exemples, faire une seconde liste tirée d'eux (point 2), celle de Perch en premier : pour la pluie d'Alaska, les exemples ont trouvé plus de sons que Perch, 17 contre 8 en 50 écoutes ([documentation/nouvelle-cible.md](../../documentation/nouvelle-cible.md)).
2. **Sinon, chercher les sons qui ressemblent aux trois exemples selon Perch.** C'est un peu mieux que les templates à trois exemples (0,59 contre 0,49 et 0,55 contre 0,43), sans que l'écart soit démontré. Aucune étude ici n'a essayé une espèce inconnue de Perch : pour elle, l'avantage de Perch pourrait être plus petit.
3. **Garder les templates comme second tri**, surtout pour un chant simple et répété, à bande étroite. Écouter le haut des deux listes : deux méthodes qui se trompent différemment donnent plus de chances de trouver. C'est un raisonnement, pas une mesure.
4. **Dater les cris à l'oreille avant tout**, et prendre les trois exemples dans trois collectes différentes si possible (d'autres auteurs, une autre région, un autre matériel), sinon dans trois lieux : changer seulement de lieu dans une même collecte n'apporte aucun gain démontré ([mesure](../../documentation/nouvelle-cible.md)). Régler l'écart de hauteur permis sur ce que l'on sait de l'espèce : environ 500 Hz (`--tolerance 5`) si les chanteurs diffèrent de plusieurs centaines de hertz, comme chez *A. blanci* ; aucun (`--tolerance 0`) si la hauteur est connue pour être fixe, car la tolérance fait alors manquer des chants faibles. Si l'on ne sait pas, ce qui est le cas avec trois enregistrements, faire les deux listes et écouter le haut de chacune. Cette dernière consigne est un raisonnement, pas une mesure.
5. **Ne rien décider par un seuil.** Un silence ne prouve pas l'absence, un score haut ne prouve pas la présence. Un seuil se règle sur des fonds de nos lieux.
6. **De 5 à 30 positifs écoutés, la logistique peut aider à trier, sans la croire meilleure d'avance ; à partir de 30, sur 5 points d'écoute au moins, on peut la juger.** Ce sont les paliers de [documentation/nouvelle-cible.md](../../documentation/nouvelle-cible.md). Elle profite des nouveaux exemples ; les templates, presque pas. Mais si Perch a une classe pour l'espèce (point 1), cette classe reste devant avec vingt exemples (0,78 contre 0,72 pour les atèles, 0,77 contre 0,60 pour les tirs), et même avec tous les exemples pour les tirs (0,57 avec le réglage du kit ; 0,74 avec une régularisation choisie en écartant des jeux entiers, [étude](../tete_partant_de_perch/RAPPORT.md)). Sans classe, la logistique dépasse la ressemblance selon Perch sur les atèles (0,72 contre 0,62) et fait presque pareil sur les tirs (0,60 contre 0,57) ; ces deux écarts n'ont pas été testés. Comparer donc les deux sur des écoutes de nos lieux avant de changer.

Commande, à partir d'extraits annotés (`chemin, debut_s, fin_s, point`) :

```powershell
uv run --no-sync python scripts/temoin_templates/temoin.py --exemples exemples.csv --sons sons.csv --fonds fonds.csv --bande 300 5300 --pas 20 --sortie scores.csv
```

`--bande 300 5300 --pas 20` est le spectrogramme mesuré ici pour les atèles. Sans `--pas`, les trames sont espacées de 10 ms, le réglage des cris brefs de cette étude (tirs et chants). Pour les tirs, le programme ne reprend pas exactement le réglage mesuré : il travaille à 16 kHz avec des cases de 94 Hz, au lieu de 8 kHz et 31 Hz. Remplir la colonne `point` dans les deux fichiers : c'est elle qui empêche de comparer un son à lui-même sous un autre nom. Un cri à moins de 50 ms de la fin d'un fichier perd une partie de son score (0,63 au lieu de 0,95 dans un essai fabriqué).

**Ne pas couper les exemples au ras du cri.** Laisser du son sans le cri de chaque côté : au moins 0,1 s, mieux 1 s, et plus pour un cri long. Le fond retiré est le niveau que chaque fréquence dépasse 80 % du temps : si une note tenue remplit l'extrait, c'est elle qui est prise pour le fond, et elle est effacée. Essai fabriqué, qui ne mesure rien du terrain : trois exemples d'une note tenue de 0,5 s, à retrouver dans 20 sons qui la contiennent parmi 40. Avec 0,1 s de chaque côté ou plus, les 20 sont au-dessus du seuil ; avec 0,05 s, 6 seulement. Le programme refuse donc un exemple dont le cri touche plus de 80 % du son lu. Si l'enregistrement d'origine est perdu, `--garder-fond` retrouve les 20, même sans aucune marge. Le même défaut touche les sons à juger : 20 sons de 0,5 s remplis par la note n'ont aucun score au-dessus du seuil, contre 20 avec `--garder-fond`. Le programme prévient quand des sons sont si courts ; mieux vaut lui donner des enregistrements d'au moins quelques secondes.

## Limites

- Deux jeux d'atèles et quatre de tirs : les intervalles valent pour ces jeux, pas pour un nouveau lieu. Albufera n'a qu'un point d'écoute : tirer les points n'y change rien, et son incertitude n'est pas comptée. En tirant ses sons un par un, calcul fait après coup, l'écart des tirs devient [−0,42 ; −0,21] contre Perch sans exemple et [−0,27 ; 0,01] contre la logistique (p = 0,07 avant correction, comme dans le calcul prévu) : les deux verdicts restent les mêmes. En savane, il n'y a que deux séances de tir et trois dates d'orage : elles sont tirées entières depuis le 2 janvier, ce qui élargit un peu les intervalles des tirs sans changer un verdict. Les exemples pris en savane alternent aussi entre les deux séances, au lieu de suivre les douze noms de la base. Cela ne change rien à un et à trois exemples, où la savane n'en donne qu'un au plus ; à huit et à vingt, l'AP moyenne bouge de 0,006 au plus et aucun verdict ne change. Deux séances disent pourtant très peu d'une troisième.
- Les exemples sont tirés au hasard. Un humain qui les choisit à l'oreille ferait sans doute mieux, pour toutes les méthodes.
- C est fixé à 0,01 pour la logistique, faute d'exemples pour le choisir.
- Trois quarts des négatifs de tirs n'ont pas été lus (3 866 fichiers sur 11 452 l'ont été) ; l'AP en tient compte par des poids, pas son intervalle.
- Le template court d'une note n'a été essayé que sur des chants fabriqués.

## Rejouer

Il faut les sorties de `scripts/etude_kwata` et de `scripts/signal_tirs`. Chaque étape reprend où elle s'est arrêtée. Durées du 1er janvier, machine chargée à 100 % : 10 minutes pour les atèles, 17 pour les tirs, 40 pour les chants.

```powershell
uv run --no-sync python scripts/temoin_templates/ateles.py
uv run --no-sync python scripts/temoin_templates/ateles.py copies
uv run --no-sync python scripts/temoin_templates/tirs.py correlations
uv run --no-sync python scripts/temoin_templates/tirs.py scores
uv run --no-sync python scripts/temoin_templates/chants_synthese.py
uv run --no-sync python scripts/temoin_templates/analyser.py
```

Références : Passos et al. 2026 (*American Journal of Primatology*), résumé dans `documentation/biblio/veille-janvier-2027-autres-cibles.md` ; Holm 1979 (*Scandinavian Journal of Statistics* 6) ; Fouquet et al. 2018 (*Zootaxa* 4379) pour les chants.
