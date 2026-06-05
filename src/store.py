from __future__ import annotations

from typing import Any, Callable

from .chunking import _dot, compute_similarity
from .embeddings import _mock_embed
from .models import Document


class EmbeddingStore:
    """
    A vector store for text chunks.

    Tries to use ChromaDB if available; falls back to an in-memory store.
    The embedding_fn parameter allows injection of mock embeddings for tests.
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
    ) -> None:
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection = None
        self._next_index = 0

        try:
            import chromadb

            client = chromadb.Client()
            try:
                client.delete_collection(name=self._collection_name)
            except Exception:
                pass
            self._collection = client.create_collection(name=self._collection_name)
            self._use_chroma = True
        except Exception:
            self._use_chroma = False
            self._collection = None

    def _make_record(self, doc: Document) -> dict[str, Any]:
        meta = doc.metadata.copy() if doc.metadata else {}
        meta["doc_id"] = doc.id
        
        chunk_id = f"{doc.id}_{self._next_index}"
        self._next_index += 1
        
        return {
            "id": chunk_id,
            "content": doc.content,
            "metadata": meta,
            "embedding": self._embedding_fn(doc.content)
        }

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        if not records:
            return []
        query_emb = self._embedding_fn(query)
        scored_records = []
        for rec in records:
            score = compute_similarity(query_emb, rec["embedding"])
            scored_records.append((score, rec))
            
        scored_records.sort(key=lambda x: x[0], reverse=True)
        
        result = []
        for score, rec in scored_records[:top_k]:
            result_dict = rec.copy()
            result_dict["score"] = score
            result.append(result_dict)
            
        return result

    def add_documents(self, docs: list[Document]) -> None:
        """
        Embed each document's content and store it.

        For ChromaDB: use collection.add(ids=[...], documents=[...], embeddings=[...])
        For in-memory: append dicts to self._store
        """
        if not docs:
            return
            
        if self._use_chroma and self._collection is not None:
            ids = []
            documents = []
            embeddings = []
            metadatas = []
            
            for doc in docs:
                chunk_id = f"{doc.id}_{self._next_index}"
                self._next_index += 1
                ids.append(chunk_id)
                documents.append(doc.content)
                embeddings.append(self._embedding_fn(doc.content))
                
                meta = doc.metadata.copy() if doc.metadata else {}
                meta["doc_id"] = doc.id
                metadatas.append(meta)
                
            self._collection.add(ids=ids, documents=documents, embeddings=embeddings, metadatas=metadatas)
        else:
            for doc in docs:
                self._store.append(self._make_record(doc))

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Find the top_k most similar documents to query.

        For in-memory: compute dot product of query embedding vs all stored embeddings.
        """
        if self._use_chroma and self._collection is not None:
            query_emb = self._embedding_fn(query)
            results = self._collection.query(query_embeddings=[query_emb], n_results=top_k)
            output = []
            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    output.append({
                        "id": results["ids"][0][i],
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                        "score": 1.0 - results["distances"][0][i] if "distances" in results else 0.0
                    })
            return output
        else:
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
        if self._use_chroma and self._collection is not None:
            query_emb = self._embedding_fn(query)
            where_clause = metadata_filter if metadata_filter else None
            results = self._collection.query(
                query_embeddings=[query_emb], 
                n_results=top_k, 
                where=where_clause
            )
            output = []
            if results["ids"] and len(results["ids"]) > 0:
                for i in range(len(results["ids"][0])):
                    output.append({
                        "id": results["ids"][0][i],
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                        "score": 1.0 - results["distances"][0][i] if "distances" in results else 0.0
                    })
            return output
        else:
            if not metadata_filter:
                return self._search_records(query, self._store, top_k)
                
            filtered_records = []
            for rec in self._store:
                match = True
                meta = rec.get("metadata", {})
                for k, v in metadata_filter.items():
                    if meta.get(k) != v:
                        match = False
                        break
                if match:
                    filtered_records.append(rec)
                    
            return self._search_records(query, filtered_records, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Remove all chunks belonging to a document.

        Returns True if any chunks were removed, False otherwise.
        """
        if self._use_chroma and self._collection is not None:
            initial_count = self._collection.count()
            self._collection.delete(where={"doc_id": doc_id})
            # Also fallback to delete by ID if doc_id was used as ID
            self._collection.delete(ids=[doc_id])
            return self._collection.count() < initial_count
        else:
            initial_len = len(self._store)
            new_store = [
                r for r in self._store 
                if r.get('id') != doc_id and r.get('metadata', {}).get('doc_id') != doc_id
            ]
            if len(new_store) < initial_len:
                self._store = new_store
                return True
            return False
