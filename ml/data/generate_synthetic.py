"""
Synthetic CBC Dataset Generator for Umit AI Leukemia Classifier.

Generates realistic Complete Blood Count (CBC) records for:
- Healthy controls (label=0)
- Leukemia cases (label=1) with subtypes: ALL, AML, CLL, CML

Usage:
    python generate_synthetic.py --n-healthy 1500 --n-leukemia 500 --output raw/synthetic.json
    python generate_synthetic.py --n-healthy 2000 --n-leukemia 800 --seed 123 --output raw/synthetic.json

Clinical references:
    - ALL (Acute Lymphoblastic Leukemia): Very high WBC, low RBC/HGB, very high lymph_pct
    - AML (Acute Myeloid Leukemia): Very high WBC, high neut_pct or blast presence (mono↑), low PLT
    - CLL (Chronic Lymphocytic Leukemia): Moderate-high WBC, very high lymph_pct, normal RBC early
    - CML (Chronic Myeloid Leukemia): Very high WBC, high neut_pct, often normal PLT early
"""

import argparse
import json
import random
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal

import numpy as np

# ──────────────────────────────────────────────────────────────
# Reference ranges (for adult population, normal)
# ──────────────────────────────────────────────────────────────
NORMAL_RANGES: dict[str, tuple[float, float]] = {
    "wbc":       (4.0,  11.0),    # ×10⁹/л
    "rbc":       (3.8,   5.8),    # ×10¹²/л
    "hgb":       (115,  175),     # г/л
    "hct":       (35,    52),     # %
    "plt":       (150,  400),     # ×10⁹/л
    "neut_pct":  (45,    75),     # %
    "lymph_pct": (20,    45),     # %
    "mono_pct":  (2,     10),     # %
    "eos_pct":   (1,      6),     # %
    "baso_pct":  (0,    1.5),     # %
}

LeukemiaSubtype = Literal["ALL", "AML", "CLL", "CML"]


@dataclass
class CBCRecord:
    patient_id: str
    wbc: float
    rbc: float
    hgb: float
    hct: float
    plt: float
    neut_pct: float
    lymph_pct: float
    mono_pct: float
    eos_pct: float
    baso_pct: float
    label: int              # 0 = healthy, 1 = leukemia
    subtype: str = ""       # "ALL" | "AML" | "CLL" | "CML" | ""
    age_group: str = "adult"


def _clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def _rng(lo: float, hi: float, rng: np.random.Generator) -> float:
    """Uniform sample with small Gaussian jitter for realism."""
    base = rng.uniform(lo, hi)
    jitter = rng.normal(0, (hi - lo) * 0.03)
    return _clamp(base + jitter, lo * 0.5, hi * 1.5)


def _normalize_differential(neut: float, lymph: float, mono: float,
                             eos: float, baso: float,
                             rng: np.random.Generator) -> tuple[float, float, float, float, float]:
    """Ensure differential percentages sum to ~100%."""
    total = neut + lymph + mono + eos + baso
    if total <= 0:
        total = 100.0
    factor = 100.0 / total
    # Apply small noise after normalization
    neut  = _clamp(neut  * factor + rng.normal(0, 0.5), 0, 100)
    lymph = _clamp(lymph * factor + rng.normal(0, 0.5), 0, 100)
    mono  = _clamp(mono  * factor + rng.normal(0, 0.3), 0, 30)
    eos   = _clamp(eos   * factor + rng.normal(0, 0.2), 0, 15)
    baso  = _clamp(baso  * factor + rng.normal(0, 0.1), 0, 5)
    # Re-normalize to sum exactly to 100
    s = neut + lymph + mono + eos + baso
    return neut/s*100, lymph/s*100, mono/s*100, eos/s*100, baso/s*100


def generate_healthy(rng: np.random.Generator) -> dict:
    """Generate a CBC record for a healthy adult."""
    wbc   = _rng(*NORMAL_RANGES["wbc"], rng)
    rbc   = _rng(*NORMAL_RANGES["rbc"], rng)
    hgb   = _rng(*NORMAL_RANGES["hgb"], rng)
    hct   = _rng(*NORMAL_RANGES["hct"], rng)
    plt   = _rng(*NORMAL_RANGES["plt"], rng)

    neut  = rng.uniform(45, 75)
    lymph = rng.uniform(20, 45)
    mono  = rng.uniform(2, 10)
    eos   = rng.uniform(1, 6)
    baso  = rng.uniform(0, 1.5)

    neut, lymph, mono, eos, baso = _normalize_differential(neut, lymph, mono, eos, baso, rng)

    return CBCRecord(
        patient_id=str(uuid.uuid4()),
        wbc=round(wbc, 2), rbc=round(rbc, 2), hgb=round(hgb, 1),
        hct=round(hct, 1), plt=round(plt, 0),
        neut_pct=round(neut, 1), lymph_pct=round(lymph, 1),
        mono_pct=round(mono, 1), eos_pct=round(eos, 1), baso_pct=round(baso, 2),
        label=0, subtype="", age_group="adult",
    )


def generate_ALL(rng: np.random.Generator) -> CBCRecord:
    """
    Acute Lymphoblastic Leukemia:
    - Very high WBC (blast crisis: 20–200 ×10⁹/л)
    - Severe anemia: RBC↓, HGB↓, HCT↓
    - Thrombocytopenia: PLT↓↓
    - Lymphocytes dominate (lymph_pct 60–95%)
    - Neutropenia (neut_pct 5–20%)
    """
    wbc   = rng.uniform(15, 180)
    rbc   = rng.uniform(1.5, 3.2)
    hgb   = rng.uniform(55, 95)
    hct   = rng.uniform(18, 30)
    plt   = rng.uniform(10, 80)

    lymph = rng.uniform(60, 95)
    neut  = rng.uniform(3, 20)
    mono  = rng.uniform(1, 8)
    eos   = rng.uniform(0.5, 3)
    baso  = rng.uniform(0, 1)

    neut, lymph, mono, eos, baso = _normalize_differential(neut, lymph, mono, eos, baso, rng)

    return CBCRecord(
        patient_id=str(uuid.uuid4()),
        wbc=round(wbc, 2), rbc=round(rbc, 2), hgb=round(hgb, 1),
        hct=round(hct, 1), plt=round(plt, 0),
        neut_pct=round(neut, 1), lymph_pct=round(lymph, 1),
        mono_pct=round(mono, 1), eos_pct=round(eos, 1), baso_pct=round(baso, 2),
        label=1, subtype="ALL",
    )


def generate_AML(rng: np.random.Generator) -> CBCRecord:
    """
    Acute Myeloid Leukemia:
    - High WBC (10–150), sometimes leukopenia (1–5)
    - Severe anemia
    - Thrombocytopenia
    - Monocytosis (monocytic AML variant: mono_pct up to 40%)
    - Neutrophil dysfunction: neut can be low or paradoxically high (blasts counted as neut)
    """
    wbc   = rng.choice([rng.uniform(0.5, 5), rng.uniform(10, 150)], p=[0.35, 0.65])
    rbc   = rng.uniform(1.8, 3.5)
    hgb   = rng.uniform(60, 100)
    hct   = rng.uniform(20, 32)
    plt   = rng.uniform(8, 100)

    mono  = rng.uniform(10, 45)   # Monocytosis hallmark of M4/M5 AML
    neut  = rng.uniform(5, 40)
    lymph = rng.uniform(5, 25)
    eos   = rng.uniform(0.5, 5)
    baso  = rng.uniform(0, 2)

    neut, lymph, mono, eos, baso = _normalize_differential(neut, lymph, mono, eos, baso, rng)

    return CBCRecord(
        patient_id=str(uuid.uuid4()),
        wbc=round(wbc, 2), rbc=round(rbc, 2), hgb=round(hgb, 1),
        hct=round(hct, 1), plt=round(plt, 0),
        neut_pct=round(neut, 1), lymph_pct=round(lymph, 1),
        mono_pct=round(mono, 1), eos_pct=round(eos, 1), baso_pct=round(baso, 2),
        label=1, subtype="AML",
    )


def generate_CLL(rng: np.random.Generator) -> CBCRecord:
    """
    Chronic Lymphocytic Leukemia:
    - Moderate-high WBC (10–200, lymphocyte-driven)
    - Relatively preserved RBC/HGB early, anemia in advanced disease
    - Lymphocytosis: lymph_pct 70–95%
    - Low neutrophils
    - PLT can be normal or mildly low
    """
    disease_stage = rng.uniform(0, 1)  # 0=early, 1=advanced
    wbc   = rng.uniform(10 + disease_stage * 30, 50 + disease_stage * 150)
    rbc   = rng.uniform(3.0 - disease_stage * 1.2, 5.0 - disease_stage * 0.5)
    hgb   = rng.uniform(100 - disease_stage * 40, 160 - disease_stage * 50)
    hct   = rng.uniform(30 - disease_stage * 10, 48 - disease_stage * 12)
    plt   = rng.uniform(80 - disease_stage * 50, 350 - disease_stage * 100)

    lymph = rng.uniform(70, 95)
    neut  = rng.uniform(3, 15)
    mono  = rng.uniform(1, 5)
    eos   = rng.uniform(0.5, 3)
    baso  = rng.uniform(0, 1)

    neut, lymph, mono, eos, baso = _normalize_differential(neut, lymph, mono, eos, baso, rng)

    return CBCRecord(
        patient_id=str(uuid.uuid4()),
        wbc=round(wbc, 2), rbc=round(max(rbc, 1.5), 2), hgb=round(max(hgb, 60), 1),
        hct=round(max(hct, 18), 1), plt=round(max(plt, 30), 0),
        neut_pct=round(neut, 1), lymph_pct=round(lymph, 1),
        mono_pct=round(mono, 1), eos_pct=round(eos, 1), baso_pct=round(baso, 2),
        label=1, subtype="CLL",
    )


def generate_CML(rng: np.random.Generator) -> CBCRecord:
    """
    Chronic Myeloid Leukemia:
    - Markedly elevated WBC (25–300 ×10⁹/л)
    - Myeloid predominance: high neut_pct + basophilia (baso_pct up to 10%)
    - Eosinophilia common
    - PLT normal or elevated in chronic phase
    - Mild-moderate anemia
    """
    phase = rng.choice(["chronic", "accelerated", "blast"], p=[0.65, 0.25, 0.10])

    if phase == "chronic":
        wbc   = rng.uniform(25, 100)
        rbc   = rng.uniform(3.0, 4.8)
        hgb   = rng.uniform(100, 145)
        hct   = rng.uniform(30, 44)
        plt   = rng.uniform(250, 800)  # Thrombocytosis common in chronic
    elif phase == "accelerated":
        wbc   = rng.uniform(100, 200)
        rbc   = rng.uniform(2.5, 3.8)
        hgb   = rng.uniform(80, 115)
        hct   = rng.uniform(25, 36)
        plt   = rng.uniform(100, 400)
    else:  # blast
        wbc   = rng.uniform(80, 300)
        rbc   = rng.uniform(1.5, 3.0)
        hgb   = rng.uniform(55, 90)
        hct   = rng.uniform(18, 28)
        plt   = rng.uniform(20, 150)

    neut  = rng.uniform(60, 85)
    baso  = rng.uniform(3, 10)    # Basophilia is CML hallmark
    eos   = rng.uniform(3, 8)     # Eosinophilia also common
    mono  = rng.uniform(2, 6)
    lymph = rng.uniform(5, 15)

    neut, lymph, mono, eos, baso = _normalize_differential(neut, lymph, mono, eos, baso, rng)

    return CBCRecord(
        patient_id=str(uuid.uuid4()),
        wbc=round(wbc, 2), rbc=round(rbc, 2), hgb=round(hgb, 1),
        hct=round(hct, 1), plt=round(plt, 0),
        neut_pct=round(neut, 1), lymph_pct=round(lymph, 1),
        mono_pct=round(mono, 1), eos_pct=round(eos, 1), baso_pct=round(baso, 2),
        label=1, subtype=f"CML_{phase}",
    )


LEUKEMIA_GENERATORS = {
    "ALL": generate_ALL,
    "AML": generate_AML,
    "CLL": generate_CLL,
    "CML": generate_CML,
}

# Realistic distribution of leukemia subtypes in adult population
SUBTYPE_DISTRIBUTION = {
    "ALL": 0.15,   # 15% (mostly pediatric, but included)
    "AML": 0.30,   # 30%
    "CLL": 0.35,   # 35% (most common adult leukemia)
    "CML": 0.20,   # 20%
}


def generate_dataset(
    n_healthy: int,
    n_leukemia: int,
    seed: int = 42,
) -> list[dict]:
    """
    Generate a mixed healthy/leukemia dataset.

    Args:
        n_healthy: Number of healthy CBC records to generate.
        n_leukemia: Number of leukemia CBC records to generate.
        seed: Random seed for reproducibility.

    Returns:
        List of record dicts ready for JSON serialization.
    """
    rng = np.random.default_rng(seed)
    random.seed(seed)

    records = []

    # Healthy records
    for _ in range(n_healthy):
        rec = generate_healthy(rng)
        records.append(asdict(rec))

    # Leukemia records — distribute across subtypes
    subtypes = list(SUBTYPE_DISTRIBUTION.keys())
    probs    = list(SUBTYPE_DISTRIBUTION.values())

    for _ in range(n_leukemia):
        subtype = rng.choice(subtypes, p=probs)
        rec = LEUKEMIA_GENERATORS[subtype](rng)
        records.append(asdict(rec))

    # Shuffle
    rng.shuffle(records)

    return records


def print_statistics(records: list[dict]) -> None:
    """Print dataset statistics for verification."""
    total   = len(records)
    healthy = sum(1 for r in records if r["label"] == 0)
    sick    = sum(1 for r in records if r["label"] == 1)

    subtypes: dict[str, int] = {}
    for r in records:
        st = r.get("subtype", "") or "healthy"
        if st.startswith("CML_"):
            st = "CML"
        subtypes[st] = subtypes.get(st, 0) + 1

    print(f"\n{'='*50}")
    print(f"  DATASET STATISTICS")
    print(f"{'='*50}")
    print(f"  Total records : {total}")
    print(f"  Healthy (0)   : {healthy} ({100*healthy/total:.1f}%)")
    print(f"  Leukemia (1)  : {sick}  ({100*sick/total:.1f}%)")
    print(f"\n  Subtype breakdown:")
    for st, cnt in sorted(subtypes.items()):
        print(f"    {st:<10} {cnt:>5}  ({100*cnt/total:.1f}%)")

    # CBC summary for healthy vs leukemia
    def avg(records, field):
        vals = [r[field] for r in records]
        return sum(vals) / len(vals) if vals else 0

    h_recs = [r for r in records if r["label"] == 0]
    s_recs = [r for r in records if r["label"] == 1]
    print(f"\n  Average CBC values (healthy vs leukemia):")
    fields = ["wbc", "rbc", "hgb", "plt", "lymph_pct", "neut_pct"]
    for f in fields:
        print(f"    {f:<12}  healthy={avg(h_recs, f):.1f}  leukemia={avg(s_recs, f):.1f}")
    print(f"{'='*50}\n")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate synthetic CBC dataset for leukemia classifier training"
    )
    parser.add_argument("--n-healthy",  type=int, default=1500, help="Number of healthy records")
    parser.add_argument("--n-leukemia", type=int, default=500,  help="Number of leukemia records")
    parser.add_argument("--seed",       type=int, default=42,   help="Random seed")
    parser.add_argument(
        "--output", type=str, default="raw/synthetic.json",
        help="Output path (relative to ml/data/)",
    )
    args = parser.parse_args()

    output_path = Path(__file__).parent / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"Generating {args.n_healthy} healthy + {args.n_leukemia} leukemia records...")
    records = generate_dataset(args.n_healthy, args.n_leukemia, seed=args.seed)
    print_statistics(records)

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"Saved {len(records)} records → {output_path}")


if __name__ == "__main__":
    main()
