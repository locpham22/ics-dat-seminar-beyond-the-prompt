"""Bounded execution loop, with explicit verification and evidence."""
from dataclasses import asdict, dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from time import monotonic
from uuid import uuid4
import json
import logging
import os

import psycopg

from lab.database import Database, QueryResult
from lab.llm import Live, Replay, ProviderFailure, messages
from lab.policy import PolicyError, validate_sql
from lab.scenarios import Scenario

logger = logging.getLogger(__name__)
MODES = {"A": "Prompt-only", "B": "Context", "C": "Tools", "D": "Full Harness"}


@dataclass
class Run:
    id: str
    mode: str
    provider: str
    scenario: str
    status: str = "FAILED"
    value: str | None = None
    sql: str = ""
    reason: str = ""
    calls: int = 0
    repairs: int = 0
    tokens: int | None = None
    latency_ms: int = 0
    models: list[str] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)
    evidence: dict = field(default_factory=dict)

    def event(self, name: str, status: str, detail: str = "", **extra):
        self.events.append({"step": len(self.events) + 1, "event": name, "status": status,
                            "detail": detail, **extra})


def scalar(result: QueryResult) -> Decimal:
    if len(result.rows) != 1 or len(result.columns) != 1 or result.rows[0][0] is None:
        raise ValueError("Cần đúng một dòng, một giá trị số")
    actual = result.rows[0][0]
    if isinstance(actual, bool) or not isinstance(actual, (Decimal, int, float)):
        raise ValueError("Giá trị không phải kiểu số")
    try:
        number = Decimal(str(actual))
    except InvalidOperation as exc:
        raise ValueError("Giá trị số không hợp lệ") from exc
    if not number.is_finite():
        raise ValueError("Giá trị không hữu hạn")
    return number


def persist(run: Run) -> None:
    root = Path(os.getenv("ARTIFACT_DIR", "artifacts"))
    root.mkdir(parents=True, exist_ok=True)
    target = root / f"{run.id}.json"
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(run), ensure_ascii=False, indent=2))
    tmp.replace(target)


def run_agent(scenario: Scenario, mode: str, source: str, db: Database,
              *, provider=None, save: bool = True, max_steps: int | None = None,
              max_repairs: int | None = None) -> Run:
    if mode not in MODES or source not in {"live", "replay"}:
        raise ValueError("Mode hoặc provider không hợp lệ")
    run = Run(uuid4().hex, mode, source, scenario.id)
    start = monotonic()
    steps = max_steps if max_steps is not None else int(os.getenv("MAX_AGENT_STEPS", "5"))
    repairs = max_repairs if max_repairs is not None else int(os.getenv("MAX_REPAIR_ATTEMPTS", "2"))
    steps, repairs = max(1, min(steps, 10)), max(0, min(repairs, 5))
    deadline = start + max(1, min(float(os.getenv("RUN_TIMEOUT_SECONDS", "60")), 120))
    timeout = max(1, min(float(os.getenv("LLM_TIMEOUT_SECONDS", "15")), 30))
    history = messages(scenario, mode)
    run.event("Context", "PASS", "Schema + tri thức" if mode in "BCD" else "Schema cơ bản")
    try:
        if source == "live" and scenario.fault != "none":
            raise ProviderFailure("Kịch bản lỗi chủ động chỉ được chạy với Replay")
        engine = provider or (Replay() if source == "replay" else Live())
        for attempt in range(steps):
            remaining = deadline - monotonic()
            if remaining <= 0:
                run.reason = "Hết thời gian thực thi"
                break
            run.calls += 1
            response = engine.respond(scenario, mode, history, attempt, min(timeout, remaining))
            run.models.append(response.model)
            if response.tokens is not None:
                run.tokens = (run.tokens or 0) + response.tokens
            action = response.action
            history.append({"role": "assistant", "content": action.model_dump_json()})
            run.event("LLM action", "PASS", action.action, model=response.model)
            if action.action == "inspect_schema":
                if mode not in "CD":
                    run.reason = "Mode này không có quyền gọi tool"
                    break
                try:
                    schema = db.schema()
                except psycopg.Error as exc:
                    run.reason = "Không đọc được schema"
                    run.event("Inspect schema", "FAIL", type(exc).__name__)
                    break
                run.event("Inspect schema", "PASS", schema)
                history.append({"role": "user", "content": "Tool result: " + schema})
                continue
            run.sql = action.sql
            # Never retain a formerly failed numeric candidate as the final verified value.
            run.value = None
            try:
                result = db.execute(action.sql)
                run.event("SQL policy", "PASS", "Read-only SELECT trên bảng cho phép")
                actual = scalar(result)
                run.event("Execute SQL" if mode in "CD" else "External evaluation execution",
                          "PASS", str(actual), sql=run.sql)
            except PolicyError as exc:
                run.status, run.reason = "BLOCKED", str(exc)
                run.event("SQL policy", "BLOCKED", run.reason, sql=run.sql)
                break
            except (psycopg.Error, ValueError) as exc:
                run.event("SQL execution", "FAIL", type(exc).__name__)
                feedback = "Truy vấn lỗi hoặc không trả một scalar hợp lệ. Sửa SQL."
            else:
                if mode != "D":
                    run.status, run.value = "UNVERIFIED", str(actual)
                    run.reason = "Chưa có kiểm chứng bắt buộc"
                    break
                try:
                    expected, details = db.reference(scenario)
                except psycopg.Error as exc:
                    run.reason = "Verifier không truy cập được nguồn dữ liệu"
                    run.event("Verify", "FAIL", type(exc).__name__)
                    break
                run.evidence = {"actual": str(actual), "reference": str(expected), **details}
                try:
                    validate_sql(run.sql, require_revenue_sources=True)
                    has_sources = True
                except PolicyError:
                    has_sources = False
                if actual == expected and has_sources and monotonic() < deadline:
                    run.status, run.value = "VERIFIED", str(actual)
                    run.event("Verify", "PASS", "Khớp giá trị tham chiếu độc lập")
                    break
                run.event("Verify", "FAIL", "Không khớp tham chiếu hoặc thiếu nguồn/đã quá hạn", actual=str(actual))
                feedback = ("Kết quả không khớp định nghĩa doanh thu thuần. Kiểm tra phiên bản mới nhất, "
                            "trạng thái, kỳ báo cáo, refund và fan-out. Không được đoán giá trị.")
            if mode != "D" or run.repairs >= repairs or attempt + 1 >= steps:
                run.reason = "Hết ngân sách sửa lỗi" if mode == "D" else "Thực thi thất bại"
                break
            run.repairs += 1
            run.event("Feedback", "RETRY", feedback)
            history.append({"role": "user", "content": feedback})
        else:
            run.reason = "Hết ngân sách bước thực thi"
    except ProviderFailure as exc:
        run.reason = str(exc)
        run.event("Provider", "FAIL", run.reason)
    finally:
        run.latency_ms = int((monotonic() - start) * 1000)
        run.event("Complete", run.status, run.reason)
        if save:
            try:
                persist(run)
            except OSError:
                # No success without reproducible evidence in the persisted demo.
                run.status, run.value = "FAILED", None
                run.reason = "Không lưu được execution trace"
                run.event("Persist trace", "FAIL", run.reason)
        logger.info("run=%s mode=%s source=%s status=%s latency_ms=%d", run.id, mode,
                    source, run.status, run.latency_ms)
    return run
