"""은평구청 자동 탐색 테스트 (실제 사이트·OpenAI 에 접속하지 않음)

가짜 은평구청 페이지 묶음으로 확인하는 것
  - 시작 페이지에서 왼쪽 메뉴 링크를 따라가며 '복지 > 청년' 경로의 정책 페이지만 모은다
  - 청년 메뉴 밖 페이지(복지 > 어르신)는 수집하지 않고, 그 페이지의 링크도 따라가지 않는다
  - 정책 본문이 없는 메뉴 소개 페이지는 수집하지 않는다
  - 갱신 때 본문이 전날과 같으면 LLM 을 다시 부르지 않는다
  - 자동 탐색이 통째로 실패하면 전날 구청 정책을 유지한다

실행 (프로젝트 최상위 폴더에서):
  python -X utf8 -m unittest tests.test_eunpyeong_discovery -v
"""

import os

os.environ["STORE_BACKEND"] = "file"
import tempfile
import unittest

from bs4 import BeautifulSoup

from src.agents_gayeong import eunpyeong_source as ep, policy_store, refresh, youth_source


def page(path, links, body=""):
    lnb = "".join(f'<li><a href="/www/contents.do?key={k}">메뉴{k}</a></li>' for k in links)
    crumbs = " &gt; ".join(f"<span>{p}</span>" for p in ["홈"] + path)
    return f"""<html><head><title>{path[-1]} | 은평구청</title></head><body>
    <div id="gnb"><a href="/www/contents.do?key=1">전체메뉴</a></div>
    <div class="lnb"><ul>{lnb}</ul></div>
    <div id="contents"><div class="location">{crumbs}</div><h3>{path[-1]}</h3>
    <div class="cont">{body}</div></div>
    <div class="manager">담당자 정보 청년정책과</div></body></html>"""


POLICY_A = "<h4>지원대상</h4><p>은평구 거주 만 19~39세 미취업 청년</p><h4>신청방법</h4><p>은평구청 홈페이지 온라인 신청</p>"
POLICY_B = "<h4>지원대상</h4><p>은평구 거주 청년</p><h4>신청기간</h4><p>상시</p><h4>지원내용</h4><p>면접 정장 대여</p>"
POLICY_C = "<h4>사업대상</h4><p>은평구 거주 무주택 청년 1인 가구</p><h4>지원내용</h4><p>월 최대 20만원 월세 지원</p>"
ELDER = "<h4>지원대상</h4><p>65세 이상 어르신</p><h4>신청방법</h4><p>동 주민센터 방문</p>"

SITE = {
    "906": page(["복지", "청년"], ["1001", "1002", "2001"], "<p>은평구 청년 지원 사업을 안내합니다.</p>"),
    "1001": page(["복지", "청년", "청년 일자리 지원", "청년 면접정장 대여"], ["1003", "906"], POLICY_B),
    "1002": page(["복지", "청년", "청년 주거 지원"], ["1004"], "<p>청년 주거 지원 사업 목록입니다.</p>"),
    "1003": page(["복지", "청년", "청년 일자리 지원", "자격증 응시료 지원사업(마감)"], [], POLICY_A),
    "1004": page(["복지", "청년", "청년 주거 지원", "청년 월세 지원"], [], POLICY_C),
    "2001": page(["복지", "어르신", "경로당 운영"], ["3001"], ELDER),
    "3001": page(["복지", "어르신", "노인 일자리"], [], ELDER),
}
REQUESTED = []


def fake_soup(url):
    key = ep.key_of(url)
    REQUESTED.append(key)
    if key not in SITE:
        raise RuntimeError("없는 페이지")
    return BeautifulSoup(SITE[key], "html.parser")


def fake_fields(raw_text, client):
    fake_fields.calls += 1
    title = "청년 월세 지원" if "월세" in raw_text else ("청년 면접정장 대여" if "정장" in raw_text else "자격증 응시료 지원사업")
    return {"title": title, "category": "주거" if "월세" in raw_text else "일자리", "keywords": ["청년", title.split()[-1]],
            "age_min": None, "age_max": None, "region": ["은평구"], "marital": None,
            "employment": None, "education": None, "major": None, "special_target": None,
            "employment_note": None, "income": {"text": None, "type": None, "value": None},
            "apply_type": "상시", "apply_start": None, "apply_end": None, "apply_period_text": None,
            "details": {"상세내용": raw_text[:30], "신청방법": "", "제출서류": "", "유의사항": "", "문의처": ""}}


fake_fields.calls = 0


class DiscoveryTest(unittest.TestCase):
    def setUp(self):
        REQUESTED.clear()

    def test_finds_only_youth_policy_pages(self):
        pages = ep.discover_pages(seed_keys=["906"], fetch=fake_soup, delay=0)
        ids = sorted(ep.page_id(p["url"]) for p in pages)
        self.assertEqual(ids, ["EP-1001", "EP-1003", "EP-1004"])     # 소개 페이지 906·1002, 어르신 2001 제외
        self.assertNotIn("3001", REQUESTED)                            # 청년 메뉴 밖 링크는 따라가지 않음
        self.assertNotIn("1", REQUESTED)                               # 상단 전체 메뉴(gnb) 링크는 쓰지 않음
        by_id = {ep.page_id(p["url"]): p for p in pages}
        self.assertEqual(by_id["EP-1004"]["menu_path"], ["복지", "청년", "청년 주거 지원", "청년 월세 지원"])
        self.assertIn("월 최대 20만원", by_id["EP-1004"]["_prefetched"]["raw_text"])
        self.assertNotIn("담당자 정보", by_id["EP-1004"]["_prefetched"]["raw_text"])

    def test_page_limit(self):
        pages = ep.discover_pages(seed_keys=["906"], fetch=fake_soup, delay=0, max_pages=2)
        self.assertEqual(len(REQUESTED), 2)
        self.assertEqual([ep.page_id(p["url"]) for p in pages], ["EP-1001"])

    def test_to_common_uses_llm_keywords_and_closed_path(self):
        pages = {ep.page_id(p["url"]): p for p in ep.discover_pages(seed_keys=["906"], fetch=fake_soup, delay=0)}
        closed = pages["EP-1003"]
        common = ep.to_common(closed, ep.fetch_page(closed), fake_fields(closed["_prefetched"]["raw_text"], None))
        self.assertEqual(common["apply_type"], "마감")                 # 경로의 '(마감)'으로 코드가 확정
        self.assertTrue(common["keywords"])                            # 등록 키워드가 없으면 LLM 키워드
        self.assertEqual(common["source_url"], "https://www.ep.go.kr/www/contents.do?key=1003")


class RefreshWithDiscoveryTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old = (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
                    ep.EUNPYEONG_PAGES, ep.EUNPYEONG_SEED_KEYS, ep.get_soup, ep.extract_fields, ep.REQUEST_DELAY,
                    ep.discover_pages)
        policy_store.STORE_PATH = os.path.join(self.tmp.name, "store.json")
        youth_source.CACHE_PATH = os.path.join(self.tmp.name, "cache.json")
        youth_source.fetch_all = lambda *a, **k: ([], True, "")
        ep.EUNPYEONG_PAGES, ep.EUNPYEONG_SEED_KEYS = [], ["906"]
        ep.get_soup, ep.extract_fields, ep.REQUEST_DELAY = fake_soup, fake_fields, 0
        fake_fields.calls = 0

    def tearDown(self):
        (policy_store.STORE_PATH, youth_source.CACHE_PATH, youth_source.fetch_all,
         ep.EUNPYEONG_PAGES, ep.EUNPYEONG_SEED_KEYS, ep.get_soup, ep.extract_fields, ep.REQUEST_DELAY,
         ep.discover_pages) = self.old
        self.tmp.cleanup()

    def local_ids(self):
        return sorted(p["policy_id"] for p in policy_store.load_policies() if p["source"] == "은평구청")

    def test_refresh_collects_discovered_pages_and_reuses_unchanged(self):
        refresh.refresh(client=object(), fetch_youth=True)
        self.assertEqual(self.local_ids(), ["EP-1001", "EP-1003", "EP-1004"])
        self.assertEqual(fake_fields.calls, 3)
        refresh.refresh(client=object(), fetch_youth=True)                              # 다음 날: 본문 그대로
        self.assertEqual(fake_fields.calls, 3)                         # LLM 다시 부르지 않음
        titles = sorted(p["title"] for p in policy_store.load_policies() if p["source"] == "은평구청")
        self.assertEqual(titles, ["자격증 응시료 지원사업", "청년 면접정장 대여", "청년 월세 지원"])   # 메뉴 이름
        self.assertEqual(self.local_ids(), ["EP-1001", "EP-1003", "EP-1004"])

    def test_discovery_failure_keeps_yesterday(self):
        refresh.refresh(client=object(), fetch_youth=True)

        def broken(**kwargs):
            raise RuntimeError("구청 사이트 접속 불가")
        ep.discover_pages = broken
        refresh.refresh(client=object(), fetch_youth=True)
        self.assertEqual(self.local_ids(), ["EP-1001", "EP-1003", "EP-1004"])


FIXTURE_DIR = os.path.join(os.path.dirname(__file__), "fixtures", "eunpyeong")


def real_soup(url):
    """실제 은평구청 페이지(2026-11-23 저장본, script·style 제거)로 응답. 저장본이 없는 key 는 실패."""
    key = ep.key_of(url)
    REQUESTED.append(key)
    path = os.path.join(FIXTURE_DIR, f"key{key}.html")
    if not os.path.exists(path):
        raise RuntimeError("저장본 없음")
    with open(path, encoding="utf-8") as file:
        return BeautifulSoup(file.read(), "html.parser")


class RealHtmlTest(unittest.TestCase):
    """실제 은평구청 HTML 구조: 상단 경로 div.breadcrumbs, 왼쪽 메뉴 #side, 본문 #contents."""

    def setUp(self):
        REQUESTED.clear()

    def test_menu_keys_follow_youth_branch_only(self):
        soup = real_soup(ep.BASE_URL.format(key="906"))
        keys = ep.menu_keys(soup, ep.BASE_URL.format(key="906"))
        for key in ("3827", "3829", "4645", "3584", "7005", "5128"):       # 청년 3단계 메뉴까지 포함
            self.assertIn(key, keys)
        self.assertNotIn("892", keys)                                       # 복지 > 어르신은 제외
        self.assertLess(len(keys), 30)

    def test_path_and_policy_detection(self):
        committee = real_soup(ep.BASE_URL.format(key="906"))
        self.assertEqual(ep.read_menu_path(committee), ["복지", "청년", "청년 참여·공간지원", "청년정책위원회"])
        self.assertFalse(ep.looks_like_policy(ep.extract_body(committee)))   # 위원회 소개는 정책 아님
        intern = ep.extract_body(real_soup(ep.BASE_URL.format(key="3827")))
        self.assertTrue(ep.looks_like_policy(intern))
        self.assertIn("일급 72,730원", intern)
        self.assertNotIn("민원안내", intern)                                 # 상단 메뉴 글자가 섞이지 않음
        exam = ep.extract_body(real_soup(ep.BASE_URL.format(key="4645")))
        self.assertIn("최대 10만원", exam)
        self.assertIn("최종수정일", exam)

    def test_title_comes_from_menu_not_tab_name(self):
        self.assertEqual(ep.policy_title(["복지", "청년", "청년 주거 지원", "은평형 청년월세 지원사업(2026년 신청)", "지원 안내 사항"]),
                         "은평형 청년월세 지원사업(2026년 신청)")
        self.assertEqual(ep.policy_title(["복지", "청년", "청년 일자리 지원", "미취업청년 자격증 응시료 지원사업(마감)",
                                          "미취업청년 자격증 응시료 지원사업"]), "미취업청년 자격증 응시료 지원사업")
        self.assertEqual(ep.policy_title(["복지", "청년", "청년 일자리 지원", "행정인턴 운영사업"]), "행정인턴 운영사업")
        self.assertIsNone(ep.policy_title(["복지", "청년", "청년 참여·공간지원"]))
        page = {"url": ep.BASE_URL.format(key="3827"), "menu_path": [], "keywords": []}
        fetched = {"raw_text": "본문", "menu_path": ["복지", "청년", "청년 일자리 지원", "행정인턴 운영사업"], "menu_path_from": "실시간"}
        self.assertEqual(ep.to_common(page, fetched, {"title": "인턴"})["title"], "행정인턴 운영사업")

    def test_category_comes_from_menu(self):
        self.assertEqual(ep.menu_category(["복지", "청년", "청년 창업 지원", "창업인의 집"]), ["일자리"])
        self.assertEqual(ep.menu_category(["복지", "청년", "청년 주거 지원", "은평 전입청년 이사 지원사업"]), ["주거"])
        page = {"url": ep.BASE_URL.format(key="915"), "menu_path": [], "keywords": []}
        fetched = {"raw_text": "본문", "menu_path": ["복지", "청년", "청년 창업 지원", "창업인의 집"], "menu_path_from": "실시간"}
        self.assertEqual(ep.to_common(page, fetched, {"category": "주거"})["category"], ["일자리"])   # LLM 분야 무시

    def test_excluded_keys_are_not_visited(self):
        self.assertTrue({"914", "3737"} <= ep.EUNPYEONG_EXCLUDE_KEYS)
        pages = ep.discover_pages(seed_keys=["906"], fetch=real_soup, delay=0)
        self.assertNotIn("914", REQUESTED)
        self.assertNotIn("3737", REQUESTED)

    def test_discovery_on_saved_pages(self):
        pages = ep.discover_pages(seed_keys=["906"], fetch=real_soup, delay=0)
        self.assertEqual(sorted(ep.page_id(p["url"]) for p in pages), ["EP-3827", "EP-4645"])
        self.assertIn("4645", REQUESTED)
        self.assertIn("7005", REQUESTED)                                    # 청년 주거 메뉴까지 따라감


if __name__ == "__main__":
    unittest.main()
