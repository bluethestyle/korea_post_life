"""2026-12-02 사용자 승인 스키마 변경 다섯 가지의 시험.

A. sys_결합제약.제약묶음키: 같은 대상, 같은 묶음키의 선행가입은 기준 특약 가운데 하나만, 같은 기준, 같은 묶음키의 의무부가는 대상 특약
   가운데 하나만 가입하면 된다.
B. 제약유형 합산연동: 같은 묶음키 행들의 대상 묶음 가입금액 합계 ≤ 기준 묶음 합계 x 제약수치(비율).
C. sys_특약.가입단위만원: 있으면 그 값, 없거나 비면 결합 제약 근거문구("500만원 단위")에서 읽는다.
D. 제약유형 가입불가: 그 종형에서 가입할 수 없는 특약(기준은 주계약).
E. sys_보험료예시.출처구분 허용값 안내장.
그리고 새 열이 없는 사본, 행 패키지, 시트(머리행)와의 호환. 자료는 모두 지어낸 것이다.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "scripts"))

import add_column  # noqa: E402
import test_site as TS  # noqa: E402
import test_site_same_benefit as SBT  # noqa: E402
from postlife.extract import job  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import MemoryBackend, SheetStore, rows_to_values, values_to_rows  # noqa: E402
from postlife.site import combo  # noqa: E402
from postlife.site import same_benefit as SB  # noqa: E402
from postlife.site.model import Cond, Data, load  # noqa: E402
from postlife.validate import ALLOWED, check_row  # noqa: E402

SNAPSHOT = ROOT / "data" / "snapshot"
NEW_COLUMNS = {"sys_특약": "가입단위만원", "sys_결합제약": "제약묶음키"}


# ---------------------------------------------------------------- 스키마와 허용값

def test_new_columns_are_optional_and_at_the_end_of_their_tabs():
    for tab, col in NEW_COLUMNS.items():
        last = TABS[tab].columns[-1]
        assert (last.name, last.required) == (col, False)
    assert TABS["sys_특약"].columns[-1].type == "float" and TABS["sys_결합제약"].columns[-1].type == "str"


def test_allowed_values_have_the_new_kinds_and_source():
    assert {"합산연동", "가입불가"} <= ALLOWED[("sys_결합제약", "제약유형")]
    assert "안내장" in ALLOWED[("sys_보험료예시", "출처구분")]


def rule_row(**kw):
    base = {"제약ID": "R1", "종형ID": "V", "기준특약ID": "V_TA", "대상특약ID": "V_TB", "제약유형": "선행가입"}
    return {**base, **kw}


def test_rule_rows_with_the_new_kinds_pass_and_bad_ones_are_caught():
    assert check_row("sys_결합제약", rule_row(제약유형="합산연동", 제약수치=0.2, 제약단위="비율", 제약묶음키="유사암20")) == []
    assert check_row("sys_결합제약", rule_row(제약유형="가입불가")) == []
    assert check_row("sys_결합제약", rule_row(제약묶음키="G1")) == []
    assert check_row("sys_결합제약", rule_row(제약유형="의무부가", 제약묶음키="G1")) == []
    assert any("제약묶음키는" in p for p in check_row("sys_결합제약", rule_row(제약유형="배타선택", 제약묶음키="G1")))
    assert any("제약묶음키가 비어" in p for p in check_row("sys_결합제약", rule_row(제약유형="합산연동", 제약수치=0.2, 제약단위="비율")))
    assert any("비율" in p for p in check_row("sys_결합제약", rule_row(제약유형="합산연동", 제약수치=200, 제약단위="만원", 제약묶음키="K")))
    assert any("가입불가" in p for p in check_row("sys_결합제약", rule_row(제약유형="가입불가", 제약수치=1, 제약단위="비율")))
    assert any("허용값" in p for p in check_row("sys_결합제약", rule_row(제약유형="동시가입")))


def test_rider_unit_column_type_and_sign():
    rider = {"특약ID": "V_TA", "종형ID": "V", "특약계보키": "A", "담보구분": "선택특약", "원시특약명": "가", "갱신여부": False}
    assert check_row("sys_특약", rider) == []                                   # 열이 없는 행(커밋된 행 패키지 꼴)
    assert check_row("sys_특약", {**rider, "가입단위만원": 500.0}) == []
    assert any("0 이하" in p for p in check_row("sys_특약", {**rider, "가입단위만원": 0}))
    assert any("자료형" in p for p in check_row("sys_특약", {**rider, "가입단위만원": "500만원"}))


def test_premium_source_accepts_the_brochure():
    row = {"보험료행ID": "P1", "특약ID": "V_TA", "가입나이": 40, "성별": "M", "보험기간구분": "20년", "납입기간구분": "20년",
           "기준가입금액만원": 1000.0, "월납보험료원": 12000, "출처구분": "안내장"}
    assert check_row("sys_보험료예시", row) == []
    assert check_row("sys_보험료예시", {**row, "출처구분": "홈페이지"}) != []


# ---------------------------------------------------------------- 특약 조합 계산(combo.evaluate, calc.js)

def model(rules, riders=("main", "a", "b", "c", "d"), mins=None, lim=1000):
    rs = [{"tid": t, "min": (mins or {}).get(t, 100), "max": 1000, "ok": [True], "lim": [lim], "limPend": [False],
           "noCond": False, "benefits": []} for t in riders]
    return {"main": "main", "riders": rs, "rules": rules, "skipped": []}


def R(kind, base, target, num=None, unit=None, group=None):
    out = {"type": kind, "base": base, "target": target, "num": num, "unit": unit, "text": None}
    if group:
        out["group"] = group
    return out


def row_of(result, tid):
    return next(r for r in result["rows"] if r["tid"] == tid)


def codes(result, tid):
    return [x["code"] for x in row_of(result, tid)["reasons"]]


def test_grouped_prior_rule_needs_only_one_of_the_bases():
    m = model([R("선행가입", "a", "c", group="G"), R("선행가입", "b", "c", group="G")])
    assert codes(combo.evaluate(m, 0, {"c": None}), "c") == ["needAny"]
    assert row_of(combo.evaluate(m, 0, {"c": None}), "c")["reasons"][0]["bases"] == ["a", "b"]
    assert row_of(combo.evaluate(m, 0, {"b": None, "c": None}), "c")["on"]
    # 묶음키가 없으면 전처럼 둘 다 있어야 한다
    plain = model([R("선행가입", "a", "c"), R("선행가입", "b", "c")])
    assert codes(combo.evaluate(plain, 0, {"b": None, "c": None}), "c") == ["need"]
    # 묶음에 행이 하나뿐이면 묶음키가 없는 것과 같다
    single = model([R("선행가입", "a", "c", group="G")])
    assert codes(combo.evaluate(single, 0, {"c": None}), "c") == ["need"]


def test_grouped_mandatory_rule_adds_one_target_in_rider_order():
    m = model([R("의무부가", "a", "d", group="K"), R("의무부가", "a", "c", group="K")])
    res = combo.evaluate(m, 0, {"a": None})
    assert row_of(res, "c")["forced"] and not row_of(res, "d")["on"]        # 특약 차례의 첫 특약(c)
    res = combo.evaluate(m, 0, {"a": None, "d": 300})
    assert row_of(res, "d")["on"] and not row_of(res, "c")["on"]            # 고른 특약이 있으면 더 붙이지 않는다
    # 첫 특약이 가입불가이면 그다음 특약
    off = model([R("의무부가", "a", "d", group="K"), R("의무부가", "a", "c", group="K"), R("가입불가", "main", "c")])
    res = combo.evaluate(off, 0, {"a": None})
    assert row_of(res, "d")["forced"] and codes(res, "c") == ["notOffered"]


def test_sum_link_caps_the_target_group_by_the_base_group_total():
    rules = [R("합산연동", b, t, 0.2, "비율", group="S") for b in ("a", "b") for t in ("c", "d")]
    m = model(rules, mins={"c": 0, "d": 0})
    res = combo.evaluate(m, 0, {"a": 1000, "b": 500, "c": None, "d": None})
    assert row_of(res, "c")["amount"] == pytest.approx(300) and row_of(res, "c")["hi"] == pytest.approx(300)
    assert not row_of(res, "d")["on"] and codes(res, "d") == ["belowMin"]   # 한도를 c 가 다 썼다
    res = combo.evaluate(m, 0, {"a": 1000, "b": 500, "c": 100, "d": None})
    assert row_of(res, "d")["amount"] == pytest.approx(200)
    # 기준 묶음에 하나도 가입하지 않으면 고를 수 없다
    assert codes(combo.evaluate(m, 0, {"c": None}), "c") == ["needAny"]


def test_not_offered_rider_cannot_be_chosen():
    res = combo.evaluate(model([R("가입불가", "main", "b")]), 0, {"b": None})
    assert not row_of(res, "b")["on"] and codes(res, "b") == ["notOffered"]


def test_variant_model_keeps_group_key_only_when_present_and_skips_bad_sum_rows():
    b = SBT.Book()
    main = b.rider(SBT.V, "M", "주계약", lo=1000, hi=4000, main=True)
    a = b.rider(SBT.V, "A", "암진단특약", lo=100, hi=4000)
    c = b.rider(SBT.V, "C", "유사암진단특약", lo=100, hi=4000)
    add_rule(b, SBT.V, "선행가입", a, c)
    add_rule(b, SBT.V, "합산연동", a, c, 0.2, "비율", group="S")
    add_rule(b, SBT.V, "합산연동", main, c, 0.2, "비율")              # 묶음키 없는 합산연동은 적용하지 못한다
    add_rule(b, SBT.V, "가입불가", main, a)
    vm = combo.variant_model(Data(b.t), SBT.V, [Cond()])
    assert [(r["type"], "group" in r) for r in vm["rules"]] == [("선행가입", False), ("합산연동", True), ("가입불가", False)]
    assert [r["type"] for r in vm["skipped"]] == ["합산연동"]


@TS.needs_node
def test_calc_js_matches_python_on_the_new_rules():
    sums = [R("합산연동", b, t, 0.2, "비율", group="S") for b in ("a", "b") for t in ("c", "d")]
    models = {
        "묶음선행": model([R("선행가입", "a", "c", group="G"), R("선행가입", "b", "c", group="G"),
                       R("선행가입", "main", "d", 500, "만원", group="H"), R("선행가입", "a", "d", group="H")]),
        "묶음의무": model([R("의무부가", "a", "d", group="K"), R("의무부가", "a", "c", group="K"), R("가입불가", "main", "c"),
                       R("의무부가", "b", "c")]),
        "합산": model(sums, mins={"c": 0, "d": 50}),
        "합산과연동": model(sums + [R("최대연동", "main", "a", 1, "비율"), R("배타선택", "b", "a")], mins={"c": 0}),
        "가입불가": model([R("가입불가", "main", "b"), R("선행가입", "b", "c")]),
    }
    cases = []
    for name, vm in models.items():
        tids = [r["tid"] for r in vm["riders"]]
        for want in ({}, {t: None for t in tids}, {"a": 1000, "b": 500, "c": None, "d": None}, {"c": 100, "d": None},
                     {"a": 300, "c": 2000}, {"b": None, "d": 70}):
            cases.append({"model": name, "k": 0, "want": want})
    TS.assert_same_as_python(models, {}, cases)


# ---------------------------------------------------------------- 같은 보장금액 기준 계산(same_benefit)

def add_rule(b, vid, kind, base, target, num=None, unit=None, text=None, group=None):
    b.t["sys_결합제약"].append(SBT.row("sys_결합제약", 제약ID=f"R{len(b.t['sys_결합제약'])}", 종형ID=vid, 기준특약ID=base,
                                    대상특약ID=target, 제약유형=kind, 제약수치=num, 제약단위=unit, 근거문구=text, 제약묶음키=group))


@pytest.fixture()
def book():
    b = SBT.Book()
    b.main = b.rider(SBT.V, "M", "주계약", lo=1000, hi=4000, main=True)
    b.ben(b.main, None, 1000, 1000)
    b.cond(b.main, SBT.V, 15, 65, 4000)
    return b


def test_unit_column_wins_over_rule_text_and_blank_falls_back(book):
    tid = book.rider(SBT.V, "C", "암보장특약", lo=100, hi=4000)
    book.ben(tid, SBT.SID, 2000, 3000)                       # 666.67만 원 필요
    add_rule(book, SBT.V, "최대연동", book.main, tid, 1, "비율", "주계약 보험가입금액 이내에서 500만원 단위")
    r = book.calc(SBT.V, SBT.SID)
    assert (r["가입단위"], r["가입"]) == (500, 1000)          # 열이 없는 사본: 근거문구
    next(x for x in book.t["sys_특약"] if x["특약ID"] == tid)["가입단위만원"] = None
    assert book.calc(SBT.V, SBT.SID)["가입단위"] == 500       # 빈 열: 근거문구
    next(x for x in book.t["sys_특약"] if x["특약ID"] == tid)["가입단위만원"] = 100.0
    r = book.calc(SBT.V, SBT.SID)
    assert (r["가입단위"], r["가입"]) == (100, 700) and r["올림"] == [SB.UP_UNIT]


def test_not_offered_rider_is_not_computed(book):
    tid = book.rider(SBT.V, "A", "암진단특약", lo=500, hi=4000)
    book.ben(tid, SBT.SID, 1000, 1000)
    add_rule(book, SBT.V, "가입불가", book.main, tid)
    r = book.calc(SBT.V, SBT.SID)
    assert not r["계산"] and r["사유"] == [SB.REASON_NOT_OFFERED]
    # 같은 담보를 주는 다른 특약이 있으면 그 특약으로 계산한다
    other = book.rider(SBT.V, "B", "암진단특약Ⅱ", lo=500, hi=4000)
    book.ben(other, SBT.SID, 1000, 500)
    r = book.calc(SBT.V, SBT.SID)
    assert r["계산"] and r["특약명"] == "암진단특약Ⅱ" and r["가입"] == 2000


def test_required_rider_that_is_not_offered_gets_its_own_verdict(book):
    a = book.rider(SBT.V, "A", "기본특약", lo=100, hi=4000)
    c = book.rider(SBT.V, "C", "암진단특약", lo=500, hi=4000)
    book.ben(c, SBT.SID, 1000, 1000)
    add_rule(book, SBT.V, "선행가입", a, c)
    add_rule(book, SBT.V, "가입불가", book.main, a)
    r = book.calc(SBT.V, SBT.SID)
    x = next(t for t in r["함께"] if t["특약명"] == "기본특약")
    assert x["한도"]["판정"] == SB.LIMIT_NOT_OFFERED and r["종합"] == SB.LIMIT_NOT_OFFERED
    assert "가입할 수 없는 특약이 있습니다" in SB.sentence("암 진단비", 1000.0, [("우체국", r)], SBT.AGE50)
    assert SB.guide(SBT.AGE50)["한도차례"][0] == SB.LIMIT_NOT_OFFERED


def test_grouped_prior_rule_adds_one_base_and_says_so(book):
    a = book.rider(SBT.V, "A", "가특약", lo=100, hi=4000)
    b2 = book.rider(SBT.V, "B", "나특약", lo=300, hi=4000)
    c = book.rider(SBT.V, "C", "암진단특약", lo=500, hi=4000)
    book.ben(c, SBT.SID, 1000, 1000)
    add_rule(book, SBT.V, "선행가입", b2, c, group="G")
    add_rule(book, SBT.V, "선행가입", a, c, group="G")
    r = book.calc(SBT.V, SBT.SID)
    names = [t["특약명"] for t in r["함께"]]
    assert names == ["주계약", "가특약"] and r["함께"][1]["가입"] == 100 and r["함께"][1]["까닭"] == ["선행가입"]
    assert SB.NOTE_GROUP in r["알림"]
    # 묶음키가 없으면 둘 다 넣는다(전과 같다)
    for x in book.t["sys_결합제약"]:
        x["제약묶음키"] = None
    r = book.calc(SBT.V, SBT.SID)
    assert sorted(t["특약명"] for t in r["함께"]) == ["가특약", "나특약", "주계약"] and SB.NOTE_GROUP not in r["알림"]


def test_grouped_mandatory_rule_adds_one_target(book):
    c = book.rider(SBT.V, "C", "암진단특약", lo=500, hi=4000)
    book.ben(c, SBT.SID, 1000, 1000)
    d = book.rider(SBT.V, "D", "다특약", lo=100, hi=4000)
    e = book.rider(SBT.V, "E", "라특약", lo=100, hi=4000)
    add_rule(book, SBT.V, "의무부가", c, e, group="K")
    add_rule(book, SBT.V, "의무부가", c, d, group="K")
    r = book.calc(SBT.V, SBT.SID)
    assert [t["특약명"] for t in r["함께"]] == ["주계약", "다특약"] and r["함께"][1]["까닭"] == ["의무부가"]


def test_sum_link_raises_the_base_group(book):
    """유사암 진단(대상 묶음) 합계는 암 진단(기준 묶음) 합계의 20% 이내. 유사암 1,000만 원이면 암 진단 5,000만 원이 필요하다."""
    ca = book.rider(SBT.V, "A", "암진단특약", lo=1000, hi=6000)
    book.ben(ca, "STD_OTHER", 1000, 1000)
    sim = book.rider(SBT.V, "S", "유사암진단특약", lo=100, hi=3000)
    book.ben(sim, SBT.SID, 1000, 1000)
    add_rule(book, SBT.V, "합산연동", ca, sim, 0.2, "비율", "유사암 합계는 암 합계의 20% 이내", group="유사암")
    r = book.calc(SBT.V, SBT.SID)
    x = next(t for t in r["함께"] if t["특약명"] == "암진단특약")
    assert r["가입"] == 1000 and x["가입"] == pytest.approx(5000) and x["까닭"] == ["합산연동"]
    assert x["근거"] == ["유사암 합계는 암 합계의 20% 이내"] and x["한도"]["판정"] == SB.LIMIT_IN
    assert SB.NOTE_GROUP in r["알림"]                              # 기준 묶음에서 특약 하나를 골랐다
    # 기준 쪽 특약 상한을 넘으면 한도 초과
    next(c for c in book.t["sys_특약"] if c["특약ID"] == ca)["최대가입금액만원"] = 4000
    r = book.calc(SBT.V, SBT.SID)
    assert r["종합"] == SB.LIMIT_OVER


def test_step_benefit_is_flagged(book):
    tid = book.rider(SBT.V, "A", "암진단특약", lo=500, hi=4000)
    bid = book.ben(tid, SBT.SID, 1000, 1000)
    assert SB.NOTE_STEP not in book.calc(SBT.V, SBT.SID)["알림"]
    next(b for b in book.t["sys_급부"] if b["급부ID"] == bid)["지급횟수제한"] = "최초 1회, 가입 후 2년 이상 체증"
    r = book.calc(SBT.V, SBT.SID)
    assert r["계산"] and SB.NOTE_STEP in r["알림"] and r["알림"][-1] == SB.NOTE_STEP


def test_rider_cap_knows_not_offered_and_sum_link(book):
    ca = book.rider(SBT.V, "A", "암진단특약", lo=1000, hi=3000)
    sim = book.rider(SBT.V, "S", "유사암진단특약", lo=100, hi=3000)
    no = book.rider(SBT.V, "N", "1종전용특약", lo=100, hi=3000)
    add_rule(book, SBT.V, "합산연동", ca, sim, 0.2, "비율", group="유사암")
    add_rule(book, SBT.V, "가입불가", book.main, no)
    data = Data(book.t)
    assert not data.rider_cap(no, Cond()).ok and data.not_offered(no) and not data.not_offered(ca)
    assert data.rider_cap(sim, Cond()).amount == pytest.approx(600)


# ---------------------------------------------------------------- 호환: 새 열이 없는 사본, 행 패키지, 시트

def other_shape_copy(tmp_path: Path) -> Path:
    """실제 사본의 임시 사본을 새 열에 대해 반대 상태로 만든다. 사본에 새 열이 있으면(시트에 열을 넣고 주간 마감을 실행한 뒤)
    열을 뺀 예전 사본을, 없으면 빈 값으로 더한 사본을 만든다. 탭마다 모든 행이 같은 상태여야 한다."""
    out = tmp_path / "snap"
    shutil.copytree(SNAPSHOT, out)
    for tab, col in NEW_COLUMNS.items():
        path = out / f"{tab}.jsonl"
        lines = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
        has = {col in x for x in lines}
        assert lines and len(has) == 1, f"{tab}: {col} 열이 있는 행과 없는 행이 섞여 있다"
        if has == {True}:
            if any(x[col] is not None for x in lines):      # 값이 들어온 뒤에는 열이 없는 사본과 결과가 달라도 된다
                pytest.skip(f"{tab}.{col}에 값이 있어 열이 없는 사본과 비교하지 않는다")
            lines = [{k: v for k, v in x.items() if k != col} for x in lines]
        else:
            lines = [{**x, col: None} for x in lines]
        path.write_text("".join(json.dumps(x, ensure_ascii=False, sort_keys=True) + "\n" for x in lines), encoding="utf-8")
    return out


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 사본(data/snapshot)이 없다")
def test_screen_data_is_the_same_with_and_without_the_new_columns(tmp_path):
    from postlife.site import build, console4
    src = ROOT / "proto_src" / "console4"
    before, after = load(SNAPSHOT), load(other_shape_copy(tmp_path))
    assert console4.export_texts(before, src) == console4.export_texts(after, src)
    dump = lambda d: json.dumps(build.payload(d), ensure_ascii=False, sort_keys=True)  # noqa: E731
    assert dump(before) == dump(after)


def test_rows_without_new_keys_are_written_with_blank_cells_in_place():
    rider = {"특약ID": "V_TA", "종형ID": "V", "특약계보키": "A", "담보구분": "선택특약", "원시특약명": "가", "갱신여부": False,
             "최소가입금액만원": 100.0}
    values = rows_to_values(TABS["sys_특약"], [rider])
    assert len(values[0]) == len(TABS["sys_특약"].header) and values[0][-1] == "" and values[0][-4] == 100.0
    back = values_to_rows(TABS["sys_특약"], [TABS["sys_특약"].header] + values)
    assert back[0]["가입단위만원"] is None and back[0]["최소가입금액만원"] == 100.0
    rule = rule_row(제약유형="최대연동", 제약수치=1, 제약단위="비율", 근거문구="글")
    values = rows_to_values(TABS["sys_결합제약"], [rule])
    assert values[0][-2:] == ["글", ""]


def old_header(tab: str) -> list[str]:
    return [h for h in TABS[tab].header if h != NEW_COLUMNS[tab]]


def test_sheet_without_the_column_stops_reads_and_add_column_puts_it_at_the_end():
    """열을 넣기 전 시트는 읽는 단계에서 멈춘다(쓰지 않는다). 열 넣기는 머리행 끝에 빈칸을 넣고 머리글 밖 메모를 지킨다."""
    for tab in NEW_COLUMNS:
        head = old_header(tab)
        old = [head, ["x"] * len(head) + ["메모"]]
        with pytest.raises(ValueError, match="머리행이 정의와 다릅니다"):
            values_to_rows(TABS[tab], old)
        new = add_column.widen(old, TABS[tab].header, NEW_COLUMNS[tab])
        assert new[0] == TABS[tab].header and new[1] == ["x"] * len(head) + ["", "메모"]
        assert add_column.widen(new, TABS[tab].header, NEW_COLUMNS[tab]) is None


def test_replace_variants_before_the_column_writes_nothing():
    data = {name: [TABS[name].header] for name in TABS}
    data["sys_결합제약"] = [old_header("sys_결합제약")]
    backend = MemoryBackend(data)
    store = SheetStore(backend)
    with pytest.raises(ValueError):
        store.replace_variants({"sys_특약": []}, {"V"}, only=["sys_특약"])
    assert not [c for c in backend.calls if c[0] != "get"]


def test_reextraction_keeps_the_unit_column():
    assert "가입단위만원" in job.LIMIT_COLUMNS


@pytest.mark.parametrize("path", sorted((ROOT / "data" / "backfill_rows").glob("*.json")), ids=lambda p: p.name)
def test_committed_row_packages_pass_checks_and_fill_the_new_columns_blank(path):
    package = json.loads(path.read_text(encoding="utf-8"))
    rows = dict(package.get("행") or {})            # 급부 패키지: 탭별 행. 가입조건 패키지: 종형마다 주계약 후보(sys_특약 행)
    if isinstance(package.get("종형"), list):
        rows["sys_특약"] = [r for item in package["종형"] for r in item.get("주계약후보") or []]
    found = 0
    for tab in NEW_COLUMNS:
        for r in rows.get(tab, []):
            found += 1
            assert check_row(tab, r) == [], (tab, r)
            values = rows_to_values(TABS[tab], [r])[0]
            assert len(values) == len(TABS[tab].header)
            assert values[-1] == ("" if r.get(NEW_COLUMNS[tab]) is None else r[NEW_COLUMNS[tab]])
    if not any(rows.get(t) for t in NEW_COLUMNS):
        pytest.skip("이 패키지에는 sys_특약, sys_결합제약 행이 없다")
    assert found
