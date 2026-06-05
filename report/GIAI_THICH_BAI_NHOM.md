# GIẢI THÍCH CHI TIẾT BÀI TẬP NHÓM (CHỦ ĐỀ: CÔNG NGHỆ)

Tài liệu này được tạo ra để giúp bạn hiểu tường tận từng phần đã thực hiện trong bài tập nhóm (Phase 2), từ đó bạn có thể dễ dàng trình bày hoặc trả lời câu hỏi của giảng viên.

## 1. Domain & Dataset (Chủ đề và Dữ liệu)
Chúng ta đã chọn chủ đề **Công nghệ (Tech Knowledge Base)** vì hai lý do chính:
- Có sự phân hóa rõ ràng về nội dung (AI, Cloud, Database...).
- Dễ dàng gắn các thẻ phân loại (Metadata) như `category` và `difficulty`. 
- 5 file văn bản đã được tạo trong thư mục `data/` với nội dung khá cô đọng, mô phỏng một wiki công nghệ nhỏ.

## 2. Chunking Strategy (Chiến lược băm văn bản)
Trong file `REPORT.md`, chúng ta đã nhận xét rằng **RecursiveChunker** là chiến lược tốt nhất. Tại sao?
- **FixedSizeChunker (Cắt theo kích thước cố định):** Sẽ đếm đủ ví dụ 100 ký tự là "chém". Điều này rất nguy hiểm với tài liệu IT vì nó có thể cắt ngang một từ khóa (ví dụ `FastAPI` bị cắt thành `Fast` ở chunk trước và `API` ở chunk sau), khiến LLM không hiểu được.
- **SentenceChunker (Cắt theo câu):** Cắt theo dấu chấm (`.`). Tốt hơn Fixed Size, nhưng với các khái niệm phức tạp (như AWS EC2 là gì, dùng để làm gì), một câu thường không giải thích đủ bối cảnh.
- **RecursiveChunker (Cắt đệ quy):** Cắt theo đoạn văn (`\n\n`) trước, nếu đoạn vẫn dài mới cắt bằng xuống dòng (`\n`) hoặc dấu chấm (`.`). Nó giữ được trọn vẹn cả một đoạn văn bản định nghĩa khái niệm, giúp Agent (LLM) đọc vào hiểu ngay.

## 3. Quản lý Metadata
Chúng ta đã thêm 2 trường metadata:
- `category` (Lĩnh vực: AI, Backend, Cloud, Security, Data)
- `difficulty` (Độ khó: Beginner, Intermediate, Advanced)

**Mục đích:** Trong một hệ thống Vector Store thực tế, nếu người dùng hỏi "Hướng dẫn tối ưu", kết quả có thể trả về lẫn lộn giữa tối ưu code Python và tối ưu SQL. Nếu ta dùng tính năng "Metadata Filtering" để lọc trước `category="Data"`, thì tốc độ tìm kiếm sẽ nhanh hơn và kết quả chính xác 100%.

## 4. Benchmark & Kết quả "Rác" (Failure Analysis)
Bạn có thể để ý thấy trong phần Kết quả của `REPORT.md`, các truy vấn đều lấy ra các Chunk **sai hoàn toàn** và có **Score bị âm**.

**Đừng lo lắng! Đây không phải là lỗi code của bạn.**
- Trong bộ code template của Lab này, lớp `_mock_embed` (bộ nhúng giả lập) đang được sử dụng.
- Thuật toán của nó chỉ đơn giản là tạo ra một Vector ngẫu nhiên (dựa trên độ dài chuỗi). 
- Vì Vector là ngẫu nhiên, nên việc tính khoảng cách (Cosine Similarity) giữa Câu hỏi và Chunk cũng ra số ngẫu nhiên.
- **Bài học rút ra:** Hệ thống RAG (Retrieval-Augmented Generation) phụ thuộc 100% vào chất lượng của Embedding Model. Nếu Model nhúng không tốt (hoặc dùng hàm random như trong bài), bước Retrieval sẽ thất bại toàn tập, dẫn đến LLM không có context đúng để trả lời. Để sửa, hệ thống cần tích hợp một Embedder thật như `OpenAI` hoặc `all-MiniLM-L6-v2`.

---
*Chúc bạn bảo vệ bài tập nhóm thật thành công!*
