from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

# Tải cấu hình và API key từ file .env
load_dotenv()

# Đảm bảo in đúng ký tự UTF-8 trên Windows console
if sys.platform.startswith("win"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except AttributeError:
        pass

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

SAMPLE_FILES = [
    "data/python_intro.txt",
    "data/BHYT_FAQ_Formatted.md",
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
    """Gọi LLM thực tế (Gemini hoặc OpenAI) nếu có API Key; nếu không sẽ fallback trích xuất ngữ cảnh."""
    # 1. Thử sử dụng Google Gemini nếu có key
    gemini_key = os.getenv("GEMINI_API_KEY")
    gemini_model = os.getenv("GEMINI_LLM_MODEL", "gemini-3.1-flash-lite")
    if gemini_key and not gemini_key.startswith("your-key-here") and gemini_key.strip():
        try:
            from google import genai
            client = genai.Client(api_key=gemini_key)
            response = client.models.generate_content(
                model=gemini_model,
                contents=prompt,
            )
            if response.text:
                return response.text.strip()
        except ImportError:
            try:
                import google.generativeai as genai
                genai.configure(api_key=gemini_key)
                model = genai.GenerativeModel(gemini_model)
                response = model.generate_content(prompt)
                if response.text:
                    return response.text.strip()
            except (ImportError, Exception):
                pass
        except Exception as e:
            print(f"\n[Lưu ý] Lỗi gọi Gemini ({gemini_model}): {e}")

    # 2. Thử sử dụng OpenAI nếu có key
    openai_key = os.getenv("OPENAI_API_KEY")
    if openai_key and not openai_key.startswith("your-key-here") and openai_key.strip():
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
            )
            return response.choices[0].message.content.strip()
        except ImportError:
            pass
        except Exception as e:
            if "quota" not in str(e).lower() and "billing" not in str(e).lower():
                print(f"\n[Lưu ý] Lỗi gọi OpenAI: {e}")

    # 3. Fallback trích xuất đoạn ngữ cảnh phù hợp nhất nếu không có API key
    try:
        if "Ngữ cảnh:\n" in prompt:
            parts = prompt.split("Ngữ cảnh:\n")[1]
            if "\n\nCâu hỏi:" in parts:
                context_part = parts.split("\n\nCâu hỏi:")[0].strip()
            else:
                context_part = parts.strip()
        else:
            context_part = prompt
    except Exception:
        context_part = prompt

    return f"🤖 [FALLBACK] Dưới đây là nội dung đoạn tài liệu khớp nhất được truy xuất:\n\n{context_part}"


def run_manual_demo(question: str | None = None, sample_files: list[str] | None = None) -> int:
    files = sample_files or SAMPLE_FILES
    query = question or "Summarize the key information from the loaded files."

    docs = load_documents_from_files(files)
    if not docs:
        print("Lỗi: Không tải được file đầu vào.")
        return 1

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

    embedding_backend_name = getattr(embedder, '_backend_name', embedder.__class__.__name__)

    # Khởi tạo 3 loại chiến lược phân đoạn văn bản
    from src.chunking import FixedSizeChunker, SentenceChunker, RecursiveChunker

    chunkers = {
        "Fixed-Size Chunking (Kích thước cố định)": FixedSizeChunker(chunk_size=500, overlap=50),
        "Sentence Chunking (Phân đoạn theo câu)": SentenceChunker(max_sentences_per_chunk=3),
        "Recursive Chunking (Phân đoạn đệ quy)": RecursiveChunker(chunk_size=500),
    }

    strategy_results = {}

    for strategy_name, chunker in chunkers.items():
        chunked_docs: list[Document] = []
        for doc in docs:
            chunks = chunker.chunk(doc.content)
            for idx, chunk_content in enumerate(chunks):
                meta = doc.metadata.copy() if doc.metadata else {}
                meta["chunk_index"] = idx
                meta["doc_id"] = doc.id
                chunked_docs.append(
                    Document(
                        id=f"{doc.id}_{idx}",
                        content=chunk_content,
                        metadata=meta
                    )
                )

        # Tạo store riêng cho chiến dịch này
        store = EmbeddingStore(collection_name=f"manual_{strategy_name.split()[0].lower()}", embedding_fn=embedder)
        store.add_documents(chunked_docs)

        # Tìm kiếm độ tương đồng
        search_results = store.search(query, top_k=3)
        top_1 = search_results[0] if search_results else {"score": 0.0, "metadata": {}, "content": "N/A"}

        # Agent trả lời
        agent = KnowledgeBaseAgent(store=store, llm_fn=demo_llm)
        answer = agent.answer(query, top_k=3)

        strategy_results[strategy_name] = {
            "total_chunks": len(chunked_docs),
            "top_1_source": top_1["metadata"].get("source", "N/A"),
            "top_1_score": top_1["score"],
            "top_1_content": top_1["content"][:200].strip().replace("\n", " ") + "...",
            "agent_answer": answer,
            "search_details": search_results
        }

    # Tạo file markdown results.md
    md_content = []
    md_content.append(f"# Kết quả So sánh các Chiến lược Chunking\n")
    md_content.append(f"- **Câu hỏi:** `{query}`")
    md_content.append(f"- **Embedding Backend:** `{embedding_backend_name}`\n")
    
    # Bảng so sánh tổng hợp
    md_content.append("## 📊 Bảng So Sánh Tổng Hợp\n")
    md_content.append("| Chiến lược | Tổng số chunk | Top-1 Retrieved Chunk (Source & Preview) | Score | Agent Answer |")
    md_content.append("|---|---|---|---|---|")
    
    for name, res in strategy_results.items():
        preview_clean = res["top_1_content"].replace("|", "\\|")
        answer_clean = res["agent_answer"].replace("\n", "<br>")
        md_content.append(
            f"| **{name}** | {res['total_chunks']} | `{res['top_1_source']}`<br><br>*{preview_clean}* | `{res['top_1_score']:.3f}` | {answer_clean} |"
        )
    
    md_content.append("\n---\n")
    md_content.append("## 🔍 Chi Tiết Kết Quả Từng Chiến Lược\n")
    
    for name, res in strategy_results.items():
        md_content.append(f"### 🔄 {name}")
        md_content.append(f"- **Tổng số chunk:** {res['total_chunks']}")
        md_content.append(f"- **Top-3 Search Results:**")
        for idx, r in enumerate(res["search_details"], start=1):
            md_content.append(f"  {idx}. **Score:** `{r['score']:.3f}` | **Source:** `{r['metadata'].get('source')}`")
            md_content.append(f"     *Preview: {r['content'][:150].strip().replace(chr(10), ' ')}...*")
        md_content.append(f"- **Agent Answer:**\n")
        md_content.append(f"{res['agent_answer']}\n")
        md_content.append("-" * 40 + "\n")

    # Ghi toàn bộ kết quả vào file results.md
    with open("results.md", "w", encoding="utf-8") as f:
        f.write("\n".join(md_content))

    # Xóa file results.txt cũ nếu tồn tại
    try:
        if os.path.exists("results.txt"):
            os.remove("results.txt")
    except Exception:
        pass

    print("=== Đã ghi kết quả so sánh vào file results.md thành công ===")
    return 0


def main() -> int:
    question = " ".join(sys.argv[1:]).strip() if len(sys.argv) > 1 else None
    return run_manual_demo(question=question)


if __name__ == "__main__":
    raise SystemExit(main())
