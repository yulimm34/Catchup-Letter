-- 오케스트레이터 실행 로그 테이블 (Supabase SQL Editor 에서 한 번 실행)
-- 실행 1번 = orchestrator_runs 1행, 그 실행의 기록 줄 = orchestrator_logs 여러 행

create table if not exists orchestrator_runs (
    run_id       text primary key,              -- 실행 고유값 (로그 추적 기준)
    graph        text not null,                 -- search / collect / detail / mail.start / mail.approve
    status       text not null,                 -- success / insufficient_results / need_user_input / failed / waiting
    message      text,                          -- 화면에 보낸 최종 문구
    error_kind   text,                          -- 실패 시 network / auth / config / unknown
    started_at   timestamptz not null,
    ended_at     timestamptz,
    duration_ms  integer,
    step_count   integer,
    error_count  integer default 0,
    warn_count   integer default 0,
    meta         jsonb,                         -- 실행 조건 (개인정보 제외: 지역·키워드·모드만)
    created_at   timestamptz default now()
);

create table if not exists orchestrator_logs (
    id           bigint generated always as identity primary key,
    run_id       text not null references orchestrator_runs(run_id) on delete cascade,
    seq          integer not null,              -- 실행 안에서의 순서
    ts           timestamptz not null,          -- 기록 시각 (ms)
    elapsed_ms   integer,                       -- 실행 시작 후 경과 시간
    level        text not null,                 -- INFO / WARN / ERROR
    agent        text,                          -- orchestrator / collector / matching / summary / mail
    stage        text,                          -- run_start, node_start, node_end, error, net_retry, ...
    node         text,                          -- 그래프 노드 이름
    duration_ms  integer,                       -- node_end 일 때 노드 소요 시간
    error_kind   text,
    message      text,
    trace        text,                          -- 디버깅용 traceback 요약
    extra        jsonb,
    unique (run_id, seq)
);

create index if not exists orchestrator_runs_started_idx on orchestrator_runs (started_at desc);
create index if not exists orchestrator_runs_status_idx  on orchestrator_runs (status);
create index if not exists orchestrator_logs_run_idx     on orchestrator_logs (run_id, seq);
create index if not exists orchestrator_logs_level_idx   on orchestrator_logs (level, ts desc);

-- 로그에는 검색 조건·오류 내용이 들어가므로 공개(anon) 키로는 읽고 쓰지 못하게 막는다.
-- 서버 비밀 키(service_role)는 RLS 를 통과하므로 오케스트레이터·모니터링 화면은 그대로 동작한다.
alter table orchestrator_runs enable row level security;
alter table orchestrator_logs enable row level security;

-- 오래된 로그 정리 (필요할 때 수동 실행): 30일 지난 실행 삭제, 로그는 cascade 로 함께 삭제
-- delete from orchestrator_runs where started_at < now() - interval '30 days';
