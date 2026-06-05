from __future__ import annotations

import math
import re


class FixedSizeChunker:
    """
    Chia văn bản thành các đoạn (chunk) có kích thước cố định với phần chồng lấn (overlap) tùy chọn.

    Quy tắc:
        - Mỗi đoạn chứa tối đa `chunk_size` ký tự.
        - Các đoạn liền kề nhau chia sẻ `overlap` ký tự trùng nhau (để giữ ngữ cảnh liên tục).
        - Đoạn cuối cùng chứa tất cả những ký tự còn sót lại.
        - Nếu độ dài văn bản ngắn hơn `chunk_size`, trả về một danh sách chứa toàn bộ văn bản.
    """

    def __init__(self, chunk_size: int = 500, overlap: int = 50) -> None:
        """
        Khởi tạo bộ phân đoạn kích thước cố định.
        
        Tham số:
            chunk_size: Kích thước tối đa của mỗi đoạn (số lượng ký tự).
            overlap: Số ký tự chồng lấn giữa hai đoạn kế tiếp nhau.
        """
        self.chunk_size = chunk_size
        self.overlap = overlap

    def chunk(self, text: str) -> list[str]:
        """
        Thực hiện phân đoạn văn bản thành các đoạn kích thước cố định.
        
        Tham số:
            text: Chuỗi văn bản đầu vào cần phân đoạn.
            
        Trả về:
            Danh sách các đoạn văn bản (list[str]).
        """
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]

        # Bước nhảy di chuyển giữa các đoạn kế tiếp (kích thước thực của phần mới trong mỗi chunk)
        step = self.chunk_size - self.overlap
        chunks: list[str] = []
        for start in range(0, len(text), step):
            # Cắt đoạn từ vị trí bắt đầu đến hết độ dài chunk_size
            chunk = text[start : start + self.chunk_size]
            chunks.append(chunk)
            # Nếu vị trí tiếp theo đã bao phủ hết hoặc vượt quá độ dài văn bản, dừng lại
            if start + self.chunk_size >= len(text):
                break
        return chunks


class SentenceChunker:
    """
    Phân tách văn bản thành các đoạn (chunk) chứa tối đa max_sentences_per_chunk câu.

    Phát hiện câu: phân tách dựa trên ". ", "! ", "? " hoặc ".\n".
    Loại bỏ các khoảng trắng thừa ở đầu và cuối mỗi đoạn.
    """

    def __init__(self, max_sentences_per_chunk: int = 3) -> None:
        """
        Khởi tạo bộ phân đoạn theo câu.
        
        Tham số:
            max_sentences_per_chunk: Số lượng câu tối đa được gom vào một đoạn (mặc định là 3).
        """
        self.max_sentences_per_chunk = max(1, max_sentences_per_chunk)

    def chunk(self, text: str) -> list[str]:
        """
        Phân tách văn bản theo câu và gom nhóm thành các đoạn.
        
        Tham số:
            text: Văn bản đầu vào.
            
        Trả về:
            Danh sách các đoạn, mỗi đoạn chứa tối đa số lượng câu cấu hình trước.
        """
        if not text:
            return []
        
        # Phân tách văn bản thành các câu, giữ lại ký tự kết thúc bằng lookbehind
        sentences = [s for s in re.split(r'(?<=\. |\! |\? |\.\n)', text) if s.strip()]
        
        chunks: list[str] = []
        # Gom nhóm các câu theo số lượng câu tối đa cho mỗi chunk
        for i in range(0, len(sentences), self.max_sentences_per_chunk):
            group = sentences[i : i + self.max_sentences_per_chunk]
            # Nối các câu lại và loại bỏ khoảng trắng thừa
            chunk_text = "".join(group).strip()
            if chunk_text:
                chunks.append(chunk_text)
                
        return chunks


class RecursiveChunker:
    """
    Phân tách văn bản đệ quy sử dụng danh sách các ký tự phân tách theo thứ tự ưu tiên.

    Thứ tự ưu tiên mặc định của các ký tự phân tách:
        ["\n\n", "\n", ". ", " ", ""]
    """

    DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]

    def __init__(self, separators: list[str] | None = None, chunk_size: int = 500) -> None:
        """
        Khởi tạo bộ phân đoạn đệ quy.
        
        Tham số:
            separators: Danh sách các ký tự phân tách dùng để chia văn bản (mặc định là DEFAULT_SEPARATORS).
            chunk_size: Kích thước tối đa của mỗi đoạn văn bản.
        """
        self.separators = self.DEFAULT_SEPARATORS if separators is None else list(separators)
        self.chunk_size = chunk_size

    def chunk(self, text: str) -> list[str]:
        """
        Phân đoạn văn bản đệ quy bắt đầu từ danh sách phân tách đầy đủ.
        
        Tham số:
            text: Văn bản đầu vào.
            
        Trả về:
            Danh sách các đoạn văn bản thỏa mãn giới hạn kích thước.
        """
        if not text:
            return []
        return self._split(text, self.separators)

    def _split(self, current_text: str, remaining_separators: list[str]) -> list[str]:
        """
        Hàm đệ quy hỗ trợ chia nhỏ văn bản.
        
        Tham số:
            current_text: Văn bản hiện tại cần xử lý.
            remaining_separators: Danh sách các ký tự phân tách còn lại chưa dùng ở cấp hiện tại.
            
        Trả về:
            Danh sách các đoạn con nhỏ hơn chunk_size.
        """
        # Trường hợp cơ sở 1: Nếu văn bản hiện tại đã nhỏ hơn hoặc bằng chunk_size
        if len(current_text) <= self.chunk_size:
            return [current_text]

        # Trường hợp cơ sở 2: Nếu không còn ký tự phân tách nào để sử dụng
        if not remaining_separators:
            # Chia văn bản thành các phần có độ dài tối đa bằng chunk_size (cắt chuỗi cứng)
            return [
                current_text[i : i + self.chunk_size]
                for i in range(0, len(current_text), self.chunk_size)
            ]

        # Lấy ký tự phân tách hiện tại và danh sách các ký tự còn lại cho bước đệ quy sau
        sep = remaining_separators[0]
        next_separators = remaining_separators[1:]

        # Phân tách văn bản bằng ký tự phân tách hiện tại
        if sep == "":
            splits = list(current_text) # Tách rời từng ký tự
        else:
            splits = current_text.split(sep)

        final_chunks: list[str] = []
        current_pieces: list[str] = []
        current_len = 0

        for split in splits:
            # Nếu một phần phân tách quá dài, gọi đệ quy để phân tách nhỏ hơn
            if len(split) > self.chunk_size:
                # Lưu lại các phần gom nhóm trước đó (nếu có) trước khi xử lý phần đệ quy
                if current_pieces:
                    final_chunks.append(sep.join(current_pieces))
                    current_pieces = []
                    current_len = 0
                
                # Gọi đệ quy trên phần quá dài với các separator còn lại
                recursive_splits = self._split(split, next_separators)
                final_chunks.extend(recursive_splits)
            else:
                # Kiểm tra xem có thể gom nhóm phần này vào chunk hiện tại không
                sep_len = len(sep) if current_pieces else 0
                if current_len + sep_len + len(split) <= self.chunk_size:
                    current_pieces.append(split)
                    current_len += sep_len + len(split)
                else:
                    # Lưu lại nhóm hiện tại và bắt đầu nhóm mới
                    if current_pieces:
                        final_chunks.append(sep.join(current_pieces))
                    current_pieces = [split]
                    current_len = len(split)

        # Lưu lại nhóm cuối cùng nếu còn
        if current_pieces:
            final_chunks.append(sep.join(current_pieces))

        return final_chunks


def _dot(a: list[float], b: list[float]) -> float:
    """Tính tích vô hướng (dot product) giữa hai vector số thực."""
    return sum(x * y for x, y in zip(a, b))


def compute_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """
    Tính toán độ tương đồng cosine (cosine similarity) giữa hai vector.

    Công thức: cosine_similarity = dot(a, b) / (||a|| * ||b||)

    Trả về 0.0 nếu một trong hai vector có độ lớn (magnitude) bằng 0.
    
    Tham số:
        vec_a: Vector số thực thứ nhất.
        vec_b: Vector số thực thứ hai.
    """
    mag_a = math.sqrt(sum(x * x for x in vec_a))
    mag_b = math.sqrt(sum(x * x for x in vec_b))
    # Tránh lỗi chia cho 0 nếu một trong hai vector có độ dài bằng 0
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return _dot(vec_a, vec_b) / (mag_a * mag_b)


class ChunkingStrategyComparator:
    """Chạy toàn bộ các chiến lược phân đoạn văn bản có sẵn và so sánh kết quả."""

    def compare(self, text: str, chunk_size: int = 200) -> dict:
        """
        So sánh kết quả phân đoạn của các chiến lược trên cùng một văn bản đầu vào.
        
        Tham số:
            text: Văn bản đầu vào cần thử nghiệm phân đoạn.
            chunk_size: Giới hạn kích thước ký tự mong muốn cho mỗi đoạn (mặc định là 200).
            
        Trả về:
            Từ điển chứa số lượng đoạn (count), độ dài trung bình (avg_length) và danh sách đoạn (chunks) của từng chiến lược.
        """
        # 1. Phân đoạn Kích thước Cố định (FixedSizeChunker)
        # Thiết lập độ chồng lặp mặc định bằng 10% kích thước đoạn
        overlap = max(0, int(chunk_size * 0.1))
        fixed_chunker = FixedSizeChunker(chunk_size=chunk_size, overlap=overlap)
        fixed_chunks = fixed_chunker.chunk(text)
        
        # 2. Phân đoạn theo câu (SentenceChunker)
        # Dự đoán số câu phù hợp dựa trên ước tính trung bình ~80 ký tự/câu
        max_sentences = max(1, chunk_size // 80)
        sentence_chunker = SentenceChunker(max_sentences_per_chunk=max_sentences)
        sentence_chunks = sentence_chunker.chunk(text)
        
        # 3. Phân đoạn đệ quy (RecursiveChunker)
        recursive_chunker = RecursiveChunker(chunk_size=chunk_size)
        recursive_chunks = recursive_chunker.chunk(text)
        
        strategies = {
            'fixed_size': fixed_chunks,
            'by_sentences': sentence_chunks,
            'recursive': recursive_chunks
        }
        
        comparison = {}
        for name, chunks in strategies.items():
            count = len(chunks)
            # Tính độ dài trung bình của các đoạn văn bản sinh ra
            avg_length = sum(len(c) for c in chunks) / count if count > 0 else 0.0
            comparison[name] = {
                'count': count,
                'avg_length': avg_length,
                'chunks': chunks
            }
            
        return comparison
