"""메일 발송 에이전트 테스트 (LLM 은 MOCK 또는 가짜 client, 실제 발송 없음)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_mail_agent -v
"""

import json
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

from src.agents_mail import mail_agent as a
from src.agents_matching import matching_agent as m

BASE = m.get_base_date("2026-11-11")


class FakeResponse:
    def __init__(self, text):
        self.output_text = text


class FakeClient:
    def __init__(self, answer):
        self.answer = answer
        self.responses = self

    def create(self, **kwargs):
        instructions = kwargs.get("instructions", "")
        if "소식지 편집" in instructions:
            return FakeResponse(json.dumps(self.answer, ensure_ascii=False))
        return FakeResponse(json.dumps({"field_judgements": [], "extra_requirements": []}))


def run(**kwargs):
    user, scraps, policies, settings = a.demo_data(BASE)
    kwargs.setdefault("mock", True)
    kwargs.setdefault("render", False)
    kwargs.setdefault("sent_log", {})
    return a.run_mail_agent(kwargs.pop("user", user), kwargs.pop("scraps", scraps), kwargs.pop("policies", policies),
                            kwargs.pop("settings", settings), base_date=BASE, **kwargs)


class DecisionTest(unittest.TestCase):
    def test_send_half_scrap_half_ai(self):
        data = run()["data"]
        self.assertEqual(data["decision"], "send")
        items = data["draft"]["letter"]["items"]
        self.assertTrue(3 <= len(items) <= 5)
        scraps = sum(i["origin"] == "스크랩" for i in items)
        self.assertLessEqual(abs(scraps - (len(items) - scraps)), 1)
        self.assertFalse(data["approved"])

    def test_other_region_never_included(self):
        ids = run()["data"]["draft"]["policy_ids"]
        self.assertNotIn("TEST-B01", ids)  # 부산 정책

    def test_deadline_first(self):
        items = run()["data"]["draft"]["letter"]["items"]
        self.assertEqual(items[0]["status"], "마감임박")

    def test_unsubscribed_user_is_skipped(self):
        data = run(settings={"enabled": False})["data"]
        self.assertEqual(data["decision"], "skip")

    def test_too_few_candidates_skip(self):
        user, scraps, policies, settings = a.demo_data(BASE)
        data = run(policies=policies[:2], scraps=[])["data"]
        self.assertEqual(data["decision"], "skip")

    def test_already_sent_excluded_but_deadline_reminded(self):
        log = {"test-user-01": [{"policy_id": "TEST-J01", "issue": "x"}, {"policy_id": "TEST-E01", "issue": "x"}]}
        ids = run(sent_log=log)["data"]["draft"]["policy_ids"]
        self.assertNotIn("TEST-J01", ids)      # 이미 보낸 추천 정책은 다시 안 보냄
        self.assertIn("TEST-E01", ids)         # 이미 보낸 스크랩이라도 마감 5일 전이면 다시 알림


class LlmGuardTest(unittest.TestCase):
    def test_unknown_ids_removed_and_count_fixed(self):
        client = FakeClient({"decision": "send", "reason": "test", "picks": ["NOPE", "TEST-J01"]})
        data = run(client=client, mock=False)["data"]
        ids = data["draft"]["policy_ids"]
        self.assertNotIn("NOPE", ids)
        self.assertGreaterEqual(len(ids), 3)
        self.assertTrue(any("후보에 없는" in n for n in data["trace"]["notes"]))

    def test_llm_skip_overridden_when_scores_high(self):
        client = FakeClient({"decision": "skip", "reason": "그냥", "picks": []})
        data = run(client=client, mock=False)["data"]
        self.assertEqual(data["decision"], "send")

    def test_card_text_comes_from_data(self):
        items = run()["data"]["draft"]["letter"]["items"]
        user, scraps, policies, settings = a.demo_data(BASE)
        by_id = {p["policy_id"]: p for p in policies}
        for item in items:
            policy = by_id[item["policy_id"]]
            self.assertEqual(item["title"], policy["title"])
            if policy.get("apply_end"):
                self.assertIn(policy["apply_end"], item["period"])


class ScoreTest(unittest.TestCase):
    def test_score_ignores_unchecked(self):
        result = {"trace": {"fields": [{"result": m.PASS}, {"result": m.SKIP}, {"result": m.CHECK}],
                            "extras": [{"result": m.PASS}]}}
        score, note = a.match_score(result)
        self.assertEqual(score, 67)
        self.assertIn("3개 중 2개", note)


class ApprovalTest(unittest.TestCase):
    def test_not_approved_never_sends(self):
        response = run()
        with mock.patch.object(a.newsletter, "send_message") as sender:
            result = a.approve_and_send(response, approved=False, approver="tester", sent_log={})
        sender.assert_not_called()
        self.assertFalse(result["data"]["approved"])

    def test_approved_sends_and_logs(self):
        response = run(render=True, out_dir=tempfile.mkdtemp())
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(a.newsletter, "send_message") as sender:
            log_path = Path(folder) / "log.json"
            result = a.approve_and_send(response, approved=True, approver="tester", sent_log={},
                                        log_path=log_path, sender="me@gmail.com", password="x")
            sender.assert_called_once()
            log = json.loads(log_path.read_text(encoding="utf-8"))
        self.assertTrue(result["data"]["approved"])
        self.assertEqual(len(log["test-user-01"]), len(response["data"]["draft"]["policy_ids"]))


if __name__ == "__main__":
    unittest.main()
