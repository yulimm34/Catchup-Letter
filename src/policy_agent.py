# LangGraph로 세 개의 노드(summarize, validate, finalize)와 조건부 재작성 경로 정의


"""
Catch-Up Letter - LangGraph 정책 요약 검증 Agent

STEP 4-2

실행 흐름:

START
  ↓
summarize
  ↓
validate
  ├── 통과 → finalize
  ├── 실패 → rewrite → validate
  └── 오류 → finalize
  ↓
END

기능:
- 최초 요약 생성
- 원문 대비 검증
- 검증 피드백을 반영한 재작성
- 최대 1회 재작성
- 검증 이력 저장
- 자동 검증 통과 여부 기록

자동 검증 통과는 사용자 최종 승인을 의미하지 않는다.
"""

from typing import Optional, TypedDict

from langgraph.graph import StateGraph, START, END

from src.policy_summarizer import summarize_policy
from src.policy_validator import validate_policy_summary
from src.policy_rewriter import rewrite_policy_summary


MAX_REWRITES = 1


class PolicyAgentState(TypedDict, total=False):
    """LangGraph 노드들이 공유하는 상태."""

    policy: dict
    summary: dict
    validation: dict
    attempts: int
    status: str
    error: Optional[str]

    # 모든 검증 회차의 기록
    history: list


def build_policy_agent(
    summarizer=None,
    validator=None,
    rewriter=None,
):
    """
    LangGraph 정책 검증 Agent 생성.

    각 함수를 주입할 수 있어
    API 호출 없이 테스트할 수 있다.
    """

    if summarizer is None:
        summarizer = summarize_policy

    if validator is None:
        validator = validate_policy_summary

    if rewriter is None:

        # 운영 환경에서는 실제 피드백 기반 재작성 함수를 사용한다.
        if summarizer is summarize_policy:
            rewriter = rewrite_policy_summary

        else:
            # 이전 STEP 4-1 단위 테스트와의 호환성 유지.
            # 테스트에서 요약기를 주입했다면 재작성도
            # 해당 가짜 요약기를 사용한다.
            def rewriter(policy, previous_summary, issues):
                return summarizer(policy)

    # ========================================================
    # 1. 최초 요약 노드
    # ========================================================

    def summarize_node(state: PolicyAgentState):
        """최초 정책 요약을 생성한다."""

        attempts = state.get("attempts", 0) + 1

        try:
            summary = summarizer(state["policy"])

            if not isinstance(summary, dict) or not summary:
                raise ValueError(
                    "정책 요약 결과가 비어 있습니다."
                )

            return {
                "summary": summary,
                "attempts": attempts,
                "error": None,
            }

        except Exception as exc:

            return {
                "summary": {},
                "attempts": attempts,
                "error": str(exc),
            }

    # ========================================================
    # 2. 검증 노드
    # ========================================================

    def validate_node(state: PolicyAgentState):
        """정책 원문과 요약 결과를 비교한다."""

        history = list(state.get("history") or [])
        attempts = state.get("attempts", 0)

        # 이전 요약 또는 재작성에서 오류가 발생했다면
        # 검증 API를 호출하지 않고 실패로 처리한다.
        if state.get("error"):

            validation = {
                "passed": False,
                "issues": [
                    "요약 생성 또는 재작성 오류로 검증하지 못했습니다."
                ],
            }

        else:

            try:

                validation = validator(
                    state["policy"],
                    state["summary"],
                )

                # 검증 결과 구조 확인
                if (
                    not isinstance(validation, dict)
                    or type(validation.get("passed")) is not bool
                    or not isinstance(validation.get("issues"), list)
                    or not all(
                        isinstance(issue, str)
                        for issue in validation["issues"]
                    )
                ):
                    raise ValueError(
                        "검증 결과 형식이 올바르지 않습니다."
                    )

                validation = {
                    "passed": (
                        validation["passed"]
                        and not validation["issues"]
                    ),
                    "issues": validation["issues"],
                }

            except Exception as exc:

                validation = {
                    "passed": False,
                    "issues": [
                        f"자동 검증 실패: {exc}"
                    ],
                }

                # API 오류는 재작성으로 해결할 수 없으므로
                # 즉시 종료할 수 있게 기록한다.
                return {
                    "validation": validation,
                    "error": str(exc),
                    "history": history + [{
                        "attempt": attempts,
                        "summary": dict(
                            state.get("summary") or {}
                        ),
                        "validation": validation,
                    }],
                }

        # 검증할 당시의 요약과 의견을 함께 보관한다.
        history.append({
            "attempt": attempts,
            "summary": dict(
                state.get("summary") or {}
            ),
            "validation": validation,
        })

        return {
            "validation": validation,
            "history": history,
        }

    # ========================================================
    # 3. 검증 결과에 따른 다음 노드 선택
    # ========================================================

    def route_after_validation(state: PolicyAgentState):
        """검증 결과에 따라 재작성 또는 종료를 결정한다."""

        validation = state.get("validation") or {}

        if validation.get("passed") is True:
            return "finalize"

        # API 오류 시 불필요한 재호출 방지
        if state.get("error"):
            return "finalize"

        # 최초 생성 1회 + 재작성 최대 1회
        if state.get("attempts", 0) < 1 + MAX_REWRITES:
            return "rewrite"

        return "finalize"

    # ========================================================
    # 4. 검증 피드백 기반 재작성 노드
    # ========================================================

    def rewrite_node(state: PolicyAgentState):
        """검증 의견을 반영해 기존 요약을 재작성한다."""

        attempts = state.get("attempts", 0) + 1

        previous_summary = state.get("summary") or {}
        validation = state.get("validation") or {}
        issues = validation.get("issues") or []

        # 검증기가 통과하지 않았지만 문제 목록을 주지 않은 경우
        if not issues:
            issues = [
                "정책 원문과 요약을 다시 비교하고, "
                "지원 내용·대상·금액·기간의 정확성을 확인하세요."
            ]

        try:
            revised = rewriter(
                state["policy"],
                previous_summary,
                issues,
            )

            if not isinstance(revised, dict) or not revised:
                raise ValueError(
                    "재작성 결과가 비어 있습니다."
                )

            return {
                "summary": revised,
                "attempts": attempts,
                "error": None,
            }

        except Exception as exc:

            # 재작성 오류 시 앞선 잘못된 요약이
            # 검증 통과된 것처럼 보이지 않게 한다.
            return {
                "summary": {},
                "attempts": attempts,
                "error": str(exc),
            }

    # ========================================================
    # 5. 최종 상태 결정
    # ========================================================

    def finalize_node(state: PolicyAgentState):
        """자동 검증 결과에 따라 최종 상태를 결정한다."""

        validation = state.get("validation") or {}

        passed = (
            validation.get("passed") is True
            and not state.get("error")
        )

        if passed:
            status = "자동 검증 통과"
        else:
            status = "검증 실패 - 수동 확인 필요"

        return {
            "status": status,
        }

    # ========================================================
    # 6. LangGraph 구성
    # ========================================================

    graph = StateGraph(PolicyAgentState)

    graph.add_node("summarize", summarize_node)
    graph.add_node("validate", validate_node)
    graph.add_node("rewrite", rewrite_node)
    graph.add_node("finalize", finalize_node)

    graph.add_edge(START, "summarize")
    graph.add_edge("summarize", "validate")
    graph.add_edge("rewrite", "validate")

    graph.add_conditional_edges(
        "validate",
        route_after_validation,
        {
            "rewrite": "rewrite",
            "finalize": "finalize",
        },
    )

    graph.add_edge("finalize", END)

    return graph.compile()


def run_policy_agent(policy):
    """실제 정책 1건에 AI 요약·검증 Agent 실행."""

    graph = build_policy_agent()

    return graph.invoke({
        "policy": policy,
        "summary": {},
        "validation": {},
        "attempts": 0,
        "status": "검증 전",
        "error": None,
        "history": [],
    })
