"""Fail-closed SQL gateway for this bounded teaching workload, not a general sandbox."""
import sqlglot
from sqlglot import exp
from sqlglot.optimizer.scope import traverse_scope


class PolicyError(ValueError):
    pass


TABLES = {"orders", "refunds"}
FUNCTIONS = {"SUM", "COUNT", "MAX", "MIN", "COALESCE", "ROW_NUMBER", "CAST", "ROUND", "ABS", "AVG", "AND", "OR", "CASE", "IF"}


def validate_sql(sql: str, *, require_revenue_sources: bool = False) -> str:
    if not sql.strip() or len(sql) > 8000:
        raise PolicyError("SQL trống hoặc quá dài")
    try:
        statements = sqlglot.parse(sql, read="postgres")
    except sqlglot.errors.ParseError as exc:
        raise PolicyError("SQL không phân tích được") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise PolicyError("Chỉ cho phép một SELECT")
    tree = statements[0]
    if any(not node.expressions for node in tree.find_all(exp.Select)):
        raise PolicyError("SELECT phải có cột kết quả")
    forbidden = {"insert", "update", "delete", "drop", "alter", "create", "command",
                 "copy", "into", "lock", "transaction", "merge", "grant", "revoke",
                 "execute", "set", "placeholder", "parameter", "dot"}
    if any(node.key.lower() in forbidden for node in tree.walk()):
        raise PolicyError("SQL chứa thao tác hoặc biểu thức không được phép")
    for func in tree.find_all(exp.Func):
        if func.sql_name().upper() not in FUNCTIONS:
            raise PolicyError(f"Hàm không được phép: {func.sql_name()}")
    try:
        sources = [source for scope in traverse_scope(tree) for _, source in scope.selected_sources.values()]
    except Exception as exc:
        raise PolicyError("Không xác minh được phạm vi SQL") from exc
    seen = set()
    for source in sources:
        if isinstance(source, exp.Table):
            if not isinstance(source.this, exp.Identifier):
                raise PolicyError("Không cho phép table function")
            if source.catalog or source.db not in ("", "demo") or source.name not in TABLES:
                raise PolicyError("Bảng ngoài phạm vi cho phép")
            seen.add(source.name)
    if require_revenue_sources and not TABLES.issubset(seen):
        raise PolicyError("Kiểm chứng doanh thu cần cả orders và refunds")
    # Send canonical AST output, not untrusted original text/comments.
    return tree.sql(dialect="postgres", comments=False)
