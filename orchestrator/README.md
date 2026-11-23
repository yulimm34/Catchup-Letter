# 오케스트레이터 (D 담당 · 김서영)

에이전트들을 정해진 순서로 실행하고, 각 단계의 응답 status 를 보고 다음 행동
(진행 · 재시도 · 되묻기 · 중단)을 정한다. 실패하면 어느 단계에서 무엇이 잘못됐는지
화면에 전달한다. LangGraph 로 구성했다.

## 처음 받았을 때 (환경 설정)

순서대로 하면 된다. 2026-11-13 기준으로 이 순서로 전부 확인했다.

### 1. 파이썬 3.12

3.14 에서는 `cryptography` 가 빌드되지 않아 `pip install` 이 실패한다. 3.12 를 쓴다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python --version                 # 3.12.x 확인
pip install --upgrade pip
pip install -r requirements.txt
python -m playwright install chromium   # 소식지 이미지 생성용 (몇 분 걸림)
```

가상환경은 저장소 폴더 안에 만든다. 터미널을 새로 열 때마다 `source .venv/bin/activate`.

### 2. `.env` 채우기

저장소 루트에 둔다. `=` 앞뒤에 공백을 넣지 말고, 값에 따옴표도 붙이지 않는다.

| 항목 | 설명 |
| --- | --- |
| `OPENAI_API_KEY` | 수집·요약·매칭 에이전트가 쓴다 |
| `YOUTH_POLICY_API_KEY` | 온통청년 공공데이터 키 (이름은 `src/youth_api.py` 확인) |
| `STORE_BACKEND` | `supabase` 면 Supabase, 없거나 `file` 이면 `data/` 아래 파일 |
| `SUPABASE_URL`, `SUPABASE_KEY` | `STORE_BACKEND=supabase` 일 때 필요 |
| `MAIL_ADDRESS`, `MAIL_APP_PASSWORD` | 실제 발송할 때만 필요 |

확인:

```bash
python -c "
from dotenv import load_dotenv; load_dotenv()
from src.agents_gayeong import policy_store
print(policy_store.backend(), policy_store.location())"
```

### 3. 온통청년 캐시 만들기

수집은 API 를 직접 부르지 않고 캐시 파일을 읽는다. 캐시는 git 에 올라가지 않으므로
처음 받았으면 한 번 만들어야 한다. (`data/youth_cache_gayeong.json`)

```bash
python -X utf8 -m src.agents_gayeong.youth_source
```

500 오류가 나면 `.env` 의 온통청년 키를 발급본과 한 글자씩 대조한다.
그래도 안 되면 가영님께 캐시 파일을 받아 `data/` 에 넣으면 된다.

### 4. 수집 한 번 돌리기

```bash
python -m orchestrator.schedule --once --use-cache --limit 5
```

`STORE_BACKEND=supabase` 면 팀 Supabase 에 저장된다. **`refresh()` 는 전체 교체 방식**이라
기존 데이터를 덮어쓰므로, 공용 DB 에 돌리기 전에 팀에 알린다.

### 5. 확인

```bash
python -m orchestrator.run_demo              # 검색 + 소식지 흐름
python -m orchestrator.run_demo --no-render  # playwright 없이
```

## 화면(Streamlit)에서 쓰는 방법

```python
from orchestrator.graphs.search_graph import run_search
from orchestrator.detail import get_detail_summary
from orchestrator.graphs.mail_graph import start_newsletter, approve_newsletter

# 1) 검색 — 목록 화면
result = run_search(conditions, keyword="자격증", mode="fast")
result["status"]                  # success / insufficient_results / need_user_input / failed
result["data"]["results"]         # 정책별 judgement·reasons
result["data"]["searched_sources"]  # 어디까지 찾아봤는지
result["message"]                 # 사용자에게 보여줄 한 줄

# 되묻기(need_user_input)면 질문을 보여주고, 답을 넣어 다시 부른다
question = result["data"]["question_to_user"]
conditions["extra_info"] = {"무주택": True}
result = run_search(conditions, keyword="자격증", mode="precise")

# 2) 정책 상세의 'AI 요약' 버튼
detail = get_detail_summary(policy_id)

# 3) 소식지 — 승인 전까지만 만들고 멈춘다
started = start_newsletter(user, scraps, policies, thread_id=user["user_id"])
if started["status"] == "waiting":
    ask = started["ask"]          # 승인 화면에 보여줄 제목·수신자·정책 목록
    final = approve_newsletter(True, approver="김서영",
                               thread_id=user["user_id"], graph=started["graph"])
```

진행 상태를 실시간으로 보여주려면 `on_progress=` 에 함수를 넘기면 된다.
끝난 뒤에는 `result["data"]["steps"]` 에 전체 기록이 남는다.

```python
run_search(conditions, on_progress=lambda e: st.write(e["message"]))
```

## 실행 로그 · 모니터링

모든 실행(검색·수집·상세 요약·소식지)은 `run_id` 하나로 묶여 아래 세 곳에 남는다.

| 위치 | 내용 | 용도 |
| --- | --- | --- |
| 콘솔 | `시각 \| 레벨 \| 그래프#run_id \| +경과ms \| 에이전트 \| 단계 \| 메시지` | 개발 중 바로 확인, 스크린샷 |
| `logs/orchestrator_YYYYMMDD.log` | 위와 같은 줄 + 오류 traceback 요약 | 디버깅 |
| `logs/runs.jsonl` | 실행 단위 전체 기록 | DB 미전송분 보관 |
| Supabase `orchestrator_runs` / `orchestrator_logs` | 실행 요약 / 줄 단위 로그 | 모니터링 화면 |

처음 한 번: Supabase SQL Editor 에서 `docs/orchestrator_log_tables.sql` 실행.

**끊겨도 로그가 사라지지 않는다.** 와이파이가 끊기면 DB 에도 못 쓰므로, 로그는 항상 파일에 먼저 쓰고
실행이 끝날 때 DB 에 올린다. 실패하면 미전송으로 남겨 두었다가 다음 성공한 실행, 스케줄러, 또는
모니터링 화면의 '미전송 로그 DB에 올리기' 버튼에서 올린다.

**개인정보.** 로그의 실행 조건(meta)에는 지역·키워드·모드·비로그인 여부만 남긴다.
생년월일·소득·user_id 는 남기지 않는다 (기획서 8번).

```bash
streamlit run app.py                                   # 사이드바/주소창에서 /모니터링
python -X utf8 scripts/network_drop_test.py            # 실제로 와이파이를 끄고 켜며 테스트
python -X utf8 scripts/network_drop_test.py --simulate # 코드로 끊김 재현
python -X utf8 -m unittest tests.test_orchestrator_logging -v
```

| 환경 변수 | 기본 | 설명 |
| --- | --- | --- |
| `ORCH_LOG_DIR` | `logs` | 로컬 로그 폴더 |
| `ORCH_LOG_DB` | `1` | `0` 이면 DB 에 올리지 않음 |
| `ORCH_LOG_ECHO` | `1` | `0` 이면 콘솔에 찍지 않음 |
| `ORCH_NET_BACKOFF` | `2` | 네트워크 오류 재시도 전 대기(초) |
| `MONITOR_PASSWORD` | 없음 | 있으면 모니터링 화면에서 비밀번호를 묻는다 |

### 네트워크 끊김 처리

`common.classify_error` 가 예외를 `network / auth / config / unknown` 으로 나눈다. httpx(Supabase),
requests(온통청년), openai 의 연결 예외와, 에이전트가 스스로 잡아 문장으로 돌려준 연결 오류를 모두 잡는다.

| 그래프 | 네트워크 오류일 때 |
| --- | --- |
| 검색 | `NET_RETRY`(1)번, `ORCH_NET_BACKOFF` 초 쉬고 수집 재시도 → 그래도 실패면 "네트워크 연결이 끊겨…" 안내 |
| 수집(00:00) | 기존 재시도에 대기 시간 추가, 실패하면 전날 저장분으로 동작 |

## 수집 트리거 (매일 00:00)

```bash
python -m orchestrator.schedule              # 매일 00:00 실행
python -m orchestrator.schedule --once       # 지금 한 번 (시연용)
python -m orchestrator.schedule --once --use-cache --limit 5
```

## 파일

| 파일 | 역할 |
| --- | --- |
| `common.py` | 진행 기록(Progress)=실행 로그, 응답 틀, status 상수, 오류 분류 |
| `run_log.py` | 로그 저장(콘솔·파일·DB), 미전송분 동기화, 모니터링 화면용 읽기 |
| `graphs/collect_graph.py` | refresh → 한 줄 요약 (매일 00:00) |
| `graphs/search_graph.py` | collect → match → 결과 (사용자 검색마다) |
| `graphs/mail_graph.py` | 초안 → **승인 대기(interrupt)** → 발송 |
| `detail.py` | 정책 상세 AI 요약 (분기 없는 단일 호출이라 그래프 아님) |
| `schedule.py` | 매일 00:00 트리거 |
| `run_demo.py` | 전체 흐름 확인용 |

## 분기 규칙

| status | 오케스트레이터의 다음 행동 |
| --- | --- |
| `success` | 다음 단계 실행 |
| `insufficient_results` | 수집 재탐색 1회(`MAX_RETRY`), 그래도 없으면 확인한 출처와 함께 '결과 없음' |
| `need_user_input` | 질문을 화면에 돌려주고 종료. 답을 `extra_info` 에 넣어 재호출 |
| `failed` | 어느 단계에서 실패했는지 메시지에 담아 종료 (수집 실패 시 전날 저장분 사용 안내) |

## 자주 막히는 곳

| 증상 | 원인·해결 |
| --- | --- |
| `No module named 'orchestrator.graphs'` | `orchestrator/__init__.py`, `orchestrator/graphs/__init__.py` (빈 파일) 가 있는지 확인 |
| `No module named 'dotenv'` / `langgraph` | 가상환경이 꺼져 있거나 `pip install -r requirements.txt` 전 |
| `backend()` 가 계속 `file` | `.env` 에 `STORE_BACKEND=supabase` 추가. 마지막 줄 줄바꿈 확인 |
| `온통청년 캐시가 없습니다` | 위 3번 캐시 만들기 |
| 소식지 초안이 `failed` | playwright 브라우저 미설치. `python -m playwright install chromium` 또는 `render=False` |
| 진행 문구가 두 번 찍힘 | `refresh()` 자체 print + 오케스트레이터 기록. 화면에는 `on_progress` 만 쓰면 된다 |

## 정해야 할 것

- `MAX_RETRY` 재탐색 횟수 1회 / 2회 (현재 1)
- 소식지 승인 화면을 어디에 둘지 (지금은 `start_newsletter` → `approve_newsletter` 두 번 호출)
- `test_results/` 와 `out/` 을 git 에 올릴지 (보고서 증빙으로 쓸지)
- 로그 보관 기간 (SQL 파일 맨 아래 30일 삭제 문장)
- 모니터링 화면 비밀번호를 배포 환경 secrets 에 넣을지
