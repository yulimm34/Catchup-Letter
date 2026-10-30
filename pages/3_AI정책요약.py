# 사용자가 실제 웹앱에서 정책을 선택하고 AI 요약을 생성할 수 있는 페이지
"""
Catch-Up Letter - STEP 4-2 AI 정책 요약 화면

주요 기능:
1. 추천 페이지에서 전달받은 정책 자동 선택
2. 일반 AI 요약 생성
3. LangGraph 기반 요약·검증·재작성
4. 각 회차의 검증 이력 표시
5. 소식지에 요약 결과 추가
6. 기존 소식지 목록 확인 및 삭제

주의:
- Agent 검증 실패 결과는 소식지에 추가할 수 없다.
- 일반 요약은 검증 전 초안으로 구분한다.
- 자동 검증 통과는 최종 발송 승인이 아니다.
"""

import streamlit as st

from src.database import get_policies
from src.application_status import review_application_status
from src.policy_summarizer import summarize_policy
from src.policy_agent import run_policy_agent



# 1. 세션 상태 초기화
if "newsletter_items" not in st.session_state:
    st.session_state["newsletter_items"] = {}

if "policy_summary" not in st.session_state:
    st.session_state["policy_summary"] = None

if "summary_policy_id" not in st.session_state:
    st.session_state["summary_policy_id"] = None

if "agent_result" not in st.session_state:
    st.session_state["agent_result"] = None

if "summary_mode" not in st.session_state:
    st.session_state["summary_mode"] = None



# 2. 정책 조회 및 선택
st.title("✨ AI 청년정책 요약")
st.caption(
    "gpt-4o-mini로 정책을 요약하거나 "
    "LangGraph Agent를 통해 원문 대조 검증을 진행합니다."
)

policies = get_policies()

if not policies:
    st.warning("SQLite에 저장된 정책이 없습니다.")
    st.stop()

policy_map = {
    str(policy["policy_id"]): policy
    for policy in policies
    if policy.get("policy_id") is not None
}

policy_ids = list(policy_map.keys())

if not policy_ids:
    st.warning("선택할 수 있는 정책이 없습니다.")
    st.stop()

# 추천 페이지에서 전달받은 정책 ID
requested_id = st.session_state.pop(
    "selected_summary_policy_id",
    None,
)

if requested_id is not None:
    requested_id = str(requested_id)

if requested_id in policy_map:
    st.session_state["summary_selected_widget"] = requested_id

if (
    st.session_state.get("summary_selected_widget")
    not in policy_map
):
    st.session_state["summary_selected_widget"] = policy_ids[0]

selected_id = st.selectbox(
    "요약할 정책 선택",
    options=policy_ids,
    format_func=lambda pid: policy_map[pid]["policy_name"],
    key="summary_selected_widget",
)

policy = policy_map[selected_id]

# 정책을 변경했을 때 이전 결과를 지움
if st.session_state["summary_policy_id"] != selected_id:

    st.session_state["policy_summary"] = None
    st.session_state["agent_result"] = None
    st.session_state["summary_mode"] = None
    st.session_state["summary_policy_id"] = selected_id



# 3. 선택한 정책 기본 정보
application = review_application_status(policy)

st.divider()

st.subheader(policy["policy_name"])

st.write(
    f"**신청 기간 상태:** {application['status']}"
)

st.write(application["reason"])

if application["status"] == "모집 종료":
    st.warning(
        "저장된 신청 기간이 종료된 정책입니다. "
        "실제 모집 상태는 공식 공고를 확인하세요."
    )

elif application["status"] == "확인 필요":
    st.info(
        "현재 신청 기간을 확정할 수 없습니다. "
        "공식 정책 안내 확인이 필요합니다."
    )

source_url = policy.get("source_url")

if (
    isinstance(source_url, str)
    and source_url.strip().startswith(("https://", "http://"))
):
    st.link_button(
        "공식 정책 안내 확인",
        source_url.strip(),
    )



# 4. 요약 생성 방식 선택
st.divider()
st.subheader("AI 요약 생성")

st.caption(
    "Agent 검증 방식은 요약 후 원문 대조 검증을 수행하고, "
    "필요하면 최대 1회 재작성합니다."
)

col1, col2 = st.columns(2)

with col1:

    normal_clicked = st.button(
        "일반 AI 요약",
        use_container_width=True,
    )

with col2:

    agent_clicked = st.button(
        "🔍 Agent 검증 요약",
        type="primary",
        use_container_width=True,
    )



# 5. 일반 AI 요약 생성
if normal_clicked:

    # API 실패 시 이전 결과가 다시 나타나지 않도록 초기화
    st.session_state["policy_summary"] = None
    st.session_state["agent_result"] = None
    st.session_state["summary_mode"] = None

    try:

        with st.spinner("정책 요약을 생성하고 있습니다..."):
            summary = summarize_policy(policy)

        st.session_state["policy_summary"] = summary
        st.session_state["summary_mode"] = "일반 요약"

    except Exception as exc:
        st.error(f"일반 AI 요약 오류: {exc}")



# 6. LangGraph Agent 요약 생성
if agent_clicked:

    st.session_state["policy_summary"] = None
    st.session_state["agent_result"] = None
    st.session_state["summary_mode"] = None

    try:

        with st.spinner(
            "정책 요약을 생성하고 원문과 대조하고 있습니다..."
        ):
            agent_result = run_policy_agent(policy)

        st.session_state["agent_result"] = agent_result
        st.session_state["summary_mode"] = "Agent 검증"

        # 검증이 통과된 경우에만 요약을 사용한다.
        if agent_result["status"] == "자동 검증 통과":

            st.session_state["policy_summary"] = (
                agent_result.get("summary")
            )

        else:

            st.warning(
                "Agent 검증을 통과하지 못했습니다. "
                "검증 이력을 확인해 주세요."
            )

    except Exception as exc:
        st.error(f"Agent 실행 오류: {exc}")



# 7. Agent 검증 결과 및 이력
agent_result = st.session_state.get("agent_result")

if agent_result is not None:

    st.divider()
    st.subheader("LangGraph 검증 결과")

    status = agent_result.get(
        "status",
        "검증 실패 - 수동 확인 필요",
    )

    attempts = agent_result.get("attempts", 0)

    if status == "자동 검증 통과":
        st.success("자동 검증을 통과했습니다.")
    else:
        st.error("자동 검증을 통과하지 못했습니다.")

    st.write(f"**최종 상태:** {status}")
    st.write(f"**요약 시도 횟수:** {attempts}회")

    if agent_result.get("error"):
        st.error(
            "실행 오류: "
            + str(agent_result["error"])
        )

    history = agent_result.get("history") or []

    st.markdown("#### 검증 이력")

    if not history:
        st.info("검증 이력이 없습니다.")

    for record in history:

        attempt = record.get("attempt", "?")
        validation = record.get("validation") or {}
        recorded_summary = record.get("summary") or {}

        passed = validation.get("passed") is True

        with st.expander(
            f"{attempt}차 검증 "
            f"({'통과' if passed else '실패'})"
        ):

            st.markdown("**당시 정책 요약**")

            for field, label in [
                ("summary", "정책 소개"),
                ("benefit_summary", "지원 내용"),
                ("eligibility_summary", "지원 대상"),
                ("cautions", "주의사항"),
            ]:

                st.write(
                    f"**{label}:** "
                    f"{recorded_summary.get(field, '정보 없음')}"
                )

            st.markdown("**검증 의견**")

            issues = validation.get("issues") or []

            if issues:
                for issue in issues:
                    st.write(f"- {issue}")
            else:
                st.write("보고된 검증 문제가 없습니다.")

    st.caption(
        "검증 이력은 현재 Streamlit 세션에 보관됩니다. "
        "AI 검증 통과는 공식 공고의 사실 확인이나 "
        "발송 승인을 의미하지 않습니다."
    )



# 8. 최종 요약 결과
summary = st.session_state.get("policy_summary")
mode = st.session_state.get("summary_mode")

if summary:

    st.divider()
    st.subheader("💌 정책 요약 초안")

    if mode == "Agent 검증":
        st.success("Agent 자동 검증을 통과한 초안입니다.")
    else:
        st.info(
            "일반 AI 요약입니다. "
            "Agent 자동 검증을 거치지 않았습니다."
        )

    with st.container(border=True):

        st.markdown(f"### {summary['policy_name']}")

        st.write(summary["summary"])

        st.markdown("**지원 내용**")
        st.write(summary["benefit_summary"])

        st.markdown("**지원 대상 및 조건**")
        st.write(summary["eligibility_summary"])

        st.markdown("**신청 기간**")
        st.write(
            summary.get("application_period_text")
            or "공식 안내 확인 필요"
        )

        st.markdown("**추가 확인 사항**")
        st.write(summary["cautions"])

        url = summary.get("source_url") or ""

        if isinstance(url, str) and url.startswith(
            ("https://", "http://")
        ):
            st.link_button("정책 출처 확인", url)

    with st.expander("AI 요약과 원본 데이터 비교"):

        st.markdown("**원본 지원 내용**")
        st.write(
            policy.get("support_content")
            or "원본 정보 없음"
        )

        st.markdown("**원본 자격 조건**")
        st.write(
            policy.get("eligibility_text")
            or "원본 정보 없음"
        )

        st.markdown("**원본 신청 기간**")
        st.write(
            policy.get("application_period_text")
            or "원본 정보 없음"
        )

    st.warning(
        "AI 요약 초안은 사용자의 최종 검토가 필요합니다. "
        "실제 신청 자격과 모집 상태도 별도로 확인하세요."
    )

    
    # 9. 소식지에 정책 담기
    st.subheader("내 소식지에 담기")

    if st.button(
        "이 정책을 소식지에 추가",
        use_container_width=True,
        key=f"add_newsletter_{selected_id}",
    ):

        items = dict(
            st.session_state["newsletter_items"]
        )

        if selected_id in items:

            st.info("이미 소식지에 담긴 정책입니다.")

        elif len(items) >= 5:

            st.warning(
                "한 번에 최대 5개 정책까지 담을 수 있습니다."
            )

        else:

            # 자동 검증 통과와 일반 요약을 구분해 저장
            verification_status = (
                "자동 검증 통과"
                if mode == "Agent 검증"
                else "자동 검증 전"
            )

            items[selected_id] = {
                **summary,
                "application_status_at_add": application["status"],
                "verification_status": verification_status,
                "verification_history": (
                    agent_result.get("history", [])
                    if mode == "Agent 검증"
                    and agent_result is not None
                    else []
                ),
            }

            st.session_state["newsletter_items"] = items

            st.success(
                "정책을 소식지에 추가했습니다."
            )



# 10. 소식지 목록
st.divider()
st.subheader("📮 내 소식지 목록")

items = st.session_state["newsletter_items"]

st.metric("담은 정책", f"{len(items)} / 5건")

if not items:

    st.info("아직 소식지에 담은 정책이 없습니다.")

else:

    for policy_id, item in list(items.items()):

        with st.container(border=True):

            st.markdown(
                f"**{item.get('policy_name', '정책명 없음')}**"
            )

            st.write(
                item.get("summary", "")
            )

            st.caption(
                "자동 검증 상태: "
                + item.get(
                    "verification_status",
                    "자동 검증 전",
                )
            )

            if st.button(
                "소식지에서 제거",
                key=f"remove_newsletter_{policy_id}",
            ):

                updated = dict(
                    st.session_state["newsletter_items"]
                )

                updated.pop(policy_id, None)

                st.session_state["newsletter_items"] = updated

                st.rerun()



# 11. 다른 페이지로 이동
st.divider()

col1, col2 = st.columns(2)

with col1:

    if st.button(
        "← 맞춤 정책 추천",
        use_container_width=True,
    ):

        st.switch_page(
            "pages/2_맞춤정책추천.py"
        )

with col2:

    if st.button(
        "💌 내 소식지 보기",
        type="primary",
        use_container_width=True,
    ):

        st.switch_page(
            "pages/4_내소식지.py"
        )
