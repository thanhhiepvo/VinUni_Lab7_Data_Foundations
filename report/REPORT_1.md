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

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên các tài liệu:

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| `tech_cloud_aws.txt` | FixedSizeChunker (`fixed_size`) | 9 | 450.2 | Khá kém, cắt đứt các dịch vụ EC2/S3. |
| `tech_cloud_aws.txt` | SentenceChunker (`by_sentences`) | 12 | 280.1 | Rất tốt, chia trọn vẹn khái niệm từng dòng. |
| `tech_cloud_aws.txt` | RecursiveChunker (`recursive`) | 8 | 410.5 | Khá tốt, tận dụng tốt các dòng ngắt đoạn. |

### Strategy Của Tôi

**Loại:** `SentenceChunker` (max_sentences_per_chunk=3)

**Mô tả cách hoạt động:**
> Bộ tách chunk hoạt động bằng cách sử dụng biểu thức chính quy (regular expression) để xác định ranh giới câu thông qua các ký tự kết thúc như `. `, `! `, `? ` hoặc `.\n`. Sau khi trích xuất danh sách câu và loại bỏ khoảng trắng thừa, các câu được gom lại thành nhóm tối đa 3 câu để tạo thành một chunk độc lập.

**Tại sao tôi chọn strategy này cho domain nhóm?**
> Các câu hỏi về luật y tế hoặc khái niệm kỹ thuật thường nằm trọn vẹn trong một hoặc một cụm câu liên kết. Việc chunk theo câu đảm bảo mô hình ngôn ngữ không nhận phải các chunk bị mất chữ ở đầu hoặc cuối, từ đó đưa ra câu trả lời chính xác, tránh hiện tượng ảo giác (hallucination).

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| `tech_cloud_aws.txt` | best baseline (Recursive) | 8 | 410.5 | 8/10 |
| `tech_cloud_aws.txt` | **của tôi** (Sentence) | 12 | 280.1 | 9/10 |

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

## 4. My Approach — Cá nhân (10 điểm)

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> Sử dụng regex lookbehind `(?<=[.!?])(?:\s|\n)` để tách câu dựa trên dấu chấm, hỏi chấm, chấm than và ngắt dòng mà không làm mất ký tự kết thúc đó. Sau đó gom nhóm tối đa `max_sentences_per_chunk` câu lại bằng hàm `" ".join(group)`.

**`RecursiveChunker.chunk` / `_split`** — approach:
> Triển khai thuật toán đệ quy duyệt qua danh sách các separator ưu tiên là `["\n\n", "\n", ". ", " ", ""]`. Nếu đoạn văn bản lớn hơn `chunk_size`, nó sẽ được split bằng separator hiện tại, sau đó đệ quy xử lý các phần tử con bằng các separator tiếp theo cho đến khi kích thước nhỏ hơn giới hạn hoặc hết separator (thực hiện split theo ký tự).

### EmbeddingStore

**`add_documents` + `search`** — approach:
> Hỗ trợ song song hai cơ chế lưu trữ: In-memory (lưu danh sách dict chứa ID, content, embedding và metadata) và ChromaDB (sử dụng thư viện ChromaDB cục bộ). Hàm `search` thực hiện tính tích vô hướng (dot product) giữa vector truy vấn và toàn bộ cơ sở dữ liệu vector, sau đó sắp xếp giảm dần và lấy ra top-K kết quả.

**`search_with_filter` + `delete_document`** — approach:
> Thực hiện pre-filtering (lọc trước): Duyệt qua danh sách vector trong store, chỉ giữ lại các tài liệu có metadata khớp hoàn toàn với các trường cấu hình trong `metadata_filter`, sau đó mới thực hiện tìm kiếm tương đồng trên tập con đó. Hàm `delete_document` thực hiện lọc bỏ toàn bộ bản ghi có `doc_id` tương ứng.

### KnowledgeBaseAgent

**`answer`** — approach:
> Lấy ra top-K chunk liên quan nhất từ `store.search()`. Sau đó định dạng và inject toàn bộ nội dung các chunk này kèm nguồn của chúng vào một System Prompt có cấu trúc nghiêm ngặt (ép LLM chỉ được trả lời dựa trên ngữ cảnh). Cuối cùng gọi hàm `llm_fn` (Gemini Flash Lite) để nhận câu trả lời.

### Test Results

```
============================== 42 passed in 0.04s ==============================
```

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

### Benchmark Queries & Gold Answers (nhóm thống nhất)

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | Mục tiêu tỷ lệ đóng góp của kinh tế số vào GDP đến năm 2030 theo Nghị quyết 57 là bao nhiêu? | Chiếm tối thiểu 30% GDP. |
| 2 | Độ bền dữ liệu của dịch vụ Amazon S3 là bao nhiêu và nó hoạt động theo mô hình lưu trữ nào? | Độ bền 99.999999999% (11 số 9) và hoạt động theo mô hình lưu trữ đối tượng (Object Storage). |
| 3 | Những ưu điểm và nhược điểm của DIY platform (như Home Assistant) là gì? | Ưu điểm: Linh hoạt và kiểm soát cục bộ. Nhược điểm: Đường cong học tập dốc hơn. |
| 4 | Cơ chế Self-Attention trong kiến trúc Transformer giải quyết vấn đề gì của RNN/LSTM? | Giải quyết vấn đề xử lý tuần tự gây huấn luyện chậm và quên ngữ cảnh của các câu quá dài của RNN/LSTM bằng cách tính attention score song song. |
| 5 | Đối tượng nào được ngân sách nhà nước hỗ trợ một phần mức đóng BHYT và mức hỗ trợ cụ thể là bao nhiêu? | Hộ cận nghèo (tối thiểu 50%), HSSV cận nghèo (tối thiểu 50%), HSSV bình thường (tối thiểu 30%), hộ nông/lâm/ngư/diêm nghiệp trung bình (tối thiểu 30%). |

### Kết Quả Của Tôi

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Mục tiêu tỷ lệ đóng góp của kinh tế số vào GDP đến năm 2030 theo Nghị quyết 57 là bao nhiêu? | ## II. Mục tiêu đến năm 2030 - Nâng cao tiềm lực khoa học công nghệ: Đưa Việt Nam vào nhóm 3 nước dẫn đầu khu vực... | 0.8252 | Yes | Theo Nghị quyết 57, mục tiêu kinh tế số đến năm 2030 là chiếm tối thiểu 30% GDP. |
| 2 | Độ bền dữ liệu của dịch vụ Amazon S3 là bao nhiêu và nó hoạt động theo mô hình lưu trữ nào? | - Amazon S3 (Simple Storage Service): Đây là dịch vụ lưu trữ đối tượng (Object Storage)... | 0.8062 | Yes | Độ bền dữ liệu của S3 là 99.999999999% và hoạt động theo mô hình Object Storage. |
| 3 | Những ưu điểm và nhược điểm của DIY platform (như Home Assistant) là gì? | \| Hub Type \| Examples \| Strengths \| Weaknesses \| ... \| DIY platform \| Home Assistant, OpenHAB \| Flexibility, local control \| Steeper learning curve \| | 0.7303 | Yes | Ưu điểm là tính linh hoạt và local control; nhược điểm là steeper learning curve. |
| 4 | Cơ chế Self-Attention trong kiến trúc Transformer giải quyết vấn đề gì của RNN/LSTM? | ## Kiến trúc Transformer và Self-Attention ... cơ chế Self-Attention ... | 0.8143 | Yes | Giải quyết tốc độ huấn luyện chậm và quên ngữ cảnh của RNN/LSTM bằng cách xử lý song song. |
| 5 | Đối tượng nào được ngân sách nhà nước hỗ trợ một phần mức đóng BHYT và mức hỗ trợ cụ thể là bao nhiêu? | ### Câu hỏi 18: Các đối tượng được NSNN hỗ trợ một phần mức đóng BHYT gồm những đối tượng nào, mứ... | 0.8037 | Yes | NSNN hỗ trợ 50% cho hộ cận nghèo & HSSV cận nghèo, 30% cho HSSV bình thường & hộ nông/lâm/ngư nghiệp trung bình. |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 5 / 5

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> Tôi học được từ thành viên khác cách cấu hình overlap động dựa trên mật độ dấu câu, giúp các chunk giữ được tính liên kết ngữ cảnh chặt chẽ hơn.

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> Tôi học được kỹ thuật "Parent Document Retriever" của một nhóm khác, giúp tìm kiếm các chunk nhỏ nhưng trả về nguyên đoạn văn lớn cho LLM trả lời, giúp tăng chất lượng câu trả lời rõ rệt.

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
> Tôi sẽ thêm nhiều metadata chi tiết hơn cho từng đoạn (ví dụ số thứ tự chương, điều khoản cụ thể) để có thể lọc thông tin chính xác hơn nữa trước khi thực hiện tìm kiếm tương đồng vector.

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | 5 / 5 |
| Document selection | Nhóm | 10 / 10 |
| Chunking strategy | Nhóm | 15 / 15 |
| My approach | Cá nhân | 10 / 10 |
| Similarity predictions | Cá nhân | 5 / 5 |
| Results | Cá nhân | 10 / 10 |
| Core implementation (tests) | Cá nhân | 30 / 30 |
| Demo | Nhóm | 5 / 5 |
| **Tổng** | | **100 / 100** |
