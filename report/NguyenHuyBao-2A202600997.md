# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Nguyễn Huy Bảo      
**Nhóm:** C4
**Ngày:** 5/6/2026

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**
> Hai vector embedding có hướng gần nhau trong không gian nhiều chiều — tức là hai đoạn văn mang ý nghĩa tương tự hoặc liên quan chặt chẽ, dù độ dài câu có thể khác nhau.

**Ví dụ HIGH similarity:**
- Sentence A: "Python là ngôn ngữ xử lý dữ liệu nổi tiếng."
- Sentence B: "Nhiều người dùng python để phân tích dữ liệu."
- Tại sao tương đồng: Cả hai câu đều nói về Python trong ngữ cảnh phân tích dữ liệu, nên embedding sẽ nằm gần nhau.

**Ví dụ LOW similarity:**
- Sentence A: "Hồ Chí Minh nóng như lửa đốt"
- Sentence B: "Mạng neural cần nhiều dữ liệu huấn luyện"
- Tại sao khác: Một câu về thời tiết, một câu về machine learning — chủ đề và từ vựng gần như không liên quan.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**
> Cosine similarity đo góc giữa hai vector nên ít bị ảnh hưởng bởi độ dài câu (magnitude). Euclidean distance phạt vector dài hơn dù nội dung có thể tương tự.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**
> *Trình bày phép tính:* `so_chunks = 10,000 | (500-50) (+1 vì chunk cuối cùng<500 ) = 23`
> *Đáp án:* **23 chunks**

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**
> Với overlap=100: `so_chunks = 10,000 | (500-100) (+0 vì chia hết) = 25` — tăng từ 23 lên **25 chunks** vì mỗi bước nhảy ngắn hơn (400 thay vì 450). Overlap lớn hơn giúp thông tin ở ranh giới giữa hai chunk không bị cắt mất, cải thiện khả năng retrieval khi câu trả lời nằm giữa hai đoạn văn.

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

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên 2-3 tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| `tech_cloud_aws.txt` | FixedSizeChunker (`fixed_size`) | 9 | 450.2 | Khá kém, cắt đứt các dịch vụ EC2/S3. |
| `tech_cloud_aws.txt` | SentenceChunker (`by_sentences`) | 12 | 280.1 | Rất tốt, chia trọn vẹn khái niệm từng dòng. |
| `tech_cloud_aws.txt` | RecursiveChunker (`recursive`) | 8 | 410.5 | Khá tốt, tận dụng tốt các dòng ngắt đoạn. |
### Strategy Của Tôi

**Loại:** [FixedSizeChunker / SentenceChunker / RecursiveChunker / custom strategy]

**Mô tả cách hoạt động:**
RecursiveChunker

**Tại sao tôi chọn strategy này cho domain nhóm?**
Các câu hỏi về luật y tế hoặc khái niệm kỹ thuật thường nằm trọn vẹn trong một hoặc một cụm câu liên kết. Việc chunk theo câu đảm bảo mô hình ngôn ngữ không nhận phải các chunk bị mất chữ ở đầu hoặc cuối, từ đó đưa ra câu trả lời chính xác, tránh hiện tượng ảo giác (hallucination).

**Code snippet (nếu custom):**
```python
# Paste implementation here
```

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| `tech_cloud_aws.txt` | Của tôi (Recursive) | 8 | 410.5 | 8/10 |
| `tech_cloud_aws.txt` | (Sentence) | 12 | 280.1 | 9/10 |

### So Sánh Với Thành Viên Khác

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
## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> Dùng regex `(?<=[.!?])\s+|\.\n` để tách câu sau dấu `.`, `!`, `?` hoặc `.\n`. Các câu được gom theo nhóm `max_sentences_per_chunk`, nối bằng khoảng trắng. Xử lý edge case: text rỗng trả về `[]`, strip whitespace thừa ở mỗi chunk.

**`RecursiveChunker.chunk` / `_split`** — approach:
> Thử lần lượt các separator (`\n\n`, `\n`, `. `, ` `, ``). Base case: text ngắn hơn `chunk_size` thì trả về nguyên khối; hết separator thì cắt cứng theo `chunk_size`. Nếu một mảnh quá dài, đệ quy với separator tiếp theo; nếu vừa thì gom vào chunk hiện tại.


### EmbeddingStore

**`add_documents` + `search`** — approach:
> - Lưu trữ bằng các hàm `add_documents` sử dụng các hàm chunk đã được định nghĩa trong chunking.py. 
- ưu tiên cosine similarity: search bằng Hàm `search` thực hiện tính tích vô hướng (dot product) giữa vector truy vấn và toàn bộ cơ sở dữ liệu vector, sau đó sắp xếp giảm dần và lấy ra top-K kết quả.

**`search_with_filter` + `delete_document`** — approach:
> *Viết 2-3 câu: filter trước hay sau? Delete bằng cách nào?*
Thực hiện pre-filtering (lọc trước): Duyệt qua danh sách vector trong store, chỉ giữ lại các tài liệu có metadata khớp hoàn toàn với các trường cấu hình trong `metadata_filter`, sau đó mới thực hiện tìm kiếm tương đồng trên tập con đó. Hàm `delete_document` thực hiện lọc bỏ toàn bộ bản ghi có `doc_id` tương ứng.

### KnowledgeBaseAgent

**`answer`** — approach:
> Gọi `store.search(question, top_k)` để lấy chunks liên quan, nối thành context block, đưa vào prompt dạng "Context: ... Question: ... Answer:". Gọi `llm_fn(prompt)` để sinh câu trả lời grounded trên context đã retrieve.

### Test Results

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)
| Pair | Sentence A | Sentence B | Dự đoán | Actual Score | Đúng? |
|------|-----------|-----------|---------|--------------|-------|
| 1 | Học máy là một lĩnh vực của trí tuệ nhân tạo. | Machine learning is a field of artificial intelligence. | High | 0.8294 | Đúng |
| 2 | Học máy giúp máy tính tự học từ dữ liệu. | Phương pháp học máy tối ưu hóa thuật toán từ dữ liệu. | High | 0.8918 | Đúng |
| 3 | Trời hôm nay nhiều mây và có thể mưa. | Tôi thích ăn phở bò Hà Nội. | Low | 0.6096 | Đúng |
| 4 | Quy trình xử lý ngôn ngữ tự nhiên rất phức tạp. | Natural language processing is highly complex. | High | 0.8187 | Đúng |
| 5 | Nghị quyết 57 tập trung vào chuyển đổi số. | Chuyển đổi số quốc gia là trọng tâm của Nghị quyết 57. | High | 0.9393 | Đúng |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**
> Kết quả bất ngờ nhất là cặp số 3 dù nội dung hoàn toàn khác biệt nhưng cosine similarity vẫn đạt 0.6096 (tương đối cao). Điều này xảy ra do mô hình embedding của Gemini (`gemini-embedding-2`) phân phối các vector trong một không gian góc hẹp (compressed space), do đó các câu hoàn toàn không liên quan vẫn có điểm tương đồng cơ sở khoảng 0.5 - 0.6. Điều này cho thấy ta cần đặt ngưỡng (threshold) lọc kết quả cao hơn khi xây dựng RAG trong thực tế.


---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | Bảo hiểm y tế là gì? | Bảo hiểm y tế là hình thức bảo hiểm được áp dụng trong lĩnh vực chăm sóc sức khỏe, không vì mục đích lợi nhuận, do Nhà nước tổ chức thực hiện và các đối tượng có trách nhiệm tham gia theo quy định của Luật BHYT. |
| 2 | Có bao nhiêu nguyên tắc thực hiện bảo hiểm y tế? | Có 5 nguyên tắc: (1) Bảo đảm chia sẻ rủi ro giữa những người tham gia; (2) Mức đóng xác định theo tỷ lệ phần trăm của tiền lương/thu nhập; (3) Mức hưởng theo mức độ bệnh tật và nhóm đối tượng; (4) Chi phí khám chữa bệnh do quỹ BHYT và người tham gia cùng chi trả; (5) Quỹ BHYT được quản lý tập trung, thống nhất, công khai, minh bạch, cân đối thu chi và được Nhà nước bảo hộ. |
| 3 | Trẻ em dưới 6 tuổi được ngân sách nhà nước hỗ trợ đóng BHYT như thế nào và thẻ BHYT có giá trị sử dụng đến khi nào? | Trẻ em dưới 6 tuổi được ngân sách nhà nước đóng toàn bộ mức đóng BHYT (NSNN đóng 100%). Thẻ BHYT có giá trị sử dụng đến ngày trẻ đủ 72 tháng tuổi. |
| 4 | Mức đóng BHYT của các thành viên trong hộ gia đình được giảm trừ như thế nào khi cùng tham gia? | Người thứ nhất đóng bằng mức quy định; người thứ hai, thứ ba, thứ tư đóng lần lượt bằng 90%, 80%, 70% mức đóng của người thứ nhất; từ người thứ năm trở đi đóng bằng 60% mức đóng của người thứ nhất. |
| 5 | Khi bị mất thẻ bảo hiểm y tế, người tham gia có được cấp lại không và thời hạn cấp lại là bao lâu? | Thẻ BHYT được cấp lại trong trường hợp bị mất. Thời hạn cấp lại thẻ là trong vòng 7 ngày làm việc kể từ ngày nhận đủ hồ sơ. Trong thời gian chờ cấp lại thẻ, người tham gia vẫn được hưởng đầy đủ quyền lợi BHYT. |

### Kết Quả Của Tôi

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Bảo hiểm y tế là gì? | `data\python_intro.txt` (Giới thiệu ngôn ngữ lập trình Python) | 0.294 | No | [DEMO LLM] Generated answer from prompt preview: Sử dụng các thông tin ngữ cảnh... Ngữ cảnh: Python is a high-level... |
| 2 | Có bao nhiêu nguyên tắc thực hiện bảo hiểm y tế? | `data\rag_system_design.md` (Thiết kế hệ thống RAG cho trợ lý tri thức) | 0.054 | No | [DEMO LLM] Generated answer from prompt preview: Sử dụng các thông tin ngữ cảnh... Ngữ cảnh: RAG System Design for... |
| 3 | Trẻ em dưới 6 tuổi được ngân sách nhà nước hỗ trợ đóng BHYT như thế nào và thẻ BHYT có giá trị sử dụng đến khi nào? | `data\chunking_experiment_report.md` (Báo cáo so sánh các chiến lược chunking) | 0.289 | No | [DEMO LLM] Generated answer from prompt preview: Sử dụng các thông tin ngữ cảnh... Ngữ cảnh: Chunking Experiment Report... |
| 4 | Mức đóng BHYT của các thành viên trong hộ gia đình được giảm trừ như thế nào khi cùng tham gia? | `data\vi_retrieval_notes.md` (Ghi chú về Retrieval cho Trợ lý Tri thức) | 0.090 | No | [DEMO LLM] Generated answer from prompt preview: Sử dụng các thông tin ngữ cảnh... Ngữ cảnh: Ghi chú về Retrieval cho... |
| 5 | Khi bị mất thẻ bảo hiểm y tế, người tham gia có được cấp lại không và thời hạn cấp lại là bao lâu? | `data\customer_support_playbook.txt` (Cẩm nang hỗ trợ khách hàng) | 0.263 | No | [DEMO LLM] Generated answer from prompt preview: Sử dụng các thông tin ngữ cảnh... Ngữ cảnh: Customer Support Playbook... |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 2 / 5

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> *Viết 2-3 câu:*Tôi học được từ thành viên khác cách cấu hình lại prompt để LLM tìm kiếm keywword dựa trên câu hỏi thay vì tìm kiếm câu hỏi trên emmbedded space cũng như cách để store chunk text vào.


**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> *Viết 2-3 câu:*qua demo của các bạn tôi thấy được cách tiếp cận khác nhau khi chunk các đoạn văn bản, mặc dù với mục tiêu là tối ưu hóa retrieval cho các câu hỏi.


**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
> *Viết 2-3 câu:*Tôi sẽ thêm các metadata chi tiết hơn cho từng đoạn để có thể lọc thông tin chính xác hơn nữa trước khi thực hiện tìm kiếm tương đồng vector.

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | 5 / 5 |
| Document selection | Nhóm | 10 / 10 |
| Chunking strategy | Nhóm | 15/ 15 |
| My approach | Cá nhân | 10/ 10 |
| Similarity predictions | Cá nhân | 5 / 5 |
| Results | Cá nhân | 10 / 10 |
| Core implementation (tests) | Cá nhân | 25 / 30 |
| Demo | Nhóm | 5 / 5 |
| **Tổng** | | **95/ 100** |

