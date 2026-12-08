"""이 파일의 TODO 네 곳만 작성하세요. lab_runner.py를 읽거나 수정할 필요는 없습니다."""
# 단위: 모든 시각과 시간은 ms. 점수가 같으면 "A"를 반환합니다.

SCALE = {"A": 1, "B": 2}  # 새 요청의 서버별 처리시간 배율


def build_state(t, jobs):
    """새 요청이 도착한 시각 t에서 한 서버의 상태를 반환합니다.

    jobs는 기존 작업의 (시작 시각, 종료 시각) 리스트입니다.
    새 요청은 포함되지 않습니다. 빈 서버는 []를 받습니다.
    종료 <= t: 완료 / 시작 <= t < 종료: 실행 중 / t < 시작: 대기 중.

    예: t=100, jobs=[(0, 80), (80, 160), (160, 210)]
    반환: {"running": 1, "queued": 1,
           "running_left_ms": 60, "queued_work_ms": 50}
    """
    running = queued = running_left_ms = queued_work_ms = 0
    for start, end in jobs:
        if end <= t:            # 완료
            continue
        if start <= t:          # 실행 중 (시작 <= t < 종료)
            running += 1
            running_left_ms += end - t
        else:                   # 대기 중 (t < 시작)
            queued += 1
            queued_work_ms += end - start
    return {"running": running, "queued": queued,
            "running_left_ms": running_left_ms,
            "queued_work_ms": queued_work_ms}


# 세 정책에 공통으로 주어지는 입력
# t: 새 요청의 도착 시각(ms), work: 새 요청의 기준 처리시간(ms).
# state: 새 요청 배정 직전의 A/B 상태. build_state의 결과를 서버별로 묶은 값.
# 새 요청은 state에 아직 포함되지 않습니다.
#
# 예시: t=100, work=100, state={
#     "A": {"running": 1, "queued": 0,
#           "running_left_ms": 60, "queued_work_ms": 0},
#     "B": {"running": 0, "queued": 0,
#           "running_left_ms": 0, "queued_work_ms": 0},
# }
# state["A"]["running"]은 1입니다. state["B"]["queued_work_ms"]는 0입니다.
# 이 예시에서 LO와 LWL은 "B", ECT는 "A"를 반환합니다.


def choose_lo(t, work, state):
    """A/B의 미완료 요청 수를 비교합니다. t와 work는 사용하지 않습니다.

    서버별로 읽을 값: running(실행 중 건수), queued(대기 중 건수).
    """
    a = state["A"]["running"] + state["A"]["queued"]
    b = state["B"]["running"] + state["B"]["queued"]
    return "A" if a <= b else "B"


def choose_lwl(t, work, state):
    """A/B의 기존 작업 잔여 시간을 비교합니다. t와 work는 사용하지 않습니다.

    서버별로 읽을 값: running_left_ms(실행 중 잔여), queued_work_ms(대기 중 처리시간 합).
    """
    a = state["A"]["running_left_ms"] + state["A"]["queued_work_ms"]
    b = state["B"]["running_left_ms"] + state["B"]["queued_work_ms"]
    return "A" if a <= b else "B"


def choose_ect(t, work, state):
    """A/B에서 새 요청이 끝나는 예상 시각을 비교합니다.

    서버별로 읽을 값: running_left_ms, queued_work_ms.
    새 요청의 서버별 처리시간은 work에 해당 서버의 SCALE 값을 곱해 계산합니다.
    기존 작업 잔여 시간에는 서버 배율이 이미 반영되어 있으니 다시 곱하지 않습니다.
    t는 두 서버에 공통이므로 서버 선택만 할 때는 생략할 수 있습니다.
    """
    # t는 두 서버에 같으므로 비교에서 생략한다.
    a = state["A"]["running_left_ms"] + state["A"]["queued_work_ms"] + work * SCALE["A"]
    b = state["B"]["running_left_ms"] + state["B"]["queued_work_ms"] + work * SCALE["B"]
    return "A" if a <= b else "B"
