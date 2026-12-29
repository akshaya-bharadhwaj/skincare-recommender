"""Text -> vectors, on your own CPU. Texts with similar meaning get similar vectors."""
from functools import lru_cache

import numpy as np

MODEL = "BAAI/bge-small-en-v1.5"  # MIT licence, 384 numbers per text
# This model was trained with this sentence in front of short search questions.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model(threads=None):
    from fastembed import TextEmbedding
    return TextEmbedding(MODEL, threads=threads, enable_cpu_mem_arena=False)


def _unit(vectors):
    vectors = np.asarray(vectors, dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def embed_passages(texts, batch_size=8, threads=None):
    return _unit(list(_model(threads).embed(texts, batch_size=batch_size)))


@lru_cache(maxsize=256)  # one question is looked up several times
def embed_query(text):
    return _unit(list(_model(1).embed([QUERY_PREFIX + text])))[0]
