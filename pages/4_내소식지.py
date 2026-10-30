
"""
Catch-Up Letter - STEP 3-3 내 소식지 편집 및 미리보기

[주요 기능]
1. AI 요약 페이지에서 담은 정책 목록 조회
2. 소식지 제목·인사말·마무리 문구 편집
3. 정책별 요약 및 주의사항 편집
4. 정책별 소식지 제외 기능
5. 여러 정책을 하나의 소식지로 미리보기
6. 텍스트 파일 다운로드

[주의사항]
- 소식지 데이터는 Streamlit 세션에만 저장된다.
- 실제 이메일 발송은 수행하지 않는다.
- 편집 내용은 공식 정책 원문이 아니다.
- 발송 전 출처 및 정책 모집 상태를 재검증해야 한다.
"""

from datetime import date
import re
import streamlit as st

from src.database import get_policies
from src.application_status import review_application_status



# 1. 페이지 설정
st.title("💌 내 소식지")

st.caption(
    "선택한 청년정책을 하나의 뉴스레터로 구성하고 "
    "내용을 직접 편집할 수 있습니다."
)

# 세션에 저장된 정책 목록이 없는 경우 초기화
if "newsletter_items" not in st.session_state:
    st.session_state["newsletter_items"] = {}

# 소식지 제목과 인사말 및 마무리 문구 초기화
if "newsletter_draft" not in st.session_state:
    st.session_state["newsletter_draft"] = {
        "title": "이번 주 나를 위한 청년정책",
        "greeting": (
            "안녕하세요! Catch-Up Letter입니다.\n"
            "나에게 필요한 청년정책을 한눈에 확인해 보세요."
        ),
        "closing": (
            "정책 신청 전 공식 안내 페이지에서 "
            "자격 요건과 신청 기간을 꼭 확인해 주세요.\n"
            "다음에도 유용한 청년정책으로 찾아올게요!"
        ),
    }



# 2. 공통 함수
def display_text(value, default="확인 필요"):
    """None 또는 공백을 안전하게 표시한다."""

    if value is None:
        return default

    text = str(value).strip()

    return text if text else default


def safe_url(value):
    """http 또는 https 형식인 URL만 반환한다."""

    if not isinstance(value, str):
        return None

    value = value.strip()

    if value.startswith(("https://", "http://")):
        return value

    return None


def build_newsletter_text(draft, items, policy_map):
    """
    현재 편집 내용을 이용해 텍스트 소식지를 생성한다.

    AI를 다시 호출하지 않으며,
    실제 공식 정책 정보와 사용자 편집 내용을 구분한다.
    """

    lines = [
        draft["title"],
        "=" * 45,
        "",
        draft["greeting"],
        "",
    ]

    for number, (policy_id, item) in enumerate(
        items.items(),
        start=1,
    ):
        original_policy = policy_map.get(str(policy_id))

        lines.extend([
            f"[{number}] {display_text(item.get('policy_name'))}",
            "",
            display_text(item.get("summary")),
            "",
            "지원 내용",
            display_text(item.get("benefit_summary")),
            "",
            "지원 대상 및 조건",
            display_text(item.get("eligibility_summary")),
            "",
            "추가 확인 사항",
            display_text(item.get("cautions")),
            "",
        ])

        # 신청 기간은 저장된 요약 문장이 아니라 가능한 한 현재 DB 원문을 사용
        if original_policy is not None:
            period = original_policy.get(
                "application_period_text"
            )

            application = review_application_status(
                original_policy,
                today=date.today(),
            )

            source = original_policy.get("source_url")

            lines.extend([
                "신청 기간 원문",
                display_text(period),
                "",
                "신청 기간 검토",
                application["status"],
                "",
            ])

        else:
            # DB에서 정책을 찾지 못하면 과거 상태를 현재 상태로 단정하지 않음
            source = item.get("source_url")

            lines.extend([
                "신청 기간 원문",
                display_text(
                    item.get("application_period_text")
                ),
                "",
                "신청 기간 검토",
                "현재 정책 데이터 확인 필요",
                "",
            ])

        lines.extend([
            "정책 출처",
            safe_url(source) or "공식 안내 확인 필요",
            "",
            "-" * 45,
            "",
        ])

    lines.extend([
        draft["closing"],
        "",
        "※ 본 소식지는 청년정책 정보 안내를 위한 초안입니다.",
        "※ AI 요약 및 사용자 편집 내용은 공식 공고를 대체하지 않습니다.",
        "※ 실제 신청 자격과 접수 상태는 운영기관에서 확인하세요.",
    ])

    return "\n".join(lines)


def filename_for_newsletter():
    """텍스트 파일 다운로드 이름을 만든다."""

    return (
        "catchup_letter_"
        + date.today().strftime("%Y%m%d")
        + ".txt"
    )



# 3. 저장된 정책 데이터 확인
items = st.session_state["newsletter_items"]

# 현재 SQLite에 등록된 정책 원본
policy_map = {
    str(policy["policy_id"]): policy
    for policy in get_policies()
    if policy.get("policy_id") is not None
}

st.metric("소식지에 담은 정책", f"{len(items)} / 5건")

if not items:

    st.info(
        "아직 소식지에 담은 정책이 없습니다. "
        "맞춤 정책을 추천받고 AI 요약을 생성한 다음 "
        "소식지에 추가해 보세요."
    )

    if st.button(
        "✨ AI 정책 요약 페이지로 이동",
        use_container_width=True,
    ):
        st.switch_page("pages/3_AI정책요약.py")

    st.stop()



# 4. 소식지 기본 정보 편집
st.divider()
st.subheader("1. 소식지 기본 정보")

draft = st.session_state["newsletter_draft"]

with st.form("newsletter_basic_form"):

    title = st.text_input(
        "소식지 제목",
        value=draft["title"],
        max_chars=100,
    )

    greeting = st.text_area(
        "인사말",
        value=draft["greeting"],
        height=120,
    )

    closing = st.text_area(
        "마무리 문구",
        value=draft["closing"],
        height=120,
    )

    save_basic = st.form_submit_button(
        "기본 정보 저장",
        type="primary",
        use_container_width=True,
    )

if save_basic:

    if not title.strip():
        st.warning("소식지 제목을 입력해 주세요.")

    else:
        st.session_state["newsletter_draft"] = {
            "title": title.strip(),
            "greeting": greeting.strip(),
            "closing": closing.strip(),
        }

        st.success("소식지 기본 정보를 저장했습니다.")



# 5. 정책별 요약 편집
st.divider()
st.subheader("2. 소식지에 담은 정책")

st.caption(
    "정책별 내용을 직접 수정할 수 있습니다. "
    "수정한 내용은 AI가 생성한 초안을 덮어쓰며, "
    "공식 정책 원본 데이터는 변경하지 않습니다."
)

# 안전한 반복을 위해 목록을 복사
for number, (policy_id, item) in enumerate(
    list(st.session_state["newsletter_items"].items()),
    start=1,
):

    with st.container(border=True):

        st.markdown(
            f"### {number}. {display_text(item.get('policy_name'))}"
        )

        original_policy = policy_map.get(str(policy_id))

        if original_policy is not None:

            application = review_application_status(
                original_policy,
                today=date.today(),
            )

            st.write(
                f"**신청 기간 상태:** {application['status']}"
            )

            if application["status"] == "모집 종료":
                st.warning(
                    "등록된 신청 기간이 종료된 정책입니다. "
                    "현재 모집 중이라고 안내하지 마세요."
                )

            elif application["status"] == "확인 필요":
                st.info(
                    "신청 기간을 확인할 수 없습니다. "
                    "공식 정책 안내를 확인하세요."
                )

        else:
            st.warning(
                "현재 데이터베이스에서 이 정책을 찾을 수 없습니다. "
                "정책 정보를 다시 확인해야 합니다."
            )

        # 정책마다 독립적인 편집 폼 사용
        with st.form(f"edit_policy_{policy_id}"):

            summary = st.text_area(
                "핵심 소개",
                value=item.get("summary", ""),
                height=100,
            )

            benefit = st.text_area(
                "지원 내용",
                value=item.get("benefit_summary", ""),
                height=110,
            )

            eligibility = st.text_area(
                "지원 대상 및 조건",
                value=item.get("eligibility_summary", ""),
                height=110,
            )

            cautions = st.text_area(
                "추가 확인 사항",
                value=item.get("cautions", ""),
                height=100,
            )

            save_item = st.form_submit_button(
                "이 정책의 수정 내용 저장",
                use_container_width=True,
            )

        if save_item:

            updated_items = dict(
                st.session_state["newsletter_items"]
            )

            updated_item = dict(updated_items[policy_id])

            updated_item["summary"] = summary.strip()
            updated_item["benefit_summary"] = benefit.strip()
            updated_item["eligibility_summary"] = eligibility.strip()
            updated_item["cautions"] = cautions.strip()
            # 사용자가 요약 내용을 수정했으므로 이전 자동 검증 결과를 현재 초안에 그대로 적용하지 않음
            updated_item["verification_status"] = "수정 후 재검증 필요"

            updated_items[policy_id] = updated_item

            st.session_state["newsletter_items"] = updated_items

            st.success("정책 내용을 저장했습니다.")

        # 공식 URL 제공
        source = (
            original_policy.get("source_url")
            if original_policy is not None
            else item.get("source_url")
        )

        url = safe_url(source)

        if url:
            st.link_button(
                "공식 정책 안내 확인",
                url,
            )
        else:
            st.warning(
                "저장된 공식 안내 URL이 없습니다."
            )

        # 정책 제거
        if st.button(
            "이 정책을 소식지에서 제거",
            key=f"remove_draft_{policy_id}",
        ):

            updated_items = dict(
                st.session_state["newsletter_items"]
            )

            updated_items.pop(policy_id, None)

            st.session_state["newsletter_items"] = updated_items

            st.rerun()



# 6. 전체 소식지 미리보기
st.divider()
st.subheader("3. 전체 소식지 미리보기")

st.caption(
    "아래 내용은 현재 저장된 편집 내용을 기준으로 "
    "자동 구성됩니다."
)

draft = st.session_state["newsletter_draft"]
items = st.session_state["newsletter_items"]

if not items:
    st.info("미리보기할 정책이 없습니다.")
    st.stop()

with st.container(border=True):

    st.markdown(f"## {display_text(draft['title'])}")

    st.caption(
        "Catch-Up Letter | 청년정책 맞춤 소식지"
    )

    st.write(draft["greeting"])

    st.divider()

    for number, (policy_id, item) in enumerate(
        items.items(),
        start=1,
    ):

        st.markdown(
            f"### {number}. {display_text(item.get('policy_name'))}"
        )

        st.write(
            display_text(item.get("summary"))
        )

        st.markdown("**지원 내용**")
        st.write(
            display_text(item.get("benefit_summary"))
        )

        st.markdown("**지원 대상 및 조건**")
        st.write(
            display_text(item.get("eligibility_summary"))
        )

        st.markdown("**추가 확인 사항**")
        st.write(
            display_text(item.get("cautions"))
        )

        original_policy = policy_map.get(str(policy_id))

        if original_policy is not None:

            application = review_application_status(
                original_policy,
                today=date.today(),
            )

            st.write(
                "**신청 기간:** "
                + display_text(
                    original_policy.get(
                        "application_period_text"
                    )
                )
            )

            st.write(
                f"**신청 기간 검토:** {application['status']}"
            )

            url = safe_url(
                original_policy.get("source_url")
            )

        else:

            st.write(
                "**신청 기간:** "
                + display_text(
                    item.get("application_period_text")
                )
            )

            st.write("**신청 기간 검토:** 현재 정보 확인 필요")

            url = safe_url(item.get("source_url"))

        if url:
            st.link_button(
                f"{number}번 정책 출처 확인",
                url,
            )
        else:
            st.caption("정책 출처 확인 필요")

        st.divider()

    st.write(draft["closing"])

    st.caption(
        "※ AI 요약과 사용자 편집 내용을 포함한 초안입니다. "
        "실제 정책 신청은 공식 공고를 확인해 주세요."
    )



# 7. TXT 파일 다운로드
newsletter_text = build_newsletter_text(
    draft,
    items,
    policy_map,
)

st.download_button(
    label="📄 소식지 텍스트 파일 다운로드",
    data=newsletter_text.encode("utf-8-sig"),
    file_name=filename_for_newsletter(),
    mime="text/plain",
    use_container_width=True,
)

st.info(
    "현재는 편집 및 미리보기 단계입니다. "
    "이메일은 발송되지 않으며, "
    "소식지 데이터는 현재 세션에만 보관됩니다."
)



# 8. 이전 페이지 이동
st.divider()

if st.button(
    "← AI 정책 요약 페이지로 돌아가기",
    use_container_width=True,
):

    st.switch_page("pages/3_AI정책요약.py")
