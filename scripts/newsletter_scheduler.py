"""CATCH UP — 자동 소식지 예약 발송 (3단계).

실행 (프로젝트 최상위 폴더):
    python -m scripts.newsletter_scheduler
    python -m scripts.newsletter_scheduler --at 2026-12-01T08:00

기본 실행 및 --at은 읽기 전용. 실제 발송은 예약 실행 환경에서 --send-live 옵션으로만 가능.
발송용 서비스 키는 서버/예약 실행 환경에서만 보관하세요.
"""

from __future__ import annotations

import argparse
import os
import logging
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

KST = ZoneInfo("Asia/Seoul")
TABLE_NAME = "newsletter_preferences"
PAGE_SIZE = 500
VALID_TIMES = {"08:00", "17:00"}
VALID_FREQUENCIES = {"monthly", "biweekly"}


def due_for_delivery(settings: dict, when: datetime) -> bool:
    """회원의 설정이 한국 시간의 해당 발송 슬롯에 해당하는지 판정."""
    if when.tzinfo is None:
        raise ValueError("판정 시각에는 시간대 정보가 필요합니다.")
    local = when.astimezone(KST)

    if settings.get("email_enabled") is not True:
        return False
    frequency = settings.get("frequency")
    delivery_time = settings.get("delivery_time")
    if frequency not in VALID_FREQUENCIES or delivery_time not in VALID_TIMES:
        return False
    if local.strftime("%H:%M") != delivery_time:
        return False
    if frequency == "monthly":
        return local.day == 1
    # 마이페이지의 '월 2회 (매월 1일, 15일)' 정의와 일치
    return local.day in (1, 15)


def connect_admin():
    """예약 실행 프로세스 전용 Supabase 관리자 클라이언트 구성."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    url = os.environ.get("SUPABASE_URL", "").strip()
    key = (os.environ.get("SUPABASE_SECRET_KEY") or os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or "").strip()
    if not url or not key:
        raise RuntimeError(
            "SUPABASE_URL과 SUPABASE_SECRET_KEY (또는 SUPABASE_SERVICE_ROLE_KEY)가 필요합니다. "
            "Service Role 키는 공개 코드 및 Streamlit 클라이언트에 넣지 마세요."
        )
    from supabase import create_client
    return create_client(url, key)


def load_opted_in_settings(client) -> list[dict]:
    """전체 회원의 수신 동의 설정을 페이지 단위로 조회 (읽기 전용)."""
    rows: list[dict] = []
    offset = 0
    while True:
        result = (
            client.table(TABLE_NAME)
            .select("user_id,frequency,newsletter_type,delivery_time,email_enabled")
            .eq("email_enabled", True)
            .order("user_id")
            .range(offset, offset + PAGE_SIZE - 1)
            .execute()
        )
        page = result.data
        if not isinstance(page, list):
            raise RuntimeError("Supabase의 소식지 설정 조회 결과가 올바르지 않습니다.")
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    return rows


def parse_when(value: str | None) -> datetime:
    """테스트용 --at은 KST 기준 YYYY-MM-DDTHH:MM 형식."""
    if value is None:
        return datetime.now(KST).replace(second=0, microsecond=0)
    try:
        parsed = datetime.strptime(value, "%Y-%m-%dT%H:%M")
    except ValueError as exc:
        raise ValueError("--at은 2026-12-01T08:00 형식으로 입력하세요.") from exc
    return parsed.replace(tzinfo=KST)


def run(when: datetime, client=None) -> dict:
    """발송 대상자만 확인. 발송/DB쓰기 없음."""
    client = client or connect_admin()
    settings = load_opted_in_settings(client)
    eligible = [row for row in settings if row.get("user_id") and due_for_delivery(row, when)]
    return {
        "kst_slot": when.astimezone(KST).strftime("%Y-%m-%d %H:%M KST"),
        "opted_in_settings": len(settings),
        "eligible_users": len(eligible),
        "eligible_user_ids": [str(row["user_id"]) for row in eligible],
    }


# ── 3단계: 서버 측 발송 (기존 읽기 전용 run()은 그대로 유지) ──
LOG = logging.getLogger("catchup.newsletter")
LOG_TABLE = "newsletter_delivery_log"
PAGE_SIZE_POLICIES = 500


def _pages(client, table: str, select: str = "*", **filters) -> list[dict]:
    """관리자용 페이징 조회. 조회 실패 시 예외 전달 (빈 데이터로 오인하지 않음)."""
    rows = []
    offset = 0
    while True:
        query = client.table(table).select(select)
        for field, value in filters.items():
            query = query.eq(field, value)
        response = query.order("user_id" if table != "policies" else "policy_id").range(
            offset, offset + PAGE_SIZE - 1
        ).execute()
        page = response.data
        if not isinstance(page, list):
            raise RuntimeError(f"{table} 조회 오류")
        rows.extend(page)
        if len(page) < PAGE_SIZE:
            break
        offset += PAGE_SIZE
    return rows


def _list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v) for v in value if v not in (None, "")]
    return [str(value)] if value else []


def _make_user(user_id, email, name, pref):
    """사용자 조건 → 기존 Matching Agent 입력 형식. 알 수 없는 조건은 미입력 유지."""
    aliases = {"서울": "서울특별시", "경기": "경기도", "인천": "인천광역시",
               "부산": "부산광역시", "대구": "대구광역시", "대전": "대전광역시",
               "광주": "광주광역시", "울산": "울산광역시", "세종": "세종특별자치시",
               "강원": "강원특별자치도", "충북": "충청북도", "충남": "충청남도",
               "전북": "전북특별자치도", "전남": "전라남도", "경북": "경상북도",
               "경남": "경상남도", "제주": "제주특별자치도"}
    region = pref.get("region")
    region = aliases.get(region, region) if region not in (None, "전체") else None
    cat_aliases = {"교육·자립훈련": "교육·직업·훈련"}
    job_aliases = {"예비창업자": "(예비)창업자", "농업종사자": "영농종사자"}
    edu_aliases = {"고졸": "고교 졸업"}
    accepted_edu = {"고교 재학", "대학 재학", "대학 졸업", "기타", "고졸"}
    birth = pref.get("birthdate")
    return {
        "user_id": user_id, "user_type": "member", "email": email,
        "name": name, "region": region, "birth_date": str(birth)[:10] if birth else None,
        "marital": pref.get("marital"),
        "income_range": {"min": pref.get("income_min"), "max": pref.get("income_max")},
        "education": [edu_aliases.get(x, x) for x in _list(pref.get("education")) if x in accepted_edu],
        "employment": [job_aliases.get(x, x) for x in _list(pref.get("employment")) if x != "제한없음"],
        "special_target": [x for x in _list(pref.get("special")) if x != "제한없음"],
        "categories": [cat_aliases.get(x, x) for x in _list(pref.get("interests")) if x != "전체"],
        "open_only": False, "extra_info": {},
    }


def _auth_user(client, user_id: str):
    """회원가입 시 Supabase Auth에 등록한 이메일을 관리자 API로 조회."""
    response = client.auth.admin.get_user_by_id(user_id)
    user = response.user
    if not user or str(user.id) != str(user_id):
        raise RuntimeError("가입 계정 정보를 확인하지 못했습니다.")
    email = (user.email or "").strip()
    if not email or "@" not in email:
        raise RuntimeError("가입 이메일이 없습니다.")
    meta = user.user_metadata or {}
    return email, meta.get("name") or meta.get("full_name") or "회원"


def _one(client, table, user_id):
    result = client.table(table).select("*").eq("user_id", user_id).limit(1).execute()
    if not isinstance(result.data, list):
        raise RuntimeError(f"{table} 조회 실패")
    return result.data[0] if result.data else {}


def _sent_log_for_user(client, user_id: str):
    """로컬 JSON 대신 Supabase 발송 기록에 기반해 이미 보낸 정책 필터링."""
    rows = _pages(client, LOG_TABLE, "user_id,policy_ids", user_id=user_id, status="sent")
    return {user_id: [
        {"policy_id": str(pid), "issue": "지난 발송"}
        for row in rows for pid in _list(row.get("policy_ids"))
    ]}


def _claim_slot(client, user_id, slot, email):
    """INSERT + UNIQUE(user_id,date,time)으로 동일 시간대 경쟁 실행 중 하나만 선점.

    SMTP 성공 후 응답이 유실될 수 있으므로 처리 중/실패 건은 자동 재발송하지 않음.
    중복 충돌/네트워크 오류는 모두 '발송하지 않음'으로 처리해 안전 우선.
    """
    record = {
        "user_id": user_id,
        "delivery_date": slot.strftime("%Y-%m-%d"),
        "delivery_time": slot.strftime("%H:%M:%S"),
        "recipient_email": email,
        "status": "processing",
        "policy_ids": [],
    }
    try:
        res = (client.table(LOG_TABLE).insert(record).execute())
    except Exception as exc:
        # 충돌인지 다른 DB 오류인지 구분하기 어렵더라도 발송을 중단.
        LOG.warning("발송 슬롯 선점 실패 (중복 실행 또는 DB 오류): %s", type(exc).__name__)
        return None
    rows = res.data or []
    if len(rows) != 1 or not rows[0].get("id"):
        LOG.warning("발송 슬롯 선점 결과를 검증할 수 없어 중단")
        return None
    return rows[0]["id"]


def _finish(client, log_id, status, policy_ids=None, error=None):
    payload = {"status": status, "policy_ids": list(policy_ids or []),
               "updated_at": datetime.now(KST).isoformat()}
    if status == "sent":
        payload["sent_at"] = datetime.now(KST).isoformat()
    if error:
        payload["error_message"] = str(error)[:500]
    client.table(LOG_TABLE).update(payload).eq("id", log_id).execute()


def _load_policies_admin(client):
    """원본 컬럼(title/apply_start/category 리스트)을 그대로 불러와 매칭 Agent에 전달."""
    return [p for p in _pages(client, "policies")
            if p.get("policy_id") and p.get("title")]


def _send_one(client, settings, slot, policies):
    """메일 주소와 수신 동의를 다시 확인하고 소식지 생성/발송."""
    user_id = str(settings["user_id"])
    # 대상 조회 후 수신 거부 변경 가능성: 실제 발송 직전에 다시 확인
    current = _one(client, TABLE_NAME, user_id)
    if not due_for_delivery(current, slot):
        return "not_due"
    email, name = _auth_user(client, user_id)
    log_id = _claim_slot(client, user_id, slot, email)
    if log_id is None:
        return "already_claimed"
    try:
        from src.agents_mail import mail_agent, newsletter
        from src.agents_matching import matching_agent
        if (not os.getenv("OPENAI_API_KEY") or mail_agent.USE_MOCK_LLM
                or matching_agent.USE_MOCK_LLM):
            raise RuntimeError("실제 AI 검증을 위한 OPENAI_API_KEY가 필요합니다.")
        sender = os.getenv("MAIL_ADDRESS", "").strip()
        password = os.getenv("MAIL_APP_PASSWORD", "").strip()
        if not sender or not password:
            raise RuntimeError("MAIL_ADDRESS / MAIL_APP_PASSWORD가 설정되지 않았습니다.")

        pref = _one(client, "user_policy_preferences", user_id)
        user = _make_user(user_id, email, name, pref)
        saved = _pages(client, "saved_policies", "user_id,policy_id", user_id=user_id)
        scraps = [str(row["policy_id"]) for row in saved if row.get("policy_id")]
        sent_log = _sent_log_for_user(client, user_id)
        agent_settings = {"enabled": True, "cycle": current["frequency"],
                          "type": current["newsletter_type"], "time": current["delivery_time"]}
        response = mail_agent.run_mail_agent(
            user, scraps, policies, settings=agent_settings, sent_log=sent_log,
            base_date=slot.date(), mock=False, render=True,
        )
        data = response.get("data") or {}
        if response.get("status") != "success":
            raise RuntimeError("Mail Agent 초안 생성 실패: " + str(data.get("reason") or response.get("message")))
        if data.get("decision") != "send" or not data.get("draft"):
            _finish(client, log_id, "skipped", error=data.get("reason") or "선정할 정책 없음")
            return "skipped"
        # 기존 Agent는 LLM 장애 시 기본 규칙으로 전환함. 자동 발송에서는 허용하지 않음.
        trace = data.get("trace") or {}
        if any("LLM 판단 실패" in str(n) for n in trace.get("notes", [])):
            raise RuntimeError("LLM 판단 실패: 자동 발송 중단")
        if any("LLM 판단 실패" in str(reason)
               for row in trace.get("rechecked", [])
               for reason in row.get("reasons", [])):
            raise RuntimeError("매칭 AI 검증 실패: 자동 발송 중단")
        draft = data["draft"]
        if draft.get("to") != email or not draft.get("image"):
            raise RuntimeError("이메일 수신자 또는 이미지 생성 결과 불일치")
        # SMTP 연결 직전에 수신 동의를 재확인
        if not due_for_delivery(_one(client, TABLE_NAME, user_id), slot):
            _finish(client, log_id, "skipped", error="발송 직전 수신 동의 해제 또는 설정 변경")
            return "skipped"
        message = newsletter.build_message(draft["letter"], draft["image"], sender, email, draft["subject"])
        # SMTP 호출 이후에는 응답이 없어도 재발송을 자동으로 시도하지 않음.
        newsletter.send_message(message, sender, password, email)
        _finish(client, log_id, "sent", policy_ids=draft["policy_ids"])
        return "sent"
    except Exception as exc:
        LOG.exception("회원별 소식지 생성/발송 실패 (ID는 출력하지 않음)")
        try:
            _finish(client, log_id, "failed", error=f"{type(exc).__name__}: {exc}")
        except Exception:
            LOG.exception("발송 실패 로그 저장 실패")
        return "failed"


def send_due_now(client=None):
    """현재 한국 시간의 발송 슬롯만 실행. 테스트 시각 --at과 분리."""
    now = datetime.now(KST)
    # 무심코 터미널에서 실행했을 때의 즉시 발송 방지: 예약 시간 5분 이내만 허용
    if now.day not in (1, 15) or now.strftime("%H:%M") not in VALID_TIMES:
        raise RuntimeError("예약 발송은 매월 1·15일 오전 8시 또는 오후 5시 정각에만 실행할 수 있습니다.")
    slot = now.replace(second=0, microsecond=0)
    client = client or connect_admin()
    eligible = [s for s in load_opted_in_settings(client) if s.get("user_id") and due_for_delivery(s, slot)]
    if not eligible:
        return {"eligible": 0, "sent": 0, "failed": 0, "skipped": 0, "already_claimed": 0, "not_due": 0}
    policies = _load_policies_admin(client)
    totals = {"eligible": len(eligible), "sent": 0, "failed": 0,
              "skipped": 0, "already_claimed": 0, "not_due": 0}
    for settings in eligible:
        try:
            outcome = _send_one(client, settings, slot, policies)
        except Exception:
            LOG.exception("발송 프로세스 오류")
            outcome = "failed"
        totals[outcome] += 1
    return totals


def main() -> None:
    parser = argparse.ArgumentParser(description="CATCH UP 소식지 발송 스케줄러")
    parser.add_argument("--at", help="읽기 전용 테스트 시각 (KST), 예: 2026-12-01T08:00")
    parser.add_argument("--send-live", action="store_true", help="실제 예약 시각에 대상 회원에게 이메일 발송")
    args = parser.parse_args()
    if args.send_live and args.at:
        parser.error("--at은 테스트 전용입니다. --send-live와 함께 사용할 수 없습니다.")
    try:
        if args.send_live:
            result = send_due_now()
            print("[실제 예약 발송] 결과:", result)
            if result["failed"]:
                parser.exit(status=1, message="발송 실패가 발생했습니다. 로그를 확인하세요.\n")
        else:
            when = parse_when(args.at)
            result = run(when)
            print(f"[읽기 전용] 확인 시각: {result['kst_slot']}")
            print(f"수신 동의 설정: {result['opted_in_settings']}건")
            print(f"이번 시각 발송 대상: {result['eligible_users']}명")
            print("실제 이메일 발송과 발송 기록 저장은 아직 수행하지 않았습니다.")
    except Exception as exc:
        parser.exit(status=1, message=f"오류: {exc}\n")


if __name__ == "__main__":
    main()
