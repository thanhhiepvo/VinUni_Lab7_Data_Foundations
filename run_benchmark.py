"""Run group benchmark queries against the smart home knowledge base."""

from __future__ import annotations

import os
import re
from pathlib import Path

from dotenv import load_dotenv

from src.agent import KnowledgeBaseAgent
from src.chunking import ChunkingStrategyComparator, RecursiveChunker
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

DATA_FILE = Path("data/smart_home_technology_guide.md")
CHUNK_SIZE = 600

BENCHMARK_QUERIES = [
    {
        "query": "What wireless protocols do smart home devices commonly use?",
        "gold": "Wi-Fi, Zigbee, Z-Wave, Thread, Matter, and Bluetooth LE — each with different trade-offs for power, range, and hub requirements.",
    },
    {
        "query": "What simple automations should new smart home users start with?",
        "gold": "Turn off all lights at midnight; lock the front door at 10 PM if still unlocked; notify if freezer temperature rises unexpectedly.",
    },
    {
        "query": "What are the strengths and weaknesses of DIY platforms like Home Assistant?",
        "gold": "Strengths: flexibility and local control. Weaknesses: steeper learning curve compared to vendor cloud hubs.",
        "metadata_filter": {"section": "Step 3: Decide on a Hub Strategy"},
    },
    {
        "query": "How should renters install smart home devices without damaging the property?",
        "gold": "Use non-destructive devices (smart plugs, battery sensors, peel-and-stick leak detectors); avoid replacing wired switches unless the lease permits.",
    },
    {
        "query": "What weekly maintenance should homeowners perform for critical automations?",
        "gold": "Verify critical automations such as locks and leak sensors.",
    },
]


def get_embedder():
    load_dotenv(override=False)
    provider = os.getenv(EMBEDDING_PROVIDER_ENV, "local").strip().lower()
    if provider == "openai":
        try:
            return OpenAIEmbedder(model_name=os.getenv("OPENAI_EMBEDDING_MODEL", OPENAI_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    if provider == "local":
        try:
            return LocalEmbedder(model_name=os.getenv("LOCAL_EMBEDDING_MODEL", LOCAL_EMBEDDING_MODEL))
        except Exception:
            return _mock_embed
    return _mock_embed


def load_chunked_documents(text: str, source: str) -> list[Document]:
    chunker = RecursiveChunker(chunk_size=CHUNK_SIZE)
    documents: list[Document] = []
    for index, chunk in enumerate(chunker.chunk(text)):
        heading = re.search(r"## ([^\n]+)", chunk)
        section = heading.group(1).strip() if heading else "Introduction"
        documents.append(
            Document(
                id=f"smart_home_chunk_{index:03d}",
                content=chunk,
                metadata={
                    "source": source,
                    "topic": "smart_home",
                    "lang": "en",
                    "category": "reference",
                    "section": section,
                },
            )
        )
    return documents


def demo_llm(prompt: str) -> str:
    context_start = prompt.find("Context:\n")
    question_start = prompt.find("Question:")
    context = prompt[context_start:question_start].replace("Context:\n", "").strip()
    summary = " ".join(context.split())[:220]
    return f"Based on the retrieved smart-home documentation: {summary}..."


def print_chunking_summary(text: str) -> None:
    print("\n=== Chunking Strategy Comparison (chunk_size=500) ===")
    comparison = ChunkingStrategyComparator().compare(text, chunk_size=500)
    for name, stats in comparison.items():
        print(f"  {name:14s} chunks={stats['count']:2d}  avg_length={stats['avg_length']:.1f}")

    tuned = RecursiveChunker(chunk_size=CHUNK_SIZE).chunk(text)
    avg_len = sum(len(chunk) for chunk in tuned) / len(tuned)
    print(f"  {'recursive_600':14s} chunks={len(tuned):2d}  avg_length={avg_len:.1f}")


def run_benchmark() -> int:
    if not DATA_FILE.exists():
        print(f"Missing dataset: {DATA_FILE}")
        return 1

    text = DATA_FILE.read_text(encoding="utf-8")
    embedder = get_embedder()
    backend = getattr(embedder, "_backend_name", embedder.__class__.__name__)

    print("=== Smart Home Benchmark ===")
    print(f"Dataset: {DATA_FILE} ({len(text):,} characters)")
    print(f"Embedding backend: {backend}")
    print_chunking_summary(text)

    store = EmbeddingStore(collection_name="smart_home_group_benchmark", embedding_fn=embedder)
    documents = load_chunked_documents(text, str(DATA_FILE))
    store.add_documents(documents)
    agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)

    print(f"\nIndexed {store.get_collection_size()} chunks")
    print("\n=== Benchmark Queries ===")

    relevant_in_top3 = 0
    for index, item in enumerate(BENCHMARK_QUERIES, start=1):
        metadata_filter = item.get("metadata_filter")
        if metadata_filter:
            results = store.search_with_filter(item["query"], top_k=3, metadata_filter=metadata_filter)
        else:
            results = store.search(item["query"], top_k=3)

        top_result = results[0] if results else None
        gold_terms = [word.lower() for word in re.findall(r"[A-Za-z]{4,}", item["gold"])]
        is_relevant = any(
            sum(term in result["content"].lower() for term in gold_terms) >= 2 for result in results[:3]
        )
        if is_relevant:
            relevant_in_top3 += 1

        print(f"\n[{index}] {item['query']}")
        print(f"Gold answer: {item['gold']}")
        if metadata_filter:
            print(f"Metadata filter: {metadata_filter}")
        if top_result:
            preview = top_result["content"][:160].replace("\n", " ")
            print(f"Top-1 score={top_result['score']:.4f} section={top_result['metadata'].get('section')}")
            print(f"Top-1 preview: {preview}...")
        print(f"Relevant in top-3: {'yes' if is_relevant else 'no'}")
        print(f"Agent answer: {agent.answer(item['query'], top_k=3)}")

    print(f"\nSummary: {relevant_in_top3}/5 queries returned a relevant chunk in top-3")
    return 0


if __name__ == "__main__":
    raise SystemExit(run_benchmark())
