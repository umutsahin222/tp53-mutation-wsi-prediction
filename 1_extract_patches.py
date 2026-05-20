"""
Script 1: WSI Patch Extraction with Tissue Filtering and Class Balancing.

Pipeline:
  1. Read dataset_labels.csv.
  2. For every Mutated (label=1) patient: extract up to MAX_PATCHES_PER_MUT
     tissue-positive 256x256 patches at ~10x magnification.
  3. Compute WT cap = total_mut_patches / n_wt_patients so the final per-class
     counts are roughly balanced.
  4. For every Wild-Type (label=0) patient: extract patches, randomly sample
     `cap` of them.
  5. Save to processed_patches/<Patient_ID>/patch_<i>.png

Windows OpenSlide setup:
  Install the OpenSlide binaries from https://openslide.org/download/ and set
  OPENSLIDE_BIN_PATH below to its `bin` folder. Conda users can typically just
  `conda install -c conda-forge openslide-python` and leave OPENSLIDE_BIN_PATH = None.
"""

import os
import random
import sys

# --- OpenSlide DLL setup for Windows ---
OPENSLIDE_BIN_PATH = None  # e.g. r"C:\openslide-win64-20231011\bin"

if OPENSLIDE_BIN_PATH and hasattr(os, "add_dll_directory"):
    with os.add_dll_directory(OPENSLIDE_BIN_PATH):
        import openslide
else:
    import openslide

import cv2
import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm

# --- Config ---
LABELS_CSV = "dataset_labels.csv"
OUTPUT_DIR = "processed_patches"
PATCH_SIZE = 256
TARGET_MAGNIFICATION = 10            # 10x: good tissue context, manageable size on 4GB VRAM
TISSUE_THRESHOLD = 0.5               # patch must be >=50% tissue
MAX_PATCHES_PER_MUT = 500            # cap per mutant patient (disk budget)
SEED = 42

random.seed(SEED)
np.random.seed(SEED)


def pick_level_for_magnification(slide, target_mag):
    """
    Pick the highest-downsample level that is still <= target_downsample.
    Returns (level, level_downsample, extra_downsample, base_mag).
    `extra_downsample` is the additional resize factor we must apply on top
    of the chosen level to reach exactly target_mag.
    """
    try:
        base_mag = float(slide.properties.get(openslide.PROPERTY_NAME_OBJECTIVE_POWER, 40))
    except (TypeError, ValueError):
        base_mag = 40.0

    target_downsample = base_mag / target_mag  # e.g. 40/10 = 4

    downsamples = slide.level_downsamples
    # Largest level downsample that is <= target. If none, fallback to level 0.
    valid = [(i, d) for i, d in enumerate(downsamples) if d <= target_downsample + 1e-3]
    if not valid:
        level, lvl_ds = 0, downsamples[0]
    else:
        level, lvl_ds = max(valid, key=lambda x: x[1])

    extra_downsample = target_downsample / lvl_ds  # >= 1
    return level, lvl_ds, extra_downsample, base_mag


WHITE_CUTOFF = 220  # pixels with gray value >= this are treated as background


def is_tissue(patch_rgb, threshold=TISSUE_THRESHOLD):
    """
    A pixel is tissue iff its grayscale value is below WHITE_CUTOFF.
    Otsu was originally tried but mis-classifies fully-white patches because the
    threshold is adaptive (it always finds a cutoff even in uniform regions).
    A fixed threshold is the standard, robust choice for H&E patch QC.
    """
    gray = cv2.cvtColor(patch_rgb, cv2.COLOR_RGB2GRAY)
    tissue_frac = float((gray < WHITE_CUTOFF).mean())
    return tissue_frac >= threshold


def extract_patches_from_wsi(svs_path, max_patches=None):
    """
    Walk a non-overlapping grid in level-0 coordinates so every patch covers the
    same physical area (target_mag) regardless of the slide's base magnification.
    Returns (list of (PIL.Image RGB 256x256, (x_level0, y_level0)), effective_mag).
    """
    slide = openslide.OpenSlide(svs_path)
    level, lvl_ds, extra_ds, base_mag = pick_level_for_magnification(slide, TARGET_MAGNIFICATION)

    # Physical area each output patch covers, expressed in level-0 pixels.
    patch_size_l0 = int(round(PATCH_SIZE * lvl_ds * extra_ds))
    # How big to ask read_region for at the chosen level (then we'll resize to PATCH_SIZE).
    read_size = int(round(PATCH_SIZE * extra_ds))

    w_l0, h_l0 = slide.level_dimensions[0]

    candidates = []
    for y in range(0, h_l0 - patch_size_l0 + 1, patch_size_l0):
        for x in range(0, w_l0 - patch_size_l0 + 1, patch_size_l0):
            candidates.append((x, y))

    random.shuffle(candidates)

    kept = []
    for (x0, y0) in candidates:
        if max_patches is not None and len(kept) >= max_patches:
            break
        region = slide.read_region((x0, y0), level, (read_size, read_size)).convert("RGB")
        if read_size != PATCH_SIZE:
            region = region.resize((PATCH_SIZE, PATCH_SIZE), Image.BILINEAR)
        arr = np.array(region)
        if is_tissue(arr):
            kept.append((region, (x0, y0)))

    slide.close()
    effective_mag = base_mag / (lvl_ds * extra_ds)
    return kept, effective_mag


def save_patches(patient_id, patches):
    out_dir = os.path.join(OUTPUT_DIR, patient_id)
    os.makedirs(out_dir, exist_ok=True)
    for i, (img, _coord) in enumerate(patches):
        img.save(os.path.join(out_dir, f"patch_{i}.png"))


def main():
    if not os.path.exists(LABELS_CSV):
        sys.exit(f"ERROR: {LABELS_CSV} not found.")
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    df = pd.read_csv(LABELS_CSV)
    mut_df = df[df["Label"] == 1].reset_index(drop=True)
    wt_df = df[df["Label"] == 0].reset_index(drop=True)
    print(f"Mutated patients: {len(mut_df)}  |  Wild-Type patients: {len(wt_df)}")

    # ---- Pass 1: Mutated patients ----
    total_mut_patches = 0
    print("\n=== Pass 1: Mutated patients ===")
    for _, row in tqdm(mut_df.iterrows(), total=len(mut_df)):
        pid = row["Patient_ID"]
        svs_path = row["File_Path"]
        try:
            patches, mag = extract_patches_from_wsi(svs_path, max_patches=MAX_PATCHES_PER_MUT)
        except Exception as e:
            print(f"  [skip] {pid}: {e}")
            continue
        save_patches(pid, patches)
        total_mut_patches += len(patches)
        tqdm.write(f"  {pid}: {len(patches)} patches at {mag:.1f}x")

    if total_mut_patches == 0:
        sys.exit("ERROR: no mutated patches extracted; cannot proceed.")

    # ---- Compute WT cap so totals are roughly balanced ----
    wt_cap = max(50, total_mut_patches // max(1, len(wt_df)))
    print(f"\nTotal mutated patches: {total_mut_patches}")
    print(f"WT cap per patient: {wt_cap}  (target total WT ~= {wt_cap * len(wt_df)})")

    # ---- Pass 2: Wild-Type patients ----
    total_wt_patches = 0
    print("\n=== Pass 2: Wild-Type patients ===")
    for _, row in tqdm(wt_df.iterrows(), total=len(wt_df)):
        pid = row["Patient_ID"]
        svs_path = row["File_Path"]
        try:
            patches, mag = extract_patches_from_wsi(svs_path, max_patches=wt_cap)
        except Exception as e:
            print(f"  [skip] {pid}: {e}")
            continue
        save_patches(pid, patches)
        total_wt_patches += len(patches)
        tqdm.write(f"  {pid}: {len(patches)} patches at {mag:.1f}x")

    print("\n=== DONE ===")
    print(f"Total mutated patches: {total_mut_patches}")
    print(f"Total wild-type patches: {total_wt_patches}")
    print(f"Output dir: {OUTPUT_DIR}/")


if __name__ == "__main__":
    main()
