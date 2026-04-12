"""
Evaluation metrics for leukemia diagnostic models.

Usage:
    python metrics.py --model ollama --test-set data/test_set.json
    python metrics.py --model proprietary --test-set data/test_set.json
"""

import argparse
import json
import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

# Minimum acceptable thresholds — DO NOT lower without CTO approval
MINIMUM_THRESHOLDS = {
    "sensitivity": 0.90,
    "specificity": 0.85,
    "auc_roc": 0.92,
    "f1_score": 0.88,
}


def calculate_sensitivity(tp: int, fn: int) -> float:
    """
    Вычисляет sensitivity (recall) диагностической модели.

    Args:
        tp: True positives — выявленные случаи лейкемии
        fn: False negatives — пропущенные случаи

    Returns:
        Значение от 0.0 до 1.0
    """
    return tp / (tp + fn) if (tp + fn) > 0 else 0.0


def calculate_specificity(tn: int, fp: int) -> float:
    """
    Вычисляет specificity диагностической модели.

    Args:
        tn: True negatives — правильно исключённые случаи
        fp: False positives — ложные тревоги

    Returns:
        Значение от 0.0 до 1.0
    """
    return tn / (tn + fp) if (tn + fp) > 0 else 0.0


def calculate_f1(precision: float, sensitivity: float) -> float:
    """
    Вычисляет F1-score.

    Args:
        precision: Точность (PPV)
        sensitivity: Полнота (recall)

    Returns:
        F1 score от 0.0 до 1.0
    """
    denom = precision + sensitivity
    return 2 * (precision * sensitivity) / denom if denom > 0 else 0.0


def calculate_auc_roc(y_true: list[int], y_scores: list[float]) -> float:
    """
    Вычисляет AUC-ROC методом трапеций.

    Args:
        y_true: Истинные метки (0 или 1)
        y_scores: Предсказанные вероятности

    Returns:
        AUC-ROC от 0.0 до 1.0
    """
    pairs = sorted(zip(y_scores, y_true), reverse=True)
    n_pos = sum(y_true)
    n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.0

    tp = fp = 0
    tpr_prev = fpr_prev = 0.0
    auc = 0.0

    for _, label in pairs:
        if label == 1:
            tp += 1
        else:
            fp += 1
        tpr = tp / n_pos
        fpr = fp / n_neg
        auc += (fpr - fpr_prev) * (tpr + tpr_prev) / 2
        tpr_prev, fpr_prev = tpr, fpr

    return auc


def evaluate_from_file(test_set_path: str, model_name: str) -> dict[str, float]:
    """
    Load test set and compute all metrics.

    Test set JSON format:
    [{"cbc": {...}, "label": 1, "predicted_probability": 0.85}, ...]

    Args:
        test_set_path: Path to test set JSON file.
        model_name: Human-readable model name for logging.

    Returns:
        Dict with all metric values.
    """
    path = Path(test_set_path)
    if not path.exists():
        raise FileNotFoundError(f"Test set not found: {path}")

    with open(path) as f:
        data = json.load(f)

    y_true = [int(d["label"]) for d in data]
    y_scores = [float(d["predicted_probability"]) for d in data]
    y_pred = [1 if s >= 0.5 else 0 for s in y_scores]

    tp = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 1)
    tn = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 0)
    fp = sum(1 for t, p in zip(y_true, y_pred) if t == 0 and p == 1)
    fn = sum(1 for t, p in zip(y_true, y_pred) if t == 1 and p == 0)

    sensitivity = calculate_sensitivity(tp, fn)
    specificity = calculate_specificity(tn, fp)
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    f1 = calculate_f1(precision, sensitivity)
    auc = calculate_auc_roc(y_true, y_scores)

    metrics = {
        "model": model_name,
        "n_samples": len(data),
        "n_positive": sum(y_true),
        "sensitivity": sensitivity,
        "specificity": specificity,
        "precision": precision,
        "f1_score": f1,
        "auc_roc": auc,
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
    }

    _print_report(metrics)
    _check_thresholds(metrics)

    return metrics


def _print_report(metrics: dict) -> None:
    sep = "─" * 50
    print(f"\n{sep}")
    print(f"  Evaluation Report — {metrics['model']}")
    print(sep)
    print(f"  Samples:      {metrics['n_samples']} ({metrics['n_positive']} positive)")
    print(f"  Sensitivity:  {metrics['sensitivity']:.4f}  (min {MINIMUM_THRESHOLDS['sensitivity']})")
    print(f"  Specificity:  {metrics['specificity']:.4f}  (min {MINIMUM_THRESHOLDS['specificity']})")
    print(f"  Precision:    {metrics['precision']:.4f}")
    print(f"  F1-Score:     {metrics['f1_score']:.4f}   (min {MINIMUM_THRESHOLDS['f1_score']})")
    print(f"  AUC-ROC:      {metrics['auc_roc']:.4f}   (min {MINIMUM_THRESHOLDS['auc_roc']})")
    print(f"  TP/TN/FP/FN:  {metrics['tp']}/{metrics['tn']}/{metrics['fp']}/{metrics['fn']}")
    print(sep)


def _check_thresholds(metrics: dict) -> None:
    failed = []
    for key, minimum in MINIMUM_THRESHOLDS.items():
        value = metrics.get(key, 0.0)
        status = "PASS" if value >= minimum else "FAIL"
        if status == "FAIL":
            failed.append(f"{key}={value:.4f} < {minimum}")

    if failed:
        print(f"\n  ⚠ THRESHOLD FAILURES: {', '.join(failed)}")
        print("  DO NOT merge — report to CTO (arustanov.almat.development@gmail.com)\n")
    else:
        print("\n  ✓ All thresholds passed. Safe to merge.\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Evaluate leukemia model metrics")
    parser.add_argument("--model", required=True, help="Model name: ollama | proprietary")
    parser.add_argument("--test-set", required=True, help="Path to test_set.json")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO)
    evaluate_from_file(args.test_set, args.model)
