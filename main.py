from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.chunking import SectionAwareChunker
from src.embeddings import (
    EMBEDDING_PROVIDER_ENV,
    LOCAL_EMBEDDING_MODEL,
    OPENAI_EMBEDDING_MODEL,
    LocalEmbedder,
    OpenAIEmbedder,
    _mock_embed,
)
from src.models import Document
from src.store import EmbeddingStore

SAMPLE_FILES = [
    "data/nutrition_notes.txt",
]

BENCHMARK_QUESTIONS = [
    "Cháo tôm có thể nấu với những loại rau nào để tăng hương vị và dinh dưỡng?",
    "Vì sao không nên nấu cháo tôm với rau chứa nhiều vitamin C hoặc rau bina?",
    "Bé từ 7 đến 12 tháng nên ăn bao nhiêu tôm tươi và mấy bữa mỗi tuần?",
    "Trong 100g nấm đùi gà có bao nhiêu calo và calo thay đổi thế nào theo cách chế biến?",
    "Nấm đùi gà có những lợi ích sức khỏe nào liên quan đến cholesterol, tim mạch và miễn dịch?",
]

DEFAULT_CHUNK_SIZE = 650
DEFAULT_TOP_K = 3


def load_documents_from_files(file_paths: list[str]) -> list[Document]:
    """Load documents from file paths for the manual demo."""
    allowed_extensions = {".md", ".txt"}
    documents: list[Document] = []

    for raw_path in file_paths:
        path = Path(raw_path)

        if path.suffix.lower() not in allowed_extensions:
            print(f"Skipping unsupported file type: {path} (allowed: .md, .txt)")
            continue

        if not path.exists() or not path.is_file():
            print(f"Skipping missing file: {path}")
            continue

        content = path.read_text(encoding="utf-8")
        documents.append(
            Document(
                id=path.stem,
                content=content,
                metadata={"source": str(path), "extension": path.suffix.lower()},
            )
        )

    return documents


def build_embedder():
    """Build the configured embedding backend, falling back to mock embeddings."""
    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "mock").strip().lower()
    if provider == "local":
        try:
            return LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    if provider == "openai":
        try:
            return OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    return _mock_embed


def run_retrieval_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    questions = [question] if question else BENCHMARK_QUESTIONS

    print("=== Retrieval-Only File Test ===")
    print("Accepted file types: .md, .txt")
    print("Input file list:")
    for file_path in files:
        print(f"  - {file_path}")

    docs = load_documents_from_files(files)
    if not docs:
        print("\nNo valid input files were loaded.")
        print("Create files matching the sample paths above, then rerun:")
        print("  python3 main.py")
        return 1

    print(f"\nLoaded {len(docs)} documents")
    for doc in docs:
        print(f"  - {doc.id}: {doc.metadata['source']}")

    embedder = build_embedder()
    print(f"\nEmbedding backend: {getattr(embedder, '_backend_name', embedder.__class__.__name__)}")

    chunker = SectionAwareChunker(chunk_size=DEFAULT_CHUNK_SIZE)
    store = EmbeddingStore(collection_name="retrieval_test_store", embedding_fn=embedder)
    chunk_docs = store.add_chunked_documents(docs, chunker=chunker)

    print(f"\nChunking strategy: {chunker.__class__.__name__} (chunk_size={DEFAULT_CHUNK_SIZE})")
    print(f"Stored {store.get_collection_size()} chunks from {len(chunk_docs)} generated chunk documents")
    print("\n=== Retrieval Search Benchmark ===")

    for benchmark in store.search_questions(questions, top_k=DEFAULT_TOP_K):
        print(f"\nQuestion: {benchmark['question']}")
        for index, result in enumerate(benchmark["results"], start=1):
            metadata = result["metadata"]
            source = metadata.get("source", metadata.get("doc_id", "unknown"))
            chunk_index = metadata.get("chunk_index", "?")
            preview = result["content"][:160].replace("\n", " ")
            print(f"{index}. score={result['score']:.3f} source={source} chunk={chunk_index}")
            print(f"   {preview}...")

    return 0


def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    return run_retrieval_demo(question=question, sample_files=sample_files)


def main() -> int:
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_retrieval_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
