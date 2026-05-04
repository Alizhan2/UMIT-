"""Data loading and augmentation for leukemia classifier training."""

import json
import random
from pathlib import Path

import numpy as np
import torch
from torch.utils.data import DataLoader, Dataset, WeightedRandomSampler

FEATURE_ORDER = [
    "wbc", "rbc", "hgb", "hct", "plt",
    "neut_pct", "lymph_pct", "mono_pct", "eos_pct", "baso_pct",
]


class CBCDataset(Dataset):
    """
    PyTorch dataset of normalized CBC records.

    Each record: {"features": [...10 floats...], "label": 0|1}
    """

    def __init__(
        self,
        data: list[dict],
        augment: bool = False,
        noise_std: float = 0.02,
    ) -> None:
        self.data = data
        self.augment = augment
        self.noise_std = noise_std

    def __len__(self) -> int:
        return len(self.data)

    def __getitem__(self, idx: int) -> tuple[torch.Tensor, torch.Tensor]:
        item = self.data[idx]
        features = np.array(item["features"], dtype=np.float32)
        label = int(item["label"])

        if self.augment:
            features = self._add_noise(features)

        return torch.from_numpy(features), torch.tensor(label, dtype=torch.long)

    def _add_noise(self, features: np.ndarray) -> np.ndarray:
        noise = np.random.normal(0, self.noise_std, features.shape).astype(np.float32)
        return np.clip(features + noise, 0.0, 1.0)


def load_dataset(data_dir: str | Path) -> tuple[CBCDataset, CBCDataset, CBCDataset]:
    """
    Load train/val/test splits from data_dir.

    Expects: data_dir/train.json, val.json, test.json
    Each file: list of {"features": [...], "label": 0|1}

    Args:
        data_dir: Path to directory with split JSON files.

    Returns:
        (train_dataset, val_dataset, test_dataset)
    """
    data_dir = Path(data_dir)
    splits = {}
    for split in ("train", "val", "test"):
        path = data_dir / f"{split}.json"
        with open(path) as f:
            splits[split] = json.load(f)

    return (
        CBCDataset(splits["train"], augment=True),
        CBCDataset(splits["val"], augment=False),
        CBCDataset(splits["test"], augment=False),
    )


def make_balanced_sampler(dataset: CBCDataset) -> WeightedRandomSampler:
    """Create a sampler that oversamples the minority class."""
    labels = [int(d["label"]) for d in dataset.data]
    class_counts = np.bincount(labels)
    class_weights = 1.0 / class_counts
    sample_weights = [class_weights[l] for l in labels]
    return WeightedRandomSampler(
        weights=sample_weights,
        num_samples=len(sample_weights),
        replacement=True,
    )


def make_dataloaders(
    data_dir: str | Path,
    batch_size: int = 64,
    num_workers: int = 0,
) -> tuple[DataLoader, DataLoader, DataLoader]:
    """
    Build train/val/test DataLoaders with balanced sampling on train.

    Args:
        data_dir: Directory with split JSON files.
        batch_size: Mini-batch size.
        num_workers: DataLoader workers.

    Returns:
        (train_loader, val_loader, test_loader)
    """
    train_ds, val_ds, test_ds = load_dataset(data_dir)
    sampler = make_balanced_sampler(train_ds)

    train_loader = DataLoader(
        train_ds, batch_size=batch_size, sampler=sampler, num_workers=num_workers
    )
    val_loader = DataLoader(val_ds, batch_size=batch_size, shuffle=False, num_workers=num_workers)
    test_loader = DataLoader(test_ds, batch_size=batch_size, shuffle=False, num_workers=num_workers)

    return train_loader, val_loader, test_loader
