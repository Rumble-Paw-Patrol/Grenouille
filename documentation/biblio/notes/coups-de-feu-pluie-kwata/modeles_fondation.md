# Audio and bioacoustic foundation models vs. three targets: gunshots, rain, spider monkeys (Ateles paniscus)

State as of 2 December 2026. How label sets were checked: plain-text label files were read with `curl … | grep` (stdout only, nothing saved) or from model files already on disk in the project. Nothing was run on audio. "Not re-verified" marks a figure taken from memory or from earlier project notes rather than from a source read in this session.

Consolidated inventory. Each cell is detailed and sourced in Q1–Q5 below. "—" means none found in the label file or source. "nr" means not re-verified this session. "Text" in the zero-shot column means the model can be queried with text prompts; "logits" means only its fixed classes can be read.

| Model (version, year) | Training data | SR | Window | Emb. | Licence (weights) | Gunshot classes | Rain classes | Primate / Ateles classes | Zero-shot |
|---|---|---|---|---|---|---|---|---|---|
| BirdNET V2.4 (June 2023) | Xeno-canto, Macaulay, soundscapes | 48 kHz | 3 s | 1,024 | CC BY-NC-SA 4.0 (FAQ) / CC BY-NC 4.0 (probeBench) | `Gun_Gun` (+ `Fireworks_Fireworks`, `Engine_Engine`, `Siren_Siren`, `Power tools_Power tools`) | — (`Environmental_Environmental` and `Noise_Noise` never predicted) | `Alouatta pigra` only; no Ateles | logits |
| BirdNET+ V3.0 preview 3.1 (June 2026) | not published | 32 kHz | 2–12 s | 1,280 (nr) | CC BY-SA 4.0 + ToU (project notes, nr) | — | — | `Ateles belzebuth`, `A. chamek`, `A. geoffroyi`, `A. paniscus`; genus `Alouatta`, `Aotus`; `Cebidae` | logits |
| BirdNET+ V3.0 Global 12K (v3.0.1, Nov 2026) | ≈ 58,000 h: Macaulay, iNaturalist, XC, ASA Berlin, Observation.org, private | 32 kHz | 3 s (2–12 s) | 1,280 | Apache-2.0 + acceptable use policy | `Gun`, `Explosion`, `Fireworks` | — (only geophony class: `Fire`) | `Ateles paniscus` (ix 1107) + 3 other Ateles, `Alouatta macconnelli`, `Saguinus midas`, … | logits |
| Perch v1 (2023) | Xeno-canto birds (July 2022) | 32 kHz | 5 s | 1,280 | Apache-2.0 (code) | — (inferred) | — (inferred) | — (inferred) | logits |
| Perch 2.0 (Aug 2025) | XC, iNaturalist, Tierstimmenarchiv, FSD50K (1.54 M recordings) | 32 kHz | 5 s | 1,536 | Apache-2.0 | `Gunshot_and_gunfire`, `Explosion`, `Fireworks`, `Boom`, `Crack` | `Rain`, `Raindrop`, `Thunder`, `Thunderstorm` (+ `Wind`, `Stream`, `Water`) | `Ateles paniscus` + 5 other Ateles, `Alouatta macconnelli`, `Saguinus midas`, … | logits |
| Google multispecies whale | cetacean PAM | nr | nr | nr | nr | right-whale "gunshot" call (biological) | — | — | logits |
| YAMNet | AudioSet (521 classes) | 16 kHz (nr) | 0.96 s | 1,024 | nr | `Gunshot, gunfire`, `Machine gun`, `Fusillade`, `Artillery fire`, `Cap gun`, `Explosion` | `Rain`, `Raindrop`, `Rain on surface`, `Thunder`, `Thunderstorm` | — (no primate node in AudioSet) | logits |
| VGGish | YouTube-8M (per Ghani et al.) | 16 kHz (nr) | 0.96 s | 128 | nr | no head | no head | no head | none |
| PANNs CNN14, AST, HTS-AT, BEATs (AS2M fine-tuned), EAT, PaSST | AudioSet (527 classes) | 32 / 16 / 32 / 16 / 16 / 32 kHz (nr) | ≈ 10 s (nr; BEATs 5 s in bacpipe) | 2,048 / 768 (nr) | MIT / BSD-3 / MIT / MIT / MIT / Apache-2.0 (code repos) | same AudioSet names as YAMNet | same | — | logits |
| LAION-CLAP (630k-audioset-best) | LAION-630k incl. AudioSet | 48 kHz (nr) | 10 s (nr) | 512 (nr) | CC0-1.0 (repo) | open vocabulary | open vocabulary | open vocabulary | text |
| MS-CLAP 2023 | nr | nr | nr | nr | MIT (repo) | open vocabulary | open vocabulary | open vocabulary | text |
| BioLingual (2023) | AnimalSpeak: 1.1 M pairs, ≈ 28k species | 48 kHz (project notes) | 10 s | nr | code Apache-2.0; weights undeclared | open vocabulary | open vocabulary | open vocabulary (gibbons F1 0.018) | text |
| NatureLM-audio (2024/25) | captions, speech, music, XC, iNaturalist, Watkins, … + Urbansound | 16 kHz (BEATs, project notes; paper silent) | nr | 768 (BEATs, project notes) | CC BY-NC-SA 4.0 (project notes, nr) | open vocabulary | open vocabulary | open vocabulary (gibbons F1 0.005) | text (LLM) |
| AudioProtoPNet-20 (BirdSet XCL) | Xeno-canto birds | 32 kHz | 5 s | 1,024 | CC BY-NC 4.0 | — | — | — | bird logits only |
| ESP-AVES2 (2025/26), Bird-MAE, ConvNeXt-BirdSet, ProtoCLR, BirdCODE | bio (+ AudioSet for AVES2 `-all`) | 16 / 32 / 32 / 16 / 32 kHz | 5–6 s | various | CC-BY-NC-SA-4.0 / none / none / nr / MIT | — | — | — | none or bird logits |

## Q1. BirdNET label sets: V2.4, V3.0 developer preview, and V3.0 final

### Takeaway
BirdNET V2.4 has a `Gun_Gun` class, has no rain class, and has one primate (`Alouatta pigra`), with no Ateles. BirdNET+ V3.0 preview 3.1 (June 2026) dropped every non-animal class but added Ateles. The final BirdNET+ V3.0 Global 12K (November 2026, Apache-2.0) has both `Gun` (plus `Explosion` and `Fireworks`) and `Ateles paniscus` ("Guiana Spider Monkey"), but still no rain, thunder or wind class.

### Cited Findings
- **How this was checked.** V2.4: `BirdNET_GLOBAL_6K_V2.4_Labels.txt` at tag v1.5.1 of BirdNET-Analyzer, 6,522 non-empty lines. Preview: `BirdNET+_V3.0-preview3.1_Global_11K_Labels.csv` from Zenodo 20703646. Final: `BirdNET+_V3.0_Global_12K_Labels.csv` from Zenodo 24362980. All three were fetched raw and grepped. — [V2.4 labels](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/v1.5.1/birdnet_analyzer/checkpoints/V2.4/BirdNET_GLOBAL_6K_V2.4_Labels.txt); [Zenodo 20703646](https://zenodo.org/records/20703646); [Zenodo 24362980](https://zenodo.org/records/24362980)
- **V2.4 non-species classes.** The rows whose scientific name equals the common name are `Dog_Dog`, `Engine_Engine`, `Environmental_Environmental`, `Fireworks_Fireworks`, `Gun_Gun`, `Human non-vocal_Human non-vocal`, `Human vocal_Human vocal`, `Human whistle_Human whistle`, `Noise_Noise`, `Power tools_Power tools` and `Siren_Siren`. Two insects also match the rule (`Gryllus assimilis`, `Miogryllus saussurei`). `Gun_Gun` is at line 2610, so index 2609. — [V2.4 labels](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/v1.5.1/birdnet_analyzer/checkpoints/V2.4/BirdNET_GLOBAL_6K_V2.4_Labels.txt)
- **Official list.** The BirdNET-Analyzer FAQ lists the same 11 "non-event classes" for V2.4 and states: "`Noise_Noise` and `Environmental_Environmental` are auxiliary classes used for training and will never be predicted by the model." V2.4 therefore has no usable rain or geophony output. — [BirdNET-Analyzer docs/faq.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/faq.rst)
- **V2.4 primates.** The only primate is `Alouatta pigra_Mexican Black Howler Monkey` (line 185). There is no Ateles, Saguinus, Sapajus or other Guianan primate. No label contains "rain" as a sound class (only bird names such as "Rain Quail"). — [V2.4 labels](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/v1.5.1/birdnet_analyzer/checkpoints/V2.4/BirdNET_GLOBAL_6K_V2.4_Labels.txt)
- **V2.4 counts and specs.** BirdNET-Analyzer docs: 6,522 classes, 6,511 species (6,421 birds), 11 other sounds, 3 s segments. probeBench: 48 kHz, 3 s, `GLOBAL_AVG_POOL` embedding of 1,024. — [BirdNET-Analyzer docs/models.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/models.rst); [probeBench README](https://github.com/birdnet-team/probeBench)
- **V2.4 licence (conflict).** The FAQ says CC BY-NC-SA 4.0, while probeBench lists V2.4 as CC BY-NC 4.0. — [faq.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/faq.rst); [probeBench](https://github.com/birdnet-team/probeBench)
- **V3.0 preview 3.1** ("BirdNET+ V3.0 model developer preview", Zenodo version "Preview 3.1", 15 June 2026):
  - 11,560 classes: Aves 9,834, Insecta 699, Amphibia 647, Mammalia 350, Reptilia 11, Actinopterygii 9, and a handful of plant and other entries (Rosids, Pinopsida, Animalia).
  - No Gun, Engine, Siren, Fireworks, Noise, rain or thunder class. `Homo sapiens;human` and `Canis lupus (Domestic type)` are present.
  - Primates include `Ateles belzebuth`, `Ateles chamek`, `Ateles geoffroyi`, `Ateles paniscus;black spider monkey`, `Alouatta macconnelli;Guyanan red howler`, `Saguinus midas`, `Pithecia monachus` and `Saimiri sciureus`.
  - Also the genus or family classes `Alouatta`, `Aotus`, `Callicebus` and `Cebidae;New World Monkeys`.
  - Source: [preview labels CSV](https://zenodo.org/api/records/20703646/files/BirdNET+_V3.0-preview3.1_Global_11K_Labels.csv/content)
- **V3.0 final** ("BirdNET+ V3.0 model files", version 3.0.1, 19 November 2026, Zenodo licence `apache2.0`):
  - 11,725 classes: Aves 9,788, Insecta 802, Amphibia 649, Mammalia 419, Actinopterygii 35, Reptilia 15, Arachnida 1, Anthropogenic 14, Geophony 1, Music 1.
  - The 16 non-animal rows (ix, birdnet_id, name) are:
    - 11709 BN90067 `Gun`; 11710 `Chainsaw`; 11711 `Aircraft`; 11712 `Boat`; 11713 `Explosion`; 11714 `Engine`
    - 11715 `Fire` (taxon group Geophony)
    - 11716 `Fireworks`; 11717 `Hammer`; 11718 `Motor vehicle`
    - 11719 `Music` (taxon group Music)
    - 11720 `Power tool`; 11721 `Train`; 11722 `Sawing`; 11723 `Siren`; 11724 `Vehicle horn`
  - There is no Rain, Thunder or Wind class.
  - Source: [12K labels CSV](https://zenodo.org/api/records/24362980/files/BirdNET+_V3.0_Global_12K_Labels.csv/content)
- **V3.0 final primates.** `Ateles paniscus` is ix 1107, BN20540, "Guiana Spider Monkey". `Ateles belzebuth`, `Ateles chamek` and `Ateles geoffroyi` are also present. Other Guianan species present: `Alouatta macconnelli` ("Guianan Red Howler Monkey"), `Saguinus midas`, `Sapajus apella`, `Cebus olivaceus`, `Pithecia pithecia`, `Chiropotes satanas` and `Saimiri sciureus`, among about 57 Neotropical primate species in total. — [12K labels CSV](https://zenodo.org/api/records/24362980/files/BirdNET+_V3.0_Global_12K_Labels.csv/content)
- **V3.0 final, architecture and data.**
  - EfficientNetV2-S backbone, ImageNet-21k pretrained.
  - 32 kHz waveform input, any length; about 2–12 s matches training best. 1,280-d embeddings.
  - About 58,000 h of training audio from Macaulay Library, iNaturalist, Xeno-canto, Animal Sound Archive Berlin, Observation.org and non-public collections.
  - Trained on 16,852 classes and pruned to 11,725 for release. The unpruned model is in `_Source_Checkpoint.zip`, 837 MB.
  - "Non-animal sounds | 16 | 90 h | 2.3 h" (classes, training audio, median per class), with Music the largest at 58 h.
  - Source: [birdnet-V3.0-dev docs/model.md](https://github.com/birdnet-team/birdnet-V3.0-dev/blob/main/docs/model.md); [birdnet-V3.0-dev README](https://github.com/birdnet-team/birdnet-V3.0-dev)
- **V3.0 final licence.** BirdNET 3.0 models are under Apache License 2.0 with an acceptable use policy; BirdNET-Analyzer code is MIT. — [faq.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/faq.rst)
- **Earlier preview licence.** Project notes record the preview as CC BY-SA 4.0 with Terms of Use forbidding poaching and military use. Not re-verified in this session. — [Zenodo 20703646](https://zenodo.org/records/20703646)

### Inferences
- **No rain logit anywhere in BirdNET.** None of the three releases has a usable rain output; V2.4's `Environmental` exists but is never predicted.
- **Gunshot logits.** V2.4 `Gun_Gun` and V3.0 `Gun`, `Explosion` and `Fireworks` can be read zero-shot.
- **Gun training data is thin.** In V3.0, the 15 non-music classes share about 32 h (90 h minus 58 h of Music). Gun scores therefore probably rest on a few hours of audio and need local validation.
- **First BirdNET usable for Ateles.** V3.0, final or preview, is the first BirdNET with an Ateles paniscus logit. Per-class training hours for Ateles are not published in what was read; BirdNET's model.md says half of all classes have less than an hour.
- **Hidden classes.** The unpruned 16,852-class source checkpoint could contain rain or other classes removed from the release. Unverified: the checkpoint was not downloaded.

### Gaps
- **Ateles training audio.** The per-class training duration for `Ateles paniscus` and `Gun` in V3.0 was not checked. model.md has a "How much audio per class" section that was not read in full.
- **Unpruned class list.** The 16,852-class list of the source checkpoint was not examined.

## Q2. Perch family label sets: Perch v1, Perch 2.0, SurfPerch, multispecies whale

### Takeaway
Perch 2.0 (2025) is the only reference encoder whose logits cover all three targets:
- Gunshot: `Gunshot_and_gunfire`, plus `Explosion`, `Fireworks`, `Boom` and `Crack`.
- Rain: `Rain`, `Raindrop`, `Thunder` and `Thunderstorm`, plus `Wind`, `Stream` and `Water`.
- Spider monkeys: `Ateles paniscus` and five other Ateles.

This is because its training set adds 198 FSD50K sound-event classes to 14,597 species. Perch v1 is bird-only.

### Cited Findings
- **How this was checked.** `labels.txt` of the bacpipe `perch_v2` ONNX model on disk (`data/models/bacpipe/perch_v2/labels.txt`) was grepped: 14,795 lines. 200 lines are not Latin binomials: 198 FSD50K-style names and 2 `Pelophylax` hybrids. Neither `Bird` nor `Bird_vocalization…` FSD50K class is present. — [Perch 2.0 paper](https://arxiv.org/abs/2508.04665)
- **Perch 2.0 gunshot-related labels (exact):** `Gunshot_and_gunfire` (line 5737, index 5736), `Explosion`, `Fireworks`, `Boom`, `Crack`. FSD50K does not have AudioSet's `Machine gun`, `Fusillade`, `Artillery fire` or `Cap gun`, and none of them appear. — [Perch 2.0 paper](https://arxiv.org/html/2508.04665v2)
- **Perch 2.0 rain and geophony labels (exact):** `Rain`, `Raindrop`, `Thunder`, `Thunderstorm`, `Wind`, `Stream`, `Water`, `Ocean`, `Waves_and_surf`, `Trickle_and_dribble`, `Drip`. — [Perch 2.0 paper](https://arxiv.org/html/2508.04665v2)
- **Perch 2.0 primate labels.**
  - Ateles: `Ateles belzebuth`, `Ateles chamek`, `Ateles fusciceps`, `Ateles geoffroyi`, `Ateles marginatus`, `Ateles paniscus` (line 1297, index 1296).
  - Other Guianan species present: `Alouatta macconnelli`, `Saguinus midas`, `Sapajus apella`, `Cebus olivaceus`, `Pithecia pithecia`, `Chiropotes satanas`, `Saimiri sciureus`.
  - Many Old World primates are also present (Hylobates, Cercocebus, Chlorocebus…).
  - Source: [Perch 2.0 paper](https://arxiv.org/abs/2508.04665)
- **Perch 2.0 training data.**
  - Xeno-Canto 896,255 recordings, iNaturalist 571,698, Tierstimmenarchiv 33,859, FSD50K 40,966; total 1,542,778.
  - 14,795 classes, of which 14,597 are species and 198 are FSD50K sound-event classes. FSD50K animal sounds are counted as "Other".
  - By taxon: Aves 1,367,553; Amphibia 55,051; Insecta 63,366; Mammalia 15,389; Other 41,419.
  - Source: [Perch 2.0 paper, arXiv HTML v2](https://arxiv.org/html/2508.04665v2)
- **Perch 2.0 specs.** 32 kHz mono, 5 s windows, EfficientNet-B3 of about 12 M parameters, mean embedding of 1,536, spatial embedding of (5, 3, 1536). It has a 14,795-way linear head, a prototype head with 4 prototypes per class and a source-prediction head. — [Perch 2.0 paper](https://arxiv.org/html/2508.04665v2)
- **Perch 2.0 licence.** probeBench lists the Perch 2.0 weights (Kaggle `google/bird-vocalization-classifier`) as Apache-2.0. The `google-research/perch` code repository is Apache-2.0 (GitHub API). — [probeBench](https://github.com/birdnet-team/probeBench); [google-research/perch](https://github.com/google-research/perch)
- **Perch 2.0 in BirdNET-Analyzer.** It is now a selectable model there: "14,795" classes, "14,597" species, "198 classes" of other sounds, 5 s segments. — [BirdNET-Analyzer docs/models.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/models.rst)
- **Perch 2.0 paper and the three targets.** The paper does not mention gunshots, rain or primates. The only primate evaluation is BEANS Hainan gibbons. — [Perch 2.0 paper](https://arxiv.org/html/2508.04665v2)
- **Perch v1.** EfficientNet-B1, trained on "the full corpus of Xeno-Canto bird song recordings downloaded in July 2022". 5 s windows, 1,280-d embedding, 32 kHz. It classifies species, genus, family and order. — [Ghani et al. 2023, Sci Rep](https://pmc.ncbi.nlm.nih.gov/articles/PMC10739890/)
- **Google multispecies whale model.** Eight species, two of them split by call type, for 12 classes in total. The North Pacific right whale is identified by its "gunshot" call: a biological call type, not a firearm. — [Google Research blog](https://research.google/blog/whistles-songs-boings-and-biotwangs-recognizing-whale-vocalizations-with-ai/)
- **Perch 2.0 underwater.** A 2025 preprint finds Perch 2.0 embeddings consistently strong for few-shot underwater transfer, even though the model has almost no marine-mammal audio. — [Perch 2.0 transfers 'whale' to underwater tasks, arXiv 2512.03219](https://arxiv.org/pdf/2512.03219)

### Inferences
- **What Perch 2.0 can answer without training.** Its own logits can answer "is there rain?", "is there a gunshot?" and "is there Ateles paniscus?", and can serve as weak labels or candidate miners before a light head is trained. The FSD50K classes come from about 41k mostly non-PAM clips (Freesound), so calibration on 24 h tropical PAM is unknown.
- **Perch v1, SurfPerch and the whale model.** None has relevant classes. A whale-model "Gunshot" output must not be confused with firearms.

### Gaps
- **Perch v1 labels.** The Perch v1 label file and class count were not checked, so bird-only is inferred from its Xeno-Canto-only training.
- **SurfPerch.** Its label set was not checked.
- **Per-class training counts.** The number of FSD50K clips per class (`Rain`, `Gunshot_and_gunfire`) used in Perch 2.0 and the number of Ateles paniscus recordings were not found.
- **Per-class results.** No published per-class AP for Perch 2.0 on gunshot, rain or Ateles was found.

## Q3. AudioSet-trained models (YAMNet, VGGish, PANNs CNN14, AST, HTS-AT, BEATs, EAT, PaSST): classes and per-class results

### Takeaway
Every AudioSet-527 tagger shares the same label set:
- Gunshot: `Gunshot, gunfire`, `Machine gun`, `Fusillade`, `Artillery fire`, `Cap gun`, `Explosion`.
- Rain: `Rain`, `Raindrop`, `Rain on surface`, `Thunderstorm`, `Thunder`.
- Primates: no class at all. The AudioSet ontology has no monkey or primate node.

YAMNet keeps all of these in its 521 classes. VGGish ships without a classifier head. No per-class AP for these classes was found for any model in this session.

### Cited Findings
- **AudioSet 527 list.** `class_labels_indices.csv` from the PANNs repo (528 lines with header) contains, by index:
  - 286 `Thunderstorm`, 287 `Thunder`
  - 289 `Rain`, 290 `Raindrop`, 291 `Rain on surface`
  - 427 `Gunshot, gunfire`, 428 `Machine gun`, 429 `Fusillade`, 430 `Artillery fire`, 431 `Cap gun`
  - Source: [PANNs metadata](https://raw.githubusercontent.com/qiuqiangkong/audioset_tagging_cnn/master/metadata/class_labels_indices.csv)
- **YAMNet list.** `yamnet_class_map.csv` has 521 classes and keeps the same names, by index:
  - 280 `Thunderstorm`, 281 `Thunder`, 283 `Rain`, 284 `Raindrop`, 285 `Rain on surface`
  - 420 `Explosion`, 421 `Gunshot, gunfire`, 422 `Machine gun`, 423 `Fusillade`, 424 `Artillery fire`, 425 `Cap gun`, 426 `Fireworks`
  - Animal classes: `Wild animals`, `Roaring cats (lions, tigers)`, `Bird`, `Insect`, `Cricket`, `Frog`
  - Source: [yamnet_class_map.csv](https://raw.githubusercontent.com/tensorflow/models/master/research/audioset/yamnet/yamnet_class_map.csv)
- **No primate in the ontology.** `ontology.json` has 632 entries and no entry named monkey, primate, ape, gibbon or chimpanzee. "Howl" sits under dog sounds and "Howl (wind)" under wind. Ontology definition of `Gunshot, gunfire`: "The sound of the discharge of a firearm, or multiple such discharges." `Rain`: "The sound of droplets of liquid water that have condensed from atmospheric water vapor and then fallen under gravity." — [AudioSet ontology.json](https://raw.githubusercontent.com/audioset/ontology/master/ontology.json)
- **Repository licences** (GitHub API `spdx_id`):
  - PANNs (`qiuqiangkong/audioset_tagging_cnn`) MIT
  - AST (`YuanGongND/ast`) BSD-3-Clause
  - HTS-AT (`RetroCirce/HTS-Audio-Transformer`) MIT
  - BEATs (`microsoft/unilm`) MIT
  - EAT (`cwx-worst-one/EAT`) MIT
  - PaSST (`kkoutini/PaSST`) Apache-2.0
  - `tensorflow/models` (YAMNet, VGGish) reports "NOASSERTION" at repository level; the Apache-2.0 usually cited for YAMNet was not re-verified.
  - Sources: [AST](https://github.com/YuanGongND/ast); [PANNs](https://github.com/qiuqiangkong/audioset_tagging_cnn); [PaSST](https://github.com/kkoutini/PaSST)
- **Specs.** Per Ghani et al. 2023: YAMNet is MobileNet v1 on AudioSet with a 0.96 s window and 1,024-d embedding; VGGish is a modified VGG on YouTube-8M with a 0.96 s window and 128-d embedding; AudioMAE is 16 kHz, 10 s, 1,024-d; PSLA is EfficientNet-B2, 10 s, 1,408-d. — [Ghani et al. 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10739890/)
- **Not re-verified this session:** PANNs CNN14 (32 kHz, 2,048-d), AST (16 kHz, 10.24 s, 768-d), HTS-AT (32 kHz, 10 s, 768-d), EAT (16 kHz, 768-d), PaSST (32 kHz, 10 s, 768-d). BEATs is recorded in the project's bacpipe notes as 16 kHz, 768-d.
- **AudioSet embeddings vs. bird embeddings.**
  - In Ghani et al., with k = 32 examples per class and a linear probe, AudioSet models trail Perch v1 and BirdNET 2.3 on every non-bird task.
  - Top-1 / ROC-AUC, Perch vs. AudioMAE (the best AudioSet model): bats 0.86 / 0.97 vs. 0.63 / 0.85; Watkins marine mammals 0.83 / 0.98 vs. 0.74 / 0.96; RFCX frogs 0.74 / 0.96 vs. 0.56 / 0.89.
  - The paper's text and table disagree on AudioMAE's RFCX-birds AUC (0.78 vs. 0.85).
  - Source: [Ghani et al. 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10739890/)
- **AST with LoRA on primates.** DeepForestSound (Dubus et al., IJCNN 2026, Kibale National Park, Uganda) fine-tunes an Audio Spectrogram Transformer with LoRA for 12 taxa (birds, primates, elephants). It reports "average AP values of 0.964 for primates and 0.961 for elephants" on an independent test set recorded two years later at other locations in the same forest, and compares against a frozen-backbone linear baseline (DFS-Linear). The abstract does not name the AST checkpoint or give primate species. — [arXiv 2604.08087](https://arxiv.org/abs/2604.08087)
- **YAMNet on wind (geophony).** Used as-is, YAMNet flagged wind with precision 0.71 and recall 0.66. After transfer learning on penguin-colony annotations, precision and recall were 0.91 and 0.92. Rain was annotated as a separate noise source. These figures come from the abstract via search; the full text was not read. — [Windy events detection…, Sci. Total Environ. 2024](https://pubmed.ncbi.nlm.nih.gov/39034006/)

### Inferences
- **Cheap baselines.** AudioSet taggers give ready gunshot and rain logits (five rain-related and six firearm or explosion classes). A YAMNet, PANNs, AST or BEATs-AS2M tagger is therefore a cheap zero-shot baseline for both targets.
- **Primates.** They have nothing for Ateles. A primate detector would have to rely on embeddings plus a head; DeepForestSound shows an AudioSet transformer with light adaptation can reach high AP on primates.
- **Weak labels.** AudioSet labels are weak, 10 s and YouTube-sourced. Per-class AP for `Rain` or `Gunshot, gunfire` on AudioSet eval says little about far-field tropical PAM.

### Gaps
- **Per-class AP.** No per-class AP for `Gunshot, gunfire`, `Machine gun`, `Rain`, `Raindrop`, `Rain on surface`, `Thunder` or `Thunderstorm` was found for PANNs, AST, HTS-AT, BEATs, EAT or PaSST. The PANNs paper plots class-wise AP but no readable table was retrieved.
- **Label quality.** AudioSet's per-class "quality estimates" were not retrieved.
- **Exact specs.** Sample rates and embedding sizes for CNN14, AST, HTS-AT, EAT and PaSST are not re-verified.

## Q4. Zero-shot audio-text models: LAION-CLAP, MS-CLAP, BioLingual, NatureLM-audio, other audio LLMs

### Takeaway
The only quantitative zero-shot evidence found on the three targets concerns gunshots. A Future Internet 2026 study found that LAION-CLAP and MS-CLAP separate field tropical-forest gunshots from background with cosine AUC 0.946 and 0.966. End-to-end false alarms are high: tens per hour, mostly from fireworks and thunderstorms. Nothing was found for rain-in-PAM or for Ateles. The bioacoustic audio-language models (BioLingual, NatureLM-audio) are near zero on the only primate task benchmarked (Hainan gibbons).

### Cited Findings
- **Study.** Saripalli et al., "Detection Without Discrimination: An Edge Evaluation of Audio–Language Models for Firearm Events in Contested-Logistics Sensor Networks", Future Internet 2026, 18(11), 612, dated 7 November 2026.
  - Models: LAION-CLAP `630k-audioset-best` (with AudioSet) and `630k-best` (without AudioSet), both HTS-AT-tiny + RoBERTa; MS-CLAP 2023 (GPT-2 text encoder).
  - Corpus: 25,599 events, of which 15,241 are gunshots.
  - External field set: 747 gunshots and 10,000 background clips from AudioMoth recorders in tropical forest.
  - Source: [MDPI](https://www.mdpi.com/1999-5903/18/11/612)
- **Coarse zero-shot detection results** (same paper):
  - AUC 0.913–0.988 across prompt designs.
  - Recall at 5% FPR: MS-CLAP 95.0%, LAION-CLAP 91.7%, AudioSet-free LAION 72.6%.
  - LAION with vs. without AudioSet: argmax recall 0.834 (AUC 0.984) vs. 0.283 (AUC 0.936).
  - A negation prompt containing "gunshot" labelled 79.7% of negatives as gunshots for LAION-CLAP.
  - Source: [MDPI](https://www.mdpi.com/1999-5903/18/11/612)
- **Field results** (same paper, clips of 4.09 s):
  - Cosine AUC 0.946 (LAION-CLAP) and 0.966 (MS-CLAP).
  - At the 5% threshold, realised FPR was 10.8% (recall 0.861) and 7.2% (recall 0.874).
  - End-to-end with an onset detector: onsets found for 25.7% of gunshots; recall 0.242 and 0.246 with 76.8 and 46.4 false alarms per hour.
  - Clip-level false positives: fireworks 42.5% and thunderstorm 55.0% (LAION-CLAP).
  - Fine-grained firearm identity was near chance.
  - The authors call it a measurement study, not a fielded system; peer-reviewed (received 9 October, accepted 4 November 2026).
  - Source: [MDPI](https://www.mdpi.com/1999-5903/18/11/612)
- **Light head on CLAP embeddings** (same paper):
  - Logistic probe on frozen CLAP embeddings: balanced accuracy 0.823 for supersonic vs. subsonic.
  - Few-shot macro-F1 0.468 with 1 example per class and 0.717 with 50, still rising.
  - Robustness: 0.828 clean, 0.602 at 0 dB SNR, 0.564 at −5 dB.
  - Source: [MDPI](https://www.mdpi.com/1999-5903/18/11/612)
- **Repository licences.** LAION-CLAP CC0-1.0, MS-CLAP MIT, BioLingual code Apache-2.0 (GitHub API). — [LAION-AI/CLAP](https://github.com/LAION-AI/CLAP); [microsoft/CLAP](https://github.com/microsoft/CLAP); [david-rx/BioLingual](https://github.com/david-rx/BioLingual)
- **BioLingual** (Robinson et al., "Transferable models for bioacoustics with human language supervision", 2023/ICLR 2024):
  - AnimalSpeak has 1,102,307 text-audio pairs over about 28,000 species, from iNaturalist, Animal Sound Archive, Watkins, Xeno-canto and AudioCaps.
  - HTS-AT audio encoder, RoBERTa text encoder, 10 s clips.
  - 68.9% zero-shot top-1 on 1,143 AnimalSpeak species.
  - Primates, gunshots and rain are not mentioned.
  - Source: [arXiv 2308.04978](https://arxiv.org/html/2308.04978)
- **NatureLM-audio** (ICLR 2025):
  - BEATs encoder, fully fine-tuned, with a Q-Former and an LLM.
  - Training sources: WavCaps, AudioCaps, Clotho, NSynth, LibriTTS, VCTK, Xeno-canto, iNaturalist, Watkins, Animal Sound Archive, Sapsucker Woods, Barkley Canyon and Urbansound. FSD50K is used as noise augmentation; AudioSet is not listed as a training source.
  - Gunshots, rain and primates other than gibbons are not mentioned.
  - Source: [arXiv 2411.07186v2](https://arxiv.org/html/2411.07186v2)
- **BEANS-Zero zero-shot results** (Table 3; accuracy for classification, macro-F1 for detection):

  | Model | esc50 | gibbons | rfcx |
  |---|---|---|---|
  | NatureLM-audio | 0.820 | 0.005 | 0.025 |
  | BioLingual | 0.600 | 0.018 | 0.004 |
  | SALMONN | 0.320 | 0.005 | 0.002 |
  | Qwen2-audio | 0.307 | 0.005 | 0.002 |

  - Source: [arXiv 2411.07186v2](https://arxiv.org/html/2411.07186v2)
- **Which public sets contain the targets.** ESC-50 categories include `rain`, `thunderstorm`, `wind`, `water_drops`, `fireworks` and `chainsaw`, with no gunshot. UrbanSound8K has a gunshot class (374 samples, its smallest). — [ESC-50 meta](https://raw.githubusercontent.com/karolpiczak/ESC-50/master/meta/esc50.csv); [Seeing Sound, arXiv 2211.03202](https://arxiv.org/pdf/2211.03202)
- **Overall CLAP figures on UrbanSound8K** (from search snippets only, not read in full):
  - Original CLAP (2022): 73% zero-shot.
  - MAEB benchmark: msclap-2023 at 83.0%.
  - No per-class `gun_shot` figure found.
  - Sources: [CLAP, arXiv 2206.04769](https://arxiv.org/pdf/2206.04769); [MAEB, arXiv 2602.16008](https://arxiv.org/pdf/2602.16008)

### Inferences
- **Gunshots.** CLAP-type zero-shot is a credible first-pass gunshot screener in tropical forest. Discrimination from fireworks and thunder is the weak point, and AudioSet in pretraining is associated with much better zero-shot recall for LAION-CLAP (not a causal estimate). A light head on CLAP embeddings and site calibration are needed.
- **Rain.** ESC-50 accuracy is aggregate. Rain-specific performance must be measured locally, although CLAP training includes AudioSet and ESC-style rain captions.
- **Ateles.** Audio-LLMs (NatureLM-audio, Qwen2-audio, SALMONN) should not be expected to detect Ateles zero-shot: the only primate benchmark (gibbons) is at about 0.005–0.018 F1.

### Gaps
- **Ateles and rain.** No study was found evaluating any audio-text model on Ateles or other Neotropical primates, or on rain detection in long PAM recordings.
- **Per-class zero-shot.** Per-class zero-shot accuracy for ESC-50 `rain` and `thunderstorm` and UrbanSound8K `gun_shot` (LAION-CLAP, MS-CLAP, BioLingual, NatureLM-audio) was not found.
- **Other models.** Pengi, GAMA, Qwen-Audio (v1) and LTU were not evaluated on these targets in any source read.
- **Licences.** The NatureLM-audio licence (CC BY-NC-SA 4.0 in project notes) was not re-verified; the BioLingual weights licence is undeclared on Hugging Face per project notes.

## Q5. Bioacoustic encoders without useful logits: transfer to non-bird targets

### Takeaway
Linear probes on bird- or bioacoustic-trained embeddings transfer well to non-bird sounds, including ESC-50 (which contains rain and thunderstorm) and Hainan gibbons. They beat AudioSet embeddings in Ghani et al. 2023. The ranking flips by task, though: on gibbons, BirdNET+ V3.0 and AudioProtoPNet are far ahead of Perch 2.0, and on ESC-50 Perch 2.0 leads. No benchmark contains gunshots or Ateles.

### Cited Findings
- **probeBench** (BirdNET team, 2026): one logistic-regression probe per task on frozen embeddings, with splits grouped by recording, site or individual.
  - ESC-50 accuracy: Perch 2.0 0.906; BirdNET+ V3.0 0.880; AudioProtoPNet-20 0.828; BirdNET V2.4 0.809; BirdCODE 0.622; log-mel baseline 0.453.
  - Hainan gibbon AUC: AudioProtoPNet-20 0.919; BirdNET+ V3.0 0.909; BirdCODE 0.903; log-mel 0.801; BirdNET V2.4 0.766; Perch 2.0 0.765.
  - Mean over 15 tasks: Perch 2.0 0.787; AudioProtoPNet-20 0.774; BirdNET+ V3.0 0.757; V2.4 0.752; BirdCODE 0.728; log-mel 0.615.
  - Source: [probeBench README](https://github.com/birdnet-team/probeBench)
- **probeBench model specs.** AudioProtoPNet-20 BirdSet XCL: 32 kHz, 5 s, 1,024-d, CC BY-NC 4.0. BirdCODE (Earth Species Project): 32 kHz, 5 s, 2,048-d, MIT. — [probeBench](https://github.com/birdnet-team/probeBench)
- **Perch 2.0 on BEANS** (own paper):
  - ESC-50 accuracy: 0.908 (linear probe).
  - Hainan gibbon detection mAP: 0.516 (prototype probe), 0.452 (linear, peak-selected), 0.406 (linear, random).
  - BEANS detection mean mAP: about 0.50 with the prototype probe vs. about 0.415–0.426 with linear probes.
  - Source: [Perch 2.0](https://arxiv.org/html/2508.04665v2)
- **Ghani et al. 2023.** Perch v1 and BirdNET 2.3 beat AudioMAE, PSLA, YAMNet and VGGish on bats, marine mammals, RFCX frogs and birds, with k = 32 per class. No primate, gunshot or rain task. — [Sci Rep 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10739890/)
- **Schwinger et al. review** ("Foundation Models for Bioacoustics – a Comparative Review", arXiv 2508.01277; Ecological Informatics 2026). Figures as recorded in project notes from the PDF, not re-read today:
  - Attentive probing on the 5 BEANS classification tasks (AUROC): BEATs_NLM 98.57, Bird-MAE 98.18, BEATs 97.98, BioLingual 97.76. Perch 2.0 linear: 97.78.
  - BEATs goes from 94.10 (linear) to 97.98 (attentive).
  - The review omits the BEANS detection tasks, including gibbons.
  - Source: [arXiv 2508.01277](https://arxiv.org/abs/2508.01277)
- **ESP-AVES2** ("What Matters for Bioacoustic Encoding", arXiv 2508.11845, ICLR 2026). Project notes: 16 kHz, CC-BY-NC-SA-4.0; "bio" variants trained on Xeno-canto, iNaturalist, Watkins and Animal Sound Archive (about 12,000 h); "all" variants add AudioSet (5,700 h). The paper reports that mixing general audio helps. — [arXiv 2508.11845](https://arxiv.org/html/2508.11845v1)
- **bacpipe.** Kather, Haupert, Ghani and Stowell, "bacpipe: a Python package to make bioacoustic deep learning models accessible", arXiv 2604.11560, April 2026. The repository `bioacoustic-ai/bacpipe` is Apache-2.0. The abstract gives no per-taxon results. Kather et al. 2025 (arXiv 2504.06710) compares embeddings from 15 bioacoustic models, on bird and frog data per bacpipe docs. — [arXiv 2604.11560](https://arxiv.org/abs/2604.11560); [arXiv 2504.06710](https://www.arxiv.org/abs/2504.06710)

### Inferences
- **Rain.** For rain, a linear probe on Perch 2.0, BirdNET+ V3.0 or AudioProtoPNet embeddings is well supported indirectly by ESC-50 accuracy of 0.83–0.91.
- **Spider monkeys.** For long-range primate calls such as spider-monkey whinnies, gibbons are the only benchmarked proxy. The large spread there (0.765–0.919 AUC) argues for testing several encoders, and for a prototype or attentive head on Perch 2.0, since its prototype probe beats its linear probe on gibbons.
- **Gunshots.** There is no benchmark evidence for bioacoustic embeddings on gunshots. The relevant evidence is the CLAP study (Q4) and Perch 2.0 / BirdNET V3 logits (Q1–Q2).

### Gaps
- **Untested encoders.** No published linear-probe or few-shot result was found on Ateles or any Neotropical primate, on gunshots, or on rain in PAM for these encoders: AVES / ESP-AVES2, BirdSet ConvNeXt, AudioProtoPNet, Bird-MAE, ProtoCLR, animal2vec, BioLingual, Perch.
- **Benchmarks not checked.** The BioDCASE 2025 and 2026 task lists, the full BirdSet tasks and the bacpipe paper's evaluation datasets were not checked.

## Q6. Few-shot and agile approaches applied to gunshots, rain or primates

### Takeaway
Few-shot evidence on these targets is thin. It comes from the CLAP gunshot study, from probes on gibbons (BEANS / probeBench), and from Perch's stated intent for few-shot and agile modeling. No DCASE few-shot or agile-modeling study on gunshots, rain or Neotropical primates was found.

### Cited Findings
- **Perch 2.0's intended use.** The model is meant to be frozen, with "clustering, nearest-neighbor search, few-shot learning, and agile modeling" downstream. Validation includes linear transfer tasks with 16 examples per class. — [Perch 2.0](https://arxiv.org/html/2508.04665v2)
- **Few-shot CLAP probe on gunshot subtypes.** Macro-F1 goes from 0.468 (1-shot) to 0.717 (50-shot). An open-set class added from one sentence reached 0.064 accuracy; a stored one-example prototype reached 0.172. — [MDPI Future Internet 2026](https://www.mdpi.com/1999-5903/18/11/612)
- **Nearest-centroid on Perch embeddings, elephants.** A 2026 preprint finds a parameter-free nearest-centroid classifier on Perch embeddings data-efficient for elephant vocalisations. This is evidence of few-shot transfer to large-mammal calls, not primates. Read via search summary only. — [arXiv 2608.14824](https://arxiv.org/html/2608.14824v1)
- **Few-shot on bird embeddings.** Ghani et al. show linear probes on bird embeddings stay ahead of AudioSet embeddings as k drops from 256 to 4 per class. — [Sci Rep 2023](https://pmc.ncbi.nlm.nih.gov/articles/PMC10739890/)

### Inferences
- **How to start with few labels.** With a handful of local positives, prototype or nearest-centroid heads on Perch 2.0 or BirdNET+ V3.0 embeddings are the documented starting point for gunshots, rain and Ateles. The CLAP study's few-shot curves suggest gains continue past 50 examples.

### Gaps
- **DCASE few-shot.** The DCASE 2021–2024 Task 5 dev and eval sets were not checked for primates, gunshots or rain. No published result on these targets was found.
- **Agile modeling.** The Agile Modeling paper (Dumoulin et al.) and Perch-hoplite demos were not read; no gunshot, rain or primate use of them was found.

## Q7. Field evaluations of BirdNET's "Gun" class (or similar logits) on PAM data

### Takeaway
No peer-reviewed study measuring BirdNET's `Gun_Gun` (V2.4) or `Gun` (V3.0) precision or recall on field PAM data was found. Evidence is limited to the class definitions and user reports of non-bird false positives.

### Cited Findings
- **Class definitions.** BirdNET documentation lists `Gun_Gun` among the 11 V2.4 non-event classes and `Gun` among the 16 V3.0 non-animal classes, without per-class performance. — [faq.rst](https://raw.githubusercontent.com/birdnet-team/BirdNET-Analyzer/main/docs/faq.rst)
- **Label-noise study.** A 2025 study of label noise in BirdNET uses non-target classes including gun, engine and siren. Only its listing was seen; the full text was not read. — [ResearchGate](https://www.researchgate.net/publication/397408210_Investigating_misclassification_in_bird_sounds_The_adverse_effect_of_label_noise_on_BirdNET)
- **User reports.** BirdNET-Go users report sirens, horns and trains producing false bird detections, and note that the only non-bird class acted on is Dog. — [birdnet-go issue #1425](https://github.com/tphakala/birdnet-go/issues/1425)
- **Dedicated gunshot detectors.** The tropical-forest gunshot literature found (Katsis et al. 2022, Belize: 597 gunshots, 28,195 background sounds, two-step recall about 0.80) uses dedicated CNNs, not BirdNET logits. Dedicated detectors are outside this note's scope. — [Ecological Indicators 2022](https://www.sciencedirect.com/science/article/pii/S1470160X22006008)

### Inferences
- **Validate before use.** Any use of BirdNET Gun, Perch 2.0 `Gunshot_and_gunfire` or AudioSet `Gunshot, gunfire` logits on French Guiana PAM needs local validation. Thunder and other impulsive sounds are the expected main confusions (55.0% clip-level FPR for thunderstorms with LAION-CLAP in the CLAP study).

### Gaps
- **Field validation.** No field precision or recall exists for BirdNET `Gun`, for Perch 2.0 `Gunshot_and_gunfire`, `Rain` or `Ateles paniscus`, or for YAMNet `Gunshot, gunfire` or `Rain` in tropical PAM.
