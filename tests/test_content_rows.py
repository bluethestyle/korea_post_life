"""내용 칸 하나인 표(DB손해보험)의 추출 단위: 이름 검사, 면책 날수, 지급 표기, 비갱신형과 갱신형을 한 번에 적은 이름.

지급사유와 금액, 감액, 한도가 한 칸에 있어 다른 회사의 기준을 그대로 쓰면 바르게 읽은 줄이 걸리고 틀린 줄이 지나간다.
이름과 글은 모두 지어낸 것이다(공시 문서의 글이 아니다).
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import split_pieces  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables as T  # noqa: E402

DB = T.DBINS
FROM = "계약(부활(효력회복))일로부터"


def piece(title, reason, names=(), content=True, covers=None, days=0, index=1):
    rows = tuple(RR.CoverView(RR.number(index, j), n, t, "", 1) for j, (n, t) in enumerate(covers or [(names[0] if names else title, reason)], 1))
    return RR.PieceView(index, title, tuple(names), "특별약관", "", 1, 1, rows, content=content, guide_days=days)


def reading(**values):
    return {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": RR.RATIO, "지급률": 100, **values}


def checks(p, pages=None, **values):
    return RR.machine_checks(p.covers[0], reading(**values), p, pages)


# ---------------------------------------------------------------------------
# 이름 검사
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name", [
    "가나수술비(동일사고당1회지급)", "가나수술비(동일질병당 1회지급)(고지)", "가나수술비(관혈/비관혈)(연간1회한,동일사고당 1회지급)", "가나수술비(1회지급)",
    "가나암진단비(1년감액지급)", "가나암진단비(제외)(소액암1년감액지급)", "가나치료비(연간1회한)(10년지급대상)", "(남성의 경우)가나진단비(남)", "(여성의 경우)가나진단비(여)"])
def test_payment_conditions_in_brackets_are_part_of_the_name(name):
    assert RR.name_problem(piece(name, "▶ 가나한 경우").covers[0], piece(name, "▶ 가나한 경우")) == ""
    other = piece(name, "▶ 가나한 경우", content=False)
    assert RR.name_problem(other.covers[0], other).startswith(RR.HOLD) and RR.name_problem(other.covers[0]).startswith(RR.HOLD)


@pytest.mark.parametrize("name", [
    "가나로 진단된 경우", "1회지급", "가나수술비(가나한 경우 지급)", "가나진단비 1년감액지급", "가나진단비(남성의 경우)", "가나진단비(1년 이후 지급)", "가나비(다라"])
def test_sentences_and_broken_names_are_still_held(name):
    p = piece(name, "▶ 가나한 경우")
    assert RR.name_problem(p.covers[0], p).startswith(RR.HOLD)


def test_diseases_listed_in_brackets_are_not_glued_names():
    reason = "▶ 피보험자가 보험기간 중에 가암으로 진단확정된 경우\n● 지급\n▶ 보험기간 중에 나질환으로 진단확정된 경우"
    listed, glued = piece("체증형가나진단비(가암,나질환)", reason), piece("가암진단비나질환진단비", reason)
    assert RR.name_problem(listed.covers[0], listed) == "" and "이어 붙음" in RR.name_problem(listed.covers[0])
    assert "이어 붙음" in RR.name_problem(glued.covers[0], glued)


# ---------------------------------------------------------------------------
# 면책 날수: 같은 칸의 감액, 입원 일수, 다시 수술하기까지의 날수를 읽지 않는다
# ---------------------------------------------------------------------------

MIXED = "▶ 피보험자가 보장개시일 이후에 가나로 진단되고 1일이상 입원한 경우\n● 가입금액 지급(1회한)단, 90일미만은 5%, 1년미만은 50% 지급"


@pytest.mark.parametrize("reason, days", [
    (MIXED, set()),
    ("▶ 보장개시일 이후에 가나로 진단된 경우 90일미만시 5% 지급", set()),
    ("▶ 가나로 수술한 경우 (다만, 수술을 받고 365일이 경과한 후 같은 질병으로 수술한 경우 새로 지급)", set()),
    ("▶ 재가나암 보장개시일(첫 번째 가나암 진단확정일로부터 그 날을 포함하여 2년이 지난날의 다음날) 이후", set()),
    ("▶ 피보험자가 보장개시일(계약일로부터 90일이 지난날의 다음날) 이후에 가나로 진단된 경우", {90}),
    ("▶ 가나한 경우\n<보장개시일>\n① 가나암 : 계약일로부터 90일이 지난날의 다음날\n② 다라암 : 1회 보험료를 받은 때", {90}),
    ("▶ 보장개시일 이후에 가나한 경우\n* 보장개시일 : 보험계약일로부터 그 날을 포함하여 1년이 지난날", {365}),
    ("▶ 가나한 경우\n● 단, 누수사고는 가입일로부터 90일이 지난 다음날부터 보장", {90}),
])
def test_only_days_counted_from_the_contract_are_waiting_days(reason, days):
    p = piece("가나비", reason)
    assert RR.wait_days_in(p.covers[0], p) == days


def test_a_cut_period_is_not_evidence_for_a_waiting_period():
    p = piece("가나비", MIXED)
    problems, _ = checks(p, 면책일수=1, 보장개시일="보장개시일", 한도=[{"앞말": "없음", "수": 1, "단위": "회"}])
    assert problems == ["숫자없음: 면책일수 1 (조각과 주석에 없고 면책근거쪽이 없음)"]
    # 다른 회사의 기준은 그대로다(같은 글에서 뒤의 날수를 읽는다)
    assert RR.wait_days_in(piece("가나비", MIXED, content=False).covers[0], None) == {1}


# ---------------------------------------------------------------------------
# 특약 이름을 늘어놓은 문단의 날수
# ---------------------------------------------------------------------------

LISTS = {1: "표의 끝", 7: "\n".join([
    "① 회사의 보장개시일은 회사가 청약을 승낙한 때부터입니다. 다만, 먼저 받은 경우",
    "에는 그때를 보장개시일로 봅니다. 단, 가나진단비(제외)(고지)(비갱신형/갱신형), 가나치료비(위, 폐)(비갱신",
    "형/갱신형), 재가나진단비, 이름줄인비(고지)(비갱신형/갱신형), 가나", "7"]),
    8: "\n".join([
        f"수술비(고지)(비갱신형/갱신형) 특별약관의 보장개시일은 {FROM} 90일이 지난날의", "다음날로 합니다.",
        "단, 재가나진단비의 보장개시일은 첫 번째 가나 진단확정일 이후 2년이 지난 날의 다음날로 합니다.",
        f"단, 감기치료비(갱신형)의 보장개시일은 {FROM} 10일이 지난날의 다음날로 합니다.",
        f"단, 생활배상(갱신형)의 누수사고에 대한 보장개시일은 {FROM} 90일이 지난날의 다음날로 합니다.",
        f"단, 첫째비의 보장개시일은 첫 번째 가나 진단확정일 이후 2년, 섞인비의 보장개시일은 {FROM} 90일이 지난날의 다음날로 합니다.",
        f"단, 치매진단비, 요양진단비 특별약관의 보장개시일은 {FROM} 1년이 지난날의 다음날로 합니다.", "8"]),
    9: "\n".join(["○\0가나위로금, 다라위로금", "(상기 특별약관에서 다라암 제외)", "○\0마바위로금, 사아위로금", "- 위 특별약관 중 암에 대하여는 "
                  f"{FROM} 90일이 지난날의 다음날부터입니다.", "- 재가나의 보장개시일은 첫 번째 가나 진단확정일 이후 2년이 지난날의 다음날로 합니다.",
                  f"○ 두번비의 보장개시일은 {FROM} 90일이 지난날의 다음날부터입니다.", f"○ 두번비의 보장개시일은 {FROM} 1년이 지난날의 다음날부터입니다."])}
NAMES = ["가나진단비(제외)(고지)", "가나진단비(제외)(고지)(갱신형)", "가나치료비(위,폐)", "가나수술비(고지)", "가나수술비(고지)(갱신형)", "재가나진단비", "감기치료비(갱신형)", "생활배상(갱신형)",
         "치매진단비", "가나위로금", "마바위로금", "두번비", "섞인비", "가나진단비(고지)", "이름줄인비(제외)(고지)"]


def test_riders_listed_in_a_paragraph_take_the_days_of_that_paragraph():
    out = T.with_wait_notes(LISTS, NAMES, DB)
    got = {n: {(page, d) for page, t in out.items() for m, d in getattr(t, "riders", ()) if m == n} for n in NAMES}
    listed = {(7, 90), (8, 90)}                             # 문단이 걸친 두 쪽 모두
    assert got == {"가나진단비(제외)(고지)": listed, "가나진단비(제외)(고지)(갱신형)": listed, "가나치료비(위,폐)": listed, "가나수술비(고지)": listed,
                   "가나수술비(고지)(갱신형)": listed,
                   "재가나진단비": listed,                    # 진단확정일부터 세는 2년은 날수로 받지 않는다
                   "감기치료비(갱신형)": {(8, 10)}, "치매진단비": {(8, 365)}, "마바위로금": {(9, 90)},
                   "생활배상(갱신형)": set(),                 # 누수사고에만 걸리는 날수
                   "가나위로금": set(),                       # 다음 문단의 날수
                   "섞인비": set(),                          # 한 문단에 진단확정일부터 세는 특약이 함께 있다
                   "두번비": set(),                          # 날수가 문단마다 다르다
                   "가나진단비(고지)": set(), "이름줄인비(제외)(고지)": set()}      # 이름이 다르다
    page = out[8]
    assert RR.wait_days_on_page("가나수술비(고지)", page) == {90} and RR.wait_days_on_page("가나수술비(고지)", LISTS[8]) == set()
    assert RR.wait_days_on_page("보장개시일", page) == set()     # 이름 없는 보장개시일은 어느 특약의 날수도 아니다
    assert "\0" not in "".join(out.values()) and out[1] == "표의 끝"


def test_a_shortened_name_in_the_paragraph_needs_a_written_pair():
    from dataclasses import replace
    pair = replace(DB, wait_list_names=(("이름줄인비(고지)(비갱신형/갱신형)", "이름줄인비(제외)(고지)(비갱신형/갱신형)"),))
    assert RR.wait_days_on_page("이름줄인비(제외)(고지)", T.with_wait_notes(LISTS, NAMES, pair)[7]) == {90}
    assert all(a != b for a, b in DB.wait_list_names)


def test_other_layouts_do_not_read_the_paragraph():
    for layout in (T.SAMSUNGFIRE, T.MERITZ, T.KBLIFE, T.HYUNDAI, T.KBINSURE, None):
        assert T.with_wait_notes(LISTS, NAMES, layout) == LISTS


def test_the_rider_days_back_the_value_and_flag_a_missing_one():
    pages = T.with_wait_notes(LISTS, NAMES, DB)
    raw = [piece("가나수술비(고지)(비갱신형/갱신형)", MIXED, ("가나수술비(고지)", "가나수술비(고지)(갱신형)"), content=False),
           piece("다라수술비", MIXED, content=False, index=2)]
    mine, other = RR.for_layout(raw, DB, pages)
    assert (mine.content, mine.guide_days, other.content, other.guide_days) == (True, 90, True, 0)
    once = {"한도": [{"앞말": "없음", "수": 1, "단위": "회"}],
            "감액": [{"기간": 90, "단위": "일", "값": 5, "값기준": "보험금"}, {"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]}
    right = {**once, "면책일수": 90, "보장개시일": "보장개시일"}
    assert checks(mine, pages, **right) == ([], []) and checks(mine, pages, **right, 면책근거쪽=8) == ([], [])
    assert checks(mine, pages, **right, 면책근거쪽=9)[0] and checks(mine, pages, **{**right, "면책일수": 365})[0]
    assert checks(other, pages, **right)[0] and checks(other, pages, **right, 면책근거쪽=8)[0]       # 다른 특약의 날수
    assert any("보장개시일 문단" in m for m in checks(mine, pages, **once)[1]) and checks(other, pages, **once) == ([], [])
    assert RR.for_layout(raw, T.KBINSURE, pages) == raw == RR.for_layout(raw, None, pages)
    assert [RR.cover_fingerprint(p, p.covers[0]) for p in (mine, other)] == [RR.cover_fingerprint(p, p.covers[0]) for p in raw]


def test_the_comparison_uses_the_same_rules_as_the_loader(tmp_path, capsys):
    text = "▶ 피보험자가 보장개시일 이후에 가나로 진단되고 통원한 경우\n● 가입금액지급(통원당 1일 1회한, 연간30회한)"
    riders = [T.Rider("가나수술비(고지)(비갱신형/갱신형)", (T.Cover("가나수술비(고지)", text, "", 1),), 1, 1, "특별약관", "", "", False,
                      ("가나수술비(고지)", "가나수술비(고지)(갱신형)"))]
    data = T.riders_to_json(riders, {"문서": "가상_요약서", "꼴": "dbins"})
    [bundle] = split_pieces.split(data, "T")
    value = reading(면책일수=90, 보장개시일="보장개시일", 면책근거쪽=7, 지급단위="1회당", 한도=[{"앞말": "연간", "수": 30, "단위": "회"}])
    files = {"pieces.json": data, "b.json": bundle, "pages.json": LISTS,
             **{f"{r}.json": {"형식": RR.FORMAT, "묶음": bundle["묶음"], "판독자": r, "값": [value]} for r in ("sonnet", "opus")}}
    for name, content in files.items():
        (tmp_path / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    C.main([str(tmp_path / "b.json"), "--a", str(tmp_path / "sonnet.json"), "--b", str(tmp_path / "opus.json"), "--readers", "sonnet", "opus",
            "--pieces", str(tmp_path / "pieces.json"), "--page-text", str(tmp_path / "pages.json"), "--out", str(tmp_path / "out.jsonl")])
    capsys.readouterr()
    [line] = [json.loads(x) for x in (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()]
    assert line["자동판정"] == RR.CONFIRMED, line["기계검사"]


# ---------------------------------------------------------------------------
# 지급 표기
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, cut", [
    ("● 가입금액에 후유장해지급률을 곱한 금액", "× 후유장해지급률"), ("● 가입금액의 3% ~ 100% 지급", "가입금액의 3% ~ 100%"),
    ("● 가입금액의 20% - 100% 지급", "가입금액의 20% - 100%"), ("● 가입금액의 50% 지급", None), ("● 가입금액의 3% ~ 10% 지급", None),
    ("▶ 후유장해(3%~100%)가 발생한 경우\n● 가입금액 지급", None)])
def test_disability_rate_is_written_without_a_multiplication_sign(text, cut):
    p = piece("가나후유장해", text)
    assert RR.times_phrase(p.covers[0], p) == cut and RR.times_phrase(p.covers[0]) is None
    assert ("구절없음: 지급률곱" in checks(p, 지급률곱=True)[0]) is (cut is None)


def test_paid_per_visit_with_a_daily_limit():
    p = piece("가나통원비", "▶ 통원한 경우\n● 가입금액지급(통원당 1일 1회한, 연간30회한)")
    limit = {"한도": [{"앞말": "연간", "수": 30, "단위": "회"}]}
    assert checks(p, 지급단위="1회당", **limit) == ([], []) and checks(p, 지급단위="1일당", **limit)[0]
    assert RR.unit_phrase("1회당", p.covers[0]) is None


def test_rates_left_out_of_the_reading_are_shown():
    """지급금액 칸이 없어 금액 줄("●")에서 본다. 암 100%와 유사암 20%를 100% 하나로 적은 줄이 두 판독에서 같아도 확정되지 않는다."""
    p = piece("가나치료비", "▶ 가나암(3% 이상)으로 치료한 경우 7% 수치\n● 가나암 : 가입금액의 100% 지급\n● 다라암 : 가입금액의 20% 지급")
    assert checks(p)[1] == ["남은 숫자: 20%"]
    assert RR.leftovers(reading(), p.covers[0]) == []
    single = piece("가나치료비", "▶ 치료한 경우\n● 가입금액의 100% 지급 단, 1년미만은 가입금액의 50% 지급")
    assert checks(single, 감액=[{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}])[1] == []


# ---------------------------------------------------------------------------
# 비갱신형과 갱신형을 한 번에 적은 이름
# ---------------------------------------------------------------------------

def test_a_variant_takes_one_of_the_two_names():
    pair = piece("가나비(고지)(비갱신형/갱신형)", "▶ 가나한 경우\n● 가입금액 지급", ("가나비(고지)", "가나비(고지)(갱신형)"))
    split = piece("다라비(비갱신형/갱신형)", "", ("다라비", "다라비(갱신형)"), covers=[("다라비(수술)", "▶ 수술\n● 가입금액 지급"), ("다라비(입원)", "▶ 입원\n● 가입금액 지급")], index=2)
    only = piece("마바비(갱신형)", "▶ 마바한 경우\n● 가입금액 지급", index=3)
    slash = piece("가비/나비", "▶ 가나한 경우\n● 가입금액 지급", ("가비", "나비"), index=4)        # 다른 까닭으로 이름이 둘인 추출 단위는 그대로다
    fixed = RR.pick_renewal([pair, split, only, slash], False)
    assert [p.names for p in fixed] == [("가나비(고지)",), ("다라비",), (), ("가비", "나비")] and fixed[2:] == [only, slash]
    renewal = RR.pick_renewal([pair, split], True)
    assert [p.names for p in renewal] == [("가나비(고지)(갱신형)",), ("다라비(갱신형)",)]
    assert [c.name for p in renewal for c in p.covers] == ["가나비(고지)(갱신형)", "다라비(수술)", "다라비(입원)"]
    readings = {c.number: reading(번호=c.number) for p in fixed for c in p.covers}
    built = RR.build_rows("DB_X", fixed[:3], readings, {"마바비(갱신형)": 10})
    assert [(r["원시특약명"], r["갱신여부"], r["갱신주기년"]) for r in built.riders] == [
        ("가나비(고지)", False, None), ("다라비", False, None), ("마바비(갱신형)", True, 10)]
    assert [b["원시급부명"] for b in built.benefits] == ["가나비(고지)", "다라비(수술)", "다라비(입원)", "마바비(갱신형)"]


def test_two_benefits_under_one_name_are_told_apart_by_their_target():
    p = piece("가나사망·후유장해", "", covers=[("가나사망·후유장해", "▶ 피보험자가 사망한 경우\n● 가입금액 지급"),
                                            ("가나사망·후유장해", "▶ 피보험자가 후유장해가 발생한 경우\n● 가입금액의 3% ~ 100% 지급")])
    readings = {"R001-1": reading(대상="사망"), "R001-2": reading(번호="R001-2", 대상="후유장해", 지급률곱=True)}
    built = RR.build_rows("DB_X", [p], readings)
    assert [(b["원시급부명"], b["지급횟수제한"]) for b in built.benefits] == [
        ("가나사망·후유장해(사망)", None), ("가나사망·후유장해(후유장해)", "가입금액의 3% ~ 100%")]
    assert RR.build_rows("DB_X", [p], {**readings, "R001-1": reading()}).benefits == []       # 대상이 비면 만들지 않는다


# ---------------------------------------------------------------------------
# 지급단위와 감액의 표기, 세부보장 여럿이 함께 쓰는 금액표
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name, paid, unit, phrase", [
    ("가나수술비", "보험가입금액 지급(매 수술시)", "1회당", "매 수술시"), ("가나수술비", "보험가입금액 지급(매수술시마다)", "1회당", "매수술시마다"),
    ("가나수술비(수술시)(매회지급)", "보험가입금액 지급(매회지급)", "1회당", "매회지급"),
    ("가나수술비(동일사고당 1회지급)", "보험가입금액 지급", "1사고당", "동일사고당 1회지급"), ("가나입원일당(1일이상30일한도)", "보험가입금액 지급", "1일당", "입원일당")])
def test_payment_units_of_this_layout(name, paid, unit, phrase):
    p, other = (piece(name, f"▶ 가나한 경우\n● {paid}", content=c) for c in (True, False))
    assert checks(p, 지급단위=unit)[0] == [] and RR.unit_phrase(unit, p.covers[0], p) == phrase
    assert checks(other, 지급단위=unit)[0] == [f"구절없음: 지급단위 {unit}"]


def test_a_benefit_limited_per_illness_is_not_paid_per_accident():
    p = piece("가나수술비(동일질병당 1회지급)", "▶ 가나한 경우\n● 보험가입금액 지급(동일질병당 1회지급)")
    assert checks(p, 지급단위="1사고당")[0] == ["구절없음: 지급단위 1사고당"]


def test_a_reduction_for_one_part_is_found_on_the_line_of_that_part():
    reason = "▶ 피보험자가 1~5종 수술을 받은 경우\n● 4종 : 가나비(4종) 보험가입금액 지급\n● 5종 : 가나비(5종) 보험가입금액 지급(단, 가입후 90일미만은 보험가입금액의 10% 지급)"
    cut = dict(감액=[{"기간": 90, "단위": "일", "값": 10, "값기준": "보험금"}], 감액대상="5종", 꼴=RR.NO_ROW, 행없음사유="종구분별가입금액", 지급률=None)
    p, other = (piece("가나비(1-5종)", reason, content=c) for c in (True, False))
    assert checks(p, **cut) == ([], []) and RR.exception_cell(reading(**cut), p.covers[0], p)[0].startswith("5종 : 가나비(5종)")
    assert checks(other, **cut)[0] == ["구절없음: 감액대상 5종"]
    assert checks(p, **{**cut, "감액대상": "4종"})[0] == ["구절없음: 감액대상 4종"]


def test_a_reduction_in_brackets_after_the_full_rate_is_not_cut_at_the_bracket():
    """"대상 - 100% 지급(단, 기간별 비율)"에서 "(단," 앞의 조각이 대상과 비율을 모두 가져도 줄 전체를 쓴다. 내용 칸 하나인 표에서만 그렇다."""
    line = "가나질환 - 가입금액의 100% 지급(단, 6개월미만은 25%, 1년미만은 50% 지급)"
    reason = f"▶ 피보험자가 가나질환 또는 다라질환으로 치료받은 경우\n● {line}\n● 다라질환 - 가입금액의 100% 지급"
    p, other = (piece("가나치료비", reason, content=c) for c in (True, False))
    cut = reading(감액대상="가나질환")
    assert RR.exception_cell(cut, p.covers[0], p) == (line, [])
    assert RR.exception_cell(cut, other.covers[0], other) == RR.exception_cell(cut, other.covers[0], None) == ("● 가나질환 - 가입금액의 100% 지급(", [])


@pytest.mark.parametrize("line, phrase", [
    ("가나질환(다라 제외) - 가입금액의 50% 지급, 단, 1년이상은 100% 지급", "가나질환(다라 제외) - 가입금액의 50% 지급"),      # 괄호가 닫힌 조각
    ("마바 지급(가나질환은 1년미만 50% 지급)", "가나질환은 1년미만 50% 지급"),                                              # 괄호 안의 조각
    ("가나질환 - 1년미만 50% 지급", "가나질환 - 1년미만 50% 지급")])
def test_a_clause_with_closed_brackets_is_still_the_shortest_one(line, phrase):
    for content in (True, False):
        p = piece("가나치료비", f"▶ 피보험자가 치료받은 경우\n● {line}", content=content)
        cell = RR.exception_cell(reading(감액대상="가나질환"), p.covers[0], p)[0]
        assert cell.removeprefix("● ") == phrase


SHARED = ("▶ 피보험자가 가나한 경우\n● 세부보장별 아래의 금액 지급\n· 세부보장 구분: 지급금액\n· 가나(1회한),다라(1회한): 보험계약일로부터 1년미만 보험가입금액의 50%\n"
          "· 가나(1회한),다라(1회한): 보험계약일로부터 1년이상 보험가입금액의 100%\n· 마바사(1회한): 보험가입금액의 100%")
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}]
ONCE = [{"앞말": "없음", "수": 1, "단위": "회"}]


def shared(names, reason=SHARED, title="통합가나진단비", content=True):
    return piece(title, "", content=content, covers=[(n, reason) for n in names])


def at(p, i, **values):
    return RR.machine_checks(p.covers[i], reading(**{"번호": p.covers[i].number, **values}), p)


def test_a_coverage_is_checked_against_its_own_rows_of_the_shared_table():
    names = ["통합가나진단비(가나나)", "통합가나진단비(다라라)", "통합가나진단비(마바사)"]
    reason = SHARED.replace("가나(1", "가나나(1").replace("다라(1", "다라라(1")
    p = shared(names, reason)
    assert at(p, 2, 한도=ONCE) == ([], [])                        # 감액이 없는 세부보장에 다른 세부보장의 1년미만 50%가 걸리지 않는다
    assert at(p, 0, 한도=ONCE, 감액=HALF) == ([], [])
    assert "빠진 값: 감액을 가리키는 말이 있는데 감액이 비어 있음" in at(p, 0, 한도=ONCE)[1]          # 제 줄의 감액을 빠뜨리면 그대로 걸린다
    assert "마바사" in RR.own_reason(p.covers[2], p) and "가나나" not in RR.own_reason(p.covers[2], p)
    off = shared(names, reason, content=False)
    assert RR.own_reason(off.covers[2], off) == reason and at(off, 2, 한도=ONCE)[1]


@pytest.mark.parametrize("names", [["통합가나진단비(가나)", "통합가나진단비(마바)"], ["통합가나진단비(마바사)", "통합가나진단비(차카타)"], ["통합가나진단비"]])
def test_the_whole_table_is_used_when_the_rows_cannot_be_told_apart(names):
    p = shared(names)               # 남는 낱말이 짧다, 표에 제 이름의 줄이 없다, 세부보장이 하나다
    assert all(RR.own_reason(c, p) == SHARED for c in p.covers[-1:])


def test_full_payment_periods_are_not_a_hint_of_a_reduction():
    steps = "▶ 가나한 경우\n● 입원1일당\n- 보험계약일로부터 5년미만 : 보험가입금액의 100%지급\n- 보험계약일로부터 5년이상 10년미만 : 보험가입금액의 120%지급"
    values = dict(꼴=RR.NO_ROW, 행없음사유="경과기간별지급률", 지급률=None)
    assert checks(piece("가나일당", steps), **values) == ([], [])
    assert checks(piece("가나일당", steps, content=False), **values)[1] and checks(piece("가나일당", steps + "\n- 1년미만 : 보험가입금액의 50%"), **values)[1]


def test_the_count_in_the_coverage_name_overrides_the_rider_name():
    names = ["가나치료비(1종류)(최초1회한)", "가나치료비(1종류)(연간1회한)"]
    first = [{"앞말": "최초", "수": 1, "단위": "회"}]
    p, off = (shared(names, "▶ 가나한 경우\n● 보험가입금액 지급", "가나치료비(개수별)(연간1회한)", content=c) for c in (True, False))
    assert at(p, 0, 한도=first) == ([], []) and at(off, 0, 한도=first)[1]
    assert "이름 표식: 이름에 최초 1회 한도가 있는데 한도에 없음" in at(p, 0)[1]
    bare = shared(["가나치료비(1종류)"], "▶ 가나한 경우\n● 보험가입금액 지급", "가나치료비(개수별)(연간1회한)")
    assert "이름 표식: 이름에 연간 1회 한도가 있는데 한도에 없음" in at(bare, 0)[1]         # 세부보장 이름에 횟수가 없으면 특약 이름을 본다


MONEY = ("▶ 가나한 경우 다음과 같이 지급\n· 연간 총 지급액 한도\n· 보험계약일로부터 1년미만: 보험계약일로부터 1년이상\n· 1천만원: 2천만원\n· 구분: 지급횟수 지급금액\n"
         "· 구분: 지급횟수 보험계약일로부터 1년미만 보험계약일로부터 1년이상\n· 가수술: 수술당 {a}만원 1,500만원\n· 나치료: 치료당 50만원 100만원\n"
         "② 갱신형(갱신계약)의 경우\n· 구분: 지급횟수 지급금액\n· 가수술: 수술당 1,500만원\n· 나치료: 치료당 100만원")


def test_a_reduction_written_as_two_amounts_is_checked_by_their_ratio():
    values = dict(꼴=RR.NO_ROW, 행없음사유="항목별금액표", 지급률=None, 감액=[{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}])
    ok = piece("가나비", MONEY.format(a=750))
    assert checks(ok, **values) == ([], []) and RR.no_row_cut(reading(**values), ok.covers[0], ok) == ""
    assert checks(piece("가나비", MONEY.format(a=700)), **values)[0] == ["숫자없음: 감액 값 50%"]        # 한 줄이라도 비율이 다르면 받지 않는다
    assert checks(piece("가나비", MONEY.format(a=750), content=False), **values)[0] == ["숫자없음: 감액 값 50%"]
    other = {**values, "감액": [{"기간": 90, "단위": "일", "값": 50, "값기준": "보험금"}]}
    assert checks(ok, **other)[0] == ["숫자없음: 감액 기간 90일", "숫자없음: 감액 값 50%"]
