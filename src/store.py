from __future__ import annotations

from typing import Any, Callable

from .chunking import compute_similarity
from .embeddings import _mock_embed
from .models import Document


class EmbeddingStore:
    """
    Kho lưu trữ vector (Vector Store) dành cho các đoạn văn bản (text chunks).

    Hệ thống sẽ cố gắng sử dụng ChromaDB nếu thư viện có sẵn; nếu không sẽ tự động chuyển sang 
    lưu trữ trực tiếp trong bộ nhớ (in-memory store) dưới dạng danh sách từ điển.
    Tham số embedding_fn cho phép truyền vào hàm sinh vector nhúng tùy chỉnh (phục vụ test mock).
    """

    def __init__(
        self,
        collection_name: str = "documents",
        embedding_fn: Callable[[str], list[float]] | None = None,
    ) -> None:
        """
        Khởi tạo kho lưu trữ EmbeddingStore.

        Tham số:
            collection_name: Tên của bộ sưu tập tài liệu trong vector database.
            embedding_fn: Hàm gọi sinh vector nhúng cho một chuỗi văn bản (mặc định sử dụng _mock_embed).
        """
        self._embedding_fn = embedding_fn or _mock_embed
        self._collection_name = collection_name
        self._use_chroma = False
        self._store: list[dict[str, Any]] = []
        self._collection = None
        self._next_index = 0

        try:
            import chromadb

            # Khởi tạo client ChromaDB chạy trong bộ nhớ (EphemeralClient)
            self._client = chromadb.EphemeralClient()
            self._collection = self._client.get_or_create_collection(name=collection_name)
            self._use_chroma = True
        except Exception:
            self._use_chroma = False
            self._collection = None

    def _make_record(self, doc: Document) -> dict[str, Any]:
        """
        Tạo một bản ghi được chuẩn hóa cho tài liệu để lưu trữ trong bộ nhớ.

        Tham số:
            doc: Đối tượng tài liệu (Document).

        Trả về:
            Từ điển chứa thông tin id, content, metadata và vector nhúng tương ứng.
        """
        meta = doc.metadata.copy() if doc.metadata else {}
        # Đảm bảo trường 'doc_id' được thêm vào metadata để phục vụ việc xóa sau này
        if "doc_id" not in meta:
            meta["doc_id"] = doc.id

        # Tính toán vector nhúng của nội dung tài liệu
        embedding = self._embedding_fn(doc.content)

        return {
            "id": doc.id,
            "content": doc.content,
            "metadata": meta,
            "embedding": embedding,
        }

    def _search_records(self, query: str, records: list[dict[str, Any]], top_k: int) -> list[dict[str, Any]]:
        """
        Tìm kiếm độ tương đồng trong bộ nhớ (in-memory) trên danh sách các bản ghi được cung cấp.

        Tham số:
            query: Câu truy vấn dạng văn bản.
            records: Tập hợp các bản ghi cần tìm kiếm.
            top_k: Số lượng kết quả nhiều nhất cần lấy ra.

        Trả về:
            Danh sách các bản ghi tương thích nhất kèm theo điểm tương đồng (score).
        """
        if not records:
            return []

        # Nhúng câu truy vấn
        query_embedding = self._embedding_fn(query)

        # Tính toán tích vô hướng (dot product) cho từng bản ghi
        results_with_scores = []
        for r in records:
            score = compute_similarity(query_embedding, r["embedding"])
            results_with_scores.append({
                "id": r["id"],
                "content": r["content"],
                "metadata": r["metadata"],
                "score": score,
            })

        # Sắp xếp kết quả giảm dần theo điểm score
        results_with_scores.sort(key=lambda x: x["score"], reverse=True)

        return results_with_scores[:top_k]

    def add_documents(self, docs: list[Document]) -> None:
        """
        Nhúng nội dung của từng tài liệu và lưu trữ vào vector store.

        Nếu dùng ChromaDB: gọi collection.add(ids=[...], documents=[...], embeddings=[...], metadatas=[...])
        Nếu lưu trong bộ nhớ: lưu trữ các bản ghi dạng từ điển (dict) vào danh sách self._store.
        """
        if not docs:
            return

        if self._use_chroma and self._collection is not None:
            ids = []
            documents = []
            embeddings = []
            metadatas = []
            for doc in docs:
                record = self._make_record(doc)
                ids.append(record["id"])
                documents.append(record["content"])
                embeddings.append(record["embedding"])
                metadatas.append(record["metadata"])
            self._collection.add(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas
            )
        else:
            for doc in docs:
                record = self._make_record(doc)
                self._store.append(record)

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """
        Tìm kiếm top_k tài liệu có độ tương đồng cao nhất với câu truy vấn (query).

        Đối với bộ nhớ: gọi hàm nội bộ _search_records để tính toán.
        Đối với ChromaDB: sử dụng truy vấn query từ collection của ChromaDB.
        """
        if self._use_chroma and self._collection is not None:
            query_embedding = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k
            )
            formatted_results = []
            if results and "documents" in results and results["documents"]:
                docs = results["documents"][0]
                ids = results["ids"][0]
                metadatas = results["metadatas"][0] if "metadatas" in results else [{}] * len(docs)
                distances = results["distances"][0] if "distances" in results else [0.0] * len(docs)
                
                for i in range(len(docs)):
                    # Chuyển đổi khoảng cách (distance) sang điểm số (score): 1.0 - distance
                    score = 1.0 - distances[i] if distances[i] is not None else 0.0
                    formatted_results.append({
                        "id": ids[i],
                        "content": docs[i],
                        "metadata": metadatas[i],
                        "score": score
                    })
            return formatted_results
        else:
            return self._search_records(query, self._store, top_k)

    def get_collection_size(self) -> int:
        """Trả về tổng số lượng đoạn văn bản (chunk) đã lưu trữ."""
        if self._use_chroma and self._collection is not None:
            return self._collection.count()
        return len(self._store)

    def search_with_filter(self, query: str, top_k: int = 3, metadata_filter: dict = None) -> list[dict]:
        """
        Tìm kiếm kết hợp lọc siêu dữ liệu (metadata pre-filtering).

        Lọc các đoạn văn bản theo bộ lọc siêu dữ liệu trước, sau đó tìm kiếm độ tương đồng.
        """
        if not metadata_filter:
            return self.search(query, top_k)

        if self._use_chroma and self._collection is not None:
            query_embedding = self._embedding_fn(query)
            results = self._collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=metadata_filter
            )
            formatted_results = []
            if results and "documents" in results and results["documents"]:
                docs = results["documents"][0]
                ids = results["ids"][0]
                metadatas = results["metadatas"][0] if "metadatas" in results else [{}] * len(docs)
                distances = results["distances"][0] if "distances" in results else [0.0] * len(docs)
                
                for i in range(len(docs)):
                    score = 1.0 - distances[i] if distances[i] is not None else 0.0
                    formatted_results.append({
                        "id": ids[i],
                        "content": docs[i],
                        "metadata": metadatas[i],
                        "score": score
                    })
            return formatted_results
        else:
            # Lọc trong bộ nhớ trước khi tìm kiếm tương đồng
            filtered_records = []
            for record in self._store:
                match = True
                for key, val in metadata_filter.items():
                    if record["metadata"].get(key) != val:
                        match = False
                        break
                if match:
                    filtered_records.append(record)
            
            return self._search_records(query, filtered_records, top_k)

    def delete_document(self, doc_id: str) -> bool:
        """
        Xóa tất cả các đoạn thuộc về tài liệu có ID bằng doc_id.

        Trả về True nếu có bất kỳ đoạn nào bị xóa, ngược lại trả về False.
        """
        if self._use_chroma and self._collection is not None:
            try:
                count_before = self._collection.count()
                self._collection.delete(where={"doc_id": doc_id})
                count_after = self._collection.count()
                return count_after < count_before
            except Exception:
                return False
        else:
            size_before = len(self._store)
            # Lọc bỏ các bản ghi trùng doc_id ở trường id chính hoặc metadata doc_id
            self._store = [
                r for r in self._store
                if r["id"] != doc_id and r["metadata"].get("doc_id") != doc_id
            ]
            size_after = len(self._store)
            return size_after < size_before
