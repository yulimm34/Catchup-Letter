# 실제 DB의 청년정책 1건을 이용해서 Agent 실행해보는 파일
"""
Catch-Up Letter - 실제 정책에 LangGraph 적용

- SQLite 정책 1건 조회
- AI 요약 생성
- AI 원문 대조 검증
- 실패 시 최대 1회 재작성
- 최종 검토 결과 출력

OpenAI API 비용이 발생한다.
"""

from src.database import get_policies
from src.policy_agent import run_policy_agent


def main():
    policies = get_policies()

    # 요약에 필요한 정보가 존재하는 정책만 선택
    candidates = [
        policy
        for policy in policies
        if (
            policy.get("policy_name")
            and (
                policy.get("support_content")
                or policy.get("eligibility_text")
            )
        )
    ]

    if not candidates:
        print("검증할 정책이 없습니다.")
        return

    # 최초 실행은 1건만 사용한다.
    policy = candidates[0]

    print("=" * 50)
    print("Catch-Up Letter - LangGraph 정책 검증")
    print("=" * 50)
    print("정책명:", policy["policy_name"])

    result = run_policy_agent(policy)

    print("\n[최종 상태]")
    print(result["status"])

    print("\n[요약 생성 횟수]")
    print(result["attempts"])

    print("\n[정책 요약]")
    summary = result.get("summary", {})

    for key in [
        "summary",
        "benefit_summary",
        "eligibility_summary",
        "cautions",
    ]:
        print(f"{key}: {summary.get(key, '')}")

    print("\n[검증 결과]")
    validation = result.get("validation", {})

    print("통과 여부:", validation.get("passed", False))
    print("검증 의견:", validation.get("issues", []))

    if result.get("error"):
        print("\n오류:", result["error"])

    print("\n※ AI 자동 검증은 사람의 최종 확인을 대체하지 않습니다.")


if __name__ == "__main__":
    main()
