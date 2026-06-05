# Báo cáo: Giải thích các thay đổi trong Hệ thống RAG (Lab 7)

Tài liệu này giải thích chi tiết toàn bộ các thay đổi và thuật toán đã được bổ sung vào dự án nhằm thỏa mãn yêu cầu: **Thêm thuật toán chunking, hoàn thiện embedding search cho 5 câu hỏi, dựa trên kiến thức Embedding, Chunking, Vector Store mà không làm thay đổi cấu trúc thư mục của hệ thống.**

---

## 1. Bổ sung Thuật toán Chunking vào Pipeline

Trước đây, `main.py` đọc file raw và đẩy toàn bộ nguyên văn tài liệu (`doc.content`) thẳng vào `EmbeddingStore`. Điều này vi phạm nguyên tắc cơ bản của Vector Store vì độ dài văn bản quá lớn sẽ làm loãng ý nghĩa của vector và vượt quá giới hạn token của LLM.

**Giải pháp đã triển khai:**
- Áp dụng lớp `RecursiveChunker` (đã có sẵn trong `src.chunking`) với kích thước `chunk_size=300` vào ngay luồng xử lý của file `main.py`.
- **Luồng xử lý mới:** 
  1. Duyệt qua từng tài liệu (`Document`) sau khi load.
  2. Cắt nội dung văn bản qua `chunker.chunk(doc.content)`.
  3. Lặp qua từng đoạn văn bản đã cắt (chunk) và tạo mới các object `Document` kế thừa lại toàn bộ `metadata` từ tài liệu gốc. ID của chunk được đánh dấu bằng cú pháp `[doc_id]_chunk[i]`.
  4. Đưa danh sách các chunks này vào `EmbeddingStore`.

*Kết quả:* Hệ thống từ 6 documents lớn ban đầu đã được cắt gọn gàng thành khoảng 58 chunks nhỏ có ý nghĩa ngữ nghĩa súc tích hơn.

## 2. Hoàn thiện Embedding Search qua 5 câu hỏi thực nghiệm

Để đánh giá khả năng Retrieval (truy xuất) bằng kỹ thuật nhúng (Embedding) cho các chunks, mình đã cập nhật `main.py` thay vì tạo thêm script mới (điều này giúp cấu trúc thư mục hệ thống không bị thay đổi).

**Giải pháp đã triển khai:**
- Thiết lập một mảng 5 câu hỏi tiếng Anh/Việt (`test_queries`) bao hàm sát với kiến thức về Vector Store, RAG, Chunking và Cosine Similarity.
- Chạy vòng lặp trên 5 câu hỏi này, gọi hàm `store.search(q, top_k=3)` cho mỗi câu hỏi.
- Thuật toán `search` sẽ dùng `embedder` biến đổi nội dung câu hỏi thành vector, rồi so sánh tính tương đồng (Cosine Similarity) với các vector văn bản đang có trong Store.
- Hệ thống trả về Top 3 chunks sát nghĩa nhất kèm theo `score` tương đồng để chứng minh khả năng Retrieval hoạt động mượt mà.

## 3. Khắc phục lỗi hiển thị tiếng Việt (Encoding)

Trong lúc thực nghiệm `search` với các query có chứa ký tự tiếng Việt (hay hiển thị các chunk có nội dung văn bản tiếng Việt lấy từ `vi_retrieval_notes.md`), thư viện console mặc định của hệ điều hành Windows gặp phải lỗi `UnicodeEncodeError`.

**Giải pháp đã triển khai:**
- Sử dụng cấu trúc an toàn `try...except UnicodeEncodeError` khi preview văn bản lên màn hình dòng lệnh.
- Nếu gặp ký tự tiếng Việt nằm ngoài bảng mã `cp1252` của cmd/powershell, văn bản sẽ tự động được encode/decode một cách an toàn để in ra màn hình mà không làm sập chương trình.

---
**Tổng kết:** Những sự bổ sung này đã hoàn thành chính xác khâu tiền xử lý dữ liệu và truy xuất dữ liệu trong kiến trúc mô hình Retrieval-Augmented Generation (RAG) một cách tinh gọn nhất ngay trên file chạy gốc của hệ thống.
