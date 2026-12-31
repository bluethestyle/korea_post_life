"""시스템 탭(sys_특약, sys_급부)에 결정 파일의 행을 추가만 하는 경로 (scripts/apply_row_adds.py).
상품, 특약, 급부 이름과 값은 지어낸 것이다. 시트는 sheets_io.MemoryBackend에 훅을 붙여 흉내 낸다. 외부 접속은 없다."""
import copy
import importlib.util
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife import ids, sheets_io
from postlife.extract import rerun as R
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, rows_to_values, values_to_rows
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("apply_row_adds", ROOT / "scripts/apply_row_adds.py")
S = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = S          # 스크립트의 dataclass가 모듈을 sys.modules에서 찾는다
_spec.loader.exec_module(S)

BENEFITS, RIDERS, LOGS = "sys_급부", "sys_특약", "sys_작업로그"
HB = TABS[BENEFITS].header
HR = TABS[RIDERS].header
V1, V2 = "ORG_C1_aaaaaa", "ORG_C2_bbbbbb"          # 같은 요약서를 쓰는 두 종형
RUN = "2026-01-05T09:00:00+09:00"                   # 앞선 추출의 실행일시


def brow(vid, name, pay=500, **more):
    """모든 열을 담은 급부 행. ID는 추출과 같은 규칙이다."""
    rider = ids.rider_id(vid, "가나특약")
    return {**dict.fromkeys(HB), "급부ID": ids.benefit_id(rider, name), "특약ID": rider, "원시급부명": name, "급부역할": "주급부",
            "기준가입금액만원": 1000, "기준지급금액만원": pay, "지급횟수제한": "최초 1회", "면책기간일수": 0,
            "근거문서종류": "요약서", "근거문서쪽수": 7, **more}


def vrow(vid):
    return {"종형ID": vid, "개정판ID": "P1_2601", "모상품ID": "P1", "종형계보키": f"P1|{vid}", "기관코드": "ORG", "공시상품코드": vid,
            "공시상품명": "상품 가나", "종형명": f"종형 {vid}", "비교역할구분": "정밀비교", "심사유형": "일반심사", "간편고지약칭": "없음",
            "갱신유형": "비갱신", "환급유형": "순수보장형", "납입면제적용": True, "적용시작일": "2026-01-01",
            "공시목록URL": "https://example.invalid/list", "요약서해시": "hash-1"}


def trow(vid):
    return {"특약ID": ids.rider_id(vid, "가나특약"), "종형ID": vid, "특약계보키": ids.rider_lineage_key("가나특약"),
            "담보구분": "선택특약", "원시특약명": "가나특약", "갱신여부": False}


def review(bid, run=RUN, step="사람검토이관", result="보류"):
    return {"로그ID": f"LOG_{ids.short_hash(run, step, bid)}", "실행일시": run, "작업단계": step, "대상탭": BENEFITS,
            "대상행ID": bid, "대상열": "기준지급금액만원", "결과": result, "사유": "지어낸 반려 사유"}


OLD = [brow(V1, "가나진단비(소액)"), brow(V2, "가나진단비(소액)")]
NEW1 = brow(V1, "가나진단비(일반)", 2000, 감액개월1=12, 감액지급률1=0.5)
NEW2 = brow(V2, "가나진단비(일반)", 2000.0, 감액개월1=12, 감액지급률1=0.5)
WHY = "상품요약서 7쪽 주석 2, 1년 이상 2,000만원"


def add(row, why=WHY, tab=BENEFITS):
    return {"탭": tab, "행": row, "근거": why}


GOOD = [add(NEW1), add(NEW2)]


def make_grid(benefits=OLD, logs=(), riders=(), variants=()):
    """riders, variants: 두 종형의 기본 행 뒤에 더할 행."""
    grid = {t: [list(TABS[t].header)] + rows_to_values(TABS[t], rows) for t, rows in {
        BENEFITS: benefits, RIDERS: [trow(V1), trow(V2), *riders], "sys_상품종형": [vrow(V1), vrow(V2), *variants],
        LOGS: list(logs)}.items()}
    grid[BENEFITS][1] += ["", "머리글 밖 메모"]
    return grid


class Backend(MemoryBackend):
    """MemoryBackend에 훅을 붙인다. before_read[n]: n번째(1부터) 읽기 직전에 data를 고치는 함수. after_append, after_rider: 급부,
    특약 쓰기 직후에 data를 고치는 함수. fail: 덧붙이기에서 예외를 낼 탭. 탭 전체를 다시 쓰거나 셀을 고치면 테스트가 실패한다."""

    def __init__(self, data, before_read=None, after_append=None, fail=None, after_rider=None):
        super().__init__(data)
        self.before_read, self.fail = before_read or {}, fail
        self.after = {BENEFITS: after_append, RIDERS: after_rider}
        self.reads = 0
        self.appended = []

    def get_ranges(self, ranges):
        self.reads += 1
        if self.reads in self.before_read:
            self.before_read[self.reads](self.data)
        return super().get_ranges(ranges)

    def append(self, tab, values):
        if tab == self.fail:
            raise RuntimeError("Sheets API 503")
        super().append(tab, values)
        self.appended.append((tab, len(values)))
        if self.after.get(tab):
            self.after[tab](self.data)

    def overwrite(self, tab, values):
        raise AssertionError(f"탭 전체를 다시 쓰면 안 된다: {tab}")

    def update_ranges(self, data):
        raise AssertionError("이미 있는 셀을 고치면 안 된다")


def connect(monkeypatch, backend):
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "SHEET-ID-FOR-TESTS" if key == "SPREADSHEET_ID" else "test")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(lambda cls: backend))


def no_sheet(monkeypatch):
    def refuse(cls):
        raise AssertionError("시트에 접속하면 안 됩니다")
    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(refuse))


def write_file(tmp_path, lines, name="adds", bom=False):
    path = tmp_path / f"{name}.jsonl"
    path.write_text(("\ufeff" if bom else "") + "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return path


def run(tmp_path, lines, *extra):
    result = tmp_path / "result.json"
    result.unlink(missing_ok=True)
    code = S.main(["--decisions", str(write_file(tmp_path, lines)), "--result", str(result), *extra])
    return code, json.loads(result.read_text(encoding="utf-8")) if result.exists() else None


def run_on_grid(monkeypatch, tmp_path, lines, *extra, grid=None, **hooks):
    backend = Backend(grid or make_grid(), **hooks)
    before = copy.deepcopy(backend.data)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, lines, *extra)
    return code, body, backend, before


def errors(monkeypatch, tmp_path, lines, **kwargs):
    """시트에 아무것도 쓰지 않고 종료 코드 1로 끝나는지 보고 오류의 이유를 반환한다."""
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines, **kwargs)
    assert code == 1 and backend.appended == [] and backend.data == before, body
    assert body["written"] is False and body["logs_written"] is False and body["rows"] == []
    return [e["이유"] for e in body["plan"]["errors"]]


def only_error(monkeypatch, tmp_path, line, **kwargs):
    """바른 행과 섞어도 아무 행도 쓰지 않는다."""
    got = errors(monkeypatch, tmp_path, [line, add(NEW2)], **kwargs)
    assert len(got) == 1, got
    return got[0]


# ---------- 추가 ----------
def test_rows_are_appended_and_existing_rows_stay(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 0, out
    assert backend.appended == [(BENEFITS, 2)]                             # 검수 대기 기록이 없으면 작업 로그를 쓰지 않는다
    assert backend.data[BENEFITS][:3] == before[BENEFITS]                  # 이미 있던 행과 머리글 밖 메모는 그대로다
    assert backend.data[BENEFITS][3:] == rows_to_values(TABS[BENEFITS], [NEW1, NEW2])     # 머리글 순서, 빈 값은 빈 문자열
    assert type(backend.data[BENEFITS][4][HB.index("기준지급금액만원")]) is int           # 정수인 실수는 정수로 쓴다
    assert {t: v for t, v in backend.data.items() if t != BENEFITS} == {t: v for t, v in before.items() if t != BENEFITS}
    assert body["mode"] == "write" and body["written"] is True and body["stage"] == "끝" and body["exit_code"] == 0
    assert body["plan"]["stats"] == {"추가할 행": 2, "이미 반영됨": 0, "오류": 0}
    assert body["plan"]["adds"][0]["근거"] == WHY and body["verify"] == {"결과": "일치", "다른 점": []}
    assert [(r["키값"], r["시트행"]) for r in body["rows"]] == [(NEW1["급부ID"], 4), (NEW2["급부ID"], 5)]
    assert "추가할 행 2개, 이미 반영됨 0개, 오류 0개" in out and "다시 읽어 확인함" in out

    # 다시 실행하면 모두 이미 반영됨이고 쓰지 않는다
    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and second.appended == [] and body["written"] is False
    assert body["plan"]["stats"] == {"추가할 행": 0, "이미 반영됨": 2, "오류": 0}


def test_already_there_and_new_rows_are_split(monkeypatch, tmp_path):
    there = {**OLD[0], "기준지급금액만원": 500.0, "지급기준구분": ""}          # 1과 1.0, null과 빈 문자열은 같은 값이다
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [add(there), add(NEW1)])
    assert code == 0 and backend.appended == [(BENEFITS, 1)]
    assert body["plan"]["stats"] == {"추가할 행": 1, "이미 반영됨": 1, "오류": 0}


def test_only_the_rider_and_benefit_tabs_are_allowed(monkeypatch, tmp_path):
    assert S.ADDABLE == ("sys_특약", "sys_급부")                             # 쓰는 순서이기도 하다
    for tab in ("sys_상품종형", "sys_가입조건", LOGS, "hum_담보매핑", "없는탭"):
        assert "추가할 수 없는 탭" in only_error(monkeypatch, tmp_path, add(NEW1, tab=tab))


# ---------- 규칙 위반 ----------
def test_existing_row_with_other_values_is_an_error(monkeypatch, tmp_path):
    why = only_error(monkeypatch, tmp_path, add({**OLD[0], "기준지급금액만원": 600, "지급횟수제한": None}))
    assert "값이 다릅니다" in why and "기준지급금액만원 시트 500, 결정 600" in why and "지급횟수제한 시트 '최초 1회', 결정 ''" in why


def test_id_must_follow_the_extraction_rule(monkeypatch, tmp_path):
    why = only_error(monkeypatch, tmp_path, add({**NEW1, "급부ID": NEW1["급부ID"][:-1] + "x"}))
    assert "만든 ID와 다릅니다" in why and NEW1["급부ID"] in why
    assert "만든 ID와 다릅니다" in only_error(monkeypatch, tmp_path, add({**NEW1, "원시급부명": "다른 이름"}))


def test_rider_must_be_on_the_sheet(monkeypatch, tmp_path):
    assert "특약ID가 sys_특약에 없습니다" in only_error(monkeypatch, tmp_path, add(brow("ORG_C9_cccccc", "가나진단비(일반)")))


def test_columns_must_match_the_schema(monkeypatch, tmp_path):
    short = {k: v for k, v in NEW1.items() if k != "감액예외"}
    assert "빠진 열 감액예외" in only_error(monkeypatch, tmp_path, add(short))
    assert "모르는 열 비고" in only_error(monkeypatch, tmp_path, add({**NEW1, "비고": None}))
    assert "빠진 열 급부ID" in only_error(monkeypatch, tmp_path, add({}))


@pytest.mark.parametrize("change, why", [
    ({"급부역할": "기타"}, "허용값이 아님"),
    ({"면책기간일수": None}, "필수 열이 비어 있음: 면책기간일수"),
    ({"기준지급금액만원": "2000"}, "자료형이 다름"),
    ({"기준지급금액만원": None}, "기준지급금액만원이 비어 있음"),
    ({"감액지급률1": None}, "함께 있어야 함"),
    ({"특약ID": None}, "필수 열이 비어 있음: 특약ID"),
    ({"급부ID": ["a"]}, "자료형이 다름: 급부ID"),
    ({"지급횟수제한": "최초 1회 "}, "앞뒤에 공백"),
    ({"기준지급금액만원": float("nan")}, "유한한 숫자가 아님"),
])
def test_format_check_failures(monkeypatch, tmp_path, change, why):
    assert why in only_error(monkeypatch, tmp_path, add({**NEW1, **change}))


def test_same_id_twice_in_the_file(monkeypatch, tmp_path):
    assert "두 번 나옵니다(1행과 2행)" in errors(monkeypatch, tmp_path, [add(NEW1), add(NEW1)])[0]


def test_same_id_twice_on_the_sheet(monkeypatch, tmp_path):
    assert "이미 2번 있습니다" in only_error(monkeypatch, tmp_path, add(OLD[0]), grid=make_grid(OLD + [OLD[0]]))


def test_empty_reason(monkeypatch, tmp_path):
    assert "근거가 비어" in only_error(monkeypatch, tmp_path, add(NEW1, why=" "))


# ---------- 작업 로그와 검수 대기 ----------
def screen_waiting(data):
    """화면(site/model.py의 Data._pending)이 쓰는 규칙으로 시트의 검수 대기 급부ID를 구한다."""
    t = {n: values_to_rows(TABS[n], data[n]) for n in S.READ_TABS}
    judged = [r for r in t[LOGS] if r["대상탭"] == BENEFITS and r["작업단계"] in R.JUDGE_STEPS]
    owner = {r["특약ID"]: r["종형ID"] for r in t["sys_특약"]}
    rows = {b["급부ID"]: owner[b["특약ID"]] for b in t[BENEFITS]}
    return set(R.waiting_rows(rows, judged, R.sharing_of(t["sys_상품종형"]), R.per_variant_runs(t[LOGS])))


def test_row_rejected_by_an_earlier_run_gets_a_pass_log(monkeypatch, tmp_path, capsys):
    """앞선 추출이 반려한 급부는 시트에 행이 없어도 그 급부ID에 사람검토이관이 남는다. 행만 추가하면 검수 대기로 보인다."""
    logs = [review(NEW1["급부ID"], step="판정", result="반려"), review(NEW1["급부ID"]), review(OLD[1]["급부ID"])]
    grid = make_grid(logs=logs)
    bare = {**grid, BENEFITS: grid[BENEFITS] + rows_to_values(TABS[BENEFITS], [NEW1])}
    others = {r["급부ID"] for r in OLD}                                     # V1의 이전 행도 V2의 기록을 옮겨 읽어 검수 대기다
    assert screen_waiting(bare) == {NEW1["급부ID"]} | others

    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, grid=grid)
    assert code == 0, capsys.readouterr().out
    # NEW2는 자기 기록이 없지만 같은 요약서를 쓰는 V1의 같은 급부 기록을 옮겨 읽으므로 함께 쓴다. 로그를 먼저 쓴다
    assert backend.appended == [(LOGS, 2), (BENEFITS, 2)]
    assert screen_waiting(backend.data) == others                          # 관계없는 행의 검수 대기는 그대로다
    written = values_to_rows(TABS[LOGS], backend.data[LOGS])[len(logs):]
    assert check_rows(LOGS, written) == {}
    assert [(r["작업단계"], r["결과"], r["대상행ID"]) for r in written] == [
        ("판정", "통과", NEW1["급부ID"]), ("판정", "통과", NEW2["급부ID"])]
    assert body["logs_written"] is True and len(body["logs"]) == 2 and "adds.jsonl" in written[0]["사유"]


def test_pass_log_that_would_clear_another_row_is_an_error(monkeypatch, tmp_path):
    """자기 기록이 없는 V2의 행이 V1의 기록으로 검수 대기일 때, V1에 통과를 남기면 V2의 대기까지 해제된다."""
    grid = make_grid(OLD + [NEW2], logs=[review(NEW1["급부ID"])])
    assert screen_waiting(grid) == {NEW2["급부ID"]}
    why = errors(monkeypatch, tmp_path, [add(NEW1)], grid=grid)
    assert len(why) == 1 and "다른 급부의 검수 대기도 해제합니다" in why[0] and NEW2["급부ID"] in why[0]


def test_waiting_row_already_there_is_reported_but_not_cleared(monkeypatch, tmp_path, capsys):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [add(OLD[0])], grid=make_grid(logs=[review(OLD[0]["급부ID"])]))
    assert code == 0 and backend.appended == [] and body["plan"]["skipped"][0]["검수대기"] is True
    assert "이 도구는 해제하지 않음" in capsys.readouterr().out


def test_failed_log_write_leaves_no_row(monkeypatch, tmp_path):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, [add(NEW1)], grid=make_grid(logs=[review(NEW1["급부ID"])]),
                                              fail=LOGS)
    assert code == 1 and body["stage"] == "작업 로그 쓰기" and body["written"] is False and backend.data == before


# ---------- 쓰기 직전과 쓴 뒤 ----------
def test_failed_row_write_can_be_run_again(monkeypatch, tmp_path):
    grid = make_grid(logs=[review(NEW1["급부ID"])])
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, [add(NEW1)], grid=grid, fail=BENEFITS)
    assert code == 1 and body["written"] is False and body["logs_written"] is True and "503" in body["error"]
    assert body["verify"]["결과"] == "불일치" and backend.data[BENEFITS] == before[BENEFITS]
    again = Backend(backend.data)
    connect(monkeypatch, again)
    code, body = run(tmp_path, [add(NEW1)])
    assert code == 0 and again.appended == [(BENEFITS, 1)] and screen_waiting(again.data) == set()


def test_row_added_by_someone_else_before_the_write(monkeypatch, tmp_path):
    """계획한 뒤(네 탭을 읽음) 쓰기 직전 읽기(다섯째 읽기) 사이에 같은 ID의 다른 값이 생기면 쓰지 않는다."""
    def other(data):
        data[BENEFITS] += rows_to_values(TABS[BENEFITS], [{**NEW1, "기준지급금액만원": 1}])
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, GOOD, before_read={5: other})
    assert code == 1 and backend.appended == [] and "쓰기 직전" in body["message"]


def _change(data):
    data[BENEFITS][3][HB.index("기준지급금액만원")] = 1000


def _repeat(data):
    data[BENEFITS].append(list(data[BENEFITS][3]))


def _lose(data):
    data[BENEFITS].pop()


def _touch_old(data):
    data[BENEFITS][1][HB.index("지급횟수제한")] = "연간 1회"


def _as_text(data):
    data[BENEFITS][3][HB.index("기준지급금액만원")] = "2000"


@pytest.mark.parametrize("spoil, why", [
    (_change, "기대값 2000, 읽은 값 1000"), (_as_text, "기대값 2000, 읽은 값 '2000'"), (_repeat, "하나여야 하는데 2개"),
    (_lose, "하나여야 하는데 0개"), (_touch_old, "이미 있던 행"),
])
def test_verify_after_write_catches_differences(monkeypatch, tmp_path, capsys, spoil, why):
    code, body, _, _ = run_on_grid(monkeypatch, tmp_path, GOOD, after_append=spoil)
    assert code == 1 and body["written"] is True and body["verify"]["결과"] == "불일치"
    assert any(why in d for d in body["verify"]["다른 점"]) and why in capsys.readouterr().out


def test_header_different_from_schema_is_not_written(monkeypatch, tmp_path):
    grid = make_grid()
    grid[BENEFITS][0][3] = "역할"
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, grid=grid)
    assert code == 1 and "머리글" in body["error"] and backend.data == before


# ---------- 특약 행 ----------
NAME = "나다수술특약(갱신형)"


def new_rider(vid=V1, name=NAME, **more):
    """모든 열을 담은 새 특약 행. ID는 추출과 같은 규칙이고 가입한도 네 열은 비운다."""
    return {**dict.fromkeys(HR), "특약ID": ids.rider_id(vid, name), "종형ID": vid, "특약계보키": ids.rider_lineage_key(name),
            "담보구분": "선택특약", "원시특약명": name, "갱신여부": True, "갱신주기년": 10, **more}


def under(rider, name="나다수술비", pay=100, **more):
    """rider(특약 행)에 속한 급부 행."""
    return {**brow(rider["종형ID"], name, pay, **more), "특약ID": rider["특약ID"], "급부ID": ids.benefit_id(rider["특약ID"], name)}


R1, R2 = new_rider(), new_rider(V2)
B1, B2 = under(R1), under(R2)
RWHY = "사업방법서 12쪽 표, 10년만기 갱신"


def radd(row, why=RWHY):
    return add(row, why, RIDERS)


BOTH = [radd(R1), add(B1), radd(R2), add(B2), add(NEW1)]


def test_riders_and_their_benefits_are_added_together(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, BOTH)
    out = capsys.readouterr().out
    assert code == 0, out
    assert backend.appended == [(RIDERS, 2), (BENEFITS, 3)]                 # 부모인 특약을 먼저 쓴다
    assert backend.data[RIDERS] == before[RIDERS] + rows_to_values(TABS[RIDERS], [R1, R2])
    assert backend.data[BENEFITS] == before[BENEFITS] + rows_to_values(TABS[BENEFITS], [B1, B2, NEW1])
    assert check_rows(RIDERS, values_to_rows(TABS[RIDERS], backend.data[RIDERS])) == {}
    assert body["plan"]["stats"] == {"추가할 행": 5, "이미 반영됨": 0, "오류": 0}
    assert body["plan"]["by_tab"] == {RIDERS: {"추가할 행": 2, "이미 반영됨": 0, "오류": 0},
                                      BENEFITS: {"추가할 행": 3, "이미 반영됨": 0, "오류": 0}}
    assert body["written"] is True and body["written_tabs"] == [RIDERS, BENEFITS] and body["stage"] == "끝"
    assert body["verify"] == {"결과": "일치", "다른 점": []} and body["plan"]["riders_without_benefits"] == []
    assert [(r["탭"], r["키값"], r["시트행"]) for r in body["rows"]] == [
        (RIDERS, R1["특약ID"], 4), (BENEFITS, B1["급부ID"], 4), (RIDERS, R2["특약ID"], 5), (BENEFITS, B2["급부ID"], 5),
        (BENEFITS, NEW1["급부ID"], 6)]
    assert "sys_특약: 추가할 행 2개, 이미 반영됨 0개, 오류 0개" in out and "갱신주기년 10" in out

    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, BOTH)
    assert code == 0 and second.appended == [] and body["plan"]["stats"] == {"추가할 행": 0, "이미 반영됨": 5, "오류": 0}


def test_rider_row_may_come_after_its_benefit(monkeypatch, tmp_path):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [add(B1), radd(R1)])
    assert code == 0 and backend.appended == [(RIDERS, 1), (BENEFITS, 1)]
    assert [a["번호"] for a in body["plan"]["adds"]] == [1, 2] and body["plan"]["adds"][0]["특약명"] == NAME


def test_rider_already_there_is_skipped_and_the_benefit_is_added(monkeypatch, tmp_path):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [radd(R1), add(B1)],
                                         grid=make_grid(riders=[R1]))
    assert code == 0 and backend.appended == [(BENEFITS, 1)] and body["written_tabs"] == [BENEFITS]
    assert body["plan"]["by_tab"][RIDERS] == {"추가할 행": 0, "이미 반영됨": 1, "오류": 0}


def test_rider_without_benefits_is_added_and_reported(monkeypatch, tmp_path, capsys):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [radd(R1)])
    assert code == 0 and backend.appended == [(RIDERS, 1)] and body["written"] is True
    assert body["plan"]["riders_without_benefits"] == [R1["특약ID"]] and "급부 행이 시트에도 이 파일에도 없는 특약" in capsys.readouterr().out


def test_existing_rider_with_other_values_is_an_error(monkeypatch, tmp_path):
    why = only_error(monkeypatch, tmp_path, radd({**R1, "갱신주기년": 20}), grid=make_grid(riders=[R1]))
    assert "이미 있고 값이 다릅니다" in why and "갱신주기년 시트 10, 결정 20" in why
    assert "이미 2번 있습니다" in only_error(monkeypatch, tmp_path, radd(R1), grid=make_grid(riders=[R1, R1]))


def test_limits_filled_later_do_not_block_a_second_run(monkeypatch, tmp_path, capsys):
    """가입한도는 셀 수정이나 특약 가입조건 적재가 나중에 채운다. 결정에서 비운 열은 비교하지 않고, 적은 값은 비교한다."""
    grid = make_grid(riders=[{**R1, "최소가입금액만원": 100, "최대가입금액만원": 1000}])
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [radd(R1)], grid=grid)
    assert code == 0 and backend.appended == []
    assert body["plan"]["skipped"][0]["시트의가입한도"] == {"최소가입금액만원": 100, "최대가입금액만원": 1000}
    assert "가입한도가 시트에 있음: 최소가입금액만원 100" in capsys.readouterr().out
    why = only_error(monkeypatch, tmp_path, radd({**R1, "최소가입금액만원": 200}), grid=grid)
    assert "최소가입금액만원 시트 100, 결정 200" in why and "최대가입금액만원" not in why
    assert "시트 '', 결정 200" in only_error(monkeypatch, tmp_path, radd({**R1, "최소가입금액만원": 200}), grid=make_grid(riders=[R1]))


def test_rider_ids_must_follow_the_extraction_rule(monkeypatch, tmp_path):
    why = only_error(monkeypatch, tmp_path, radd({**R1, "특약ID": R1["특약ID"][:-1] + "x"}))
    assert "특약ID가 종형ID와 원시특약명으로 만든 ID와 다릅니다" in why and R1["특약ID"] in why
    why = only_error(monkeypatch, tmp_path, radd({**R1, "특약계보키": "abc"}))
    assert "특약계보키가 원시특약명으로 만든 값과 다릅니다" in why and R1["특약계보키"] in why
    assert "만든 ID와 다릅니다" in only_error(monkeypatch, tmp_path, radd({**R1, "원시특약명": "다른 특약(갱신형)"}))


def test_variant_must_be_on_the_sheet_and_load_benefits(monkeypatch, tmp_path):
    other = "ORG_C9_cccccc"
    line = radd(new_rider(other))
    assert "종형ID가 sys_상품종형에 없습니다" in only_error(monkeypatch, tmp_path, line)
    for role in ("인수기준비교", "관문전용"):
        assert "인수기준만 모은 종형" in only_error(monkeypatch, tmp_path, line, grid=make_grid(variants=[{**vrow(other), "비교역할구분": role}]))
    code, _, backend, _ = run_on_grid(monkeypatch, tmp_path, [line], grid=make_grid(variants=[{**vrow(other), "비교역할구분": "직전개정시연"}]))
    assert code == 0 and backend.appended == [(RIDERS, 1)]                  # 급부를 적재하는 종형이다
    assert "2번 있습니다" in only_error(monkeypatch, tmp_path, line, grid=make_grid(variants=[vrow(other)] * 2))


@pytest.mark.parametrize("change, why", [
    ({"갱신주기년": None}, "갱신형 특약인데 갱신주기년이 비어 있음"),
    ({"갱신주기년": 0}, "갱신주기년이 1 미만"),
    ({"갱신여부": False}, "갱신형이 아닌데 갱신주기년이 있음"),
    ({"갱신여부": None}, "필수 열이 비어 있음: 갱신여부"),
    ({"갱신여부": "TRUE"}, "자료형이 다름: 갱신여부"),
    ({"갱신주기년": "10"}, "자료형이 다름: 갱신주기년"),
    ({"담보구분": "특약"}, "허용값이 아님"),
    ({"종형ID": None}, "필수 열이 비어 있음: 종형ID"),
    ({"특약ID": ["a"]}, "자료형이 다름: 특약ID"),
    ({"원시특약명": NAME + " "}, "앞뒤에 공백"),
    ({"가입단위만원": 0}, "가입단위만원이 0 이하"),
])
def test_rider_format_check_failures(monkeypatch, tmp_path, change, why):
    assert why in only_error(monkeypatch, tmp_path, radd({**R1, **change}))


def test_rider_columns_and_reason(monkeypatch, tmp_path):
    assert "빠진 열 갱신주기년" in only_error(monkeypatch, tmp_path, radd({k: v for k, v in R1.items() if k != "갱신주기년"}))
    assert "모르는 열 급부ID" in only_error(monkeypatch, tmp_path, radd({**R1, "급부ID": None}))
    assert "근거가 비어" in only_error(monkeypatch, tmp_path, radd(R1, why=" "))
    assert "같은 특약ID가 결정 파일에 두 번 나옵니다(1행과 2행)" in errors(monkeypatch, tmp_path, [radd(R1), radd(R1), add(B1)])[0]


def test_second_main_contract_row_is_an_error(monkeypatch, tmp_path):
    main = new_rider(name="주계약", 담보구분="주계약", 갱신여부=False, 갱신주기년=None)
    more = new_rider(name="주계약(추가)", 담보구분="주계약", 갱신여부=False, 갱신주기년=None)
    assert "주계약 행이 이미 있습니다" in only_error(monkeypatch, tmp_path, radd(more), grid=make_grid(riders=[main]))


def test_error_in_the_rider_row_stops_both_tabs(monkeypatch, tmp_path):
    """특약 행에 오류가 있으면 그 급부도 오류로 알리고, 바른 행이 섞여 있어도 어느 탭에도 쓰지 않는다."""
    why = errors(monkeypatch, tmp_path, [add(B1), radd({**R1, "갱신주기년": None}), radd(R2), add(B2)])
    assert len(why) == 2 and "특약 행(2행)에 오류가 있습니다" in why[0] and "갱신주기년이 비어 있음" in why[1]
    why = errors(monkeypatch, tmp_path, [radd(R1), add({**B1, "급부역할": "기타"})])
    assert len(why) == 1 and "허용값이 아님" in why[0]                        # 급부의 오류도 특약 쓰기를 막는다


def test_benefit_of_a_new_rider_reads_the_records_of_the_other_variant(monkeypatch, tmp_path):
    """V1의 급부에 남은 검수 대기 기록은 같은 요약서를 쓰는 V2의 같은 급부에도 옮겨 읽힌다. 새 특약의 급부에도 통과 기록을 쓴다."""
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, BOTH, grid=make_grid(logs=[review(B1["급부ID"])]))
    assert code == 0 and backend.appended == [(LOGS, 2), (RIDERS, 2), (BENEFITS, 3)]
    assert {r["대상행ID"] for r in body["logs"]} == {B1["급부ID"], B2["급부ID"]} and screen_waiting(backend.data) == set()


def test_failed_rider_write_leaves_benefits_alone(monkeypatch, tmp_path):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, BOTH, fail=RIDERS)
    assert code == 1 and backend.data == before and body["written"] is False and body["written_tabs"] == []
    assert body["stage"] == "쓰기 실패 뒤 확인(sys_특약)" and body["verify"]["탭"] == RIDERS and "503" in body["error"]


def test_failed_benefit_write_after_riders_can_be_run_again(monkeypatch, tmp_path):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, BOTH, fail=BENEFITS)
    assert code == 1 and backend.appended == [(RIDERS, 2)] and backend.data[BENEFITS] == before[BENEFITS]
    assert body["written"] is False and body["written_tabs"] == [RIDERS] and body["verify"]["탭"] == BENEFITS
    assert "앞서 쓴 탭: sys_특약" in body["message"]
    assert [r["시트행"] for r in body["rows"] if r["탭"] == RIDERS] == [4, 5]
    again = Backend(backend.data)
    connect(monkeypatch, again)
    code, body = run(tmp_path, BOTH)
    assert code == 0 and again.appended == [(BENEFITS, 3)]
    assert body["plan"]["by_tab"][RIDERS] == {"추가할 행": 0, "이미 반영됨": 2, "오류": 0}


@pytest.mark.parametrize("spoil, why", [
    (lambda d: d[RIDERS][3].__setitem__(HR.index("갱신주기년"), 5), "기대값 10, 읽은 값 5"),
    (lambda d: d[RIDERS].append(list(d[RIDERS][3])), "하나여야 하는데 2개"),
    (lambda d: d[RIDERS].pop(), "하나여야 하는데 0개"),
    (lambda d: d[RIDERS][1].__setitem__(HR.index("담보구분"), "의무특약"), "이미 있던 행"),
])
def test_rider_check_after_write_stops_before_the_benefits(monkeypatch, tmp_path, spoil, why):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, BOTH, after_rider=spoil)
    assert code == 1 and backend.appended == [(RIDERS, 2)] and body["written"] is False and body["written_tabs"] == [RIDERS]
    assert body["stage"] == "확인(sys_특약)" and any(why in d for d in body["verify"]["다른 점"]) and "뒤의 탭" in body["message"]


def test_dry_run_with_riders_does_not_write(monkeypatch, tmp_path):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, BOTH, "--dry-run")
    assert code == 0 and backend.appended == [] and backend.data == before and body["plan"]["by_tab"][RIDERS]["추가할 행"] == 2


def test_rider_added_by_someone_else_before_the_write(monkeypatch, tmp_path):
    def other(data):
        data[RIDERS] += rows_to_values(TABS[RIDERS], [{**R1, "갱신주기년": 5}])
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, BOTH, before_read={5: other})
    assert code == 1 and backend.appended == [] and "쓰기 직전" in body["message"]


# ---------- 커밋된 결정 파일 ----------
COMMITTED = {"20261226_hanarook": 4, "20261227_hanwha": 4, "20261229_dongyang": 10, "20261229_hanwhafire": 12,
             "20261229_heungkukfire": 81, "20261229_heungkuklife": 28, "20261229_lotteins": 6, "20261229_miraeasset": 63,
             "20261229_nhfire": 3, "20261230_metlife": 25}
SNAPSHOT = ROOT / "data/snapshot"


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="주간 마감 자료 없음")
def test_committed_files_are_all_already_applied_on_the_repository_snapshot():
    """특약 행을 받기 전에 커밋해 시트에 반영한 결정 파일 열 개는 형식을 바꾸지 않고 그대로 읽히고 추가할 행이 없다. 2026-12-30 13:03
    주간 마감 자료에서는 모두 이미 반영됨이다. 그 뒤의 자료에서는 셀 수정으로 값이 달라진 행만 오류가 될 수 있다."""
    data = S.read_snapshot(SNAPSHOT)
    tables = {t: S.from_snapshot(t, data[t]) for t in S.READ_TABS}
    first = json.loads((SNAPSHOT / "meta.json").read_text(encoding="utf-8"))["snapshot_at"].startswith("2026-12-30T13:03")
    for name, count in COMMITTED.items():
        decisions = S.load_adds(ROOT / f"data/decisions/row_adds_{name}.jsonl")
        p = S.plan(decisions, tables, datetime.now(KST), name)
        assert p.adds == [] and p.logs == [] and len(p.already) + len(p.errors) == len(decisions) == count, name
        assert all("이미 있고 값이 다릅니다" in e["이유"] for e in p.errors) and not (first and p.errors), (name, p.errors[:3])


# ---------- 쓰지 않는 실행 ----------
def test_dry_run_does_not_write(monkeypatch, tmp_path, capsys):
    grid = make_grid(logs=[review(NEW1["급부ID"])])
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, "--dry-run", grid=grid)
    out = capsys.readouterr().out
    assert code == 0 and backend.appended == [] and backend.data == before
    assert body["mode"] == "dry_run" and body["written"] is False and len(body["plan"]["logs"]) == 2
    assert "기준지급금액만원 2000" in out and "검수 대기를 해제하는 작업 로그" in out and "--dry-run" in out


def test_snapshot_run_plans_without_the_sheet(monkeypatch, tmp_path, capsys):
    no_sheet(monkeypatch)
    snap = tmp_path / "snap"
    snap.mkdir()
    for name, rows in {BENEFITS: OLD, "sys_특약": [trow(V1), trow(V2)], "sys_상품종형": [vrow(V1), vrow(V2)], LOGS: []}.items():
        (snap / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    code, body = run(tmp_path, GOOD + [add(OLD[0])], "--snapshot", str(snap))
    assert code == 0 and body["mode"] == "snapshot" and body["written"] is False
    assert body["plan"]["stats"] == {"추가할 행": 2, "이미 반영됨": 1, "오류": 0} and "스냅샷으로 실행" in capsys.readouterr().out
    assert run(tmp_path, [add({**NEW1, "급부역할": "기타"})], "--snapshot", str(snap))[0] == 1
    (snap / f"{LOGS}.jsonl").unlink()
    assert run(tmp_path, GOOD, "--snapshot", str(snap))[0] == 2


def test_broken_files_exit_2(monkeypatch, tmp_path):
    no_sheet(monkeypatch)
    assert S.main(["--decisions", str(tmp_path / "없는파일.jsonl")]) == 2
    for text in ("", "{not json\n", "[1]\n", '{"탭": "sys_급부", "행": {}}\n', '{"탭": "sys_급부", "행": [], "근거": "가"}\n',
                 '{"탭": "sys_급부", "행": {}, "근거": null}\n', '{"탭": "sys_급부", "행": {"급부ID": "a", "급부ID": "b"}, "근거": "가"}\n'):
        path = tmp_path / "broken.jsonl"
        path.write_text(text, encoding="utf-8")
        assert S.main(["--decisions", str(path)]) == 2, text
    assert len(S.load_adds(write_file(tmp_path, GOOD, bom=True))) == 2


@pytest.mark.parametrize("missing", ["GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID"])
def test_missing_credentials_exit_1(monkeypatch, tmp_path, capsys, missing):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    monkeypatch.delenv(missing)
    assert S.main(["--decisions", str(write_file(tmp_path, GOOD))]) == 1 and "접속 정보" in capsys.readouterr().out


# ---------- 다시 추출하거나 적재할 때 추가한 행 (data/decisions/README.md의 주의) ----------
def _again(new, held=(), pending=()):
    """V1의 급부를 다시 추출한 결과가 new일 때 carry_over가 낸, 시트에 쓸 급부 행."""
    return R.carry_over([OLD[0], NEW1], [trow(V1)], new, {OLD[0]["특약ID"]}, list(held), set(), set(pending),
                        datetime(2026, 2, 1, tzinfo=KST)).benefits


def test_added_row_when_the_benefits_are_extracted_again():
    assert _again([OLD[0]]) == [OLD[0]]                                     # 모델 출력에 없으면 없어진다
    assert _again([OLD[0]], held=[NEW1]) == [OLD[0], NEW1]                  # 이번에 제외된 항목이면 확정된 이전 행을 지킨다
    assert _again([OLD[0]], held=[NEW1], pending=[NEW1["급부ID"]]) == [OLD[0]]     # 검수 대기이면 지키지 않는다
    changed = {**NEW1, "지급횟수제한": "연간 1회"}
    assert _again([OLD[0], changed]) == [OLD[0], changed]                   # 같은 급부가 나오면 새로 추출한 값을 쓴다


def test_added_row_when_a_row_package_is_loaded_again():
    """패키지 적재는 replace_variants로 그 종형의 급부 행을 통째로 바꾼다. 패키지에 없는 추가 행은 없어진다."""
    store = sheets_io.SheetStore(MemoryBackend(make_grid(OLD + [NEW1, NEW2])))
    store.replace_variants({"sys_상품종형": [vrow(V1)], "sys_특약": [trow(V1)], BENEFITS: [OLD[0]]}, {V1},
                           only=["sys_상품종형", "sys_특약", BENEFITS])
    assert {r["급부ID"] for r in store.read([BENEFITS])[BENEFITS]} == {OLD[0]["급부ID"], OLD[1]["급부ID"], NEW2["급부ID"]}


def test_added_rider_when_the_benefits_are_extracted_again():
    """추가한 특약이 이번 추출에 없으면 특약 행도 급부 행도 없어진다. 그 특약의 추출 단위가 통째로 실패했고 확정된 급부가 있을 때만
    둘 다 그대로 둔다."""
    def again(failed=(), old=(OLD[0], B1)):
        got = R.carry_over(list(old), [trow(V1), R1], [OLD[0]], {OLD[0]["특약ID"]}, [], set(failed), set(),
                           datetime(2026, 2, 1, tzinfo=KST))
        return got.benefits, got.riders
    assert again() == ([OLD[0]], [])
    assert again(failed=[R1["특약ID"]]) == ([OLD[0], B1], [R1])
    assert again(failed=[R1["특약ID"]], old=[OLD[0]]) == ([OLD[0]], [])       # 급부가 없는 특약 행은 지키지 않는다


def test_added_rider_when_a_row_package_is_loaded_again(monkeypatch, tmp_path):
    """패키지 적재는 그 종형의 특약 행도 통째로 바꾼다. 추가한 특약과 급부가 함께 없어지고, 같은 파일을 다시 실행하면 둘 다 돌아온다.
    셀 수정으로 채운 가입한도는 돌아오지 않는다."""
    grid = make_grid(OLD + [B1, B2], riders=[{**R1, "최소가입금액만원": 100}, R2])
    grid[BENEFITS][1] = grid[BENEFITS][1][:len(HB)]
    store = sheets_io.SheetStore(MemoryBackend(grid))
    store.replace_variants({"sys_상품종형": [vrow(V1)], RIDERS: [trow(V1)], BENEFITS: [OLD[0]]}, {V1},
                           only=["sys_상품종형", RIDERS, BENEFITS])
    left = store.read([RIDERS, BENEFITS])
    assert R1["특약ID"] not in {r["특약ID"] for r in left[RIDERS]} and B1["급부ID"] not in {r["급부ID"] for r in left[BENEFITS]}
    assert R2["특약ID"] in {r["특약ID"] for r in left[RIDERS]} and B2["급부ID"] in {r["급부ID"] for r in left[BENEFITS]}
    backend = Backend(store.backend.data)
    connect(monkeypatch, backend)
    code, _ = run(tmp_path, [radd(R1), add(B1), radd(R2), add(B2)])
    assert code == 0 and backend.appended == [(RIDERS, 1), (BENEFITS, 1)]
    assert values_to_rows(TABS[RIDERS], backend.data[RIDERS])[-1]["최소가입금액만원"] is None


# ---------- 워크플로 ----------
def test_workflow_matches_the_cell_fixes_workflow():
    yaml = pytest.importorskip("yaml")
    path = ROOT / ".github/workflows/apply-row-adds.yml"
    mine = yaml.safe_load(path.read_text(encoding="utf-8"))
    base = yaml.safe_load((ROOT / ".github/workflows/apply-cell-fixes.yml").read_text(encoding="utf-8"))
    assert mine["name"] == "시스템 탭 행 추가 반영"
    inputs = mine.get("on", mine.get(True))["workflow_dispatch"]["inputs"]      # yaml 1.1은 on을 True로 읽는다
    assert set(inputs) == {"decisions", "dry_run"} and inputs["dry_run"]["default"] is True
    assert mine["concurrency"] == base["concurrency"] and mine["permissions"] == {"contents": "read"}
    assert mine["jobs"]["apply"]["env"] == base["jobs"]["apply"]["env"]
    script = next(s["run"] for s in mine["jobs"]["apply"]["steps"] if "apply_row_adds.py" in s.get("run", ""))
    assert '[ "$INPUT_DRY_RUN" != "false" ]' in script and "--dry-run" in script     # 정확히 false일 때만 쓴다
    text = path.read_text(encoding="utf-8")
    assert "echo" not in text and "set -x" not in text                              # 비밀값을 출력하지 않는다
