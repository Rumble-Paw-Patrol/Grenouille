# Quelles espèces de Guyane les encodeurs connaissent-ils déjà ?

Avant de lancer un détecteur pour une espèce, la première question est simple : un encodeur a-t-il déjà une classe à son nom ? Cette page y répond pour les amphibiens, les primates, les autres mammifères terrestres et les oiseaux chassés ou protégés de Guyane. Les listes publiques ont été lues le 1er janvier 2027.

**En bref.** Sur les 132 amphibiens nommés de Guyane, 97 ont une classe dans Perch 2.0 ou dans BirdNET 3.0 : 95 dans Perch 2.0, 61 dans BirdNET 3.0, aucun dans BirdNET 2.4. Les 35 autres n'en ont nulle part, dont *Anomaloglossus blanci* et les neuf cécilies. Sept primates sur huit sont dans Perch 2.0 et dans BirdNET 3.0. Les oiseaux chassés y sont tous.

## Chercher une espèce

La recherche accepte un nom français, un nom local, un nom latin ou un ancien nom latin, avec ou sans accents. Chercher « Boana fasciata », par exemple, mène à *Boana courtoisae*, l'espèce de Guyane qui en a été séparée. Elle ne demande ni réseau ni poids d'encodeur.

```
uv run --no-sync python scripts/faune_connue/croiser.py cherche "kwata"
uv run --no-sync python scripts/faune_connue/croiser.py bilan
```

La table complète est dans `scripts/faune_connue/donnees/table.csv` : une ligne par espèce et, pour chaque encodeur, le nom exact de la classe, ou rien.

## Le bilan

| Groupe | Espèces | Perch 2.0 | BirdNET 2.4 | BirdNET 3.0, préversion 3.1 | BirdNET 3.0 | Aucun |
|---|---|---|---|---|---|---|
| amphibien | 132 | 95 | 0 | 56 | 61 | 35 |
| dont Anura | 123 | 95 | 0 | 56 | 61 | 26 |
| primate | 8 | 7 | 0 | 5 | 7 | 1 |
| autre mammifère | 80 | 24 | 0 | 11 | 15 | 56 |
| oiseau chassé | 17 | 17 | 17 | 17 | 17 | 0 |
| oiseau protégé, article 2 | 65 | 63 | 59 | 63 | 63 | 1 |
| oiseau protégé, article 3 | 367 | 362 | 323 | 356 | 359 | 2 |

Chaque case compte les espèces qui ont une classe. « Aucun » compte celles qui n'en ont dans aucune des quatre colonnes. Anura désigne les grenouilles et les crapauds ; les autres amphibiens de Guyane sont les cécilies, des animaux sans pattes qui vivent surtout sous terre ou dans l'eau. Un oiseau n'est que dans une des trois lignes : aucune espèce nommée par l'OFB comme chassée n'est protégée par l'arrêté.

**Les deux colonnes de BirdNET 3.0.** La liste des classes de la version finale 3.0.1 n'est pas sur le poste, et rien n'a été téléchargé. La colonne « BirdNET 3.0 » vient des fiches publiques que Cornell tient pour chaque espèce (taxonomie « v0.6-Dec2026 »), qui disent si l'espèce est dans « BirdNET+ V3.0 » et sur combien d'heures de son. Elles ne distinguent pas la 3.0 de la 3.0.1 ; d'après la fiche Zenodo de la 3.0.1, les classes n'ont pas changé entre les deux. La colonne « préversion 3.1 » vient de la liste présente sur le poste, plus ancienne. Pour un choix, c'est la colonne « BirdNET 3.0 » qui compte.

## Les amphibiens sans classe

**Grenouilles et crapauds (26 sur 123)** : *Amazophrynella teko*, *Anomaloglossus blanci*, *Anomaloglossus degranvillei*, *Anomaloglossus dewynteri*, *Anomaloglossus mitaraka*, *Atelopus hoogmoedi*, *Boana courtoisae*, *Boana xerophylla*, *Cochranella geijskesi*, *Dendrobates tinctorius*, *Dendropsophus amicorum*, *Hyalinobatrachium iaspidiense*, *Hyalinobatrachium tricolor*, *Hydrolaetare schmidti*, *Leptodactylus fremitus*, *Osteocephalus cabrerai*, *Osteocephalus helenae*, *Phyllomedusa vaillantii*, *Pipa aspera*, *Pipa snethlageae*, *Pristimantis flavus*, *Pristimantis fouqueti*, *Rhinella martyi*, *Rhinella merianae*, *Scinax jolyi*, *Scinax proboscideus*.

**Cécilies (9 sur 9)** : *Caecilia gracilis*, *Caecilia museugoeldi*, *Caecilia tentaculata*, *Microcaecilia dermatophaga*, *Microcaecilia rochai*, *Microcaecilia unicolor*, *Potamotyphlus kaupii*, *Rhinatrema bivittatum*, *Typhlonectes compressicauda*. Nous n'avons pas cherché si certaines émettent des sons ; un suivi par enregistreur n'est pas le moyen attendu pour elles.

Dix espèces portaient un autre nom avant, ou étaient confondues avec une autre, qui a une classe. Les sons de Guyane déposés sous cet ancien nom ont pu servir à apprendre cette classe :

- *Amazophrynella teko*, rangée sous *Amazophrynella minuta* ou confondue avec elle (classe dans Perch 2.0)
- *Atelopus hoogmoedi*, rangée sous *Atelopus spumarius* ou confondue avec elle (classe dans Perch 2.0)
- *Rhinella martyi*, rangée sous *Rhinella margaritifera* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Rhinella merianae*, rangée sous *Rhinella granulosa* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Boana courtoisae*, rangée sous *Boana fasciata* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Boana xerophylla*, rangée sous *Boana crepitans* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Dendropsophus amicorum*, rangée sous *Dendropsophus minutus* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Leptodactylus fremitus*, rangée sous *Leptodactylus leptodactyloides* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Leptodactylus intermedius*, rangée sous *Leptodactylus petersii* ou confondue avec elle (classe dans BirdNET 3.0, sa préversion 3.1, Perch 2.0)
- *Pristimantis fouqueti*, rangée sous *Pristimantis zimmermanae* ou confondue avec elle (classe dans Perch 2.0)

Une classe « *Boana fasciata* » qui réagit en Guyane peut donc être un vrai chant de *Boana courtoisae*. C'est une piste à écouter, pas une identification. Ces espèces sont comptées comme absentes, sauf *Leptodactylus intermedius*, qui a aussi une classe à son nom dans Perch 2.0. Les pages d'Amphibian Species of the World ont été relues pour les grenouilles et crapauds sans classe, sauf *Cochranella geijskesi*, que la recherche du site n'a pas trouvée sous ce nom. Quatre cas restent discutés : TAXREF garde *Dendropsophus minutus* en Guyane, alors qu'un article de 2022 attribue tous ses signalements des Guyanes à *D. amicorum* ; *Rhinella martyi* a été réunie un temps à *R. margaritifera*, présente elle aussi en Guyane ; enfin, TAXREF dit *Rhinella merianae* native de Guyane, mais Amphibian Species of the World ne la cite pas chez nous, seulement au Guyana, au Suriname, au Venezuela et au Brésil ; de même, *Rhinella dapsilis*, comptée comme connue, n'y est citée que jusqu'à l'Amapá voisin.

## Ce que « connue » veut dire

Une classe veut dire que l'encodeur a appris sur des sons que quelqu'un avait rangés sous ce nom. Rien de plus.

- **Souvent très peu de sons.** BirdNET 3.0 publie ses heures d'apprentissage. Pour ses 61 grenouilles et crapauds de Guyane, la durée médiane est de 27 minutes, neuf espèces ont moins de 6 minutes, et la moins bien servie, *Hyalinobatrachium cappellei*, a moins d'une minute (0,015 h). Treize seulement ont une heure ou plus. À l'inverse, 43 espèces ont quelques sons dans la base de BirdNET mais pas de classe. Perch 2.0 ne publie pas ses effectifs par espèce. L'article donne des totaux : 55 051 enregistrements d'amphibiens sur 1,54 million, soit 3,6 %, contre 1,37 million pour les oiseaux.
- **Souvent d'un autre pays.** Les sons d'animaux de Perch 2.0 viennent de bases mondiales (Xeno-canto, iNaturalist, Tierstimmenarchiv). Une espèce répandue en Amazonie a pu être apprise au Pérou ou au Brésil, où le chant et les bruits de fond diffèrent. Nous n'avons trouvé nulle part le pays des sons de chaque classe, ni pour Perch ni pour BirdNET.
- **Des sons choisis.** Un dépôt public est souvent pris de près, sur un animal visé. Un enregistreur posé en forêt capte des chants lointains, mêlés et couverts par la pluie.
- **Un score n'est pas une présence.** Une classe sert à trier des enregistrements avant l'écoute. Son taux d'erreur sur nos sites reste inconnu tant qu'un humain n'a pas écouté un tirage au hasard.

## Ce que « pas de classe » ne veut pas dire

Une espèce sans classe n'est pas hors de portée. L'encodeur donne quand même une description du son, sur laquelle une tête peut apprendre à partir de nos propres annotations : c'est ce que fait ce dépôt pour *A. blanci*, absente des trois encodeurs. Il faut seulement des sons confirmés, alors qu'une classe permet de commencer à trier sans en avoir.

| La recherche répond | Premier pas conseillé |
|---|---|
| Classe présente, une heure de son ou plus | Trier avec le score de la classe, puis écouter un tirage qui couvre aussi les scores bas |
| Classe présente, moins d'une heure de son (« peu ») | Même démarche, sans rien attendre du score ; prévoir une tête à soi |
| Classe dans Perch 2.0 seulement | Durée non publiée : faire comme pour moins d'une heure |
| Ancien nom seulement | Écouter ce que l'ancienne classe fait ressortir, et noter le nouveau nom |
| Nom trop large dans TAXREF | Prendre la classe au nom de l'espèce de Guyane ; si elle manque, essayer celle au nom large et le noter |
| Pas de classe | Réunir des sons confirmés, puis une tête sur les embeddings |

Le seuil d'une heure est un repère de lecture choisi ici. Aucune mesure ne l'appuie.

## Méthode

1. **Espèces de Guyane.** Les amphibiens et les mammifères viennent de TAXREF, le référentiel de l'INPN (version publiée le 10 mars 2025 chez GBIF, licence CC BY 4.0). Sont gardées les espèces que la page TAXREF dit présentes, natives, endémiques, subendémiques, cryptogènes, occasionnelles ou introduites en Guyane. Celles qu'elle dit « mentionnées par erreur » ou « douteuses » sont écartées, par exemple *Boana geographica* ou *Anomaloglossus stepheni*, même si des signalements existent.
2. **Oiseaux.** « Chassés » : les 17 espèces que la page de l'OFB sur la chasse en Guyane nomme une à une (elle dit sa liste non exhaustive, et ses lignes « toucans », « pigeons » ou « perroquets » ne sont pas dépliées). La page ne donne que des noms français ; le nom latin est notre lecture. « Patrimoniaux » est pris au sens de « protégés » : les espèces de l'arrêté du 25 mars 2015. L'article 2 protège aussi leurs lieux de vie, l'article 3 seulement les animaux.
3. **Changements de nom.** Chaque espèce est cherchée sous son nom actuel, puis sous ses synonymes de TAXREF et de GBIF, puis sous les noms de BirdNET. Sans cela, 40 espèces sur 669 paraîtraient absentes d'au moins une liste : *Sapajus apella* est « *Cebus apella* » dans la préversion de BirdNET 3.0, *Accipiter bicolor* est « *Astur bicolor* » dans Perch 2.0. Une espèce séparée d'une autre ne prend pas la classe de l'ancienne, quand la séparation est écrite dans `donnees/arbitrages.csv`. La règle vaut aussi pour trois oiseaux dont BirdNET 2.4 n'a que l'ancienne espèce (*Larus smithsonianus*, *Aulacorhynchus whitelianus*, *Sirystes subcanescens*) et pour le cerf *Odocoileus cariacou* : TAXREF en fait une espèce, mais la Mammal Diversity Database le garde dans *O. virginianus*, qui a une classe dans les trois encodeurs. Avec elle, il serait compté comme connu.
4. **Noms trop larges.** Le cas inverse existe : TAXREF garde un seul nom là où des listes plus récentes séparent l'espèce de Guyane. La classe qui porte le nom de TAXREF est alors celle d'un animal d'ailleurs. Treize oiseaux et un tatou sont donc cherchés sous le nom de l'espèce de Guyane, et sous lui seul (tableau ci-dessous).
5. **Relecture.** Le programme signale chaque absence pour laquelle une classe porte la même épithète sous un autre genre. Il signale aussi chaque classe prise sous une autre épithète sans décision écrite. Ces cas ont été relus un par un, et les décisions sont écrites avec leur raison dans `donnees/arbitrages.csv` (41 lignes). Deux espèces de 2025, *Pristimantis fouqueti* et *P. flavus*, y sont ajoutées à la main. Quand un autre nom d'une espèce est lui aussi celui d'une classe, la recherche l'affiche, « à comparer » : *Atelopus franciscus* pour *A. flavescens*, par exemple.

| Nom dans TAXREF | Espèce attendue en Guyane, cherchée dans les listes | Classe à ce nom |
|---|---|---|
| *Dasypus novemcinctus* (Tatou à neuf bandes) | *Dasypus guianensis* | nulle part |
| *Sarkidiornis melanotos* (Sarcidiome à bosse) | *Sarkidiornis sylvicola* | Perch 2.0 ; BirdNET 3.0 |
| *Sclerurus mexicanus* (Sclérure à gorge rousse) | *Sclerurus obscurior* | Perch 2.0 ; BirdNET 2.4 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Setophaga petechia* (Paruline jaune) | *Setophaga aestiva* | BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Himantopus himantopus* (Echasse d'Amérique) | *Himantopus mexicanus* | Perch 2.0 ; BirdNET 2.4 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Numenius phaeopus* (Courlis corlieu) | *Numenius hudsonicus* | BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Bubo virginianus* (Grand-duc d'Amérique) | *Bubo nacurutu* | nulle part |
| *Megascops guatemalae* (Petit-duc du Roraima) | *Megascops roraimae* | Perch 2.0 ; BirdNET 2.4 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Saltator coerulescens* (Saltator gris) | *Saltator olivascens* | Perch 2.0 ; BirdNET 2.4 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Amazilia viridigaster* (Ariane à queue cuivrée) | *Saucerottia cupreicauda* | nulle part |
| *Contopus cinereus* (Moucherolle cendré) | *Contopus bogotensis* | Perch 2.0 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Myiopagis caniceps* (Elénie grise) | *Myiopagis cinerea* | BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Tyto alba* (Effraie des clochers) | *Tyto furcata* | Perch 2.0 ; BirdNET 3.0, préversion 3.1 ; BirdNET 3.0 |
| *Tunchiornis ochraceiceps* (Viréon à calotte rousse) | *Tunchiornis luteifrons* | BirdNET 3.0 |

Pour trouver ces cas, les 449 oiseaux de la table ont été comparés à la liste des oiseaux de Guyane du comité sud-américain de classification (SACC), aux séparations que BirdNET écrit dans sa taxonomie, aux sous-espèces nommées par l'arrêté et aux réunions d'espèces de GBIF. La répartition donnée par les descriptions de BirdNET a ensuite été relue pour les oiseaux, et pour les amphibiens et mammifères qui ont une classe : elle a montré le moucherolle *Contopus cinereus*, l'ariane *Amazilia viridigaster* et le tatou *Dasypus novemcinctus*, qui avaient échappé aux autres comparaisons. Le tatou de Guyane, *Dasypus guianensis*, a été décrit en 2024 sur un animal de Petit-Saut ; aucune liste de classes n'a encore ce nom. Quand une liste n'a pas l'espèce de Guyane, la classe au nom large peut avoir été apprise sur les deux : c'est probable pour le courlis et la paruline, séparés par Clements en 2025 seulement. La recherche le dit. Pour le courlis, la paruline, l'élénie, le moucherolle et l'ariane, le SACC garde encore une seule espèce ; le courlis corlieu d'Europe et la paruline des mangroves ont aussi quelques signalements en Guyane chez GBIF.

Pour tout refaire, avec le réseau (de 15 minutes à une heure selon les sites) puis la liste des classes du poste :

```
uv run --no-sync python scripts/faune_connue/recolter.py --sortie <dossier> --reprise <dossier>/pages
uv run --no-sync python scripts/faune_connue/croiser.py table --poids <dossier des encodeurs>
```

Entre les deux, copier `especes_guyane.csv`, `birdnet_v3_fiches.csv` et `sources.json` dans `scripts/faune_connue/donnees/`, et relire `a_trier.csv`.

## Limites

- **La liste n'est pas complète.** Le *Handbook of Amphibians of French Guiana* (Fouquet, Courtois et Dewynter, novembre 2025) annonce 137 espèces, et une présentation de Fouquet (2024) en compte 38 sans doute pas encore décrites ; ces deux chiffres viennent d'extraits de recherche, les textes n'ont pas été lus. Une espèce sans nom ne peut pas avoir de classe.
- **La liste rouge de Guyane n'est pas croisée.** Nous n'en avons trouvé que des fichiers à télécharger, et rien n'a été téléchargé. La table ne dit donc pas si une espèce est menacée.
- **AmphibiaWeb n'a pas pu être lu** : le site demande de prouver qu'on est humain. Amphibian Species of the World a servi à la place, pour les changements de nom d'amphibiens.
- **Chauves-souris et mammifères marins sont laissés de côté.** La plupart des chauves-souris crient au-dessus de 16 kHz, la limite de ce que lisent Perch 2.0 et BirdNET 3.0. Les autres mammifères terrestres sont tous dans la table, y compris des espèces presque muettes : trier les « sonores » aurait demandé une source que nous n'avons pas.
- **Une synonymie fausse reste possible** dans les deux sens, surtout pour les rongeurs, dont les noms changent souvent et dont presque aucun n'a de classe. La recherche des espèces séparées n'a été faite page par page que pour les grenouilles et crapauds sans classe ; pour les mammifères, elle repose sur les synonymes de TAXREF et de GBIF, et sur la relecture des descriptions de BirdNET, qui ne parlent pas toujours de la Guyane ; pour les oiseaux, sur les cinq comparaisons décrites dans la méthode. Deux cas restent ouverts. Le capucin *Cebus olivaceus* de Guyane est parfois séparé sous le nom *C. castaneus* ; TAXREF et la Mammal Diversity Database les réunissent, aucune liste de classes n'a ce nom, et la table garde *C. olivaceus*. Le second est un oiseau : le « Puffin cendré » de l'arrêté, *Calonectris diomedea*, peut être *C. borealis*, qui a sa propre classe dans Perch 2.0 et BirdNET 3.0. GBIF réunit les deux, et la table garde *C. diomedea*.

## Sources

Toutes lues le 1er janvier 2027.

- TAXREF, Gargominy O. (2025), PatriNat (OFB-MNHN-CNRS-IRD), copie GBIF : <https://doi.org/10.48580/d4f9>. Statut en Guyane : pages `https://taxref.mnhn.fr/taxref-web/taxa/<numéro>`.
- GBIF, taxonomie et signalements en Guyane : <https://api.gbif.org/v1/>.
- Taxonomie de BirdNET, Cornell : <https://birdnet.cornell.edu/taxonomy/>. Fiche de la version 3.0.1 : <https://zenodo.org/records/24362980> (lue le 10 décembre 2026).
- Perch 2.0, van Merriënboer et al. 2025, tableau 1 : <https://arxiv.org/abs/2508.04665>.
- Arrêté du 25 mars 2015 sur les oiseaux protégés de Guyane : <https://aida.ineris.fr/reglementation/arrete-250315-fixant-liste-oiseaux-representes-departement-guyane-proteges-lensemble>.
- Liste des oiseaux de Guyane d'après le SACC, recopiée par Wikipedia : <https://en.wikipedia.org/wiki/List_of_birds_of_French_Guiana>.
- OFB, « Pratiquer la chasse en Guyane » : <https://ofb.gouv.fr/guyane/pratiquer-la-chasse-en-guyane>.
- Amphibian Species of the World, American Museum of Natural History : <https://amphibiansoftheworld.amnh.org/>.
- Mammal Diversity Database, pages d'*Odocoileus virginianus* : <https://www.mammaldiversity.org/taxon/1006302>, de *Dasypus guianensis* : <https://www.mammaldiversity.org/taxon/1006876>, et de *Cebus olivaceus* (lue par un extrait de recherche) : <https://www.mammaldiversity.org/taxon/1000839>.
- Répartition des sous-espèces de *Contopus bogotensis* et de *Saucerottia cupreicauda*, Wikipedia : <https://en.wikipedia.org/wiki/Northern_tropical_pewee> et <https://en.wikipedia.org/wiki/Copper-tailed_hummingbird>.
- Anthus chii, nom le plus ancien d'*Anthus lutescens*, proposition 910 du comité sud-américain de classification : <https://www.museum.lsu.edu/~Remsen/SACCprop910.htm>.
- *Handbook of Amphibians of French Guiana*, page de l'éditeur : <https://sciencepress.mnhn.fr/en/collections/inventaires-biodiversite/handbook-amphibians-french-guiana>.
