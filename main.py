from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from src.agent import KnowledgeBaseAgent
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
from src.chunking import RecursiveChunker

SAMPLE_FILES = [
    "data/python_intro.txt",
    "data/vector_store_notes.md",
    "data/rag_system_design.md",
    "data/customer_support_playbook.txt",
    "data/chunking_experiment_report.md",
    "data/vi_retrieval_notes.md",
]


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


def demo_llm(prompt: str) -> str:
    """A simple mock LLM for manual RAG testing."""
    preview = prompt[:400].replace("\n", " ")
    return f"[DEMO LLM] Generated answer from prompt preview: {preview}..."


def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    query = question or "Summarize the key information from the loaded files."

    print("=== Manual File Test ===")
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

    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "mock").strip().lower()
    if provider == "local":
        try:
            embedder = LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            embedder = _mock_embed
    elif provider == "openai":
        try:
            embedder = OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            embedder = _mock_embed
    else:
        embedder = _mock_embed

    print(f"\nEmbedding backend: {getattr(embedder, '_backend_name', embedder.__class__.__name__)}")

    # --- ÁP DỤNG THUẬT TOÁN CHUNKING ---
    chunker = RecursiveChunker(chunk_size=300)
    chunked_docs = []
    for doc in docs:
        chunks = chunker.chunk(doc.content)
        for i, chunk_text in enumerate(chunks):
            chunked_docs.append(Document(
                id=f"{doc.id}_chunk{i}",
                content=chunk_text,
                metadata=doc.metadata
            ))

    print(f"\nApplied RecursiveChunker: generated {len(chunked_docs)} chunks from {len(docs)} documents.")

    store = EmbeddingStore(collection_name="manual_test_store", embedding_fn=embedder)
    store.add_documents(chunked_docs)

    print(f"Stored {store.get_collection_size()} chunks in EmbeddingStore")

    # --- 5 CÂU HỎI THỬ NGHIỆM RETRIEVAL (EMBEDDING SEARCH) ---
    test_queries = [
        "What are the best practices for vector stores and chunking?",
        "How does cosine similarity compute the distance between embeddings?",
        "What are common challenges with Vietnamese retrieval in RAG?",
        "Why is it necessary to chunk documents before embedding?",
        "How does Retrieval-Augmented Generation (RAG) overcome LLM limitations?"
    ]
    
    if question:
        test_queries.insert(0, question)

    print("\n=== 5 Questions Retrieval Test (Embedding Search) ===")
    for idx, q in enumerate(test_queries[:5], 1): # Chỉ lấy 5 câu để thử nghiệm
        print(f"\n[Query {idx}]: {q}")
        search_results = store.search(q, top_k=3)
        for index, result in enumerate(search_results, start=1):
            print(f"  {index}. score={result['score']:.3f} source={result['metadata'].get('source')}")
            preview = result['content'][:120].replace(chr(10), ' ')
            try:
                print(f"     preview: {preview}...")
            except UnicodeEncodeError:
                print(f"     preview: {preview.encode(sys.stdout.encoding, errors='replace').decode(sys.stdout.encoding)}...")

    print("\n=== KnowledgeBaseAgent Test (with Query 1) ===")
    agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)
    test_q = test_queries[0]
    print(f"Question: {test_q}")
    print("Agent answer:")
    print(agent.answer(test_q, top_k=3))
    return 0


def main() -> int:
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_manual_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
