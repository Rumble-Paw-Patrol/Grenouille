# Réponses de la planche d'entraînement

À lire après avoir répondu aux dix extraits de la [planche](planche.md). La réponse en gras est l'étiquette des auteurs du jeu : **personne ne l'a réécoutée ici**. L'explication, elle, décrit l'image et applique le protocole ; elle a été écrite sans écouter les sons.

| Extrait | Étiquette des auteurs | Ce que montre l'image |
|---|---|---|
| E1 | **autre son** : feu d'artifice | Sept traits en deux secondes, irréguliers : un chapelet. Code `detonation`. |
| E2 | **autre son** : orage | Un piège : le son part d'un coup, vers 0,3 s, puis faiblit peu à peu, comme un tir. Deux signes le trahissent. Son moment le plus fort vient une demi-seconde après le départ, alors qu'un tir est le plus fort dès l'attaque. Et il est très grave : rien au-dessus de 2 kHz, l'essentiel sous 200 Hz. Code `tonnerre` ; si vous n'avez pas reconnu l'orage, `coup de feu douteux` est aussi une bonne réponse. |
| E3 | **coup de feu** : carabine à 150 m | Attaque nette, puis l'aigu s'éteint avant le grave. Le léger retour vers 1,8 s, plus faible et plus grave, se lit comme un écho : un seul intervalle. |
| E4 | **autre son** : coups sur du bois | Six coups en une seconde, chacun éteint avant le suivant. Code `claquement` ; un pic donnerait une série comparable. |
| E5 | **coup de feu** : carabine à 10 m | Attaque jusqu'en haut de l'image, queue d'environ une seconde. Le cas le plus facile. |
| E6 | **coup de feu** : forêt du Vietnam | L'attaque est à 1 s, au milieu d'insectes (bandes au-dessus de 4 kHz) et d'un cri répété vers 2 kHz. Regardez entre 0 et 4 kHz. |
| E7 | **coup de feu** : tir faible au Belize | Le plus dur. Les traits fins qui montent haut sont des clics très brefs ; le tir est la tache grave, sous 1 kHz, à 1 s. `coup de feu douteux` est aussi une bonne réponse. |
| E8 | **autre son** : Belize, classé sans tir, cause non donnée | Quelques clics très brefs, sur toute la hauteur, sans queue : pas un tir. L'image fait penser à des gouttes ou à des insectes, sans permettre de trancher ; code `gouttes` ou `insecte` selon ce que vous entendez, `autre` sinon. |
| E9 | **coup de feu** : forêt du Belize | Attaque à 1 s, surtout sous 1 kHz, et une queue d'une demi-seconde environ : un tir sourd. |
| E10 | **autre son** : gouttes | Deux clics jusqu'en haut de l'image, presque sans queue. Code `gouttes`. |

## Lire son résultat

- **Un tir manqué (E7, E9)** : réécoutez-le au casque en cherchant un choc sourd, puis réglez la vue de 0 à 4 kHz.
- **L'orage pris pour un tir (E2)** : cherchez le moment le plus fort. Dans les treize tirs différents du guide et de la planche, il vient moins d'un dixième de seconde après l'attaque ; dans E2, une demi-seconde après. Ce signe ne suffit pas toujours : le tonnerre S1 du guide est fort dès son début, et c'est sa durée qui le trahit.
- **Un autre son pris pour un tir (E1, E4, E10)** : cherchez la queue. Des clics secs qui se suivent n'en ont pas. Un son que vous reconnaissez est un « faux ami » avec son code, pas un `coup de feu douteux`.
- **Dix extraits ne mesurent pas votre oreille.** Avec 10 bonnes réponses sur 10, le taux réel pourrait encore n'être que de 69 % (intervalle à 95 % de Clopper et Pearson, 1934). Cette page sert à apprendre les signes, pas à noter quelqu'un.
- **La proportion de tirs est artificielle.** Ici, cinq extraits sur dix ; dans la file, peut-être aucun.

## Fichiers et licences

Règle de choix et références complètes : [sources](sources.md).

<!-- tableau écrit par tirs.py choisir -->

| Extrait | Contenu, selon les auteurs | Fichier, sous `data/external/` | Début montré | Au-dessus du fond | Choix | Source et licence |
|---|---|---|---|---|---|---|
| E1 | feu d'artifice (ESC-50) | `pluie/esc50/ESC-50-master/audio/4-119648-B-48.wav` | 0,595 s | 28,7 dB | au hasard parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; ramagochi, Freesound n° 119648, CC-BY |
| E2 | orage (ESC-50) | `pluie/esc50/ESC-50-master/audio/1-24524-A-19.wav` | 0,0 s | 23,3 dB | au hasard parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; Erdie, Freesound n° 24524, CC-BY |
| E3 | carabine à 150 m (savane) | `coups_de_feu/savane/hunting_rifle_150m/150meters_hunting_rifle_from_1433s_to_1435s.wav` | 0,0 s | 30,0 dB | au hasard parmi 3 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| E4 | coups sur du bois (ESC-50) | `pluie/esc50/ESC-50-master/audio/5-235644-A-30.wav` | 0,09 s | 93,3 dB | au hasard parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; Coonick, Freesound n° 235644, CC0 |
| E5 | carabine à 10 m (savane) | `coups_de_feu/savane/hunting_rifle_10m/10meters_722_hunting_rifle_from_2407s_to_2409s.wav` | 0,0 s | 21,3 dB | au hasard parmi 9 | Savane, Wirén et Nordenram 2025, CC BY 4.0 |
| E6 | tir en forêt (Vietnam) | `coups_de_feu/vietnam/clipsforzenodo/imagesvietnamunbalanced_clips/train/gunshot/gunshot_20191027_220135_1_.wav` | 0,545 s | 22,1 dB | au hasard parmi 82 | Vietnam, Vu et al. 2024, CC BY 4.0 |
| E7 | tir faible en forêt (Belize) | `coups_de_feu/belize/x48cwz364j-3/Training data/Gunshot/5BC8833B_43272d404c-7e40-4298-93b9-51f1ddd4faddcb69f375-b65b-432a-8f2e-645ffdcb369619f04e9a-ae41-493b-bac0-24ced21e156c.WAV` | 0,24 s | 14,9 dB | au hasard parmi 64 | Belize, Katsis et al. 2022, CC BY 4.0 |
| E8 | classé sans tir (Belize) | `coups_de_feu/belize/x48cwz364j-3/Validation data/Background/6012D392.WAV` | 2,0 s | 14,2 dB | au hasard parmi 300 | Belize, Katsis et al. 2022, CC BY 4.0 |
| E9 | tir en forêt (Belize) | `coups_de_feu/belize/x48cwz364j-3/Training data/Gunshot/6023E721.WAV` | 1,055 s | 20,2 dB | au hasard parmi 257 | Belize, Katsis et al. 2022, CC BY 4.0 |
| E10 | gouttes (ESC-50) | `pluie/esc50/ESC-50-master/audio/3-156907-A-15.wav` | 0,0 s | 86,4 dB | au hasard parmi 40 | ESC-50, Piczak 2015, CC BY-NC 3.0 ; Elfman-Rox, Freesound n° 156907, CC0 |

<!-- tableau écrit par tirs.py choisir -->
