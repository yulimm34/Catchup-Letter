"""오케스트레이터 실행 모니터링 (관리자용)

실행 목록 → 실행 하나를 고르면 그 실행의 로그를 시간 순서대로 보여 준다.
DB(orchestrator_runs / orchestrator_logs)를 먼저 읽고, 연결이 안 되면 로컬 logs/ 를 읽는다.
그래서 와이파이가 끊긴 상태에서도 방금 실패한 실행을 확인할 수 있다.

접근 제한: .env 의 MONITOR_PASSWORD 또는 secrets.toml 의 [monitor] password 가 있으면 비밀번호를 묻는다.
"""

import os
from datetime import datetime

import pandas as pd
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from orchestrator import run_log  # noqa: E402

st.set_page_config(page_title="실행 모니터링 · 케첩레터", page_icon="🐱", layout="wide")

RED, AMBER, INK, MUTED, LINE = "#E9282D", "#B7791F", "#1F1A19", "#8A8380", "#EDE8E6"

st.markdown(f"""
<style>
.block-container {{ padding-top: 28px; max-width: 1280px; }}
h1 {{ font-size: 26px !important; color: {INK}; letter-spacing: -0.02em; }}
.mon-sub {{ color: {MUTED}; font-size: 14px; margin: -8px 0 18px; }}
.mon-run {{ border-left: 4px solid {LINE}; padding: 6px 0 6px 14px; margin: 8px 0 14px; }}
.mon-run.failed {{ border-color: {RED}; }}
.mon-run.warn {{ border-color: {AMBER}; }}
.mon-run b {{ font-size: 17px; color: {INK}; }}
.mon-run span {{ color: {MUTED}; font-size: 13px; }}
</style>
""", unsafe_allow_html=True)


# ---------------------------------------------------------------
# 접근 제한
# ---------------------------------------------------------------

def _password():
    try:
        secret = (st.secrets.get("monitor") or {}).get("password")
    except Exception:
        secret = None
    return secret or os.getenv("MONITOR_PASSWORD")


required = _password()
if required and not st.session_state.get("monitor_ok"):
    st.title("실행 모니터링")
    typed = st.text_input("관리자 비밀번호", type="password")
    if typed:
        if typed == required:
            st.session_state["monitor_ok"] = True
            st.rerun()
        st.error("비밀번호가 맞지 않습니다.")
    st.stop()


# ---------------------------------------------------------------
# 데이터
# ---------------------------------------------------------------

@st.cache_data(ttl=10, show_spinner=False)
def load_runs(limit: int, source: str):
    rows, used = run_log.read_runs(limit=limit, source=source)
    return rows, used


@st.cache_data(ttl=10, show_spinner=False)
def load_logs(run_id: str, source: str):
    return run_log.read_logs(run_id, source=source)


def fmt_time(value) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(
            run_log_tz()).strftime("%m-%d %H:%M:%S")
    except ValueError:
        return str(value)[:19]


def run_log_tz():
    from orchestrator.common import KST
    return KST


STATUS_KO = {
    "success": "성공", "failed": "실패", "insufficient_results": "결과 없음",
    "need_user_input": "되묻기", "waiting": "승인 대기",
}


# ---------------------------------------------------------------
# 머리
# ---------------------------------------------------------------

st.title("실행 모니터링")

top = st.columns([1.2, 1.2, 1.2, 1, 1.4])
source_label = top[0].selectbox("읽을 곳", ["자동 (DB → 로컬)", "DB", "로컬 파일"], index=0)
source = {"자동 (DB → 로컬)": "auto", "DB": "db", "로컬 파일": "file"}[source_label]
limit = top[1].selectbox("최근 실행", [30, 100, 300], index=0)
level_filter = top[2].multiselect("로그 레벨", ["INFO", "WARN", "ERROR"], default=["INFO", "WARN", "ERROR"])
if top[3].button("새로고침", use_container_width=True):
    st.cache_data.clear()
    st.rerun()

pending = [r for r in run_log.load_local_runs() if not r["run"].get("synced")]
if top[4].button(f"미전송 로그 DB에 올리기 ({len(pending)})", use_container_width=True,
                 disabled=not pending or not run_log.db_enabled()):
    result = run_log.sync_pending()
    if result["synced"]:
        st.success(f"{result['synced']}건을 DB에 올렸습니다.")
    if result["failed"]:
        st.error(f"올리지 못했습니다: {result['error']}")
    st.cache_data.clear()

try:
    runs, used = load_runs(limit, source)
except Exception as error:
    st.error(f"DB를 읽지 못했습니다: {error}. '로컬 파일'로 바꿔 확인하세요.")
    st.stop()

where = "DB" if used == "db" else f"로컬 파일 ({run_log.log_dir().resolve()})"
note = " · DB 연결이 안 돼 로컬 기록을 보여 줍니다" if source == "auto" and used == "file" and run_log.db_enabled() else ""
st.markdown(f'<p class="mon-sub">{where}에서 읽음{note} · 미전송 {len(pending)}건</p>',
            unsafe_allow_html=True)

if not runs:
    st.info("아직 기록된 실행이 없습니다. 검색을 한 번 하거나 "
            "`python -X utf8 scripts/network_drop_test.py --simulate` 를 실행해 보세요.")
    st.stop()

df = pd.DataFrame(runs)
for col in ("error_kind", "error_count", "warn_count", "duration_ms", "message", "step_count"):
    if col not in df:
        df[col] = None

graphs = sorted(df["graph"].dropna().unique().tolist())
f1, f2 = st.columns(2)
graph_pick = f1.multiselect("그래프", graphs, default=graphs)
status_pick = f2.multiselect("상태", sorted(df["status"].unique()), default=sorted(df["status"].unique()))
df = df[df["graph"].isin(graph_pick) & df["status"].isin(status_pick)]

# 요약 숫자
m = st.columns(4)
m[0].metric("실행", f"{len(df)}건")
m[1].metric("실패", f"{(df['status'] == 'failed').sum()}건")
m[2].metric("네트워크 오류", f"{(df['error_kind'] == 'network').sum()}건")
avg = df["duration_ms"].dropna()
m[3].metric("평균 소요", f"{avg.mean() / 1000:.2f}초" if len(avg) else "-")

# ---------------------------------------------------------------
# 실행 목록
# ---------------------------------------------------------------

table = pd.DataFrame({
    "시작": df["started_at"].map(fmt_time),
    "그래프": df["graph"],
    "상태": df["status"].map(lambda s: STATUS_KO.get(s, s)),
    "오류종류": df["error_kind"].fillna(""),
    "소요(ms)": df["duration_ms"],
    "ERROR": df["error_count"].fillna(0).astype(int),
    "WARN": df["warn_count"].fillna(0).astype(int),
    "run_id": df["run_id"],
    "메시지": df["message"].fillna("").str.slice(0, 80),
}).reset_index(drop=True)


def color_status(value):
    if value == "실패":
        return f"color: {RED}; font-weight: 600"
    if value in ("결과 없음", "되묻기"):
        return f"color: {AMBER}"
    return ""


st.subheader("실행 목록")
event = st.dataframe(
    table.style.map(color_status, subset=["상태"]),
    use_container_width=True, hide_index=True, height=min(38 * (len(table) + 1), 420),
    on_select="rerun", selection_mode="single-row",
)
picked = event.selection.rows if event and event.selection else []
run_id = table.loc[picked[0], "run_id"] if picked else table.loc[0, "run_id"]
run = df[df["run_id"] == run_id].iloc[0].to_dict()

# ---------------------------------------------------------------
# 실행 하나의 로그
# ---------------------------------------------------------------

logs = load_logs(run_id, source if used == "db" else "file")
kind = "failed" if run["status"] == "failed" else "warn" if run.get("warn_count") else ""
st.markdown(
    f'<div class="mon-run {kind}"><b>{run["graph"]} · {STATUS_KO.get(run["status"], run["status"])}</b><br>'
    f'<span>run_id {run_id} · 시작 {fmt_time(run["started_at"])} · {int(run.get("duration_ms") or 0):,}ms · '
    f'로그 {len(logs)}줄</span></div>', unsafe_allow_html=True)
if run.get("message"):
    (st.error if run["status"] == "failed" else st.caption)(run["message"])

if not logs:
    st.info("이 실행의 로그 줄을 찾지 못했습니다.")
    st.stop()

ldf = pd.DataFrame(logs)
ldf = ldf[ldf["level"].isin(level_filter)]

tab_table, tab_raw, tab_nodes = st.tabs(["로그", "원문 (복사용)", "노드별 소요 시간"])

with tab_table:
    view = pd.DataFrame({
        "시각": ldf["ts"].map(lambda t: str(t).replace("T", " ")[11:23]),
        "+ms": ldf["elapsed_ms"],
        "레벨": ldf["level"],
        "에이전트": ldf["agent"],
        "단계": ldf["stage"],
        "메시지": ldf["message"],
    })

    def color_level(value):
        return {"ERROR": f"color: {RED}; font-weight: 600", "WARN": f"color: {AMBER}"}.get(value, "")

    st.dataframe(view.style.map(color_level, subset=["레벨"]), use_container_width=True,
                 hide_index=True, height=min(36 * (len(view) + 1), 640))

    traces = [row for row in logs if row.get("trace")]
    for row in traces:
        with st.expander(f"디버깅: #{row['seq']} {row['agent']} · {row.get('error_kind') or ''}"):
            st.code(row["trace"], language="text")

with tab_raw:
    lines = [run_log.format_line(run["graph"], {**row, "elapsed_ms": int(row.get("elapsed_ms") or 0),
                                                "ts": str(row["ts"])})
             for row in logs if row["level"] in level_filter]
    st.code("\n".join(lines), language="text")
    st.download_button("이 실행 로그 내려받기 (.log)", "\n".join(lines),
                       file_name=f"run_{run_id}.log", mime="text/plain")

with tab_nodes:
    nodes = [row for row in logs if row["stage"] == "node_end" and row.get("duration_ms") is not None]
    if nodes:
        chart = pd.DataFrame({
            "노드": [f"{i + 1}. {row.get('node')}" for i, row in enumerate(nodes)],
            "소요(ms)": [row["duration_ms"] for row in nodes],
        }).set_index("노드")
        st.bar_chart(chart, horizontal=True, color=INK)
    else:
        st.caption("노드 기록이 없습니다.")
