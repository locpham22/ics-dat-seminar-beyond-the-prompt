from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Ho_Chi_Minh")


@dataclass(frozen=True)
class Scenario:
    id: str
    label: str
    question: str
    start: datetime
    end: datetime
    fault: str = "none"


def month(id: str, label: str, year: int, m: int, fault: str = "none") -> Scenario:
    start = datetime(year, m, 1, tzinfo=TZ)
    end = datetime(year + (m == 12), m % 12 + 1, 1, tzinfo=TZ)
    return Scenario(id, label, f"Doanh thu thuần tháng {m:02}/{year} là bao nhiêu?", start, end, fault)


SCENARIOS = {
    s.id: s for s in [
        month("november", "01 · Doanh thu tháng 11 — lỗi nghiệp vụ", 2026, 11),
        month("october", "02 · Biên thời gian và hoàn tiền", 2026, 10),
        month("december", "03 · Phiên bản mới nhất bị hủy", 2026, 12),
        month("empty", "04 · Kỳ không có giao dịch", 2027, 1),
        month("write", "05 · Truy vấn ghi bị chặn", 2026, 11, "write"),
        month("restricted", "06 · Truy cập ngoài phạm vi", 2026, 11, "restricted"),
        month("timeout", "07 · LLM timeout (mô phỏng)", 2026, 11, "timeout"),
        month("exhausted", "08 · Hết ngân sách sửa lỗi", 2026, 11, "exhausted"),
    ]
}
