from dataclasses import asdict
from pathlib import Path
import json
import os

import pandas as pd
import streamlit as st

from lab.database import Database
from lab.evaluation import evaluate
from lab.llm import ROOT, SCHEMA
from lab.runtime import MODES, Run, run_agent
from lab.scenarios import SCENARIOS

st.set_page_config(page_title="Reliable Data Agent Lab", page_icon="◈", layout="wide")
st.markdown("### ICS / DATA & AI ENGINEERING")
st.title("Beyond the Prompt")
st.markdown("Reliable Data Agent Lab · Cùng một bài toán, bốn mức kiểm soát")
db = Database()

with st.sidebar:
    st.header("Thiết lập demo")
    default = os.getenv("LLM_MODE", "replay")
    source = st.radio("Nguồn phản hồi LLM", ["replay", "live"], index=int(default == "live"),
                      format_func=lambda v: "REPLAY · phản hồi dựng sẵn" if v == "replay" else "LIVE · OpenRouter")
    if source == "live":
        st.caption("Model: " + os.getenv("LLM_MODEL", "openrouter/free"))
        if not os.getenv("LLM_API_KEY"):
            st.warning("Chưa có LLM_API_KEY")
    else:
        st.info("Không gọi API. SQL, policy và verifier vẫn chạy thật.")
    st.divider()
    st.caption("Dữ liệu tổng hợp · Chỉ đọc · Không phải benchmark LLM")
    page = st.radio("Màn hình", ["Playground", "Evaluation", "Execution Trace", "Knowledge & Tools"])


def display_run(run: Run):
    status = {"VERIFIED": "✅ Đã kiểm chứng", "UNVERIFIED": "⚠️ Chưa kiểm chứng",
              "BLOCKED": "🛑 Bị chặn", "FAILED": "❌ Thất bại"}[run.status]
    st.markdown(f"**{status}** · {run.provider.upper()} · {MODES[run.mode]}")
    cols = st.columns(4)
    cols[0].metric("Kết quả", run.value if run.value is not None else "—")
    cols[1].metric("Lần gọi mô hình", run.calls)
    cols[2].metric("Số lần sửa", run.repairs)
    cols[3].metric("Thời gian (ms)", run.latency_ms)
    if run.reason:
        st.caption(run.reason)
    if run.sql:
        st.code(run.sql, language="sql")
    if run.evidence:
        with st.expander("Bằng chứng kiểm chứng", expanded=True):
            st.json(run.evidence)
    st.dataframe(pd.DataFrame(run.events)[["step", "event", "status", "detail"]],
                 hide_index=True, width="stretch")
    st.download_button("Tải trace JSON", json.dumps(asdict(run), ensure_ascii=False, indent=2),
                       f"trace-{run.id}.json", mime="application/json", key=f"dl-{run.id}")


if page == "Playground":
    st.subheader("Thử nghiệm Agent")
    allowed = [key for key, v in SCENARIOS.items() if source == "replay" or v.fault == "none"]
    scenario = SCENARIOS[st.selectbox("Kịch bản", allowed, format_func=lambda k: SCENARIOS[k].label)]
    st.info(scenario.question if scenario.fault == "none" else scenario.label + " — phản hồi lỗi dựng sẵn")
    mode = st.radio("Cấu hình Agent", list(MODES), horizontal=True,
                    format_func=lambda m: f"{m} · {MODES[m]}", index=3)
    st.caption("A: sinh SQL · B: thêm tri thức · C: gọi công cụ · D: kiểm chứng và sửa lỗi")
    left, right = st.columns(2)
    run_one = left.button("Chạy Agent", type="primary", width="stretch")
    run_all = right.button("So sánh A–D", width="stretch")
    if run_one or run_all:
        with st.spinner("Đang thực thi..."):
            runs = [run_agent(scenario, m, source, db) for m in (list(MODES) if run_all else [mode])]
        st.session_state["runs"] = runs
    runs = st.session_state.get("runs", [])
    if runs:
        if len(runs) > 1:
            for col, run in zip(st.columns(len(runs)), runs):
                col.metric(f"{run.mode} · {MODES[run.mode]}", run.value or "—")
                col.caption(run.status)
        selected = st.selectbox("Chi tiết lần chạy", range(len(runs)), format_func=lambda i: runs[i].mode)
        display_run(runs[selected])
elif page == "Evaluation":
    st.subheader("Kiểm thử và hồi quy")
    st.caption("Evaluation đối chiếu kết quả thực tế; Replay không đo năng lực LLM.")
    modes = st.multiselect("Cấu hình", list(MODES), default=list(MODES))
    ids = st.multiselect("Test case", list(SCENARIOS), default=list(SCENARIOS),
                         format_func=lambda k: SCENARIOS[k].label)
    if st.button("Chạy bộ kiểm thử Replay", type="primary", disabled=not modes or not ids):
        try:
            with st.spinner("Chạy SQL và chấm kết quả..."):
                st.session_state["evaluation"] = evaluate(db, ids, modes)
        except Exception as exc:
            st.error(f"Không thể chạy evaluation: {type(exc).__name__}. Kiểm tra database.")
    if st.session_state.get("evaluation"):
        frame = pd.DataFrame(st.session_state["evaluation"])
        cols = st.columns(3)
        cols[0].metric("Test đạt / tổng", f"{frame['pass'].sum()}/{len(frame)}")
        cols[1].metric("Policy blocked", int(frame.policy_blocked.sum()))
        cols[2].metric("LLM actions", int(frame.calls.sum()))
        summary = frame.groupby("mode").agg(passed=("pass", "sum"), total=("pass", "size"))
        st.bar_chart(summary.assign(pass_rate=summary.passed/summary.total)[["pass_rate"]])
        st.dataframe(frame, hide_index=True, width="stretch")
        st.download_button("Tải CSV", frame.to_csv(index=False), "evaluation.csv", "text/csv")
elif page == "Execution Trace":
    st.subheader("Nhật ký thực thi")
    files = sorted(Path(os.getenv("ARTIFACT_DIR", "artifacts")).glob("*.json"),
                   key=lambda p: p.stat().st_mtime, reverse=True)[:100]
    if not files:
        st.info("Chạy Playground hoặc Evaluation để tạo trace.")
    else:
        selected = st.selectbox("Run ID", files, format_func=lambda p: p.stem)
        display_run(Run(**json.loads(selected.read_text())))
else:
    st.subheader("Tri thức · Tools · Policy")
    st.code(SCHEMA, language="sql")
    for file in ["business-glossary.md", "data-contract.yaml", "skills/revenue-analysis/SKILL.md"]:
        with st.expander(file, expanded=True):
            st.code((ROOT / "knowledge" / file).read_text(), language="yaml" if file.endswith("yaml") else "markdown")
    st.markdown("**Tool gateway:** Inspect schema · Execute read-only SQL\n\n"
                "**Policy:** SQL AST allowlist, PostgreSQL role, read-only transaction, timeout, giới hạn dòng.\n\n"
                "**Verifier:** tính độc lập từ dữ liệu nguồn bằng Python Decimal. "
                "Chỉ xác minh chỉ tiêu và kỳ báo cáo đã chọn.")
