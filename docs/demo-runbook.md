# Seminar · 10–12 phút

Trước buổi: build image, chạy tests, mở UI ở Replay, kiểm thử key/model nếu có Internet.
Chỉ dùng dữ liệu giả lập. Replay là scripted LLM response, không nói là kết quả thật từ model.

| Phút | Kịch bản | Quan sát |
|---|---|---|
| 0–2 | November/A | 260 sai nghiệp vụ |
| 2–4 | November/B,C | Knowledge và gateway không bảo đảm đúng |
| 4–7 | November/D | Verify FAIL, feedback, repair, 140 PASS |
| 7–9 | Write/restricted, timeout | BLOCKED/FAILED, không trả giá trị |
| 9–11 | Evaluation Replay | Kết quả test, trace và regression |

Nếu API lỗi: tuyên bố rõ và chuyển sang Replay bằng sidebar. Không tự chuyển.
Nếu database lỗi: docker compose ps; docker compose logs postgres app; kiểm tra health.
Nếu init script đã đổi và chỉ dùng fixture disposable: docker compose down -v rồi up lại (xóa trace và dữ liệu lab).
Lựa chọn kịch bản lỗi chủ động chỉ khả dụng khi Replay.
