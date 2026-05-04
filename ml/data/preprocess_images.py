"""
Image Dataset Preprocessing for Umit AI Vision Model.

Scans the downloaded raw image datasets and creates JSON manifests
for train/val/test splits without copying files (saves disk space).

Supported datasets:
  - priyaadharshinivs062/leukemia-dataset  → 5-class (ALL/AML/CLL/CML/normal)
  - andrewmvd/leukemia-classification (C-NMC 2019) → binary (ALL/normal)

Output manifests:
  ml/data/images/train.json  — {"path": "...", "label": 0, "class": "ALL"}
  ml/data/images/val.json
  ml/data/images/test.json
  ml/data/images/metadata.json

Usage:
    cd ml/data
    python preprocess_images.py
    python preprocess_images.py --val-split 0.15 --seed 42 --skip-cnmc
"""

import argparse
import json
import logging
import random
from pathlib import Path

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────
# Class definitions
# ──────────────────────────────────────────────────────────────

CLASSES = ["ALL", "AML", "CLL", "CML", "normal"]
CLASS_TO_IDX: dict[str, int] = {c: i for i, c in enumerate(CLASSES)}

# Maps raw folder names → class name (matched by prefix, lowercase)
FOLDER_TO_CLASS: dict[str, str] = {
    # priyaadharshinivs062 train folders
    "all train": "ALL",
    "aml train": "AML",
    "cll train": "CLL",
    "cml":       "CML",
    "h train":   "normal",
    # priyaadharshinivs062 test folders (may have timestamp suffix like "ALL TEST-20230225...")
    "all test":  "ALL",
    "aml test":  "AML",
    "cll test":  "CLL",
    "cml test":  "CML",
    "h test":    "normal",
    # C-NMC folders
    "all":       "ALL",
    "hem":       "normal",
}


def _folder_name_to_class(folder_name: str) -> str | None:
    """Match folder name → class, handling timestamp suffixes like 'ALL TEST-20230225Z-001'."""
    lower = folder_name.lower().strip()
    if lower in FOLDER_TO_CLASS:
        return FOLDER_TO_CLASS[lower]
    for key, cls in FOLDER_TO_CLASS.items():
        if lower.startswith(key):
            return cls
    return None

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif"}


# ──────────────────────────────────────────────────────────────
# Scanning
# ──────────────────────────────────────────────────────────────

def scan_folder(folder: Path, class_name: str) -> list[dict]:
    """Return list of manifest entries for all images in folder."""
    entries = []
    for f in folder.iterdir():
        if f.suffix.lower() in IMAGE_EXTENSIONS:
            entries.append({
                "path":  str(f.resolve()),
                "label": CLASS_TO_IDX[class_name],
                "class": class_name,
            })
    return entries


def scan_5class_dataset(raw_dir: Path) -> tuple[list[dict], list[dict]]:
    """
    Scan priyaadharshinivs062 dataset.

    Returns:
        (train_entries, test_entries)
    """
    train_entries: list[dict] = []
    test_entries:  list[dict] = []

    # Train: raw_dir/train/train/<class folder>/<class folder>/<images>
    train_root = raw_dir / "train" / "train"
    if train_root.exists():
        for class_folder in train_root.iterdir():
            if not class_folder.is_dir():
                continue
            class_name = _folder_name_to_class(class_folder.name)
            if class_name is None:
                logger.warning("Unknown train folder: %s -- skipping", class_folder.name)
                continue
            # Files may be one level deeper (e.g. "all train/all train/")
            inner = class_folder / class_folder.name
            scan_from = inner if inner.is_dir() else class_folder
            entries = scan_folder(scan_from, class_name)
            logger.info("5-class train %s: %d images", class_name, len(entries))
            train_entries.extend(entries)

    # Test: raw_dir/test/test/<CLASS TEST-timestamp>/<CLASS TEST>/<images>
    test_root = raw_dir / "test" / "test"
    if test_root.exists():
        for class_folder in test_root.iterdir():
            if not class_folder.is_dir():
                continue
            class_name = _folder_name_to_class(class_folder.name)
            if class_name is None:
                logger.warning("Unknown test folder: %s -- skipping", class_folder.name)
                continue
            # Find the subfolder that contains images (may be one level deeper)
            scan_from = class_folder
            subdirs = [d for d in class_folder.iterdir() if d.is_dir()]
            if subdirs:
                scan_from = subdirs[0]  # e.g. "ALL TEST/" inside "ALL TEST-20230225Z-001/"
            entries = scan_folder(scan_from, class_name)
            logger.info("5-class test %s: %d images", class_name, len(entries))
            test_entries.extend(entries)

    return train_entries, test_entries


def scan_cnmc_dataset(raw_dir: Path) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Scan C-NMC 2019 (andrewmvd/leukemia-classification) dataset.

    Structure:
        training_data/fold_{0,1,2}/all|hem/
        validation_data/C-NMC_test_prelim_phase_data/  ← labeled via CSV
        testing_data/C-NMC_test_final_phase_data/      ← labeled via CSV

    Note: validation/test folders contain mixed images with labels in CSV.
    We only use the training folds here (labeled by folder name).

    Returns:
        (fold_train, fold_val, fold_test) — lists of manifest entries
    """
    cnmc_root = raw_dir / "C-NMC_Leukemia"
    if not cnmc_root.exists():
        logger.warning("C-NMC dataset not found at %s", cnmc_root)
        return [], [], []

    all_fold_entries: list[dict] = []

    training_root = cnmc_root / "training_data"
    if training_root.exists():
        for fold_dir in sorted(training_root.iterdir()):
            if not fold_dir.is_dir() or not fold_dir.name.startswith("fold_"):
                continue
            for class_folder in fold_dir.iterdir():
                if not class_folder.is_dir():
                    continue
                class_name = _folder_name_to_class(class_folder.name)
                if class_name is None:
                    logger.warning("Unknown C-NMC folder: %s -- skipping", class_folder.name)
                    continue
                entries = scan_folder(class_folder, class_name)
                logger.info("C-NMC %s/%s: %d images", fold_dir.name, class_name, len(entries))
                all_fold_entries.extend(entries)

    # Check for labeled validation/test CSVs
    val_csv = cnmc_root / "validation_data" / "C-NMC_test_prelim_phase_data" / "labels.csv"
    val_entries = _load_cnmc_labeled_set(
        cnmc_root / "validation_data" / "C-NMC_test_prelim_phase_data",
        val_csv,
    )

    test_csv = cnmc_root / "testing_data" / "C-NMC_test_final_phase_data" / "labels.csv"
    test_entries = _load_cnmc_labeled_set(
        cnmc_root / "testing_data" / "C-NMC_test_final_phase_data",
        test_csv,
    )

    return all_fold_entries, val_entries, test_entries


def _load_cnmc_labeled_set(folder: Path, csv_path: Path) -> list[dict]:
    """Load C-NMC labeled set from CSV if available, otherwise skip (no labels)."""
    if not folder.exists():
        return []

    entries = []

    if csv_path.exists():
        import csv
        with open(csv_path) as f:
            reader = csv.DictReader(f)
            for row in reader:
                fname = row.get("new_filename") or row.get("filename") or row.get("image")
                label_raw = row.get("labels") or row.get("label") or row.get("ground_truth")
                if not fname or label_raw is None:
                    continue
                img_path = folder / fname
                if not img_path.exists():
                    continue
                # C-NMC: 0=hem (normal), 1=all (ALL)
                class_name = "ALL" if int(label_raw) == 1 else "normal"
                entries.append({
                    "path":  str(img_path.resolve()),
                    "label": CLASS_TO_IDX[class_name],
                    "class": class_name,
                })
        logger.info("C-NMC labeled set %s: %d images", folder.name, len(entries))
    else:
        logger.info("No labels CSV at %s — skipping labeled set", folder)

    return entries


# ──────────────────────────────────────────────────────────────
# Splitting helpers
# ──────────────────────────────────────────────────────────────

def stratified_val_split(
    entries: list[dict],
    val_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[list[dict], list[dict]]:
    """Split entries into train/val preserving class balance."""
    rng = random.Random(seed)

    per_class: dict[str, list[dict]] = {}
    for e in entries:
        per_class.setdefault(e["class"], []).append(e)

    train_out, val_out = [], []
    for cls, items in per_class.items():
        shuffled = items[:]
        rng.shuffle(shuffled)
        n_val = max(1, int(len(shuffled) * val_ratio))
        val_out.extend(shuffled[:n_val])
        train_out.extend(shuffled[n_val:])

    rng.shuffle(train_out)
    rng.shuffle(val_out)
    return train_out, val_out


# ──────────────────────────────────────────────────────────────
# Main pipeline
# ──────────────────────────────────────────────────────────────

def build_manifests(
    raw_dir: Path,
    output_dir: Path,
    val_ratio: float = 0.15,
    seed: int = 42,
    skip_cnmc: bool = False,
) -> None:
    """
    Scan raw datasets → create train/val/test manifests.

    Args:
        raw_dir: Path to ml/data/raw/
        output_dir: Path to ml/data/images/ (manifests go here)
        val_ratio: Fraction of 5-class train data used for validation.
        seed: Random seed.
        skip_cnmc: Skip C-NMC dataset (use only 5-class dataset).
    """
    output_dir.mkdir(parents=True, exist_ok=True)

    # ── 5-class dataset ──────────────────────────────────────
    train_5, test_5 = scan_5class_dataset(raw_dir)
    train_5_final, val_5 = stratified_val_split(train_5, val_ratio, seed)
    logger.info(
        "5-class dataset: train=%d  val=%d  test=%d",
        len(train_5_final), len(val_5), len(test_5),
    )

    # ── C-NMC dataset ────────────────────────────────────────
    cnmc_train, cnmc_val, cnmc_test = [], [], []
    if not skip_cnmc:
        cnmc_all, cnmc_val_labeled, cnmc_test_labeled = scan_cnmc_dataset(raw_dir)
        cnmc_train_split, cnmc_val_split = stratified_val_split(cnmc_all, val_ratio, seed)
        cnmc_train = cnmc_train_split
        # Use labeled val/test if available, otherwise use auto-split
        cnmc_val  = cnmc_val_labeled  if cnmc_val_labeled  else cnmc_val_split
        cnmc_test = cnmc_test_labeled if cnmc_test_labeled else []
        logger.info(
            "C-NMC dataset: train=%d  val=%d  test=%d",
            len(cnmc_train), len(cnmc_val), len(cnmc_test),
        )

    # ── Merge ────────────────────────────────────────────────
    final_train = train_5_final + cnmc_train
    final_val   = val_5 + cnmc_val
    final_test  = test_5 + cnmc_test

    random.Random(seed).shuffle(final_train)
    random.Random(seed).shuffle(final_val)
    random.Random(seed).shuffle(final_test)

    # ── Save manifests ───────────────────────────────────────
    splits = {"train": final_train, "val": final_val, "test": final_test}
    for name, data in splits.items():
        path = output_dir / f"{name}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        logger.info("Saved %s manifest: %d entries → %s", name, len(data), path)

    # ── Metadata ─────────────────────────────────────────────
    def class_distribution(entries: list[dict]) -> dict[str, int]:
        dist: dict[str, int] = {c: 0 for c in CLASSES}
        for e in entries:
            dist[e["class"]] = dist.get(e["class"], 0) + 1
        return dist

    metadata = {
        "classes": CLASSES,
        "class_to_idx": CLASS_TO_IDX,
        "splits": {
            name: {
                "total": len(data),
                "distribution": class_distribution(data),
            }
            for name, data in splits.items()
        },
        "val_ratio": val_ratio,
        "seed": seed,
        "datasets": {
            "5class": {"train": len(train_5_final), "val": len(val_5), "test": len(test_5)},
            "cnmc":   {"train": len(cnmc_train), "val": len(cnmc_val), "test": len(cnmc_test)},
        },
    }
    with open(output_dir / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)

    # ── Print summary ────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  IMAGE DATASET MANIFESTS READY")
    print("=" * 60)
    for split_name, info in metadata["splits"].items():
        print(f"\n  {split_name.upper()}  ({info['total']} images)")
        for cls, cnt in info["distribution"].items():
            print(f"    {cls:<8} {cnt:>5}")
    print(f"\n  Output: {output_dir.resolve()}")
    print("=" * 60 + "\n")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Build image dataset manifests for EfficientNetB3 training"
    )
    parser.add_argument(
        "--raw-dir", default=None,
        help="Path to ml/data/raw/ (default: auto-detect relative to this script)",
    )
    parser.add_argument(
        "--output-dir", default=None,
        help="Output directory for manifests (default: ml/data/images/)",
    )
    parser.add_argument("--val-split", type=float, default=0.15)
    parser.add_argument("--seed",      type=int,   default=42)
    parser.add_argument(
        "--skip-cnmc", action="store_true",
        help="Skip C-NMC binary dataset (use only 5-class dataset)",
    )
    args = parser.parse_args()

    base = Path(__file__).parent
    raw_dir    = Path(args.raw_dir)    if args.raw_dir    else base / "raw"
    output_dir = Path(args.output_dir) if args.output_dir else base / "images"

    build_manifests(
        raw_dir=raw_dir,
        output_dir=output_dir,
        val_ratio=args.val_split,
        seed=args.seed,
        skip_cnmc=args.skip_cnmc,
    )


if __name__ == "__main__":
    main()
