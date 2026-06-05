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
        # Split on sentence-ending patterns: ". ", "! ", "? ", or ".\n"
        # We use a regex that keeps the delimiter attached to the preceding sentence.
        sentence_pattern = re.compile(r'(?<=[.!?])(?:\s|\n)')
        raw_sentences = sentence_pattern.split(text)

        # Strip whitespace and filter out empty sentences
        sentences = [s.strip() for s in raw_sentences if s.strip()]

        if not sentences:
            return [text.strip()] if text.strip() else []

        # Group sentences into chunks of max_sentences_per_chunk
        chunks: list[str] = []
        for i in range(0, len(sentences), self.max_sentences_per_chunk):
            group = sentences[i : i + self.max_sentences_per_chunk]
            chunk_text = " ".join(group).strip()
            if chunk_text:
                chunks.append(chunk_text)

        return chunks


class RecursiveChunker:
    """
    Recursively split text using separators in priority order.

    Default separator priority:
        ["\\n\\n", "\\n", ". ", " ", ""]
    """

    DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

    def __init__(self, separators: list[str] | None = None, chunk_size: int = 500) -> None:
        self.separators = self.DEFAULT_SEPARATORS if separators is None else list(separators)
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]
        return self._split(text, self.separators)

    def _split(self, current_text: str, remaining_separators: list[str]) -> list[str]:
        # Base case: text fits within chunk_size
        if len(current_text) <= self.chunk_size:
            return [current_text] if current_text else []

        # Base case: no separators left — force character-level split
        if not remaining_separators:
            # Split into chunk_size pieces
            chunks: list[str] = []
            for i in range(0, len(current_text), self.chunk_size):
                piece = current_text[i : i + self.chunk_size]
                if piece:
                    chunks.append(piece)
            return chunks

        separator = remaining_separators[0]
        next_separators = remaining_separators[1:]

        # Empty separator means split character by character — fall back to char split
        if separator == "":
            chunks = []
            for i in range(0, len(current_text), self.chunk_size):
                piece = current_text[i : i + self.chunk_size]
                if piece:
                    chunks.append(piece)
            return chunks

        parts = current_text.split(separator)

        # If separator doesn't split the text, try next separator
        if len(parts) == 1:
            return self._split(current_text, next_separators)

        # Merge small parts back together, then recursively split large ones
        chunks = []
        current_chunk = ""

        for i, part in enumerate(parts):
            # Build the candidate chunk: add separator back between parts
            if current_chunk:
                candidate = current_chunk + separator + part
            else:
                candidate = part

            if len(candidate) <= self.chunk_size:
                current_chunk = candidate
            else:
                # Flush current_chunk if it has content
                if current_chunk:
                    chunks.append(current_chunk)
                # If this part alone is too big, recurse with next separators
                if len(part) > self.chunk_size:
                    sub_chunks = self._split(part, next_separators)
                    chunks.extend(sub_chunks)
                    current_chunk = ""
                else:
                    current_chunk = part

        # Don't forget the last accumulated chunk
        if current_chunk:
            chunks.append(current_chunk)

        return chunks


class LegalStructuralChunker:
    """
    Kỹ thuật chunking chuyên biệt cho văn bản pháp luật / hành chính Việt Nam.
    Tách tài liệu theo các phân đoạn cấu trúc điều khoản (Điều, Chương, Mục hoặc Markdown header).
    """

    def __init__(self, patterns: list[str] | None = None) -> None:
        # Nhận diện các ranh giới: "Điều 1.", "Chương I:", "### Điều 1", hoặc các heading Markdown
        default_patterns = [
            r'^\s*#{1,4}\s+.*$',                          # Markdown Headers
            r'^\s*Điều\s+\d+[:.]?\s+.*$',                 # Điều 1. hoặc Điều 2:
            r'^\s*Chương\s+[IVXLCDM]+[:.]?\s+.*$',         # Chương I: hoặc Chương II.
            r'^\s*Mục\s+\d+[:.]?\s+.*$'                   # Mục 1: hoặc Mục 2.
        ]
        self.patterns = default_patterns if patterns is None else patterns
        self.regex = re.compile('|'.join(self.patterns), re.MULTILINE | re.IGNORECASE)

    def chunk(self, text: str) -> list[str]:
        if not text:
            return []

        lines = text.split('\n')
        chunks: list[str] = []
        current_chunk_lines: list[str] = []

        for line in lines:
            # Nếu phát hiện dòng mới khớp với cấu trúc pháp lý (Chương, Mục, Điều)
            if self.regex.match(line):
                # Lưu chunk hiện tại lại trước khi sang cấu trúc mới
                if current_chunk_lines:
                    chunk_text = '\n'.join(current_chunk_lines).strip()
                    if chunk_text:
                        chunks.append(chunk_text)
                    current_chunk_lines = []

                current_chunk_lines.append(line)
            else:
                current_chunk_lines.append(line)

        # Lưu chunk cuối cùng
        if current_chunk_lines:
            chunk_text = '\n'.join(current_chunk_lines).strip()
            if chunk_text:
                chunks.append(chunk_text)

        # Dự phòng: nếu tài liệu không có ranh giới cấu trúc nào, dùng Sentence Chunker
        if not chunks:
            fallback = SentenceChunker(max_sentences_per_chunk=3)
            return fallback.chunk(text)

        return chunks


def _dot(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def compute_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Compute cosine similarity between two vectors.

    cosine_similarity = dot(a, b) / (||a|| * ||b||)

    Returns 0.0 if either vector has zero magnitude.
    """

    dot_product = _dot(vec_a, vec_b)
    magnitude_a = math.sqrt(sum(x * x for x in vec_a))
    magnitude_b = math.sqrt(sum(x * x for x in vec_b))

    if magnitude_a == 0.0 or magnitude_b == 0.0:
        return 0.0

    return dot_product / (magnitude_a * magnitude_b)


class ChunkingStrategyComparator:
    """Run all built-in chunking strategies and compare their results."""

    def compare(self, text: str, chunk_size: int = 200) -> dict:

        # Fixed size chunker
        fixed_chunker = FixedSizeChunker(chunk_size=chunk_size, overlap=50)
        fixed_chunks = fixed_chunker.chunk(text)

        # Sentence chunker — estimate max_sentences to keep chunks near chunk_size
        sentence_chunker = SentenceChunker(max_sentences_per_chunk=3)
        sentence_chunks = sentence_chunker.chunk(text)

        # Recursive chunker
        recursive_chunker = RecursiveChunker(chunk_size=chunk_size)
        recursive_chunks = recursive_chunker.chunk(text)

        def _stats(chunks: list[str]) -> dict:
            count = len(chunks)
            avg_length = sum(len(c) for c in chunks) / count if count > 0 else 0
            return {
                "count": count,
                "avg_length": round(avg_length, 2),
                "chunks": chunks,
            }

        return {
            "fixed_size": _stats(fixed_chunks),
            "by_sentences": _stats(sentence_chunks),
            "recursive": _stats(recursive_chunks),
        }

