"""
Script 3: Grad-CAM inference using the 5 fold checkpoints from CV.

Each patient appears in the test set of exactly one fold. For inference we use
that fold's model (the only one for which this patient is held-out), then
collect the most-Mutated-confident and most-WT-confident patches across all
test patients and visualise their Grad-CAM heatmaps.

Outputs:
  - gradcam_results.png
  - prints final patient-level prediction table
"""

import json
import os
import sys
from glob import glob

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from pytorch_grad_cam import GradCAM
from pytorch_grad_cam.utils.image import show_cam_on_image
from pytorch_grad_cam.utils.model_targets import ClassifierOutputTarget
from torchvision import models, transforms
from tqdm import tqdm

# --- Config ---
PATCH_DIR = "processed_patches"
LABELS_CSV = "dataset_labels.csv"
SPLITS_PATH = "splits.json"
RUNS_DIR = "runs"
OUTPUT_PNG = "gradcam_results.png"
N_TOP_EXAMPLES = 5  # per class

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def build_model():
    m = models.resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, 2)
    return m


def load_fold_models(device):
    models_by_fold = {}
    for fold_idx in sorted(os.listdir(RUNS_DIR)):
        ckpt_path = os.path.join(RUNS_DIR, fold_idx, "best_model.pt")
        if not os.path.isfile(ckpt_path):
            continue
        idx = int(fold_idx.split("_")[1])
        m = build_model().to(device)
        ckpt = torch.load(ckpt_path, map_location=device)
        m.load_state_dict(ckpt["state_dict"])
        m.eval()
        models_by_fold[idx] = m
    return models_by_fold


def main():
    if not os.path.isfile(SPLITS_PATH):
        sys.exit(f"{SPLITS_PATH} missing. Run 2_train_model.py first.")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")

    models_by_fold = load_fold_models(device)
    print(f"Loaded {len(models_by_fold)} fold models.")
    if not models_by_fold:
        sys.exit("No fold checkpoints found under runs/.")

    with open(SPLITS_PATH) as f:
        fold_splits = json.load(f)

    pid_to_fold = {}
    for fold_idx, split in fold_splits.items():
        for pid in split["test"]:
            pid_to_fold[pid] = int(fold_idx)

    df = pd.read_csv(LABELS_CSV)
    label_map = dict(zip(df["Patient_ID"], df["Label"].astype(int)))

    eval_tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    # ---- Score every test patch using its patient's held-out fold model. ----
    rows = []
    for pid, fold_idx in tqdm(list(pid_to_fold.items()), desc="Scoring test patients"):
        model = models_by_fold.get(fold_idx)
        if model is None:
            continue
        for fp in sorted(glob(os.path.join(PATCH_DIR, pid, "patch_*.png"))):
            img = Image.open(fp).convert("RGB")
            t = eval_tf(img).unsqueeze(0).to(device)
            with torch.no_grad():
                p_mut = torch.softmax(model(t), dim=1)[0, 1].item()
            rows.append({"filepath": fp, "label": label_map[pid], "pid": pid,
                         "fold": fold_idx, "p_mut": p_mut})

    df_scores = pd.DataFrame(rows)

    # ---- Per-patient summary. ----
    patient_tbl = (
        df_scores.groupby("pid")
        .agg(true_label=("label", "first"),
             fold=("fold", "first"),
             mean_p_mut=("p_mut", "mean"),
             n_patches=("p_mut", "count"))
        .reset_index()
    )
    patient_tbl["pred_label"] = (patient_tbl["mean_p_mut"] >= 0.5).astype(int)
    patient_tbl["true_status"] = patient_tbl["true_label"].map({0: "WT", 1: "Mut"})
    patient_tbl["pred_status"] = patient_tbl["pred_label"].map({0: "WT", 1: "Mut"})
    patient_tbl["correct"] = (patient_tbl["pred_label"] == patient_tbl["true_label"]).map(
        {True: "OK", False: "X"}
    )
    print("\n--- Per-patient predictions (held-out across folds) ---")
    print(patient_tbl[["pid", "fold", "true_status", "pred_status",
                       "mean_p_mut", "n_patches", "correct"]].to_string(index=False))

    # ---- Pick representative patches for Grad-CAM. ----
    top_mut = df_scores.sort_values("p_mut", ascending=False).head(N_TOP_EXAMPLES)
    top_wt = df_scores.sort_values("p_mut", ascending=True).head(N_TOP_EXAMPLES)

    figs = []
    for _, r in top_mut.iterrows():
        figs.append((r, 1, "Most Mutated"))
    for _, r in top_wt.iterrows():
        figs.append((r, 0, "Most Wild-Type"))

    n_rows = len(figs)
    fig, axes = plt.subplots(n_rows, 2, figsize=(6, 2.8 * n_rows))
    if n_rows == 1:
        axes = np.array([axes])

    for i, (r, target_class, prefix) in enumerate(figs):
        model = models_by_fold[r["fold"]]
        cam = GradCAM(model=model, target_layers=[model.layer4[-1]])

        img = Image.open(r["filepath"]).convert("RGB")
        img_np = np.array(img).astype(np.float32) / 255.0
        input_tensor = eval_tf(img).unsqueeze(0).to(device)
        grayscale_cam = cam(
            input_tensor=input_tensor,
            targets=[ClassifierOutputTarget(target_class)],
        )[0]
        cam_image = show_cam_on_image(img_np, grayscale_cam, use_rgb=True)

        title = f"{r['pid']} (fold {r['fold']}, true={['WT','Mut'][int(r['label'])]}) p_mut={r['p_mut']:.2f}"
        axes[i, 0].imshow(img_np); axes[i, 0].set_title("Patch", fontsize=9); axes[i, 0].axis("off")
        axes[i, 1].imshow(cam_image)
        axes[i, 1].set_title(f"Grad-CAM ({prefix}): {title}", fontsize=8); axes[i, 1].axis("off")

    plt.tight_layout()
    plt.savefig(OUTPUT_PNG, dpi=120, bbox_inches="tight")
    print(f"\nSaved {OUTPUT_PNG}")


if __name__ == "__main__":
    main()
