# Automated detection of non-human primate vocalisations in PAM (all primates except Ateles; general methods)

Scope note: notes compiled 2 December 2026 from web sources. Numbers are copied as published with their test conditions; "(secondary)" means the figure was read in another paper's summary, not in the original; "(abstract/snippet only)" means the full text could not be opened. Ateles is covered by another researcher and is deliberately left out.

## 1. Reviews of primate PAM and automated primate call detection

### Takeaway
There is no systematic, quantitative meta-review of primate call detectors; the closest things are a 2024 narrative ML review in *American Journal of Primatology* (Cauzinille et al.), a 2021 methods comparison for tropical-forest monitoring (Zwerts et al.), the 2015 Taï Forest evaluation papers (Heinicke et al.; Kalan et al.), and a useful 25-study inventory table in Batist et al. 2024 that labels each primate PAM study by method (template matching, SVM+GMM, HMM, clustering, deep learning).

### Cited Findings
- Cauzinille, Favre, Marxer & Rey (2024), "Applying machine learning to primate bioacoustics: Review and perspectives", *American Journal of Primatology* (DOI 10.1002/ajp.23666): narrative review going from simple supervised methods to self-supervised models; it reports strong results for denoising, selecting and segmenting recordings, and classifying species and call types, and it also covers comparative linguistics (abstract only; the author list came from an aggregator and should be checked) — [Wiley](https://onlinelibrary.wiley.com/doi/10.1002/ajp.23666); [OUCI record](https://ouci.dntb.gov.ua/works/4NKwPdvl)
- Zwerts et al. (2021), "Methods for wildlife monitoring in tropical forests: Comparing human observations, camera traps, and passive acoustic sensors", *Conservation Science and Practice* 3(12): e568: a practitioner-oriented comparison framed around target species, population metrics, identification effort and cost, and it explicitly does not declare one method superior (abstract only) — [JCU repository](https://researchonline.jcu.edu.au/72834/)
- Heinicke et al. (2015), "Assessing the performance of a semi-automated acoustic monitoring system for primates", *Methods in Ecology and Evolution*: Taï NP (Côte d'Ivoire), 20 ARUs, 12 851 h. Loud calls of *Cercopithecus diana* and *Colobus polykomos* were detected with recall 50% and 42% respectively. Confirming presence with P > 0.999 required 2 h (Diana) and 7 h (king colobus) of recordings. Manually removing false positives took only 3.5% of the time a human would need to collect and process the same data (abstract via search snippet) — [MEE](https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210X.12384)
- The same Heinicke et al. 2015 system is summarised by Pérez-Granados & Schuchmann 2021: 32–49% of Diana and king colobus calls were detected, against 0–11% of red colobus (*Procolobus badius*) and chimpanzee calls. The authors explain the low rates by short, low-intensity calls (red colobus) and high inter-individual variability (chimpanzee) (secondary). Note that 32–49% does not match the 50%/42% of the abstract — [Pérez-Granados & Schuchmann 2021 PDF](https://www.wildlifeacoustics.com/uploads/backgrounds/Perez-Granados-2020-PAM-of-howler-monkey.pdf)
- Kalan et al. (2015), "Towards the automated detection and occupancy estimation of primates using passive acoustic monitoring", *Ecological Indicators* 54: 217–226: a customised algorithm detected chimpanzee buttress drumming and loud calls of Diana and king colobus monkeys at Taï and fed occupancy models. Time of day had the strongest effect on drum detection; temperature and, likely, poaching pressure affected Diana loud-call detection (snippet only; no recall/precision values retrieved) — [Kalan 2015 PDF record](https://www.eva.mpg.de/documents/Elsevier/Kalan_Towards_EcoIndica_2015_2116921.pdf)
- Batist et al. 2024, Table 1 ("Passive acoustic monitoring studies with primates", compiled May 2023 from Google Scholar and Web of Science) labels the method of each study. Heinicke 2015, Kalan 2015 and Kalan 2016: SVM + GMM. Enari 2019 (Japanese macaque): HMM. Spillmann 2015 (Bornean orangutan, acoustic localisation): HMM. Do Nascimento 2021 (howler) and Markolf 2022 (fork-marked lemur): template matching. Clink & Klinck 2021: clustering. Deep learning: Dufourq 2021, Ravaglia 2023, Tzirakis 2020 (Bornean gibbon CNN), Wang 2022 (Hainan gibbon), Bergler 2022, Wood 2023 (BirdNET) and Lawson 2023. The remaining studies (Crunchant 2020, Piel 2018, Pérez-Granados & Schuchmann 2021, Vu & Tran 2019, Zambolli 2023, Bittencourt 2023) used no automated deep-learning detection — [Batist et al. 2024 PDF](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)
- Enari et al. 2019 (Ecological Indicators; deer and Japanese macaques compared with camera traps): fully automated recognisers produced numerous false positives when calls varied, and adding manual validation improved recall (snippet only) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S1470160X18309257)

### Inferences
- The field is dominated by single-species, single-site case studies with heterogeneous metrics: per call, per recording, per second, per file, mAP, UAR. Cross-study comparison of numbers is therefore only indicative. Pérez-Granados & Schuchmann make this caveat explicitly: their recall is per recording, Heinicke's is per call.
- The evolution of methods is clear. Before 2020: SVM/GMM, HMM, template matching, Kaleidoscope clustering. From 2020: CNNs (ImageNet transfer). From 2023: bird-model embeddings (BirdNET, Perch) and fine-tuned audio transformers.

### Gaps
- I could not find a primate-specific PAM review by Pérez-Granados & Schuchmann; their 2021 AJP paper is an empirical howler study with a short literature comparison. The full text of the Cauzinille 2024 review was blocked (HTTP 403), so I have no tables or recommendations from it.
- Full texts of Heinicke 2015 and Kalan 2015 were unreachable (404/403), so I have no detection-distance curves, precision values or feature details from them.

## 2. Gibbons (Hylobatidae)

### Takeaway
Gibbons are the best-documented primate detection case and the only one with direct method comparisons. A band-limited energy detector with SVM on MFCC works for northern grey gibbons (F1 0.78 on a test set) but fails for crested gibbons. ImageNet CNNs (ResNet) reach F1 ≈ 0.78–0.82 on independent wide arrays. BirdNET embeddings outperform CNNs when there are few training samples, while ResNet50 catches up beyond about 200 calls. On BEANS Hainan gibbons, Perch 2.0 is the best frozen embedding reported (mAP 0.516). Absolute mAP on this sparse detection task nevertheless stays low.

### Cited Findings
- Clink, Kier, Ahmad & Klinck (2023), "A workflow for the automated detection and classification of female gibbon calls from long-term acoustic recordings", *Frontiers in Ecology and Evolution* 11 — [Frontiers](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1071640/full)
  - Setup: northern grey gibbon (*Hylobates funereus*), Danum Valley (Sabah), 11 Swift recorders on a 750 m grid. Detector: band-limited energy detector at 0.5–1.6 kHz (15th quantile threshold, events ≥ 5 s). Classifiers: SVM (radial kernel) and random forest (10 000 trees). Features: 12 MFCCs with deltas averaged over 8 windows, plus duration (177 values).
  - Data: training set 433 female calls and 1 006 noise events; validation and test sets 24 h each; more than 4 500 h processed.
  - Results: validation SVM precision 0.94 ± 0.05, recall 0.71 ± 0.12, F1 0.8 ± 0.09, AUC 0.83. Test (24 h): F1 = 0.78 at threshold 0.90 (precision 0.88, recall 0.71). Full run: 4 771 detections, 3 662 true positives, 1 109 false positives (precision 0.77).
  - Training size: performance plateaued above 160 clips per class, and 40 calls gave SVM F1 = 0.70. Unsupervised clustering did not separate true from false positives (affinity propagation, NMI = 0.03).
  - Code: github.com/DenaJGibbon/Workflow-for-automated-detection-and-classification-gibbon-calls.
- Clink et al. (bioRxiv, posted 22 Aug 2024; a v2 exists), "Benchmarking automated detection and classification approaches for monitoring of endangered species: a case study on gibbons from Cambodia" — [bioRxiv PDF](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf)
  - Setup: southern yellow-cheeked crested gibbon (*Nomascus gabriellae*), Jahoo (Cambodia). Methods compared: SVM + MFCC, Koogu, ResNet50 (ImageNet) and a classifier on BirdNET v2.4 embeddings.
  - Data: training 213 gibbon / 2 130 noise clips; test 118 gibbon / 5 684 noise 12-s clips, plus 10 h of 1-h files, all from a different array than training.
  - Results: ResNet50 F1 0.83 against BirdNET 0.71 (multi-class models). SVM + MFCC had "very poor performance". Koogu was slightly below the transfer-learning approaches.
  - Training size: BirdNET embeddings beat ResNet50 at small training sizes, where ResNet50's AUC-ROC fell below 0.5. ResNet50 matched BirdNET with more samples. Koogu and ResNet50 were acceptable only above about 200 gibbon samples, and Koogu did not converge on very small sets.
  - Generalisation (Vietnam, *N. annamensis*, 45 gibbon / 173 noise clips): BirdNET beat ResNet50, and multi-class models beat binary models in most cases.
  - Code and data: github.com/DenaJGibbon/BirdNET-Performance-Comparison; zenodo.org/records/12706803. ResearchGate lists a retitled version: "Benchmarking for the automated detection and classification of southern yellow-cheeked crested gibbon calls from passive acoustic monitoring data".
- Clink et al. (2025), "Automated Detection of Gibbon Calls From Passive Acoustic Monitoring Data Using Convolutional Neural Networks in the 'Torch for R' Ecosystem", *Ecology and Evolution* 15(7): e71678 — [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389)
  - Methods: AlexNet, VGG16/19, ResNet18/50/152 (ImageNet), fine-tuned or head-only, on 12-s windows with 6-s overlap. Training clips: 502 gray gibbon / 2 254 noise (Danum) and 213 crested gibbon / 2 130 noise (Jahoo).
  - Generalisation test (Maliau Basin, Dakrong): crested gibbon ResNet50 multi-class F1 0.86 (precision 1.00, recall 0.76) against BirdNET binary F1 0.87 (precision 0.93, recall 0.81) and BirdNET multi-class 0.34. Gray gibbon AlexNet multi-class F1 0.90 against BirdNET binary 0.86.
  - Final test on wide arrays, ResNet50 multi-class at the best-F1 threshold: crested F1 0.82 (precision 0.89, recall 0.75, FPR 0.005); gray F1 0.78 (precision 0.83, recall 0.73, FPR 0.020).
  - Full deployment at threshold 0.90: 285 of 3 046 detections were false positives at Danum (precision ≈ 0.90) and 203 of 1 919 at Jahoo (≈ 0.89).
  - Lessons: multi-class beat binary, fine-tuning beat head-only training, and colour-jitter augmentation helped. Train/validation F1 (≈ 0.95–1.0) overstated wide-array performance.
  - Speed: about 3 min per 1-h file on an Apple M2 Max.
  - Code: github.com/DenaJGibbon/torch-for-R-gibbons, with the R packages gibbonNetR v1.0.1 and gibbonR v1.0.0 (band-limited energy detector).
- Dufourq et al. (2021), "Automated detection of Hainan gibbon calls for passive acoustic monitoring", *Remote Sensing in Ecology and Conservation* 7(3): 475–487 — [PDF](https://www.wildlifeacoustics.com/uploads/backgrounds/Dufourqetal-et-al-2021-Automated-detection-of-Hainan-gibbon-calls-for-passive-acoustic-monitoring.pdf)
  - Data: 8 SM3 recorders, about 6 000 h recorded at 9 600 Hz. 32 × 8-h files were labelled by hand (1 246 gibbon phrases). Input: 10-s windows on mel spectrograms. After augmentation, 5 697 presence and 5 697 absence segments were used for training.
  - Results on 72 h of test recordings (2 231 presence and 23 689 absence segments): the 2-D CNN with augmentation and post-processing reached accuracy 99.37%, sensitivity 98.30%, precision 85.30% and F1 90.55%. Without post-processing, F1 was 72.18%; without augmentation either, F1 was 53.14%. 1-D CNNs on waveform did worse, F1 ≤ 46.36%.
  - The abstract gives per-second false-positive and false-negative rates of 1.5% and 22.3%.
  - Post-processing (connected components of at least 20 segments) cut an 8-h recording to about 22 min of manual review and missed no calling bout over 72 h. Augmentation improved specificity by 5.6%, a 79% relative reduction in false positives.
  - Code: github.com/emmanueldufourq/GibbonClassifier; data at Zenodo 10.5281/zenodo.3991714.
- Dufourq, Batist, Foquet & Durbach (2022), "Passive acoustic monitoring of animal populations with transfer learning", *Ecological Informatics* 70: 101688. The study compared 12 ImageNet-pretrained CNNs on 4 PAM datasets (Hainan gibbon, black-and-white ruffed lemur, Thyolo alethe, pin-tailed whydah). ResNet152V2 "had consistently high performance with relatively few training samples (25 samples) and achieved an F1 score of ~0.8 for gibbons and lemurs". Fine-tuning the feature extractor was better than freezing it when more than 25 samples were available (secondary, via Clink et al. 2024 arXiv; the original PDF was blocked) — [Clink et al. arXiv 2407.09976](https://arxiv.org/pdf/2407.09976); [St Andrews record](https://research-portal.st-andrews.ac.uk/en/publications/passive-acoustic-monitoring-of-animal-populations-with-transfer-l/)
- Owens et al. (2024), "Automated detection of Bornean white-bearded gibbon (*Hylobates albibarbis*) vocalisations using an open-source framework for deep learning", *JASA* 156(3): 1623–1632 (bioRxiv v2) — [bioRxiv](https://www.biorxiv.org/content/10.1101/2024.04.15.589517.full); [Crossref](https://api.crossref.org/works/10.1121/10.0028268)
  - Setup: 8 SM4 recorders, Central Kalimantan. 300 h were reviewed by hand, giving 1 611 great calls. Training: 210 h and 1 089 calls. Test: 90 h and 522 calls. Model: Koogu v0.7.2 with a "quasi-DenseNet".
  - Final test at threshold 0.78: 535 detections, 511 true positives, 24 false positives and 133 false negatives, so precision 0.96, recall 0.79, F score 0.87. The TP + FN count (644) does not reconcile with the 522 test calls, an inconsistency in the source.
  - Recall by call quality: 98% of "clear" calls, 73% of "faint" calls and 44% of "very faint" calls.
  - Speed: 19 s of processing per hour of audio.
  - Data: Zenodo 10.5281/zenodo.10926304.
- BEANS (Hagiwara et al., 2022, arXiv 2210.12300), "BEANS: The Benchmark of Animal Sounds" — [arXiv PDF](https://arxiv.org/pdf/2210.12300)
  - Dataset: "hainan-gibbons" detection task taken from Dufourq et al. (14 × 8-h files, 3 call types, 9.6 kHz, 4-s windows, one third of the chunks sub-sampled). Splits: 6 files for training, 3 for validation, the rest for testing.
  - mAP on gibbons: pretrained ResNet18 0.316 (best); ResNet152 (random initialisation) 0.248; pretrained ResNet152 0.230; ResNet50 (random) 0.215; VGGish 0.150; SVM 0.039; logistic regression 0.006.
  - The authors attribute the low detection scores (rfcx, gibbons) to sparse targets and few annotations.
- Perch 2.0 (2025), "Perch 2.0: The Bittern Lesson for Bioacoustics" (arXiv 2508.04665), Table 6, BEANS "hainan gibbons" mAP: Perch 2.0 0.516 (Peak., PP) and 0.452 (Peak., LP); Perch 2.0 Phase I 0.434; BioLingual (fine-tuned) 0.376; AVES-Bio 0.284; Perch 1.0 0.146; NatureLM-Audio 0.005; BirdNET not reported. The training data include 15 389 Mammalia recordings (Xeno-canto 1 323, iNaturalist 9 074, Tierstimmenarchiv 4 992) and FSD50K. The paper does not say whether primate output classes exist — [arXiv HTML](https://arxiv.org/html/2508.04665v2)
- Lakdari, Ahmad, Sethi, Bohn & Clink (2024), "Mel-frequency cepstral coefficients outperform embeddings from pre-trained convolutional neural networks under noisy conditions for discrimination tasks of individual gibbons", *Ecological Informatics* 80. Twelve female northern grey gibbons were rebroadcast and re-recorded at up to about 400 m. The comparison covered MFCC, BirdNET, VGGish and Wav2Vec2 embeddings and acoustic indices. MFCC and BirdNET embeddings worked well at closer distances (abstract only; this is an individual-ID task, not detection) — [UMS eprints](https://eprints.ums.edu.my/id/eprint/44957)
- As summarised in Clink et al. 2024 (arXiv), automated detection or classification had been done for four gibbon species: *N. concolor* (Zhou et al. 2023), *N. hainanus* (Dufourq et al. 2020/2021), *H. albibarbis* (Owens et al. 2024) and *H. funereus* (Clink et al. 2023). Other PAM studies on *N. nasutus* (Wearn et al. 2024) and *N. gabriellae* (Vu & Tran 2019) were analysed manually (secondary) — [arXiv 2407.09976](https://arxiv.org/pdf/2407.09976)

### Inferences
- For a frozen-encoder and light-head template, the gibbon evidence supports two points. Bird-trained embeddings transfer to loud primate songs well enough to beat ImageNet CNNs at small n (BirdNET; Clink 2024). Among frozen embeddings, Perch 2.0 is markedly better than Perch 1.0 and AVES on the one public primate detection benchmark (BEANS gibbons).
- Gibbon detectors usually use long windows (10–12 s) and temporal post-processing (bout-level connected components). The 3 s (BirdNET) or 5 s (Perch) frame of embedding models therefore calls for a temporal aggregation step. Clink 2025 names the 3-s BirdNET window as a limitation for long calls.
- The gap between train/validation scores and scores on a spatially independent array (≈ 0.95 down to ≈ 0.78–0.82 F1) is a consistent warning. Test sets must come from different recorders or sites, and the noise-to-signal ratio of the test set strongly affects F1.

### Gaps
- I found no published head-to-head of Perch 2.0 vs BirdNET vs other bacpipe encoders on gibbon PAM data beyond the Perch 2.0 paper's own BEANS table. The full text of Dufourq 2022 was blocked (403), so its per-architecture numbers are secondary. Exact per-sample-size F1 values in Clink 2024 are only shown in figures.

## 3. African apes and monkeys (chimpanzee, Diana monkey, colobus, mandrill, guenons, mangabeys)

### Takeaway
Detecting chimpanzee vocalisations has historically been the hardest primate case: CRNN "detection performance" of 5% for vocalisations and 33% for drumming (Anders et al. 2021); recall of 0–11% in the 2015 Taï system. A 2026 multi-species detector (DeepForestSound, Kibale) changed the picture by LoRA-fine-tuning an AudioSet AST on about 8 000 chimpanzee annotations (AP 0.934). In the same study, off-the-shelf Perch v2 was poor on primates (AP 0.117–0.515). The ComParE 2021 primate corpus (Mefou sanctuary) is the main public multi-species primate dataset, but it is semi-captive.

### Cited Findings
- Anders, Kalan, Kühl & Fuchs (2021), "Compensating class imbalance for acoustic chimpanzee detection with convolutional recurrent neural networks", *Ecological Informatics* (arXiv 2105.12502). The CRNN pipeline was combined with spectrogram denoising, alternative loss functions and resampling. Results: "Detection performances of 33% for drumming and 5% for vocalization", described as more than a 7-fold increase over earlier published results. Standard binary cross-entropy worked best, denoising helped both target classes, and resampling had mixed effects. The metric and test conditions are not given in the abstract — [arXiv](https://arxiv.org/abs/2105.12502); [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S1574954121002144)
- Dubus et al. (arXiv 2604.08087, 9 April 2026), "DeepForestSound: a multi-species automatic detector for passive acoustic monitoring in African tropical forests, a case study in Kibale National Park" — [arXiv HTML](https://arxiv.org/html/2604.08087)
  - Targets: 3 primates (chimpanzee, *Colobus guereza*, *Lophocebus albigena*), 8 birds and elephants.
  - Training annotations: chimpanzee 8 131 (2 821 PAM from Sebitoli 2023, 608 handheld, 4 702 public datasets including the Central African Primate Vocalisation Dataset); colobus 6 456; mangabey 2 443; 46 043 vocalisations in total.
  - Semi-supervised labelling: RMS energy detection (+3 dB), then AST, Perch v2 or BirdNET embeddings, then UMAP and HDBSCAN, then manual validation of clusters.
  - Model: AST pretrained on AudioSet, fine-tuned with LoRA (1.04 M trainable parameters out of 88.30 M).
  - Test: Sebitoli 2025, 1 200 one-minute files from 20 sites not used in training (positive files: chimpanzee 115, colobus 116, mangabey 98).
  - Best F1 / AP: chimpanzee 0.895 / 0.934 (DFS), 0.717 / 0.777 (DFS-Linear, frozen AST + linear layer), 0.439 / 0.477 (Perch v2). Mangabey 0.969 / 0.986 (DFS), 0.796 / 0.838 (DFS-Linear), 0.182 / 0.117 (Perch v2). Colobus 0.931 / 0.973 (DFS), 0.733 / 0.820 (DFS-Linear), 0.540 / 0.515 (Perch v2).
  - The paper says Perch v2 was applied "following the official pretrained model" on raw audio, with no probe mentioned, so it was most likely used off the shelf (unconfirmed). The authors blame under-representation of these taxa in large training sets. On birds, Perch v2 roughly tied DFS (mean AP 0.904 vs 0.896).
  - Code: github.com/MNHN-OFVI/DFS--multi-species-automatic-detector-for-pam-in-african-tropical-forests.
- Zwerts, Treep, Kaandorp, Meewis, Koot & Kaya (2021), "Introducing a Central African Primate Vocalisation Dataset for Automated Species Classification" (arXiv 2101.10390) — [ar5iv](https://ar5iv.labs.arxiv.org/html/2101.10390)
  - Recordings: Mefou Primate Sanctuary (Cameroon, semi-natural enclosures), AudioMoth at 48 kHz, 1 112 h over 32 days.
  - Annotated calls: chimpanzee 6 652, mandrill 2 623, red-capped mangabey 627, guenon spp. 476.
  - Method: MFCC + RASTA-PLP functionals (1 140 features) and a kernel ELM, with a temporal 3:1:1 split.
  - Test UAR: 0.821–0.823 for 4 classes, 0.698–0.707 for 5 classes (with background).
  - The dataset became the ComParE 2021 Primate Sub-Challenge (four species vs background, scored with UAR) — [ComParE 2021 paper, arXiv 2102.13468](https://arxiv.org/abs/2102.13468)
- Bergler et al. (2022), "ANIMAL-SPOT enables animal-independent signal detection and classification using deep learning", *Scientific Reports* 12: 21966. The 10 species plus 1 genus include the ComParE primate data (chimpanzee, mandrill, red-capped mangabey, guenon, according to Batist et al. 2024, Table 1). Mean test accuracy for target-signal segmentation was 97.9%, and 96.6% / 92.7% for multi-class species and call-type classification. Primate-specific numbers were not retrieved — [SDU portal](https://portal.findresearcher.sdu.dk/en/publications/animal-spot-enables-animal-independent-signal-detection-and-class/); [Batist et al. 2024](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)
- Jiang, Soldati, Schamberg, Lameira & Moran (2023), "Automatic Sound Event Detection and Classification of Great Ape Calls Using Neural Networks", ICPhS 2023: wav2vec 2.0 + LSTM on orangutan, chimpanzee and bonobo datasets. The abstract only claims "high accuracy" and gives no numbers; code is released — [arXiv](https://arxiv.org/abs/2301.02214)
- Chitayat (University of Amsterdam PhD, 2024) built a deep-learning pant-hoot detector for Mahale (Tanzania). The news coverage stresses that pant-hoots are variable and that labelled data were the bottleneck, but gives no metrics — [UvA news](https://www.uva.nl/nieuws/2024/deep-learning-can-help-protect-chimpanzees)

### Inferences
- Chimpanzee vocalisations (variable, overlapping, rare) remain much harder than stereotyped long calls. The 2026 result suggests the remedy is volume (thousands of annotations, partly harvested by clustering embeddings) plus fine-tuning, not a frozen head alone. Frozen AST + linear reached AP of only 0.78–0.84 against 0.93–0.99 after LoRA fine-tuning.
- For a light head on frozen Perch 2.0, DFS shows that Perch's *off-the-shelf* primate outputs are unreliable. It does not test a Perch-embedding linear probe, so the question of Perch embeddings plus a head on African primates remains open.

### Gaps
- I did not find the official ComParE 2021 Primate Sub-Challenge baseline/winner UAR or the follow-up results (e.g. the 2023 LMU binary pre-sorting paper). Crunchant et al. 2020 (Issa Valley, chimpanzees; acoustic sensors vs camera traps) could not be opened (404), so its detection rates and distances are missing. I found no automated detector paper specific to mandrills, Diana monkeys after 2015, or guenons in the wild.

## 4. Lemurs (indri, ruffed lemurs, others)

### Takeaway
Lemur loud calls (indri songs, ruffed-lemur roar-shrieks) are well suited to PAM. A custom CNN on one-third-octave energy features reached accuracy > 90% and recall > 80% for indri over about 11 000 h. An ImageNet ResNet152V2 tuned for recall reached recall 0.94 and F1 0.70 for ruffed lemurs, with as few as 139 training files and iterative mining of false positives. A 2026 study retrained BirdNET for both species over 55 091 recordings.

### Cited Findings
- Ravaglia et al. (2023), "There You Are! Automated Detection of Indris' Songs on Features Extracted from Passive Acoustic Recordings", *Animals* 13(2): 241 — [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC9855168/)
  - Data: Maromizaha (Madagascar), 66 443 ten-minute recordings (about 11 074 h; AudioMoth and SM4) labelled per recording, with 9.3–13.7% positive.
  - Input: a 30 × 18 matrix of one-third-octave band energies (every 20 s). The CNN also gets sine and cosine encodings of hour and week.
  - Results: AM 2019 test before augmentation: accuracy 0.94 ± 0.01, precision 0.85 ± 0.04, recall 0.69 ± 0.02, F1 0.76 ± 0.02. After augmentation: precision 0.59, recall 0.82, F1 0.69. Transfer learning to 2020/21 sets used 5% of the data for training. Headline claim: "accuracy >90% and recall >80%".
  - Recall was prioritised and false positives were removed by hand. No code was released.
- Batist, Dufourq, Jeantet, Razafindraibe, Randriamanantena & Baden (2024), "An integrated passive acoustic monitoring and deep learning pipeline for black-and-white ruffed lemurs (*Varecia variegata*) in Ranomafana National Park, Madagascar", *American Journal of Primatology* e23599 — [PDF](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)
  - Data: about 2 300 h recorded. Input: 4-s windows (1-s overlap) as mel spectrograms. Model: ResNet152V2 (ImageNet) with a new head.
  - The training set was enlarged in 3 rounds by adding the model's false positives. Final set: 195 files (114 h) annotated; 139 training files (about 84 h; 4 856 presence and 6 979 absence windows); 56 validation files (about 38 h; 119 presence events).
  - Validation: precision 55.7%, recall 94.1%, F1 0.70. That meant 89 false positives (about 6 min to verify), 7 false negatives and 112 true positives.
  - Precision by recorder: 87.9% (S1), 91.0% (S2), 23.0% (SM, near a river).
  - PAM outperformed in-person observation.
  - Code: github.com/AIMS-Research/research_za/tree/main/bioacoustics_ruffed_lemurs; data at zenodo.org/record/7956064.
- Ferrario et al. (2026), "BirdNET: Automated Detection for Monitoring Critically Endangered Lemurs from the Maromizaha Forest" (venue not confirmed): BirdNET was retrained for *Indri indri* and *Varecia variegata* on 55 091 recordings (2020–2023), and indri activity peaked at 08:00–09:00. National Geographic (Oct 2026) reports a PAM density estimate of 5.55 indri groups/km², against 6.17 known habituated groups/km², after accounting for cue rate, detection probability and false positives (abstract and news only; no precision/recall retrieved) — [IRIS UniTo](https://iris.unito.it/handle/2318/2133058); [National Geographic](https://www.nationalgeographic.com/animals/article/indri-acoustic-monitoring)
- Dufourq et al. 2022: ResNet152V2 with about 25 training samples reached F1 ≈ 0.8 on the ruffed-lemur dataset (secondary) — [arXiv 2407.09976](https://arxiv.org/pdf/2407.09976)
- Lomas et al. (2025, preprint) propose a lightweight Hopfield network as an alternative to data-hungry CNNs for captive ruffed lemur calls (snippet only) — [arXiv 2511.11615](https://arxiv.org/html/2511.11615v1)
- Markolf et al. 2022 (pale fork-marked lemur, *Phaner pallescens*, Kirindy) used template matching to determine the sampling effort needed to confirm presence (from Batist 2024, Table 1) — [Batist et al. 2024](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)

### Inferences
- The ruffed-lemur pipeline (iteratively adding the model's own false positives as negatives, and choosing an operating point for recall) is a directly transferable recipe for rare, loud calls in tropical rainforest. So is the indri approach of adding time-of-day and season covariates.
- Site-specific noise (a river) can collapse precision (91% down to 23%), so thresholds or heads may need per-site calibration.

### Gaps
- I could not access the Ferrario 2026 full text (403), so BirdNET-retrained lemur metrics and the training size are unknown.

## 5. Neotropical primates (howlers, titis, tamarins/marmosets, uakaris, capuchins, sakis; Amazonia / Guiana Shield)

### Takeaway
Neotropical work is sparse and mostly non-neural. Howler roars are reliably found by Kaleidoscope or ARBIMON recognisers (recall 81–89%) but poorly by template cross-correlation in one Guiana Shield site (recall 42%, precision 100%, Viruá). Titi duets reached F1 0.72 with monitoR binary point matching once the 64 faintest of 81 duets were excluded (the first pipeline found 19 of 81), with a detection radius of about 125–200 m. A pied tamarin detector built on Perch embeddings with a one-class SVM reached precision 0.86 but only 0.31 recall cross-site. Kaleidoscope clustering for red uakaris gave precision 0.0035. I found nothing automated for capuchins, squirrel monkeys or sakis in the wild.

### Cited Findings
- Pérez-Granados & Schuchmann (2021), "Passive acoustic monitoring of the diel and annual vocal behavior of the Black and Gold Howler Monkey", *American Journal of Primatology* 83(3): e23241 — [PDF](https://www.wildlifeacoustics.com/uploads/backgrounds/Perez-Granados-2020-PAM-of-howler-monkey.pdf)
  - Setup: *Alouatta caraya*, Pantanal, one station over a full year. Kaleidoscope Pro with signal parameters (frequency 100–800 Hz), widened on purpose to catch weaker roars, produced 39 021 candidate sounds, all checked by hand.
  - Effort: about 42 working hours (9 h automatic scanning, 33 h manual review) for 2 011 recording hours, i.e. about 2% of recording time. The species was detected in 211 recordings.
  - Recall: 89.2% per recording, measured on 100 hand-checked 15-min recordings. Misses were distant, faint roars. Precision was not estimable.
  - The paper cites Aide et al. 2013 (ARBIMON), which detected 81.3% of mantled howler (*A. palliata*) calls (35 of 43), and notes that *A. caraya* roars are audible beyond 4 km (Covert 2019).
- Do Nascimento, Pérez-Granados & Beard (2021), "Passive Acoustic Monitoring and Automatic Detection of Diel Patterns and Acoustic Structure of Howler Monkey Roars", *Diversity* 13(11): 566 — [MDPI](https://www.mdpi.com/1424-2818/13/11/566)
  - Setup: Guianan red howler (*A. macconnelli*), Viruá NP (Roraima, Brazil; Guiana Shield). 6 ARBIMON recorders ran 24 h a day; about 5 400 h were scanned.
  - Method: monitoR spectrogram cross-correlation templates, score threshold 0.4. The gold standard was 146 howling bouts (10 days per group, 720 h).
  - Results: 171 bouts detected; recall 42%, precision 100% (TP 61, FP 0, FN 85). Faint calls were missed.
  - The detection rate was 0.03 bouts/h, against 0.06–0.14 in other howler studies.
- Wood, Barceinas Cruz & Kahl (2023), "Pairing a user-friendly machine-learning animal sound detector with passive acoustic surveys for occupancy modeling of an endangered primate", *American Journal of Primatology* 85(8): e23507. BirdNET "accurately and efficiently" detected *Alouatta pigra* in SE Chiapas (Mexico), enough to fit a single-season occupancy model, and the same data yielded up to 286 bird species (abstract only; no precision/recall retrieved) — [UKY record](https://scholars.uky.edu/en/publications/pairing-a-user-friendly-machine-learning-animal-sound-detector-wi/)
- van Kuijk, O'Brien, Clink, Blake & Di Fiore (2023), "Automated detection and detection range of primate duets: a case study of the red titi monkey (*Plecturocebus discolor*) using passive acoustic monitoring", *Frontiers in Ecology and Evolution* 11 — [Frontiers](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1173722/full)
  - Setup: Tiputini (Ecuador, Yasuní). Method: monitoR binary point matching with 7 duet templates plus *Alouatta seniculus* templates to suppress false positives.
  - Results: on 1 099 ten-minute test files (81 duets), the best pipeline reached precision 0.75, recall 0.71, F1 0.72, but only after excluding the 64 faintest duets (12 of 17 found); the first pipeline found 19 of all 81. The Discussion gives precision 0.67, contradicting the Results. Recall was 1.0 for SNR > 10 dB but 12.6% (9 of 71) below 10 dB.
  - Range: detection radius of at least 125 m (home-range data) and 200 m (playback). Source level about 105 dB re 20 µPa at 1 m; attenuation 8 dB per doubling of distance.
  - Code: github.com/SoundScience/Automated-detection-and-detection-range-of-titi-monkey-duets.
- Colonna, Sobroza, Gordo, Nakamura & Frery (bioRxiv 2025.10.11.681843, v4 2026), "One-Class Bioacoustic Detector for Monitoring the Critically Endangered Pied Tamarin (*Saguinus bicolor*)" — [bioRxiv](https://www.biorxiv.org/content/10.1101/2025.10.11.681843.full)
  - Setup: Manaus. 5–10 kHz Butterworth band-pass filter, then Perch embeddings (EfficientNet-B1, 1 280-dimensional, i.e. Perch v1), then a one-class SVM with RBF kernel.
  - Data: 118 five-second call segments (82 for training, 36 for test) and 179 noise segments.
  - Results: held-out F1 above 97%; precision 0.86 on continuous audio. Cross-site (Mindú park): TPR 0.31, FPR 0.03, FNR 0.69. The detector also fed an occupancy model.
  - Code: github.com/juancolonna/Sauim; PyPI package sauim-detector.
- Bowler et al. (bioRxiv 2025.02.10.637398), "Toward passive acoustic occupancy surveys of rare red uakari monkeys (*Cacajao ucayalii*): using automatic signal recognition and cluster analysis to organize signals?" — [bioRxiv](https://www.biorxiv.org/content/10.1101/2025.02.10.637398.full)
  - Setup: Yavarí-Mirín (Peru), 19 SM4 recorders, 7 356 h. Kaleidoscope Pro cluster analysis (0.5–2 kHz, calls 0.5–15 s).
  - Results: 100 321 detections, of which 356 were true uakari calls after about 80 h of review (precision 0.0035). Detection probability was 0.068 and Ψ = 0.818.
  - Lessons: ranking by cluster centrality speeds review, and recorder spacing of 1.3–2 km may break occupancy closure.
- Muir et al. (2025), "Detection and classification of captive coppery titi monkey calls", *Bioacoustics* 34(4): 400–418. Recorded in UK zoos: 3 302 hand-labelled calls in 10 call types; an LSTM reached 0.95 accuracy for detection and 0.97 for classification. Related arXiv 2407.01452 (MFCC + BiLSTM) — [Cumbria repository](https://insight.cumbria.ac.uk/id/eprint/8860); [arXiv](https://arxiv.org/pdf/2407.01452)
- Other Neotropical PAM studies without automated detection, listed in Batist et al. 2024, Table 1: black-tufted marmosets in the Atlantic Forest (Bittencourt et al. 2023, mining-noise impact), black lion tamarin (Zambolli et al. 2023) and invasive marmosets in Tijuca (Zaluar et al. 2022) — [Batist et al. 2024](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)

### Inferences
- The only Guiana Shield primate detector found (Viruá, *A. macconnelli*) used a template matcher with low recall. Modern embedding-based detectors have not been published for Guiana Shield primates, which makes Neotropical primate detection with frozen encoders essentially untested ground.
- Howler roars co-occur with most Guianan primate calls and are long, loud and low-frequency. The titi study shows that explicitly modelling howlers as a confusable class reduces false positives, a lesson for any Neotropical primate head.

### Gaps
- No automated PAM detector was found for wild capuchins (*Cebus/Sapajus*), squirrel monkeys (*Saimiri*), sakis (*Pithecia*), Guianan tamarins (*Saguinus midas*) or any primate in French Guiana, Suriname or Guyana. Wood et al. 2023 precision and recall were not retrievable (403).

## 6. Generic tools and models applied to primates (ANIMAL-SPOT, BirdNET custom classifiers, Kaleidoscope, monitoR, Arbimon, Koogu, OpenSoundscape, foundation-model embeddings, few-shot)

### Takeaway
Every generic tool family has at least one primate application. Template matching (monitoR, ARBIMON pattern matching) and Kaleidoscope clustering are cheap but either miss faint calls or flood reviewers with false positives. Koogu, ImageNet CNNs (gibbonNetR, ResNet152V2) and ANIMAL-SPOT give F1 ≈ 0.7–0.9 with hundreds of calls. BirdNET custom classifiers and Perch embeddings are now used for gibbons, howlers, lemurs and tamarins. Few-shot benchmarks contain primate subsets (Hainan gibbon, lab marmoset).

### Cited Findings
- Template matching:
  - monitoR binary point matching for red titi duets gave F1 0.72, after excluding the 64 faintest of 81 duets — [van Kuijk et al. 2023](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1173722/full)
  - monitoR cross-correlation for Guianan red howlers gave recall 42% and precision 100% — [do Nascimento et al. 2021](https://www.mdpi.com/1424-2818/13/11/566)
  - ARBIMON (Aide et al. 2013) detected 81.3% of mantled howler calls (secondary) — [Pérez-Granados & Schuchmann 2021](https://www.wildlifeacoustics.com/uploads/backgrounds/Perez-Granados-2020-PAM-of-howler-monkey.pdf)
- Kaleidoscope Pro:
  - Signal-parameter recognizer for *A. caraya*: recall 89.2% per recording, about 2% of recording time spent on review — [Pérez-Granados & Schuchmann 2021](https://www.wildlifeacoustics.com/uploads/backgrounds/Perez-Granados-2020-PAM-of-howler-monkey.pdf)
  - Cluster analysis for red uakari: precision 0.0035 — [Bowler et al. 2025](https://www.biorxiv.org/content/10.1101/2025.02.10.637398.full)
- Band-limited energy detector + SVM/RF (R package gibbonR): F1 0.78 for grey gibbons — [Clink et al. 2023](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1071640/full). SVM + MFCC was "very poor" for crested gibbons — [Clink et al. 2024 bioRxiv](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf)
- Koogu (open-source TensorFlow framework):
  - White-bearded gibbon: F 0.87 — [Owens et al. 2024](https://www.biorxiv.org/content/10.1101/2024.04.15.589517.full)
  - Crested gibbon: max F1 0.66, did not converge with small sets, and training took more than 1 h against under 5 min for a BirdNET head — [Clink et al. 2024 bioRxiv](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf)
- BirdNET custom classifiers (heads on BirdNET v2.4 embeddings):
  - Gibbons: best at small n; binary model F1 0.87 on crested gibbon out-of-site — [Clink et al. 2024](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf); [Clink et al. 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389)
  - Yucatán black howler: occupancy model fitted from BirdNET detections — [Wood et al. 2023](https://scholars.uky.edu/en/publications/pairing-a-user-friendly-machine-learning-animal-sound-detector-wi/)
  - Indri and ruffed lemurs: BirdNET retrained — [Ferrario et al. 2026](https://iris.unito.it/handle/2318/2133058)
- Perch embeddings:
  - Perch v1 embeddings + one-class SVM for pied tamarin — [Colonna et al. 2025/26](https://www.biorxiv.org/content/10.1101/2025.10.11.681843.full)
  - Perch 2.0 frozen-embedding probes: BEANS Hainan gibbon mAP 0.516 against Perch 1.0 0.146 and AVES-Bio 0.284 — [Perch 2.0 paper](https://arxiv.org/html/2508.04665v2)
  - Perch v2 (apparently off the shelf) on African primates: AP 0.117–0.515 — [DeepForestSound 2026](https://arxiv.org/html/2604.08087)
- ANIMAL-SPOT (Bergler et al. 2022, *Sci Rep*): an animal-independent detection/classification toolkit tested on 10 species plus 1 genus, including the ComParE primate corpus; mean segmentation test accuracy 97.9% across datasets — [SDU portal](https://portal.findresearcher.sdu.dk/en/publications/animal-spot-enables-animal-independent-signal-detection-and-class/)
- Fine-tuned audio transformers: LoRA-fine-tuned AST (AudioSet) for chimpanzee, colobus and mangabey (AP 0.934–0.986), and wav2vec 2.0 + LSTM for great apes — [DeepForestSound](https://arxiv.org/html/2604.08087); [Jiang et al. 2023](https://arxiv.org/abs/2301.02214)
- Few-shot data and benchmarks:
  - The official DCASE few-shot task pages describe bird and mammal sets (BEANS lists its DCASE 2021 Task 5 data as "birds & mamm."; the DCASE 2023 snippet mentions BirdVox-DCASE-10h, a hyena dataset and 20 bird species). No primate subset could be confirmed in any official edition (snippets only) — [DCASE 2023 task](https://dcase.community/challenge2023/task-few-shot-bioacoustic-event-detection); [BEANS](https://arxiv.org/pdf/2210.12300)
  - FASD13 (Hoffman et al., Zenodo, July 2025, associated with arXiv 2503.00296) includes a Hainan gibbon subset (terrestrial PAM, 9 files, 72 h, 483 events, species target) and a laboratory common marmoset subset (10 files, 1.67 h, 1 369 events, call-type target) — [Zenodo FASD13](https://zenodo.org/records/15843741)
  - BEANS includes the Hainan gibbon detection task (best original baseline: pretrained ResNet18, mAP 0.316) — [BEANS](https://arxiv.org/pdf/2210.12300)

### Inferences
- For a template using frozen bacpipe encoders + light heads, the closest published analogues are: BirdNET-embedding heads on gibbons (Clink 2024), Perch 2.0 linear and prototype probes on BEANS gibbons, Perch v1 + one-class SVM on pied tamarin, and frozen AST + linear on African primates (DFS-Linear, AP 0.78–0.84). The consistent pattern is that frozen-encoder heads work at small n but plateau below fine-tuned models when thousands of labels exist.
- DFS's labelling pipeline (energy detector, embeddings, UMAP and HDBSCAN, then cluster validation) is a practical way to bootstrap primate annotations from unlabelled PAM with the same encoders.

### Gaps
- I found no published primate application of OpenSoundscape or Raven Pro band-limited energy detectors beyond their use as annotation tools. ANIMAL-SPOT's per-primate metrics were not retrievable. No bacpipe-style multi-encoder comparison on primate PAM was found.

## 7. Quantitative lessons: annotation needed, precision/recall achieved, detection range, false positives

### Takeaway
Usable detectors for loud, stereotyped primate calls were built with roughly 25–500 positive calls: about 25 with ImageNet ResNet152V2 (Dufourq 2022, secondary); a plateau above 160 per class with SVM+MFCC; BirdNET embeddings best below about 200 samples; CNNs need more than 200. Best published operating points are F1 ≈ 0.7–0.9 on independent test data. Recall drops sharply for faint calls (SNR < 10 dB, "very faint"), which effectively limits detection to about 125–200 m for titi duets, while gibbon and howler calls carry beyond 1 km.

### Cited Findings
- Annotation volume:
  - 40 grey-gibbon calls gave SVM F1 0.70, with a plateau above 160 clips per class — [Clink et al. 2023](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1071640/full)
  - BirdNET embeddings were better at small n; ResNet50 and Koogu needed more than 200 gibbon samples — [Clink et al. 2024](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf)
  - ResNet152V2 with about 25 samples reached F1 ≈ 0.8 for gibbons and lemurs (secondary) — [Clink et al. arXiv 2407.09976](https://arxiv.org/pdf/2407.09976)
  - Hainan gibbon: 1 246 phrases from 28 × 8-h files, with augmentation — [Dufourq et al. 2021](https://www.wildlifeacoustics.com/uploads/backgrounds/Dufourqetal-et-al-2021-Automated-detection-of-Hainan-gibbon-calls-for-passive-acoustic-monitoring.pdf)
  - White-bearded gibbon: 1 089 training calls from 210 h — [Owens et al. 2024](https://www.biorxiv.org/content/10.1101/2024.04.15.589517.full)
  - Ruffed lemur: 139 training files (84 h, 4 856 presence windows) after 3 hard-negative rounds — [Batist et al. 2024](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)
  - Pied tamarin: 82 training calls (one-class) — [Colonna et al.](https://www.biorxiv.org/content/10.1101/2025.10.11.681843.full)
  - African primates: 2 443–8 131 annotations per taxon for AP > 0.93 with fine-tuning — [DeepForestSound](https://arxiv.org/html/2604.08087)
- Precision, recall and false positives in deployment:
  - Grey gibbon full run: 1 109 false positives out of 4 771 detections (precision 0.77) — [Clink et al. 2023](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1071640/full)
  - Gibbon CNN at threshold 0.9: precision ≈ 0.89–0.90 over thousands of detections; recall could not be estimated at array scale — [Clink et al. 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389)
  - Ruffed lemur: precision 55.7% at recall 94.1%, i.e. about 6 min of false-positive checking per 38 h — [Batist et al. 2024](https://jeantetlorene.github.io/assets/pdf/batistetal2024.pdf)
  - Red uakari clustering: precision 0.0035 and about 80 h of review — [Bowler et al. 2025](https://www.biorxiv.org/content/10.1101/2025.02.10.637398.full)
  - Hainan gibbon post-processing: an 8-h file reduced to about 22 min of review — [Dufourq et al. 2021](https://www.wildlifeacoustics.com/uploads/backgrounds/Dufourqetal-et-al-2021-Automated-detection-of-Hainan-gibbon-calls-for-passive-acoustic-monitoring.pdf)
  - Taï primates: false-positive removal took 3.5% of manual effort — [Heinicke et al. 2015](https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210X.12384)
- Detection range and faint calls:
  - Titi duets: radius of at least 125 m (natural) and 200 m (playback); algorithm recall 1.0 at SNR > 10 dB (about 125 m) but 12.6% below 10 dB; source level about 105 dB re 20 µPa at 1 m; 8 dB loss per doubling of distance — [van Kuijk et al. 2023](https://www.frontiersin.org/journals/ecology-and-evolution/articles/10.3389/fevo.2023.1173722/full)
  - White-bearded gibbon recall by call quality: clear 98%, faint 73%, very faint 44% — [Owens et al. 2024](https://www.biorxiv.org/content/10.1101/2024.04.15.589517.full)
  - Gibbon loud calls carry "> 1 km" (Mitani 1985) and "several kilometers" (Geissmann 2002), as cited in [Clink et al. 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389)
  - Howler roars carry > 1 km, and *A. caraya* roars > 4 km (Covert 2019); misses were distant roars — [Pérez-Granados & Schuchmann 2021](https://www.wildlifeacoustics.com/uploads/backgrounds/Perez-Granados-2020-PAM-of-howler-monkey.pdf)
  - Individual-ID features (MFCC, BirdNET embeddings) degrade with distance in playbacks up to about 400 m — [Lakdari et al. 2024](https://eprints.ums.edu.my/id/eprint/44957)
- Sampling effort for presence: 2 h (Diana monkey) and 7 h (king colobus) of recordings gave P > 0.999 of detecting presence — [Heinicke et al. 2015](https://besjournals.onlinelibrary.wiley.com/doi/10.1111/2041-210X.12384)
- Gap between validation and deployment: F1 ≈ 0.95–1.0 on the train/validation split, against 0.78–0.82 on wide-array test sets with more noise clips — [Clink et al. 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12259389). For crested gibbons, performance "was highly dependent on the test dataset" — [Clink et al. 2024](https://www.biorxiv.org/content/10.1101/2024.08.17.608420.full.pdf)

### Inferences
- For a new loud-calling Neotropical primate, the literature suggests planning for at least a few hundred positive calls from several recorders and sites. Embedding heads are the best choice at the start, with hard-negative rounds and a held-out array or site test set; F1 ≈ 0.7–0.85 is a realistic target. Expect reported "range" to be governed by SNR (about 10 dB) rather than by a fixed distance.
- Per-recording or per-bout aggregation (presence per file or per hour) recovers much of the call-level recall loss (89% per recording for howlers, every bout found for Hainan gibbons), which matters if the end use is occupancy rather than call counts.

### Gaps
- No primate study found reports a full detection-probability-versus-distance curve for an automated detector, apart from the titi SNR split. Heinicke 2015 may contain one but was not accessible. No study systematically quantifies annotation needs for Perch 2.0 or other bacpipe encoders on primate calls.
