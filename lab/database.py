from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

import psycopg

from lab.policy import validate_sql
from lab.scenarios import Scenario


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[tuple[Any, ...]]


class Database:
    def __init__(self, dsn: str = ""):
        self.dsn = dsn

    @contextmanager
    def connection(self):
        with psycopg.connect(self.dsn, connect_timeout=3) as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                cur.execute("SET LOCAL statement_timeout = '3000ms'")
                cur.execute("SET LOCAL search_path = demo, pg_catalog")
            yield conn

    def execute(self, sql: str) -> QueryResult:
        safe_sql = validate_sql(sql)
        with self.connection() as conn, conn.cursor() as cur:
            cur.execute(safe_sql)
            rows = cur.fetchmany(101)
            if len(rows) > 100:
                raise ValueError("Kết quả vượt 100 dòng")
            return QueryResult([column.name for column in cur.description], rows)

    def schema(self) -> str:
        with self.connection() as conn, conn.cursor() as cur:
            cur.execute("""SELECT table_name,column_name,data_type
                           FROM information_schema.columns
                           WHERE table_schema='demo' AND table_name IN ('orders','refunds')
                           ORDER BY table_name,ordinal_position""")
            return "\n".join(f"demo.{table}.{column}: {kind}" for table, column, kind in cur.fetchall())

    def reference(self, scenario: Scenario) -> tuple[Decimal, dict]:
        """Independent reference implementation: derive from source rows in Python."""
        with self.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT order_id,version,amount,status,business_at FROM demo.orders")
            orders = cur.fetchall()
            cur.execute("SELECT refund_id,order_id,amount,status,business_at FROM demo.refunds")
            refunds = cur.fetchall()
        latest = {}
        for order in orders:
            if order[0] not in latest or order[1] > latest[order[0]][1]:
                latest[order[0]] = order
        valid = {key for key, row in latest.items() if row[3] == "Completed"}
        included_orders = [row for key, row in latest.items()
                           if key in valid and scenario.start <= row[4] < scenario.end]
        included_refunds = [row for row in refunds if row[1] in valid and row[3] == "Completed"
                            and scenario.start <= row[4] < scenario.end]
        gross = sum((row[2] for row in included_orders), Decimal(0))
        refunded = sum((row[2] for row in included_refunds), Decimal(0))
        return gross - refunded, {"gross": str(gross), "refunds": str(refunded),
                                  "orders": [row[0] for row in included_orders],
                                  "refund_ids": [row[0] for row in included_refunds]}
