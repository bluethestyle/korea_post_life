"""시스템 탭과 표준담보 사전의 기존 행 일부 셀을 결정 파일에 따라 고치는 경로 (scripts/apply_cell_fixes.py).
상품, 특약, 급부 이름과 ID는 지어낸 것이다. 저장소의 스냅샷을 읽는 테스트는 "스냅샷으로 계획만" 절의 셋뿐이다.
시트는 sheets_io.MemoryBackend에 읽기 직전과 쓰기 직후의 훅을 붙여 흉내 낸다. 외부 접속은 없다."""
import copy
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from postlife import ids, sheets_io
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, rows_to_values

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("apply_cell_fixes", ROOT / "scripts/apply_cell_fixes.py")
S = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = S          # 스크립트의 dataclass가 모듈을 sys.modules에서 찾는다
_spec.loader.exec_module(S)

# 이 경로가 쓸 수 있는 탭과 열. 구현 상수와 따로 고정한다
EDITABLE = {"sys_급부": {"지급기준구분", "기준가입금액만원", "기준지급금액만원", "지급횟수제한", "면책기간일수", "감액개월1", "감액지급률1",
                       "감액개월2", "감액지급률2", "감액예외"},
            "sys_특약": {"최소가입금액만원", "최대가입금액만원", "가입단위만원"},
            "sys_상품종형": {"비교역할구분"}, "hum_표준담보사전": {"비교기준단위만원"}}
HB, HT, HV = (TABS[t].header for t in ("sys_급부", "sys_특약", "sys_상품종형"))


def brow(bid, name, limit=None):
    return {"급부ID": bid, "특약ID": "T1", "원시급부명": name, "급부역할": "주급부", "기준가입금액만원": 1000,
            "기준지급금액만원": 500, "지급기준구분": None, "지급횟수제한": limit, "면책기간일수": 0}


def trow(tid, name, low=None, high=None, unit=None):
    return {"특약ID": tid, "종형ID": "V1", "특약계보키": f"키{tid}", "담보구분": "선택특약", "원시특약명": name,
            "갱신여부": False, "최소가입금액만원": low, "최대가입금액만원": high, "가입단위만원": unit}


def vrow(vid, role, refund="해지환급금 있음"):
    return {"종형ID": vid, "개정판ID": "P1_2601", "모상품ID": "P1", "종형계보키": f"P1|일반심사|없음|비갱신|{vid}",
            "기관코드": "ORG", "공시상품코드": vid, "공시상품명": "상품 가나", "종형명": f"종형 {vid}",
            "비교역할구분": role, "심사유형": "일반심사", "간편고지약칭": "없음", "갱신유형": "비갱신",
            "환급유형": refund, "납입면제적용": True, "적용시작일": "2026-01-01", "공시목록URL": "https://example.invalid/list",
            "요약서해시": "abc" if refund else None}


BENEFITS = [brow("B1", "가나진단비", "최초 1회"), brow("B2", "다라입원비"), brow("B3", "마바수술비", "수술 1회당")]
RIDERS = [trow("T1", "가나특약"), trow("T2", "다라특약", 300, 3000, 100)]
VARIANTS = [vrow("V1", "관문전용"), vrow("V2", "관문전용", refund=None)]


def fix(tab, key, col, old, new, why="요약서 12쪽 지급 한도 요지"):
    return {"탭": tab, "키열": TABS[tab].key, "키값": key, "열": col, "기존값": old, "새값": new, "근거": why}


GOOD = [fix("sys_급부", "B1", "지급횟수제한", "최초 1회", "최초 1회, 재진단 주기 1년"),
        fix("sys_급부", "B2", "지급횟수제한", None, "1일당"),
        fix("sys_특약", "T1", "최소가입금액만원", None, 300),
        fix("sys_특약", "T1", "최대가입금액만원", "", 3000.0),
        fix("sys_특약", "T1", "가입단위만원", None, 0.5),
        fix("sys_상품종형", "V1", "비교역할구분", "관문전용", "직전개정시연")]


def make_grid():
    """sys_급부: B1(2행), B2(3행), 빈 행(4행), B3(5행), 시트에서 직접 친 값이 있는 관계없는 행(6행, 머리글 밖 메모).
    sys_특약: T1(2행), T2(3행). sys_상품종형: V1(2행), V2(3행). 담당자 탭과 작업 로그에도 한 행씩 둔다."""
    b = rows_to_values(TABS["sys_급부"], BENEFITS + [brow("B9", "관계없는급부", "연간 1회한")])
    b[3][HB.index("지급횟수제한")] = 46366          # 날짜처럼 저장된 셀(일련번호)
    b[3] += ["", "머리글 밖 메모"]
    benefit_tab = [list(HB)] + b[:2] + [[]] + b[2:]
    return {
        "sys_급부": benefit_tab,
        "sys_특약": [list(HT)] + rows_to_values(TABS["sys_특약"], RIDERS),
        "sys_상품종형": [list(HV)] + rows_to_values(TABS["sys_상품종형"], VARIANTS),
        "hum_담보매핑": [list(TABS["hum_담보매핑"].header), ["B1", "상품 가나", "가나특약", "가나진단비", "", "", "", "", "대기", ""]],
        "sys_작업로그": [list(TABS["sys_작업로그"].header)],
    }


TARGET = {("sys_급부", 2, HB.index("지급횟수제한") + 1), ("sys_급부", 3, HB.index("지급횟수제한") + 1),
          ("sys_특약", 2, HT.index("최소가입금액만원") + 1), ("sys_특약", 2, HT.index("최대가입금액만원") + 1),
          ("sys_특약", 2, HT.index("가입단위만원") + 1), ("sys_상품종형", 2, HV.index("비교역할구분") + 1)}


class Backend(MemoryBackend):
    """MemoryBackend에 훅을 붙인다. before_read[n]: n번째(1부터) get_ranges 직전에 data를 고치는 함수. after_update: 쓰기
    직후에 data를 고치는 함수. fail_update: 쓰기 요청에서 낼 예외. overwrite, append, get이 오면 테스트가 실패한다."""

    def __init__(self, data, before_read=None, after_update=None, fail_update=None):
        super().__init__(data)
        self.before_read = before_read or {}
        self.after_update = after_update
        self.fail_update = fail_update
        self.reads = 0
        self.updates = []

    def get_ranges(self, ranges):
        self.reads += 1
        if self.reads in self.before_read:
            self.before_read[self.reads](self.data)
        return super().get_ranges(ranges)

    def update_ranges(self, data):
        if self.fail_update:
            self.calls.append(("update_ranges", "실패"))
            raise self.fail_update
        out = super().update_ranges(data)
        self.updates.append([rng for rng, _ in data])
        if self.after_update:
            self.after_update(self.data)
        return out

    def get(self, tabs):
        raise AssertionError("탭 단위 get을 쓰지 않는다")

    def overwrite(self, tab, values):
        raise AssertionError(f"탭 전체를 다시 쓰면 안 된다: {tab}")

    def append(self, tab, values):
        raise AssertionError(f"행을 덧붙이면 안 된다: {tab}")


def cells(grid):
    """(탭, 행, 열) → (자료형, 값). 빈 셀은 뺀다."""
    return {(t, r, c): (type(v), v) for t, rows in grid.items() for r, line in enumerate(rows, 1)
            for c, v in enumerate(line, 1) if v != ""}


def changed_cells(before, after):
    a, b = cells(before), cells(after)
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def connect(monkeypatch, backend):
    for key in S.CREDENTIALS:      # 스프레드시트 ID는 출력에서 가려지므로 다른 글자와 겹치지 않는 값으로 둔다
        monkeypatch.setenv(key, "SHEET-ID-FOR-TESTS" if key == "SPREADSHEET_ID" else "test")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(lambda cls: backend))


def no_sheet(monkeypatch):
    """시트에 접속하면 실패하게 한다."""
    def refuse(cls):
        raise AssertionError("시트에 접속하면 안 됩니다")
    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(refuse))


def write_fixes(tmp_path, lines, name="fixes", bom=False):
    path = tmp_path / f"{name}.jsonl"
    text = "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lines)
    path.write_text(("﻿" if bom else "") + text, encoding="utf-8")
    return path


def run(tmp_path, lines, *extra):
    result = tmp_path / "result.json"
    code = S.main(["--decisions", str(write_fixes(tmp_path, lines)), "--result", str(result), *extra])
    return code, json.loads(result.read_text(encoding="utf-8")) if result.exists() else None


def run_on_grid(monkeypatch, tmp_path, lines, *extra, **hooks):
    grid = make_grid()
    backend = Backend(grid, **hooks)
    before = copy.deepcopy(backend.data)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, lines, *extra)
    return code, body, backend, before


def only_error(monkeypatch, tmp_path, lines):
    """시트에 아무것도 쓰지 않고 오류 하나로 끝나는지 보고 그 이유를 반환한다."""
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines)
    assert code == 1 and backend.updates == [] and backend.data == before, body
    assert body["written"] is False and body["plan"]["stats"]["오류"] == 1 and body["plan"]["stats"]["바꿀 셀"] == 0
    return body["plan"]["errors"][0]["이유"]


# ---------- 허용 탭과 열 ----------
def test_editable_tabs_and_columns_are_the_fixed_list():
    assert {t: set(c) for t, c in S.EDITABLE.items()} == EDITABLE


def test_id_columns_and_id_sources_are_never_editable():
    for tab, cols in S.EDITABLE.items():
        assert TABS[tab].key not in cols and not set(cols) & set(S.ID_SOURCES[tab])
    # ids.py가 ID를 만들 때 쓰는 열이 ID_SOURCES에 있다: 그 열의 값이 바뀌면 다른 ID가 나온다
    assert ids.benefit_id("T1", "가나진단비") != ids.benefit_id("T1", "가나입원비")
    assert {"급부ID", "특약ID", "원시급부명"} <= set(S.ID_SOURCES["sys_급부"])
    assert ids.rider_id("V1", "가나특약") != ids.rider_id("V1", "다라특약")
    assert {"특약ID", "종형ID", "특약계보키", "원시특약명"} <= set(S.ID_SOURCES["sys_특약"])
    assert ids.variant_id("ORG", "C1", "1종") != ids.variant_id("ORG", "C1", "2종")
    assert {"종형ID", "기관코드", "공시상품코드", "종형명", "개정판ID", "모상품ID", "종형계보키"} <= set(S.ID_SOURCES["sys_상품종형"])


@pytest.mark.parametrize("tab", ["hum_담보매핑", "hum_기준값", "hum_표준질병군", "sys_작업로그", "sys_가입조건", "없는탭"])
def test_tab_not_in_the_list_is_rejected(monkeypatch, tmp_path, tab):
    line = {**fix("sys_급부", "B1", "지급횟수제한", "최초 1회", "연간 1회"), "탭": tab}
    assert "고칠 수 없는 탭" in only_error(monkeypatch, tmp_path, [line])


@pytest.mark.parametrize("tab, key, col, old, new", [
    ("sys_급부", "B1", "급부ID", "B1", "B1X"),
    ("sys_급부", "B1", "원시급부명", "가나진단비", "가나 진단비"),
    ("sys_급부", "B1", "특약ID", "T1", "T2"),
    ("sys_특약", "T1", "원시특약명", "가나특약", "가나특약 2"),
    ("sys_특약", "T1", "특약계보키", "키T1", "키"),
    ("sys_상품종형", "V1", "종형명", "종형 V1", "종형"),
    ("sys_상품종형", "V1", "공시상품코드", "V1", "V9"),
])
def test_id_columns_and_their_sources_are_rejected(monkeypatch, tmp_path, tab, key, col, old, new):
    assert "ID 열이나 ID의 재료" in only_error(monkeypatch, tmp_path, [fix(tab, key, col, old, new)])


@pytest.mark.parametrize("tab, key, col, old, new", [
    ("sys_급부", "B1", "급부역할", "주급부", "부수급부"),
    ("sys_급부", "B1", "근거문서쪽수", None, 12),
    ("sys_특약", "T1", "합산한도기준키", None, "K"),
    ("sys_상품종형", "V1", "공시상품명", "상품 가나", "상품 다라"),
])
def test_columns_not_in_the_list_are_rejected(monkeypatch, tmp_path, tab, key, col, old, new):
    assert "고칠 수 없는 열" in only_error(monkeypatch, tmp_path, [fix(tab, key, col, old, new)])


def test_key_column_must_be_the_tab_key(monkeypatch, tmp_path):
    line = {**fix("sys_급부", "B1", "지급횟수제한", "최초 1회", "연간 1회"), "키열": "원시급부명"}
    assert "키열은 급부ID" in only_error(monkeypatch, tmp_path, [line])


# ---------- 시트에 쓰는 실행 ----------
def test_writes_only_target_cells_in_several_tabs_and_keeps_every_other_cell(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 0, out
    # 탭 셋의 계획 읽기, 쓰기 직전 다시 읽기, 주소 대조(탭마다 행 범위), 쓰기 한 번, 확인(탭마다 행 범위)
    assert [c[0] for c in backend.calls] == ["get_ranges"] * 9 + ["update_ranges"] + ["get_ranges"] * 3
    assert len(backend.updates) == 1 and len(backend.updates[0]) == 6          # 탭이 셋이어도 요청 하나
    row_reads = [c[1] for c in backend.calls if c[0] == "get_ranges" and "!A" in c[1]]
    assert row_reads[:3] == ["'sys_급부'!A2:P2,'sys_급부'!A3:P3", "'sys_특약'!A2:K2", "'sys_상품종형'!A2:AB2"]

    # 쓰기 전후 모든 탭 전체 비교: 바뀐 셀은 대상 셀뿐이고 다른 행, 다른 열, 머리글 밖 메모, 담당자 탭, 작업 로그는 그대로다
    assert changed_cells(before, backend.data) == TARGET
    g = backend.data
    assert g["sys_급부"][1][HB.index("지급횟수제한")] == "최초 1회, 재진단 주기 1년"
    assert g["sys_급부"][2][HB.index("지급횟수제한")] == "1일당"
    assert g["sys_급부"][3] == [] and g["sys_급부"][5][-1] == "머리글 밖 메모"
    assert g["sys_급부"][5][HB.index("지급횟수제한")] == 46366
    t1 = g["sys_특약"][1]
    # 숫자 열은 숫자로 쓴다. 정수인 실수(3000.0)는 정수로 쓴다(Sheets API가 정수로 돌려주므로 확인에서 자료형이 같다)
    assert [type(t1[HT.index(c)]) for c in ("최소가입금액만원", "최대가입금액만원", "가입단위만원")] == [int, int, float]
    assert [t1[HT.index(c)] for c in ("최소가입금액만원", "최대가입금액만원", "가입단위만원")] == [300, 3000, 0.5]
    assert g["sys_상품종형"][1][HV.index("비교역할구분")] == "직전개정시연"
    assert g["hum_담보매핑"] == before["hum_담보매핑"] and g["sys_작업로그"] == before["sys_작업로그"]

    assert body["mode"] == "write" and body["written"] is True and body["stage"] == "끝" and body["exit_code"] == 0
    assert body["plan"]["stats"] == {"바꿀 셀": 6, "이미 반영됨": 0, "오류": 0}
    assert [c["시트행"] for c in body["plan"]["changes"]] == [2, 3, 2, 2, 2, 2]
    assert body["plan"]["changes"][0]["근거"] == "요약서 12쪽 지급 한도 요지"
    assert len(body["cells"]) == 6 and body["verify"] == {"결과": "일치", "다른 셀": []}
    assert body["response"]["totalUpdatedCells"] == 6
    assert body["address_check"] == {"결과": "일치", "건수": 4, "불일치": 0, "행": [
        {"탭": "sys_급부", "시트행": 2, "키값": "B1", "결과": "일치", "다른 항목": []},
        {"탭": "sys_급부", "시트행": 3, "키값": "B2", "결과": "일치", "다른 항목": []},
        {"탭": "sys_특약", "시트행": 2, "키값": "T1", "결과": "일치", "다른 항목": []},
        {"탭": "sys_상품종형", "시트행": 2, "키값": "V1", "결과": "일치", "다른 항목": []}]}
    assert "바꿀 셀 6개, 이미 반영됨 0개, 오류 0개" in out
    assert "- sys_급부 시트 3행 B2 지급횟수제한: 빈 값 → '1일당'" in out
    assert "주소 대조 4건 모두 일치" in out and out.index("주소 대조 4건") < out.index("시트에 씀")
    assert "다시 읽어 확인함" in out

    # 다시 실행하면 모두 이미 반영됨이고 쓰지 않는다
    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and second.updates == [] and body["written"] is False
    assert body["plan"]["stats"] == {"바꿀 셀": 0, "이미 반영됨": 6, "오류": 0}


def test_dry_run_reads_and_checks_addresses_but_does_not_write(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, "--dry-run")
    out = capsys.readouterr().out
    assert code == 0 and backend.updates == [] and backend.data == before
    assert [c[0] for c in backend.calls] == ["get_ranges"] * 6                 # 탭 셋 읽기와 주소 대조 셋
    assert "- 주소 대조: sys_급부 시트 2행의 키가 일치함(B1, 고칠 셀이 탭 전체 읽기와 같음)" in out
    assert out.rstrip().splitlines()[-2] == "주소 대조 4건 모두 일치"
    assert out.rstrip().splitlines()[-1] == "시트에 쓰지 않았습니다 (--dry-run)."
    assert "- sys_특약 시트 2행 T1 최대가입금액만원: 빈 값 → 3000" in out
    assert body["mode"] == "dry_run" and body["written"] is False and body["cells"] == []
    assert body["plan"]["stats"] == {"바꿀 셀": 6, "이미 반영됨": 0, "오류": 0}


def test_old_value_different_from_the_sheet_writes_nothing(monkeypatch, tmp_path, capsys):
    lines = GOOD + [fix("sys_급부", "B3", "지급횟수제한", "수술 1회당 아님", "연간 3회")]
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines)
    out = capsys.readouterr().out
    assert code == 1 and backend.updates == [] and backend.data == before      # 맞는 결정이 있어도 아무것도 쓰지 않는다
    assert body["plan"]["stats"] == {"바꿀 셀": 6, "이미 반영됨": 0, "오류": 1}
    err = body["plan"]["errors"][0]
    assert (err["행"], err["키값"], err["열"]) == (7, "B3", "지급횟수제한")
    assert "지금 값 '수술 1회당', 기존값 '수술 1회당 아님'" in err["이유"]
    assert "아무 셀도 쓰지 않았습니다" in out


def test_cells_already_at_the_new_value_are_skipped(monkeypatch, tmp_path):
    lines = [fix("sys_특약", "T2", "최소가입금액만원", None, 300),             # 이미 300
             fix("sys_급부", "B2", "지급횟수제한", None, "1일당")]
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines)
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 1, "이미 반영됨": 1, "오류": 0}
    assert body["plan"]["skipped"][0]["키값"] == "T2" and body["plan"]["skipped"][0]["값"] == 300
    assert changed_cells(before, backend.data) == {("sys_급부", 3, HB.index("지급횟수제한") + 1)}


def test_old_and_new_value_must_differ(monkeypatch, tmp_path):
    assert "기존값과 새값이 같습니다" in only_error(
        monkeypatch, tmp_path, [fix("sys_특약", "T2", "최대가입금액만원", 3000, 3000.0)])


def test_missing_key(monkeypatch, tmp_path):
    assert "키값이 sys_급부에 없습니다" in only_error(
        monkeypatch, tmp_path, [fix("sys_급부", "B404", "지급횟수제한", None, "1회")])


def test_key_repeated_in_the_sheet_is_an_error_and_unrelated_repeats_are_counted(monkeypatch, tmp_path, capsys):
    grid = make_grid()
    grid["sys_급부"].append(list(grid["sys_급부"][2]))          # B2가 7행에 한 번 더
    grid["sys_특약"] += [list(grid["sys_특약"][2]), list(grid["sys_특약"][2])]    # 결정과 관계없는 T2가 세 번
    backend = Backend(grid)
    before = copy.deepcopy(backend.data)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, [GOOD[1], GOOD[2]])
    assert code == 1 and backend.updates == [] and backend.data == before
    assert [e["키값"] for e in body["plan"]["errors"]] == ["B2"]
    assert "2번 있습니다(시트 3행, 시트 7행)" in body["plan"]["errors"][0]["이유"]
    assert body["plan"]["unrelated_repeats"]["sys_특약"] == {"키값": 1, "행": 3}
    assert "결정과 관계없는 sys_특약 키 중복: 키값 1개, 행 3개" in capsys.readouterr().out


def test_same_cell_twice_in_the_file_is_an_error(monkeypatch, tmp_path):
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [GOOD[0], {**GOOD[0], "새값": "연간 1회"}])
    assert code == 1 and backend.updates == []
    assert "두 번 나옵니다(1행과 2행)" in body["plan"]["errors"][0]["이유"]


# ---------- 값의 자료형과 형식 검사 ----------
def test_numbers_and_empty_values_are_written_with_the_column_type(monkeypatch, tmp_path):
    grid = make_grid()
    grid["sys_특약"][2][HT.index("최소가입금액만원")] = 300.0       # 시트에 실수로 저장된 300: 기존값 300과 같다
    backend = Backend(grid)
    connect(monkeypatch, backend)
    lines = [fix("sys_특약", "T2", "최소가입금액만원", 300, 500),
             fix("sys_특약", "T2", "가입단위만원", 100, None),            # 비우기
             fix("sys_급부", "B3", "지급횟수제한", "수술 1회당", "")]      # 문자열 열 비우기
    code, body = run(tmp_path, lines)
    assert code == 0 and body["verify"]["결과"] == "일치"
    t2 = backend.data["sys_특약"][2]
    assert type(t2[HT.index("최소가입금액만원")]) is int and t2[HT.index("최소가입금액만원")] == 500
    assert t2[HT.index("가입단위만원")] == "" and backend.data["sys_급부"][4][HB.index("지급횟수제한")] == ""
    assert [c["값"] for c in body["cells"]] == [500, "", ""]


@pytest.mark.parametrize("tab, key, col, old, new, why", [
    ("sys_특약", "T1", "최대가입금액만원", None, "3000", "JSON 숫자로 적습니다"),
    ("sys_특약", "T1", "최대가입금액만원", "", float("inf"), "유한한 숫자가 아닙니다"),
    ("sys_급부", "B1", "지급횟수제한", "최초 1회", 1, "문자열로 적습니다"),
    ("sys_급부", "B1", "지급횟수제한", "최초 1회", " 연간 1회", "앞뒤에 공백"),
    ("sys_특약", "T2", "최소가입금액만원", "300", 500, "JSON 숫자로 적습니다"),      # 기존값도 열 자료형으로
])
def test_values_with_the_wrong_type_are_rejected(monkeypatch, tmp_path, tab, key, col, old, new, why):
    assert why in only_error(monkeypatch, tmp_path, [fix(tab, key, col, old, new)])


def test_string_cell_on_the_sheet_does_not_match_a_number(monkeypatch, tmp_path):
    """시트의 숫자 열에 문자열 "300"이 들어 있으면 기존값 300과 다른 값이다(자료형까지 본다)."""
    grid = make_grid()
    grid["sys_특약"][2][HT.index("최소가입금액만원")] = "300"
    backend = Backend(grid)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, [fix("sys_특약", "T2", "최소가입금액만원", 300, 500)])
    assert code == 1 and backend.updates == [] and "지금 값 '300', 기존값 300" in body["plan"]["errors"][0]["이유"]


@pytest.mark.parametrize("line, why", [
    (fix("sys_상품종형", "V1", "비교역할구분", "관문전용", "인수기준"), "허용값이 아님: 비교역할구분='인수기준'"),
    (fix("sys_상품종형", "V1", "비교역할구분", "관문전용", None), "필수 열이 비어 있음: 비교역할구분"),
    (fix("sys_상품종형", "V2", "비교역할구분", "관문전용", "정밀비교"), "정밀비교 종형인데 환급유형"),
    (fix("sys_특약", "T1", "가입단위만원", None, 0), "가입단위만원이 0 이하"),
])
def test_values_failing_the_format_check_are_rejected(monkeypatch, tmp_path, line, why):
    reason = only_error(monkeypatch, tmp_path, [line])
    assert "형식 검사에 걸립니다" in reason and why in reason


def test_several_cells_of_one_row_are_checked_together(monkeypatch, tmp_path):
    """같은 행의 셀 하나가 형식 검사에 걸리면 그 행의 셀은 모두 오류로 세고 아무것도 쓰지 않는다."""
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, [
        fix("sys_특약", "T1", "최소가입금액만원", None, 300), fix("sys_특약", "T1", "가입단위만원", None, -1)])
    assert code == 1 and backend.updates == [] and backend.data == before
    assert [e["열"] for e in body["plan"]["errors"]] == ["최소가입금액만원", "가입단위만원"]


# ---------- 급부의 지급 기준, 금액, 면책기간, 감액 ----------
def bfix(col, old, new, key="B1"):
    return fix("sys_급부", key, col, old, new)


def benefit_cells(backend, line_no, *cols):
    return [backend.data["sys_급부"][line_no - 1][HB.index(c)] for c in cols]


def test_benefit_value_columns_are_written_with_the_column_type(monkeypatch, tmp_path):
    lines = [bfix("기준가입금액만원", 1000, 2000), bfix("기준지급금액만원", 500, 0.5), bfix("면책기간일수", 0, 90.0),
             bfix("감액개월1", None, 6), bfix("감액지급률1", None, 0.25), bfix("감액개월2", None, 12), bfix("감액지급률2", None, 0.5),
             bfix("감액예외", None, "갱신계약은 감액 없음"), bfix("지급기준구분", None, "금액", key="B2")]
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines)
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 9, "이미 반영됨": 0, "오류": 0} and body["verify"]["결과"] == "일치"
    got = benefit_cells(backend, 2, *(x["열"] for x in lines[:8]))
    assert got == [2000, 0.5, 90, 6, 0.25, 12, 0.5, "갱신계약은 감액 없음"] and type(got[2]) is int
    assert changed_cells(before, backend.data) == {("sys_급부", 2 if x["키값"] == "B1" else 3, HB.index(x["열"]) + 1) for x in lines}
    # 급부ID와 매핑, 작업 로그(검수 대기 상태의 근거)는 그대로다
    assert [r[0] for r in backend.data["sys_급부"] if r] == [r[0] for r in before["sys_급부"] if r]
    assert backend.data["hum_담보매핑"] == before["hum_담보매핑"] and backend.data["sys_작업로그"] == before["sys_작업로그"]
    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, lines)
    assert code == 0 and second.updates == [] and body["plan"]["stats"] == {"바꿀 셀": 0, "이미 반영됨": 9, "오류": 0}


@pytest.mark.parametrize("basis", ["차등지급", "분할지급"])
def test_basis_without_an_amount_is_changed_together_with_both_amounts(monkeypatch, tmp_path, basis):
    lines = [bfix("지급기준구분", None, basis), bfix("기준가입금액만원", 1000, None), bfix("기준지급금액만원", 500, "")]
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, lines)
    assert code == 0 and body["plan"]["stats"]["바꿀 셀"] == 3
    assert benefit_cells(backend, 2, "지급기준구분", "기준가입금액만원", "기준지급금액만원") == [basis, "", ""]
    # 앞서 일부만 반영된 시트에서도 나머지 셀을 함께 바꾼 행으로 본다
    grid = make_grid()
    grid["sys_급부"][1][HB.index("기준가입금액만원")] = ""
    second = Backend(grid)
    connect(monkeypatch, second)
    code, body = run(tmp_path, lines)
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 2, "이미 반영됨": 1, "오류": 0}


@pytest.mark.parametrize("lines, why", [
    ([bfix("지급기준구분", None, "정액")], "허용값이 아님: 지급기준구분"),
    ([bfix("지급기준구분", None, "차등지급")], "차등지급인데 기준가입금액만원이 있음"),
    ([bfix("지급기준구분", None, "차등지급"), bfix("기준가입금액만원", 1000, None)], "차등지급인데 기준지급금액만원이 있음"),
    ([bfix("기준지급금액만원", 500, None)], "기준지급금액만원이 비어 있음"),
    ([bfix("기준지급금액만원", 500, 0)], "기준지급금액만원이 0 이하"),
    ([bfix("면책기간일수", 0, -1)], "면책기간일수가 음수"),
    ([bfix("면책기간일수", 0, None)], "필수 열이 비어 있음: 면책기간일수"),
    ([bfix("감액개월1", None, 12)], "함께 있어야 함"),
    ([bfix("감액개월1", None, 0), bfix("감액지급률1", None, 0.5)], "감액개월1은 1 이상이어야 함"),
    ([bfix("감액개월1", None, 12), bfix("감액지급률1", None, 50)], "0과 1 사이"),
    ([bfix("감액개월1", None, 12), bfix("감액지급률1", None, 1)], "0과 1 사이"),
    ([bfix("감액개월1", None, 12), bfix("감액지급률1", None, 0)], "0과 1 사이"),
    ([bfix("감액개월2", None, 12), bfix("감액지급률2", None, 0.5)], "감액개월1이 비어 있음"),
    ([bfix("감액개월1", None, 12), bfix("감액지급률1", None, 0.5), bfix("감액개월2", None, 6), bfix("감액지급률2", None, 0.5)],
     "감액개월2(6)는 감액개월1(12)보다 커야 함"),
    ([bfix("감액예외", None, "갱신계약은 감액 없음")], "감액예외가 있는데 감액개월1이 비어 있음"),
])
def test_benefit_values_out_of_range_write_nothing(monkeypatch, tmp_path, lines, why):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, lines + [bfix("지급횟수제한", None, "1일당", key="B2")])
    assert code == 1 and backend.updates == [] and backend.data == before
    assert len(body["plan"]["errors"]) == len(lines)                       # 한 행의 셀은 모두 오류로 센다
    assert all("형식 검사에 걸립니다" in e["이유"] and why in e["이유"] for e in body["plan"]["errors"])


@pytest.mark.parametrize("line, why", [
    (bfix("면책기간일수", 0, 90.5), "정수로 적습니다"),
    (bfix("감액개월1", None, "12"), "JSON 숫자로 적습니다"),
    (bfix("감액예외", None, 0), "문자열로 적습니다"),
    (bfix("면책기간일수", 30, 90), "지금 값이 기존값과 다릅니다: 지금 값 0, 기존값 30"),
    (bfix("지급기준구분", "가입금액비율", "금액"), "지금 값이 기존값과 다릅니다"),
])
def test_benefit_value_type_and_old_value_errors(monkeypatch, tmp_path, line, why):
    assert why in only_error(monkeypatch, tmp_path, [line])


def test_reduction_is_cleared_together_with_its_exception(monkeypatch, tmp_path):
    grid = make_grid()
    for col, value in (("감액개월1", 12), ("감액지급률1", 0.5), ("감액예외", "일부 암만 감액")):
        grid["sys_급부"][1][HB.index(col)] = value
    clear = [bfix("감액개월1", 12, None), bfix("감액지급률1", 0.5, None), bfix("감액예외", "일부 암만 감액", None)]
    backend = Backend(copy.deepcopy(grid))
    connect(monkeypatch, backend)
    code, body = run(tmp_path, clear[:2])                                  # 감액예외만 남기면 멈춘다
    assert code == 1 and backend.updates == [] and "감액예외가 있는데" in body["plan"]["errors"][0]["이유"]
    code, body = run(tmp_path, clear)
    assert code == 0 and benefit_cells(backend, 2, "감액개월1", "감액지급률1", "감액예외") == ["", "", ""]


def test_repository_benefits_have_no_reduction_problem():
    """도구가 더 보는 감액 규칙에 저장소의 주간 마감 자료가 걸리지 않는다(정상 행의 수정을 막지 않는다)."""
    rows = [json.loads(x) for x in (ROOT / "data/snapshot/sys_급부.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    assert rows and [r["급부ID"] for r in rows if S.reduction_problems("sys_급부", r)] == []


# ---------- 주소 대조, 다시 읽기, 쓴 뒤 확인 ----------
def insert_top_row(g):
    g["sys_급부"].insert(1, rows_to_values(TABS["sys_급부"], [brow("B0", "새 급부")])[0])


@pytest.mark.parametrize("mode, read_no", [([], 3), (["--dry-run"], 2)])
def test_address_check_catches_rows_shifted_after_the_read(monkeypatch, tmp_path, capsys, mode, read_no):
    """탭 전체를 읽은 뒤 맨 위에 행이 들어와 대상 행이 한 행씩 밀렸다. 행 번호로 따로 읽으면 키가 달라 쓰지 않는다."""
    lines = [GOOD[0], GOOD[1]]
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, lines, *mode, before_read={read_no: insert_top_row})
    out = capsys.readouterr().out
    assert code == 1 and backend.updates == [] and backend.reads == read_no
    check = body["address_check"]
    assert check["결과"] == "불일치" and check["건수"] == 2 and check["불일치"] == 2
    assert check["행"][0]["다른 항목"][0] == {"열": "급부ID", "기대값": "B1", "읽은 값": "B0"}
    assert body["stage"] == "주소 대조" and body["written"] is False
    assert "- 주소 대조: sys_급부 시트 2행이 결정 B1의 행과 다름: 급부ID 기대값 'B1', 읽은 값 'B0'" in out
    assert "주소 대조 2건 가운데 불일치 2건" in out


def test_rows_shifted_between_plan_and_rereading_are_found_again(monkeypatch, tmp_path):
    """계획한 뒤(쓰기 직전 다시 읽기 전에) 행이 밀리면 다시 읽기로 행 번호를 새로 찾아 맞는 행에 쓴다."""
    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [GOOD[0], GOOD[1]], before_read={2: insert_top_row})
    assert code == 0 and body["verify"]["결과"] == "일치"
    g = backend.data["sys_급부"]
    assert g[1][0] == "B0" and g[1][HB.index("지급횟수제한")] == ""
    assert g[2][0] == "B1" and g[2][HB.index("지급횟수제한")] == "최초 1회, 재진단 주기 1년"
    assert [c["시트행"] for c in body["cells"]] == [3, 4]


def test_target_changed_between_reads_is_not_written(monkeypatch, tmp_path, capsys):
    def edit(g):
        g["sys_급부"][1][HB.index("지급횟수제한")] = "담당자가 고친 값"

    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, [GOOD[0]], before_read={2: edit})
    assert code == 1 and backend.updates == [] and body["stage"] == "쓰기 직전 다시 읽기"
    assert "쓰기 직전에 다시 읽은 시트에서 걸리는 결정" in capsys.readouterr().out


def test_address_check_compares_types_too(monkeypatch, tmp_path):
    """탭 전체 읽기에서 문자열이던 대상 셀이 주소 대조 읽기에서 같은 글자의 숫자면 불일치다."""
    grid = make_grid()
    grid["sys_급부"][1][HB.index("지급횟수제한")] = "1"
    backend = Backend(grid, before_read={3: lambda g: g["sys_급부"][1].__setitem__(HB.index("지급횟수제한"), 1)})
    connect(monkeypatch, backend)
    code, body = run(tmp_path, [fix("sys_급부", "B1", "지급횟수제한", "1", "연간 1회")])
    assert code == 1 and backend.updates == []
    assert body["address_check"]["행"][0]["다른 항목"] == [{"열": "지급횟수제한", "기대값": "1", "읽은 값": 1}]


def test_verify_after_write_reports_cells_read_back_differently(monkeypatch, tmp_path, capsys):
    def tamper(g):                             # 쓰기 직후 다른 사람이 고쳤고, 숫자 셀이 문자열로 읽힌다
        g["sys_급부"][2][HB.index("지급횟수제한")] = "다른 값"
        g["sys_특약"][1][HT.index("최소가입금액만원")] = "300"

    code, body, backend, _ = run_on_grid(monkeypatch, tmp_path, GOOD, after_update=tamper)
    out = capsys.readouterr().out
    assert code == 1 and body["written"] is True and body["verify"]["결과"] == "불일치"
    assert body["verify"]["다른 셀"] == [
        {"탭": "sys_급부", "시트행": 3, "키값": "B2", "열": "지급횟수제한", "기대값": "1일당", "읽은 값": "다른 값"},
        {"탭": "sys_특약", "시트행": 2, "키값": "T1", "열": "최소가입금액만원", "기대값": 300, "읽은 값": "300"}]
    assert "- sys_특약 시트 2행 T1 최소가입금액만원: 기대값 300, 읽은 값 '300'" in out


def test_verify_after_write_catches_a_row_shift(monkeypatch, tmp_path):
    code, body, _, _ = run_on_grid(monkeypatch, tmp_path, [GOOD[0]], after_update=insert_top_row)
    assert code == 1 and body["verify"]["다른 셀"][0]["열"] == "급부ID"


def test_failed_write_request_exits_1_and_leaves_a_result(monkeypatch, tmp_path, capsys):
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, GOOD, fail_update=RuntimeError("Sheets API 400: 거부"))
    assert code == 1 and backend.data == before
    assert body["written"] is False and body["stage"] == "쓰기 실패 뒤 확인" and "Sheets API 400" in body["error"]
    assert len(body["cells"]) == 6 and body["verify"]["결과"] == "불일치"       # 다시 읽으니 대상 셀이 그대로다
    assert "쓰기 요청이 실패했습니다" in capsys.readouterr().out


@pytest.mark.parametrize("change", ["rename", "swap"])
def test_header_different_from_schema_is_not_written(monkeypatch, tmp_path, change):
    grid = make_grid()
    header = grid["sys_특약"][0]
    if change == "rename":
        header[HT.index("가입단위만원")] = "가입단위"
    else:
        i, j = HT.index("최소가입금액만원"), HT.index("최대가입금액만원")
        header[i], header[j] = header[j], header[i]
    backend = Backend(grid)
    before = copy.deepcopy(backend.data)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and backend.updates == [] and backend.data == before
    assert "머리글이 스키마와 다릅니다" in body["error"] and body["written"] is False


def test_spreadsheet_id_is_redacted_from_output_and_result(monkeypatch, tmp_path, capsys):
    """접속 예외의 문구에 스프레드시트 ID가 들어 있어도 출력과 결과 JSON(Actions 아티팩트)에는 남지 않는다."""
    connect(monkeypatch, Backend(make_grid()))
    sid = "SHEET-ID-FOR-TESTS"

    def boom(cls):
        raise ConnectionError(f"Max retries exceeded with url: /v4/spreadsheets/{sid}/values:batchGet")

    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(boom))
    code, body = run(tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 1 and "***" in body["error"] and "ConnectionError" in body["error"]
    assert sid not in out and sid not in json.dumps(body, ensure_ascii=False)
    assert all(sid not in f.read_text(encoding="utf-8") for f in tmp_path.rglob("*.json"))


def test_no_work_log_and_no_whole_tab_write():
    source = (ROOT / "scripts/apply_cell_fixes.py").read_text(encoding="utf-8")
    for word in ("WorkLog", "worklog", "write_tab", "overwrite", "replace_variants", ".append(\"sys_작업로그\""):
        assert word not in source
    # 담당자 탭은 표준담보 사전의 비교기준단위만원 하나뿐이다
    assert "sys_작업로그" not in S.EDITABLE and [t for t in S.EDITABLE if t.startswith("hum_")] == ["hum_표준담보사전"]


# ---------- 결정 파일과 실행 조건의 종료 코드 ----------
def test_missing_empty_and_broken_files_exit_2(monkeypatch, tmp_path):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    assert S.main(["--decisions", str(tmp_path / "없는파일.jsonl")]) == 2
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert S.main(["--decisions", str(empty)]) == 2
    short = write_fixes(tmp_path, [{"탭": "sys_급부", "키값": "B1"}], "short")
    assert S.main(["--decisions", str(short)]) == 2
    broken = tmp_path / "broken.jsonl"
    broken.write_text("{not json\n", encoding="utf-8")
    assert S.main(["--decisions", str(broken)]) == 2
    for bad in ({**GOOD[0], "새값": True}, {**GOOD[0], "새값": ["a"]}, {**GOOD[0], "근거": None}, {**GOOD[0], "키값": 1}):
        with pytest.raises(ValueError):
            S.load_fixes(write_fixes(tmp_path, [bad], "typed"))


def test_file_with_bom_is_read(tmp_path):
    path = write_fixes(tmp_path, GOOD, bom=True)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert [d["키값"] for d in S.load_fixes(path)] == ["B1", "B2", "T1", "T1", "T1", "V1"]


def test_empty_reason_is_an_error(monkeypatch, tmp_path):
    assert "근거가 비어" in only_error(monkeypatch, tmp_path, [{**GOOD[0], "근거": " "}])


@pytest.mark.parametrize("missing", ["GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID"])
def test_missing_credentials_exit_1(monkeypatch, tmp_path, capsys, missing):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    monkeypatch.delenv(missing)
    path = write_fixes(tmp_path, GOOD)
    assert S.main(["--decisions", str(path)]) == 1
    assert S.main(["--decisions", str(path), "--dry-run"]) == 1
    assert "접속 정보" in capsys.readouterr().out


# ---------- 표준담보 사전의 비교 단위 ----------
DICT, UNIT = "hum_표준담보사전", "비교기준단위만원"
HD = TABS[DICT].header


def drow(sid, kind, unit):
    return {"표준담보ID": sid, "보장대분류": "공통보장", "보장중분류": "가나", "표준담보명": f"담보 {sid}", "급부유형": kind,
            UNIT: unit, "사용여부": True}


def unit_fix(sid, old, new, col=UNIT):
    return fix(DICT, sid, col, old, new, "사용자 결정. 비교 단위 재계산")


def run_on_dictionary(monkeypatch, tmp_path, lines, *extra):
    """사전 탭은 시트에서 읽은 것처럼 정수 셀(1000)로 둔다. D1(2행) 진단 10, D2(3행) 수술 100, D3(4행) 검사 1, D4(5행) 치료 10."""
    grid = make_grid()
    grid[DICT] = [list(HD)] + rows_to_values(TABS[DICT], [drow("D1", "진단", 10), drow("D2", "수술", 100), drow("D3", "검사", 1),
                                                          drow("D4", "치료", 10)])
    backend = Backend(grid)
    before = copy.deepcopy(backend.data)
    connect(monkeypatch, backend)
    code, body = run(tmp_path, lines, *extra)
    return code, body, backend, before


def dictionary_error(monkeypatch, tmp_path, line):
    code, body, backend, before = run_on_dictionary(monkeypatch, tmp_path, [line, unit_fix("D4", 10, 100)])
    assert code == 1 and backend.updates == [] and backend.data == before and body["written"] is False
    assert [e["행"] for e in body["plan"]["errors"]] == [1]        # 다른 행이 맞아도 아무 셀도 쓰지 않는다
    return body["plan"]["errors"][0]["이유"]


def test_dictionary_unit_is_written_to_the_target_cells_only(monkeypatch, tmp_path):
    lines = [unit_fix("D1", 10.0, 1000.0), unit_fix("D2", 100, 10)]     # 결정 파일의 1000.0 도 시트에는 정수로 쓴다
    code, body, backend, before = run_on_dictionary(monkeypatch, tmp_path, lines)
    c = HD.index(UNIT) + 1
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 2, "이미 반영됨": 0, "오류": 0}
    assert changed_cells(before, backend.data) == {(DICT, 2, c), (DICT, 3, c)}
    got = [r[c - 1] for r in backend.data[DICT][1:]]
    assert got == [1000, 10, 1, 10] and all(type(v) is int for v in got)
    assert body["address_check"]["결과"] == "일치" and body["address_check"]["건수"] == 2 and body["verify"]["결과"] == "일치"


def test_dictionary_unit_dry_run_checks_addresses_without_writing(monkeypatch, tmp_path):
    code, body, backend, before = run_on_dictionary(monkeypatch, tmp_path, [unit_fix("D1", 10, 1000)], "--dry-run")
    assert code == 0 and backend.updates == [] and backend.data == before
    assert body["plan"]["changes"][0]["시트행"] == 2 and body["address_check"]["결과"] == "일치"


@pytest.mark.parametrize("line, why", [
    (unit_fix("D2", 100, 1000), "급부유형 수술의 상한 100을 넘습니다"),
    (unit_fix("D3", 1, 100), "급부유형 검사의 상한 10을 넘습니다"),
    (unit_fix("D1", 10, 500), "1, 10, 100, 1000 가운데 하나입니다"),
    (unit_fix("D1", 10, 0), "1, 10, 100, 1000 가운데 하나입니다"),
    (unit_fix("D1", 10, "1000"), "JSON 숫자로 적습니다"),
    (unit_fix("D1", 10, None), "필수 열이 비어 있음"),
    (unit_fix("D1", 100, 1000), "시트의 지금 값이 기존값과 다릅니다"),
    (unit_fix("D9", 10, 1000), "키값이 hum_표준담보사전에 없습니다"),
])
def test_dictionary_unit_errors_write_nothing(monkeypatch, tmp_path, line, why):
    assert why in dictionary_error(monkeypatch, tmp_path, line)


@pytest.mark.parametrize("col, old, new", [("급부유형", "진단", "수술"), ("표준담보명", "담보 D1", "담보"),
                                           ("보장대분류", "공통보장", "암보장"), ("사용여부", None, "FALSE")])
def test_other_dictionary_columns_are_rejected(monkeypatch, tmp_path, col, old, new):
    assert "고칠 수 없는 열" in dictionary_error(monkeypatch, tmp_path, unit_fix("D1", old, new, col))


def test_dictionary_id_is_rejected(monkeypatch, tmp_path):
    assert "ID 열이나 ID의 재료" in dictionary_error(monkeypatch, tmp_path, unit_fix("D1", "D1", "D7", "표준담보ID"))


def test_dictionary_units_already_applied_are_skipped(monkeypatch, tmp_path):
    code, body, backend, before = run_on_dictionary(monkeypatch, tmp_path, [unit_fix("D1", 1000, 10), unit_fix("D2", 10, 100.0)])
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 0, "이미 반영됨": 2, "오류": 0}
    assert backend.updates == [] and backend.data == before


# ---------- 스냅샷으로 계획만 ----------
def test_snapshot_run_plans_without_touching_the_sheet(monkeypatch, tmp_path, capsys):
    no_sheet(monkeypatch)
    snap = tmp_path / "snap"
    snap.mkdir()
    for name, rows in {"sys_급부": BENEFITS, "sys_특약": RIDERS, "sys_상품종형": VARIANTS}.items():
        (snap / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                            encoding="utf-8")
    code, body = run(tmp_path, GOOD + [fix("sys_특약", "T2", "최대가입금액만원", None, 3000)], "--snapshot", str(snap))
    out = capsys.readouterr().out
    assert code == 0 and body["mode"] == "snapshot" and body["written"] is False and body["cells"] == []
    assert body["plan"]["stats"] == {"바꿀 셀": 6, "이미 반영됨": 1, "오류": 0}
    assert all(c["시트행"] is None for c in body["plan"]["changes"]) and "시트 2행" not in out
    assert "- sys_급부 B1 지급횟수제한: '최초 1회' → '최초 1회, 재진단 주기 1년'" in out
    assert "스냅샷으로 실행" in out
    code, body = run(tmp_path, [fix("sys_급부", "B1", "지급횟수제한", "다른 값", "연간 1회")], "--snapshot", str(snap))
    assert code == 1 and body["plan"]["stats"]["오류"] == 1


def test_snapshot_plan_on_the_repository_snapshot(monkeypatch, tmp_path):
    """저장소의 주간 마감 자료에서 첫 급부 행의 지급횟수제한을 바꾸는 결정 하나를 계획한다(결정 파일은 여기서 만든다)."""
    no_sheet(monkeypatch)
    first = json.loads((ROOT / "data/snapshot/sys_급부.jsonl").read_text(encoding="utf-8").splitlines()[0])
    line = fix("sys_급부", first["급부ID"], "지급횟수제한", first["지급횟수제한"], "테스트용 새 문구")
    code, body = run(tmp_path, [line], "--snapshot", str(ROOT / "data/snapshot"))
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 1, "이미 반영됨": 0, "오류": 0}
    assert body["plan"]["changes"][0]["후"] == "테스트용 새 문구"


def test_role_migration_and_its_reversal_pass_the_format_check(monkeypatch, tmp_path):
    """비교역할구분의 옛 값(관문전용)을 같은 뜻의 새 값(인수기준비교)으로 옮기는 수정과 되돌리는 수정이 모두 형식 검사를 지난다.
    정밀비교가 아닌 종형이라 환급유형이 빈 V2 도 된다."""
    move = [fix("sys_상품종형", v, "비교역할구분", "관문전용", "인수기준비교") for v in ("V1", "V2")]
    code, body, backend, before = run_on_grid(monkeypatch, tmp_path, move)
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 2, "이미 반영됨": 0, "오류": 0}
    assert [r[HV.index("비교역할구분")] for r in backend.data["sys_상품종형"][1:]] == ["인수기준비교", "인수기준비교"]
    back = [fix("sys_상품종형", v, "비교역할구분", "인수기준비교", "관문전용") for v in ("V1", "V2")]
    second = Backend(backend.data)
    connect(monkeypatch, second)
    code, body = run(tmp_path, back)
    assert code == 0 and body["plan"]["stats"] == {"바꿀 셀": 2, "이미 반영됨": 0, "오류": 0}
    assert second.data == before


ROLE_FIX = ROOT / "data/decisions/cell_fixes_20261214_role.jsonl"


@pytest.mark.skipif(not ROLE_FIX.exists(), reason="결정 파일 없음")
def test_role_decision_file_plans_on_the_repository_snapshot(monkeypatch, tmp_path):
    """값 이전 결정 파일은 sys_상품종형 비교역할구분을 관문전용에서 인수기준비교로 바꾸는 50행이다. 시트를 옮기기 전의 주간 마감
    자료에서는 모두 바꿀 셀이고, 옮긴 뒤에는 모두 이미 반영됨이다(어느 쪽이든 오류 0). 가리키는 종형은 모두 인수기준만 모은 종형이다."""
    from postlife import roles
    no_sheet(monkeypatch)
    lines = [json.loads(line) for line in ROLE_FIX.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 50 and len({x["키값"] for x in lines}) == 50 and all(x["근거"].strip() for x in lines)
    assert {(x["탭"], x["키열"], x["열"], x["기존값"], x["새값"]) for x in lines} == {
        ("sys_상품종형", "종형ID", "비교역할구분", "관문전용", "인수기준비교")}
    snap = [json.loads(line) for line in (ROOT / "data/snapshot/sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines()
            if line.strip()]
    assert {x["키값"] for x in lines} <= {r["종형ID"] for r in snap if roles.is_gate_only(r["비교역할구분"])}
    code, body = run(tmp_path, lines, "--snapshot", str(ROOT / "data/snapshot"))
    stats = body["plan"]["stats"]
    assert code == 0 and stats["오류"] == 0 and stats["바꿀 셀"] + stats["이미 반영됨"] == 50, body["plan"]["errors"][:3]


UNIT_FIX = ROOT / "data/decisions/cell_fixes_20261222_units.jsonl"


@pytest.mark.skipif(not UNIT_FIX.exists(), reason="결정 파일 없음")
def test_unit_decision_file_plans_on_the_repository_snapshot(monkeypatch, tmp_path):
    """비교 단위 결정 파일(2026-12-22 사용자 결정)은 10행이고 새값은 시드의 값과 같다. 시트를 고치기 전의 주간 마감 자료에서는 모두
    바꿀 셀이고, 고친 뒤에는 모두 이미 반영됨이다(어느 쪽이든 오류 0)."""
    no_sheet(monkeypatch)
    lines = [json.loads(line) for line in UNIT_FIX.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 10 and len({x["키값"] for x in lines}) == 10 and all(x["근거"].strip() for x in lines)
    assert {(x["탭"], x["키열"], x["열"]) for x in lines} == {(DICT, "표준담보ID", UNIT)}
    seed = {r["표준담보ID"]: r[UNIT] for r in (json.loads(line) for line in (ROOT / "data/seed/hum_표준담보사전.jsonl").read_text(
        encoding="utf-8").splitlines() if line.strip())}
    assert {x["키값"]: x["새값"] for x in lines} == {x["키값"]: seed[x["키값"]] for x in lines}
    code, body = run(tmp_path, lines, "--snapshot", str(ROOT / "data/snapshot"))
    stats = body["plan"]["stats"]
    assert code == 0 and stats["오류"] == 0 and stats["바꿀 셀"] + stats["이미 반영됨"] == 10, body["plan"]["errors"][:3]


# ---------- 워크플로 ----------
def test_workflow_matches_the_mapping_decisions_workflow():
    yaml = pytest.importorskip("yaml")
    mine = yaml.safe_load((ROOT / ".github/workflows/apply-cell-fixes.yml").read_text(encoding="utf-8"))
    base = yaml.safe_load((ROOT / ".github/workflows/apply-decisions.yml").read_text(encoding="utf-8"))
    on, base_on = mine.get("on", mine.get(True)), base.get("on", base.get(True))     # yaml 1.1은 on을 True로 읽는다
    inputs = on["workflow_dispatch"]["inputs"]
    assert set(inputs) == {"decisions", "dry_run"} and inputs["dry_run"]["default"] is True
    assert set(inputs) == set(base_on["workflow_dispatch"]["inputs"])
    assert mine["concurrency"] == base["concurrency"] and mine["permissions"] == {"contents": "read"}
    env = mine["jobs"]["apply"]["env"]
    assert {k: v for k, v in env.items() if "secrets." in v} == {
        "GOOGLE_SERVICE_ACCOUNT_JSON": "${{ secrets.GOOGLE_SERVICE_ACCOUNT_JSON }}",
        "SPREADSHEET_ID": "${{ secrets.SPREADSHEET_ID }}"}
    script = next(s["run"] for s in mine["jobs"]["apply"]["steps"] if "apply_cell_fixes.py" in s.get("run", ""))
    assert '[ "$INPUT_DRY_RUN" != "false" ]' in script and "--dry-run" in script     # 정확히 false일 때만 쓴다
    text = (ROOT / ".github/workflows/apply-cell-fixes.yml").read_text(encoding="utf-8")
    assert "echo" not in text and "set -x" not in text                              # 비밀값을 출력하지 않는다
