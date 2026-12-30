"""Tiny static-embedding search: numpy only, no GPU, no embedding API."""

from pathlib import Path

import numpy as np
from tokenizers import Tokenizer


class SemanticIndex:
    def __init__(self, data: Path):
        saved = np.load(data / "semantic.npz")
        self.ids = [str(i) for i in saved["ids"]]
        self.vectors = saved["vectors"].astype(np.float32) / 127
        self.table, self.weights = saved["table"], saved["weights"]
        self.tokenizer = Tokenizer.from_file(str(data / "tokenizer.json"))

    def encode(self, text: str) -> np.ndarray:
        return encode(self.tokenizer, self.table, self.weights, text)

    def search(self, query: str, k: int) -> list[str]:
        scores = self.vectors @ self.encode(query)
        return [self.ids[i] for i in np.argsort(-scores)[:k]]


def encode(tokenizer: Tokenizer, table: np.ndarray, weights: np.ndarray, text: str) -> np.ndarray:
    ids = tokenizer.encode(text, add_special_tokens=False).ids
    if not ids:
        return np.zeros(table.shape[1], dtype=np.float32)
    rows = table[ids].astype(np.float32) / 127 * weights[ids][:, None]
    vector = rows.mean(axis=0)
    return vector / (np.linalg.norm(vector) + 1e-9)
