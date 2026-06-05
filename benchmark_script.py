import os
from src.chunking import RecursiveChunker
from src.models import Document
from src.store import EmbeddingStore
from src.agent import KnowledgeBaseAgent

def main():
    # 1. Load document and parse sections
    data_dir = 'data'
    path = os.path.join(data_dir, 'llm_intro.txt')
    
    docs = []
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # Tách nội dung theo '## ' để phân các section làm metadata
        sections = content.split('\n## ')
        
        for i, sec in enumerate(sections):
            if i == 0:
                continue # Bỏ qua phần tiêu đề chung
                
            lines = sec.split('\n')
            category = lines[0].strip() # Dòng đầu tiên là tiêu đề của section
            body = '\n'.join(lines[1:]).strip()
            
            if body:
                doc = Document(
                    id=f"llm_intro_{i}",
                    content=body,
                    metadata={'category': category, 'source': 'llm_intro.txt'}
                )
                docs.append(doc)
            
    # 2. Chunking strategy
    chunker = RecursiveChunker(chunk_size=300)
    
    chunked_docs = []
    for doc in docs:
        chunks = chunker.chunk(doc.content)
        for i, c in enumerate(chunks):
            chunked_docs.append(Document(
                id=f"{doc.id}_{i}",
                content=c,
                metadata=doc.metadata
            ))
            
    # 3. Store
    store = EmbeddingStore(collection_name="benchmark")
    store.add_documents(chunked_docs)
    
    print(f"Added {len(docs)} documents into store. Total chunks: {store.get_collection_size()}\n")
    
    # 4. Queries
    queries = [
        ("Mục tiêu cơ bản của Mô hình ngôn ngữ lớn là gì?", 
         "Dự đoán từ tiếp theo có khả năng xuất hiện cao nhất dựa trên các từ đứng trước nó."),
        ("Cho tôi một ví dụ về Few-Shot Prompting?", 
         "Đưa cho mô hình 1-2 ví dụ về input và output mong muốn trước khi yêu cầu nó giải quyết bài toán."),
        ("Nhược điểm của LLM mà RAG cần giải quyết là gì?", 
         "Kiến thức bị đóng băng (không cập nhật) và hội chứng Ảo giác (Hallucination)."),
        ("Cosine Similarity được dùng để làm gì trong RAG?", 
         "Dùng để đo góc giữa 2 vector và tìm ra các đoạn văn bản có vector gần vector câu hỏi nhất."),
        ("Tại sao người ta lại chọn Fine-tuning bằng LoRA?", 
         "LoRA giúp tinh chỉnh mô hình khổng lồ chỉ với một chiếc card đồ họa (GPU) thông thường, tiết kiệm chi phí.")
    ]
    
    # Dummy LLM to see what context is retrieved
    def dummy_llm(prompt: str) -> str:
        return "[LLM GENERATED ANSWER BASED ON CONTEXT]"

    agent = KnowledgeBaseAgent(store=store, llm_fn=dummy_llm)
    
    print("="*50)
    print("BENCHMARK RESULTS")
    print("="*50)
    
    for i, (q, gold) in enumerate(queries, 1):
        print(f"\nQuery {i}: {q}")
        print(f"Gold Answer: {gold}")
        
        # Search for top-1 chunk just to show
        results = store.search(q, top_k=1)
        if results:
            best_chunk = results[0]['content'].replace('\n', ' ')
            score = results[0]['score']
            print(f"Top-1 Chunk (Score {score:.3f}): {best_chunk[:150]}...")
            print(f"Metadata: {results[0]['metadata']}")
        else:
            print("No chunk found.")
            
        # Agent answer
        ans = agent.answer(q)
        print(f"Agent Answer Summary: {ans.strip()}")

if __name__ == '__main__':
    main()
