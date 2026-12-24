# Reliable Data Agent Lab
- Chỉ sử dụng dữ liệu tổng hợp, không dùng dữ liệu ICS thật.
- Không dùng tài khoản quản trị trong ứng dụng; policy phải áp dụng cho mọi mode.
- Verified chỉ khi SQL chạy thật và verifier độc lập đạt.
- Replay không phải benchmark LLM. Không tự động chuyển Live sang Replay.
- Chạy `python -m pytest` và integration test với PostgreSQL trước merge.
- Không commit .env, API keys, artifact hoặc log chứa dữ liệu nhạy cảm.
