# Beyond the Prompt — Reliable Data Agent Lab

ICS Data & AI seminar · Harness Engineering & Reliable AI Agents

Một lab Text-to-SQL tương tác so sánh A/B/C/D trên cùng dữ liệu tổng hợp.
Không có dữ liệu ICS thật; Replay là phản hồi LLM được soạn trước, **không phải benchmark**.
SQL, policy, verifier, failure handling và evaluation đều thực thi thật.

## Quick start

Yêu cầu: Docker Engine + Compose v2. Lần build đầu cần Internet để tải image/packages.

```bash
cp .env.example .env
docker compose up --build -d --wait
```

Mở http://localhost:8501. Mặc định **REPLAY**, không cần API key.
Windows PowerShell: `Copy-Item .env.example .env`.

### Live Mode

Thêm `LLM_API_KEY` vào .env và chọn model OpenRouter miễn phí:
`LLM_MODEL=openrouter/free` hoặc một model ID kết thúc `:free` đã kiểm thử.
Sau khi thay đổi: `docker compose up -d --force-recreate app`.
Chọn LIVE ở sidebar. Không tự động chuyển sang Replay, không tự động dùng model trả phí.
Router có thể đổi model giữa các lần; để so sánh công bằng hãy pin model cụ thể.
Hạn mức và model: https://openrouter.ai/collections/free-models

### Kiểm thử

```bash
docker compose exec -u root app pip install --no-cache-dir pytest==8.4.2
docker compose exec -e TEST_DATABASE=1 app python -m pytest -q
```

```bash
docker compose down
# Reset dữ liệu giả lập và trace: phá hủy các volume của lab
docker compose down -v
```

## Kịch bản trình diễn

1. Playground → November → A: truy vấn 260, chưa kiểm chứng.
2. B: thêm tri thức; C: dùng gateway, nhưng không nhất thiết đúng.
3. D: truy vấn 260 → verifier FAIL → sửa SQL → 140 VERIFIED.
4. Kịch bản write/restricted: từ chối; timeout/exhausted: FAILED, không có kết quả.
5. Evaluation → Run Replay → đọc pass/fail thật từng cấu hình, tải CSV.

| Chế độ | Schema | Tri thức | Tool actions | Kiểm chứng + repair |
|---|---|---|---|---|
| A | ✓ | | | |
| B | ✓ | ✓ | | |
| C | ✓ | ✓ | ✓ | |
| D | ✓ | ✓ | ✓ | ✓ |

A/B sinh SQL; evaluator ngoài LLM thực thi SQL và không phản hồi lại LLM.
C/D sử dụng JSON action protocol (inspect_schema, execute_sql), không phải native provider tool-calling.
Mọi chế độ đều áp dụng policy và tài khoản database chỉ đọc.
D chỉ trả VERIFIED nếu kết quả scalar khớp tham chiếu độc lập của fixture.
MVP kiểm chứng một KPI và kỳ báo cáo xác định; không phải verifier SQL tổng quát.

Xem [kiến trúc](docs/architecture.md), [runbook seminar](docs/demo-runbook.md).
