# Revenue analysis
1. Xác định kỳ báo cáo và định nghĩa chỉ tiêu.
2. Lấy schema, chọn phiên bản đơn mới nhất trước mọi bộ lọc.
3. Tổng hợp đơn hợp lệ và refund hợp lệ độc lập để tránh fan-out.
4. Trả một cột, một dòng số; kiểm chứng độc lập và sửa SQL nếu sai.
5. Nếu hết ngân sách hoặc bị từ chối quyền: dừng, không suy đoán.
