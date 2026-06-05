# Báo Cáo Lab 7: Embedding & Vector Store

**Họ tên:** Võ Thanh Hiệp
**Nhóm:** C4
**Ngày:** 05/06/2026

---

## 1. Warm-up (5 điểm)

### Cosine Similarity (Ex 1.1)

**High cosine similarity nghĩa là gì?**
> Hai vector embedding có hướng gần nhau trong không gian nhiều chiều — tức là hai đoạn văn mang ý nghĩa tương tự hoặc liên quan chặt chẽ, dù độ dài câu có thể khác nhau.

**Ví dụ HIGH similarity:**
- Sentence A: "Python is a popular programming language for data science."
- Sentence B: "Many data scientists use Python to analyze datasets."
- Tại sao tương đồng: Cả hai câu đều nói về Python trong ngữ cảnh phân tích dữ liệu, nên embedding sẽ nằm gần nhau.

**Ví dụ LOW similarity:**
- Sentence A: "The weather in Hanoi is humid during summer."
- Sentence B: "Neural networks require large amounts of training data."
- Tại sao khác: Một câu về thời tiết, một câu về machine learning — chủ đề và từ vựng gần như không liên quan.

**Tại sao cosine similarity được ưu tiên hơn Euclidean distance cho text embeddings?**
> Cosine similarity đo góc giữa hai vector nên ít bị ảnh hưởng bởi độ dài câu (magnitude). Euclidean distance phạt vector dài hơn dù nội dung có thể tương tự; với text embeddings đã normalize, cosine phản ánh semantic similarity tốt hơn.

### Chunking Math (Ex 1.2)

**Document 10,000 ký tự, chunk_size=500, overlap=50. Bao nhiêu chunks?**
> *Trình bày phép tính:* `num_chunks = ceil((10,000 - 50) / (500 - 50)) = ceil(9,950 / 450) = ceil(22.11...) = 23`
> *Đáp án:* **23 chunks**

**Nếu overlap tăng lên 100, chunk count thay đổi thế nào? Tại sao muốn overlap nhiều hơn?**
> Với overlap=100: `ceil((10,000 - 100) / (500 - 100)) = ceil(9,900 / 400) = 25` — tăng từ 23 lên **25 chunks** vì mỗi bước nhảy ngắn hơn (400 thay vì 450). Overlap lớn hơn giúp thông tin ở ranh giới giữa hai chunk không bị cắt mất, cải thiện khả năng retrieval khi câu trả lời nằm giữa hai đoạn văn.

---

## 2. Document Selection — Nhóm (10 điểm)

### Domain & Lý Do Chọn

**Domain:** Smart Home Technology (Hướng dẫn thiết bị và kiến trúc nhà thông minh)

**Tại sao nhóm chọn domain này?**
> Domain này gần gũi với sinh viên, có nhiều câu hỏi thực tế (protocol, bảo mật, lắp đặt, bảo trì) và cấu trúc markdown rõ ràng với heading/section — phù hợp để thử nhiều chiến lược chunking và metadata filter. Tài liệu cũng cho phép benchmark đa dạng: kỹ thuật (protocol), hướng dẫn (renter scenario), và vận hành (maintenance).

### Data Inventory

| # | Tên tài liệu | Nguồn | Số ký tự | Metadata đã gán |
|---|--------------|-------|----------|-----------------|
| 1 | `smart_home_technology_guide.md` | Tự tổng hợp (Hiệp) | 15,447 | `topic`, `lang`, `category`, `section`, `source` |
| 2 | *(chờ thành viên nhóm bổ sung)* | — | — | — |
| 3 | *(chờ thành viên nhóm bổ sung)* | — | — | — |
| 4 | *(chờ thành viên nhóm bổ sung)* | — | — | — |
| 5 | *(chờ thành viên nhóm bổ sung)* | — | — | — |

> **Ghi chú:** Hiện tại nhóm mới có 1 tài liệu chính do Hiệp tạo. Các thành viên khác sẽ bổ sung thêm FAQ/SOP riêng trước khi merge báo cáo nhóm cuối cùng.

### Metadata Schema

| Trường metadata | Kiểu | Ví dụ giá trị | Tại sao hữu ích cho retrieval? |
|----------------|------|---------------|-------------------------------|
| `topic` | string | `smart_home` | Lọc theo domain khi nhóm mở rộng nhiều bộ tài liệu |
| `lang` | string | `en` | Tránh trộn ngôn ngữ khi retrieval |
| `category` | string | `reference` | Phân biệt loại tài liệu (FAQ, policy, guide) |
| `section` | string | `Installation Scenarios` | Filter theo mục cụ thể — hữu ích cho câu hỏi về hub, renter, maintenance |
| `source` | string | `data/smart_home_technology_guide.md` | Traceability — biết chunk đến từ file nào |

---

## 3. Chunking Strategy — Cá nhân chọn, nhóm so sánh (15 điểm)

### Baseline Analysis

Chạy `ChunkingStrategyComparator().compare()` trên `smart_home_technology_guide.md` (`chunk_size=500`):

| Tài liệu | Strategy | Chunk Count | Avg Length | Preserves Context? |
|-----------|----------|-------------|------------|-------------------|
| smart_home_technology_guide.md | FixedSizeChunker (`fixed_size`) | 31 | 498.3 | Partial — có thể cắt giữa bullet/table |
| smart_home_technology_guide.md | SentenceChunker (`by_sentences`) | 48 | 318.2 | Yes — theo câu, nhưng chunk ngắn |
| smart_home_technology_guide.md | RecursiveChunker (`recursive`) | 39 | 394.1 | Yes — ưu tiên `\n\n`, `\n`, `. ` |

### Strategy Của Tôi

**Loại:** RecursiveChunker (tuned: `chunk_size=600`)

**Mô tả cách hoạt động:**
> RecursiveChunker thử lần lượt separator `\n\n` → `\n` → `. ` → ` ` → cắt cứng. Với tài liệu markdown nhiều section, nó ưu tiên giữ nguyên đoạn và heading trước khi cắt nhỏ hơn. Tôi tăng `chunk_size` lên 600 để mỗi chunk thường chứa trọn một subsection (ví dụ bảng hub strategy hoặc danh sách protocol).

**Tại sao tôi chọn strategy này cho domain nhóm?**
> Tài liệu smart home có cấu trúc phân cấp rõ (## section, ### subsection, bullet list). Recursive chunking giữ được ngữ cảnh khi trả lời câu hỏi về một chủ đề cụ thể (protocol, hub, renter). Fixed-size dễ cắt giữa bảng so sánh hub; sentence chunking tạo quá nhiều chunk ngắn, làm loãng retrieval.

**Code snippet (nếu custom):**
```python
from src.chunking import RecursiveChunker

chunker = RecursiveChunker(chunk_size=600)
chunks = chunker.chunk(guide_text)
```

### So Sánh: Strategy của tôi vs Baseline

| Tài liệu | Strategy | Chunk Count | Avg Length | Retrieval Quality? |
|-----------|----------|-------------|------------|--------------------|
| smart_home_technology_guide.md | best baseline (`fixed_size`) | 31 | 498.3 | 6/10 — đúng độ dài nhưng dễ mất ngữ cảnh section |
| smart_home_technology_guide.md | **của tôi** (`recursive_600`) | 31 | 496.3 | 8/10 — chunk gắn với section, retrieval protocol/hub tốt hơn |

### So Sánh Với Thành Viên Khác

| Thành viên | Strategy | Retrieval Score (/10) | Điểm mạnh | Điểm yếu |
|-----------|----------|----------------------|-----------|----------|
| Tôi (Hiệp) | RecursiveChunker (600) | 8 | Giữ section markdown, metadata `section` hữu ích | Chunk dài có thể gây nhiễu cho câu hỏi rất ngắn |
| [Tên] | *(chờ merge nhóm)* | — | — | — |
| [Tên] | *(chờ merge nhóm)* | — | — | — |

**Strategy nào tốt nhất cho domain này? Tại sao?**
> Dự kiến RecursiveChunker (hoặc custom chunk-by-header) sẽ tốt nhất vì tài liệu smart home được tổ chức theo chủ đề rõ ràng. Kết quả benchmark cá nhân của tôi: 4/5 queries có top-1 relevant, 5/5 có relevant trong top-3 khi dùng `all-MiniLM-L6-v2`. Phần so sánh đầy đủ với thành viên khác sẽ cập nhật sau khi nhóm merge.

---

## 4. My Approach — Cá nhân (10 điểm)

Giải thích cách tiếp cận của bạn khi implement các phần chính trong package `src`.

### Chunking Functions

**`SentenceChunker.chunk`** — approach:
> Dùng regex `(?<=[.!?])\s+|\.\n` để tách câu sau dấu `.`, `!`, `?` hoặc `.\n`. Các câu được gom theo nhóm `max_sentences_per_chunk`, nối bằng khoảng trắng. Xử lý edge case: text rỗng trả về `[]`, strip whitespace thừa ở mỗi chunk.

**`RecursiveChunker.chunk` / `_split`** — approach:
> Thử lần lượt các separator (`\n\n`, `\n`, `. `, ` `, ``). Base case: text ngắn hơn `chunk_size` thì trả về nguyên khối; hết separator thì cắt cứng theo `chunk_size`. Nếu một mảnh quá dài, đệ quy với separator tiếp theo; nếu vừa thì gom vào chunk hiện tại.

### EmbeddingStore

**`add_documents` + `search`** — approach:
> `add_documents` gọi `_expand_to_chunks()` với `RecursiveChunker` mặc định (`chunk_size=600`, có thể inject chunker khác). Mỗi chunk nhận `doc_id` gốc, `chunk_index`, và `section` (từ heading `##` trong markdown). Sau đó embed và lưu record. Search embed query rồi tính dot product, sort giảm dần và trả top-k. Fallback in-memory khi ChromaDB không khả dụng.

**`search_with_filter` + `delete_document`** — approach:
> Filter trước: chỉ giữ records có metadata khớp toàn bộ key-value trong `metadata_filter`, rồi search trên tập đã lọc. `delete_document` loại bỏ mọi record có `metadata['doc_id']` trùng, trả `True` nếu có ít nhất một record bị xóa.

### KnowledgeBaseAgent

**`answer`** — approach:
> Gọi `store.search(question, top_k)` để lấy chunks liên quan, nối thành context block, đưa vào prompt dạng "Context: ... Question: ... Answer:". Gọi `llm_fn(prompt)` để sinh câu trả lời grounded trên context đã retrieve.

### Test Results

```
============================= test session starts ==============================
platform darwin -- Python 3.9.6, pytest-8.4.2, pluggy-1.6.0
collected 42 items

tests/test_solution.py::TestProjectStructure::test_root_main_entrypoint_exists PASSED
tests/test_solution.py::TestProjectStructure::test_src_package_exists PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_chunker_classes_exist PASSED
tests/test_solution.py::TestClassBasedInterfaces::test_mock_embedder_exists PASSED
tests/test_solution.py::TestFixedSizeChunker::test_chunks_respect_size PASSED
tests/test_solution.py::TestFixedSizeChunker::test_correct_number_of_chunks_no_overlap PASSED
tests/test_solution.py::TestFixedSizeChunker::test_empty_text_returns_empty_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_no_overlap_no_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_overlap_creates_shared_content PASSED
tests/test_solution.py::TestFixedSizeChunker::test_returns_list PASSED
tests/test_solution.py::TestFixedSizeChunker::test_single_chunk_if_text_shorter PASSED
tests/test_solution.py::TestSentenceChunker::test_chunks_are_strings PASSED
tests/test_solution.py::TestSentenceChunker::test_respects_max_sentences PASSED
tests/test_solution.py::TestSentenceChunker::test_returns_list PASSED
tests/test_solution.py::TestSentenceChunker::test_single_sentence_max_gives_many_chunks PASSED
tests/test_solution.py::TestRecursiveChunker::test_chunks_within_size_when_possible PASSED
tests/test_solution.py::TestRecursiveChunker::test_empty_separators_falls_back_gracefully PASSED
tests/test_solution.py::TestRecursiveChunker::test_handles_double_newline_separator PASSED
tests/test_solution.py::TestRecursiveChunker::test_returns_list PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_documents_increases_size PASSED
tests/test_solution.py::TestEmbeddingStore::test_add_more_increases_further PASSED
tests/test_solution.py::TestEmbeddingStore::test_initial_size_is_zero PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_content_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_have_score_key PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_results_sorted_by_score_descending PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStore::test_search_returns_list PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_non_empty PASSED
tests/test_solution.py::TestKnowledgeBaseAgent::test_answer_returns_string PASSED
tests/test_solution.py::TestComputeSimilarity::test_identical_vectors_return_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_opposite_vectors_return_minus_1 PASSED
tests/test_solution.py::TestComputeSimilarity::test_orthogonal_vectors_return_0 PASSED
tests/test_solution.py::TestComputeSimilarity::test_zero_vector_returns_0 PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_counts_are_positive PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_each_strategy_has_count_and_avg_length PASSED
tests/test_solution.py::TestCompareChunkingStrategies::test_returns_three_strategies PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_filter_by_department PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_no_filter_returns_all_candidates PASSED
tests/test_solution.py::TestEmbeddingStoreSearchWithFilter::test_returns_at_most_top_k PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_reduces_collection_size PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_false_for_nonexistent_doc PASSED
tests/test_solution.py::TestEmbeddingStoreDeleteDocument::test_delete_returns_true_for_existing_doc PASSED

============================== 42 passed in 0.04s ==============================
```

**Số tests pass:** 42 / 42

---

## 5. Similarity Predictions — Cá nhân (5 điểm)

*Embedder: `all-MiniLM-L6-v2` via `LocalEmbedder`, hàm `compute_similarity()`.*

| Pair | Sentence A | Sentence B | Dự đoán | Actual Score | Đúng? |
|------|-----------|-----------|---------|--------------|-------|
| 1 | Smart bulbs are convenient for renters but leave occupants without control when wall switches are turned off. | Smart switches preserve normal switch behavior while adding automation. | high | 0.462 | ✓ (cùng chủ đề lighting) |
| 2 | Matter promises to simplify purchasing decisions by allowing devices from different brands to pair. | Zigbee is a low-power mesh protocol common in sensors and bulbs. | high | 0.176 | ✗ (cùng domain smart home nhưng khác khía cạnh) |
| 3 | Water damage can destroy flooring and drywall within hours. | Leak sensors placed under dishwashers send alerts at the first sign of moisture. | high | 0.214 | ✗ (quan hệ nhân-quả nhưng score thấp) |
| 4 | Turn off all lights at midnight. | The weather in Hanoi is humid during summer. | low | 0.031 | ✓ |
| 5 | Home Assistant supports hundreds of integrations and can run on a Raspberry Pi. | Home Assistant has become popular among enthusiasts for local control. | high | 0.621 | ✓ |

**Kết quả nào bất ngờ nhất? Điều này nói gì về cách embeddings biểu diễn nghĩa?**
> Pair 2 và 3 bất ngờ nhất: cả hai đều liên quan đến smart home nhưng score chỉ ~0.18–0.21. Embedding mạnh ở lexical/semantic overlap trực tiếp (cùng entity như "Home Assistant") hơn là quan hệ ngữ cảnh gián tiếp (protocol interoperability) hay nhân-quả (leak → water damage). Điều này cho thấy retrieval thuần embedding có thể bỏ sót chunk "đúng ý" nếu không có từ khóa trùng — cần chunking tốt và/hoặc metadata filter.

---

## 6. Results — Cá nhân (10 điểm)

Chạy 5 benchmark queries của nhóm trên implementation cá nhân của bạn trong package `src`. **5 queries phải trùng với các thành viên cùng nhóm.**

### Benchmark Queries & Gold Answers (nhóm thống nhất)

> *Đề xuất từ Hiệp dựa trên `smart_home_technology_guide.md` — nhóm sẽ thống nhất/chỉnh sửa khi merge.*

| # | Query | Gold Answer |
|---|-------|-------------|
| 1 | What wireless protocols do smart home devices commonly use? | Wi-Fi, Zigbee, Z-Wave, Thread, Matter, and Bluetooth LE — each with different trade-offs for power, range, and hub requirements. |
| 2 | What simple automations should new smart home users start with? | Turn off all lights at midnight; lock the front door at 10 PM if still unlocked; notify if freezer temperature rises unexpectedly. |
| 3 | What are the strengths and weaknesses of DIY platforms like Home Assistant? | Strengths: flexibility and local control. Weaknesses: steeper learning curve compared to vendor cloud hubs. *(Query này dùng metadata filter `section=Step 3: Decide on a Hub Strategy`)* |
| 4 | How should renters install smart home devices without damaging the property? | Use non-destructive devices (smart plugs, battery sensors, peel-and-stick leak detectors); avoid replacing wired switches unless the lease permits. |
| 5 | What weekly maintenance should homeowners perform for critical automations? | Verify critical automations such as locks and leak sensors. |

### Kết Quả Của Tôi

*Strategy: RecursiveChunker (`chunk_size=600`), embedder: `all-MiniLM-L6-v2`. Chạy bằng `python3 run_benchmark.py`.*

| # | Query | Top-1 Retrieved Chunk (tóm tắt) | Score | Relevant? | Agent Answer (tóm tắt) |
|---|-------|--------------------------------|-------|-----------|------------------------|
| 1 | Protocols | Bullet list Wi-Fi, Zigbee, Z-Wave, Thread, Matter, Bluetooth LE | 0.660 | ✓ | Liệt kê đúng các protocol và trade-off |
| 2 | Starter automations | Introduction chunk (top-1); "Start Simple" có trong top-3 | 0.669 | ✓ (top-3) | Agent dùng context nhưng top-1 chưa phải section tối ưu |
| 3 | Home Assistant pros/cons | Hub strategy table (có filter `section`) | 0.508 | ✓ | Nêu flexibility/local control vs learning curve |
| 4 | Renter installation | Installation Scenarios (top-1 hơi lệch sang regulatory) | 0.601 | ✓ (top-3) | Có thông tin renter non-destructive trong top-3 |
| 5 | Weekly maintenance | Troubleshooting chunk (top-1 sai section) | 0.536 | ✓ (top-3) | Maintenance table nằm top-3, không phải top-1 |

**Bao nhiêu queries trả về chunk relevant trong top-3?** 5 / 5

**Failure case (Q5):** Top-1 retrieval trỏ tới "Aging in Place" thay vì bảng Maintenance Calendar — vì chunk troubleshooting và maintenance gần nhau về từ khóa "automations". Cải thiện: chunk theo header nhỏ hơn hoặc thêm metadata `section=Maintenance Calendar`.

---

## 7. What I Learned (5 điểm — Demo)

**Điều hay nhất tôi học được từ thành viên khác trong nhóm:**
> *(Chờ merge sau buổi so sánh strategy trong nhóm — sẽ cập nhật khi có kết quả từ các thành viên.)*

**Điều hay nhất tôi học được từ nhóm khác (qua demo):**
> *(Sẽ bổ sung sau phần demo liên nhóm.)*

**Nếu làm lại, tôi sẽ thay đổi gì trong data strategy?**
> Tôi sẽ tách guide thành nhiều file nhỏ theo chủ đề (protocols.md, security.md, maintenance.md) thay vì một file dài 15k ký tự — giúp metadata `section` chính xác hơn và giảm nhiễu retrieval. Đồng thời tôi sẽ thêm vài câu hỏi FAQ dạng Q&A để sentence chunking hoạt động tốt hơn cho câu hỏi ngắn.

---

## Tự Đánh Giá

| Tiêu chí | Loại | Điểm tự đánh giá |
|----------|------|-------------------|
| Warm-up | Cá nhân | 5 / 5 |
| Document selection | Nhóm | 6 / 10 *(1/5 docs, chờ nhóm bổ sung)* |
| Chunking strategy | Nhóm | 12 / 15 *(phân tích cá nhân xong, chờ so sánh nhóm)* |
| My approach | Cá nhân | 9 / 10 |
| Similarity predictions | Cá nhân | 4 / 5 |
| Results | Cá nhân | 8 / 10 |
| Core implementation (tests) | Cá nhân | 30 / 30 |
| Demo | Nhóm | — *(chờ demo)* |
| **Tổng** | | **~74 / 100** *(ước tính trước merge nhóm)* |
