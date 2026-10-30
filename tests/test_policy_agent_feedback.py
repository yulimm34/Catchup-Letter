# 실제 OpenAI API 호출 없이 검증 의견이 재작성 함수까지 전달되는지 확인하는 테스트 파일

"""
STEP 4-2 - LangGraph 피드백 반영 테스트

테스트 내용:
1. 최초 검증 통과
2. 검증 의견을 재작성 함수에 전달
3. 1차·2차 검증 이력 저장
4. 재작성 후에도 실패하면 자동 통과하지 않음
5. 재작성 오류 시 안전하게 종료

실제 OpenAI API 비용은 발생하지 않는다.
"""

import unittest

from src.policy_agent import build_policy_agent


class TestPolicyAgentFeedback(unittest.TestCase):

    def setUp(self):
        self.policy = {
            "policy_id": "TEST001",
            "policy_name": "취업 지원 정책",
            "support_content": "취업 교육 제공",
            "eligibility_text": "19~34세",
        }

    def run_graph(self, summarizer, validator, rewriter):
        graph = build_policy_agent(
            summarizer=summarizer,
            validator=validator,
            rewriter=rewriter,
        )

        return graph.invoke({
            "policy": self.policy,
            "summary": {},
            "validation": {},
            "attempts": 0,
            "status": "검증 전",
            "error": None,
            "history": [],
        })

    def test_first_pass(self):
        """첫 검증 통과 시 재작성하지 않는다."""

        def summarizer(policy):
            return {"summary": "취업 교육 제공"}

        def validator(policy, summary):
            return {"passed": True, "issues": []}

        def rewriter(policy, previous, issues):
            raise AssertionError(
                "검증 통과 시 재작성하면 안 됩니다."
            )

        result = self.run_graph(
            summarizer,
            validator,
            rewriter,
        )

        self.assertEqual(result["attempts"], 1)
        self.assertEqual(len(result["history"]), 1)
        self.assertEqual(result["status"], "자동 검증 통과")

    def test_feedback_is_used(self):
        """검증 의견을 실제 재작성 함수에 전달한다."""

        received = []

        def summarizer(policy):
            return {"summary": "100만 원 지원"}

        def validator(policy, summary):
            if "100만 원" in summary["summary"]:
                return {
                    "passed": False,
                    "issues": [
                        "원문에 지원금액이 없습니다."
                    ],
                }

            return {"passed": True, "issues": []}

        def rewriter(policy, previous, issues):
            received.extend(issues)

            return {
                "summary": "취업 교육을 제공합니다."
            }

        result = self.run_graph(
            summarizer,
            validator,
            rewriter,
        )

        self.assertEqual(result["attempts"], 2)
        self.assertEqual(
            result["status"],
            "자동 검증 통과",
        )

        # 검증 의견이 재작성 단계에 전달됐는지 확인
        self.assertIn(
            "원문에 지원금액이 없습니다.",
            received,
        )

        # 검증 이력은 2회 모두 보관
        self.assertEqual(len(result["history"]), 2)

        self.assertFalse(
            result["history"][0]["validation"]["passed"]
        )

        self.assertTrue(
            result["history"][1]["validation"]["passed"]
        )

        self.assertEqual(
            result["summary"]["summary"],
            "취업 교육을 제공합니다.",
        )

    def test_failure_after_rewrite(self):
        """2회 검증이 모두 실패하면 수동 확인 필요."""

        def summarizer(policy):
            return {"summary": "잘못된 요약"}

        def validator(policy, summary):
            return {
                "passed": False,
                "issues": ["원문과 일치하지 않습니다."],
            }

        def rewriter(policy, previous, issues):
            return {"summary": "여전히 잘못된 요약"}

        result = self.run_graph(
            summarizer,
            validator,
            rewriter,
        )

        self.assertEqual(result["attempts"], 2)
        self.assertEqual(len(result["history"]), 2)

        self.assertEqual(
            result["status"],
            "검증 실패 - 수동 확인 필요",
        )

    def test_rewrite_error(self):
        """재작성 오류 발생 시 검증 실패로 종료한다."""

        def summarizer(policy):
            return {"summary": "원문에 없는 내용"}

        def validator(policy, summary):
            return {
                "passed": False,
                "issues": ["지원 내용 오류"],
            }

        def rewriter(policy, previous, issues):
            raise RuntimeError("재작성 API 오류")

        result = self.run_graph(
            summarizer,
            validator,
            rewriter,
        )

        self.assertEqual(
            result["status"],
            "검증 실패 - 수동 확인 필요",
        )

        self.assertTrue(result["error"])

        self.assertEqual(result["attempts"], 2)

        # 마지막 검증은 요약 생성 오류로 실패 기록 
        self.assertFalse(
            result["history"][-1]["validation"]["passed"]
        )


if __name__ == "__main__":
    unittest.main()
