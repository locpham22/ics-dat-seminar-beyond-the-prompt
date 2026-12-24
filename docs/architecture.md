# Kiến trúc MVP

```mermaid
flowchart LR
    UI[Streamlit] --> R[Agent runtime]
    R --> L[OpenRouter / Replay]
    K[Markdown + YAML] --> R
    R --> P[SQL policy gateway]
    P --> DB[(PostgreSQL: lab_reader)]
    R --> V[Verifier độc lập]
    V --> DB
    V -->|FAIL: repair bounded| R
    R --> T[Trace JSON]
    E[Evaluation runner] --> R
```

- Mỗi run có UUID, step, model, SQL, trạng thái, latency, số action/repair và token thực tế nếu provider có báo cáo.
- Dữ liệu đọc từ demo.orders và demo.refunds; kết nối role lab_reader, transaction read-only, timeout 3s, tối đa 100 dòng trả về.
- SQL AST chỉ chấp nhận SELECT với allowlist bảng và hàm. Đây là lớp bảo vệ bổ sung cho database grants, không phải sandbox SQL tổng quát.
- Reference dùng Python Decimal và chọn max version độc lập với generated SQL. Fixture không có writer trong runtime; nếu tích hợp nguồn biến động cần cùng snapshot transaction cho candidate và reference.
- Khớp scalar là điều kiện cần trong bài toán cố định, không chứng minh toàn bộ logic SQL đúng. Mở rộng sang nhiều fixture và metamorphic test trước khi áp dụng production.
- Thất bại phải fail closed; không có auto fallback Live → Replay.
- Mặc định kết nối local; không có authentication/tenant isolation. Không publish lên Internet.
- Traces trên volume local, không chứa API key hoặc auth headers; chỉ lưu dữ liệu giả lập. Xóa bằng compose down -v.
- P1: native MCP, checkpoint/resume; chưa nằm trong MVP. Production cần auth, secrets manager, audit bất biến, policy cứng hơn, giới hạn concurrency, versioning và observability.
