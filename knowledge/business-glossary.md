# Doanh thu thuần / Net revenue
Đơn vị giả lập, không phải dữ liệu ICS.
- Chọn phiên bản lớn nhất của từng order_id trên toàn bộ orders trước khi lọc trạng thái và kỳ.
- Tổng amount của các đơn có phiên bản mới nhất là Completed và business_at nằm trong kỳ.
- Trừ tổng amount của refunds Completed phát sinh trong kỳ, liên kết tới order_id có phiên bản mới nhất Completed (kể cả đơn thuộc kỳ trước).
- Kỳ báo cáo dùng Asia/Ho_Chi_Minh (+07), đầu kỳ bao gồm, cuối kỳ loại trừ.
- Không có giao dịch: trả 0; làm tròn chính xác 2 chữ số.
