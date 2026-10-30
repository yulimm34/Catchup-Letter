# 실제 OpenAI API를 호출하지 않고, 가짜 요약기와 검증기를 주입해서 LangGraph의 분기 흐름을 검증 파일

"""
Catch-Up Letter - LangGraph Agent 자동화 테스트

검증 항목:
1. 최초 검증 통과
2. 검증 실패 후 재작성 성공
3. 재작성 후에도 실패
4. 요약 생성 예외 처리

실제 OpenAI API는 호출하지 않는다.
"""

import unittest

from src.policy_agent import build_policy_agent


class TestPolicyAgent(unittest.TestCase):

    def setUp(self):
        self.policy = {
            "policy_id": "TEST001",
            "policy_name": "청년 취업 지원",
            "support_content": "취업 교육 지원",
            "eligibility_text": "만 19~34세",
        }

    def run_graph(self, summarizer, validator):
        graph = build_policy_agent(
            summarizer=summarizer,
            validator=validator,
        )

        return graph.invoke({
            "policy": self.policy,
            "attempts": 0,
            "summary": {},
            "validation": {},
            "status": "검증 전",
            "error": None,
        })

    def test_pass_first_try(self):
        """첫 요약이 검증 통과하면 한 번만 요약한다."""

        calls = []

        def summarizer(policy):
            calls.append("summarize")
            return {"summary": "취업 교육 지원"}

        def validator(policy, summary):
            return {"passed": True, "issues": []}

        result = self.run_graph(summarizer, validator)

        self.assertEqual(result["attempts"], 1)
        self.assertEqual(result["status"], "자동 검증 통과")
        self.assertEqual(len(calls), 1)

    def test_rewrite_success(self):
        """첫 검증 실패 후 두 번째 검증에 통과한다."""

        calls = []

        def summarizer(policy):
            calls.append("summarize")
            return {"summary": f"요약 {len(calls)}"}

        def validator(policy, summary):
            if summary["summary"] == "요약 1":
                return {
                    "passed": False,
                    "issues": ["지원 내용이 부정확합니다."],
                }

            return {"passed": True, "issues": []}

        result = self.run_graph(summarizer, validator)

        self.assertEqual(result["attempts"], 2)
        self.assertEqual(result["status"], "자동 검증 통과")
        self.assertEqual(result["summary"]["summary"], "요약 2")

    def test_failure_after_retry(self):
        """재작성해도 실패하면 자동 통과시키지 않는다."""

        def summarizer(policy):
            return {"summary": "검증되지 않은 요약"}

        def validator(policy, summary):
            return {
                "passed": False,
                "issues": ["원문과 일치하지 않습니다."],
            }

        result = self.run_graph(summarizer, validator)

        self.assertEqual(result["attempts"], 2)
        self.assertEqual(
            result["status"],
            "검증 실패 - 수동 확인 필요",
        )

    def test_summarizer_error(self):
        """요약 API 오류가 발생해도 안전하게 종료한다."""

        def summarizer(policy):
            raise RuntimeError("API 테스트 오류")

        def validator(policy, summary):
            raise AssertionError("검증기가 호출되면 안 됩니다.")

        result = self.run_graph(summarizer, validator)

        self.assertEqual(result["attempts"], 1)
        self.assertEqual(
            result["status"],
            "검증 실패 - 수동 확인 필요",
        )
        self.assertTrue(result["error"])


if __name__ == "__main__":
    unittest.main()
