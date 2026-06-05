from __future__ import annotations

import os
import sys
import textwrap
from pathlib import Path
from typing import Callable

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

PROJECT_ROOT = Path(__file__).resolve().parent
OPENAI_API_KEY_ENV = "OPENAI_API_KEY"
OPENAI_CHAT_MODEL_ENV = "OPENAI_CHAT_MODEL"
DEFAULT_CHAT_MODEL = "gpt-4o-mini"
DEFAULT_PROVIDER = "openai"
DEFAULT_QUERY = "What wireless protocols do smart home devices commonly use?"
PREVIEW_WIDTH = 100

DEFAULT_FILES = [
    "data/smart_home_technology_guide.md",
]

SAMPLE_FILES = [
    "data/python_intro.txt",
    "data/vector_store_notes.md",
    "data/rag_system_design.md",
    "data/customer_support_playbook.txt",
    "data/chunking_experiment_report.md",
    "data/vi_retrieval_notes.md",
]


def load_environment() -> None:
    load_dotenv(dotenv_path=PROJECT_ROOT / ".env", override=False)


def get_openai_api_key() -> str | None:
    return os.getenv(OPENAI_API_KEY_ENV, "").strip() or None


def resolve_embedder(provider: str):
    """Return an embedding callable for the configured provider."""
    provider = provider.strip().lower()

    if provider == "openai":
        if not get_openai_api_key():
            print(f"Error: {OPENAI_API_KEY_ENV} is not set in .env")
            return None
        try:
            return OpenAIEmbedder(
                model_name=os.getenv(OPENAI_EMBEDDING_MODEL, OPENAI_EMBEDDING_MODEL)
            )
        except ImportError:
            print("Error: install OpenAI support with: pip install openai")
            print("Tip: activate the project venv first: source .venv/bin/activate")
            return None
        except Exception as exc:
            print(f"Error: failed to initialize OpenAI embedder: {exc}")
            return None

    if provider == "local":
        try:
            return LocalEmbedder(
                model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL)
            )
        except Exception as exc:
            print(f"Warning: local embedder unavailable ({exc}), using mock.")
            return _mock_embed

    if provider == "mock":
        return _mock_embed

    print(f"Warning: unknown {EMBEDDING_PROVIDER_ENV}={provider!r}, using mock.")
    return _mock_embed


def resolve_embedder_with_fallback(preferred: str):
    """Try preferred provider, then local, then mock."""
    for provider in (preferred, "local", "mock"):
        if provider == "openai" and preferred != "openai":
            continue
        embedder = resolve_embedder(provider)
        if embedder is not None:
            if provider != preferred:
                print(f"Note: fell back from {preferred!r} to {provider!r} embeddings.")
            return embedder, provider
    return None, preferred


def create_openai_llm() -> Callable[[str], str] | None:
    """Build a chat completion callable backed by the OpenAI API."""
    if not get_openai_api_key():
        return None

    try:
        from openai import OpenAI
    except ImportError:
        return None

    model = os.getenv(OPENAI_CHAT_MODEL_ENV, DEFAULT_CHAT_MODEL)
    client = OpenAI()

    def llm(prompt: str) -> str:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Answer using only the context in the user message. "
                        "Be concise. If the context is insufficient, say you do not know."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
        )
        message = response.choices[0].message
        return (message.content or "").strip()

    llm._backend_name = model  # type: ignore[attr-defined]
    return llm


def demo_llm(prompt: str) -> str:
    """Fallback mock LLM when not using OpenAI."""
    if "Context:" in prompt and "Question:" in prompt:
        context = prompt.split("Context:", 1)[1].split("Question:", 1)[0].strip()
        question = prompt.split("Question:", 1)[1].split("Answer:", 1)[0].strip()
        snippet = " ".join(context.split())[:280]
        return f"[mock] Based on retrieved context for '{question}': {snippet}..."
    return "[mock] No context available."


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
                metadata={
                    "source": str(path),
                    "extension": path.suffix.lower(),
                    "topic": "smart_home",
                    "lang": "en",
                    "category": "reference",
                },
            )
        )

    return documents


def format_preview(text: str, width: int = PREVIEW_WIDTH) -> str:
    cleaned = " ".join(text.split())
    return textwrap.fill(cleaned, width=width) if cleaned else ""


def print_search_results(results: list[dict], query: str) -> None:
    print(f"\n--- Retrieval (top {len(results)}) for: {query!r} ---")
    if not results:
        print("  (no results)")
        return

    for index, result in enumerate(results, start=1):
        metadata = result.get("metadata", {})
        section = metadata.get("section", "n/a")
        source = metadata.get("source", metadata.get("doc_id", "unknown"))
        print(f"\n[{index}] cosine score = {result['score']:.3f}")
        print(f"    section : {section}")
        print(f"    source  : {source}")
        print(f"    preview : {format_preview(result['content'])}")


def run_manual_demo(
    question: str | None = None,
    sample_files: list[str] | None = None,
    use_group_dataset: bool = True,
) -> int:
    load_environment()

    if sample_files is not None:
        files = sample_files
    elif use_group_dataset:
        files = DEFAULT_FILES
    else:
        files = SAMPLE_FILES

    query = (question or DEFAULT_QUERY).strip()
    preferred_provider = os.getenv(EMBEDDING_PROVIDER_ENV, DEFAULT_PROVIDER).strip().lower()

    print("=" * 72)
    print("Lab 7 — Smart Home RAG Demo")
    print("=" * 72)
    print(f"Query              : {query}")
    print(f"Preferred provider : {preferred_provider}")
    print("Files:")
    for file_path in files:
        print(f"  - {file_path}")

    docs = load_documents_from_files(files)
    if not docs:
        print("\nNo valid files loaded. Check paths under data/.")
        return 1

    total_chars = sum(len(doc.content) for doc in docs)
    print(f"\nLoaded {len(docs)} file(s), {total_chars:,} characters total")

    embedder, provider = resolve_embedder_with_fallback(preferred_provider)
    if embedder is None:
        return 1

    embed_backend = getattr(embedder, "_backend_name", embedder.__class__.__name__)
    print(f"Embedding backend  : {embed_backend}")

    if provider == "openai":
        llm_fn = create_openai_llm()
        if llm_fn is None:
            print("Error: OpenAI chat unavailable. Run: pip install openai")
            print(f"       and set {OPENAI_API_KEY_ENV} in .env")
            return 1
        chat_backend = getattr(llm_fn, "_backend_name", DEFAULT_CHAT_MODEL)
    else:
        llm_fn = demo_llm
        chat_backend = "mock (no API)"

    print(f"Chat backend       : {chat_backend}")

    chunk_size = 600 if use_group_dataset and sample_files is None else 500
    store = EmbeddingStore(
        collection_name="manual_test_store",
        embedding_fn=embedder,
        chunk_size=chunk_size,
        use_chroma=False,
    )

    print(f"\nIndexing with RecursiveChunker (chunk_size={chunk_size})...")
    store.add_documents(docs)
    print(f"Stored {store.get_collection_size()} chunks in memory.")

    search_results = store.search(query, top_k=3)
    print_search_results(search_results, query)

    print("\n--- Agent answer ---")
    agent = KnowledgeBaseAgent(store=store, llm_fn=llm_fn)
    answer = agent.answer(query, top_k=3)
    print(textwrap.fill(answer, width=PREVIEW_WIDTH))
    print("\n" + "=" * 72)
    return 0


def main() -> int:
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_manual_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
