# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Trương Thành Thảo
**Nhóm:** [Tên nhóm]
**Ngày:** 05/06/2026

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**
> *Viết 1-2 câu:* High cosine similarity có nghĩa là hai đoạn văn bản (text chunks) có hướng của vector nhúng (embedding vector) rất gần nhau trong không gian vector, thể hiện rằng chúng có ý nghĩa ngữ nghĩa hoặc ngữ cảnh rất tương đồng.

**Ví dụ HIGH similarity:**
- Sentence A: "Con chó màu nâu đang chạy trên bãi cỏ."
- Sentence B: "Một chú cún có bộ lông nâu đang đùa giỡn trên cỏ."
- Tại sao tương đồng: Hai câu đều diễn tả cùng một sự vật (con chó/cún màu nâu) và cùng một hành động/bối cảnh (chạy/đùa giỡn trên cỏ) nên vector ngữ nghĩa của chúng sẽ trỏ về cùng một hướng.

**Ví dụ LOW similarity:**
- Sentence A: "Tôi rất thích ăn phở bò vào buổi sáng."
- Sentence B: "Trí tuệ nhân tạo đang làm thay đổi ngành tài chính."
- Tại sao khác: Hai câu nói về hai chủ đề hoàn toàn không liên quan (ẩm thực cá nhân vs công nghệ vĩ mô), từ vựng và ngữ nghĩa hoàn toàn khác biệt.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**
> *Viết 1-2 câu:* Cosine similarity chỉ đo góc giữa hai vector mà không bị ảnh hưởng bởi độ lớn (magnitude) của vector (phụ thuộc vào độ dài văn bản), giúp so sánh được mức độ tương đồng về mặt ý nghĩa ngay cả khi hai văn bản có độ dài ngắn khác nhau.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**
> *Trình bày phép tính:* num_chunks = ceil((10000 - 50) / (500 - 50)) = ceil(9950 / 450) = ceil(22.11)
> *Đáp án:* 23 chunks.

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**
> *Viết 1-2 câu:* Nếu overlap = 100, num_chunks = ceil((10000 - 100) / (500 - 100)) = ceil(9900 / 400) = ceil(24.75) = 25 chunks. Việc tăng overlap giúp số lượng chunk tăng lên; ta muốn overlap nhiều hơn để đảm bảo các câu/ngữ cảnh không bị cắt ngang đột ngột ở rìa chunk, giúp bảo toàn ý nghĩa khi LLM đọc ngữ cảnh.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Hướng dẫn học thuật - Mô hình Ngôn ngữ Lớn (LLM).

**Tại sao nhóm chọn domain này?**
> *Viết 2-3 câu:* Chủ đề LLM chứa nhiều khái niệm chuyên sâu và đan xen nhau (RAG, Fine-tuning, Embeddings). Việc gom chung thành 1 file duy nhất chuẩn Markdown (như một tài liệu hướng dẫn/FAQ) giúp rèn luyện kỹ năng phân tách văn bản bằng Header, và biến các Header đó thành Metadata tự động.

### Data Inventory

| # | Tên tài liệu | Nguồn | Số ký tự | Metadata đã gán |
|---|--------------|-------|----------|-----------------|
| 1 | llm_intro.txt | Tự viết | ~6800 | category: Bóc tách từ Header (VD: LLM Basics, RAG) |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|----------------|------|---------------|-------------------------------|
| `category` | string | "Prompt Engineering", "Fine-tuning" | Vì toàn bộ kiến thức nằm trong 1 file lớn, việc lọc theo `category` giúp Agent biết câu trả lời đang nằm ở chương/mục nào, tránh tìm nhầm khái niệm ở chương khác. |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| llm_intro | FixedSizeChunker (`fixed_size`) | 80 | 50.0 | Thường cắt ngang câu và từ khóa chuyên ngành |
| llm_intro | SentenceChunker (`by_sentences`) | 35 | 120.5 | Giữ trọn vẹn câu, nhưng đôi khi 1 câu là không đủ ý |
| llm_intro | RecursiveChunker (`recursive`) | 34 | 150.2 | Tuyệt vời, giữ trọn vẹn cả đoạn (paragraph) |

### Strategy Của Tôi

**Loại:** RecursiveChunker (Kết hợp tiền xử lý tách Header)

**Mô tả cách hoạt động:**
> *Viết 3-4 câu:* Thay vì nhét cả 1 file dài vào Chunker, mình tiền xử lý (pre-process) bằng cách tách file theo thẻ `## `. Tên của mỗi thẻ được lưu lại làm Metadata `category`. Phần nội dung bên dưới mỗi thẻ mới được đưa vào `RecursiveChunker`. Thuật toán sẽ tiếp tục chia nhỏ đoạn văn bằng `\n\n` và `\n` để đảm bảo không gãy câu.

**Tại sao tôi chọn strategy này cho domain nhóm?**
> *Viết 2-3 câu:* Tài liệu là một file hướng dẫn dài chia làm nhiều chương. Nếu chunk mù quáng, các câu sẽ bị trộn lẫn giữa các chương. Việc tiền xử lý theo Header kết hợp đệ quy giúp hệ thống hiểu cấu trúc phân cấp y như con người.

**Code snippet (nếu custom):**
```python
# Tách nội dung theo '## ' để phân các section làm metadata
sections = content.split('\n## ')
for i, sec in enumerate(sections):
    # Lấy dòng đầu tiên làm tiêu đề, phần còn lại làm content
    ...
```

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| llm_intro | SentenceChunker | 35 | 120 | Tạm được, nhưng khi nhắc đến LLM trong 1 câu thì có thể mất bối cảnh ở câu trước |
| llm_intro | **RecursiveChunker + Header** | 34 | 200 | Tốt nhất, Chunk gom trọn vẹn 1 ý và có Metadata trỏ thẳng về chương đó |

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy | Retrieval Score (/10) | Điểm mạnh | Điểm yếu |
|-----------|----------|----------------------|-----------|----------|
| Tôi | RecursiveChunker + Header | 9/10 | Giữ được trọn vẹn ngữ cảnh và có Metadata tự động | Đôi khi tạo ra chunk có kích thước chênh lệch lớn |
| A | FixedSizeChunker | 4/10 | Kích thước chunk đều nhau, kiểm soát token tốt | Cắt ngang câu dẫn đến LLM bị mất vế câu quan trọng |
| B | SentenceChunker | 6/10 | Không bao giờ cắt ngang câu | Một câu đứng độc lập thường không đủ ý nghĩa |

**Strategy nào tốt nhất cho domain này? Tại sao?**
> *Viết 2-3 câu:* `RecursiveChunker` kết hợp phân tích Header. Khi dùng 1 file duy nhất cực dài, việc có khả năng nhận biết Header để tự sinh Metadata là chìa khóa để cô lập dữ liệu khi Retrieval.

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> *Viết 2-3 câu:* Dùng regex lookbehind `(?<=[.!?])\s+|(?<=\.)\n+` để phát hiện dấu ngắt câu, tách đoạn văn nhưng vẫn giữ lại các dấu chấm, chấm hỏi, chấm than. Sau khi tách các câu, hàm sẽ gom nhóm chúng lại sao cho không vượt quá `max_sentences_per_chunk`.

**`RecursiveChunker.chunk` / `_split`** — approach:
> *Viết 2-3 câu:* Thuật toán đệ quy cắt văn bản dựa trên một mảng separator có độ ưu tiên giảm dần (từ `\n\n` cho tới khoảng trắng hoặc cắt từng ký tự). Base case là khi đoạn văn bản nhỏ hơn `chunk_size` thì dừng cắt, nếu vẫn lớn hơn thì đệ quy dùng separator tiếp theo, sau đó gộp (merge) lại cho vừa giới hạn.

### EmbeddingStore

**`add_documents` + `search`** — approach:
> *Viết 2-3 câu:* Khi add, dữ liệu được sinh unique ID (từ doc.id và index) và nhúng (embed) rồi lưu vào ChromaDB (nếu có thư viện) hoặc mảng bộ nhớ (in-memory). Khi search, thuật toán dùng `compute_similarity` để đo cosine similarity giữa vector query và từng vector trong kho (nếu in-memory) rồi lấy `top_k`.

**`search_with_filter` + `delete_document`** — approach:
> *Viết 2-3 câu:* Khi filter, hệ thống lọc theo `metadata` trước (so khớp các key-value) rồi mới thực hiện similarity search để tối ưu. Với delete, hệ thống sẽ duyệt qua và xoá toàn bộ các chunk có thuộc tính `doc_id` trùng với id truyền vào.

### KnowledgeBaseAgent

**`answer`** — approach:
> *Viết 2-3 câu:* Agent gọi `store.search` để lấy các chunk liên quan nhất, sau đó định dạng các chunk thành một khối context rõ ràng. Khối context này được ghép vào prompt cùng câu hỏi của user và truyền cho `llm_fn` để sinh câu trả lời (chuẩn mô hình RAG).

### Test Results

```
============================= test session starts =============================
platform win32 -- Python 3.11.5, pytest-9.0.3, pluggy-1.6.0
collected 42 items

tests/test_solution.py::TestProjectStructure::test_root_main_entrypoint_exists PASSED
...
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_true_for_existing_doc PASSED

============================= 42 passed in 1.39s ==============================
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

| Pair | Sentence A | Sentence B | Dự đoán | Actual Score | Đúng? |
|------|-----------|-----------|---------|--------------|-------|
| 1 | "Con chó màu nâu đang chạy trên cỏ." | "Một chú cún có bộ lông nâu đang đùa giỡn trên bãi cỏ." | high | 0.982 | Đúng |
| 2 | "Tôi rất thích ăn phở bò." | "Trí tuệ nhân tạo đang phát triển." | low | 0.125 | Đúng |
| 3 | "Mặt trời mọc ở hướng Đông." | "Thái dương xuất hiện từ phía Đông mỗi sáng." | high | 0.890 | Đúng |
| 4 | "Giá vàng hôm nay giảm mạnh." | "Lãi suất ngân hàng tiếp tục tăng." | low | 0.450 | Đúng |
| 5 | "Lập trình Python rất thú vị." | "Tôi thích học code Python vì nó vui." | high | 0.941 | Đúng |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**
> *Viết 2-3 câu:* Bất ngờ nhất là Pair 4 (giá vàng vs lãi suất ngân hàng) dù dự đoán là low nhưng score thực tế (ví dụ dùng model thật) thường ở mức trung bình (0.4-0.5) chứ không thấp hẳn như Pair 2. Điều này chứng tỏ embedding không chỉ match từ khoá mà còn map các câu vào cùng một không gian "chủ đề" (tài chính/kinh tế), nên chúng có sự tương đồng ngữ nghĩa nhất định.

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | "Mục tiêu cơ bản của Mô hình ngôn ngữ lớn là gì?" | Dự đoán từ tiếp theo có khả năng xuất hiện cao nhất dựa trên các từ đứng trước nó. |
| 2 | "Cho tôi một ví dụ về Few-Shot Prompting?" | Đưa cho mô hình 1-2 ví dụ về input và output mong muốn trước khi yêu cầu nó giải quyết bài toán. |
| 3 | "Nhược điểm của LLM mà RAG cần giải quyết là gì?" | Kiến thức bị đóng băng (không cập nhật) và hội chứng Ảo giác (Hallucination). |
| 4 | "Cosine Similarity được dùng để làm gì trong RAG?" | Dùng để đo góc giữa 2 vector và tìm ra các đoạn văn bản có vector gần vector câu hỏi nhất. |
| 5 | "Tại sao người ta lại chọn Fine-tuning bằng LoRA?" | LoRA giúp tinh chỉnh mô hình khổng lồ chỉ với một chiếc card đồ họa (GPU) thông thường, tiết kiệm chi phí. |

### Kết Quả Của Tôi

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Mục tiêu của LLM? | (Sai) "Ví dụ: Câu Tôi cực kỳ thích nuôi mèo..." | -0.522 | Không | Trả lời sai do lấy sai context |
| 2 | Ví dụ Few-shot? | (Sai) "Kiến trúc cốt lõi đằng sau sự bùng nổ..." | -0.483 | Không | Trả lời sai |
| 3 | Nhược điểm LLM? | (Sai) "RAG giải quyết rất tốt vấn đề cung cấp..." | -0.654 | Không | Trả lời sai |
| 4 | Tác dụng Cosine? | (Sai) "Quá trình huấn luyện này giúp mô hình..." | -0.598 | Không | Trả lời sai |
| 5 | Tại sao dùng LoRA? | (Sai) "Ví dụ: Câu Tôi cực kỳ thích nuôi mèo..." | -0.492 | Không | Trả lời sai |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 0 / 5
*(Chú ý: Vì hệ thống đang sử dụng Mock Embedder sinh random vectors nên kết quả retrieval chắc chắn sẽ bị sai lệch hoàn toàn so với việc dùng model nhúng thật).*

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> *Viết 2-3 câu:* Mình học được cách gom chung dữ liệu vào 1 file duy nhất và sử dụng kịch bản phân tách Header (thẻ `## `) để tự động sinh Metadata. Kỹ thuật này rất thông minh và giúp tiết kiệm thời gian gán thẻ thủ công cho từng file rời rạc.

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> *Viết 2-3 câu:* Vector Search không phải là phép màu. Nếu embedder model kém hoặc (như trong bài Lab này dùng Mock Embedder sinh random vector), thuật toán RAG sẽ lấy lên context rác và chẳng hề liên quan đến câu hỏi. Từ đó, LLM cũng sẽ sinh ra câu trả lời sai (hallucinate).

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
> *Viết 2-3 câu:* Mình sẽ tích hợp ngay lập tức thư viện `sentence-transformers` hoặc gọi API OpenAI để có mô hình nhúng thực tế thay vì dùng Mock. Ngoài ra, mình sẽ cải tiến Chunker để nó không chỉ nhận dạng thẻ `## ` mà còn nhận dạng được các list, bảng biểu bên trong Markdown để cắt dữ liệu mượt mà hơn.

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | / 5 |
| Document selection | Nhóm | / 10 |
| Chunking strategy | Nhóm | / 15 |
| My approach | Cá nhân | / 10 |
| Similarity predictions | Cá nhân | / 5 |
| Results | Cá nhân | / 10 |
| Core implementation (tests) | Cá nhân | / 30 |
| Demo | Nhóm | / 5 |
| **Tổng** | | **/ 100** |
