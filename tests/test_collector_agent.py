"""수집+정제 에이전트 테스트 (담당: 이가영)

OpenAI 를 실제로 부르지 않고 가짜 응답으로 판단 흐름·안전장치·출력 형식을 검사한다.
(유림님 tests/test_policy_summarizer.py 와 같은 방식)

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_collector_agent -v
"""

import os

# 테스트는 절대 실제 DB 를 쓰지 않는다 (.env 에 STORE_BACKEND=supabase 가 있어도 파일로 실행)
os.environ["STORE_BACKEND"] = "file"
import json
import os
import tempfile
import unittest
from types import SimpleNamespace as NS

from src.agents_gayeong import collector_agent, eunpyeong_source, policy_store, refresh, region_names, schema, youth_codes, youth_source


def call(name, args, call_id):
    return NS(type="function_call", name=name, arguments=json.dumps(args, ensure_ascii=False), call_id=call_id)


class FakeResponses:
    """정해 둔 순서대로 LLM 응답을 돌려주는 가짜 클라이언트."""

    def __init__(self, steps):
        self.steps, self.calls = list(steps), []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, dict):
            return NS(id=f"r{len(self.calls)}", output=[], output_text=json.dumps(step, ensure_ascii=False))
        return NS(id=f"r{len(self.calls)}", output=step, output_text="")


def fake_client(steps):
    return NS(responses=FakeResponses(steps))


PROFILE = {"region": "서울특별시 은평구", "age": 28, "marital": "미혼", "employment": "미취업자", "income": 0}


class CollectorFlowTest(unittest.TestCase):
    def setUp(self):
        collector_agent.USE_SAMPLE_YOUTH = True
        collector_agent.USE_SAMPLE_EUNPYEONG = True

    def test_extra_search_and_output_format(self):
        client = fake_client([
            [call("search_youth_policies", {"keyword": "자격증", "region": "서울특별시 은평구"}, "c1")],
            [call("search_eunpyeong_policies", {"keyword": "자격증"}, "c2")],
            {"status": "success", "policy_ids": ["eunpyeong_sample_001"], "message": "은평구청에서 찾음"},
        ])
        progress = []
        result = collector_agent.collect("자격증", PROFILE, client=client, on_progress=progress.append)

        self.assertEqual(result["status"], "success")
        self.assertEqual(set(result), {"agent", "status", "data", "message", "searched_sources"})
        self.assertEqual(result["searched_sources"], ["온통청년", "은평구청"])
        self.assertEqual(result["data"]["not_found_sources"], ["온통청년"])
        policy = result["data"]["policies"][0]
        self.assertEqual(list(policy), schema.SCHEMA_KEYS)          # 합의한 20개 컬럼 그대로
        stages = [p["stage"] for p in progress]
        self.assertEqual(stages[0], "start")
        self.assertIn("searching_local", stages)
        self.assertEqual(stages[-1], "done")

    def test_invented_policy_is_blocked(self):
        client = fake_client([
            [call("search_youth_policies", {"keyword": "자격증", "region": "서울특별시 은평구"}, "c1")],
            {"status": "success", "policy_ids": ["지어낸_정책"], "message": "찾음"},
        ])
        result = collector_agent.collect("자격증", PROFILE, client=client)
        self.assertEqual(result["data"]["policies"], [])
        self.assertEqual(result["status"], "insufficient_results")

    def test_extra_search_limit(self):
        steps = [[call("search_eunpyeong_policies", {"keyword": "자격증"}, f"c{i}")] for i in range(3)]
        steps.append({"status": "insufficient_results", "policy_ids": [], "message": "없음"})
        client = fake_client(steps)
        collector_agent.collect("자격증", PROFILE, client=client)
        third_output = json.loads(client.responses.calls[3]["input"][0]["output"])
        self.assertIn("error", third_output)                        # 3번째 구청 탐색은 거절

    def test_failure_returns_failed(self):
        client = fake_client([RuntimeError("API 오류")])
        progress = []
        result = collector_agent.collect("자격증", PROFILE, client=client, on_progress=progress.append)
        self.assertEqual(result["status"], "failed")
        self.assertEqual(progress[-1]["stage"], "failed")

    def test_progress_error_does_not_stop_agent(self):
        def broken(_):
            raise ValueError("화면 오류")
        client = fake_client([{"status": "insufficient_results", "policy_ids": [], "message": "없음"}])
        result = collector_agent.collect("이력서 사진", PROFILE, client=client, on_progress=broken)
        self.assertEqual(result["status"], "insufficient_results")


class SchemaTest(unittest.TestCase):
    def base(self, **extra):
        policy = {"policy_id": "TEST-1", "title": "t", "source": "온통청년", "source_url": "u",
                  "raw_text": "r", "details": {}, "income": {}}
        policy.update(extra)
        return policy

    def test_base_date_is_korean_time(self):
        self.assertRegex(schema.base_date(), r"^\d{4}-\d{2}-\d{2}$")

    def test_category_mapping(self):
        self.assertEqual(schema.to_categories(["청년 일자리 지원"]), ["일자리"])
        self.assertEqual(schema.to_categories(["복지문화"]), ["금융·복지·문화"])
        self.assertEqual(schema.to_categories(["참여권리"]), ["참여·기타"])

    def test_past_end_date_becomes_closed(self):
        os.environ["TEST_BASE_DATE"] = "2026-11-11"
        try:
            final = schema.finalize(self.base(apply_type="기간", apply_start="2026-10-01", apply_end="2026-10-31"))
            self.assertEqual(final["apply_type"], "마감")
        finally:
            del os.environ["TEST_BASE_DATE"]

    def test_missing_and_allowed_values(self):
        final = schema.finalize(self.base(employment=["미취업자 및 사업등록사실이 없는 자"], marital="비혼"))
        self.assertIsNone(final["employment"])                      # 허용 값이 아니면 비우고
        self.assertIsNone(final["marital"])
        for field in ("employment", "education", "major", "special_target", "marital", "region",
                      "apply_type", "details.문의처"):
            self.assertIn(field, final["missing_fields"])           # 누락으로 기록

    def test_onthong_condition_names(self):
        final = schema.finalize(self.base(employment=["미취업자", "단기근로자"], education=["대학 졸업"],
                                          major=["무관", "공학계열"], special_target=["중소기업"]))
        self.assertEqual(final["employment"], ["미취업자", "단기근로자"])
        self.assertEqual(final["major"], ["무관"])                 # 제한없음이 섞이면 무관 하나로
        self.assertEqual(len(final), 23)


class RegionNamesTest(unittest.TestCase):
    """실제 법정동 파일 대신 작은 표로 규칙만 검사한다."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        rows = ["법정동코드\t법정동명\t폐지여부",
                "1100000000\t서울특별시\t존재", "1138000000\t서울특별시 은평구\t존재",
                "1114000000\t서울특별시 중구\t존재", "2611000000\t부산광역시 중구\t존재",
                "4100000000\t경기도\t존재", "4128000000\t경기도 고양시\t존재",
                "4128100000\t경기도 고양시 덕양구\t존재", "4128500000\t경기도 고양시 일산동구\t존재",
                "1138010100\t서울특별시 은평구 수색동\t존재",
                "2800000000\t인천광역시\t존재", "2871000000\t인천광역시 강화군\t존재",
                "1200000000\t전남광주통합특별시\t존재", "1211000000\t전남광주통합특별시 목포시\t존재"]
        path = os.path.join(cls.tmp.name, "국토교통부_전국 법정동_test.csv")
        with open(path, "w", encoding="utf-8") as file:
            file.write("\n".join(rows))
        cls.old_dir = region_names.DATA_DIR
        region_names.DATA_DIR = cls.tmp.name
        region_names.load_table.cache_clear()
        region_names._structure.cache_clear()

    @classmethod
    def tearDownClass(cls):
        region_names.DATA_DIR = cls.old_dir
        region_names.load_table.cache_clear()
        region_names._structure.cache_clear()
        cls.tmp.cleanup()

    def test_codes_to_names(self):
        self.assertEqual(region_names.codes_to_names(["11380"]), ["서울특별시 은평구"])
        self.assertEqual(region_names.codes_to_names(["11380", "11140"]), ["서울특별시"])     # 서울 전체
        self.assertEqual(region_names.codes_to_names(["41281", "41285"]), ["경기도"])         # 고양시 하위 구 전체 = 경기 전체
        self.assertEqual(region_names.codes_to_names(["11380", "11140", "26110", "41280", "28710", "12110"]), ["전국"])

    def test_legacy_codes_are_kept_as_sido(self):
        # 법정동 파일에 없는 예전 코드: 시·도로 넓게 남김 / 통합된 시·도는 통합 시·도로
        self.assertEqual(region_names.codes_to_names(["28110"]), ["인천광역시"])       # 개편 전 인천 중구
        self.assertEqual(region_names.codes_to_names(["29170"]), ["전남광주통합특별시"])  # 통합 전 광주 북구
        self.assertIsNone(region_names.codes_to_names(["99999"]))

    def test_normalize_name(self):
        self.assertEqual(region_names.normalize_name("은평구"), "서울특별시 은평구")
        self.assertEqual(region_names.normalize_name("서울 은평구"), "서울특별시 은평구")
        self.assertIsNone(region_names.normalize_name("중구"))                                  # 서울·부산 둘 다 있어 애매
        self.assertEqual(region_names.normalize_name("중구", hint_sido="부산광역시"), "부산광역시 중구")

    def test_region_overlaps(self):
        self.assertTrue(region_names.region_overlaps("서울특별시 은평구", ["서울특별시"]))
        self.assertTrue(region_names.region_overlaps("경기도 고양시 덕양구", ["경기도 고양시"]))
        self.assertFalse(region_names.region_overlaps("서울특별시 은평구", ["경기도 고양시"]))


class RefreshAndStoreTest(unittest.TestCase):
    """수집 트리거(전체 교체): 매일 전날 정책을 지우고 새로 저장, 실패한 출처만 전날 유지, 키워드 없는 목록."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
                    eunpyeong_source.EUNPYEONG_PAGES, eunpyeong_source.EUNPYEONG_SEED_KEYS)
        policy_store.STORE_PATH = os.path.join(self.tmp.name, "store.json")
        youth_source.CACHE_PATH = os.path.join(self.tmp.name, "cache.json")
        eunpyeong_source.EUNPYEONG_PAGES = []          # 테스트에서는 구청 사이트에 접속하지 않음
        eunpyeong_source.EUNPYEONG_SEED_KEYS = []      # 자동 탐색도 하지 않음
        self.old_unknown = refresh.INCLUDE_UNKNOWN_REGION
        refresh.INCLUDE_UNKNOWN_REGION = True           # 가짜 정책은 지역 정보가 없어 이 테스트에서만 포함
        self.items = [self.item("Y1", "청년 자격증 응시료"), self.item("Y2", "청년 월세 지원", "주거")]

    def tearDown(self):
        (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
         eunpyeong_source.EUNPYEONG_PAGES, eunpyeong_source.EUNPYEONG_SEED_KEYS) = self.old
        refresh.INCLUDE_UNKNOWN_REGION = self.old_unknown
        self.tmp.cleanup()

    @staticmethod
    def item(pid, name, category="일자리", content="지원 내용"):
        return {"policy_id": pid, "policy_name": name, "region": "", "min_age": 19, "max_age": 34,
                "category": category, "support_content": content, "eligibility_text": "",
                "application_period_text": "20261101 ~ 20261130", "source_url": "http://example.com", "raw_data": {}}

    def run_refresh(self, items, complete=True):
        youth_source.fetch_all = lambda *a, **k: (items, complete, "")
        return refresh.refresh(fetch_youth=True)

    def test_save_and_list_without_keyword(self):
        result = self.run_refresh(self.items)
        self.assertEqual(result["data"]["saved"], 2)
        self.assertEqual(len(policy_store.list_policies()), 2)
        self.assertEqual(len(policy_store.list_policies(categories=["주거"])), 1)
        listed = collector_agent.collect("", {"region": None})          # 키워드 없이 → LLM 없이 전체
        self.assertEqual(listed["status"], "success")
        self.assertEqual(len(listed["data"]["policies"]), 2)

    def test_full_replace_even_if_same(self):
        self.run_refresh(self.items)
        store = policy_store.load_store()
        for policy in store["policies"]:
            policy["summary"] = {"대상": "청년"}
        policy_store.save_store(store)

        result = self.run_refresh(self.items)                            # 내용이 같아도 새로 교체
        self.assertEqual(result["data"]["replaced_sources"], ["온통청년", "은평구청"])
        self.assertEqual(result["data"]["needs_summary"], 0)             # 내용이 같으면 요약은 유지
        self.assertEqual(policy_store.get_policy("Y1")["summary"], {"대상": "청년"})

        self.items[0]["support_content"] = "내용이 바뀜"                  # 내용이 바뀌면 요약도 새로
        self.run_refresh(self.items)
        self.assertIsNone(policy_store.get_policy(self.items[0]["policy_id"])["summary"])

    def test_policies_missing_today_are_deleted(self):
        self.run_refresh(self.items)
        result = self.run_refresh(self.items[:1])                        # 오늘은 Y1 만 있음
        self.assertEqual(result["data"]["saved"], 1)
        self.assertIsNone(policy_store.get_policy("Y2"))                 # 전날 정책은 삭제

    def test_interrupted_fetch_keeps_yesterday_for_that_source(self):
        self.run_refresh(self.items)
        result = self.run_refresh(self.items[:1], complete=False)        # 중간에 막힘
        self.assertEqual(result["data"]["saved"], 2)                     # 지우지 않고 전날 2건 유지
        self.assertEqual(result["data"]["kept_sources"], ["온통청년"])

    def test_no_store_returns_failed(self):
        listed = collector_agent.collect("", {"region": None})
        self.assertEqual(listed["status"], "failed")


class YouthCodesTest(unittest.TestCase):
    """온통청년 조건 코드 해석 (표에 없는 코드는 추측하지 않음)."""

    RAW = {"mrgSttsCd": "0055003", "jobCd": "0013003,0013007", "schoolCd": "0049010",
           "plcyMajorCd": "0011005", "sbizCd": "0014001,9999999", "earnCndSeCd": "0043002",
           "earnMinAmt": "0", "earnMaxAmt": "5000", "sprtTrgtAgeLmtYn": "Y"}

    def test_decode(self):
        self.assertEqual(youth_codes.decode_one(self.RAW, "marital"), "무관")
        self.assertEqual(youth_codes.decode_list(self.RAW, "employment"), ["미취업자", "단기근로자"])
        self.assertEqual(youth_codes.decode_list(self.RAW, "education"), ["무관"])
        self.assertEqual(youth_codes.decode_list(self.RAW, "special_target"), ["중소기업"])   # 모르는 코드는 버림
        self.assertEqual(youth_codes.decode_income(self.RAW),
                         {"text": "연소득 5000만원 이하", "type": "연소득", "value": 5000})
        self.assertTrue(youth_codes.age_unlimited(self.RAW))

    def test_unknown_codes_stay_empty(self):
        self.assertIsNone(youth_codes.decode_list({"jobCd": "1234567"}, "employment"))
        self.assertIsNone(youth_codes.decode_list({}, "education"))

    def test_youth_policy_gets_conditions(self):
        item = {"policy_id": "Y9", "policy_name": "테스트", "region": "", "min_age": None, "max_age": None,
                "category": "일자리", "support_content": "x", "eligibility_text": "",
                "application_period_text": "", "source_url": "http://x", "raw_data": self.RAW}
        final = schema.finalize(youth_source.to_common(item))
        self.assertEqual(final["employment"], ["미취업자", "단기근로자"])
        self.assertEqual(final["major"], ["공학계열"])
        self.assertNotIn("age_min", final["missing_fields"])       # 연령 제한 없음(N)이면 누락 아님


class FakeSupabase:
    """Supabase 대신 쓰는 메모리 DB (upsert / delete.neq / select.order.range / insert / limit)."""

    def __init__(self):
        self.tables = {}

    def table(self, name):
        return FakeQuery(self.tables.setdefault(name, []))


class FakeQuery:
    def __init__(self, rows):
        self.rows, self.op, self.payload, self.filters = rows, None, None, []
        self.sort, self.desc, self.window, self.cap = None, False, None, None

    def upsert(self, rows, on_conflict):
        self.op, self.payload, self.key = "upsert", rows, on_conflict
        return self

    def insert(self, row):
        self.op, self.payload = "insert", row
        return self

    def delete(self):
        self.op = "delete"
        return self

    def select(self, _):
        self.op = "select"
        return self

    def neq(self, column, value):
        self.filters.append((column, value))
        return self

    def order(self, column, desc=False):
        self.sort, self.desc = column, desc
        return self

    def range(self, start, end):
        self.window = (start, end)
        return self

    def limit(self, count):
        self.cap = count
        return self

    def execute(self):
        if self.op == "upsert":
            for row in self.payload:
                self.rows[:] = [r for r in self.rows if r[self.key] != row[self.key]] + [dict(row)]
        elif self.op == "insert":
            self.rows.append(dict(self.payload))
        elif self.op == "delete":
            for column, value in self.filters:
                self.rows[:] = [r for r in self.rows if r.get(column) == value]
        data = sorted(self.rows, key=lambda r: str(r.get(self.sort)), reverse=self.desc) if self.sort else list(self.rows)
        if self.window:
            data = data[self.window[0]:self.window[1] + 1]
        if self.cap:
            data = data[:self.cap]
        return NS(data=data)


class DbBackendTest(unittest.TestCase):
    """STORE_BACKEND=supabase: 전체 교체 저장과 읽기 (가짜 DB 로 확인)."""

    def setUp(self):
        os.environ["STORE_BACKEND"] = "supabase"
        policy_store._agent_client = FakeSupabase()

    def tearDown(self):
        os.environ["STORE_BACKEND"] = "file"        # 다음 테스트도 파일로
        policy_store._agent_client = None

    def store(self, stamp, ids):
        return {"updated_at": stamp, "base_date": stamp[:10], "mode": "전체 교체", "sources": {"온통청년": {"count": len(ids)}},
                "policies": [{"policy_id": pid, "title": pid, "source": "온통청년", "raw_text": "r", "summary": None} for pid in ids]}

    def test_full_replace_in_db(self):
        policy_store.save_store(self.store("2026-11-12T00:00:01+09:00", ["A", "B"]))
        policy_store.save_store(self.store("2026-11-13T00:00:01+09:00", ["A", "C"]))
        loaded = policy_store.load_store()
        self.assertEqual(sorted(p["policy_id"] for p in loaded["policies"]), ["A", "C"])   # B 는 삭제
        self.assertEqual(loaded["updated_at"], "2026-11-13T00:00:01+09:00")
        self.assertNotIn("refreshed_at", loaded["policies"][0])


class ScopeTest(unittest.TestCase):
    """수집 범위: 서울특별시·경기도 + 전국 정책만 저장 (페르소나 기준)."""

    def test_in_scope_rules(self):
        sidos = ["서울특별시", "경기도"]
        self.assertTrue(region_names.in_scope(["서울특별시 은평구"], sidos))
        self.assertTrue(region_names.in_scope(["경기도"], sidos))
        self.assertTrue(region_names.in_scope(["부산광역시", "경기도 고양시"], sidos))      # 하나라도 포함되면
        self.assertTrue(region_names.in_scope(["전국"], sidos))
        self.assertFalse(region_names.in_scope(["전국"], sidos, include_nationwide=False))
        self.assertFalse(region_names.in_scope(["부산광역시 중구"], sidos))
        self.assertTrue(region_names.in_scope(None, sidos))                                # 지역 정보 없음 → 매칭에서 판단
        self.assertFalse(region_names.in_scope(None, sidos, include_unknown=False))

    def test_refresh_keeps_only_target_regions(self):
        tmp = tempfile.TemporaryDirectory()
        old = (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
               eunpyeong_source.EUNPYEONG_PAGES, youth_source.policy_regions, eunpyeong_source.EUNPYEONG_SEED_KEYS)
        try:
            policy_store.STORE_PATH = os.path.join(tmp.name, "store.json")
            youth_source.CACHE_PATH = os.path.join(tmp.name, "cache.json")
            eunpyeong_source.EUNPYEONG_PAGES = []
            eunpyeong_source.EUNPYEONG_SEED_KEYS = []
            regions = {"S": ["서울특별시"], "G": ["경기도 고양시"], "N": ["전국"], "B": ["부산광역시"],
                       "M": ["부산광역시", "서울특별시", "전북특별자치도"], "U": None}
            youth_source.policy_regions = lambda item: regions[item["policy_id"]]
            items = [RefreshAndStoreTest.item(pid, pid) for pid in regions]
            youth_source.fetch_all = lambda *a, **k: (items, True, "")
            result = refresh.refresh(fetch_youth=True)
            # 기본값: 서울·경기 청년이 대상인 정책 (S, G, 전국 N, 서울 포함 여러 시·도 M)
            # 다른 시·도만(B), 지역 정보 없음(U)은 저장하지 않음
            self.assertEqual(sorted(p["policy_id"] for p in policy_store.load_policies()), ["G", "M", "N", "S"])
            self.assertEqual(policy_store.get_policy("M")["region"], ["부산광역시", "서울특별시", "전북특별자치도"])  # 원래대로
            self.assertIn("범위 밖 2건 제외", result["data"]["sources"]["온통청년"]["note"])
            # 화면 필터: 전국(필터 없음) → 전부, 전북 → 전북도 실제 대상인 N·M 만, 서울 은평구 → S·N·M
            self.assertEqual(len(policy_store.list_policies()), 4)
            self.assertEqual(sorted(p["policy_id"] for p in policy_store.list_policies(region="전북특별자치도")), ["M", "N"])
            self.assertEqual(sorted(p["policy_id"] for p in policy_store.list_policies(region="서울특별시 은평구")), ["M", "N", "S"])
        finally:
            (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
             eunpyeong_source.EUNPYEONG_PAGES, youth_source.policy_regions, eunpyeong_source.EUNPYEONG_SEED_KEYS) = old
            tmp.cleanup()


class FetchAllTest(unittest.TestCase):
    """온통청년이 중간에 400 을 주면, 전체 건수에 못 미쳤을 때 '끝까지 받음'으로 처리하지 않는다."""

    def setUp(self):
        self.old = (youth_source.fetch_policies, youth_source.fetch_total, youth_source.REQUEST_DELAY)
        youth_source.REQUEST_DELAY = 0

    def tearDown(self):
        youth_source.fetch_policies, youth_source.fetch_total, youth_source.REQUEST_DELAY = self.old

    def run_pages(self, pages_ok, total):
        class Http400(Exception):
            response = NS(status_code=400)

        def fake(page, page_size):
            if page > pages_ok:
                raise Http400()
            return [{"policy_id": f"{page}-{i}"} for i in range(page_size)]
        youth_source.fetch_policies = fake
        youth_source.fetch_total = lambda: total
        return youth_source.fetch_all(max_pages=50, delay=0)

    def test_400_before_total_is_incomplete(self):
        policies, complete, reason = self.run_pages(pages_ok=28, total=3955)   # 2,800건에서 끊김
        self.assertEqual(len(policies), 2800)
        self.assertFalse(complete)
        self.assertIn("3955건 중 2800건", reason)

    def test_400_after_total_is_complete(self):
        policies, complete, _ = self.run_pages(pages_ok=3, total=300)
        self.assertTrue(complete)


class ApplyTypeTest(unittest.TestCase):
    """온통청년 신청 유형: 날짜 > 상시 코드 > 문장(마감·예정·상시) > 운영기간 > 확인 필요."""
    TODAY = "2026-11-13"

    def decide(self, raw, start=None, end=None):
        return youth_codes.decide_apply_type(raw, start, end, self.TODAY)

    def test_rules(self):
        self.assertEqual(self.decide({"aplyPrdSeCd": "0057001"}, "2026-11-01", "2026-12-31"), "기간")
        self.assertEqual(self.decide({"bizPrdEtcCn": "2026-01-01~2026-12-31"}, "2026-03-01", "2026-03-31"), "기간")  # 신청 날짜 우선
        self.assertEqual(self.decide({"aplyPrdSeCd": "0057002"}), "상시")
        self.assertEqual(self.decide({"plcyAplyMthdCn": "예산소진으로 조기마감"}), "마감")
        self.assertEqual(self.decide({"bizPrdEtcCn": "2026-01-01~2026-12-31",
                                      "plcyAplyMthdCn": "27년 하반기 모집 예정"}), "예정")      # 운영 중이어도 모집 예정
        self.assertEqual(self.decide({"bizPrdEtcCn": "2026. 1월 ~ 예산소진시"}), "상시")
        self.assertEqual(self.decide({"bizPrdEtcCn": "2026-01-01~2026-12-31"}), "운영중")       # 신청 정보 없이 운영만
        self.assertEqual(self.decide({"bizPrdBgngYmd": "20250101", "bizPrdEndYmd": "20251231"}), "마감")
        self.assertEqual(self.decide({"bizPrdBgngYmd": "20270101", "bizPrdEndYmd": "20271231"}), "예정")
        self.assertIsNone(self.decide({"aplyPrdSeCd": "0057003"}))                              # 정보 없음

    def test_closed_words_win_over_soon(self):
        self.assertEqual(self.decide({"bizPrdEtcCn": "'25년 예산 소진으로 예산 확보시 신규 모집 예정"}), "마감")


if __name__ == "__main__":
    unittest.main()
