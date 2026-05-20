# TP53 Mutation Status Prediction from Breast Cancer Histopathology WSIs

End-to-end deep learning pipeline that predicts TP53 mutation status (Mutated vs. Wild-Type) directly from H&E whole-slide images (WSIs) of TCGA-BRCA, with Grad-CAM explainability.

**Author:** Umut Şahin

## TL;DR

- **Cohort:** 30 patients (22 WT, 8 Mut) from TCGA-BRCA
- **Pipeline:** tissue patch extraction at 10× → patient-level stratified 5-fold CV → ResNet-18 fine-tuning → Grad-CAM
- **Result:** pooled patient-level AUC 0.41 [95% CI 0.15–0.67] — statistically indistinguishable from random
- **Honest finding:** the model latched onto a **tissue source site (TSS) signature**, not TP53 biology. A known TCGA pitfall.

Full write-up is in [REPORT.md](REPORT.md) (also as `REPORT.pdf`).

## Pipeline

| Step | Script | What it does |
|---|---|---|
| 1 | `1_extract_patches.py` | Loads `.svs` slides, picks the pyramid level closest to 10×, extracts 256×256 tissue patches (gray < 220, ≥ 50% tissue) |
| 2 | `2_train_model.py` | Patient-level StratifiedKFold(5), fine-tunes ResNet-18 (`layer3`, `layer4`, `fc`), early stopping on val loss |
| 3 | `3_gradcam_inference.py` | Generates Grad-CAM heatmaps on held-out patches |
| 4 | `4_analyze_results.py` | Aggregates patch predictions to patient level, computes AUC, bootstrap CI, TSS bias analysis |

Supporting:
- `dataset.py` — PyTorch `Dataset` for patch tensors with patient-level labels

## Data — NOT included in this repository

Raw TCGA whole-slide images (`.svs`, ~21 GB across 30 patients) are subject to dbGaP/TCGA data-access policies and are deliberately excluded from this public repository. To reproduce:

1. Use the included `gdc_manifest.2026-04-16.192851.txt` with `gdc-client` to download the original 30 WSIs from the [GDC Data Portal](https://portal.gdc.cancer.gov/).
2. `mutations.txt` (TP53 status from cBioPortal) is included.
3. Run `1_extract_patches.py` to regenerate `processed_patches/` locally.
4. Run `2_train_model.py` to retrain (`best_model.pt` is not committed; it's reproducible from the code).

## Results (committed artifacts)

- `confusion_matrix.png` — patient-level confusion matrix
- `gradcam_results.png` — Grad-CAM examples on Mut and WT patches
- `site_bias.png` — P(Mut) per tissue source site (the punchline plot)
- `cv_results.txt` / `train_kfold_log.txt` / `training_log.csv` — fold-level metrics
- `per_patient_detailed.csv` — per-patient probability + predicted class
- `splits.json` / `split.json` — exact patient-level fold assignments
- `analysis_results.txt` — bootstrap CIs, TSS analysis numbers

## Deliverables

- [REPORT.md](REPORT.md) / `REPORT.pdf` — full technical report
- `PRESENTATION.pptx` — slide deck (auto-generated via `_make_pptx.js`)
- `proposal.docx` / `proposal.pdf` — initial project proposal

## Requirements

```bash
pip install torch torchvision openslide-python pillow numpy pandas \
            scikit-learn matplotlib seaborn opencv-python tqdm grad-cam
```

OpenSlide needs system binaries — see [openslide.org](https://openslide.org/) for platform-specific install instructions.

## Reproducibility

- `StratifiedKFold(n_splits=5, shuffle=True, random_state=42)` on 30 patient IDs
- All splits are patient-level — no patient's patches appear in two different sets
- Patch budget: 500 per Mut patient, ⌊total_mut / n_wt⌋ ≈ 181 per WT patient → 4,000 Mut + 3,816 WT patches
