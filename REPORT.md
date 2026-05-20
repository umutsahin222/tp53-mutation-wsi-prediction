# Deep Learning-Based Prediction of TP53 Mutation Status from Breast Cancer Histopathological Whole-Slide Images Using Explainable AI

**Umut Şahin — 2200765020**

---

## Abstract

We built an end-to-end pipeline that predicts TP53 mutation status (Mutated vs. Wild-Type) directly from H&E whole-slide images (WSIs) of TCGA-BRCA. Working with a small cohort of 30 patients (22 WT, 8 Mut) on a 4 GB-VRAM GPU, the pipeline performs tissue patch extraction at 10× magnification, patient-level stratified 5-fold cross-validation, ResNet-18 fine-tuning, and Grad-CAM explanations. The pooled patient-level AUC was 0.41 with a bootstrap 95% CI of [0.15, 0.67], i.e. statistically indistinguishable from random. Post-hoc analysis showed that the model latched onto a **tissue source site (TSS) signature** rather than TP53 biology: the C8 site (3/3 Mut) was assigned the highest mean P(Mut)=0.63, while two patients from sites with a single Mut case (B6, AO) were assigned P(Mut)≈0.20. This negative-but-explained result demonstrates a known but underappreciated pitfall in computational pathology with TCGA data, and motivates stain normalization and multi-site training as next steps.

---

## 1. Introduction

TP53 is the most frequently mutated tumor-suppressor gene in breast cancer. Detecting its mutation status typically requires expensive sequencing. Computational pathology has shown that some mutations leave subtle morphological footprints visible in H&E slides, so a CNN trained on WSIs could in principle provide a cheap screening signal.

This project asks: **can a small, classroom-scale pipeline predict TP53 status from TCGA-BRCA WSIs, and if not, why not?** The deliverables are:

1. A reproducible PyTorch pipeline (patching, training, evaluation, explainability).
2. A patient-level cross-validated estimate of model performance.
3. Grad-CAM heatmaps for interpretability.
4. An honest analysis of what the model actually learned.

---

## 2. Data

- **WSIs.** 30 FFPE primary-tumor diagnostic slides (`.svs`) from TCGA-BRCA, downloaded via `gdc-client`. Average size 700 MB.
- **Labels.** Sample-level TP53 status fetched from cBioPortal (`mutations.txt`). After matching by 12-character TCGA patient ID, we obtained 22 Wild-Type and 8 Mutated patients.
- **Limitation up front.** 30 patients is far below what published TP53 prediction studies use (typically 500+). The project was deliberately scoped as a proof-of-concept on commodity hardware (4 GB VRAM, ~46 GB free disk).

---

## 3. Methods

### 3.1 Patch extraction (`1_extract_patches.py`)

Each WSI was loaded with OpenSlide. We chose the highest pyramid level whose downsample is ≤ the level-0/10× ratio, then resized any residual factor so every output patch covers the same physical area regardless of the slide's native magnification (24 slides are 40× base, 6 are 20× base). Patches are 256×256 at an effective 10×.

We initially tried Otsu thresholding for tissue detection but found it mis-classified fully-white patches because Otsu's adaptive cutoff always finds a split, even in uniform regions. We switched to a fixed grayscale threshold (a pixel is tissue if its gray value is < 220), accepting a patch when ≥ 50% of its pixels are tissue.

**Class balancing.** We capped each Mut patient at 500 patches and each WT patient at ⌊total_mut_patches / n_wt⌋ ≈ 181 patches. Final dataset: 4,000 Mut patches and 3,816 WT patches.

### 3.2 Patient-level splits (`2_train_model.py`)

We used `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` on the 30 patient IDs. Within each fold, we further peeled off ~15% of the train+val portion as a small validation set used only for early stopping. **All splits are at the patient level** — no patient's patches ever appear in two different sets, which is the single most important guard against data leakage in WSI ML.

### 3.3 Model & training

- **Backbone.** ResNet-18 pretrained on ImageNet. `conv1`, `bn1`, `layer1`, `layer2` were frozen to reduce overfitting on this small dataset; only `layer3`, `layer4`, and a new 2-class `fc` head were trained.
- **Loss.** Weighted cross-entropy with class weights set from the train-set patch counts.
- **Optimizer.** AdamW, lr=1e-4, weight_decay=1e-4.
- **Augmentation.** Horizontal/vertical flips, 90° rotations, ColorJitter (brightness/contrast/saturation 0.2, hue 0.05). ColorJitter is a partial substitute for stain normalization.
- **Schedule.** Up to 30 epochs, mixed precision (`torch.cuda.amp`) to fit in 4 GB VRAM, batch size 32, early stopping with patience 5 on validation patient-level AUC.

### 3.4 Evaluation

Patient-level metric is the mean P(Mut) over all of that patient's test patches; patch-level scores are reported only as diagnostics. We report per-fold AUC/F1/accuracy (mean ± std) and a *pooled* AUC computed by concatenating every patient's prediction across folds (each patient appears as a test sample in exactly one fold). Confidence intervals for the pooled AUC come from 1,000 bootstrap resamples of the patient set.

### 3.5 Explainability (`3_gradcam_inference.py`)

For each held-out patient we used Grad-CAM on the last `layer4` block of its fold's checkpoint. We visualised the five most "Mutated"-confident and the five most "Wild-Type"-confident patches across the test set.

---

## 4. Results

### 4.1 Cross-validation performance

| Fold | n test | n Mut | AUC | F1 | Accuracy |
|---|---|---|---|---|---|
| 0 | 6 | 2 | 0.25 | 0.00 | 0.67 |
| 1 | 6 | 2 | 0.75 | 0.67 | 0.83 |
| 2 | 6 | 2 | 0.25 | 0.00 | 0.50 |
| 3 | 6 | 1 | 0.20 | 0.00 | 0.50 |
| 4 | 6 | 1 | 0.80 | 0.40 | 0.50 |
| **mean ± std** | | | **0.45 ± 0.27** | 0.21 ± 0.27 | 0.60 ± 0.13 |

The huge per-fold standard deviation (std=0.27) confirms that a single train/val/test split — the original plan — would have been a lottery. With a different random seed, that one-shot AUC could plausibly be anywhere from 0.20 to 0.80.

**Pooled patient-level AUC: 0.41**, bootstrap 95% CI **[0.15, 0.67]**. The CI contains 0.5, so we cannot reject the null hypothesis that the model is no better than random.

### 4.2 Confusion matrix

The pooled patient-level confusion matrix (Figure 1) shows the model collapsed mostly to "Wild-Type": sensitivity (Mut recall) is only **25%** (2/8), while specificity is 73% (16/22).

![Confusion matrix](confusion_matrix.png)

*Figure 1. Pooled patient-level confusion matrix across the 5 CV folds.*

### 4.3 Site bias analysis

To understand the failure, we grouped patients by the 2-letter TCGA Tissue Source Site (TSS) code (chars 6–7 of the patient ID, indicating the contributing institution) and looked at the mean predicted P(Mut) per site, alongside the true mutant fraction at that site (Figure 2, Table 1).

![Site bias](site_bias.png)

*Figure 2. Left: mean predicted P(Mut) per TSS; bar color encodes the true mutant fraction at that site. Right: predicted vs. true mutant fraction per site; an unbiased model would lie on the y=x diagonal.*

*Table 1. Top and bottom rows of the per-site summary.*

| TSS | n patients | n Mut | mean P(Mut) | accuracy |
|---|---|---|---|---|
| **C8** | 3 | 3 (100%) | **0.63** | 67% |
| E9 | 3 | 0 (0%) | 0.51 | 33% |
| Z7 | 1 | 0 | 0.51 | 0% |
| D8 | 2 | 0 | 0.45 | 50% |
| A8 | 5 | 1 (20%) | 0.39 | 40% |
| … | | | | |
| **B6** | 1 | 1 (100%) | **0.20** | 0% |
| **AO** | 1 | 1 (100%) | **0.19** | 0% |
| AR | 1 | 0 | 0.0003 | 100% |

The two true-mutant patients from sites B6 and AO were assigned P(Mut) below 0.21, while every patient from site C8 — which happens to be entirely mutant — was pushed above 0.50. Two WT patients from site A8 received P(Mut) > 0.89. Site C8 sits well above the y=x ideal in Figure 2 while several others sit well below. The model is keying on site-level morphological signatures (likely stain, sectioning, scanner) rather than on TP53-related morphology.

### 4.4 Explainability

Grad-CAM (Figure 3) shows the activations concentrating on nuclear-dense regions and cell clusters — biologically plausible structures — but, given the site-bias result, what the model considers "mutated-looking" is not actually TP53-related. The XAI is doing its job; the underlying signal is the problem.

![Grad-CAM](gradcam_results.png)

*Figure 3. Top: five patches with highest predicted P(Mut). Bottom: five patches with lowest P(Mut). Right column shows the Grad-CAM overlay using the patient's held-out fold model.*

---

## 5. Discussion

### Why the model fails

With 30 patients (8 Mut), each CV test fold contains only 1–2 mutant patients. The model has very little signal to anchor on, so it grabs the strongest correlate of the label, which in TCGA happens to be the contributing institution. This is known in the computational pathology literature as the **TCGA site signature** problem (Howard et al., Nature Communications, 2021). With 22 of 30 patients drawn from a small set of TSS codes, our dataset is essentially a worked example of that finding.

### Why a single split would have been misleading

Our original plan used a fixed 70/15/15 patient-level split. That run yielded AUC = 0.0 because the single mutant in the test set happened to receive the lowest P(Mut). With 5-fold CV we now see fold-level AUCs of 0.20, 0.25, 0.25, 0.75, 0.80 — both extremes are present. The bootstrap CI [0.15, 0.67] honestly conveys this uncertainty.

### What does Grad-CAM tell us?

Grad-CAM shows that the model attends to cellular structures rather than background — encouraging at a technical level. But because the underlying decision is driven by site bias, the heatmaps highlight whatever cells happen to look "C8-like" rather than anything causally related to TP53.

### Limitations

- **Sample size.** 30 patients with 8 mutants is far below what is statistically defensible for AUC. The bootstrap CI makes this concrete.
- **Single cohort.** All slides come from TCGA. There is no external validation.
- **No stain normalization.** ColorJitter is a weak substitute; explicit Macenko or Reinhard normalization would likely reduce site bias.
- **ResNet-18 vs. foundation models.** Modern pathology foundation models (UNI, CTransPath) produce features that are far more robust on small datasets, at the cost of one-time setup.
- **Single random seed.** The 5-fold split uses one seed; ideally we would repeat with several seeds.

### Future work, in order of expected impact

1. **Add Macenko stain normalization** before patching. Expected to reduce site bias most directly.
2. **Increase the cohort** to ≥100 patients with a balanced site distribution. This is the only real cure for institutional shortcuts.
3. **Swap ResNet-18 for a frozen pathology foundation model + small classifier head.** Big gain on small data, fits in 4 GB VRAM because no gradients flow through the backbone.

---

## 6. Conclusion

The pipeline runs end-to-end and the methodology is sound (patient-level CV, weighted loss, explainability), but the model does not learn TP53 status from 30 patients — it learns the contributing institution. The pooled AUC of 0.41 with a CI of [0.15, 0.67] is statistically consistent with random, and the per-site analysis explains why. For a course project, the more interesting outcome is the diagnosis itself: a concrete demonstration of the TCGA site-signature shortcut, with the analyses and figures needed to motivate the recommended fixes.

---

## References

- Howard FM, Dolezal J, Kochanny S, et al. *The impact of site-specific digital histology signatures on deep learning model accuracy and bias.* Nature Communications, 12:4423, 2021.
- Coudray N, Ocampo PS, Sakellaropoulos T, et al. *Classification and mutation prediction from non–small cell lung cancer histopathology images using deep learning.* Nature Medicine, 24:1559–1567, 2018.
- Macenko M, Niethammer M, Marron JS, et al. *A method for normalizing histology slides for quantitative analysis.* IEEE ISBI, 2009.
- Selvaraju RR, Cogswell M, Das A, et al. *Grad-CAM: Visual explanations from deep networks via gradient-based localization.* ICCV, 2017.
- Cerami E, Gao J, Dogrusoz U, et al. *The cBio Cancer Genomics Portal.* Cancer Discovery, 2:401–404, 2012 (cBioPortal data source).

---

## Appendix A — Files Produced

| File | Description |
|---|---|
| `1_extract_patches.py` | Patch extraction with tissue filter + class balancing |
| `2_train_model.py` | Stratified 5-fold CV training |
| `3_gradcam_inference.py` | Grad-CAM with fold-aware models |
| `4_analyze_results.py` | Site bias / confusion matrix / bootstrap CI analysis |
| `processed_patches/` | 7,816 PNG patches (256×256, 10×) organised per patient |
| `splits.json` | Per-fold patient ID lists |
| `runs/fold_{0..4}/best_model.pt` | Five trained checkpoints |
| `cv_results.txt` | Per-fold and pooled metrics |
| `analysis_results.txt` | Site bias table, confusion matrix, bootstrap CI |
| `per_patient_detailed.csv` | All 30 patient predictions with TSS code and fold |
| `confusion_matrix.png` | Figure 1 |
| `site_bias.png` | Figure 2 |
| `gradcam_results.png` | Figure 3 |
