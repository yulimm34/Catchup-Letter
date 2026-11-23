"""오케스트레이터 실행 로그 · 네트워크 끊김 처리 테스트 (실제 네트워크·DB·LLM 없음)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_orchestrator_logging -v
"""

import json
import os
import socket
import tempfile
import unittest
from unittest import mock

TMP = tempfile.mkdtemp()
os.environ["ORCH_LOG_DIR"] = TMP
os.environ["ORCH_LOG_DB"] = "0"
os.environ["ORCH_LOG_ECHO"] = "0"
os.environ["ORCH_NET_BACKOFF"] = "0"

import httpx  # noqa: E402

from orchestrator import common, run_log  # noqa: E402
from orchestrator.graphs import search_graph  # noqa: E402
from orchestrator.graphs.search_graph import run_search  # noqa: E402

search_graph.NET_BACKOFF = 0

GUEST = {"user_type": "guest", "region": "서울특별시 은평구", "employment": ["미취업자"],
         "birth_date": "1998-02-10", "income_range": {"min": 0, "max": 0}}
POLICY = {"policy_id": "EP-001", "title": "자격증 응시료 지원", "source": "은평구청"}


def collected(policies=(POLICY,)):
    return {"agent": "collector", "status": "success",
            "data": {"policies": list(policies), "not_found_sources": []},
            "message": "", "searched_sources": ["은평구청"]}


def matched(*args, **kwargs):
    return {"agent": "matching", "status": "success",
            "data": {"results": [{"policy_id": "EP-001", "judgement": "충족", "reasons": []}],
                     "question_to_user": None},
            "message": "1건", "searched_sources": ["은평구청"]}


def wifi_off(**kwargs):
    """Supabase(httpx)가 와이파이가 꺼졌을 때 던지는 예외와 같은 모양."""
    raise httpx.ConnectError("[Errno 8] nodename nor servname provided, or not known")


class ClassifyTest(unittest.TestCase):
    def test_network_exceptions(self):
        self.assertEqual(common.classify_error(httpx.ConnectError("x")), "network")
        self.assertEqual(common.classify_error(socket.gaierror(8, "nodename nor servname")), "network")
        self.assertEqual(common.classify_error(ConnectionResetError()), "network")
        # 에이전트가 스스로 잡아 문장으로만 돌려준 경우 (collector 의 OpenAI 연결 오류)
        self.assertEqual(common.classify_error("수집 에이전트 오류: Connection error."), "network")

    def test_not_network(self):
        self.assertEqual(common.classify_error("permission denied for table policies"), "auth")
        self.assertEqual(common.classify_error(ValueError("bad")), "unknown")

    def test_wrapped_exception(self):
        try:
            try:
                raise socket.gaierror(8, "x")
            except OSError as inner:
                raise RuntimeError("DB 조회 실패") from inner
        except RuntimeError as error:
            self.assertEqual(common.classify_error(error), "network")


class SearchLoggingTest(unittest.TestCase):
    def test_success_run_is_logged(self):
        with mock.patch.object(search_graph.collector_agent, "collect", return_value=collected()), \
             mock.patch.object(search_graph.matching_agent, "match_collector_result", side_effect=matched):
            result = run_search(GUEST, keyword="", mode="fast")

        self.assertEqual(result["status"], "success")
        run_id = result["data"]["run_id"]
        steps = result["data"]["steps"]
        stages = [s["stage"] for s in steps]
        self.assertEqual(stages[0], "run_start")
        self.assertEqual(stages[-1], "run_end")
        self.assertIn("node_start", stages)
        # 모든 줄에 추적용 필드가 있다
        for row in steps:
            for key in ("run_id", "seq", "ts", "elapsed_ms", "level", "agent", "stage", "message"):
                self.assertIn(key, row)
        # 로컬 파일에 실행 단위로 저장된다
        record = next(r for r in run_log.load_local_runs() if r["run"]["run_id"] == run_id)
        self.assertEqual(record["run"]["status"], "success")
        self.assertEqual(len(record["logs"]), len(steps))

    def test_no_personal_info_in_meta(self):
        with mock.patch.object(search_graph.collector_agent, "collect", return_value=collected()), \
             mock.patch.object(search_graph.matching_agent, "match_collector_result", side_effect=matched):
            result = run_search(GUEST, keyword="", mode="fast")
        text = json.dumps(result["data"]["steps"], ensure_ascii=False)
        self.assertNotIn("1998-02-10", text)
        self.assertNotIn("income", text)

    def test_wifi_off_retries_then_fails_with_guidance(self):
        calls = mock.Mock(side_effect=wifi_off)
        with mock.patch.object(search_graph.collector_agent, "collect", calls):
            result = run_search(GUEST, keyword="", mode="fast")

        self.assertEqual(result["status"], "failed")
        self.assertEqual(calls.call_count, 2)                     # 처음 1번 + 재시도 1번
        self.assertIn("네트워크 연결이 끊겨", result["message"])
        steps = result["data"]["steps"]
        self.assertTrue(any(s["stage"] == "net_retry" and s["level"] == "WARN" for s in steps))
        errors = [s for s in steps if s["level"] == "ERROR" and s["stage"] == "error"]
        self.assertEqual(len(errors), 2)
        self.assertTrue(all(e["error_kind"] == "network" for e in errors))
        self.assertIn("ConnectError", errors[0]["trace"])        # 디버깅용 traceback

        record = next(r for r in run_log.load_local_runs()
                      if r["run"]["run_id"] == result["data"]["run_id"])
        self.assertEqual(record["run"]["error_kind"], "network")

    def test_wifi_back_on_retry_succeeds(self):
        calls = mock.Mock(side_effect=[httpx.ConnectError("down"), collected()])
        with mock.patch.object(search_graph.collector_agent, "collect", calls), \
             mock.patch.object(search_graph.matching_agent, "match_collector_result", side_effect=matched):
            result = run_search(GUEST, keyword="", mode="fast")
        self.assertEqual(result["status"], "success")
        self.assertEqual(calls.call_count, 2)

    def test_agent_reported_network_failure_also_retries(self):
        """collector 가 OpenAI 연결 오류를 스스로 잡아 failed 로 돌려준 경우."""
        reported = {"agent": "collector", "status": "failed",
                    "data": {"policies": [], "not_found_sources": []},
                    "message": "수집 에이전트 오류: Connection error.", "searched_sources": []}
        calls = mock.Mock(return_value=reported)
        with mock.patch.object(search_graph.collector_agent, "collect", calls):
            result = run_search(GUEST, keyword="자격증", mode="fast")
        self.assertEqual(calls.call_count, 2)
        self.assertIn("네트워크 연결이 끊겨", result["message"])


class SyncTest(unittest.TestCase):
    def test_pending_runs_upload_when_back_online(self):
        logger = run_log.RunLogger(echo=False, use_db=True)
        with mock.patch.object(run_log, "upload", return_value=(False, "offline")):
            p = common.Progress(graph="search", logger=logger)
            p.finish({"status": "failed", "message": "x", "data": {}})
        pending = [r for r in run_log.load_local_runs() if not r["run"]["synced"]]
        self.assertIn(p.run_id, [r["run"]["run_id"] for r in pending])

        uploaded = []
        with mock.patch.object(run_log, "upload", side_effect=lambda rec: (uploaded.append(rec), (True, ""))[1]):
            result = run_log.sync_pending()
        self.assertGreaterEqual(result["synced"], 1)
        self.assertIn(p.run_id, [rec["run"]["run_id"] for rec in uploaded])
        self.assertNotIn("synced", uploaded[0]["run"])           # DB 에 없는 컬럼은 보내지 않는다
        still = [r for r in run_log.load_local_runs() if not r["run"]["synced"]]
        self.assertNotIn(p.run_id, [r["run"]["run_id"] for r in still])


if __name__ == "__main__":
    unittest.main()
