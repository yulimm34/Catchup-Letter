"""요약 에이전트 테스트 (담당: 이가영)

OpenAI 를 부르지 않고 가짜 응답으로 한 줄 요약(전체, 동시 처리)·롤다운 요약(클릭)·지원자격 표시·
검사·재작성·실패 처리·저장·재사용을 확인한다.

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_summary_agent -v
"""

import os

# 테스트는 절대 실제 DB 를 쓰지 않는다 (.env 에 STORE_BACKEND=supabase 가 있어도 파일로 실행)
os.environ["STORE_BACKEND"] = "file"
import json
import os
import tempfile
import threading
import unittest
from types import SimpleNamespace as NS

from src.agents_gayeong import policy_store, schema, summary_agent as sa

RAW = ("미취업청년 자격증 응시료 지원사업(마감)\n지원대상\n공고일 기준 19세~39세 (1987년~2007년 출생)\n"
       "공고일 기준 은평구 주민등록자\n지원내용\n당해연도에 응시한 시험의 응시료 최대 10만원 지급\n"
       "1인당 생애1회 최대 10만원까지 지원가능")
DETAILS = {"상세내용": "당해연도에 응시한 시험의 응시료 최대 10만원 지급", "신청방법": "이메일접수",
           "제출서류": "신청서", "유의사항": "신청일 현재 미취업자 및 사업등록사실이 없는 자", "문의처": "02-351-6884"}

ONE_GOOD = {"한줄요약": "생애 1회 최대 10만원 자격증 응시료 지원", "근거": "응시료 최대 10만원 지급"}
DETAIL_GOOD = {"대상": {"요약": "은평구 거주 19~39세 미취업 청년", "근거": "공고일 기준 19세~39세"},
               "내용": {"요약": "자격증 응시료 생애 1회 최대 10만원", "근거": "응시료 최대 10만원 지급"}}


class FakeLLM:
    """handler(instructions, input) → 답 dict. 여러 스레드가 동시에 불러도 안전."""

    def __init__(self, handler):
        self.handler, self.calls, self.lock = handler, 0, threading.Lock()
        self.responses = self

    def create(self, **kwargs):
        with self.lock:
            self.calls += 1
        answer = self.handler(kwargs["instructions"], kwargs["input"])
        if isinstance(answer, Exception):
            raise answer
        return NS(output_text=json.dumps(answer, ensure_ascii=False))


def sequence(*answers):
    """호출 순서대로 답을 돌려주는 handler."""
    items = list(answers)
    return lambda instructions, text: items.pop(0)


def make_policy(policy_id="EP-4645", title="미취업청년 자격증 응시료 지원사업", **extra):
    base = {"policy_id": policy_id, "title": title, "source": "은평구청", "source_url": "https://www.ep.go.kr",
            "raw_text": RAW, "details": DETAILS, "apply_type": "마감", "region": ["서울특별시 은평구"],
            "age_min": 19, "age_max": 39, "employment": ["미취업자", "단기근로자"],
            "income": {"text": "", "type": None, "value": None}}
    base.update(extra)
    return schema.finalize(base)


class SummaryAgentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = policy_store.STORE_PATH
        policy_store.STORE_PATH = os.path.join(self.tmp.name, "store.json")
        self.save([make_policy()])

    def tearDown(self):
        policy_store.STORE_PATH = self.old
        self.tmp.cleanup()

    def save(self, policies):
        policy_store.save_store({"updated_at": "2026-11-13T00:00:00+09:00", "base_date": "2026-11-13",
                                 "mode": "전체 교체", "sources": {}, "policies": policies})

    # ── ① 한 줄 요약 ──────────────────────────────────────────────

    def test_one_liners_for_all_policies_in_parallel(self):
        self.save([make_policy("P1", "정책 일"), make_policy("P2", "정책 이"), make_policy("P3", "정책 삼")])
        llm = FakeLLM(lambda instructions, text: ONE_GOOD)
        result = sa.summarize_one_liners(client=llm, concurrency=3)
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["data"]["done"], 3)
        self.assertEqual(llm.calls, 3)                                   # 정책 하나씩 따로
        card = sa.card_view(policy_store.get_policy("P2"))
        self.assertEqual(card["한줄요약"], ONE_GOOD["한줄요약"])
        self.assertEqual(card["badge"], "마감")

    def test_one_liner_wrong_number_is_rewritten_then_falls_back(self):
        wrong = {"한줄요약": "최대 20만원 자격증 응시료 지원", "근거": "응시료 최대 10만원 지급"}  # 원문은 10만원
        result = sa.summarize_one_liners(client=FakeLLM(sequence(wrong, ONE_GOOD)))
        self.assertEqual(result["data"]["done"], 1)
        self.assertIn("10만원", policy_store.get_policy("EP-4645")["summary"]["한줄요약"])

        sa.summarize_one_liners(client=FakeLLM(sequence(wrong, wrong)), only_missing=False)  # 끝까지 틀림 (다시 만들기)
        summary = policy_store.get_policy("EP-4645")["summary"]
        self.assertEqual(summary["one_liner_status"], "ready")             # 원문에 없는 숫자만 빼고 AI 요약 사용
        self.assertNotIn("20만원", summary["한줄요약"])
        self.assertIn("응시료", summary["한줄요약"])

        no_source = {"한줄요약": "자격증 응시료 지원", "근거": "원문에 전혀 없는 문장입니다"}   # 근거가 원문에 없으면
        sa.summarize_one_liners(client=FakeLLM(sequence(no_source, no_source)), only_missing=False)
        summary = policy_store.get_policy("EP-4645")["summary"]
        self.assertEqual(summary["one_liner_status"], "fallback")          # 지어내지 않고 원문 일부로 대신
        self.assertTrue(summary["한줄요약"].startswith("당해연도에 응시한"))
        self.assertNotIn("…", summary["한줄요약"])                         # 말줄임표 없이 끊김

    def test_one_liner_failure_of_one_does_not_stop_others(self):
        self.save([make_policy("P1", "정책 일"), make_policy("P2", "정책 이")])
        llm = FakeLLM(lambda i, text: RuntimeError("API 오류") if "정책 이" in text else ONE_GOOD)
        result = sa.summarize_one_liners(client=llm, concurrency=2)
        self.assertEqual(result["data"]["done"], 1)
        self.assertEqual(len(result["data"]["failed"]), 1)
        self.assertNotIn("한줄요약", policy_store.get_policy("P2").get("summary") or {})

    def test_one_liner_limit_for_testing(self):
        self.save([make_policy(f"P{i}", f"정책 {i}") for i in range(5)])
        llm = FakeLLM(lambda i, text: ONE_GOOD)
        self.assertEqual(sa.summarize_one_liners(client=llm, limit=2)["data"]["total"], 2)
        self.assertEqual(llm.calls, 2)

    # ── ② 롤다운 AI 요약 ──────────────────────────────────────────

    def test_detail_saves_content_and_qualifications(self):
        sa.summarize_one_liners(client=FakeLLM(lambda i, t: ONE_GOOD))
        result = sa.summarize_detail("EP-4645", client=FakeLLM(sequence(DETAIL_GOOD)))
        s = result["data"]["summary"]
        self.assertEqual(result["data"]["panel_status"], sa.READY)
        self.assertEqual(s["지원내용"]["내용"], "자격증 응시료 생애 1회 최대 10만원")
        self.assertEqual(s["지원자격"], {"연령": "만 19~39세", "혼인여부": "공고 확인 필요",
                                        "거주지역": "서울특별시 은평구", "소득": "공고 확인 필요",
                                        "취업상태": "미취업자 · 단기근로자"})
        self.assertEqual(s["한줄요약"], ONE_GOOD["한줄요약"])               # 00:00 한 줄 요약은 그대로
        self.assertEqual(policy_store.get_policy("EP-4645")["summary"]["지원내용"], s["지원내용"])   # 저장됨

    def test_detail_reused_same_day_without_llm(self):
        sa.summarize_detail("EP-4645", client=FakeLLM(sequence(DETAIL_GOOD)))
        llm = FakeLLM(sequence())
        result = sa.summarize_detail("EP-4645", client=llm)
        self.assertTrue(result["data"]["reused"])
        self.assertEqual(llm.calls, 0)

    def test_detail_wrong_evidence_becomes_unknown(self):
        wrong = json.loads(json.dumps(DETAIL_GOOD))
        wrong["대상"]["근거"] = "원문에 없는 지어낸 문장"
        result = sa.summarize_detail("EP-4645", client=FakeLLM(sequence(wrong, wrong)))
        s = result["data"]["summary"]
        self.assertEqual(s["지원내용"]["대상"], sa.UNKNOWN)
        self.assertEqual(result["data"]["panel_status"], sa.PARTIAL)
        self.assertTrue(s["issues"])

    def test_detail_failure_shows_qualifications_without_saving(self):
        result = sa.summarize_detail("EP-4645", client=FakeLLM(lambda i, t: RuntimeError("API 오류")))
        s = result["data"]["summary"]
        self.assertEqual(result["status"], "failed")
        self.assertEqual(s["지원내용"]["대상"], sa.FAILED_TEXT)
        self.assertEqual(s["지원자격"]["연령"], "만 19~39세")              # 코드 부분은 보임
        self.assertIsNone(policy_store.get_policy("EP-4645")["summary"])  # 저장 안 함

    def test_unknown_policy(self):
        self.assertEqual(sa.summarize_detail("없는번호", client=FakeLLM(sequence()))["status"], "failed")

    # ── 지원자격 표시 · 카드 ─────────────────────────────────────

    def test_qualification_formats(self):
        q = lambda **kw: sa.qualifications(make_policy(**kw))
        self.assertEqual(q(age_min=None, age_max=34, missing_fields=[])["연령"], "만 34세 이하")
        self.assertEqual(q(marital="무관")["혼인여부"], "제한 없음")
        self.assertEqual(q(employment=["무관"])["취업상태"], "제한 없음")
        self.assertEqual(q(region=["전국"])["거주지역"], "전국")
        self.assertEqual(q(region=["서울특별시", "경기도", "부산광역시", "대구광역시"])["거주지역"],
                         "서울특별시, 경기도 외 2곳")
        self.assertEqual(q(income={"text": "", "type": "무관", "value": None})["소득"], "제한 없음")
        self.assertEqual(q(income={"text": "", "type": "중위소득", "value": 60})["소득"], "기준 중위소득 60% 이하")
        self.assertEqual(q(income={"text": "", "type": "연소득", "value": 5000})["소득"], "연소득 5,000만원 이하")

    def test_card_view_without_summary_uses_original_text(self):
        card = sa.card_view(make_policy(apply_type="기간", apply_start="2026-11-01", apply_end="2026-11-30"))
        self.assertTrue(card["한줄요약"].startswith("당해연도에 응시한"))
        self.assertEqual(card["신청기간"], "~ 2026.11.30")
        self.assertEqual(sa.card_view(make_policy(apply_type="상시"))["신청기간"], "상시")
        self.assertEqual(sa.card_view(make_policy(apply_type="운영중"))["신청기간"], "운영 중 · 공고 확인")

    def test_status_badge(self):
        today, badge = "2026-11-13", policy_store.status_badge
        self.assertEqual(badge({"apply_type": "마감"}, today), "마감")
        self.assertEqual(badge({"apply_type": "기간", "apply_end": "2026-10-31"}, today), "마감")
        self.assertEqual(badge({"apply_type": "상시"}, today), "상시")
        self.assertEqual(badge({"apply_type": "예정"}, today), "오픈예정")
        self.assertEqual(badge({"apply_type": "기간", "apply_start": "2026-12-01", "apply_end": "2026-12-31"}, today), "오픈예정")
        self.assertEqual(badge({"apply_type": "기간", "apply_start": "2026-11-01", "apply_end": "2026-12-31"}, today), "신청마감 D-48")
        self.assertEqual(badge({"apply_type": "기간", "apply_end": "2026-11-13"}, today), "신청마감 D-Day")
        self.assertEqual(badge({"apply_type": "운영중"}, today), "운영중")
        self.assertEqual(badge({"apply_type": "마감", "apply_end": "2026-03-31"}, today), "마감")   # 신청 끝났으면 운영 중이어도 마감
        self.assertEqual(badge({"apply_type": None}, today), "확인 필요")

if __name__ == "__main__":
    unittest.main()
