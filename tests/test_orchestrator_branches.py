"""오케스트레이터 분기 단위 테스트 — README '분기 규칙' 표를 그대로 확인한다.

에이전트는 모두 가짜로 바꿔 끼운다. 그래서 '에이전트가 이 status 를 돌려주면
오케스트레이터가 무엇을 하는가'만 확인한다. (실제 네트워크·DB·LLM·메일 발송 없음)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_orchestrator_branches -v
"""

import os
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("ORCH_LOG_DIR", tempfile.mkdtemp())
os.environ["ORCH_LOG_DB"] = "0"
os.environ["ORCH_LOG_ECHO"] = "0"
os.environ["ORCH_NET_BACKOFF"] = "0"

import httpx  # noqa: E402

from orchestrator import detail  # noqa: E402
from orchestrator.graphs import collect_graph, mail_graph, search_graph  # noqa: E402

search_graph.NET_BACKOFF = 0
collect_graph.NET_BACKOFF = 0

GUEST = {"user_type": "guest", "region": "서울특별시 은평구", "employment": ["미취업자"]}


# ---------------------------------------------------------------
# 가짜 에이전트 응답
# ---------------------------------------------------------------

def collector(status="success", policies=1, message="", not_found=()):
    return {"agent": "collector", "status": status,
            "data": {"policies": [{"policy_id": f"P{i}"} for i in range(policies)],
                     "not_found_sources": list(not_found)},
            "message": message, "searched_sources": ["온통청년", "은평구청"]}


def matcher(status="success", results=(("P0", "충족"),), question=None, message="ok"):
    return {"agent": "matching", "status": status,
            "data": {"results": [{"policy_id": p, "judgement": j} for p, j in results],
                     "question_to_user": question},
            "message": message, "searched_sources": ["온통청년", "은평구청"]}


def stages(result):
    return [s["stage"] for s in result["data"]["steps"]]


class Patched:
    """검색 그래프의 수집·매칭 에이전트를 가짜로 바꾼다."""

    def __init__(self, collect, match=None):
        self.collect = mock.Mock(side_effect=collect if isinstance(collect, list) else None,
                                 return_value=None if isinstance(collect, list) else collect)
        self.match = mock.Mock(return_value=match or matcher())

    def __enter__(self):
        self._p = [mock.patch.object(search_graph.collector_agent, "collect", self.collect),
                   mock.patch.object(search_graph.matching_agent, "match_collector_result", self.match)]
        for p in self._p:
            p.start()
        return self

    def __exit__(self, *exc):
        for p in self._p:
            p.stop()


# ---------------------------------------------------------------
# 검색 그래프: collect → (expand / net_retry) → match → finish
# ---------------------------------------------------------------

class SearchBranchTest(unittest.TestCase):

    def test_success_goes_collect_match_finish(self):
        with Patched(collector()) as p:
            result = search_graph.run_search(GUEST)
        self.assertEqual(result["status"], "success")
        self.assertEqual(p.collect.call_count, 1)
        self.assertEqual(p.match.call_count, 1)
        self.assertEqual(result["data"]["results"][0]["judgement"], "충족")

    def test_insufficient_expands_once_then_matches(self):
        """결과 없음 → 재탐색 1회(MAX_RETRY) → 그래도 없으면 매칭으로 넘어간다."""
        empty = collector("insufficient_results", policies=0)
        with Patched([empty, empty], matcher("insufficient_results", results=())) as p:
            result = search_graph.run_search(GUEST, keyword="이력서 사진")
        self.assertEqual(p.collect.call_count, 1 + search_graph.MAX_RETRY)
        self.assertEqual(p.match.call_count, 1)
        self.assertEqual(result["status"], "insufficient_results")
        self.assertEqual(stages(result).count("expand"), search_graph.MAX_RETRY)

    def test_insufficient_then_found_on_expand(self):
        with Patched([collector("insufficient_results", policies=0), collector()]) as p:
            result = search_graph.run_search(GUEST, keyword="자격증")
        self.assertEqual(p.collect.call_count, 2)
        self.assertEqual(result["status"], "success")

    def test_no_result_message_lists_checked_sources(self):
        """'결과 없음'일 때 어디까지 찾아봤는지 알려 준다."""
        empty = collector("insufficient_results", policies=0, not_found=["온통청년", "은평구청"])
        with Patched([empty, empty], matcher("insufficient_results", results=(), message="결과 없음")):
            result = search_graph.run_search(GUEST, keyword="이력서 사진")
        self.assertIn("확인한 출처", result["message"])
        self.assertIn("은평구청", result["message"])

    def test_need_user_input_returns_question(self):
        """되묻기 → 질문을 그대로 화면에 돌려주고 끝난다."""
        question = "무주택자인가요?"
        with Patched(collector(), matcher("need_user_input", results=(("P0", "확인필요"),),
                                          question=question)) as p:
            result = search_graph.run_search(GUEST)
        self.assertEqual(result["status"], "need_user_input")
        self.assertEqual(result["data"]["question_to_user"], question)
        self.assertEqual(p.collect.call_count, 1)                   # 다시 수집하지 않는다

    def test_extra_info_is_passed_on_recall(self):
        """되묻기 답을 extra_info 에 넣어 다시 부르면 매칭에 그대로 전달된다."""
        with Patched(collector()) as p:
            search_graph.run_search({**GUEST, "extra_info": {"무주택": True}})
        self.assertEqual(p.match.call_args.kwargs["conditions"]["extra_info"], {"무주택": True})

    def test_collect_failed_stops_without_matching(self):
        """수집 실패(네트워크 아님) → 재시도·매칭 없이 '정책 수집 단계' 실패로 끝난다."""
        failed = collector("failed", policies=0, message="permission denied for table policies")
        with Patched(failed) as p:
            result = search_graph.run_search(GUEST)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(p.collect.call_count, 1)
        self.assertEqual(p.match.call_count, 0)
        self.assertTrue(result["message"].startswith("정책 수집 단계에서"))

    def test_collect_exception_becomes_failed(self):
        """에이전트가 예외를 던져도 그래프가 멈추지 않고 failed 로 바뀐다."""
        with Patched(collector()) as p:
            p.collect.side_effect = ValueError("예상 못 한 형식")
            result = search_graph.run_search(GUEST)
        self.assertEqual(result["status"], "failed")
        self.assertIn("ValueError", result["message"])

    def test_network_failure_retries(self):
        with Patched([httpx.ConnectError("down"), collector()]) as p:
            result = search_graph.run_search(GUEST)
        self.assertEqual(p.collect.call_count, 2)
        self.assertEqual(result["status"], "success")
        self.assertIn("net_retry", stages(result))

    def test_match_failed_names_the_step(self):
        with Patched(collector(), matcher("failed", results=(), message="판정 규칙 오류")):
            result = search_graph.run_search(GUEST)
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["message"].startswith("조건 매칭 단계에서"))


# ---------------------------------------------------------------
# 수집 그래프 (매일 00:00): refresh → (retry) → summarize → finish
# ---------------------------------------------------------------

def refreshed(status="success", saved=10, needs_summary=3, message=""):
    return {"agent": "collector", "status": status,
            "data": {"saved": saved, "needs_summary": needs_summary},
            "message": message, "searched_sources": ["온통청년"]}


def summarized(status="success", done=3, message=""):
    return {"agent": "summary", "status": status, "data": {"done": done}, "message": message}


class CollectBranchTest(unittest.TestCase):

    def run_with(self, refresh, summary=None):
        r = mock.Mock(side_effect=refresh if isinstance(refresh, list) else None,
                      return_value=None if isinstance(refresh, list) else refresh)
        s = mock.Mock(return_value=summary or summarized())
        with mock.patch.object(collect_graph.refresh_mod, "refresh", r), \
             mock.patch.object(collect_graph.summary_agent, "summarize_one_liners", s):
            return collect_graph.run_daily_collect(fetch_youth=False), r, s

    def test_success_refresh_then_summary(self):
        result, r, s = self.run_with(refreshed())
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["message"], "정책 10건 저장, 한 줄 요약 3건 생성")
        self.assertEqual(s.call_count, 1)

    def test_nothing_to_summarize_skips_summary(self):
        result, r, s = self.run_with(refreshed(needs_summary=0))
        self.assertEqual(result["status"], "success")
        self.assertEqual(s.call_count, 0)

    def test_refresh_failure_retries_once(self):
        result, r, s = self.run_with([httpx.ConnectError("down"), refreshed()])
        self.assertEqual(r.call_count, 2)
        self.assertEqual(result["status"], "success")

    def test_refresh_fails_twice_keeps_yesterday(self):
        """재시도까지 실패 → 요약 없이 끝나고 '기존 저장분으로 동작' 안내."""
        result, r, s = self.run_with([httpx.ConnectError("down")] * 2)
        self.assertEqual(r.call_count, 1 + collect_graph.MAX_RETRY)
        self.assertEqual(s.call_count, 0)
        self.assertEqual(result["status"], "failed")
        self.assertIn("기존 저장분", result["message"])

    def test_config_error_does_not_retry(self):
        """권한·키 같은 설정 문제는 다시 해도 같으므로 재시도하지 않는다."""
        result, r, s = self.run_with(refreshed("failed", message="Supabase 쓰기 권한이 없습니다."))
        self.assertEqual(r.call_count, 1)
        self.assertEqual(result["status"], "failed")

    def test_summary_failure_keeps_saved_policies(self):
        result, r, s = self.run_with(refreshed(), summarized("failed", done=0, message="LLM 오류"))
        self.assertEqual(result["status"], "failed")
        self.assertIn("정책 10건은 저장됨", result["message"])


# ---------------------------------------------------------------
# 소식지 그래프: draft → (approval 대기) → send / skip
# ---------------------------------------------------------------

def draft(decision="send", status="success"):
    return {"agent": "mail", "status": status,
            "data": {"decision": decision, "reason": "새 정책 2건" if decision == "send" else "보낼 정책 없음",
                     "draft": {"subject": "[케첩레터] 소식지", "to": "test@example.com",
                               "policy_ids": ["P0", "P1"]} if decision == "send" else None},
            "message": "" if status == "success" else "초안 생성 실패"}


class MailBranchTest(unittest.TestCase):

    def start(self, response, thread):
        self.send = mock.Mock(side_effect=lambda resp, approved, approver: {
            "status": "success", "data": {"approved": approved, "approver": approver},
            "message": "발송 완료" if approved else "승인 거부로 발송하지 않음"})
        self._p = [mock.patch.object(mail_graph.mail_agent, "run_mail_agent", return_value=response),
                   mock.patch.object(mail_graph.mail_agent, "approve_and_send", self.send)]
        for p in self._p:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self._p])
        return mail_graph.start_newsletter({}, [], [], thread_id=thread, render=False)

    def test_send_decision_waits_for_approval(self):
        started = self.start(draft("send"), "t-wait")
        self.assertEqual(started["status"], "waiting")
        self.assertEqual(started["ask"]["to"], "test@example.com")
        self.assertEqual(self.send.call_count, 0)                   # 승인 전에는 절대 발송 안 함

    def test_rejected_is_not_sent(self):
        started = self.start(draft("send"), "t-reject")
        final = mail_graph.approve_newsletter(False, "김서영", thread_id="t-reject", graph=started["graph"])
        self.assertIs(self.send.call_args.kwargs["approved"], False)
        self.assertIn("발송하지 않음", final["message"])

    def test_approved_is_sent_with_approver(self):
        started = self.start(draft("send"), "t-approve")
        final = mail_graph.approve_newsletter(True, "김서영", thread_id="t-approve", graph=started["graph"])
        self.assertIs(self.send.call_args.kwargs["approved"], True)
        self.assertEqual(self.send.call_args.kwargs["approver"], "김서영")
        self.assertEqual(final["status"], "success")

    def test_skip_decision_never_asks_approval(self):
        started = self.start(draft("skip"), "t-skip")
        self.assertEqual(started["status"], "done")
        self.assertEqual(started["final"]["status"], "success")
        self.assertEqual(self.send.call_count, 0)

    def test_draft_failure_reports_step(self):
        started = self.start(draft("send", status="failed"), "t-fail")
        self.assertEqual(started["status"], "done")
        self.assertEqual(started["final"]["status"], "failed")
        self.assertTrue(started["final"]["message"].startswith("소식지 초안 단계에서"))


# ---------------------------------------------------------------
# 상세 AI 요약 (단일 호출)
# ---------------------------------------------------------------

class DetailTest(unittest.TestCase):

    def test_success(self):
        ok = {"agent": "summary", "status": "success", "data": {"summary": "요약"}, "message": ""}
        with mock.patch.object(detail.summary_agent, "summarize_detail", return_value=ok):
            result = detail.get_detail_summary("P0")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"]["summary"], "요약")

    def test_failure_names_the_step(self):
        with mock.patch.object(detail.summary_agent, "summarize_detail",
                               side_effect=httpx.ConnectError("down")):
            result = detail.get_detail_summary("P0")
        self.assertEqual(result["status"], "failed")
        self.assertTrue(result["message"].startswith("AI 요약 단계에서"))
        self.assertIn("네트워크", result["message"])


if __name__ == "__main__":
    unittest.main()
