"""Build data/semantic.npz from the MIT-licensed model minishlab/potion-base-8M."""

import sys
from pathlib import Path

import numpy as np
from model2vec import StaticModel

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from feast.semantic import encode  # noqa: E402
from feast.store import Store  # noqa: E402

model = StaticModel.from_pretrained("minishlab/potion-base-8M")
table = model.embedding.astype(np.float32)
norms = np.abs(table).max(axis=1, keepdims=True) + 1e-9
quantised = np.round(table / norms * 127).astype(np.int8)
weights = norms[:, 0] * (model.weights if model.weights is not None else 1)

recipes = list(Store().recipes.values())
vectors = np.stack([encode(model.tokenizer, quantised, weights.astype(np.float32),
                           f"{r.title}. {r.cuisine} {r.category}. {r.summary} "
                           + ", ".join(i["name"] for i in r.ingredients)) for r in recipes])
np.savez_compressed(ROOT / "data" / "semantic.npz", ids=np.array([r.id for r in recipes]),
                    vectors=np.round(vectors * 127).astype(np.int8), table=quantised,
                    weights=weights.astype(np.float32))
model.tokenizer.save(str(ROOT / "data" / "tokenizer.json"))
print("vectors", vectors.shape)
