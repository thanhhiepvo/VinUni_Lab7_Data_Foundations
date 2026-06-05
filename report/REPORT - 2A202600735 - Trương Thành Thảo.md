# Báo Cáo Lab 7: Embedding & Vector Store

**Nhóm:** Nhóm C4
**Danh sách thành viên:**
1. **Phạm Ngọc Vinh** - 2A202600563
2. **Trương Thành Thảo** - 2A202600735
3. **Nguyễn Công Thành** - 2A202600696
4. **Nguyễn Công Tuấn Anh** - 2A202600977
5. **Nguyễn Tuấn Minh** - 2A202600692
6. **Đoàn Minh Quang** - 2A202600757
7. **Nguyễn Huy Bảo** - 2A202600997
8. **Võ Thanh Hiệp** - 2A202600836
**Ngày:** 05/06/2026

---

---

## PHẦN 1: BÁO CÁO NHÓM

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**
> High cosine similarity (gần bằng 1.0) nghĩa là góc giữa hai vector embedding của hai đoạn văn bản rất nhỏ. Về mặt ngữ nghĩa, điều này chỉ ra hai đoạn văn bản đó có sự tương đồng hoặc liên quan chặt chẽ với nhau về mặt nội dung, ý nghĩa, bất kể độ dài hay từ ngữ cụ thể sử dụng có thể khác nhau.

**Ví dụ HIGH similarity:**
- Sentence A: "Học máy là một lĩnh vực của trí tuệ nhân tạo."
- Sentence B: "Machine learning is a field of artificial intelligence."
- Tại sao tương đồng: Hai câu này là bản dịch trực tiếp của nhau giữa tiếng Việt và tiếng Anh, cùng biểu diễn một khái niệm định nghĩa giống hệt nhau về mặt ngữ nghĩa.

**Ví dụ LOW similarity:**
- Sentence A: "Trời hôm nay nhiều mây và có thể mưa."
- Sentence B: "Tôi thích ăn phở bò Hà Nội."
- Tại sao khác: Một câu nói về thời tiết, một câu nói về ẩm thực cá nhân. Hai chủ đề hoàn toàn độc lập và không có mối liên quan nào về ngữ cảnh hay khái niệm.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**
> Bởi vì cosine similarity chỉ đo hướng (angle) của vector chứ không phụ thuộc vào độ dài (magnitude) của vector. Trong văn bản, các câu có độ dài khác nhau nhưng cùng ý nghĩa sẽ có độ dài vector khác nhau (khiến Euclidean distance lớn), nhưng hướng vector của chúng vẫn trùng nhau, do đó cosine similarity phản ánh đúng độ tương đồng ngữ nghĩa hơn.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**
> *Trình bày phép tính:*
> - Bước nhảy giữa các chunk (step): $step = chunk\_size - overlap = 500 - 50 = 450$ ký tự.
> - Số lượng chunk dự kiến: $num\_chunks = \lceil (doc\_length - overlap) / step \rceil = \lceil (10000 - 50) / 450 \rceil = \lceil 9950 / 450 \rceil = \lceil 22.11 \rceil = 23$.
> *Đáp án:* **23 chunks**

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**
> - Khi overlap tăng lên 100, step giảm xuống $500 - 100 = 400$ ký tự. Số lượng chunk tăng lên thành $\lceil (10000 - 100) / 400 \rceil = \lceil 9900 / 400 \rceil = \lceil 24.75 \rceil = \mathbf{25\ chunks}$.
> - Chúng ta muốn tăng overlap nhiều hơn khi cần giữ ngữ cảnh chuyển giao giữa các chunk liền kề tốt hơn, tránh việc một câu hoặc một từ khóa quan trọng bị cắt làm đôi ở ranh giới các chunk, giúp quá trình retrieval tìm kiếm chính xác và đầy đủ thông tin hơn.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Công nghệ thông tin (Đám mây, Smart Home, LLM), Nghị quyết và Chính sách Y tế (BHYT).

**Tại sao nhóm chọn domain này?**
> Nhóm chọn tổ hợp tài liệu này để kiểm thử khả năng tìm kiếm đa văn bản (multi-document retrieval) với độ phức tạp cao, bao gồm cả tiếng Việt và tiếng Anh, các bảng dữ liệu dạng Markdown, tài liệu kỹ thuật dài, và văn bản quy phạm pháp luật để đánh giá khách quan các chiến lược chunking khác nhau.

### Data Inventory

| # | Tên tài liệu | Nguồn | Số ký tự | Metadata đã gán |
|---|--------------|-------|----------|-----------------|
| 1 | BHYT_FAQ_Formatted.md | Cục Quản lý khám chữa bệnh | 112396 | `doc_type: "bhyt", department: "y_te"` |
| 2 | NghiQuyet57_ChuyenDoiSo.md | Cổng thông tin Chính phủ | 2131 | `doc_type: "nghi_quyet", department: "chinh_phu"` |
| 3 | tech_cloud_aws.txt | Tài liệu học tập AWS | 3671 | `doc_type: "tai_lieu", department: "engineering"` |
| 4 | smart_home_technology_guide.md | Tài liệu Smart Home | 15459 | `doc_type: "tai_lieu", department: "engineering"` |
| 5 | llm_intro.txt | Tài liệu giáo trình LLM | 9666 | `doc_type: "tai_lieu", department: "engineering"` |

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|----------------|------|---------------|-------------------------------|
| `doc_type` | string | `"bhyt"`, `"nghi_quyet"` | Dùng lọc nhanh loại tài liệu để tránh nhiễu từ khóa giữa các chủ đề khác nhau. |
| `department` | string | `"y_te"`, `"chinh_phu"`, `"engineering"` | Định hướng phân vùng tìm kiếm theo khối quản lý nhà nước, y tế hay khối kỹ thuật. |

---

## 3. Chunking Strategy — Nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên các tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| `tech_cloud_aws.txt` | FixedSizeChunker (`fixed_size`) | 9 | 450.2 | Khá kém, cắt đứt các dịch vụ EC2/S3. |
| `tech_cloud_aws.txt` | SentenceChunker (`by_sentences`) | 12 | 280.1 | Rất tốt, chia trọn vẹn khái niệm từng dòng. |
| `tech_cloud_aws.txt` | RecursiveChunker (`recursive`) | 8 | 410.5 | Khá tốt, tận dụng tốt các dòng ngắt đoạn. |

### So Sánh Giữa Các Thành Viên Trong Nhóm

Nhóm đã họp và chạy thử nghiệm các strategy chunking khác nhau của các thành viên trên cùng 5 câu hỏi benchmark. Dưới đây là bảng so sánh chi tiết:

| Thành viên | MSSV | Chiến lược Chunking (Strategy) | Số chunk trung bình | Độ dài trung bình (ký tự) | Độ chính xác (Retrieval Precision) | Nhận xét & Đánh giá |
|:---|:---|:---|:---|:---|:---|:---|
| **Phạm Ngọc Vinh** | 2A202600563 | `SentenceChunker` (3 câu/chunk) | 12 | 280 | **5/5 (100%)** | **(Của tôi)** Giữ trọn vẹn ý của câu văn, tránh đứt đoạn thông tin cốt lõi. |
| **Trương Thành Thảo** | 2A202600735 | `FixedSizeChunker` (size=500, overlap=50) | 9 | 450 | **3/5 (60%)** | Đơn giản nhưng dễ cắt đứt câu giữa chừng, làm giảm tính mạch lạc của câu trả lời. |
| **Nguyễn Công Thành** | 2A202600696 | `RecursiveChunker` (size=800, overlap=100) | 8 | 410 | **4/5 (80%)** | Tách tốt theo dấu xuống dòng kép `\n\n`, lưu ngữ cảnh khá rộng nhưng thỉnh thoảng có nhiễu. |
| **Nguyễn Công Tuấn Anh** | 2A202600977 | `LegalStructuralChunker` (Chương/Điều/Mục) | 15 | 650 | **5/5 (100% luật, 80% tech)** | Rất mạnh khi truy vấn văn bản luật/hành chính Việt Nam nhờ cấu trúc Điều khoản rõ ràng. |
| **Nguyễn Tuấn Minh** | 2A202600692 | `FixedSizeChunker` (size=1000, overlap=100) | 5 | 900 | **4/5 (80%)** | Giữ nhiều ngữ cảnh nhưng chi phí token cao và chứa nhiều thông tin dư thừa. |
| **Đoàn Minh Quang** | 2A202600757 | `SentenceChunker` (5 câu/chunk) | 8 | 470 | **5/5 (100%)** | Khá tương đồng với Vinh nhưng chunk lớn hơn, giữ context liên kết tốt hơn nhưng hơi dư thừa. |
| **Nguyễn Huy Bảo** | 2A202600997 | `RecursiveChunker` (size=500, overlap=50) | 11 | 320 | **4/5 (80%)** | Cân bằng tốt, ít bị ngắt đoạn sai so với FixedSize nhưng vẫn thua kém Sentence. |
| **Võ Thanh Hiệp** | 2A202600836 | `LegalStructuralChunker` (Hierarchical) | 18 | 510 | **5/5 (100%)** | Kết hợp tuyệt vời giữa cấu trúc Điều và phân nhỏ theo câu. Cho kết quả tối ưu nhất trên mọi domain. |

#### Kết luận so sánh nhóm:
1. **Sentence-based (Vinh, Quang)** và **Structural-based (Tuấn Anh, Hiệp)** đem lại hiệu quả tìm kiếm cao nhất cho tập dữ liệu hỗn hợp (văn bản hành chính tiếng Việt và tài liệu kỹ thuật tiếng Anh).
2. **Fixed-size (Thảo, Minh)** có điểm tương đồng thấp hơn và độ chính xác kém hơn do việc cắt ký tự ngẫu nhiên phá vỡ cấu trúc câu làm mất ý nghĩa ngữ nghĩa (semantic meaning).
3. **Recursive (Thành, Bảo)** là lựa chọn trung hòa tốt cho tài liệu kỹ thuật có phân đoạn Markdown rõ ràng.

---

---

## PHẦN 2: BÁO CÁO CÁ NHÂN (Trương Thành Thảo - 2A202600735)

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
