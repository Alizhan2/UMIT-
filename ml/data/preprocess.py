"""
CBC Data Preprocessing Pipeline for Umit AI Leukemia Classifier.

Converts raw CBC JSON records → normalized features → train/val/test splits.

Usage:
    # From raw synthetic or clinic data
    python preprocess.py --input raw/synthetic.json --output-dir processed/

    # With custom split ratios
    python preprocess.py --input raw/synthetic.json --output-dir processed/ \\
        --train 0.70 --val 0.15 --test 0.15 --seed 42

    # From multiple input files (merged)
    python preprocess.py --input raw/synthetic.json raw/clinic_batch1.json \\
        --output-dir processed/

Output:
    processed/train.json  — 70% of data, {"features": [...], "label": 0|1}
    processed/val.json    — 15%
    processed/test.json   — 15%
    processed/stats.json  — normalization statistics (mean/std per feature)
    processed/metadata.json — dataset metadata (counts, class distribution)
"""

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────
# Feature columns in the order the model expects
# ──────────────────────────────────────────────────────────────
FEATURE_ORDER = [
    "wbc",       # Лейкоциты      ×10⁹/л
    "rbc",       # Эритроциты     ×10¹²/л
    "hgb",       # Гемоглобин     г/л
    "hct",       # Гематокрит     %
    "plt",       # Тромбоциты     ×10⁹/л
    "neut_pct",  # Нейтрофилы     %
    "lymph_pct", # Лимфоциты      %
    "mono_pct",  # Моноциты       %
    "eos_pct",   # Эозинофилы     %
    "baso_pct",  # Базофилы       %
]

# Physiologically plausible hard limits — any value outside → flagged/clamped
HARD_LIMITS: dict[str, tuple[float, float]] = {
    "wbc":       (0.1,  500.0),
    "rbc":       (0.5,   10.0),
    "hgb":       (20,    250),
    "hct":       (5,     90),
    "plt":       (1,   2000),
    "neut_pct":  (0,    100),
    "lymph_pct": (0,    100),
    "mono_pct":  (0,    100),
    "eos_pct":   (0,    100),
    "baso_pct":  (0,    100),
}


# ──────────────────────────────────────────────────────────────
# Validation
# ──────────────────────────────────────────────────────────────

def validate_record(record: dict[str, Any]) -> tuple[bool, list[str]]:
    """
    Validate a raw CBC record.

    Returns:
        (is_valid, list_of_issues)
    """
    issues: list[str] = []
    pid = record.get("patient_id", "?")

    for field in FEATURE_ORDER:
        val = record.get(field)
        if val is None:
            issues.append(f"Missing field: {field}")
            continue
        if not isinstance(val, (int, float)):
            issues.append(f"Non-numeric {field}={val!r}")
            continue
        lo, hi = HARD_LIMITS[field]
        if val < lo or val > hi:
            issues.append(f"Out of range {field}={val} (expected {lo}–{hi})")

    # Differential sum check (neut + lymph + mono + eos + baso ≈ 100%)
    diff_fields = ["neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct"]
    if all(record.get(f) is not None for f in diff_fields):
        total = sum(record[f] for f in diff_fields)
        if not (85 <= total <= 115):
            issues.append(f"Differential sum={total:.1f}% (expected ~100%)")

    if "label" not in record:
        issues.append("Missing label (0=healthy, 1=leukemia)")
    elif record["label"] not in (0, 1):
        issues.append(f"Invalid label={record['label']}")

    return len(issues) == 0, issues


# ──────────────────────────────────────────────────────────────
# Normalization
# ──────────────────────────────────────────────────────────────

class CBCNormalizer:
    """
    Z-score normalizer fitted on the training set.

    Saves mean/std to stats.json so inference can reproduce normalization.
    """

    def __init__(self) -> None:
        self.mean_: np.ndarray | None = None
        self.std_:  np.ndarray | None = None
        self._fitted = False

    def fit(self, raw_records: list[dict[str, Any]]) -> "CBCNormalizer":
        """Compute mean/std from a list of raw records."""
        matrix = np.array(
            [[r[f] for f in FEATURE_ORDER] for r in raw_records],
            dtype=np.float32,
        )
        self.mean_ = matrix.mean(axis=0)
        self.std_  = matrix.std(axis=0)
        # Avoid division by zero
        self.std_[self.std_ < 1e-8] = 1.0
        self._fitted = True
        return self

    def transform(self, record: dict[str, Any]) -> list[float]:
        """Z-score normalize a single record → list of 10 floats."""
        if not self._fitted:
            raise RuntimeError("Call fit() before transform()")
        raw = np.array([record[f] for f in FEATURE_ORDER], dtype=np.float32)
        normalized = (raw - self.mean_) / self.std_
        return normalized.tolist()

    def fit_transform(self, records: list[dict[str, Any]]) -> list[list[float]]:
        """Fit then transform all records."""
        self.fit(records)
        return [self.transform(r) for r in records]

    def save(self, path: str | Path) -> None:
        """Save normalization statistics to JSON."""
        stats = {
            "feature_order": FEATURE_ORDER,
            "mean": self.mean_.tolist(),
            "std":  self.std_.tolist(),
        }
        with open(path, "w") as f:
            json.dump(stats, f, indent=2)
        logger.info("Saved normalization stats → %s", path)

    @classmethod
    def load(cls, path: str | Path) -> "CBCNormalizer":
        """Load a previously saved normalizer from JSON."""
        with open(path) as f:
            stats = json.load(f)
        obj = cls()
        obj.mean_ = np.array(stats["mean"], dtype=np.float32)
        obj.std_  = np.array(stats["std"],  dtype=np.float32)
        obj._fitted = True
        return obj


# ──────────────────────────────────────────────────────────────
# Splitting
# ──────────────────────────────────────────────────────────────

def stratified_split(
    records: list[dict],
    train_ratio: float = 0.70,
    val_ratio:   float = 0.15,
    seed:        int   = 42,
) -> tuple[list[dict], list[dict], list[dict]]:
    """
    Stratified train/val/test split preserving class balance.

    Args:
        records: Raw CBC records with 'label' key.
        train_ratio: Fraction for training.
        val_ratio: Fraction for validation (test = 1 - train - val).
        seed: Random seed.

    Returns:
        (train_records, val_records, test_records)
    """
    rng = np.random.default_rng(seed)

    class0 = [r for r in records if r["label"] == 0]
    class1 = [r for r in records if r["label"] == 1]

    def _split_class(items: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
        indices = rng.permutation(len(items)).tolist()
        n = len(items)
        n_train = int(n * train_ratio)
        n_val   = int(n * val_ratio)
        train = [items[i] for i in indices[:n_train]]
        val   = [items[i] for i in indices[n_train:n_train + n_val]]
        test  = [items[i] for i in indices[n_train + n_val:]]
        return train, val, test

    tr0, v0, te0 = _split_class(class0)
    tr1, v1, te1 = _split_class(class1)

    train = tr0 + tr1
    val   = v0  + v1
    test  = te0 + te1

    # Final shuffle within each split
    rng.shuffle(train)
    rng.shuffle(val)
    rng.shuffle(test)

    return train, val, test


# ──────────────────────────────────────────────────────────────
# Main pipeline
# ──────────────────────────────────────────────────────────────

def run_pipeline(
    input_paths:  list[str | Path],
    output_dir:   str | Path,
    train_ratio:  float = 0.70,
    val_ratio:    float = 0.15,
    seed:         int   = 42,
) -> None:
    """
    Full preprocessing pipeline:
        1. Load & merge raw files
        2. Validate records (skip invalid)
        3. Stratified split
        4. Fit normalizer on training set only
        5. Transform all splits
        6. Save processed JSON + stats + metadata

    Args:
        input_paths: One or more raw JSON files.
        output_dir: Directory to write processed splits and stats.
        train_ratio: Training split fraction.
        val_ratio: Validation split fraction.
        seed: Random seed.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load and merge
    all_records: list[dict] = []
    for path in input_paths:
        with open(path, encoding="utf-8") as f:
            batch = json.load(f)
        logger.info("Loaded %d records from %s", len(batch), path)
        all_records.extend(batch)

    logger.info("Total loaded: %d records", len(all_records))

    # 2. Validate
    valid: list[dict] = []
    skipped = 0
    for rec in all_records:
        ok, issues = validate_record(rec)
        if ok:
            valid.append(rec)
        else:
            skipped += 1
            pid = rec.get("patient_id", "?")
            logger.warning("Skipping patient_id=%s: %s", pid, "; ".join(issues))

    logger.info(
        "Validation: %d valid, %d skipped (%.1f%% pass rate)",
        len(valid), skipped, 100 * len(valid) / max(len(all_records), 1),
    )

    if len(valid) < 100:
        raise ValueError(f"Too few valid records ({len(valid)}) — check your input data.")

    # 3. Stratified split
    train_raw, val_raw, test_raw = stratified_split(valid, train_ratio, val_ratio, seed)
    logger.info(
        "Split: train=%d val=%d test=%d", len(train_raw), len(val_raw), len(test_raw)
    )

    # 4. Fit normalizer on training set only (no data leakage)
    normalizer = CBCNormalizer()
    normalizer.fit(train_raw)
    normalizer.save(output_dir / "stats.json")

    # 5. Transform all splits
    def _to_processed(records: list[dict]) -> list[dict]:
        return [
            {"features": normalizer.transform(r), "label": int(r["label"])}
            for r in records
        ]

    splits = {
        "train": _to_processed(train_raw),
        "val":   _to_processed(val_raw),
        "test":  _to_processed(test_raw),
    }

    # 6. Save splits
    for split_name, data in splits.items():
        path = output_dir / f"{split_name}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        pos = sum(1 for d in data if d["label"] == 1)
        neg = sum(1 for d in data if d["label"] == 0)
        logger.info("Saved %s: %d records (pos=%d neg=%d) → %s", split_name, len(data), pos, neg, path)

    # 7. Save metadata
    metadata = {
        "total_records": len(valid),
        "skipped_records": skipped,
        "splits": {
            name: {
                "n": len(data),
                "positive": sum(1 for d in data if d["label"] == 1),
                "negative": sum(1 for d in data if d["label"] == 0),
                "positive_ratio": sum(1 for d in data if d["label"] == 1) / max(len(data), 1),
            }
            for name, data in splits.items()
        },
        "feature_order": FEATURE_ORDER,
        "normalization": "z-score (mean/std from train set)",
        "seed": seed,
        "train_ratio": train_ratio,
        "val_ratio": val_ratio,
        "test_ratio": round(1 - train_ratio - val_ratio, 4),
    }
    with open(output_dir / "metadata.json", "w") as f:
        json.dump(metadata, f, indent=2)
    logger.info("Saved metadata → %s/metadata.json", output_dir)

    # Print summary
    print("\n" + "="*55)
    print("  PREPROCESSING COMPLETE")
    print("="*55)
    for split_name, info in metadata["splits"].items():
        print(f"  {split_name:<6}  {info['n']:>5} records  "
              f"(+{info['positive']} / -{info['negative']}  "
              f"pos_rate={info['positive_ratio']:.1%})")
    print(f"\n  Output: {output_dir.resolve()}")
    print("="*55 + "\n")


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    parser = argparse.ArgumentParser(
        description="Preprocess raw CBC JSON data for leukemia classifier training"
    )
    parser.add_argument(
        "--input", nargs="+", required=True,
        help="Path(s) to raw JSON input file(s)",
    )
    parser.add_argument(
        "--output-dir", default="processed",
        help="Directory for processed train/val/test splits (default: processed/)",
    )
    parser.add_argument("--train", type=float, default=0.70, help="Train split ratio")
    parser.add_argument("--val",   type=float, default=0.15, help="Validation split ratio")
    parser.add_argument("--seed",  type=int,   default=42,   help="Random seed")
    args = parser.parse_args()

    if abs(args.train + args.val - 0.85) > 0.01 and (args.train + args.val) >= 1.0:
        parser.error("--train + --val must be < 1.0")

    # Resolve paths relative to ml/data/
    base = Path(__file__).parent
    input_paths = [base / p for p in args.input]
    output_dir  = base / args.output_dir

    run_pipeline(
        input_paths=input_paths,
        output_dir=output_dir,
        train_ratio=args.train,
        val_ratio=args.val,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
