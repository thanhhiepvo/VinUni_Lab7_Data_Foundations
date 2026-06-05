from __future__ import annotations

import math
import re


class FixedSizeChunker:
    """
    Split text into fixed-size chunks with optional overlap.

    Rules:
        - Each chunk is at most chunk_size characters long.
        - Consecutive chunks share overlap characters.
        - The last chunk contains whatever remains.
        - If text is shorter than chunk_size, return [text].
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50) -> None:
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        step = self.chunk_size - self.overlap
        chunks: list[str] = []
        for start in range(0, len(text), step):
            chunk = text[start : start + self.chunk_size]
            chunks.append(chunk)
            if start + self.chunk_size >= len(text):
                break
        return chunks


class SentenceChunker:
    """
    Split text into chunks of at most max_sentences_per_chunk sentences.

    Sentence detection: split on ". ", "! ", "? " or ".\n".
    Strip extra whitespace from each chunk.
    """

    def __init__(self, max_sentences_per_chunk: int = 3) -> None:
        self.max_sentences_per_chunk = max(1, max_sentences_per_chunk)

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        
        # split on ". ", "! ", "? " or ".\n"
        # keep punctuation in the split sentence by using lookbehind
        parts = re.split(r'(?<=[.!?])\s+|(?<=\.)\n+', text)
        sentences = [p.strip() for p in parts if p.strip()]
        
        chunks = []
        for i in range(0, len(sentences), self.max_sentences_per_chunk):
            chunks.append(" ".join(sentences[i : i + self.max_sentences_per_chunk]))
        return chunks


class RecursiveChunker:
    """
    Recursively split text using separators in priority order.

    Default separator priority:
        ["\n\n", "\n", ". ", " ", ""]
    """

    DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

    def __init__(self, separators: list[str] | None = None, chunk_size: int = 500) -> None:
        self.separators = self.DEFAULT_SEPARATORS if separators is None else list(separators)
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        return self._split(text, self.separators)

    def _split(self, current_text: str, remaining_separators: list[str]) -> list[str]:
        if len(current_text) <= self.chunk_size:
            return [current_text]
            
        if not remaining_separators:
            step = self.chunk_size
            return [current_text[i:i+step] for i in range(0, len(current_text), step)]
            
        sep = remaining_separators[0]
        new_separators = remaining_separators[1:]
        
        if sep == "":
            splits = list(current_text)
        else:
            splits = current_text.split(sep)
            
        good_splits = []
        for s in splits:
            if len(s) > self.chunk_size and new_separators:
                good_splits.extend(self._split(s, new_separators))
            else:
                good_splits.append(s)
                
        merged = []
        current_chunk = []
        current_length = 0
        
        for s in good_splits:
            actual_len = len(s) if not current_chunk else len(s) + len(sep)
            
            if current_length + actual_len > self.chunk_size and current_chunk:
                merged.append(sep.join(current_chunk) if sep != "" else "".join(current_chunk))
                current_chunk = [s]
                current_length = len(s)
            else:
                current_chunk.append(s)
                current_length += actual_len
                
        if current_chunk:
            merged.append(sep.join(current_chunk) if sep != "" else "".join(current_chunk))
            
        return merged


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def compute_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Compute cosine similarity between two vectors.

    cosine_similarity = dot(a, b) / (||a|| * ||b||)

    Returns 0.0 if either vector has zero magnitude.
    """
    if not vec_a or not vec_b:
        return 0.0
    dot_prod = _dot(vec_a, vec_b)
    mag_a = math.sqrt(sum(x * x for x in vec_a))
    mag_b = math.sqrt(sum(x * x for x in vec_b))
    if mag_a == 0 or mag_b == 0:
        return 0.0
    return dot_prod / (mag_a * mag_b)


class ChunkingStrategyComparator:
    """Run all built-in chunking strategies and compare their results."""

    def compare(self, text: str, chunk_size: int = 200) -> dict:
        fc = FixedSizeChunker(chunk_size, 0).chunk(text)
        sc = SentenceChunker(max_sentences_per_chunk=3).chunk(text)
        rc = RecursiveChunker(chunk_size=chunk_size).chunk(text)
        
        return {
            "fixed_size": {
                "count": len(fc),
                "chunks": fc,
                "avg_length": sum(len(c) for c in fc) / len(fc) if fc else 0
            },
            "by_sentences": {
                "count": len(sc),
                "chunks": sc,
                "avg_length": sum(len(c) for c in sc) / len(sc) if sc else 0
            },
            "recursive": {
                "count": len(rc),
                "chunks": rc,
                "avg_length": sum(len(c) for c in rc) / len(rc) if rc else 0
            },
        }
