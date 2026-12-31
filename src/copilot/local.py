"""Vectors on this computer, for the original version with Ollama. Databricks needs none of it."""

import hashlib
from pathlib import Path

import numpy as np


def vectors(passages, model, folder: Path) -> np.ndarray:
    """Embeds the corpus once. The file name depends on the text, so it can't get stale."""
    text = "\0".join(f"{p.id}\0{p.title}\0{p.text}" for p in passages) + model.embedder
    file = folder / f"vectors-{hashlib.sha256(text.encode()).hexdigest()[:16]}.npy"
    if file.exists():
        return np.load(file)
    v = model.embed([f"{p.title}\n{p.text}" for p in passages], "document")
    folder.mkdir(parents=True, exist_ok=True)
    np.save(file, v)
    return v
