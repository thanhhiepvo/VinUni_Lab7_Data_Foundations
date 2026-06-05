from __future__ import annotations

import re
from typing import Any, Callable, Protocol

from .chunking import RecursiveChunker, compute_similarity
from .embeddings import _mock_embed
from .models import Document

_SECTION_HEADING = re.compile(r"^#{2,3}\s+(.+)$", re.MULTILINE)


class TextChunker(Protocol):
    """Protocol for chunking strategies used by EmbeddingStore."""

    def chunk(self, text: str) -> list[str]:
        ...


class EmbeddingStore:
    """
    A vector store for text chunks.

    Defaults to in-memory storage with cosine similarity search.
    Documents passed to add_documents are split via a chunker before embedding.
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
        chunker: TextChunker | None = None,
        auto_chunk: bool = True,
        chunk_size: int = 600,
        use_chroma: bool = False,
    ) -> None:
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection = None
        self._client = None
        self._next_index = 0

        if chunker is not None:
            self._chunker: TextChunker | None = chunker
        elif auto_chunk:
            self._chunker = RecursiveChunker(chunk_size=chunk_size)
        else:
            self._chunker = None

        if use_chroma:
            try:
                import chromadb

                self._client = chromadb.Client()
                self._collection = self._client.get_or_create_collection(name=collection_name)
                self._use_chroma = True
            except Exception:
                self._use_chroma = False
                self._collection = None
                self._client = None

    def _infer_section(self, content: str) -> str | None:
        match = _SECTION_HEADING.search(content)
        return match.group(1).strip() if match else None

    def _expand_to_chunks(self, doc: Document) -> list[Document]:
        """Split a document into chunk Documents, or return it unchanged."""
        if self._chunker is None:
            parent_id = doc.metadata.get("doc_id", doc.id)
            return [
                Document(
                    id=doc.id,
                    content=doc.content,
                    metadata={**doc.metadata, "doc_id": parent_id},
                )
            ]

        pieces = self._chunker.chunk(doc.content)
        if not pieces:
            return []

        parent_id = doc.metadata.get("doc_id", doc.id)
        if len(pieces) == 1:
            return [self._chunk_to_document(doc, pieces[0], parent_id=parent_id, index=0, total=1)]

        return [
            self._chunk_to_document(doc, piece, parent_id=parent_id, index=index, total=len(pieces))
            for index, piece in enumerate(pieces)
        ]

    def _chunk_to_document(
        self,
        parent: Document,
        content: str,
        *,
        parent_id: str,
        index: int,
        total: int,
    ) -> Document:
        metadata = {**parent.metadata, "doc_id": parent_id, "chunk_index": index}
        section = self._infer_section(content)
        if section:
            metadata["section"] = section

        chunk_id = parent.id if total == 1 else f"{parent_id}_chunk_{index:03d}"
        return Document(id=chunk_id, content=content.strip(), metadata=metadata)

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        embed_batch = getattr(self._embedding_fn, "embed_batch", None)
        if callable(embed_batch):
            return embed_batch(texts)
        return [self._embedding_fn(text) for text in texts]

    def _make_record(self, doc: Document, embedding: list[float] | None = None) -> dict[str, Any]:
        record_id = doc.id if doc.id else f"chunk_{self._next_index}"
        metadata = dict(doc.metadata)
        metadata.setdefault("doc_id", metadata.get("doc_id", doc.id))
        vector = embedding if embedding is not None else self._embedding_fn(doc.content)
        return {
            "id": record_id,
            "content": doc.content,
            "embedding": vector,
            "metadata": metadata,
        }

    def _add_record(self, record: dict[str, Any]) -> None:
        if self._use_chroma and self._collection is not None:
            self._collection.add(
                ids=[record["id"]],
                documents=[record["content"]],
                embeddings=[record["embedding"]],
                metadatas=[record["metadata"]],
            )
        else:
            self._store.append(record)
        self._next_index += 1

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        query_embedding = self._embedding_fn(query)
        scored: list[dict[str, Any]] = []
        for record in records:
            score = compute_similarity(query_embedding, record["embedding"])
            scored.append(
                {
                    "id": record["id"],
                    "content": record["content"],
                    "metadata": record["metadata"],
                    "score": score,
                }
            )
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[:top_k]

    def add_documents(self, docs: list[Document]) -> None:
        """
        Chunk (if configured), batch-embed, and store each document.

        Each input Document may produce multiple stored chunks. All chunks
        from the same parent share metadata['doc_id'] for delete_document().
        """
        chunk_docs: list[Document] = []
        for doc in docs:
            chunk_docs.extend(self._expand_to_chunks(doc))

        if not chunk_docs:
            return

        embeddings = self._embed_texts([chunk.content for chunk in chunk_docs])
        for chunk_doc, embedding in zip(chunk_docs, embeddings):
            self._add_record(self._make_record(chunk_doc, embedding))

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Find the top_k most similar chunks to query using cosine similarity.
        """
        if self._use_chroma and self._collection is not None:
            query_embedding = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, max(self.get_collection_size(), 1)),
            )
            output: list[dict[str, Any]] = []
            ids = results.get("ids", [[]])[0]
            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            for index, doc_id in enumerate(ids):
                distance = distances[index] if index < len(distances) else 0.0
                output.append(
                    {
                        "id": doc_id,
                        "content": documents[index],
                        "metadata": metadatas[index] or {},
                        "score": 1.0 - distance,
                    }
                )
            output.sort(key=lambda item: item["score"], reverse=True)
            return output[:top_k]

        return self._search_records(query, self._store, top_k)

    def get_collection_size(self) -> int:
        """Return the total number of stored chunks."""
        if self._use_chroma and self._collection is not None:
            return self._collection.count()
        return len(self._store)

    def search_with_filter(self, query: str, top_k: int = 3, metadata_filter: dict = None) -> list[dict]:
        """
        Search with optional metadata pre-filtering.

        First filter stored chunks by metadata_filter, then run similarity search.
        """
        if metadata_filter is None:
            return self.search(query, top_k=top_k)

        if self._use_chroma and self._collection is not None:
            query_embedding = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=min(top_k, max(self.get_collection_size(), 1)),
                where=metadata_filter,
            )
            output: list[dict[str, Any]] = []
            ids = results.get("ids", [[]])[0]
            documents = results.get("documents", [[]])[0]
            metadatas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            for index, doc_id in enumerate(ids):
                distance = distances[index] if index < len(distances) else 0.0
                output.append(
                    {
                        "id": doc_id,
                        "content": documents[index],
                        "metadata": metadatas[index] or {},
                        "score": 1.0 - distance,
                    }
                )
            output.sort(key=lambda item: item["score"], reverse=True)
            return output[:top_k]

        filtered_records = [
            record
            for record in self._store
            if all(record["metadata"].get(key) == value for key, value in metadata_filter.items())
        ]
        return self._search_records(query, filtered_records, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Remove all chunks belonging to a document.

        Returns True if any chunks were removed, False otherwise.
        """
        if self._use_chroma and self._collection is not None:
            existing = self._collection.get(where={"doc_id": doc_id})
            ids = existing.get("ids", [])
            if not ids:
                return False
            self._collection.delete(ids=ids)
            return True

        before = len(self._store)
        self._store = [
            record for record in self._store if record["metadata"].get("doc_id") != doc_id
        ]
        return len(self._store) < before
