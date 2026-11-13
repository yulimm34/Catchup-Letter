# 오케스트레이터 (D 담당 · 김서영)

에이전트들을 정해진 순서로 실행하고, 각 단계의 응답 status 를 보고 다음 행동
(진행 · 재시도 · 되묻기 · 중단)을 정한다. 실패하면 어느 단계에서 무엇이 잘못됐는지
화면에 전달한다. LangGraph 로 구성했다.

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

## 수집 트리거 (매일 00:00)

```bash
python -m orchestrator.schedule              # 매일 00:00 실행
python -m orchestrator.schedule --once       # 지금 한 번 (시연용)
python -m orchestrator.schedule --once --use-cache --limit 5
```

## 파일

| 파일 | 역할 |
| --- | --- |
| `common.py` | 진행 기록(Progress), 응답 틀, status 상수, 예외 |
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

## 정해야 할 것

- `MAX_RETRY` 재탐색 횟수 1회 / 2회 (현재 1)
- 소식지 승인 화면을 어디에 둘지 (지금은 `start_newsletter` → `approve_newsletter` 두 번 호출)
