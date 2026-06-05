document.addEventListener("DOMContentLoaded", () => {
    // Trạng thái API và dữ liệu
    let envStatus = { has_gemini_key: false };
    let filesList = [];
    let activeChunks = [];
    let isIndexed = false;

    // Các thành phần DOM
    const tabButtons = document.querySelectorAll(".nav-item");
    const tabPanes = document.querySelectorAll(".tab-pane");
    const pageTitle = document.getElementById("page-title");
    const pageSubtitle = document.getElementById("page-subtitle");
    
    const docSelect = document.getElementById("doc-select");
    const apiStatusBadge = document.getElementById("api-status-badge");
    const envEmbeddingModel = document.getElementById("env-embedding-model");
    const envLlmModel = document.getElementById("env-llm-model");
    
    const btnRunChunk = document.getElementById("btn-run-chunk");
    const btnDeleteDoc = document.getElementById("btn-delete-doc");
    const strategySelect = document.getElementById("strategy-select");
    const indexSuccessIndicator = document.getElementById("index-success-indicator");
    const indexedCount = document.getElementById("indexed-count");
    const statCount = document.getElementById("stat-count");
    const chunksContainer = document.getElementById("chunks-container");

    const navChatTab = document.getElementById("nav-chat-tab");
    const queryInput = document.getElementById("query-input");
    const btnRunQuery = document.getElementById("btn-run-query");
    const agentResponseBox = document.getElementById("agent-response-box");
    const retrievedChunksContainer = document.getElementById("retrieved-chunks-container");

    // Điều hướng thẻ Tab
    tabButtons.forEach(btn => {
        btn.addEventListener("click", () => {
            if (btn.disabled) return;
            
            tabButtons.forEach(b => b.classList.remove("active"));
            tabPanes.forEach(p => p.classList.remove("active"));
            
            btn.classList.add("active");
            const activeTabId = btn.getAttribute("data-tab");
            document.getElementById(activeTabId).classList.add("active");
            
            // Cập nhật tiêu đề trang
            if (activeTabId === "chunking-tab") {
                pageTitle.textContent = "Nạp Dữ Liệu Vào Hệ Thống";
                pageSubtitle.textContent = "Chọn tệp dữ liệu từ thư mục để xử lý phân tách và lưu vào cơ sở dữ liệu vector.";
            } else if (activeTabId === "playground-tab") {
                pageTitle.textContent = "Hỏi Đáp Trợ Lý Trí Thức";
                pageSubtitle.textContent = "Đặt câu hỏi trực tiếp dựa trên nội dung tài liệu vừa được nạp vào cơ sở dữ liệu.";
            }
        });
    });

    // Kiểm tra cấu hình môi trường
    async function checkEnv() {
        try {
            const res = await fetch("/api/env-status");
            envStatus = await res.json();
            
            if (envStatus.has_gemini_key) {
                apiStatusBadge.textContent = "Đã Kết Nối";
                apiStatusBadge.className = "badge badge-success";
            } else {
                apiStatusBadge.textContent = "Mock Active";
                apiStatusBadge.className = "badge badge-warning";
            }
            
            envEmbeddingModel.textContent = envStatus.gemini_embedding_model;
            envLlmModel.textContent = envStatus.gemini_llm_model;
        } catch (e) {
            console.error("Lỗi khi kết nối tới API", e);
            apiStatusBadge.textContent = "Mất Kết Nối";
            apiStatusBadge.className = "badge badge-danger";
        }
    }

    // Tải danh sách file tài liệu
    async function loadFiles() {
        try {
            const res = await fetch("/api/files");
            filesList = await res.json();
            
            docSelect.innerHTML = `<option value="">-- Chọn tài liệu cần nạp --</option>`;
            filesList.forEach(file => {
                const opt = document.createElement("option");
                opt.value = file.name;
                opt.textContent = `${file.name} (${(file.size_bytes / 1024).toFixed(1)} KB)`;
                docSelect.appendChild(opt);
            });
        } catch (e) {
            console.error("Lỗi khi tải tệp", e);
        }
    }

    // Thực hiện nạp dữ liệu (Chạy cả Chunking và Indexing trong 1 lượt click)
    btnRunChunk.addEventListener("click", async () => {
        const file_name = docSelect.value;
        if (!file_name) {
            alert("Vui lòng chọn tài liệu cần nạp.");
            return;
        }

        // Đọc thông số phương pháp và dùng mặc định tối ưu
        const strategy = strategySelect.value;
        const chunk_size = 500;
        const overlap = 50;
        const max_sentences_per_chunk = 3;

        btnRunChunk.textContent = "Đang xử lý nạp dữ liệu...";
        btnRunChunk.disabled = true;
        btnDeleteDoc.disabled = true;
        isIndexed = false;
        
        indexSuccessIndicator.classList.add("hidden");
        navChatTab.disabled = true;

        try {
            // Bước 1: Gọi phân tách Chunking
            const chunkRes = await fetch("/api/chunk", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    file_name,
                    strategy,
                    chunk_size,
                    overlap,
                    max_sentences_per_chunk
                })
            });

            if (!chunkRes.ok) {
                const err = await chunkRes.json();
                throw new Error(err.detail || "Phân tách chunks thất bại");
            }

            const chunkData = await chunkRes.json();
            activeChunks = chunkData.chunks;
            statCount.textContent = chunkData.count;
            renderChunks(chunkData.chunks);

            // Bước 2: Tự động chạy lưu chỉ mục vào Vector Store
            btnRunChunk.textContent = "Đang nhúng & lưu Store...";
            
            const indexRes = await fetch("/api/index", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    file_name,
                    strategy,
                    chunk_size,
                    overlap,
                    max_sentences_per_chunk
                })
            });

            if (!indexRes.ok) {
                const err = await indexRes.json();
                throw new Error(err.detail || "Lưu Vector Store thất bại");
            }

            const indexData = await indexRes.json();
            
            // Đánh dấu thành công
            isIndexed = true;
            indexedCount.textContent = indexData.collection_size;
            indexSuccessIndicator.classList.remove("hidden");
            
            // Kích hoạt tab trò chuyện
            navChatTab.disabled = false;
            btnRunQuery.disabled = false;

        } catch (e) {
            alert(`Lỗi thực hiện: ${e.message}`);
        } finally {
            btnRunChunk.textContent = "🚀 Thực Hiện Nạp Dữ Liệu";
            btnRunChunk.disabled = false;
            btnDeleteDoc.disabled = false;
        }
    });

    // Xử lý xóa dữ liệu đã nạp khỏi vector store
    btnDeleteDoc.addEventListener("click", async () => {
        const file_name = docSelect.value;
        if (!file_name) {
            alert("Vui lòng chọn tài liệu cần xóa.");
            return;
        }

        btnDeleteDoc.textContent = "Đang xóa dữ liệu...";
        btnDeleteDoc.disabled = true;
        btnRunChunk.disabled = true;

        try {
            const res = await fetch("/api/delete", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ file_name })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "Xóa dữ liệu thất bại");
            }

            const data = await res.json();
            
            isIndexed = false;
            navChatTab.disabled = true;
            btnRunQuery.disabled = true;
            indexSuccessIndicator.classList.add("hidden");
            
            // Xóa sạch trạng thái hiển thị
            statCount.textContent = "-";
            chunksContainer.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">🗑️</span>
                    <p>Đã xóa toàn bộ chunks của tài liệu này khỏi Vector Store.</p>
                </div>
            `;
            
            alert("Đã xóa dữ liệu thành công khỏi Vector Store!");

        } catch (e) {
            alert(`Lỗi khi xóa: ${e.message}`);
        } finally {
            btnDeleteDoc.textContent = "🗑️ Xóa Dữ Liệu Đã Nạp";
            btnDeleteDoc.disabled = false;
            btnRunChunk.disabled = false;
        }
    });

    // Hiển thị danh sách chunks bên phải
    function renderChunks(chunks) {
        chunksContainer.innerHTML = "";
        if (!chunks || chunks.length === 0) {
            chunksContainer.innerHTML = `
                <div class="empty-state">
                    <span class="empty-icon">📁</span>
                    <p>Không có dữ liệu chunk nào được tạo ra.</p>
                </div>
            `;
            return;
        }

        chunks.forEach((chunk, index) => {
            const card = document.createElement("div");
            card.className = "chunk-card";
            card.innerHTML = `
                <div class="chunk-card-header">
                    <span class="chunk-num">CHUNK #${index + 1}</span>
                    <span class="chunk-size-badge">${chunk.length} ký tự</span>
                </div>
                <div class="chunk-text">${escapeHtml(chunk)}</div>
            `;
            chunksContainer.appendChild(card);
        });
    }

    // Thực thi gửi câu hỏi RAG
    btnRunQuery.addEventListener("click", async () => {
        const query = queryInput.value.trim();
        if (!query) {
            alert("Vui lòng nhập câu hỏi.");
            return;
        }

        const top_k = 3; // Mặc định truy xuất top 3
        const metadata_filter = null; // Không cần lọc nâng cao cho giao diện đơn giản

        btnRunQuery.textContent = "Đang xử lý...";
        btnRunQuery.disabled = true;
        agentResponseBox.innerHTML = `<div class="loading-state">Đang tạo câu trả lời bằng Gemini LLM...</div>`;

        try {
            const res = await fetch("/api/query", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({
                    query,
                    top_k,
                    metadata_filter
                })
            });

            if (!res.ok) {
                const err = await res.json();
                throw new Error(err.detail || "Trợ lý trả lời thất bại");
            }

            const data = await res.json();
            
            // Hiển thị câu trả lời
            agentResponseBox.innerHTML = `
                <p class="agent-answer-text">${formatMarkdown(data.agent_answer)}</p>
            `;

            // Hiển thị nguồn trích xuất
            renderRetrievedChunks(data.results);
        } catch (e) {
            agentResponseBox.innerHTML = `<div class="alert alert-danger">Lỗi: ${e.message}</div>`;
        } finally {
            btnRunQuery.textContent = "💬 Gửi Câu Hỏi Cho Trợ Lý";
            btnRunQuery.disabled = false;
        }
    });

    // Hiển thị nguồn trích xuất
    function renderRetrievedChunks(results) {
        retrievedChunksContainer.innerHTML = "";
        if (!results || results.length === 0) {
            retrievedChunksContainer.innerHTML = `<p class="text-muted">Không tìm thấy nguồn dữ liệu phù hợp.</p>`;
            return;
        }

        results.forEach((res, index) => {
            const card = document.createElement("div");
            card.className = "chunk-card retrieved-card";
            
            const scorePercent = Math.min(100, Math.max(0, res.score * 100));

            card.innerHTML = `
                <div class="chunk-card-header">
                    <span class="chunk-num">NGUỒN TRÍCH DẪN #${index + 1}</span>
                    <span class="chunk-size-badge">Điểm tương đồng: ${(res.score).toFixed(3)}</span>
                </div>
                <div class="chunk-text">${escapeHtml(res.content)}</div>
                
                <div class="similarity-bar-container">
                    <div class="similarity-bar" style="width: ${scorePercent}%"></div>
                </div>

                <div class="ret-meta">
                    <span class="meta-badge">Tài liệu: ${res.metadata.source || 'Không rõ'}</span>
                    <span class="meta-badge">Mục thứ: ${res.metadata.chunk_idx || '0'}</span>
                </div>
            `;
            retrievedChunksContainer.appendChild(card);
        });
    }

    // Hàm tránh lỗi HTML Injection
    function escapeHtml(unsafe) {
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Đọc cú pháp markdown thô cơ bản
    function formatMarkdown(text) {
        if (!text) return "";
        let formatted = text
            .replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>")
            .replace(/\*(.*?)\*/g, "<em>$1</em>")
            .replace(/\n\n/g, "<br><br>")
            .replace(/- (.*?)\n/g, "<li>$1</li>");
        return formatted;
    }

    // Khởi động
    checkEnv();
    loadFiles();
});
