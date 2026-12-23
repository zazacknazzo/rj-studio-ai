"""Local, pinned multilingual MiniLM adapter. No client data leaves the process."""

from functools import lru_cache
from hashlib import file_digest
from pathlib import Path

REVISION = "2c4055b12046f11709e9df2c122e59ffbdc2f900"
# Public LFS object digests at REVISION, checked on download and before encoding.
VOCABULARY_SHA256 = "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441"
FILES = {
    "tokenizer.json": VOCABULARY_SHA256,
    "onnx/model_quantized.onnx": "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc",
}
DIRECTORY = Path(__file__).resolve().parents[3] / ".local" / "embeddings"


def valid(path, checksum):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest() == checksum


@lru_cache(maxsize=1)
def _model():
    for name, checksum in FILES.items():
        if not valid(DIRECTORY / Path(name).name, checksum):
            raise ValueError("Modelo local divergente")
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(DIRECTORY / "tokenizer.json"))
    tokenizer.enable_truncation(max_length=128)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(
        str(DIRECTORY / "model_quantized.onnx"), options, providers=["CPUExecutionProvider"]
    )
    return np, tokenizer, session


def encode(text):
    """Mean pool without padding. Never cache queries, vectors or customer content."""
    try:
        np, tokenizer, session = _model()
        ids = np.asarray([tokenizer.encode(text[:1500]).ids], dtype=np.int64)
        tensors = dict(
            input_ids=ids,
            attention_mask=np.ones_like(ids),
            token_type_ids=np.zeros_like(ids),
        )
        pooled = session.run(["last_hidden_state"], tensors)[0][0].mean(axis=0)
        if pooled.shape == (384,) and np.isfinite(pooled).all() and np.linalg.norm(pooled):
            return "[" + ",".join(map(str, pooled.tolist())) + "]"
    except Exception:
        # A broken optional binary, model or input must never interrupt a conversation.
        return None
    return None


def available():
    try:
        _model()
    except Exception:
        return False
    return True
