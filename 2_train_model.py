"""
Script 2: Patient-level Stratified 5-Fold Cross-Validation training.

For each fold:
  - test  = patients in that fold
  - train+val = the other 4 folds; we further split off a small val set
                (used only for early stopping / checkpoint selection).

Outputs:
  - splits.json                       (per-fold patient ID lists)
  - runs/fold_{i}/best_model.pt
  - runs/fold_{i}/training_log.csv
  - cv_results.txt                    (per-fold + overall summary)
"""

import json
import os
import random
import sys
from glob import glob

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, train_test_split
from torch.utils.data import DataLoader, Dataset
from torchvision import models, transforms
from tqdm import tqdm

# --- Config ---
PATCH_DIR = "processed_patches"
LABELS_CSV = "dataset_labels.csv"
SPLITS_PATH = "splits.json"
RUNS_DIR = "runs"
CV_RESULTS_PATH = "cv_results.txt"

N_FOLDS = 5
VAL_FRAC_OF_TRAINVAL = 0.15
BATCH_SIZE = 32
LR = 1e-4
WEIGHT_DECAY = 1e-4
NUM_EPOCHS = 30
EARLY_STOP_PATIENCE = 5
SEED = 42

IMAGENET_MEAN = [0.485, 0.456, 0.406]
IMAGENET_STD = [0.229, 0.224, 0.225]


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


# ---------------- Splits ----------------

def build_kfold_splits():
    df = pd.read_csv(LABELS_CSV)
    df = df[df["Patient_ID"].apply(
        lambda pid: os.path.isdir(os.path.join(PATCH_DIR, pid))
                    and len(os.listdir(os.path.join(PATCH_DIR, pid))) > 0
    )].reset_index(drop=True)
    print(f"Patients with patches: {len(df)}")
    print(df["Status"].value_counts().to_dict())

    pids = df["Patient_ID"].to_numpy()
    labels = df["Label"].to_numpy()

    skf = StratifiedKFold(n_splits=N_FOLDS, shuffle=True, random_state=SEED)
    label_map = dict(zip(pids, labels.tolist()))
    fold_splits = {}
    for fold_idx, (trainval_idx, test_idx) in enumerate(skf.split(pids, labels)):
        trainval_pids = pids[trainval_idx]
        trainval_y = labels[trainval_idx]
        test_pids = pids[test_idx]

        # Within train+val, peel off a small val set (stratified).
        n_mut_in_tv = int((trainval_y == 1).sum())
        # train_test_split needs at least 2 of each class on each side for stratify.
        if n_mut_in_tv >= 2 and (trainval_y == 0).sum() >= 2:
            train_pids, val_pids = train_test_split(
                trainval_pids, test_size=VAL_FRAC_OF_TRAINVAL,
                stratify=trainval_y, random_state=SEED + fold_idx,
            )
        else:
            # Fallback: 1 random patient as val.
            rng = np.random.default_rng(SEED + fold_idx)
            v = rng.choice(len(trainval_pids), 1, replace=False)
            mask = np.ones(len(trainval_pids), dtype=bool); mask[v] = False
            train_pids = trainval_pids[mask]
            val_pids = trainval_pids[~mask]

        fold_splits[fold_idx] = {
            "train": list(map(str, train_pids)),
            "val": list(map(str, val_pids)),
            "test": list(map(str, test_pids)),
        }

    # Print a summary table.
    print("\nFold | Train (WT/Mut) | Val (WT/Mut) | Test (WT/Mut)")
    for i in range(N_FOLDS):
        s = fold_splits[i]
        def counts(ids):
            ys = [label_map[p] for p in ids]
            return f"{ys.count(0)}/{ys.count(1)}"
        print(f"  {i}  | {counts(s['train']):>13} | {counts(s['val']):>11} | {counts(s['test']):>11}")

    with open(SPLITS_PATH, "w") as f:
        json.dump(fold_splits, f, indent=2)
    return fold_splits, label_map


# ---------------- Dataset ----------------

class TP53PatchDataset(Dataset):
    def __init__(self, patient_ids, label_map, transform):
        self.transform = transform
        self.items = []
        for pid in patient_ids:
            label = label_map[pid]
            for fp in sorted(glob(os.path.join(PATCH_DIR, pid, "patch_*.png"))):
                self.items.append((fp, int(label), pid))

    def __len__(self): return len(self.items)

    def __getitem__(self, idx):
        fp, label, pid = self.items[idx]
        img = Image.open(fp).convert("RGB")
        return self.transform(img), label, pid


def build_transforms():
    train_tf = transforms.Compose([
        transforms.RandomHorizontalFlip(),
        transforms.RandomVerticalFlip(),
        transforms.RandomRotation(90),
        transforms.ColorJitter(brightness=0.2, contrast=0.2, saturation=0.2, hue=0.05),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    eval_tf = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])
    return train_tf, eval_tf


# ---------------- Model ----------------

def build_model(num_classes=2):
    model = models.resnet18(weights=models.ResNet18_Weights.IMAGENET1K_V1)
    for p in model.conv1.parameters(): p.requires_grad = False
    for p in model.bn1.parameters(): p.requires_grad = False
    for p in model.layer1.parameters(): p.requires_grad = False
    for p in model.layer2.parameters(): p.requires_grad = False
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    return model


# ---------------- Metrics ----------------

def patient_level_metrics(patch_probs, patch_labels, patch_pids):
    df = pd.DataFrame({"prob": patch_probs, "label": patch_labels, "pid": patch_pids})
    g = df.groupby("pid").agg(prob=("prob", "mean"), label=("label", "first")).reset_index()
    if g["label"].nunique() < 2:
        auc = float("nan")
    else:
        auc = roc_auc_score(g["label"], g["prob"])
    pred = (g["prob"] >= 0.5).astype(int)
    f1 = f1_score(g["label"], pred, zero_division=0)
    acc = float((pred == g["label"]).mean())
    return {"auc": auc, "f1": f1, "acc": acc, "per_patient": g}


@torch.no_grad()
def evaluate(model, loader, device, criterion):
    model.eval()
    total_loss, n = 0.0, 0
    probs, labels_all, pids_all = [], [], []
    for imgs, labels, pids in loader:
        imgs = imgs.to(device, non_blocking=True)
        labels_t = labels.to(device, non_blocking=True)
        logits = model(imgs)
        loss = criterion(logits, labels_t)
        total_loss += loss.item() * imgs.size(0); n += imgs.size(0)
        probs.extend(torch.softmax(logits, dim=1)[:, 1].cpu().numpy().tolist())
        labels_all.extend(labels.numpy().tolist())
        pids_all.extend(list(pids))
    return total_loss / max(n, 1), patient_level_metrics(probs, labels_all, pids_all), (probs, labels_all, pids_all)


# ---------------- Train one fold ----------------

def train_one_fold(fold_idx, split, label_map, device):
    out_dir = os.path.join(RUNS_DIR, f"fold_{fold_idx}")
    os.makedirs(out_dir, exist_ok=True)
    train_tf, eval_tf = build_transforms()

    train_ds = TP53PatchDataset(split["train"], label_map, train_tf)
    val_ds = TP53PatchDataset(split["val"], label_map, eval_tf)
    test_ds = TP53PatchDataset(split["test"], label_map, eval_tf)
    print(f"  patches  train={len(train_ds)}  val={len(val_ds)}  test={len(test_ds)}")

    train_loader = DataLoader(train_ds, batch_size=BATCH_SIZE, shuffle=True,
                              num_workers=2, pin_memory=True)
    val_loader = DataLoader(val_ds, batch_size=BATCH_SIZE, shuffle=False,
                            num_workers=2, pin_memory=True)
    test_loader = DataLoader(test_ds, batch_size=BATCH_SIZE, shuffle=False,
                             num_workers=2, pin_memory=True)

    train_labels = [lbl for _, lbl, _ in train_ds.items]
    n_wt = sum(1 for y in train_labels if y == 0)
    n_mut = sum(1 for y in train_labels if y == 1)
    w_mut = max(1.0, n_wt / max(1, n_mut))
    class_weights = torch.tensor([1.0, w_mut], dtype=torch.float32, device=device)

    model = build_model().to(device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = torch.optim.AdamW(
        filter(lambda p: p.requires_grad, model.parameters()),
        lr=LR, weight_decay=WEIGHT_DECAY,
    )
    scaler = torch.cuda.amp.GradScaler(enabled=(device.type == "cuda"))

    best_val_auc = -1.0
    patience = 0
    log_rows = []
    ckpt_path = os.path.join(out_dir, "best_model.pt")

    for epoch in range(1, NUM_EPOCHS + 1):
        model.train()
        running, seen = 0.0, 0
        pbar = tqdm(train_loader, desc=f"  fold{fold_idx} ep{epoch}", leave=False)
        for imgs, labels, _ in pbar:
            imgs = imgs.to(device, non_blocking=True)
            labels_t = labels.to(device, non_blocking=True)
            optimizer.zero_grad(set_to_none=True)
            with torch.cuda.amp.autocast(enabled=(device.type == "cuda")):
                logits = model(imgs)
                loss = criterion(logits, labels_t)
            scaler.scale(loss).backward()
            scaler.step(optimizer); scaler.update()
            running += loss.item() * imgs.size(0); seen += imgs.size(0)
            pbar.set_postfix(loss=f"{running/max(seen,1):.4f}")
        train_loss = running / max(seen, 1)

        val_loss, val_m, _ = evaluate(model, val_loader, device, criterion)
        print(f"  fold{fold_idx} epoch {epoch:2d}: train_loss={train_loss:.4f} "
              f"val_loss={val_loss:.4f} val_pAUC={val_m['auc']:.4f} val_pF1={val_m['f1']:.4f}")
        log_rows.append({
            "epoch": epoch, "train_loss": train_loss, "val_loss": val_loss,
            "val_patient_auc": val_m["auc"], "val_patient_f1": val_m["f1"],
            "val_patient_acc": val_m["acc"],
        })
        pd.DataFrame(log_rows).to_csv(os.path.join(out_dir, "training_log.csv"), index=False)

        auc_sel = val_m["auc"] if not np.isnan(val_m["auc"]) else -1.0
        if auc_sel > best_val_auc:
            best_val_auc = auc_sel
            patience = 0
            torch.save({"state_dict": model.state_dict(), "epoch": epoch,
                        "val_auc": auc_sel}, ckpt_path)
        else:
            patience += 1
            if patience >= EARLY_STOP_PATIENCE:
                print(f"  fold{fold_idx}: early stop at epoch {epoch}")
                break

    # Reload best for test.
    ckpt = torch.load(ckpt_path, map_location=device)
    model.load_state_dict(ckpt["state_dict"])
    _, test_m, raw = evaluate(model, test_loader, device, criterion)
    print(f"  fold{fold_idx} TEST: pAUC={test_m['auc']:.4f}  pF1={test_m['f1']:.4f}  "
          f"pAcc={test_m['acc']:.4f}")
    return test_m, raw


# ---------------- Main ----------------

def main():
    set_seed(SEED)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}")
    if not os.path.isdir(PATCH_DIR):
        sys.exit(f"ERROR: {PATCH_DIR}/ missing. Run 1_extract_patches.py first.")

    os.makedirs(RUNS_DIR, exist_ok=True)
    fold_splits, label_map = build_kfold_splits()

    fold_results = []
    pooled_probs, pooled_labels, pooled_pids = [], [], []

    for fold_idx in range(N_FOLDS):
        print(f"\n=== Fold {fold_idx + 1}/{N_FOLDS} ===")
        test_m, (probs, labels, pids) = train_one_fold(
            fold_idx, fold_splits[fold_idx], label_map, device
        )
        fold_results.append(test_m)
        pooled_probs.extend(probs); pooled_labels.extend(labels); pooled_pids.extend(pids)

    # ---- Aggregate ----
    aucs = [m["auc"] for m in fold_results if not np.isnan(m["auc"])]
    f1s = [m["f1"] for m in fold_results]
    accs = [m["acc"] for m in fold_results]

    # Pooled patient-level: every patient is a test patient in exactly one fold.
    pooled_metrics = patient_level_metrics(pooled_probs, pooled_labels, pooled_pids)

    summary = []
    summary.append("=== Patient-level Stratified 5-Fold CV ===\n")
    for i, m in enumerate(fold_results):
        summary.append(f"Fold {i}: AUC={m['auc']:.4f}  F1={m['f1']:.4f}  Acc={m['acc']:.4f}")
    summary.append("")
    summary.append(f"Per-fold AUC:    {np.nanmean(aucs):.4f} +/- {np.nanstd(aucs):.4f}  (n={len(aucs)})")
    summary.append(f"Per-fold F1:     {np.mean(f1s):.4f} +/- {np.std(f1s):.4f}")
    summary.append(f"Per-fold Acc:    {np.mean(accs):.4f} +/- {np.std(accs):.4f}")
    summary.append("")
    summary.append(f"Pooled patient-level AUC: {pooled_metrics['auc']:.4f}")
    summary.append(f"Pooled patient-level F1:  {pooled_metrics['f1']:.4f}")
    summary.append(f"Pooled patient-level Acc: {pooled_metrics['acc']:.4f}")
    summary.append("")
    summary.append("All patient predictions (pooled across folds):")
    summary.append(pooled_metrics["per_patient"].to_string(index=False))

    text = "\n".join(summary)
    print("\n" + text)
    with open(CV_RESULTS_PATH, "w") as f:
        f.write(text + "\n")
    print(f"\nSaved {CV_RESULTS_PATH}, {SPLITS_PATH}, {RUNS_DIR}/fold_*/best_model.pt")


if __name__ == "__main__":
    main()
