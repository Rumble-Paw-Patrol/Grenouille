# Comment Perch 2.0 calcule un logit : la tête à prototypes

Écrit le 07/12/2026 pour Léonard. Les nombres viennent des poids de Perch 2.0 (modèle ONNX de bacpipe 1.3.5, `perch_v2_no_dft.onnx`, lus par `scripts/encodage/logits_perch_v2.py`, cache `data/models/perch_v2_logits/tete.npz`) et d'une vraie fenêtre du corpus, recalculée sur le processeur le 07/12.

## Les deux sorties de Perch 2.0

1. **Le réseau** (EfficientNet) lit 5 s d'audio à 32 kHz, en fait un spectrogramme, puis le résume en une grille de **16 × 4 = 64 jetons**, chacun un vecteur de 1 536 nombres. Les 16 lignes sont des tranches de temps d'environ 0,31 s (5 s / 16) ; les 4 colonnes sont, très probablement, 4 bandes de fréquence (128 bandes mel / 32, le facteur de réduction du réseau : déduit de l'architecture, pas vérifié). Que les lignes soient le temps est vérifié sur l'exemple ci-dessous.
2. **Sortie « embedding »** : la moyenne des 64 jetons, un vecteur de 1 536 nombres. C'est ce que notre stock garde et ce sur quoi nos têtes s'entraînent.
3. **Sortie « label »** (les 14 795 logits) : elle ne part pas de la moyenne, mais des 64 jetons, par la tête à prototypes décrite ici.

## La tête à prototypes, pas à pas

Chaque classe c (par exemple `Gunshot_and_gunfire`) a **4 prototypes** p(c,1)…p(c,4), des vecteurs de 1 536 nombres appris pendant l'entraînement de Perch. Un prototype est un « motif type » de la classe : à quoi ressemble un jeton quand ce son y est. Pour une fenêtre :

1. **Normaliser chaque jeton** : on le divise par sa longueur (norme L2), pour ne garder que sa direction. Les prototypes sont déjà de longueur 1 (vérifié : 1,000 pour les 240 prototypes de nos 60 classes).
2. **Comparer chaque prototype à chaque jeton** : produit scalaire entre deux vecteurs de longueur 1, donc le cosinus de leur angle, entre −1 (opposés) et 1 (identiques). Pour une classe : 4 prototypes × 64 jetons = 256 ressemblances.
3. **Garder, pour chaque prototype, le jeton qui lui ressemble le plus** (le maximum sur les 64 jetons). Peu importe où le motif apparaît dans les 5 s, et qu'il n'occupe qu'un jeton : c'est le meilleur endroit qui compte. On obtient 4 nombres, un par prototype.
4. **Les combiner** : logit = w₁ × max₁ + w₂ × max₂ + w₃ × max₃ + w₄ × max₄ + b, avec 4 poids w et un biais b propres à la classe, appris eux aussi.

En une ligne : logit(c) = b(c) + Σₖ w(c,k) × max sur les 64 jetons de cos(jeton, prototype(c,k)).

## Les poids réels

| Classe | w₁ | w₂ | w₃ | w₄ | b | logit le plus haut possible (tous les cosinus à 1) |
|---|---|---|---|---|---|---|
| `Gunshot_and_gunfire` | 8,19 | 7,61 | 7,49 | 7,68 | −3,43 | 27,5 |
| `Explosion` | 7,48 | 7,96 | 7,83 | 7,66 | −1,92 | 29,0 |
| `Rain` | 7,74 | 7,56 | 7,01 | 8,74 | −2,49 | 28,6 |
| `Ateles paniscus` | 4,02 | 4,43 | 4,23 | 4,30 | −2,27 | 14,7 |

Sur nos 60 classes, les poids vont de 0,00 à 11,05 et sont tous positifs ou nuls ; les biais vont de −8,00 à 0,09. Conséquence directe pour la lecture des logits : **l'échelle change d'une classe à l'autre**. Les poids d'*Ateles paniscus* sont deux fois plus petits que ceux de `Gunshot_and_gunfire` : à ressemblance égale, son logit est environ deux fois plus bas. Son maximum de 4,8 sur le corpus ne veut donc pas dire « moins sûr » qu'un 11 de `Gunshot_and_gunfire` ; les logits ne se comparent qu'à l'intérieur d'une même classe.

## Un exemple réel : la 3ᵉ fenêtre la plus « tir » du corpus

Gabaret, micro 2LA04115, 19/02/2026 à 11 h 30 min 05 s (fenêtre de 5 s au début du fichier `2LA04115_20260219_113000.wav`, piste 1) : logit `Gunshot_and_gunfire` 10,51 ; ses voisins sont `Explosion` 11,3, `Fireworks` 9,0 et `Boom` 6,9. Pas encore écoutée : rien ne dit que c'est un tir.

| | prototype 1 | prototype 2 | prototype 3 | prototype 4 |
|---|---|---|---|---|
| meilleure ressemblance (cosinus) | 0,415 | 0,424 | 0,406 | 0,556 |
| jeton où elle est atteinte (ligne, colonne ; de 1 à 16 et de 1 à 4) | 5, 3 | 5, 1 | 6, 2 | 5, 2 |
| × poids | 3,40 | 3,22 | 3,04 | 4,27 |

Somme 13,94, plus le biais −3,43 : **10,51**, exactement la sortie de Perch.

**Où est le motif ?** L'énergie de l'audio, coupée en 16 tranches comme les lignes de jetons, culmine dans la 4ᵉ tranche (0,94–1,25 s ; 0 dB), puis −5,6 dB dans la 5ᵉ, et vers −17 à −28 dB partout ailleurs : un son bref et fort. Le prototype 1 ressemble à la ligne 4 (0,34) et surtout à la ligne 5 (0,42), presque à rien ailleurs (−0,09 à 0,12). Le motif est donc reconnu à l'impulsion et juste après, dans sa traîne. C'est ce qui montre que les 16 lignes sont le temps (sur cet exemple).

**Et avec la moyenne des jetons ?** Si l'on remplace le maximum par la moyenne sur les 64 jetons (ce que garde l'embedding), les 4 ressemblances tombent entre −0,01 et 0,02 et le logit à **−3,26**. L'impulsion n'occupe que 2 lignes sur 16 : la moyenne la noie. C'est pourquoi les logits ne se déduisent pas du stock d'embeddings, et pourquoi il a fallu refaire passer l'audio dans le réseau.

## Pourquoi une tête à prototypes

C'est l'idée de ProtoPNet (Chen et al. 2019, « this looks like that ») : la décision se lit comme « ce morceau du spectrogramme ressemble à tel motif type de la classe », et l'on sait où il est. Perch 2.0 en a fait sa tête de classes (van Merriënboer et al. 2025). Deux conséquences pour nous :

- un son bref garde tout son poids dans le logit, même s'il ne dure qu'un dixième de la fenêtre ;
- nos têtes, entraînées sur l'embedding moyen, n'ont pas cette localisation. C'est une raison de plus de comparer logits et têtes ; une tête sur les jetons (les têtes « à jetons » du registre de `kit`) serait l'intermédiaire à essayer si les têtes sur la moyenne ratent les tirs brefs.

## Limites

- Une seule fenêtre décortiquée : la correspondance lignes = temps est vérifiée sur elle, pas en général (elle découle toutefois de la forme du spectrogramme d'entrée).
- L'ordre des 4 colonnes (de la bande grave à l'aiguë, ou l'inverse) n'est pas vérifié.
- Les poids et biais disent l'échelle de chaque classe, pas sa fiabilité : un logit n'est pas une probabilité calibrée sur nos sites.
