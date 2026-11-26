"""오케스트레이터 단위 테스트 — 페르소나별 확인 (단위 테스트 계획·결과서의 '결과' 칸 스크린샷용)

에이전트(수집·매칭·요약·메일)를 페르소나 시나리오대로 응답하는 가짜로 바꿔 끼우고,
오케스트레이터가 그 응답을 보고 어떤 분기를 타는지만 확인한다.
실제 네트워크·DB·OpenAI·메일 발송을 쓰지 않으므로 몇 번을 돌려도 결과가 같고 비용이 없다.

실행 (프로젝트 루트에서):
  python -X utf8 scripts/orchestrator_unit_check.py            # 전체
  python -X utf8 scripts/orchestrator_unit_check.py UT-O-01    # 하나만 (스크린샷용)
  python -X utf8 scripts/orchestrator_unit_check.py --list     # ID 목록
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

os.environ["ORCH_LOG_DIR"] = tempfile.mkdtemp(prefix="orch_unit_")
os.environ["ORCH_LOG_DB"] = "0"
os.environ["ORCH_LOG_ECHO"] = "0"
os.environ["ORCH_NET_BACKOFF"] = "0"

import httpx  # noqa: E402

from orchestrator import common, detail, run_log  # noqa: E402
from orchestrator.graphs import collect_graph, mail_graph, search_graph  # noqa: E402

search_graph.NET_BACKOFF = 0
collect_graph.NET_BACKOFF = 0

# ---------------------------------------------------------------
# 페르소나 (기획서 4번, 수집·요약 단위 테스트 계획서와 같은 사람)
# ---------------------------------------------------------------

HAYOUNG = {
    "user_type": "member", "region": "서울특별시 은평구", "birth_date": "1998-02-10",
    "marital": "미혼", "employment": ["미취업자"], "income_range": {"min": 0, "max": 0},
    "categories": ["일자리"],
}
SEUNGBIN = {
    "user_type": "member", "region": "경기도 고양시", "birth_date": "1990-08-21",
    "marital": "기혼", "employment": ["재직자"], "income_range": {"min": 5000, "max": 6000},
    "categories": ["주거"],
}
P1 = "페르소나 1 이하영"
P2 = "페르소나 2 최승빈"

EP_CERT = {"policy_id": "EP-4645", "title": "미취업청년 자격증 응시료 지원사업", "source": "은평구청"}
YC_JOB = {"policy_id": "YC-0001", "title": "서울 청년 일자리 정책(예시)", "source": "온통청년"}
WF_LEASE = {"policy_id": "WF-WLF00004691", "title": "고양시 출산가구 전월세자금 대출이자 지원",
            "source": "지자체복지서비스"}
MH_LEASE = {"policy_id": "MH-0001", "title": "청년 전세임대(예시)", "source": "마이홈포털"}


def collected(policies, sources, status="success", message="", not_found=()):
    return {"agent": "collector", "status": status,
            "data": {"policies": list(policies), "not_found_sources": list(not_found)},
            "message": message, "searched_sources": list(sources)}


def matched(results, sources, status="success", question=None, message=""):
    return {"agent": "matching", "status": status,
            "data": {"results": [{"policy_id": p, "judgement": j} for p, j in results],
                     "question_to_user": question},
            "message": message, "searched_sources": list(sources)}


# ---------------------------------------------------------------
# 출력 도우미
# ---------------------------------------------------------------

class Case:
    def __init__(self, case_id, title, persona):
        self.lines = [f"[{case_id}] {title} · {persona}", "-" * 78]
        self.ok = True

    def say(self, text):
        self.lines.append(text)

    def check(self, label, condition):
        self.ok = self.ok and bool(condition)
        self.lines.append(f"{label} → {'ok' if condition else 'FAIL'}")

    def show(self):
        self.lines.append(f"판정: {'통과' if self.ok else '실패'}")
        print("\n".join(self.lines))
        print()
        return self.ok


def search(conditions, keyword, collect, match=None):
    """수집·매칭을 가짜로 바꾸고 검색 그래프를 돌린다. (결과, 수집 mock, 매칭 mock)"""
    c = mock.Mock(side_effect=collect) if isinstance(collect, list) else mock.Mock(return_value=collect)
    m = mock.Mock(return_value=match)
    with mock.patch.object(search_graph.collector_agent, "collect", c), \
         mock.patch.object(search_graph.matching_agent, "match_collector_result", m):
        result = search_graph.run_search(conditions, keyword=keyword, mode="fast")
    return result, c, m


def stages(result):
    return [s["stage"] for s in result["data"]["steps"]]


def nodes(result):
    return [s["node"] for s in result["data"]["steps"] if s["stage"] == "node_start"]


# ---------------------------------------------------------------
# 2. 검색 그래프
# ---------------------------------------------------------------

def ut_o_01():
    k = Case("UT-O-01", "결과 없음 → 다른 출처 재탐색 \"자격증\"", P1)
    first = collected([], ["온통청년"], "insufficient_results", not_found=["온통청년"])
    second = collected([EP_CERT], ["온통청년", "은평구청"])
    result, c, m = search(HAYOUNG, "자격증", [first, second],
                          matched([("EP-4645", "충족")], ["온통청년", "은평구청"]))
    k.say("수집 1회차: 온통청년 0건 → insufficient_results")
    k.say(f"수집 2회차: {EP_CERT['source']} 1건 ({EP_CERT['title']}) → success")
    k.say(f"노드 순서: {' → '.join(nodes(result))}")
    k.check(f"재탐색(expand) {stages(result).count('expand')}회 (최대 {search_graph.MAX_RETRY}회)",
            stages(result).count("expand") == search_graph.MAX_RETRY)
    k.check(f"수집 호출 {c.call_count}회 · 매칭 호출 {m.call_count}회", c.call_count == 2 and m.call_count == 1)
    k.check(f"확인한 출처 {result['searched_sources']}", result["searched_sources"] == ["온통청년", "은평구청"])
    k.check(f"최종 status = {result['status']}", result["status"] == "success")
    return k.show()


def ut_o_02():
    k = Case("UT-O-02", "어디에도 없음 \"이력서 사진\"", P1)
    empty = collected([], ["온통청년", "은평구청"], "insufficient_results",
                      not_found=["온통청년", "은평구청"])
    result, c, m = search(HAYOUNG, "이력서 사진", [empty, empty],
                          matched([], ["온통청년", "은평구청"], "insufficient_results",
                                  message="조건에 맞는 정책을 찾지 못했습니다"))
    k.say("수집 1·2회차 모두 0건 → insufficient_results")
    k.check(f"재탐색 {stages(result).count('expand')}회 후 매칭으로 넘어감 (매칭 {m.call_count}회)",
            stages(result).count("expand") == 1 and m.call_count == 1)
    k.check(f"최종 status = {result['status']}", result["status"] == "insufficient_results")
    k.say(f"화면 문구: {result['message']}")
    k.check("문구에 확인한 출처(온통청년·은평구청) 포함",
            "확인한 출처" in result["message"] and "은평구청" in result["message"])
    return k.show()


def ut_o_03():
    k = Case("UT-O-03", "정상 흐름 \"전세\"", P2)
    sources = ["온통청년", "지자체복지서비스", "마이홈포털"]
    result, c, m = search(SEUNGBIN, "전세", collected([WF_LEASE, MH_LEASE], sources),
                          matched([("WF-WLF00004691", "충족"), ("MH-0001", "확인필요")], sources))
    k.say(f"노드 순서: {' → '.join(nodes(result))}")
    k.check(f"수집 {c.call_count}회 · 매칭 {m.call_count}회 · 재탐색 {stages(result).count('expand')}회",
            c.call_count == 1 and m.call_count == 1 and "expand" not in stages(result))
    tally = [s["message"] for s in result["data"]["steps"] if s["stage"] == "result"][0]
    k.say(f"결과 기록: {tally}")
    k.check("판정 결과 2건 그대로 화면에 전달", len(result["data"]["results"]) == 2)
    k.check(f"최종 status = {result['status']}", result["status"] == "success")
    return k.show()


def ut_o_04():
    k = Case("UT-O-04", "되묻기 → 답을 받아 다시 판정", P2)
    sources = ["온통청년", "지자체복지서비스", "마이홈포털"]
    question = "무주택자인가요? (전세임대 자격 확인)"
    result, c, m = search(SEUNGBIN, "전세", collected([MH_LEASE], sources),
                          matched([("MH-0001", "확인필요")], sources, "need_user_input", question=question))
    k.check(f"1차 status = {result['status']}", result["status"] == "need_user_input")
    k.check(f"화면에 보낼 질문: {result['data']['question_to_user']}",
            result["data"]["question_to_user"] == question)
    k.check(f"질문 때문에 다시 수집하지 않음 (수집 {c.call_count}회)", c.call_count == 1)
    again, c2, m2 = search({**SEUNGBIN, "extra_info": {"무주택": True}}, "전세",
                           collected([MH_LEASE], sources), matched([("MH-0001", "충족")], sources))
    passed = m2.call_args.kwargs["conditions"].get("extra_info")
    k.check(f"2차 호출: 매칭에 extra_info={json.dumps(passed, ensure_ascii=False)} 전달", passed == {"무주택": True})
    k.check(f"2차 status = {again['status']}", again["status"] == "success")
    return k.show()


def ut_o_05():
    k = Case("UT-O-05", "수집 에이전트에 넘기는 조건", f"{P1} · {P2}")
    for name, person in (("이하영", HAYOUNG), ("최승빈", SEUNGBIN)):
        _, c, _ = search(person, "", collected([YC_JOB], ["온통청년"]),
                         matched([("YC-0001", "충족")], ["온통청년"]))
        profile = c.call_args.kwargs["profile"]
        k.say(f"{name}: {json.dumps(profile, ensure_ascii=False)}")
        k.check(f"{name}: 지역·취업상태·혼인만 전달, 생년월일·소득 없음",
                set(profile) == {"region", "employment", "marital"} and profile["region"] == person["region"])
    return k.show()


def ut_o_06():
    k = Case("UT-O-06", "단계별 실패 처리", P1)
    r1, c1, m1 = search(HAYOUNG, "", collected([], [], "failed", message="permission denied for table policies"))
    k.say(f"① 수집 failed(권한) → {r1['message'][:60]}…")
    k.check(f"  재시도 없음·매칭 안 함 (수집 {c1.call_count}회, 매칭 {m1.call_count}회)",
            c1.call_count == 1 and m1.call_count == 0)
    k.check("  문구가 '정책 수집 단계에서'로 시작", r1["message"].startswith("정책 수집 단계에서"))

    r2, _, _ = search(HAYOUNG, "", collected([YC_JOB], ["온통청년"]),
                      matched([], ["온통청년"], "failed", message="판정 규칙 오류"))
    k.say(f"② 매칭 failed → {r2['message']}")
    k.check("  문구가 '조건 매칭 단계에서'로 시작", r2["message"].startswith("조건 매칭 단계에서"))

    c3 = mock.Mock(side_effect=ValueError("예상 못 한 응답 형식"))
    with mock.patch.object(search_graph.collector_agent, "collect", c3):
        r3 = search_graph.run_search(HAYOUNG)
    k.say(f"③ 수집 에이전트 예외 → {r3['message']}")
    k.check("  그래프가 멈추지 않고 status=failed 로 반환", r3["status"] == "failed")
    return k.show()


# ---------------------------------------------------------------
# 3. 네트워크 끊김 · 실행 로그
# ---------------------------------------------------------------

def wifi_off(**_):
    raise httpx.ConnectError("[Errno 8] nodename nor servname provided, or not known")


def ut_n_01():
    k = Case("UT-N-01", "실행 중 와이파이 끊김 → 재시도 → 안내", P1)
    c = mock.Mock(side_effect=wifi_off)
    with mock.patch.object(search_graph.collector_agent, "collect", c):
        result = search_graph.run_search(HAYOUNG, keyword="")
    errors = [s for s in result["data"]["steps"] if s["stage"] == "error"]
    k.say(f"노드 순서: {' → '.join(nodes(result))}")
    k.check(f"수집 호출 {c.call_count}회 (처음 1 + 재시도 {search_graph.NET_RETRY})",
            c.call_count == 1 + search_graph.NET_RETRY)
    k.check(f"ERROR 기록 {len(errors)}건 · 오류종류 {sorted({e['error_kind'] for e in errors})}",
            len(errors) == 2 and all(e["error_kind"] == "network" for e in errors))
    k.check("WARN 재시도 기록(net_retry) 있음", "net_retry" in stages(result))
    k.say(f"화면 문구: {result['message'][:70]}…")
    k.check("문구에 '네트워크 연결이 끊겨' 안내", "네트워크 연결이 끊겨" in result["message"])
    k.check("디버깅용 traceback 기록", "ConnectError" in (errors[0].get("trace") or ""))
    return k.show()


def ut_n_02():
    k = Case("UT-N-02", "재시도 중 연결 복구", P2)
    sources = ["온통청년", "지자체복지서비스", "마이홈포털"]
    result, c, m = search(SEUNGBIN, "", [httpx.ConnectError("down"), collected([WF_LEASE], sources)],
                          matched([("WF-WLF00004691", "충족")], sources))
    k.say(f"노드 순서: {' → '.join(nodes(result))}")
    k.check(f"1회차 끊김 → 2회차 성공 (수집 {c.call_count}회, 매칭 {m.call_count}회)",
            c.call_count == 2 and m.call_count == 1)
    k.check(f"최종 status = {result['status']}", result["status"] == "success")
    return k.show()


def ut_n_03():
    k = Case("UT-N-03", "에이전트가 문장으로 보고한 연결 오류", P1)
    reported = collected([], [], "failed", message="수집 에이전트 오류: Connection error.")
    result, c, _ = search(HAYOUNG, "자격증", reported)
    k.say(f"수집 에이전트 응답 message: \"{reported['message']}\" (예외가 아니라 문장)")
    k.check(f"오류종류 분류: {common.error_kind(reported)}", common.error_kind(reported) == "network")
    k.check(f"네트워크로 보고 재시도 (수집 {c.call_count}회)", c.call_count == 2)
    k.check("화면 문구에 네트워크 안내", "네트워크 연결이 끊겨" in result["message"])
    for sample, want in (("permission denied for table policies", "auth"), ("판정 규칙 오류", "unknown")):
        k.check(f"비교: \"{sample}\" → {common.classify_error(sample)}", common.classify_error(sample) == want)
    return k.show()


def ut_n_04():
    k = Case("UT-N-04", "실행 로그 기록", P1)
    result, _, _ = search(HAYOUNG, "자격증",
                          [collected([], ["온통청년"], "insufficient_results"),
                           collected([EP_CERT], ["온통청년", "은평구청"])],
                          matched([("EP-4645", "충족")], ["온통청년", "은평구청"]))
    steps = result["data"]["steps"]
    run_id = result["data"]["run_id"]
    k.say(f"run_id={run_id} (모든 줄에 같은 run_id · 에이전트=orchestrator)")
    for row in steps:                                          # 화면 폭에 맞게 반복되는 칸은 뺀다
        message = row["message"].split(" · run_id=")[0].split(" · 조건=")[0]
        k.say(f"{row['ts'][11:23]} | {row['level']:<5} | +{row['elapsed_ms']:>3}ms | "
              f"{row['stage']:<10} | {message[:48]}")
    fields = ("run_id", "seq", "ts", "elapsed_ms", "level", "agent", "stage", "message")
    k.check(f"로그 {len(steps)}줄 · 처음 run_start / 끝 run_end",
            steps[0]["stage"] == "run_start" and steps[-1]["stage"] == "run_end")
    k.check(f"모든 줄에 필드 {len(fields)}개 있음", all(all(f in s for f in fields) for s in steps))
    saved = [r for r in run_log.load_local_runs() if r["run"]["run_id"] == run_id]
    k.check(f"로컬 runs.jsonl 에 run_id={run_id} 저장", len(saved) == 1 and len(saved[0]["logs"]) == len(steps))
    return k.show()


def ut_n_05():
    k = Case("UT-N-05", "로그에 개인정보 미기록", f"{P1} · {P2}")
    for name, person in (("이하영", HAYOUNG), ("최승빈", SEUNGBIN)):
        result, _, _ = search(person, "", collected([YC_JOB], ["온통청년"]),
                              matched([("YC-0001", "충족")], ["온통청년"]))
        text = json.dumps(result["data"]["steps"], ensure_ascii=False)
        meta = [r for r in run_log.load_local_runs() if r["run"]["run_id"] == result["data"]["run_id"]][0]["run"]["meta"]
        k.say(f"{name} 실행 조건(meta): {json.dumps(meta, ensure_ascii=False)}")
        k.check(f"{name}: 생년월일 {person['birth_date']}·소득 없음",
                person["birth_date"] not in text and "income" not in text)
    return k.show()


def ut_n_06():
    k = Case("UT-N-06", "끊긴 동안의 로그를 복구 후 DB 에 올림", P1)
    os.environ["ORCH_LOG_DIR"] = tempfile.mkdtemp(prefix="orch_sync_")   # 이 실행만 따로 본다
    logger = run_log.RunLogger(echo=False, use_db=True)
    with mock.patch.object(run_log, "upload", return_value=(False, "네트워크 연결이 끊겨…")):
        p = common.Progress(graph="search", logger=logger)
        p.finish({"status": "failed", "message": "네트워크 끊김", "data": {}})
    pending = [r["run"]["run_id"] for r in run_log.load_local_runs() if not r["run"]["synced"]]
    k.check(f"끊긴 상태: DB 저장 실패 → 로컬 미전송 목록에 {p.run_id}", p.run_id in pending)
    uploaded = []
    with mock.patch.object(run_log, "upload", side_effect=lambda rec: (uploaded.append(rec["run"]["run_id"]), (True, ""))[1]):
        result = run_log.sync_pending()
    k.check(f"연결 복구 후 sync_pending: {result['synced']}건 업로드", p.run_id in uploaded)
    still = [r["run"]["run_id"] for r in run_log.load_local_runs() if not r["run"]["synced"]]
    k.check(f"미전송 목록에서 빠짐 (남은 미전송 {len(still)}건)", p.run_id not in still)
    return k.show()


# ---------------------------------------------------------------
# 4. 매일 수집 · 소식지 · 상세 요약
# ---------------------------------------------------------------

def daily(refresh, summary=None):
    r = mock.Mock(side_effect=refresh) if isinstance(refresh, list) else mock.Mock(return_value=refresh)
    s = mock.Mock(return_value=summary or {"agent": "summary", "status": "success", "data": {"done": 3}, "message": ""})
    with mock.patch.object(collect_graph.refresh_mod, "refresh", r), \
         mock.patch.object(collect_graph.summary_agent, "summarize_one_liners", s):
        return collect_graph.run_daily_collect(fetch_youth=False), r, s


def refreshed(saved=841, needs=3, status="success", message=""):
    return {"agent": "collector", "status": status, "data": {"saved": saved, "needs_summary": needs},
            "message": message, "searched_sources": ["온통청년", "은평구청", "지자체복지서비스", "마이홈포털"]}


def ut_b_01():
    k = Case("UT-B-01", "매일 00:00 수집 → 한 줄 요약", "공통")
    result, r, s = daily(refreshed())
    k.say(f"노드 순서: {' → '.join(x['node'] for x in result['data']['steps'] if x['stage'] == 'node_start')}")
    k.check(f"화면 문구: {result['message']}", result["message"] == "정책 841건 저장, 한 줄 요약 3건 생성")
    result0, _, s0 = daily(refreshed(needs=0))
    k.check(f"새로 요약할 정책 0건이면 요약 건너뜀 (요약 호출 {s0.call_count}회)", s0.call_count == 0)
    return k.show()


def ut_b_02():
    k = Case("UT-B-02", "수집 실패 시 재시도 · 전날 저장분 유지", "공통")
    result, r, s = daily([httpx.ConnectError("down"), refreshed()])
    k.check(f"① 1회 끊김 → 재시도 성공 (refresh {r.call_count}회, status={result['status']})",
            r.call_count == 2 and result["status"] == "success")
    result2, r2, s2 = daily([httpx.ConnectError("down")] * 2)
    k.check(f"② 두 번 다 실패 → 요약 안 함 (refresh {r2.call_count}회, 요약 {s2.call_count}회)",
            r2.call_count == 2 and s2.call_count == 0)
    k.say(f"   문구: {result2['message'][:80]}…")
    k.check("   '기존 저장분으로 동작' 안내", "기존 저장분" in result2["message"])
    result3, r3, _ = daily(refreshed(status="failed", message="Supabase 쓰기 권한이 없습니다."))
    k.check(f"③ 권한 오류는 다시 해도 같으므로 재시도 안 함 (refresh {r3.call_count}회)", r3.call_count == 1)
    result4, _, _ = daily(refreshed(), {"agent": "summary", "status": "failed", "data": {}, "message": "LLM 오류"})
    k.check(f"④ 요약만 실패 → 저장분 유지 안내: …{result4['message'][-20:]}", "정책 841건은 저장됨" in result4["message"])
    return k.show()


def draft(decision="send"):
    return {"agent": "mail", "status": "success",
            "data": {"decision": decision, "reason": "새 정책 2건" if decision == "send" else "새로 보낼 정책 없음",
                     "draft": {"subject": "[케찹레터] 이하영님 맞춤 정책 소식",
                               "to": "test-user-01@example.com", "policy_ids": ["EP-4645", "YC-0001"]}
                     if decision == "send" else None},
            "message": ""}


def ut_m_01():
    k = Case("UT-M-01", "소식지 사람 승인 단계", P1)
    send = mock.Mock(side_effect=lambda resp, approved, approver: {
        "status": "success", "data": {"approved": approved}, "message": "발송 완료" if approved else "승인 거부로 발송하지 않음"})
    with mock.patch.object(mail_graph.mail_agent, "run_mail_agent", return_value=draft()), \
         mock.patch.object(mail_graph.mail_agent, "approve_and_send", send):
        started = mail_graph.start_newsletter(HAYOUNG, [], [], thread_id="ut-m-01a", render=False)
        k.check(f"초안 후 status = {started['status']} · 받는 사람 {started['ask']['to']}", started["status"] == "waiting")
        k.check(f"승인 전 발송 호출 {send.call_count}회", send.call_count == 0)
        rejected = mail_graph.approve_newsletter(False, "김서영", thread_id="ut-m-01a", graph=started["graph"])
        k.check(f"거부 → approved={send.call_args.kwargs['approved']} · {rejected['message']}",
                send.call_args.kwargs["approved"] is False)
        started2 = mail_graph.start_newsletter(HAYOUNG, [], [], thread_id="ut-m-01b", render=False)
        approved = mail_graph.approve_newsletter(True, "김서영", thread_id="ut-m-01b", graph=started2["graph"])
        k.check(f"승인 → approved={send.call_args.kwargs['approved']} · 승인자 {send.call_args.kwargs['approver']} · "
                f"{approved['message']}", send.call_args.kwargs["approved"] is True)
    return k.show()


def ut_m_02():
    k = Case("UT-M-02", "보낼 정책 없음 · 초안 실패", P1)
    send = mock.Mock()
    with mock.patch.object(mail_graph.mail_agent, "run_mail_agent", return_value=draft("skip")), \
         mock.patch.object(mail_graph.mail_agent, "approve_and_send", send):
        skipped = mail_graph.start_newsletter(HAYOUNG, [], [], thread_id="ut-m-02a", render=False)
    k.check(f"① skip → 승인 단계 없이 끝남 (status={skipped['status']}, 발송 {send.call_count}회)",
            skipped["status"] == "done" and send.call_count == 0)
    k.say(f"   사유: {skipped['final']['message']}")
    failed = {"agent": "mail", "status": "failed", "data": {}, "message": "초안 생성 실패"}
    with mock.patch.object(mail_graph.mail_agent, "run_mail_agent", return_value=failed):
        broken = mail_graph.start_newsletter(HAYOUNG, [], [], thread_id="ut-m-02b", render=False)
    k.say(f"② 초안 failed → {broken['final']['message']}")
    k.check("   문구가 '소식지 초안 단계에서'로 시작", broken["final"]["message"].startswith("소식지 초안 단계에서"))
    return k.show()


def ut_d_01():
    k = Case("UT-D-01", "상세 화면 AI 요약", f"{P1} · {P2}")
    ok = {"agent": "summary", "status": "success", "data": {"summary": {"지원내용": "응시료 지원"}}, "message": ""}
    with mock.patch.object(detail.summary_agent, "summarize_detail", return_value=ok) as s:
        r1 = detail.get_detail_summary("EP-4645")
    k.check(f"이하영 EP-4645 → status={r1['status']} · 요약 전달", r1["status"] == "success" and r1["data"]["summary"])
    k.check(f"요약 에이전트에 policy_id={s.call_args.kwargs['policy_id']} 전달", s.call_args.kwargs["policy_id"] == "EP-4645")
    with mock.patch.object(detail.summary_agent, "summarize_detail", side_effect=httpx.ConnectError("down")):
        r2 = detail.get_detail_summary("WF-WLF00004691")
    k.say(f"최승빈 WF-WLF00004691 (끊김) → {r2['message'][:60]}…")
    k.check("문구가 'AI 요약 단계에서'로 시작 + 네트워크 안내",
            r2["message"].startswith("AI 요약 단계에서") and "네트워크" in r2["message"])
    return k.show()


CASES = {
    "UT-O-01": ut_o_01, "UT-O-02": ut_o_02, "UT-O-03": ut_o_03, "UT-O-04": ut_o_04,
    "UT-O-05": ut_o_05, "UT-O-06": ut_o_06,
    "UT-N-01": ut_n_01, "UT-N-02": ut_n_02, "UT-N-03": ut_n_03, "UT-N-04": ut_n_04,
    "UT-N-05": ut_n_05, "UT-N-06": ut_n_06,
    "UT-B-01": ut_b_01, "UT-B-02": ut_b_02,
    "UT-M-01": ut_m_01, "UT-M-02": ut_m_02,
    "UT-D-01": ut_d_01,
}


def main(argv) -> int:
    if "--list" in argv:
        print("\n".join(CASES))
        return 0
    picked = [a.upper() for a in argv if not a.startswith("-")] or list(CASES)
    unknown = [p for p in picked if p not in CASES]
    if unknown:
        print(f"없는 ID: {unknown} (--list 로 확인)")
        return 2
    results = {case_id: CASES[case_id]() for case_id in picked}
    if len(picked) > 1:
        passed = sum(results.values())
        print(f"전체 {len(results)}건 중 통과 {passed}건 · 실패 {len(results) - passed}건")
    return 0 if all(results.values()) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
