from typing import Callable

from .store import EmbeddingStore


class KnowledgeBaseAgent:
    """
    An agent that answers questions using a vector knowledge base.

    Retrieval-augmented generation (RAG) pattern:
        1. Retrieve top-k relevant chunks from the store.
        2. Build a prompt with the chunks as context.
        3. Call the LLM to generate an answer.
    """

    def __init__(self, store: EmbeddingStore, llm_fn: Callable[[str], str]) -> None:
        self.store = store
        self.llm_fn = llm_fn

    def answer(self, question: str, top_k: int = 3) -> str:
        # Step 1: Retrieve top-k relevant chunks from the store
        results = self.store.search(question, top_k=top_k)

        # Step 2: Build context from retrieved chunks
        context_parts: list[str] = []
        for i, result in enumerate(results, start=1):
            source = result.get("metadata", {}).get("source", "unknown")
            context_parts.append(
                f"[Chunk {i}] (source: {source}, score: {result.get('score', 0):.3f})\n"
                f"{result['content']}"
            )

        context = "\n\n---\n\n".join(context_parts)

        # Step 3: Build the RAG prompt
        prompt = (
            "You are a helpful assistant. Answer the question based ONLY on the "
            "provided context. If the context does not contain enough information, "
            "say so clearly.\n\n"
            f"### Context:\n{context}\n\n"
            f"### Question:\n{question}\n\n"
            "### Answer:"
        )

        # Step 4: Call the LLM function to generate the answer
        return self.llm_fn(prompt)
