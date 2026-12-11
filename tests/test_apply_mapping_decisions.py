"""담당자가 정한 매핑 값을 hum_담보매핑에 반영하는 경로 (scripts/apply_mapping_decisions.py).
상품과 급부 이름, 표준담보ID는 지어낸 것이다. 저장소의 결정 파일과 스냅샷을 읽는 테스트는 마지막 하나뿐이다.
시트에 쓰는 경로는 Sheets API를 흉내 내는 가짜 세션(FakeSheets)으로 실제 RestBackend 코드를 거쳐 실행한다. 외부 접속은 없다."""
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

from postlife import sheets_io
from postlife.extract import mapping as M
from postlife.schema import TABS
from postlife.sheets_io import rows_to_values
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]

_spec = importlib.util.spec_from_file_location("apply_mapping_decisions", ROOT / "scripts/apply_mapping_decisions.py")
S = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = S          # 스크립트의 dataclass가 모듈을 sys.modules에서 찾는다
_spec.loader.exec_module(S)

WRITTEN = {"검토상태", "확정표준담보ID", "담당자메모"}      # 이 경로가 쓸 수 있는 열. 구현 상수와 따로 고정한다
H = TABS["hum_담보매핑"].header


def entry(std, name, used=True):
    return {"표준담보ID": std, "표준담보명": name, "사용여부": used}


DICTIONARY = [entry("STD_A", "가나 진단비"), entry("STD_B", "다라 진단비"), entry("STD_C", "마바 수술비"),
              entry("STD_OFF", "쓰지 않는 담보", used=False)]


def mrow(bid, name, state="대기", recommended=None, confirmed=None, memo=None, prob=None):
    return {"급부ID": bid, "공시상품명": "상품 가나", "원시특약명": "주계약", "원시급부명": name,
            "추천표준담보ID": recommended, "추천표준담보명": None if recommended is None else f"이름 {recommended}",
            "매핑확률": prob, "확정표준담보ID": confirmed, "검토상태": state, "담당자메모": memo}


MAPPING = [
    mrow("B1", "가나진단비", recommended="STD_A", prob=0.55),
    mrow("B2", "다라진단비", recommended="STD_A"),
    mrow("B3", "만기보험금"),
    mrow("B4", "마바수술비", state="자동확정", recommended="STD_C", confirmed="STD_C", prob=0.93),
    mrow("B5", "사아진단비", state="수정", recommended="STD_A", confirmed="STD_B", memo="담당자가 정함"),
]


def decision(bid, name, state, std, memo=None, day="2026-12-10"):
    if memo is None:
        memo = f"{M.EXCLUDED_MARK}: 보장 담보가 아님" if state == "대상외" else "담당자 결정"
    return {"급부ID": bid, "원시급부명": name, "검토상태": state, "확정표준담보ID": std, "담당자메모": memo, "결정일": day}


GOOD = [decision("B1", "가나진단비", "승인", "STD_A"),
        decision("B2", "다라진단비", "수정", "STD_B"),
        decision("B3", "만기보험금", "대상외", "")]


def numbered(lines):
    return [{**l, "_행": i} for i, l in enumerate(lines, 1)]


def plan(lines, mapping_rows=MAPPING, dictionary=DICTIONARY):
    return S.plan(numbered(lines), mapping_rows, dictionary)


def only_error(lines, mapping_rows=MAPPING, dictionary=DICTIONARY):
    p = plan(lines, mapping_rows, dictionary)
    assert len(p.errors) == 1 and not p.changes, p
    return p.errors[0]["이유"]


# ---------- 계획 (plan) ----------
def test_written_columns_are_the_fixed_three():
    assert set(S.CHANGED) == WRITTEN and len(S.CHANGED) == 3


def test_good_decisions_change_only_three_columns():
    p = plan(GOOD)
    assert not p.errors and not p.already and [c["급부ID"] for c in p.changes] == ["B1", "B2", "B3"]
    before = {r["급부ID"]: r for r in MAPPING}
    for bid, row in p.rows.items():
        changed = {c for c in H if row.get(c) != before[bid].get(c)}
        assert changed <= WRITTEN and "검토상태" in changed
        assert M.settled(row)                       # 반영된 행은 담당자가 정한 행으로 인식된다
        assert not M.Remap().wants(row)             # 다시 묻기에서도 묻지 않는다
    assert p.rows["B1"]["확정표준담보ID"] == "STD_A" and p.rows["B1"]["매핑확률"] == 0.55
    assert p.rows["B1"]["추천표준담보ID"] == "STD_A" and p.rows["B1"]["추천표준담보명"] == "이름 STD_A"
    assert p.rows["B2"]["확정표준담보ID"] == "STD_B" and p.rows["B2"]["추천표준담보ID"] == "STD_A"
    assert p.rows["B3"]["확정표준담보ID"] is None and p.rows["B3"]["검토상태"] == "대상외"
    assert check_rows("hum_담보매핑", list(p.rows.values())) == {}
    assert all(c["시트행"] is None for c in p.changes)          # 스냅샷처럼 행 번호를 주지 않으면 비운다


def test_unknown_benefit_id():
    assert "hum_담보매핑에 없습니다" in only_error([decision("B9", "가나진단비", "승인", "STD_A")])


def test_name_mismatch_but_spacing_and_width_are_ignored():
    assert "원시급부명이 시트 행과 다릅니다" in only_error([decision("B1", "다라진단비", "승인", "STD_A")])
    p = plan([decision("B1", " 가나 진단비 ", "승인", "STD_A")])      # ids.normalize: 공백 차이는 같은 이름
    assert not p.errors and len(p.changes) == 1


def test_row_not_waiting_is_an_error_and_same_decision_is_already_applied():
    assert "대기가 아닙니다(자동확정)" in only_error([decision("B4", "마바수술비", "승인", "STD_C")])
    assert "대기가 아닙니다(수정)" in only_error([decision("B5", "사아진단비", "수정", "STD_C")])
    p = plan([decision("B5", "사아진단비", "수정", "STD_B", memo="다른 메모")])
    assert not p.errors and not p.changes and [a["급부ID"] for a in p.already] == ["B5"]


def test_second_run_on_applied_rows_is_already_applied():
    first = plan(GOOD)
    applied = [first.rows.get(r["급부ID"], r) for r in MAPPING]
    second = plan(GOOD, applied)
    assert not second.errors and not second.changes and len(second.already) == 3


def test_excluded_by_batch_is_not_taken_for_already_applied():
    rows = MAPPING + [mrow("B6", "환급금", state="대상외")]        # 배치가 대상외로 둔 행(메모 없음)
    assert "대기가 아닙니다(대상외)" in only_error([decision("B6", "환급금", "대상외", "")], rows)


def test_approve_must_equal_recommendation():
    assert "추천표준담보ID(STD_A)와 다릅니다" in only_error([decision("B1", "가나진단비", "승인", "STD_B")])
    assert "추천표준담보ID(없음)와 다릅니다" in only_error([decision("B3", "만기보험금", "승인", "STD_A")])
    assert "비어 있습니다" in only_error([decision("B1", "가나진단비", "승인", "")])


def test_modify_must_be_an_active_dictionary_entry_other_than_the_recommendation():
    assert "사전에 없습니다" in only_error([decision("B2", "다라진단비", "수정", "STD_NONE")])
    assert "사용여부가 참이 아닙니다" in only_error([decision("B2", "다라진단비", "수정", "STD_OFF")])
    assert "승인으로 적습니다" in only_error([decision("B2", "다라진단비", "수정", "STD_A")])
    p = plan([decision("B3", "만기보험금", "수정", "STD_C")])               # 추천이 없는 행의 수정
    assert not p.errors and p.rows["B3"]["확정표준담보ID"] == "STD_C"


def test_excluded_needs_empty_id_and_memo_mark():
    assert "확정표준담보ID가 채워져 있습니다" in only_error([decision("B3", "만기보험금", "대상외", "STD_A")])
    assert "'대상외 확정'으로 시작" in only_error([decision("B3", "만기보험금", "대상외", "", memo="보장 아님")])
    p = plan([{**decision("B3", "만기보험금", "대상외", ""), "확정표준담보ID": None}])
    assert not p.errors and len(p.changes) == 1


def test_bad_state_and_empty_memo():
    assert "가운데 하나여야" in only_error([decision("B1", "가나진단비", "오류", "STD_A")])
    assert "담당자메모가 비어" in only_error([decision("B1", "가나진단비", "승인", "STD_A", memo=" ")])


@pytest.mark.parametrize("day", ["12월 10일", "2026-13-01", "2026-02-30", "20261210", "2026-1-10",
                                 "２０２６-１２-１０", "٢٠٢٦-١٢-١٠", "0000-00-00"])
def test_decision_date_must_be_a_real_ascii_date(day):
    assert "YYYY-MM-DD" in only_error([decision("B1", "가나진단비", "승인", "STD_A", day=day)])


def test_valid_decision_dates():
    assert S.valid_date("2026-12-10") and S.valid_date("2028-02-29")
    assert not S.valid_date("2026-12-10\n") and not S.valid_date("2027-02-29")


def test_duplicate_benefit_id_in_the_file():
    p = plan([GOOD[0], decision("B1", "가나진단비", "승인", "STD_A")])
    assert len(p.errors) == 1 and "두 번 나옵니다(1행과 2행)" in p.errors[0]["이유"]


def test_target_repeated_in_the_sheet_is_an_error_and_unrelated_repeats_are_counted():
    rows = MAPPING + [mrow("B1", "가나진단비", recommended="STD_A"), mrow("B9", "환급금"), mrow("B9", "환급금")]
    p = S.plan(numbered([GOOD[0], GOOD[1]]), rows, DICTIONARY, numbers=[2, 3, 5, 6, 7, 9, 10, 12])
    assert [e["급부ID"] for e in p.errors] == ["B1"]
    assert "2번 있습니다(시트 2행, 시트 9행)" in p.errors[0]["이유"]
    assert p.repeats == {"급부ID": 1, "행": 2}                      # B9만. B1은 결정의 대상이라 오류로 센다


# ---------- 가짜 Sheets 세션 ----------
class Resp:
    def __init__(self, status, body):
        self.status_code = status
        self._body = body
        self.text = json.dumps(body, ensure_ascii=False)

    def json(self):
        return self._body


def col_number(letters):
    n = 0
    for ch in letters:
        n = n * 26 + ord(ch) - ord("A") + 1
    return n


class FakeSheets:
    """values:batchGet과 values:batchUpdate만 받는다(batchClear, append가 오면 테스트가 실패한다).
    셀 값의 자료형을 그대로 두고, 읽을 때는 실제 API처럼 행 끝의 빈 셀과 끝의 빈 행을 빼고 중간의 빈 행은 []로 둔다.
    읽기는 탭 전체("'탭'", calls에 "get")와 행 하나의 A1 범위("'탭'!A5:J5", calls에 "get_rows") 두 가지를 받고, 한 요청에
    섞이면 실패한다. 모두 빈 행의 범위는 실제 API처럼 values 없이 반환한다. row_requests에 요청마다 읽은 행 번호를 남긴다.
    before_get[n]: n번째(1부터, 두 가지 읽기를 함께 센다) 읽기 직전에 grid를 고치는 함수. after_update: 쓰기 직후에 grid를
    고치는 함수. full_read[탭]: 탭 전체 읽기 응답의 행 목록을 바꾸는 함수(실제 API 응답이 가정과 다른 경우를 흉내 낸다)."""

    def __init__(self, grid, fail_update=None, before_get=None, after_update=None, full_read=None):
        self.grid = grid
        self.fail_update = fail_update
        self.before_get = before_get or {}
        self.after_update = after_update
        self.full_read = full_read or {}
        self.calls = []
        self.updates = []
        self.row_requests = []

    @staticmethod
    def _trim(raw):
        raw = list(raw)
        while raw and raw[-1] == "":
            raw.pop()
        return raw

    def get(self, url, params=None, **kw):
        assert url.endswith("/values:batchGet"), url
        n = sum(1 for c in self.calls if c in ("get", "get_rows")) + 1
        assert ("valueRenderOption", "UNFORMATTED_VALUE") in params and ("majorDimension", "ROWS") in params
        if n in self.before_get:
            self.before_get[n](self.grid)
        ranges = [value for key, value in params if key == "ranges"]
        rows_only = [re.fullmatch(r"'([^']+)'!A([0-9]+):([A-Z]+)([0-9]+)", r) for r in ranges]
        if all(rows_only):
            self.calls.append("get_rows")
            out, numbers = [], []
            for value, m in zip(ranges, rows_only):
                tab, row, last, end = m.group(1), int(m.group(2)), col_number(m.group(3)), int(m.group(4))
                assert row == end, f"행 하나가 아닌 범위: {value}"
                grid = self.grid[tab]
                line = self._trim(grid[row - 1][:last]) if row <= len(grid) else []
                out.append({"range": value, "values": [line]} if line else {"range": value})
                numbers.append(row)
            self.row_requests.append(numbers)
            return Resp(200, {"valueRanges": out})
        assert not any(rows_only), f"탭 전체와 행 범위가 한 요청에 섞임: {ranges}"
        self.calls.append("get")
        out = []
        for value in ranges:
            m = re.fullmatch(r"'([^']+)'", value)
            assert m, f"탭 전체가 아닌 범위: {value}"
            rows = [self._trim(raw) for raw in self.grid[m.group(1)]]
            while rows and rows[-1] == []:
                rows.pop()
            if m.group(1) in self.full_read:
                rows = self.full_read[m.group(1)](rows)
            out.append({"range": value, "values": rows})
        return Resp(200, {"valueRanges": out})

    def post(self, url, params=None, json=None, **kw):
        if not url.endswith("/values:batchUpdate"):
            self.calls.append(url.rsplit("/", 1)[-1])
            raise AssertionError(f"예상하지 않은 요청: {url}")
        self.calls.append("batchUpdate")
        if self.fail_update:
            return Resp(self.fail_update, {"error": "simulated"})
        assert json["valueInputOption"] == "RAW"
        for d in json["data"]:
            m = re.fullmatch(r"'([^']+)'!([A-Z]+)([0-9]+)", d["range"])
            assert m and d["values"] == [d["values"][0][:1]], d
            tab, col, row = m.group(1), col_number(m.group(2)), int(m.group(3))
            grid = self.grid[tab]
            while len(grid) < row:
                grid.append([])
            while len(grid[row - 1]) < col:
                grid[row - 1].append("")
            grid[row - 1][col - 1] = d["values"][0][0]
            self.updates.append((tab, row, col, d["values"][0][0]))
        if self.after_update:
            self.after_update(self.grid)
        return Resp(200, {"totalUpdatedCells": len(json["data"]), "totalUpdatedRows": len({d["range"] for d in json["data"]})})


def values(rows):
    return rows_to_values(TABS["hum_담보매핑"], rows)


def make_grid():
    """B1(2행), B2(3행), 빈 행(4행), B3(5행), B4, B5, 그리고 담당자가 시트에서 직접 친 값이 있는 관계없는 행."""
    v = values(MAPPING)
    others = values([mrow("B7", "날짜메모급부"), mrow("B8", "참거짓급부", recommended="STD_C", prob=0.25),
                     mrow("B10", "숫자급부")])
    others[0][H.index("담당자메모")] = 46366            # 날짜로 저장된 셀(일련번호)
    others[1][H.index("담당자메모")] = True             # 불리언
    others[1] += ["", "머리글 밖 메모"]                   # 머리글 밖 L열 메모
    others[2][H.index("추천표준담보명")] = 123          # 숫자로 저장된 셀
    others[2][H.index("매핑확률")] = 1                  # 정수로 읽히는 확률
    mapping_tab = [list(H)] + v[:2] + [[]] + v[2:] + others
    dict_tab = [list(TABS["hum_표준담보사전"].header)] + rows_to_values(TABS["hum_표준담보사전"], DICTIONARY)
    return {"hum_담보매핑": mapping_tab, "hum_표준담보사전": dict_tab,
            "sys_작업로그": [list(TABS["sys_작업로그"].header)]}


ROW_OF = {"B1": 2, "B2": 3, "B3": 5}


def cells(grid_tab):
    """(행, 열) → (자료형, 값). 빈 셀은 뺀다."""
    return {(r, c): (type(v), v) for r, line in enumerate(grid_tab, 1) for c, v in enumerate(line, 1) if v != ""}


def changed_cells(before, after):
    a, b = cells(before), cells(after)
    return {k for k in a.keys() | b.keys() if a.get(k) != b.get(k)}


def connect(monkeypatch, fake):
    for key in S.CREDENTIALS:      # 스프레드시트 ID는 출력에서 가려지므로 다른 글자와 겹치지 않는 값으로 둔다
        monkeypatch.setenv(key, "SHEET-ID-FOR-TESTS" if key == "SPREADSHEET_ID" else "test")
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(sheets_io.RestBackend, "from_env",
                        classmethod(lambda cls: sheets_io.RestBackend("SHEET", fake, sleep=lambda s: None)))


def write_decisions(tmp_path, lines, name="decisions", bom=False):
    path = tmp_path / f"{name}.jsonl"
    text = "".join(json.dumps(l, ensure_ascii=False) + "\n" for l in lines)
    path.write_text(("﻿" if bom else "") + text, encoding="utf-8")
    return path


def run(tmp_path, lines, *extra):
    result = tmp_path / "result.json"
    code = S.main(["--decisions", str(write_decisions(tmp_path, lines)), "--result", str(result), *extra])
    return code, json.loads(result.read_text(encoding="utf-8")) if result.exists() else None


# ---------- 시트에 쓰는 실행 (가짜 세션, 실제 RestBackend) ----------
def test_writes_only_the_three_target_cells_and_keeps_every_other_value_and_type(monkeypatch, tmp_path, capsys):
    grid = make_grid()
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 0, out
    # 사전, 계획, 쓰기 직전 다시 읽기, 주소 대조(대상 행), 쓰기, 확인(대상 행)
    assert fake.calls == ["get", "get", "get", "get_rows", "batchUpdate", "get_rows"]
    assert fake.row_requests == [[2, 3, 5], [2, 3, 5]]                    # 대상 행 전부를 요청 하나로

    col = {name: H.index(name) + 1 for name in WRITTEN}
    target = {(ROW_OF[b], col[name]) for b in ROW_OF for name in WRITTEN}
    assert {(r, c) for _, r, c, _ in fake.updates} == target              # 쓴 셀은 대상 행의 세 셀뿐
    diff = changed_cells(before["hum_담보매핑"], grid["hum_담보매핑"])
    assert diff <= target and len(diff) == 8      # B3의 확정표준담보ID는 빈 값 그대로
    m = grid["hum_담보매핑"]
    assert m[1][col["검토상태"] - 1] == "승인" and m[1][col["확정표준담보ID"] - 1] == "STD_A"
    assert m[2][col["확정표준담보ID"] - 1] == "STD_B" and m[2][col["담당자메모"] - 1] == "담당자 결정"
    assert m[3] == []                                                    # 중간의 빈 행은 그대로
    assert m[4][0] == "B3" and m[4][col["검토상태"] - 1] == "대상외" and m[4][col["확정표준담보ID"] - 1] == ""
    assert grid["hum_표준담보사전"] == before["hum_표준담보사전"] and grid["sys_작업로그"] == before["sys_작업로그"]

    assert body["mode"] == "write" and body["written"] is True and body["stage"] == "끝" and body["exit_code"] == 0
    assert body["plan"]["stats"] == {"바꿀 행": 3, "이미 반영됨": 0, "오류": 0}
    assert [c["시트행"] for c in body["plan"]["changes"]] == [2, 3, 5]
    assert len(body["cells"]) == 9 and body["verify"] == {"결과": "일치", "다른 셀": []}
    assert body["response"]["totalUpdatedCells"] == 9 and "logs" not in body
    assert "시트 5행 B3" in out and "다시 읽어 확인함" in out
    assert "주소 대조 3건 모두 일치" in out and out.index("주소 대조 3건") < out.index("시트에 씀")
    assert body["address_check"]["결과"] == "일치" and body["address_check"]["건수"] == 3

    # 다시 실행하면 이미 반영됨 3건이고 쓰지 않는다
    second = FakeSheets(grid)
    connect(monkeypatch, second)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and "batchUpdate" not in second.calls and body["written"] is False
    assert body["plan"]["stats"] == {"바꿀 행": 0, "이미 반영됨": 3, "오류": 0}
    assert changed_cells(before["hum_담보매핑"], grid["hum_담보매핑"]) == diff


def test_dry_run_shows_sheet_rows_current_and_new_values_without_writing(monkeypatch, tmp_path, capsys):
    grid = make_grid()
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD, "--dry-run")
    out = capsys.readouterr().out
    assert code == 0 and "batchUpdate" not in fake.calls and grid == before
    assert fake.calls == ["get", "get", "get_rows"] and fake.row_requests == [[2, 3, 5]]
    assert "- 주소 대조: 시트 2행의 급부ID가 일치함(B1, 검토상태 대기, 세 셀이 탭 전체 읽기와 같음)" in out
    assert "- 주소 대조: 시트 5행의 급부ID가 일치함(B3" in out
    assert out.rstrip().splitlines()[-2] == "주소 대조 3건 모두 일치"
    assert out.rstrip().splitlines()[-1] == "시트에 쓰지 않았습니다 (--dry-run)."
    assert body["address_check"] == {"결과": "일치", "건수": 3, "불일치": 0, "행": [
        {"시트행": n, "급부ID": b, "결과": "일치", "다른 항목": []} for b, n in ROW_OF.items()]}
    assert "- 시트 2행 B1 가나진단비 (추천 STD_A)" in out
    assert "지금 값: 검토상태 '대기', 확정표준담보ID 빈 값, 담당자메모 빈 값" in out
    assert "바꿀 값: 검토상태 '대상외', 확정표준담보ID 빈 값, 담당자메모 '대상외 확정: 보장 담보가 아님'" in out
    assert "시트 5행 B3" in out and "--dry-run" in out
    assert body["mode"] == "dry_run" and body["written"] is False and body["cells"] == []
    assert [c["시트행"] for c in body["plan"]["changes"]] == [2, 3, 5]


def test_changes_between_plan_and_write_are_kept_and_rows_are_found_again(monkeypatch, tmp_path):
    """계획한 뒤 담당자가 다른 행과 대상 행의 다른 열을 고치고 맨 위에 행을 하나 넣어도, 쓰기 직전 읽기로 행 번호를
    다시 찾고 그 값들을 지킨다."""
    def edit(g):
        m = g["hum_담보매핑"]
        m[6][H.index("담당자메모")] = "두 읽기 사이에 시트에서 적음"        # B5(7행)
        m[1][H.index("추천표준담보명")] = "두 읽기 사이에 바뀐 이름"         # B1의 다른 열
        m.insert(1, ["B0", "상품 가나", "주계약", "새 급부", "", "", "", "", "대기"])

    grid = make_grid()
    fake = FakeSheets(grid, before_get={3: edit})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and body["verify"]["결과"] == "일치"
    m = grid["hum_담보매핑"]
    assert [m[i][0] for i in (2, 3, 5)] == ["B1", "B2", "B3"]
    assert {r for _, r, _, _ in fake.updates} == {3, 4, 6}
    assert m[2][H.index("추천표준담보명")] == "두 읽기 사이에 바뀐 이름" and m[2][H.index("검토상태")] == "승인"
    assert m[7][0] == "B5" and m[7][H.index("담당자메모")] == "두 읽기 사이에 시트에서 적음"
    assert m[1][0] == "B0" and m[1][H.index("검토상태")] == "대기"


def test_target_decided_between_reads_is_not_written(monkeypatch, tmp_path, capsys):
    def decide(g):
        g["hum_담보매핑"][2][H.index("검토상태")] = "승인"                  # B2를 시트에서 정함
        g["hum_담보매핑"][2][H.index("확정표준담보ID")] = "STD_A"

    grid = make_grid()
    fake = FakeSheets(grid, before_get={3: decide})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and "batchUpdate" not in fake.calls
    assert "쓰기 직전에 다시 읽은 시트에서 걸리는 행" in capsys.readouterr().out
    assert body["stage"] == "쓰기 직전 다시 읽기" and body["written"] is False
    assert [e["급부ID"] for e in body["plan"]["errors"]] == ["B2"]


def test_row_failing_the_format_check_on_the_second_read_is_not_written(monkeypatch, tmp_path, capsys):
    def blank_product(g):                     # 계획한 뒤 B1의 필수 열(공시상품명)이 비었다
        g["hum_담보매핑"][1][H.index("공시상품명")] = ""

    grid = make_grid()
    fake = FakeSheets(grid, before_get={3: blank_product})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and "batchUpdate" not in fake.calls and body["written"] is False
    assert "다시 계획한 행이 형식 검사에 걸려" in capsys.readouterr().out
    assert "공시상품명" in json.dumps(body["check_errors"], ensure_ascii=False)


def test_target_repeated_in_the_sheet_is_not_written(monkeypatch, tmp_path):
    grid = make_grid()
    grid["hum_담보매핑"].append(list(grid["hum_담보매핑"][2]))           # B2가 11행에 한 번 더
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and "batchUpdate" not in fake.calls and grid == before
    assert body["plan"]["errors"][0]["급부ID"] == "B2"
    assert "2번 있습니다(시트 3행, 시트 11행)" in body["plan"]["errors"][0]["이유"]


def test_unrelated_repeats_are_reported_and_left_alone(monkeypatch, tmp_path, capsys):
    grid = make_grid()
    grid["hum_담보매핑"].append(list(grid["hum_담보매핑"][5]))           # B4가 한 번 더
    grid["hum_담보매핑"][-1][H.index("담당자메모")] = "꼬리에 남은 옛 행"
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 0 and body["plan"]["unrelated_repeats"] == {"급부ID": 1, "행": 2}
    assert "결정과 관계없는 급부ID 중복: 급부ID 1개, 행 2개" in capsys.readouterr().out
    assert grid["hum_담보매핑"][5] == before["hum_담보매핑"][5] and grid["hum_담보매핑"][-1] == before["hum_담보매핑"][-1]
    assert len(grid["hum_담보매핑"]) == len(before["hum_담보매핑"])


@pytest.mark.parametrize("change", ["rename", "extra", "swap"])
def test_header_different_from_schema_is_not_written(monkeypatch, tmp_path, change):
    grid = make_grid()
    header = grid["hum_담보매핑"][0]
    if change == "rename":
        header[H.index("담당자메모")] = "메모"
    elif change == "extra":
        header.append("비고")
    else:
        i, j = H.index("검토상태"), H.index("확정표준담보ID")
        header[i], header[j] = header[j], header[i]
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and "batchUpdate" not in fake.calls and grid == before
    assert "머리글이 스키마와 다릅니다" in body["error"] and body["written"] is False


@pytest.mark.parametrize("status", [400, 503])
def test_failed_write_request_exits_1_and_leaves_a_result(monkeypatch, tmp_path, capsys, status):
    grid = make_grid()
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid, fail_update=status)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and grid == before
    assert fake.calls.count("batchUpdate") == (1 if status == 400 else 4)      # 503은 기존 재시도 규칙대로 네 번
    assert body["written"] is False and f"Sheets API {status}" in body["error"]
    assert body["stage"] == "쓰기 실패 뒤 확인" and body["exit_code"] == 1
    assert len(body["cells"]) == 9 and body["verify"]["결과"] == "불일치"       # 다시 읽으니 대상 셀이 그대로다
    assert "쓰기 요청이 실패했습니다" in capsys.readouterr().out


def test_spreadsheet_id_is_redacted_from_output_and_result(monkeypatch, tmp_path, capsys):
    """접속 예외의 문구에 스프레드시트 ID가 들어 있어도 출력과 결과 JSON(Actions 아티팩트)에는 남지 않는다."""
    connect(monkeypatch, FakeSheets(make_grid()))
    sid = "SHEET-ID-FOR-TESTS"

    def boom(cls):
        raise ConnectionError(f"Max retries exceeded with url: /v4/spreadsheets/{sid}/values:batchGet")

    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(boom))
    code, body = run(tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 1 and "***" in body["error"] and "ConnectionError" in body["error"]
    assert sid not in out and sid not in json.dumps(body, ensure_ascii=False)
    assert all(sid not in f.read_text(encoding="utf-8") for f in tmp_path.rglob("*.json"))


def test_value_read_back_differently_exits_1(monkeypatch, tmp_path, capsys):
    def overwrite_memo(g):                    # 쓰기 직후 다른 사람이 B2의 메모를 고쳤다
        g["hum_담보매핑"][2][H.index("담당자메모")] = "다른 값"

    grid = make_grid()
    fake = FakeSheets(grid, after_update=overwrite_memo)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    out = capsys.readouterr().out
    assert code == 1 and body["written"] is True and body["verify"]["결과"] == "불일치"
    assert body["verify"]["다른 셀"] == [{"시트행": 3, "급부ID": "B2", "열": "담당자메모", "기대값": "담당자 결정", "읽은 값": "다른 값"}]
    assert "- 시트 3행 B2 담당자메모: 기대값 '담당자 결정', 읽은 값 '다른 값'" in out


def test_row_shifted_after_write_is_reported(monkeypatch, tmp_path):
    def insert_row(g):
        g["hum_담보매핑"].insert(1, ["B0", "상품 가나", "주계약", "새 급부", "", "", "", "", "대기"])

    grid = make_grid()
    fake = FakeSheets(grid, after_update=insert_row)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and any(d["열"] == "급부ID" for d in body["verify"]["다른 셀"])


# ---------- 주소 대조 (쓰기 전에 대상 행을 행 번호로 따로 읽어 대조) ----------
def drop_blank_rows(rows):
    """탭 전체 읽기 응답이 중간의 빈 행을 빼고 오는 경우."""
    return [r for r in rows if r]


def drop_leading_blank_rows(rows):
    """탭 전체 읽기 응답이 1행이 아니라 처음 값이 있는 행부터 오는 경우."""
    start = next(i for i, r in enumerate(rows) if r)
    return rows[start:]


@pytest.mark.parametrize("mode", [[], ["--dry-run"]])
def test_address_check_catches_rows_shifted_by_a_dropped_blank_row(monkeypatch, tmp_path, capsys, mode):
    """(가) 응답이 4행(빈 행)을 빼고 오면 B3를 4행으로 센다. 4행을 따로 읽으면 빈 행이라 불일치로 잡고 쓰지 않는다."""
    grid = make_grid()
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid, full_read={"hum_담보매핑": drop_blank_rows})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD, *mode)
    out = capsys.readouterr().out
    assert code == 1 and "batchUpdate" not in fake.calls and fake.updates == [] and grid == before
    assert fake.calls[-1] == "get_rows" and fake.row_requests == [[2, 3, 4]]
    check = body["address_check"]
    assert check["결과"] == "불일치" and check["건수"] == 3 and check["불일치"] == 1
    assert [a["결과"] for a in check["행"]] == ["일치", "일치", "불일치"]
    assert check["행"][2]["시트행"] == 4 and check["행"][2]["급부ID"] == "B3"
    assert {"열": "급부ID", "기대값": "B3", "읽은 값": ""} in check["행"][2]["다른 항목"]
    assert body["stage"] == "주소 대조" and body["written"] is False and body["exit_code"] == 1
    assert "- 주소 대조: 시트 4행이 결정 B3의 행과 다름: 급부ID 기대값 'B3', 읽은 값 ''" in out
    assert "주소 대조 3건 가운데 불일치 1건" in out and "아무 셀도 쓰지 않았습니다" in out


@pytest.mark.parametrize("mode", [[], ["--dry-run"]])
def test_address_check_catches_a_read_that_does_not_start_at_row_1(monkeypatch, tmp_path, capsys, mode):
    """(나) 머리글이 실제로는 2행인데 응답이 2행부터 와서 1행으로 센다. 모든 대상 행이 한 행씩 위로 어긋난다."""
    grid = make_grid()
    grid["hum_담보매핑"].insert(0, [])                         # 1행이 빈 행, 머리글은 2행
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid, full_read={"hum_담보매핑": drop_leading_blank_rows})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD, *mode)
    out = capsys.readouterr().out
    assert code == 1 and "batchUpdate" not in fake.calls and fake.updates == [] and grid == before
    assert fake.row_requests == [[2, 3, 5]]                    # 실제로는 B1이 3행, B2가 4행, B3가 6행
    check = body["address_check"]
    assert check["결과"] == "불일치" and check["불일치"] == 3
    got = {a["급부ID"]: next(d["읽은 값"] for d in a["다른 항목"] if d["열"] == "급부ID") for a in check["행"]}
    assert got == {"B1": "급부ID", "B2": "B1", "B3": ""}       # 2행은 머리글, 3행은 B1, 5행은 빈 행
    assert "주소 대조 3건 가운데 불일치 3건" in out


@pytest.mark.parametrize("mode, read_no", [([], 4), (["--dry-run"], 3)])
def test_address_check_stops_when_the_target_is_no_longer_waiting(monkeypatch, tmp_path, capsys, mode, read_no):
    """(라) 탭 전체 읽기 뒤, 주소 대조 읽기 직전에 담당자가 B2를 시트에서 정했다. 급부ID는 맞지만 쓰지 않는다."""
    def decide(g):
        g["hum_담보매핑"][2][H.index("검토상태")] = "승인"
        g["hum_담보매핑"][2][H.index("확정표준담보ID")] = "STD_A"

    grid = make_grid()
    fake = FakeSheets(grid, before_get={read_no: decide})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD, *mode)
    out = capsys.readouterr().out
    assert code == 1 and "batchUpdate" not in fake.calls and fake.updates == []
    assert fake.calls[read_no - 1] == "get_rows" and len(fake.calls) == read_no
    bad = [a for a in body["address_check"]["행"] if a["결과"] == "불일치"]
    assert [(a["시트행"], a["급부ID"]) for a in bad] == [(3, "B2")]
    assert bad[0]["다른 항목"] == [{"열": "검토상태", "기대값": "대기", "읽은 값": "승인"},
                                {"열": "확정표준담보ID", "기대값": "", "읽은 값": "STD_A"}]
    assert "- 주소 대조: 시트 3행이 결정 B2의 행과 다름: 검토상태 기대값 '대기', 읽은 값 '승인'" in out


def test_address_check_compares_types_too(monkeypatch, tmp_path):
    """탭 전체 읽기에서 정수 1이던 셀이 주소 대조 읽기에서 1.0이면 값이 같아도 불일치다."""
    def to_float(g):
        g["hum_담보매핑"][1][H.index("담당자메모")] = 1.0

    grid = make_grid()
    grid["hum_담보매핑"][1][H.index("담당자메모")] = 1               # B1(2행)의 담당자메모
    fake = FakeSheets(grid, before_get={4: to_float})
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD)
    assert code == 1 and "batchUpdate" not in fake.calls
    bad = [a for a in body["address_check"]["행"] if a["결과"] == "불일치"]
    assert len(bad) == 1 and bad[0]["다른 항목"] == [{"열": "담당자메모", "기대값": 1, "읽은 값": 1.0}]


def test_verify_after_write_compares_types_not_only_values(monkeypatch, tmp_path, capsys):
    """(마) 쓴 뒤의 확인은 대상 행을 같은 A1 범위로 읽고 자료형까지 본다. 문자열 "1000"으로 쓴 메모가 숫자 1000으로
    읽히면 실패다."""
    def as_number(g):
        g["hum_담보매핑"][2][H.index("담당자메모")] = 1000

    lines = [GOOD[0], decision("B2", "다라진단비", "수정", "STD_B", memo="1000"), GOOD[2]]
    grid = make_grid()
    fake = FakeSheets(grid, after_update=as_number)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, lines)
    out = capsys.readouterr().out
    assert code == 1 and body["written"] is True and fake.calls[-1] == "get_rows"
    assert fake.row_requests[-1] == [2, 3, 5]
    assert body["verify"] == {"결과": "불일치", "다른 셀": [
        {"시트행": 3, "급부ID": "B2", "열": "담당자메모", "기대값": "1000", "읽은 값": 1000}]}
    assert "- 시트 3행 B2 담당자메모: 기대값 '1000', 읽은 값 1000" in out


def test_same_compares_value_and_type():
    assert S.same("B1", "B1") and S.same(1, 1) and S.same("", "")
    assert not S.same("1000", 1000) and not S.same(1, 1.0) and not S.same(1, True) and not S.same("", None)


def test_any_error_in_the_file_writes_nothing(monkeypatch, tmp_path, capsys):
    grid = make_grid()
    before = copy.deepcopy(grid)
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, GOOD + [decision("B4", "마바수술비", "승인", "STD_C")])     # 자동확정 행
    assert code == 1 and "batchUpdate" not in fake.calls and grid == before
    assert "아무 셀도 쓰지 않았습니다" in capsys.readouterr().out
    assert body["plan"]["stats"]["오류"] == 1 and body["plan"]["errors"][0]["급부ID"] == "B4"


# ---------- 결정 파일과 실행 조건의 종료 코드 ----------
def no_sheet(monkeypatch):
    """시트에 접속하면 실패하게 한다."""
    def refuse(cls):
        raise AssertionError("시트에 접속하면 안 됩니다")
    monkeypatch.setattr(sheets_io.RestBackend, "from_env", classmethod(refuse))


def test_missing_empty_and_broken_files_exit_2(monkeypatch, tmp_path):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    assert S.main(["--decisions", str(tmp_path / "없는파일.jsonl")]) == 2
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert S.main(["--decisions", str(empty)]) == 2
    blank = tmp_path / "blank.jsonl"
    blank.write_text("﻿\n  \n", encoding="utf-8")
    assert S.main(["--decisions", str(blank)]) == 2
    short = write_decisions(tmp_path, [{"급부ID": "B1", "원시급부명": "가나진단비"}], "short")
    assert S.main(["--decisions", str(short)]) == 2
    broken = tmp_path / "broken.jsonl"
    broken.write_text("{not json\n", encoding="utf-8")
    assert S.main(["--decisions", str(broken)]) == 2
    with pytest.raises(ValueError):
        S.load_decisions(write_decisions(tmp_path, [{**GOOD[0], "검토상태": 1}], "typed"))


def test_file_with_bom_is_read(monkeypatch, tmp_path):
    path = write_decisions(tmp_path, GOOD, bom=True)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert [d["급부ID"] for d in S.load_decisions(path)] == ["B1", "B2", "B3"]
    fake = FakeSheets(make_grid())
    connect(monkeypatch, fake)
    assert S.main(["--decisions", str(path), "--dry-run"]) == 0


def test_bad_decision_date_exits_1_without_writing(monkeypatch, tmp_path):
    grid = make_grid()
    fake = FakeSheets(grid)
    connect(monkeypatch, fake)
    code, body = run(tmp_path, [decision("B1", "가나진단비", "승인", "STD_A", day="2026-02-30")])
    assert code == 1 and "batchUpdate" not in fake.calls and "YYYY-MM-DD" in body["plan"]["errors"][0]["이유"]


@pytest.mark.parametrize("missing", ["GOOGLE_SERVICE_ACCOUNT_JSON", "SPREADSHEET_ID"])
def test_missing_credentials_exit_1(monkeypatch, tmp_path, capsys, missing):
    no_sheet(monkeypatch)
    for key in S.CREDENTIALS:
        monkeypatch.setenv(key, "test")
    monkeypatch.delenv(missing)
    path = write_decisions(tmp_path, GOOD)
    assert S.main(["--decisions", str(path)]) == 1
    assert S.main(["--decisions", str(path), "--dry-run"]) == 1
    assert "접속 정보" in capsys.readouterr().out


def test_snapshot_run_does_not_touch_the_sheet(monkeypatch, tmp_path, capsys):
    no_sheet(monkeypatch)
    snap = tmp_path / "snap"
    snap.mkdir()
    for name, rows in {"hum_표준담보사전": DICTIONARY, "hum_담보매핑": MAPPING}.items():
        (snap / f"{name}.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                                            encoding="utf-8")
    code, body = run(tmp_path, GOOD, "--snapshot", str(snap))
    out = capsys.readouterr().out
    assert code == 0 and body["mode"] == "snapshot" and body["written"] is False
    assert "스냅샷으로 실행" in out and "시트 2행" not in out and "- B1 가나진단비: 검토상태 대기 → 승인" in out


def test_no_work_log_is_written():
    source = (ROOT / "scripts/apply_mapping_decisions.py").read_text(encoding="utf-8")
    assert "WorkLog" not in source and "worklog" not in source and not hasattr(S, "worklog")


# ---------- 저장소의 결정 파일 ----------
def test_repository_decision_file_plans_six_rows_on_the_snapshot(tmp_path):
    path = ROOT / "data/decisions/mapping_decisions_20261210.jsonl"
    result = tmp_path / "plan.json"
    assert S.main(["--decisions", str(path), "--snapshot", str(ROOT / "data/snapshot"), "--result", str(result)]) == 0
    body = json.loads(result.read_text(encoding="utf-8"))["plan"]
    assert body["errors"] == []
    # 스냅샷이 갱신돼 이미 반영된 뒤에는 "이미 반영됨" 6건이 된다
    assert len(body["changes"]) + len(body["skipped"]) == 6
    assert {c["후"]["검토상태"] for c in body["changes"]} <= {"승인", "수정", "대상외"}
    snapshot = {json.loads(l)["급부ID"]: json.loads(l) for l in
                (ROOT / "data/snapshot/hum_담보매핑.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()}
    for c in body["changes"]:
        row = {**snapshot[c["급부ID"]], **c["후"]}
        assert M.settled(row) and check_rows("hum_담보매핑", [row]) == {}
