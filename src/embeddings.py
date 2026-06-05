from __future__ import annotations

import hashlib
import math
import re
import unicodedata

LOCAL_EMBEDDING_MODEL = "all-MiniLM-L6-v2"
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
EMBEDDING_PROVIDER_ENV = "EMBEDDING_PROVIDER"

_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_HASH_SALTS = ("0", "1", "2")
_STOP_WORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "be",
    "by",
    "can",
    "do",
    "does",
    "for",
    "from",
    "how",
    "in",
    "into",
    "is",
    "it",
    "of",
    "on",
    "or",
    "should",
    "that",
    "the",
    "this",
    "to",
    "team",
    "teams",
    "use",
    "used",
    "user",
    "users",
    "using",
    "what",
    "when",
    "which",
    "why",
    "with",
    "ve",
    "va",
    "la",
    "cua",
    "cho",
    "trong",
    "khi",
    "mot",
    "cac",
    "co",
    "khong",
    "neu",
    "thi",
    "de",
    "vao",
    "duoc",
    "voi",
    "nhu",
    "tai",
    "sao",
    "nao",
    "gi",
    "nen",
}


def _normalize_for_tokens(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text.lower())
    without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
    return without_marks.replace("đ", "d")


def _tokenize(text: str) -> list[str]:
    return [
        token
        for token in _TOKEN_RE.findall(_normalize_for_tokens(text))
        if len(token) > 1 and token not in _STOP_WORDS
    ]


class MockEmbedder:
    """Deterministic lexical embedding backend for tests and classroom runs."""

    def __init__(self, dim: int = 64) -> None:
        self.dim = dim
        self._backend_name = "mock embeddings fallback"
        self._uses_lexical_tokens = True

    def __call__(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        features = _tokenize(text)

        if not features:
            features = [hashlib.md5(text.encode()).hexdigest()]

        for feature in features:
            for salt in _HASH_SALTS:
                digest = hashlib.md5(f"{salt}:{feature}".encode()).hexdigest()
                sign = -1.0 if int(digest[8:10], 16) % 2 else 1.0
                vector[int(digest[:8], 16) % self.dim] += sign

        for left, right in zip(features, features[1:]):
            for salt in _HASH_SALTS:
                digest = hashlib.md5(f"{salt}:{left}_{right}".encode()).hexdigest()
                sign = -1.0 if int(digest[8:10], 16) % 2 else 1.0
                vector[int(digest[:8], 16) % self.dim] += 0.5 * sign

        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class LocalEmbedder:
    """Sentence Transformers-backed local embedder."""

    def __init__(self, model_name: str = LOCAL_EMBEDDING_MODEL) -> None:
        from sentence_transformers import SentenceTransformer

        self.model_name = model_name
        self._backend_name = model_name
        self.model = SentenceTransformer(model_name)

    def __call__(self, text: str) -> list[float]:
        embedding = self.model.encode(text, normalize_embeddings=True)
        if hasattr(embedding, "tolist"):
            return embedding.tolist()
        return [float(value) for value in embedding]


class OpenAIEmbedder:
    """OpenAI embeddings API-backed embedder."""

    def __init__(self, model_name: str = OPENAI_EMBEDDING_MODEL) -> None:
        from openai import OpenAI

        self.model_name = model_name
        self._backend_name = model_name
        self.client = OpenAI()

    def __call__(self, text: str) -> list[float]:
        response = self.client.embeddings.create(model=self.model_name, input=text)
        return [float(value) for value in response.data[0].embedding]


_mock_embed = MockEmbedder()
