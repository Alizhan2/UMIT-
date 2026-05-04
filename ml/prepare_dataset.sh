
#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
# Umit AI — Dataset Preparation & Training Quick-Start
# ─────────────────────────────────────────────────────────────
#
# Usage:
#   chmod +x ml/prepare_dataset.sh
#   ./ml/prepare_dataset.sh
#
# Options (env vars):
#   N_HEALTHY=1500   Number of healthy records (default: 1500)
#   N_LEUKEMIA=500   Number of leukemia records (default: 500)
#   SEED=42          Random seed (default: 42)
#   SKIP_TRAIN=1     Only generate data, skip training
#
# Examples:
#   N_HEALTHY=3000 N_LEUKEMIA=1000 ./ml/prepare_dataset.sh
#   SKIP_TRAIN=1 ./ml/prepare_dataset.sh

set -euo pipefail

N_HEALTHY=${N_HEALTHY:-1500}
N_LEUKEMIA=${N_LEUKEMIA:-500}
SEED=${SEED:-42}
SKIP_TRAIN=${SKIP_TRAIN:-0}

ML_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║     Umit AI — Dataset Preparation Pipeline      ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo "  Healthy records  : $N_HEALTHY"
echo "  Leukemia records : $N_LEUKEMIA"
echo "  Seed             : $SEED"
echo "  ML directory     : $ML_DIR"
echo ""

# ── Step 1: Check Python and dependencies ────────────────────
echo "▶ Step 1/4 — Checking Python environment..."

if ! command -v python3 &>/dev/null && ! command -v python &>/dev/null; then
    echo "  ERROR: Python not found. Install Python 3.11+."
    exit 1
fi

PYTHON=$(command -v python3 || command -v python)
PYTHON_VER=$($PYTHON --version 2>&1)
echo "  Using: $PYTHON_VER"

# Check if torch is available
if ! $PYTHON -c "import torch" 2>/dev/null; then
    echo "  WARNING: PyTorch not installed. Installing from requirements.txt..."
    pip install -r "$ML_DIR/requirements.txt" --quiet
fi

# ── Step 2: Generate synthetic data ──────────────────────────
echo ""
echo "▶ Step 2/4 — Generating synthetic CBC dataset..."

cd "$ML_DIR/data"
$PYTHON generate_synthetic.py \
    --n-healthy "$N_HEALTHY" \
    --n-leukemia "$N_LEUKEMIA" \
    --seed "$SEED" \
    --output "raw/synthetic.json"

echo "  ✓ Synthetic data saved to ml/data/raw/synthetic.json"

# ── Step 3: Preprocess & split ───────────────────────────────
echo ""
echo "▶ Step 3/4 — Preprocessing and splitting dataset..."

$PYTHON preprocess.py \
    --input "raw/synthetic.json" \
    --output-dir "processed" \
    --train 0.70 \
    --val 0.15 \
    --seed "$SEED"

echo "  ✓ Splits saved to ml/data/processed/{train,val,test}.json"
echo "  ✓ Normalization stats: ml/data/processed/stats.json"

# ── Step 4: Train model ───────────────────────────────────────
if [ "$SKIP_TRAIN" = "1" ]; then
    echo ""
    echo "▶ Step 4/4 — Skipping training (SKIP_TRAIN=1)"
else
    echo ""
    echo "▶ Step 4/4 — Training leukemia classifier..."

    cd "$ML_DIR/training"
    $PYTHON train.py \
        --config "config.yaml" \
        --data-dir "../data/processed"

    echo "  ✓ Model saved to ml/models/"
fi

# ── Done ──────────────────────────────────────────────────────
echo ""
echo "╔══════════════════════════════════════════════════╗"
echo "║                  COMPLETE                       ║"
echo "╚══════════════════════════════════════════════════╝"
echo ""
echo "  Files created:"
echo "    ml/data/raw/synthetic.json     ← raw CBC records"
echo "    ml/data/processed/train.json   ← training split (70%)"
echo "    ml/data/processed/val.json     ← validation split (15%)"
echo "    ml/data/processed/test.json    ← test split (15%)"
echo "    ml/data/processed/stats.json   ← normalization params"
if [ "$SKIP_TRAIN" != "1" ]; then
echo "    ml/models/model_best.pt        ← best checkpoint"
echo "    ml/models/model_final.pt       ← final epoch model"
echo "    ml/models/training_history.json"
fi
echo ""
echo "  Next steps:"
echo "    cd ml/evaluation"
echo "    python metrics.py --model proprietary \\"
echo "        --test-set ../data/processed/test.json"
echo ""
