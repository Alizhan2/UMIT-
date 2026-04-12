"""Unit tests for ml/evaluation/metrics.py."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent / "ml" / "evaluation"))

from metrics import (
    calculate_auc_roc,
    calculate_f1,
    calculate_sensitivity,
    calculate_specificity,
)


class TestSensitivity:
    def test_perfect_sensitivity(self):
        assert calculate_sensitivity(tp=100, fn=0) == 1.0

    def test_zero_sensitivity(self):
        assert calculate_sensitivity(tp=0, fn=100) == 0.0

    def test_normal_sensitivity(self):
        result = calculate_sensitivity(tp=90, fn=10)
        assert abs(result - 0.9) < 1e-6

    def test_division_by_zero_safe(self):
        assert calculate_sensitivity(tp=0, fn=0) == 0.0


class TestSpecificity:
    def test_perfect_specificity(self):
        assert calculate_specificity(tn=100, fp=0) == 1.0

    def test_zero_specificity(self):
        assert calculate_specificity(tn=0, fp=100) == 0.0

    def test_normal_specificity(self):
        result = calculate_specificity(tn=85, fp=15)
        assert abs(result - 0.85) < 1e-6


class TestF1:
    def test_perfect_f1(self):
        assert calculate_f1(precision=1.0, sensitivity=1.0) == 1.0

    def test_zero_f1(self):
        assert calculate_f1(precision=0.0, sensitivity=0.0) == 0.0

    def test_typical_f1(self):
        result = calculate_f1(precision=0.88, sensitivity=0.90)
        expected = 2 * (0.88 * 0.90) / (0.88 + 0.90)
        assert abs(result - expected) < 1e-6


class TestAUCROC:
    def test_perfect_classifier(self):
        y_true = [1, 1, 0, 0]
        y_scores = [0.9, 0.8, 0.2, 0.1]
        auc = calculate_auc_roc(y_true, y_scores)
        assert abs(auc - 1.0) < 0.01

    def test_random_classifier(self):
        import random
        random.seed(42)
        y_true = [random.randint(0, 1) for _ in range(1000)]
        y_scores = [random.random() for _ in range(1000)]
        auc = calculate_auc_roc(y_true, y_scores)
        assert 0.4 < auc < 0.6  # should be around 0.5

    def test_no_positive_class(self):
        assert calculate_auc_roc([0, 0, 0], [0.5, 0.3, 0.8]) == 0.0
