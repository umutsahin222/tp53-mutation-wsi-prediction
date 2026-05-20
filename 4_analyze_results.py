"""
Post-hoc analysis for the 5-fold CV results.

Produces three figures + a text report that strengthen the discussion section:
  1. Confusion matrix (pooled patient predictions) + bootstrap %95 CI for AUC.
  2. Site (TSS code) bias analysis — per-institution mean p_mut and accuracy.
  3. Detailed per-patient table (CSV + markdown).

Outputs:
  - per_patient_detailed.csv
  - confusion_matrix.png
  - site_bias.png
  - analysis_results.txt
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
from sklearn.metrics import confusion_matrix, roc_auc_score
from torchvision import models, transforms
from tqdm import tqdm

# --- Config ---
PATCH_DIR = "processed_patches"
LABELS_CSV = "dataset_labels.csv"
SPLITS_PATH = "splits.json"
RUNS_DIR = "runs"
N_BOOTSTRAP = 1000
RNG_SEED = 42

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def build_model():
    m = models.resnet18(weights=None)
    m.fc = nn.Linear(m.fc.in_features, 2)
    return m


def tss_code(pid):
    """TCGA Tissue Source Site code = chars 6-7 (e.g. TCGA-C8-A12W -> 'C8')."""
    return pid.split("-")[1]


def score_all_test_patients(device):
    """Re-score every patient on its held-out fold's model."""
    with open(SPLITS_PATH) as f:
        fold_splits = json.load(f)
    df = pd.read_csv(LABELS_CSV)
    label_map = dict(zip(df["Patient_ID"], df["Label"].astype(int)))

    eval_tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])

    # Load fold models.
    fold_models = {}
    for d in sorted(os.listdir(RUNS_DIR)):
        ckpt = os.path.join(RUNS_DIR, d, "best_model.pt")
        if not os.path.isfile(ckpt):
            continue
        m = build_model().to(device)
        m.load_state_dict(torch.load(ckpt, map_location=device)["state_dict"])
        m.eval()
        fold_models[int(d.split("_")[1])] = m
    print(f"Loaded {len(fold_models)} fold models")

    rows = []
    pid_to_fold = {p: int(f) for f, s in fold_splits.items() for p in s["test"]}
    for pid in tqdm(list(pid_to_fold), desc="Scoring patients"):
        fold = pid_to_fold[pid]
        model = fold_models[fold]
        probs = []
        for fp in sorted(glob(os.path.join(PATCH_DIR, pid, "patch_*.png"))):
            img = Image.open(fp).convert("RGB")
            t = eval_tf(img).unsqueeze(0).to(device)
            with torch.no_grad():
                probs.append(torch.softmax(model(t), dim=1)[0, 1].item())
        rows.append({
            "Patient_ID": pid, "TSS": tss_code(pid), "Fold": fold,
            "true_label": label_map[pid],
            "true_status": "Mut" if label_map[pid] == 1 else "WT",
            "mean_p_mut": float(np.mean(probs)),
            "n_patches": len(probs),
        })
    df_pat = pd.DataFrame(rows).sort_values(["Fold", "Patient_ID"]).reset_index(drop=True)
    df_pat["pred_label"] = (df_pat["mean_p_mut"] >= 0.5).astype(int)
    df_pat["pred_status"] = df_pat["pred_label"].map({0: "WT", 1: "Mut"})
    df_pat["correct"] = (df_pat["pred_label"] == df_pat["true_label"]).map({True: "OK", False: "X"})
    return df_pat


def bootstrap_auc_ci(y_true, y_score, n=N_BOOTSTRAP, seed=RNG_SEED):
    y_true = np.asarray(y_true); y_score = np.asarray(y_score)
    rng = np.random.default_rng(seed)
    aucs = []
    n_samples = len(y_true)
    for _ in range(n):
        idx = rng.integers(0, n_samples, n_samples)
        if len(np.unique(y_true[idx])) < 2:
            continue  # bootstrap sample with only one class -> skip
        aucs.append(roc_auc_score(y_true[idx], y_score[idx]))
    aucs = np.array(aucs)
    return aucs.mean(), np.percentile(aucs, [2.5, 97.5]), len(aucs)


def plot_confusion_matrix(df_pat, out_path):
    cm = confusion_matrix(df_pat["true_label"], df_pat["pred_label"], labels=[0, 1])
    fig, ax = plt.subplots(figsize=(4.5, 4))
    im = ax.imshow(cm, cmap="Blues")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, cm[i, j], ha="center", va="center",
                    color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=14)
    ax.set_xticks([0, 1]); ax.set_xticklabels(["WT", "Mut"])
    ax.set_yticks([0, 1]); ax.set_yticklabels(["WT", "Mut"])
    ax.set_xlabel("Predicted"); ax.set_ylabel("True")
    ax.set_title("Patient-level Confusion Matrix\n(pooled across 5 CV folds)")
    plt.colorbar(im, ax=ax, fraction=0.046)
    plt.tight_layout(); plt.savefig(out_path, dpi=120); plt.close()


def plot_site_bias(df_pat, out_path):
    by_site = (
        df_pat.groupby("TSS")
        .agg(n=("Patient_ID", "count"),
             n_mut=("true_label", "sum"),
             mean_p_mut=("mean_p_mut", "mean"),
             acc=("pred_label", lambda x: float((x == df_pat.loc[x.index, "true_label"]).mean())))
        .sort_values("mean_p_mut", ascending=False)
        .reset_index()
    )
    by_site["mut_frac"] = by_site["n_mut"] / by_site["n"]

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))

    # Left: mean p_mut per site, colored by true mutant fraction.
    sites = by_site["TSS"].values
    x = np.arange(len(sites))
    bars = axes[0].bar(x, by_site["mean_p_mut"],
                       color=plt.cm.coolwarm(by_site["mut_frac"]))
    axes[0].axhline(0.5, ls="--", c="gray", lw=1, label="Pred threshold")
    axes[0].set_xticks(x); axes[0].set_xticklabels(sites, rotation=45)
    axes[0].set_ylabel("Mean predicted P(Mut)")
    axes[0].set_xlabel("TCGA Tissue Source Site (TSS)")
    axes[0].set_title("Site-level mean predicted P(Mut)\n(bar color = true mutant fraction)")
    axes[0].set_ylim(0, 1); axes[0].legend()
    for i, row in by_site.iterrows():
        axes[0].text(i, row["mean_p_mut"] + 0.02,
                     f"n={int(row['n'])}\n({int(row['n_mut'])} Mut)",
                     ha="center", fontsize=8)

    # Right: site mean predicted P(Mut) vs true mutant fraction (scatter).
    axes[1].scatter(by_site["mut_frac"], by_site["mean_p_mut"],
                    s=by_site["n"] * 30, alpha=0.6)
    for _, r in by_site.iterrows():
        axes[1].annotate(r["TSS"], (r["mut_frac"], r["mean_p_mut"]),
                         fontsize=8, ha="center")
    axes[1].plot([0, 1], [0, 1], ls="--", c="gray", lw=1, label="Ideal (y=x)")
    axes[1].set_xlabel("True mutant fraction at site"); axes[1].set_ylabel("Mean predicted P(Mut)")
    axes[1].set_title("Site-level predicted vs true Mut fraction\n(point size = patient count)")
    axes[1].legend(); axes[1].set_xlim(-0.05, 1.05); axes[1].set_ylim(0, 1)

    plt.tight_layout(); plt.savefig(out_path, dpi=120); plt.close()
    return by_site


def main():
    if not os.path.isfile(SPLITS_PATH):
        sys.exit("Run 2_train_model.py first.")
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    df_pat = score_all_test_patients(device)
    df_pat.to_csv("per_patient_detailed.csv", index=False)
    print("Saved per_patient_detailed.csv")

    # --- Per-fold table ---
    fold_summary_rows = []
    for fold in sorted(df_pat["Fold"].unique()):
        sub = df_pat[df_pat["Fold"] == fold]
        try:
            auc = roc_auc_score(sub["true_label"], sub["mean_p_mut"])
        except ValueError:
            auc = float("nan")
        fold_summary_rows.append({
            "Fold": fold, "n": len(sub),
            "n_mut": int(sub["true_label"].sum()),
            "n_correct": int((sub["pred_label"] == sub["true_label"]).sum()),
            "acc": float((sub["pred_label"] == sub["true_label"]).mean()),
            "auc": auc,
        })
    fold_summary = pd.DataFrame(fold_summary_rows)

    # --- Bootstrap CI on pooled patient predictions ---
    auc_mean, (lo, hi), n_used = bootstrap_auc_ci(df_pat["true_label"], df_pat["mean_p_mut"])
    point_auc = roc_auc_score(df_pat["true_label"], df_pat["mean_p_mut"])

    # --- Confusion matrix ---
    plot_confusion_matrix(df_pat, "confusion_matrix.png")
    cm = confusion_matrix(df_pat["true_label"], df_pat["pred_label"], labels=[0, 1])
    tn, fp, fn, tp = cm.ravel()
    sens = tp / max(tp + fn, 1)
    spec = tn / max(tn + fp, 1)
    ppv = tp / max(tp + fp, 1)
    npv = tn / max(tn + fn, 1)

    # --- Site bias ---
    by_site = plot_site_bias(df_pat, "site_bias.png")

    # --- Text report ---
    lines = []
    lines.append("# Analysis Report — Patient-level 5-Fold CV\n")
    lines.append("## 1. Per-fold summary\n")
    lines.append(fold_summary.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    lines.append("")
    lines.append("## 2. Pooled patient-level metrics\n")
    lines.append(f"Point-estimate AUC: {point_auc:.4f}")
    lines.append(f"Bootstrap %95 CI:   [{lo:.4f}, {hi:.4f}]  "
                 f"(mean={auc_mean:.4f}, n_resamples_used={n_used}/{N_BOOTSTRAP})")
    lines.append("")
    lines.append("## 3. Confusion matrix (pooled)\n")
    lines.append(f"             Pred WT  Pred Mut")
    lines.append(f"  True WT      {tn:5d}    {fp:5d}")
    lines.append(f"  True Mut     {fn:5d}    {tp:5d}")
    lines.append("")
    lines.append(f"Sensitivity (Mut recall): {sens:.4f}   ({tp}/{tp+fn})")
    lines.append(f"Specificity (WT recall):  {spec:.4f}   ({tn}/{tn+fp})")
    lines.append(f"PPV (Mut precision):      {ppv:.4f}")
    lines.append(f"NPV (WT precision):       {npv:.4f}")
    lines.append("")
    lines.append("## 4. Site (TSS) bias analysis\n")
    lines.append(by_site.to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    lines.append("")
    lines.append("Sites ordered by descending mean predicted P(Mut). If the model were learning")
    lines.append("TP53 status (not site signature) this ordering would track 'mut_frac' (true mutant")
    lines.append("fraction). A weak / inverted relationship is evidence of institutional bias.")
    lines.append("")
    lines.append("## 5. Detailed per-patient predictions\n")
    cols = ["Patient_ID", "TSS", "Fold", "true_status", "pred_status",
            "mean_p_mut", "n_patches", "correct"]
    lines.append(df_pat[cols].to_string(index=False, float_format=lambda x: f"{x:.4f}"))
    lines.append("")

    text = "\n".join(lines)
    with open("analysis_results.txt", "w") as f:
        f.write(text)
    print("\n" + text)
    print("\nSaved analysis_results.txt, confusion_matrix.png, site_bias.png, per_patient_detailed.csv")


if __name__ == "__main__":
    main()
