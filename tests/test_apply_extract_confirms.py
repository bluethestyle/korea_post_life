"""추출 검수 대기인 급부를 문서 대조 결과로 확정하는 경로 (scripts/apply_extract_confirms.py).
상품, 특약, 급부 이름과 값은 지어낸 것이다. 시트는 sheets_io.MemoryBackend에 훅을 붙여 흉내 낸다. 외부 접속은 없다."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from postlife import ids, sheets_io
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, rows_to_values, values_to_rows
from postlife.site.model import Data
from postlife.snapshot import read_snapshot
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("apply_extract_confirms", ROOT / "scripts/apply_extract_confirms.py")
S = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = S          # 스크립트의 dataclass가 모듈을 sys.modules에서 찾는다
_spec.loader.exec_module(S)

BENEFITS, LOGS = "sys_급부", "sys_작업로그"
HB, HL = TABS[BENEFITS].header, TABS[LOGS].header
V1, V2, V3 = "ORG_C1_aaaaaa", "ORG_C2_bbbbbb", "ORG_C3_cccccc"      # V1과 V2는 같은 요약서를 쓴다
RUN = "2026-01-05T09:00:00+09:00"                                   # 앞선 추출의 실행일시
LIMIT, MIXED = "가나입원비", "가나진단비"


def brow(vid, name, pay=500, **more):
    rider = ids.rider_id(vid, "가나특약")
    return {**dict.fromkeys(HB), "급부ID": ids.benefit_id(rider, name), "특약ID": rider, "원시급부명": name, "급부역할": "주급부",
            "기준가입금액만원": 1000, "기준지급금액만원": pay, "지급횟수제한": "최초 1회", "면책기간일수": 0,
            "근거문서종류": "요약서", "근거문서쪽수": 7, **more}


def vrow(vid, digest):
    return {"종형ID": vid, "개정판ID": "P1_2601", "모상품ID": "P1", "종형계보키": f"P1|{vid}", "기관코드": "ORG", "공시상품코드": vid,
            "공시상품명": "상품 가나", "종형명": f"종형 {vid}", "비교역할구분": "정밀비교", "심사유형": "일반심사", "간편고지약칭": "없음",
            "갱신유형": "비갱신", "환급유형": "순수보장형", "납입면제적용": True, "적용시작일": "2026-01-01",
            "공시목록URL": "https://example.invalid/list", "요약서해시": digest}


def trow(vid):
    return {"특약ID": ids.rider_id(vid, "가나특약"), "종형ID": vid, "특약계보키": ids.rider_lineage_key("가나특약"),
            "담보구분": "선택특약", "원시특약명": "가나특약", "갱신여부": False}


def log(bid, step="사람검토이관", result="보류", column="지급횟수제한", run=RUN, model="gemini-decision-1"):
    return {"로그ID": f"LOG_{ids.short_hash(run, step, bid)}", "실행일시": run, "작업단계": step, "대상탭": BENEFITS, "대상행ID": bid,
            "대상열": column, "호출모델": model, "판정확률": 0.61, "결과": result, "사유": "지어낸 보류 사유"}


A1 = brow(V1, LIMIT, 2, 지급횟수제한="1일당, 180일 한도")                                    # 자기 기록으로 대기: 지급횟수제한
A2 = brow(V2, LIMIT, 2, 지급횟수제한="1일당, 180일 한도")                                    # 자기 기록이 없어 A1의 기록을 옮겨 읽음
B3 = brow(V3, MIXED, 2000, 감액개월1=12, 감액지급률1=0.5, 면책기간일수=90)                      # 자기 기록으로 대기: 열 셋
C3 = brow(V3, "가나수술비")                                                              # 판정 통과(대기 아님)
D3 = brow(V3, "가나통원비")                                                              # 대상 열이 없는 기록으로 대기
ROWS = [A1, A2, B3, C3, D3]
RECORDS = [log(A1["급부ID"], "판정"), log(A1["급부ID"]),
           log(B3["급부ID"], "판정", column="기준지급금액만원, 감액개월1, 면책기간일수", model="교차 확인"),
           log(B3["급부ID"], column="기준지급금액만원, 감액개월1, 면책기간일수", model="교차 확인"),
           log(C3["급부ID"], "판정", "통과"), log(D3["급부ID"], result="통과", column=None, model=None)]
WHY = "요약서 31쪽 표와 32쪽 주석 3, 1일당 2만원, 180일 한도. 약관 591쪽도 같음"


def confirm(row, *cols, why=WHY, day="2026-12-31", **values):
    return {"급부ID": row["급부ID"], "확인한값": {**{c: row[c] for c in cols}, **values}, "근거": why, "결정일": day}


OK_A1, OK_A2 = confirm(A1, "지급횟수제한"), confirm(A2, "지급횟수제한")
OK_B3 = confirm(B3, "기준지급금액만원", "감액개월1", "면책기간일수")
OK_D3 = confirm(D3, *S.VALUE_COLUMNS)
GOOD = [OK_A1, OK_A2, OK_B3, OK_D3]


def tables(rows=None, records=None):
    return {BENEFITS: ROWS if rows is None else rows, "sys_특약": [trow(v) for v in (V1, V2, V3)],
            "sys_상품종형": [vrow(V1, "hash-1"), vrow(V2, "hash-1"), vrow(V3, "hash-2")],
            LOGS: RECORDS if records is None else records}


def make_grid(rows=None, records=None):
    return {t: [list(TABS[t].header)] + rows_to_values(TABS[t], r) for t, r in tables(rows, records).items()}


def on_screen(grid):
    """화면 계산(postlife.site.model)이 검수 대기로 읽는 급부ID."""
    return set(Data({t: values_to_rows(TABS[t], v) for t, v in grid.items() if t in TABS}).pending_benefit)


class Backend(MemoryBackend):
    """MemoryBackend에 훅을 붙인다. before_read[n]: n번째(1부터) 읽기 직전에 data를 고치는 함수. after_append: 쓰기 직후에 data를
    고치는 함수. fail: 덧붙이기에서 예외를 낸다. 작업 로그 밖의 탭에 쓰거나 셀을 고치면 테스트가 실패한다."""

    def __init__(self, data, before_read=None, after_append=None, fail=False):
        super().__init__(data)
        self.before_read, self.after_append, self.fail = before_read or {}, after_append, fail
        self.reads = 0
        self.appended = []

    def get_ranges(self, ranges):
        self.reads += 1
        if self.reads in self.before_read:
            self.before_read[self.reads](self.data)
        return super().get_ranges(ranges)

    def append(self, tab, values):
        assert tab == LOGS, f"작업 로그 밖의 탭에 쓰면 안 된다: {tab}"
        if self.fail:
            raise RuntimeError("Sheets API 503")
        super().append(tab, values)
        self.appended.append(len(values))
        if self.after_append:
            self.after_append(self.data)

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


def write_file(tmp_path, lines, bom=False):
    path = tmp_path / "confirms.jsonl"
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
    assert body["written"] is False and body["logs"] == [] and body["plan"]["logs"] == []
    return [e["이유"] for e in body["plan"]["errors"]]


def only_error(monkeypatch, tmp_path, line, **kwargs):
    """바른 결정과 섞어도 아무것도 쓰지 않는다."""
    got = errors(monkeypatch, tmp_path, [line, OK_D3], **kwargs)
    assert len(got) == 1, got
    return got[0]


# ---------- 확정 ----------
def test_confirmed_benefits_are_not_waiting_on_the_screen(monkeypatch, tmp_path, capsys):
    """더한 기록을 넣은 자료로 화면 계산이 그 급부를 검수 대기로 읽지 않는다. 급부 행과 다른 탭은 그대로다."""
    grid = make_grid()
    assert on_screen(grid) == {r["급부ID"] for r in (A1, A2, B3, D3)}
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, grid=grid)
    out = capsys.readouterr().out
    assert code == 0, out
    assert on_screen(backend.data) == set()
    data = Data({t: values_to_rows(TABS[t], v) for t, v in backend.data.items()})
    assert all(data.pending_benefit.get(r["급부ID"], []) == [] for r in ROWS)
    assert backend.appended == [4] and backend.data[LOGS][:len(before[LOGS])] == before[LOGS]
    assert {t: v for t, v in backend.data.items() if t != LOGS} == {t: v for t, v in before.items() if t != LOGS}
    assert body["mode"] == "write" and body["written"] is True and body["stage"] == "끝" and body["exit_code"] == 0
    assert body["plan"]["stats"] == {"확정할 급부": 4, "이미 반영됨": 0, "오류": 0, "더할 작업 로그": 4}
    assert body["verify"] == {"결과": "일치", "다른 점": []} and "다시 읽어 확인함" in out

    # 다시 실행하면 모두 이미 반영됨이고 쓰지 않는다
    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and second.appended == [] and body["written"] is False
    assert body["plan"]["stats"] == {"확정할 급부": 0, "이미 반영됨": 4, "오류": 0, "더할 작업 로그": 0}
    assert {a["상태"] for a in body["plan"]["skipped"]} == {"문서 대조로 확정한 기록이 있음"}


def test_record_says_it_is_a_document_check_and_not_a_model_result(monkeypatch, tmp_path):
    code, _, backend, before = run_on_grid(monkeypatch, tmp_path, [OK_B3])
    written = values_to_rows(TABS[LOGS], backend.data[LOGS])[len(before[LOGS]) - 1:]
    assert code == 0 and len(written) == 1 and check_rows(LOGS, written) == {}
    r = written[0]
    assert (r["작업단계"], r["결과"], r["대상탭"], r["대상행ID"]) == ("판정", "통과", BENEFITS, B3["급부ID"])
    assert r["호출모델"] == "문서 대조" and r["판정확률"] is None and r["변경전값"] is None and r["변경후값"] is None
    assert r["대상열"] == "기준지급금액만원, 면책기간일수, 감액개월1"                # 스키마의 열 순서
    for part in ("문서 대조에 따른 확정", "확률 산정 모델을 쓰지 않음", "권고로 정함", "실무자 미확인", "2026-12-31", "confirms.jsonl", WHY):
        assert part in r["사유"]
    assert r["실행일시"] > RUN


def test_number_and_empty_value_forms_are_equal(monkeypatch, tmp_path):
    lines = [confirm(B3, 기준지급금액만원=2000.0, 감액개월1=12, 면책기간일수=90, 감액예외="", 감액개월2=None)]
    code, body, _, _ = run_on_grid(monkeypatch, tmp_path, lines)
    assert code == 0 and body["plan"]["stats"]["확정할 급부"] == 1


# ---------- 이미 확정, 검수 대기가 아닌 급부 ----------
def test_benefit_that_was_not_waiting_is_skipped(monkeypatch, tmp_path, capsys):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [confirm(C3, "지급횟수제한"), OK_B3])
    assert code == 0 and backend.appended == [1]
    assert body["plan"]["stats"] == {"확정할 급부": 1, "이미 반영됨": 1, "오류": 0, "더할 작업 로그": 1}
    assert "검수 대기가 아니었음" in body["plan"]["skipped"][0]["상태"] and "검수 대기가 아니었음" in capsys.readouterr().out


def test_nothing_to_confirm_writes_nothing(monkeypatch, tmp_path):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [confirm(C3, "지급횟수제한")])
    assert code == 0 and backend.appended == [] and body["written"] is False


# ---------- 오류 ----------
def test_missing_benefit(monkeypatch, tmp_path):
    assert "sys_급부에 없습니다" in only_error(monkeypatch, tmp_path, {**OK_B3, "급부ID": B3["급부ID"] + "x"})
    assert "급부ID가 비어" in only_error(monkeypatch, tmp_path, {**OK_B3, "급부ID": " "})


def test_benefit_twice_in_the_file_or_on_the_sheet(monkeypatch, tmp_path):
    assert "두 번 나옵니다(1행과 2행)" in errors(monkeypatch, tmp_path, [OK_B3, OK_B3])[0]
    assert "2번 있습니다(시트 4행, 시트 7행)" in only_error(monkeypatch, tmp_path, OK_B3, grid=make_grid(ROWS + [B3]))


def test_checked_value_different_from_the_sheet(monkeypatch, tmp_path):
    why = only_error(monkeypatch, tmp_path, {**OK_B3, "확인한값": {**OK_B3["확인한값"], "면책기간일수": 0, "감액개월1": None}})
    assert "셀 수정을 먼저" in why and "면책기간일수 시트 90, 결정 0" in why and "감액개월1 시트 12, 결정 ''" in why
    # 이미 확정된 급부라도 값이 다르면 알린다
    assert "시트 '최초 1회'" in only_error(monkeypatch, tmp_path, confirm(C3, 지급횟수제한="연간 1회"))


def test_every_waiting_column_must_be_checked(monkeypatch, tmp_path):
    assert "확인한값에 없는 열: 면책기간일수, 감액개월1" in only_error(monkeypatch, tmp_path, confirm(B3, "기준지급금액만원"))
    why = errors(monkeypatch, tmp_path, [confirm(D3, "기준지급금액만원"), OK_B3])[0]        # 대기 기록에 대상 열이 없는 급부
    assert "대상 열이 없어 값 열을 모두" in why and "지급기준구분" in why and "감액예외" in why and "기준지급금액만원" not in why


@pytest.mark.parametrize("change, why", [
    ({"근거": "  "}, "근거가 비어"),
    ({"근거": "요약서와 같음"}, "쪽 번호가 없습니다"),
    ({"근거": "요약서 31쪽 " + "가" * 400}, "자를 줄입니다"),
    ({"결정일": "2026-13-01"}, "결정일은 YYYY-MM-DD"),
    ({"결정일": "20261231"}, "결정일은 YYYY-MM-DD"),
    ({"확인한값": {}}, "확인한값이 비어"),
    ({"확인한값": {"비고": "가"}}, "sys_급부에 없습니다: 비고"),
    ({"확인한값": {"원시급부명": MIXED}}, "ID의 재료"),
    ({"확인한값": {"면책기간일수": "90"}}, "JSON 숫자로 적습니다"),
])
def test_decision_format_errors(monkeypatch, tmp_path, change, why):
    assert why in only_error(monkeypatch, tmp_path, {**OK_B3, **change})


def test_confirming_one_variant_must_not_release_another_unchecked_row(monkeypatch, tmp_path):
    """A2는 자기 기록이 없어 A1의 기록으로 검수 대기다. A1만 확정하면 확인하지 않은 A2의 대기까지 해제된다."""
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, [OK_B3, OK_A1])
    assert code == 1 and backend.data == before
    e, = body["plan"]["errors"]
    assert e["급부ID"] == A2["급부ID"] and e["번호"] == 2 and "2행의 확정으로 검수 대기가 함께 해제됩니다" in e["이유"]
    # 기록을 옮겨 읽는 쪽만 확정하면 자기 기록이 생기고, 원래 기록이 있는 급부는 그대로 대기다
    code, _, backend, _ = run_on_grid(monkeypatch, tmp_path, [OK_A2])
    assert code == 0 and on_screen(backend.data) == {r["급부ID"] for r in (A1, B3, D3)}


def test_later_record_than_now_is_an_error(monkeypatch, tmp_path):
    records = RECORDS + [log(B3["급부ID"], run="2999-01-01T00:00:00+09:00", column="면책기간일수")]
    assert "더해도 검수 대기로 읽힙니다" in only_error(monkeypatch, tmp_path, OK_B3, grid=make_grid(records=records))


# ---------- 쓰기 직전과 쓴 뒤 ----------
def test_value_changed_between_plan_and_write(monkeypatch, tmp_path):
    """계획한 뒤(네 탭을 읽음) 쓰기 직전 읽기(다섯째 읽기) 사이에 값이 바뀌면 쓰지 않는다."""
    def other(data):
        data[BENEFITS][3][HB.index("면책기간일수")] = 0
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [OK_B3], before_read={5: other})
    assert code == 1 and backend.appended == [] and "쓰기 직전" in body["message"]


def _wait_again(data):
    data[LOGS] += rows_to_values(TABS[LOGS], [log(B3["급부ID"], run="2999-01-01T00:00:00+09:00", column="면책기간일수")])


@pytest.mark.parametrize("spoil, why", [
    (lambda d: d[LOGS].append(list(d[LOGS][-1])), "하나여야 하는데 2개"),
    (lambda d: d[LOGS].pop(), "하나여야 하는데 0개"),
    (lambda d: d[LOGS][-1].__setitem__(HL.index("호출모델"), "gemini-decision-1"), "기대값 '문서 대조', 읽은 값 'gemini-decision-1'"),
    (lambda d: d[LOGS][1].__setitem__(HL.index("결과"), "통과"), "이미 있던 작업 로그"),
    (lambda d: d[BENEFITS][3].__setitem__(HB.index("면책기간일수"), 0), "면책기간일수 시트 0, 결정 90"),
    (_wait_again, "기록을 더했는데 검수 대기로 읽힙니다"),
])
def test_verify_after_write_catches_differences(monkeypatch, tmp_path, capsys, spoil, why):
    code, body, _, _ = run_on_grid(monkeypatch, tmp_path, [OK_B3], after_append=spoil)
    assert code == 1 and body["written"] is True and body["verify"]["결과"] == "불일치"
    assert any(why in d for d in body["verify"]["다른 점"]) and why in capsys.readouterr().out


def test_rows_appended_by_another_batch_are_only_reported(monkeypatch, tmp_path, capsys):
    """동향 수집(collect.yml)은 동시 실행 제한의 묶음이 달라 그 사이 작업 로그를 덧붙일 수 있다."""
    def other(data):
        data[LOGS] += rows_to_values(TABS[LOGS], [{**log("T1", "추출", "통과"), "대상탭": "sys_시장동향"}])
    code, body, _, _ = run_on_grid(monkeypatch, tmp_path, [OK_B3], after_append=other)
    assert code == 0 and body["verify"]["결과"] == "일치" and "1행을 덧붙였습니다" in capsys.readouterr().out


def test_failed_write_can_be_run_again(monkeypatch, tmp_path):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, [OK_B3], fail=True)
    assert code == 1 and body["written"] is False and "503" in body["error"] and body["verify"]["결과"] == "불일치"
    assert backend.data == before
    again = Backend(backend.data)
    connect(monkeypatch, again)
    assert run(tmp_path, [OK_B3])[0] == 0 and again.appended == [1]


def test_header_different_from_schema_is_not_written(monkeypatch, tmp_path):
    grid = make_grid()
    grid[LOGS][0][3] = "탭"
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, grid=grid)
    assert code == 1 and "머리글" in body["error"] and backend.data == before


# ---------- 쓰지 않는 실행 ----------
def test_dry_run_does_not_write(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, "--dry-run")
    out = capsys.readouterr().out
    assert code == 0 and backend.appended == [] and backend.data == before
    assert body["mode"] == "dry_run" and body["written"] is False and len(body["plan"]["logs"]) == 4
    assert "확정할 급부 4개" in out and "대기 열 기록에 없음" in out and "--dry-run" in out


def test_snapshot_run_plans_without_the_sheet(monkeypatch, tmp_path, capsys):
    no_sheet(monkeypatch)
    snap = tmp_path / "snap"
    snap.mkdir()
    for name, rows in tables().items():
        (snap / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    code, body = run(tmp_path, GOOD, "--snapshot", str(snap))
    assert code == 0 and body["mode"] == "snapshot" and body["written"] is False and body["plan"]["stats"]["확정할 급부"] == 4
    assert "스냅샷으로 실행" in capsys.readouterr().out
    assert run(tmp_path, [{**OK_B3, "근거": ""}], "--snapshot", str(snap))[0] == 1
    (snap / f"{LOGS}.jsonl").unlink()
    assert run(tmp_path, GOOD, "--snapshot", str(snap))[0] == 2


def test_broken_files_exit_2(monkeypatch, tmp_path):
    no_sheet(monkeypatch)
    assert S.main(["--decisions", str(tmp_path / "없는파일.jsonl")]) == 2
    for text in ("", "{not json\n", "[1]\n", json.dumps({k: v for k, v in OK_B3.items() if k != "근거"}) + "\n",
                 json.dumps({**OK_B3, "열": "가"}) + "\n", json.dumps({**OK_B3, "확인한값": "가"}) + "\n",
                 json.dumps({**OK_B3, "근거": None}) + "\n",
                 '{"급부ID": "a", "확인한값": {"면책기간일수": 0, "면책기간일수": 90}, "근거": "1쪽", "결정일": "2026-12-31"}\n'):
        path = tmp_path / "broken.jsonl"
        path.write_text(text, encoding="utf-8")
        assert S.main(["--decisions", str(path)]) == 2, text
    assert len(S.load_confirms(write_file(tmp_path, GOOD, bom=True))) == 4


@pytest.mark.parametrize("missing", ["GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID"])
def test_missing_credentials_exit_1(monkeypatch, tmp_path, capsys, missing):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    monkeypatch.delenv(missing)
    assert S.main(["--decisions", str(write_file(tmp_path, GOOD))]) == 1 and "접속 정보" in capsys.readouterr().out


# ---------- 화면의 규칙, 다시 추출했을 때 ----------
def test_waiting_rule_is_the_same_as_the_screen_on_the_snapshot():
    snap = read_snapshot(ROOT / "data/snapshot")
    typed = {t: snap[t] for t in S.READ_TABS}
    mine, screen = S.screen_waiting(typed), Data(snap).pending_benefit
    assert mine.keys() == screen.keys()
    assert all(set(screen[b]) == set(cols) if cols is not None else "값" in screen[b] for b, cols in mine.items())


def test_confirmation_is_replaced_by_a_later_extraction(monkeypatch, tmp_path):
    """다시 추출하면 급부마다 새 판정 기록이 남아 그 결과가 적용된다. 다시 대기가 되면 같은 파일을 다시 실행해 확정한다."""
    code, _, backend, _ = run_on_grid(monkeypatch, tmp_path, [OK_B3])
    assert code == 0 and B3["급부ID"] not in on_screen(backend.data)
    # 확정 기록을 앞선 시각으로 옮기고 그 뒤에 다시 추출한 실행의 대기 기록을 넣는다
    backend.data[LOGS][-1][HL.index("실행일시")] = "2026-01-06T09:00:00+09:00"
    backend.data[LOGS] += rows_to_values(TABS[LOGS], [log(B3["급부ID"], run="2026-01-07T09:00:00+09:00", column="면책기간일수")])
    assert B3["급부ID"] in on_screen(backend.data)
    again = Backend(backend.data)
    connect(monkeypatch, again)
    code, _ = run(tmp_path, [OK_B3])
    assert code == 0 and again.appended == [1] and B3["급부ID"] not in on_screen(again.data)


# ---------- 워크플로 ----------
def test_workflow_matches_the_cell_fixes_workflow():
    yaml = pytest.importorskip("yaml")
    path = ROOT / ".github/workflows/apply-extract-confirms.yml"
    mine = yaml.safe_load(path.read_text(encoding="utf-8"))
    base = yaml.safe_load((ROOT / ".github/workflows/apply-cell-fixes.yml").read_text(encoding="utf-8"))
    assert mine["name"] == "추출 검수 대기 확정 반영"
    inputs = mine.get("on", mine.get(True))["workflow_dispatch"]["inputs"]      # yaml 1.1은 on을 True로 읽는다
    assert set(inputs) == {"decisions", "dry_run"} and inputs["dry_run"]["default"] is True
    assert mine["concurrency"] == base["concurrency"] and mine["permissions"] == {"contents": "read"}
    assert mine["jobs"]["apply"]["env"] == base["jobs"]["apply"]["env"]
    steps = mine["jobs"]["apply"]["steps"]
    script = next(s["run"] for s in steps if "apply_extract_confirms.py" in s.get("run", ""))
    assert '[ "$INPUT_DRY_RUN" != "false" ]' in script and "--dry-run" in script     # 정확히 false일 때만 쓴다
    assert [s["with"]["name"] for s in steps if "upload-artifact" in s.get("uses", "")] == ["extract-confirms-result"]
    text = path.read_text(encoding="utf-8")
    assert "echo" not in text and "set -x" not in text                              # 비밀값을 출력하지 않는다
