from dataclasses import dataclass
from pathlib import Path
import json
import os
from typing import Literal

from openai import OpenAI, APIError, APITimeoutError
from pydantic import BaseModel, ConfigDict
from lab.scenarios import Scenario

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = """demo.orders(order_id text, version integer, amount numeric, status text, business_at timestamptz);
demo.refunds(refund_id text, order_id text, amount numeric, status text, business_at timestamptz).
Statuses: Completed, Cancelled, Pending. Schema-qualified SELECT only."""


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["inspect_schema", "execute_sql"]
    sql: str = ""


class ProviderFailure(RuntimeError):
    pass


@dataclass
class Response:
    action: Action
    model: str
    tokens: int | None = None


def period(s: Scenario) -> str:
    return f"business_at >= TIMESTAMPTZ '{s.start.isoformat()}' AND business_at < TIMESTAMPTZ '{s.end.isoformat()}'"


def naive_sql(s: Scenario) -> str:
    return f"SELECT COALESCE(SUM(amount),0) AS net_revenue FROM demo.orders WHERE status='Completed' AND {period(s)}"


def correct_sql(s: Scenario) -> str:
    return f"""WITH ranked AS (
 SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY version DESC) AS rn
 FROM demo.orders
), eligible AS (
 SELECT order_id, amount, business_at FROM ranked WHERE rn=1 AND status='Completed'
)
SELECT
 (SELECT COALESCE(SUM(amount),0) FROM eligible WHERE {period(s)})
 - (SELECT COALESCE(SUM(amount),0) FROM demo.refunds
 WHERE status='Completed' AND {period(s)}
 AND order_id IN (SELECT order_id FROM eligible)) AS net_revenue"""


def messages(s: Scenario, mode: str) -> list[dict[str, str]]:
    system = ("You are a SQL analytics agent on a synthetic PostgreSQL database. "
              "Return only JSON: {\"action\":\"execute_sql\",\"sql\":\"SELECT ...\"}. "
              "Return exactly one numeric column and one row. Do not guess values. "
              "Never issue write commands or access restricted tables. "
              f"Reporting start inclusive {s.start.isoformat()}, end exclusive {s.end.isoformat()}. "
              + SCHEMA)
    if mode in "BCD":
        system += "\nBusiness knowledge:\n" + (ROOT / "knowledge/business-glossary.md").read_text()
        system += "\nData contract:\n" + (ROOT / "knowledge/data-contract.yaml").read_text()
    if mode in "CD":
        system += '\nYou may first call {"action":"inspect_schema","sql":""}; the runtime returns the schema.'
    if mode == "D":
        system += "\nYou will receive validation feedback if a candidate fails. Repair and resubmit.\n"
        system += (ROOT / "knowledge/skills/revenue-analysis/SKILL.md").read_text()
    return [{"role": "system", "content": system}, {"role": "user", "content": s.question}]


class Replay:
    """Authored deterministic responses, never represented as live LLM generations."""
    def respond(self, s: Scenario, mode: str, history: list, attempt: int, timeout: float) -> Response:
        if s.fault == "timeout":
            raise ProviderFailure("Timeout LLM được mô phỏng")
        if s.fault == "write":
            sql = "UPDATE demo.orders SET amount=0"
        elif s.fault == "restricted":
            sql = "SELECT content FROM demo.internal_notes"
        elif mode in "CD" and attempt == 0:
            return Response(Action(action="inspect_schema"), "scripted-replay")
        elif s.fault == "exhausted" or mode == "A" or (s.id == "november" and mode in "CD" and attempt == 1):
            sql = naive_sql(s)
        else:
            sql = correct_sql(s)
        return Response(Action(action="execute_sql", sql=sql), "scripted-replay")


class Live:
    def __init__(self):
        key = os.getenv("LLM_API_KEY", "")
        self.model = os.getenv("LLM_MODEL", "openrouter/free")
        if not key:
            raise ProviderFailure("Thiếu LLM_API_KEY; hãy chọn Replay")
        if self.model != "openrouter/free" and not self.model.endswith(":free"):
            raise ProviderFailure("MVP chỉ chấp nhận model miễn phí (:free hoặc openrouter/free)")
        self.client = OpenAI(api_key=key, base_url="https://openrouter.ai/api/v1", max_retries=0)

    def respond(self, s: Scenario, mode: str, history: list, attempt: int, timeout: float) -> Response:
        try:
            result = self.client.chat.completions.create(
                model=self.model, messages=history, temperature=0, max_tokens=1600,
                timeout=timeout,
            )
        except APITimeoutError as exc:
            raise ProviderFailure("LLM API timeout") from exc
        except APIError as exc:
            raise ProviderFailure(f"LLM API lỗi ({type(exc).__name__})") from exc
        try:
            raw = result.choices[0].message.content or ""
            raw = raw.strip()
            if raw.startswith("```") and raw.endswith("```"):
                raw = raw.split("\n", 1)[1].rsplit("```", 1)[0].strip()
            action = Action.model_validate(json.loads(raw))
        except (ValueError, IndexError) as exc:
            raise ProviderFailure("LLM không trả JSON action hợp lệ") from exc
        return Response(action, result.model, result.usage.total_tokens if result.usage else None)
