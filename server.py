import os
import re
from pathlib import Path
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
from dotenv import load_dotenv

from src.models import Document
from src.chunking import FixedSizeChunker, SentenceChunker, RecursiveChunker, LegalStructuralChunker
from src.store import EmbeddingStore
from src.embeddings import GeminiEmbedder, GeminiLLM, _mock_embed
from src.agent import KnowledgeBaseAgent

# Load environment variables
load_dotenv(override=True)

app = FastAPI(title="RAG & Chunking Dashboard API")

DATA_DIR = Path("data")
STATIC_DIR = Path("static")

# Keep an active in-memory embedding store for dynamic queries
# We inject the resolved embedder when indexing.
active_store: Optional[EmbeddingStore] = None
active_embedder: Any = None


class ChunkRequest(BaseModel):
    file_name: Optional[str] = None
    custom_text: Optional[str] = None
    strategy: str  # fixed_size, by_sentences, recursive
    chunk_size: int = 500
    overlap: int = 50
    max_sentences_per_chunk: int = 3


class IndexRequest(BaseModel):
    file_name: Optional[str] = None
    custom_text: Optional[str] = None
    strategy: str
    chunk_size: int = 500
    overlap: int = 50
    max_sentences_per_chunk: int = 3


class QueryRequest(BaseModel):
    query: str
    top_k: int = 3
    metadata_filter: Optional[Dict[str, Any]] = None


@app.get("/api/files")
def list_files():
    """List md and txt files from the data directory."""
    if not DATA_DIR.exists():
        return []
    files = []
    for file_path in DATA_DIR.iterdir():
        if file_path.suffix.lower() in [".md", ".txt"]:
            files.append({
                "name": file_path.name,
                "size_bytes": file_path.stat().st_size,
                "path": str(file_path)
            })
    return sorted(files, key=lambda x: x["name"])


def perform_chunking(text: str, req: ChunkRequest) -> List[str]:
    """Helper to apply a chunking strategy."""
    if not text:
        return []

    if req.strategy == "fixed_size":
        chunker = FixedSizeChunker(chunk_size=req.chunk_size, overlap=req.overlap)
    elif req.strategy == "by_sentences":
        chunker = SentenceChunker(max_sentences_per_chunk=req.max_sentences_per_chunk)
    elif req.strategy == "recursive":
        chunker = RecursiveChunker(chunk_size=req.chunk_size)
    elif req.strategy == "legal_structural":
        chunker = LegalStructuralChunker()
    else:
        raise ValueError(f"Unknown strategy: {req.strategy}")

    return chunker.chunk(text)


@app.post("/api/chunk")
def api_chunk(req: ChunkRequest):
    """Chunk document and return chunks + stats."""
    text = ""
    source_name = "custom"
    
    if req.file_name:
        file_path = DATA_DIR / req.file_name
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        text = file_path.read_text(encoding="utf-8")
        source_name = req.file_name
    elif req.custom_text:
        text = req.custom_text
    else:
        raise HTTPException(status_code=400, detail="Must provide file_name or custom_text")

    try:
        chunks = perform_chunking(text, req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chunking error: {str(e)}")

    count = len(chunks)
    avg_length = sum(len(c) for c in chunks) / count if count > 0 else 0

    return {
        "source": source_name,
        "count": count,
        "avg_length": round(avg_length, 2),
        "chunks": chunks
    }


def get_gemini_embedder():
    """Attempt to initialize GeminiEmbedder; fall back to MockEmbedder."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key and api_key != "your-gemini-api-key-here":
        try:
            return GeminiEmbedder(api_key=api_key)
        except Exception as e:
            print(f"Warning: GeminiEmbedder failed to initialize ({e}). Falling back to Mock.")
    return _mock_embed


def get_gemini_llm():
    """Attempt to initialize GeminiLLM; fall back to demo_llm."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key and api_key != "your-gemini-api-key-here":
        try:
            return GeminiLLM(api_key=api_key)
        except Exception as e:
            print(f"Warning: GeminiLLM failed to initialize ({e}). Using mock LLM.")
    
    # Mock LLM fallback
    def mock_llm(prompt: str) -> str:
        # A simple response extract
        return f"[MOCK LLM] Answers based on context. Received prompt: {prompt[:300]}..."
    return mock_llm


@app.post("/api/index")
def api_index(req: IndexRequest):
    """Chunk the text, embed it, and save to the active in-memory store."""
    global active_store, active_embedder
    
    text = ""
    source_name = "custom"
    metadata = {}

    if req.file_name:
        file_path = DATA_DIR / req.file_name
        if not file_path.exists():
            raise HTTPException(status_code=404, detail="File not found")
        text = file_path.read_text(encoding="utf-8")
        source_name = req.file_name
        metadata["source"] = source_name
        # Auto-extract some dummy metadata fields for testing filter
        metadata["doc_type"] = "nghi_quyet" if "NghiQuyet" in source_name else "general"
        metadata["extension"] = file_path.suffix.lower()
    elif req.custom_text:
        text = req.custom_text
        metadata["source"] = "custom"
        metadata["doc_type"] = "custom"
    else:
        raise HTTPException(status_code=400, detail="Must provide file_name or custom_text")

    try:
        # Re-use ChunkRequest validation logic
        chunk_req = ChunkRequest(
            file_name=req.file_name,
            custom_text=req.custom_text,
            strategy=req.strategy,
            chunk_size=req.chunk_size,
            overlap=req.overlap,
            max_sentences_per_chunk=req.max_sentences_per_chunk
        )
        chunks = perform_chunking(text, chunk_req)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Chunking error: {str(e)}")

    if not chunks:
        raise HTTPException(status_code=400, detail="No chunks generated")

    active_embedder = get_gemini_embedder()
    active_store = EmbeddingStore(
        collection_name="dashboard_store",
        embedding_fn=active_embedder
    )

    documents = []
    for idx, chunk_text in enumerate(chunks):
        doc_meta = {**metadata, "chunk_idx": idx}
        # Add metadata properties dynamically for demo filtration
        if "nghi_quyet" in source_name.lower():
            doc_meta["department"] = "chinh_phu"
        else:
            doc_meta["department"] = "engineering"

        documents.append(
            Document(
                id=f"{source_name}_chunk_{idx}",
                content=chunk_text,
                metadata=doc_meta
            )
        )

    try:
        active_store.add_documents(documents)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Vector database indexing error: {str(e)}")

    return {
        "status": "success",
        "collection_size": active_store.get_collection_size(),
        "embedder": getattr(active_embedder, "_backend_name", "MockEmbedder")
    }


@app.post("/api/query")
def api_query(req: QueryRequest):
    """Query the active store for similarities and get agent's response."""
    global active_store
    if active_store is None:
        raise HTTPException(status_code=400, detail="No documents indexed yet. Run Index first.")

    try:
        # Similarity Search
        if req.metadata_filter:
            results = active_store.search_with_filter(
                query=req.query,
                top_k=req.top_k,
                metadata_filter=req.metadata_filter
            )
        else:
            results = active_store.search(query=req.query, top_k=req.top_k)

        # Retrieve RAG Answer
        llm = get_gemini_llm()
        agent = KnowledgeBaseAgent(store=active_store, llm_fn=llm)
        agent_answer = agent.answer(req.query, top_k=req.top_k)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Search/Query error: {str(e)}")

    return {
        "results": results,
        "agent_answer": agent_answer
    }


@app.get("/api/env-status")
def env_status():
    """Return environment configurations and key availability."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    has_key = bool(api_key and api_key != "your-gemini-api-key-here")
    
    return {
        "has_gemini_key": has_key,
        "gemini_embedding_model": os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-2"),
        "gemini_llm_model": os.getenv("GEMINI_LLM_MODEL", "gemini-2.0-flash-lite")
    }


class DeleteRequest(BaseModel):
    file_name: str


@app.post("/api/delete")
def api_delete(req: DeleteRequest):
    global active_store
    if active_store is None:
        return {"status": "success", "collection_size": 0}
    
    success = active_store.delete_document(req.file_name)
    return {
        "status": "success" if success else "not_found",
        "collection_size": active_store.get_collection_size()
    }


# Serve static files last
if STATIC_DIR.exists():
    app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
else:
    @app.get("/")
    def index_fallback():
        return {"error": "static directory not created yet"}
