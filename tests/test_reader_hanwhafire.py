"""한화손해보험 추출 단위에 붙이는 기준(hanwhafire.py): 급부 표 밖의 면책과 감액 표, 셀의 면책과 감액, 한도와 지급률의 기계 검사, 종형에 넣을 특약 이름.

테스트 자료는 문구의 짜임만 본떠 지어낸 것이다. 네트워크와 PDF 없이 돈다.
"""
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from postlife.extract import hanwhafire as HF
from postlife.extract import reader_rows as RR
from postlife.extract import tables

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_readers as C  # noqa: E402

HW = tables.HANWHAFIRE
AFTER = "보장개시일 이후에 “가나”로 확정된 경우"
DAYS = "※ 보장개시일은 계약일부터 90일이 지난 날의 다음날"
CUT = "※ 계약일부터 1년 미만인 경우에는 보험가입금액의 50% 지급"
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}]
HALF_PAID = [{**HALF[0], "값기준": "보험금"}]
WAIT = {"면책일수": 90, "보장개시일": "보장개시일"}
FIRST = [{"앞말": "최초", "수": 1, "단위": "회"}]
GUIDE_HEAD = ["보 장 명", None, "보험가입금액 대비\n지급금액", "(최초)계약일과\n면책기간", "1년 미만\n50%감액지급"]


def row(names=("가나진단비",), days=90, **values):
    return HF.GuideRow(**{"page": 3, "names": tuple(HF._key(n) for n in names), "covers": (), "items": (), "target": "", "days": days, **values})


def pieces(*covers, title="가나진단비", names=(), rows=(), layout=HW):
    """covers는 (지급사유, 지급금액, 이름)이거나 지급사유다."""
    made = []
    for j, c in enumerate(covers, 1):
        reason, amount, name = c if isinstance(c, tuple) else (c, "보험가입금액", title)
        made.append(RR.CoverView(f"R001-{j}", name, reason, amount, 70))
    page = HF.GuidePage("")
    page.rows = tuple(rows)
    return C.with_layout([RR.PieceView(1, title, tuple(names), "특별약관", "", 70, 70, tuple(made))], layout, {1: page})


def checks(piece, at=0, **values):
    v = {**RR.DEFAULTS, "번호": piece.covers[at].number, "쪽": 70, "꼴": RR.RATIO, "지급률": 100, **values}
    if v["꼴"] == RR.NO_ROW:
        v["지급률"] = None
    return RR.machine_checks(piece.covers[at], v, piece)


def flagged(piece, at=0, **values):
    return " / ".join(sum(checks(piece, at, **values), []))


# ---------------------------------------------------------------------------
# 표 밖의 표
# ---------------------------------------------------------------------------

KNOWN = {HF._key(n) for n in ("가나진단비(간편)", "가나진단비", "통합가나진단비", "가나치료비(1회한)", "가나치료비(1회한)(갱신형)")}


@pytest.mark.parametrize("cell, names", [
    ("가나진단비(간\n편)(갱신형 포함)\n가나진단비(갱신형\n포함)", ("가나진단비간편", "가나진단비")),
    ("(독립특별약관)가나치료비(1회한) 특별약관", ("가나치료비1회한",)),
    ("가나치료비(1회한)(갱신형)", ("가나치료비1회한갱신형",)),                      # 짧은 이름을 먼저 자르지 않는다
    ("가나치료비(1회한", ("가나치료비1회한",)),                                    # 원문이 닫는 괄호를 빠뜨린 이름
    ("통합가나진단비", ("통합가나진단비",)),
])
def test_a_name_cell_is_cut_into_known_names(cell, names):
    assert HF.split_names(cell, KNOWN, ()) == (names, ())


@pytest.mark.parametrize("cell", ["다라가나진단비", "가나진단비(다라)", "가나진단비 라마수술비", ""])
def test_a_cell_with_unknown_words_gives_no_name(cell):
    """이름의 일부만 맞는 다른 특약의 날수를 붙이지 않는다."""
    assert HF.split_names(cell, KNOWN, ()) is None


def test_rows_keep_the_values_of_merged_cells():
    rows = [["보 장 명", None, None, "보험가입금액 대비\n지급금액", "면책기간", "50%감액지급"],
            ["가나치료비\n(1회한)", "가 치료", "암\n※갑암 제외", "100%", "90일", "X"],
            [None, None, "갑암", "20%", None, None],
            [None, "나 치료", None, "60%", "X", None],
            ["모르는특약", None, "암", "100%", "90일", "O"],
            ["가나진단비", None, "암", "(2회) 100%\n(3회) 50%", "90일", "O"]]
    found, lost = HF.guide_rows([(8, rows)], {}, ["가나치료비(1회한)", "가나진단비"], [])
    assert [(r.names[0], r.items, r.target, r.percent, r.days, r.cut) for r in found] == [
        ("가나치료비1회한", ("가치료",), "암※갑암제외", (100,), 90, False), ("가나치료비1회한", ("가치료",), "갑암", (20,), 90, False),
        ("가나치료비1회한", ("나치료",), "갑암", (60,), 0, False), ("가나진단비", (), "암", (100, 50), 90, True)]
    assert lost == ["모르는특약"] and {r.page for r in found} == {8}


def test_a_table_can_list_covers_and_sentences_can_name_one_rider():
    head = ["보 장 명", None, "보장개시일"]
    rows = [head, ["가나치료비 특별약관", "가나치료비(다라검사)\n가나치료비(마바검사)", "계약일"],
            [None, "가나치료비(사아검사)", "계약일부터 그 날을 포함하여 90일이 지난 날의 다음날"], ["1종", None, "90일"]]
    pages = {127: "2) 라마진단비(갱신형) 특별약관의 보장개시일은 계약일부터 1년이 지난\n날의 다음날.\n3) 모르는진단비 특별약관의 보장개시일은 계약일부터 7일이 지난 날의 다음날"}
    found, lost = HF.guide_rows([(125, rows)], pages, ["가나치료비 특별약관", "라마진단비(갱신형)"], ["가나치료비(다라검사)", "가나치료비(마바검사)", "가나치료비(사아검사)", "1종"])
    assert [(r.names, len(r.covers), r.days, r.cut) for r in found] == [(("가나치료비",), 2, 0, None), (("가나치료비",), 1, 90, None), (("라마진단비갱신형",), 0, 365, None)]
    assert lost == ["1종"]                                          # 특약마다 있는 짧은 세부보장 이름으로는 찾지 않는다


def test_guides_are_read_only_for_this_layout(monkeypatch):
    piece = RR.PieceView(1, "가나진단비", (), "", "", 1, 1, (RR.CoverView("R001-1", "가나진단비", AFTER, "보험가입금액", 1),))
    monkeypatch.setattr(HF, "_guide_tables", lambda pdf, pages: [(3, [GUIDE_HEAD, ["가나진단비", "암", "100%", "90일", "O"]])])
    pages = HF.with_guides("가나.pdf", {3: "글", 2: "앞"}, [piece], HW)
    assert pages == {2: "앞", 3: "글"} and [r.days for r in pages[2].rows] == [90]
    [out] = C.with_layout([piece], HW, pages)
    assert out.house.rows == pages[2].rows and RR.cover_fingerprint(out, out.covers[0]) == RR.cover_fingerprint(piece, piece.covers[0])
    assert not hasattr(HF.with_guides(None, {2: "앞"}, [piece], HW)[2], "rows")
    for layout in (x for name, x in tables.LAYOUTS.items() if name != "hanwhafire"):
        assert not hasattr(HF.with_guides("가나.pdf", {2: "앞"}, [piece], layout)[2], "rows") and HF.with_rules([piece], layout, pages) == [piece]


def test_the_comparing_tool_reads_the_same_tables(monkeypatch, tmp_path):
    data = {"형식": RR.PIECES_FORMAT, "출처": {"꼴": "hanwhafire", "문서": "가나_상품요약서"},
            "조각": [{"특별약관": "가나진단비", "첫쪽": 1, "끝쪽": 1, "세부보장": [{"보장명": "가나진단비", "지급사유": AFTER, "지급금액": "보험가입금액", "쪽": 1}]}]}
    seen = []
    monkeypatch.setattr(HF, "with_guides", lambda pdf, pages, found, layout: seen.append((pdf, [p.title for p in found])) or pages)
    C.page_texts_of(data, {1: "글"}, {"상품": []}, tmp_path)
    C.page_texts_of(data, {1: "글"})
    assert seen == [(tmp_path / "가나_상품요약서.pdf", ["가나진단비"]), (None, ["가나진단비"])]


# ---------------------------------------------------------------------------
# 면책
# ---------------------------------------------------------------------------

def test_days_come_from_the_cell_when_the_reason_points_to_the_start():
    [p] = pieces(f"{AFTER}\n{DAYS}")
    assert checks(p, **WAIT) == ([], [])
    assert "면책일수가 0" in flagged(p) and "90일" in flagged(p, 면책일수=180, 보장개시일="보장개시일")
    assert "하나만 있음" in flagged(p, 면책일수=90) and "낱말없음" in flagged(p, 면책일수=90, 보장개시일="가나보장개시일")


@pytest.mark.parametrize("said", [
    "※ “가나”의 보장개시일은 늘 보험계약일로부터 그 날을 포함하여 90일이 지난날의 다음날", "풀이 표시가 없는 줄: “가나”의 보장개시일은 계약일부터 90일이 지난날의 다음날",
    "※ 보장개시일은 “다라”면 계약일부터 그 날을 포함하여 계약일부터 그 날을 포함하여 90일이 지난 날의 다음날"])
def test_every_wording_of_the_ninety_days_is_read(said):
    assert checks(pieces(f"{AFTER}\n{said}")[0], **WAIT)[0] == []


@pytest.mark.parametrize("said", ["※ 보장개시일은 약관에서 정함", "※ 보장개시일은 약관에서 정함. 해지는 계약일부터 90일이 지난 날의 다음날", "※ 보장개시일은 진단확정일부터 90일이 지난 날의 다음날", "※ 보장개시일은 계약일부터 90일이 지나지 않은 날",
                                  "※ 보장개시일은 계약일부터 90일이 지나기 전", CUT, "※ 치료를 받고 365일이 지난 날의 다음날부터 다시 지급"])
def test_other_periods_are_not_waiting_days(said):
    """앞선 진단일부터 세는 날수, 부정형, 감액 기간, 재치료 기간은 면책 날수가 아니다. 날수를 모르는 줄은 0도 표시한다."""
    [p] = pieces(f"{AFTER}\n{said}")
    assert p.house.wait(p.covers[0]).days is None
    assert "날수가 없음" in " ".join(checks(p, **WAIT)[0]) and "날수가 없음" in " ".join(checks(p)[1])


def test_a_note_for_the_whole_table_does_not_reach_rows_paid_from_the_contract_day():
    """특정유사암 줄처럼 "보험기간 중에"로 시작하는 줄에도 표 전체의 풀이가 붙어 있다. 표 밖의 표가 계약일이라고 하면 0이고, 표에 없으면 정하지 않는다."""
    reason = f"보험기간 중에 “특정유사암”으로 확정된 경우\n{DAYS}"
    [p] = pieces(reason, rows=[row(days=0)])
    assert checks(p) == ([], []) and "계약일부터 보장함" in flagged(p, **WAIT)
    [alone] = pieces(reason)
    assert alone.house.wait(alone.covers[0]).days is None
    [listed] = pieces(reason, rows=[row(days=90)])                  # 지급사유에 없어도 표가 이 특약을 90일로 정했다
    assert checks(listed, **WAIT) == ([], []) and "면책일수가 0" in flagged(listed)


def test_days_can_be_only_in_the_other_table_and_never_from_another_rider():
    [p] = pieces(AFTER, rows=[row(days=90)])
    assert checks(p, **WAIT) == ([], []) and "면책일수가 0" in flagged(p)
    [other] = pieces(AFTER, rows=[row(("통합가나진단비",)), row(("가나진단비(간편)",))])
    assert other.house.rows == () and "날수가 없음" in flagged(other, **WAIT)


def test_two_tables_of_one_document_must_agree():
    [p] = pieces(f"{AFTER}\n{DAYS}", rows=[row(days=0)])
    assert "두 표가 다름" in flagged(p, **WAIT) and "두 표가 다름" in flagged(p)


def test_covers_and_treatments_pick_their_own_rows():
    rows = [row(items=("비급여(전액)가치료",), target="암※갑상선암제외", days=90), row(items=("비급여(전액)가치료",), target="기타피부암,갑상선암", days=0),
            row(items=("암진단",), target="암", days=60)]
    first, second, third = "보장개시일 이후에 “암”으로 확정되고 “비급여(전액) 가 치료”를 받은 경우", "“특정유사암”으로 확정되고 “비급여(전액) 가 치료”를 받은 경우", "보장개시일 이후에 “암”으로 확정된 경우"
    [p] = pieces(first, second, third, rows=rows)
    assert [p.house.wait(c) for c in p.covers] == [HF.Wait(90), HF.Wait(0), HF.Wait(60)]
    named = [row(covers=(HF._key("가나치료비(다라검사)"),), days=0), row(covers=(HF._key("가나치료비(마바검사)"),), days=90)]
    [q] = pieces(("검사를 받은 경우", "보험가입금액", "가나치료비(다라검사)"), (AFTER, "보험가입금액", "가나치료비(마바검사)"), (AFTER, "보험가입금액", "가나치료비(사아검사)"), rows=named)
    assert [q.house.wait(c).days for c in q.covers] == [0, 90, None]        # 표에 없는 세부보장은 다른 세부보장의 날수를 쓰지 않는다


@pytest.mark.parametrize("reason, rows", [
    ("보장개시일 이후 “암(특정유사암포함)”으로 확정된 경우", [row(target="암(갑상선암제외)"), row(target="갑상선암", days=0)]),
    (f"{AFTER}\n{DAYS}(“갑상선암”은 보험계약일부터 보장이 개시됨)", []),
    (f"{AFTER}\n※ 보장개시일은 “다라사고”면 계약일부터 90일이 지난 날의 다음날이고, 그 사고가 아닌 경우에는 계약일로 함", []),
    (f"아래 사고가 난 경우\n▷ {AFTER}\n▷ “다라”로 확정된 경우\n{DAYS}", [])])
def test_rows_with_a_target_covered_from_the_contract_day_need_the_notice(reason, rows):
    [p] = pieces(reason, rows=rows)
    assert checks(p, **WAIT, 주의=["면책예외"]) == ([], []) and "면책예외가 없음" in flagged(p, **WAIT)
    assert "면책예외가 있는데" in flagged(pieces(f"{AFTER}\n{DAYS}")[0], **WAIT, 주의=["면책예외"])


def test_days_that_depend_on_age_need_the_notice():
    [p] = pieces(f"{AFTER}\n※ 보장개시일은 15세부터면 계약일부터 90일이 지난 날의 다음날이고 15세 미만인 경우에는 계약일")
    assert checks(p, **WAIT, 주의=["나이별보장개시일"]) == ([], []) and "나이" in flagged(p, **WAIT)


# ---------------------------------------------------------------------------
# 감액
# ---------------------------------------------------------------------------

def test_cut_periods_and_ratios_are_those_of_the_cell():
    [p] = pieces(f"가나인 경우\n{CUT}")
    assert checks(p, 감액=HALF) == ([], [])
    assert "감액에 없는 것" in flagged(p) and "비율과 다름" in flagged(p, 감액=[{**HALF[0], "값": 30}]) and "감액 문장에 없음" in flagged(p, 감액=[{**HALF[0], "기간": 90, "단위": "일"}])
    [two] = pieces("가나인 경우\n※ 90일 미만시 10%, 그 뒤 1년만시 50%만 지급")     # 원문이 "미만"의 한 글자를 빠뜨린 곳
    both = [{"기간": 90, "단위": "일", "값": 10, "값기준": "가입금액"}, *HALF]
    assert checks(two, 감액=both) == ([], []) and "감액에 없는 것" in flagged(two, 감액=HALF)


def test_money_conditions_and_treatment_days_are_not_cuts():
    [p] = pieces("사용금액이 7만원 미만인 경우 보험가입금액의 50%이고 42일 미만 치료를 요하는 사고는 500만원, 사고일부터 2년 이내에 1㎝당 10만원")
    assert p.house.cuts(p.house.view(p.covers[0])) == [] and "감액" not in flagged(p)


def test_a_cover_left_out_of_the_cut_has_none():
    note = "※ 각 1회 지급, 단, 통합가나진단비(라마)를 제외한 세부보장은 계약일부터 1년 미만시 보험가입금액의 50% 지급"
    [p] = pieces((f"다라인 경우\n{note}", "보험가입금액", "통합가나진단비(다라)(간편)"), (f"라마인 경우\n{note}", "보험가입금액", "통합가나진단비(라마)(간편)"), title="통합가나진단비(간편)")
    assert checks(p, 0, 감액=HALF) == ([], []) and checks(p, 1) == ([], [])
    assert "감액에 없는 것" in flagged(p, 0) and "감액 문장에 없음" in flagged(p, 1, 감액=HALF)


def test_two_different_waits_outside_the_table_are_not_decided():
    """표 밖의 표에 0이 아닌 날수가 둘이고 대상이나 구분 칸으로 가릴 수 없으면 어느 날수도 통과시키지 않는다(큰 날수를 고르지 않는다).
    계약일부터 보장하는 행(0일)과 날수 하나가 함께 있는 경우는 지금처럼 그 날수와 안내 표시다."""
    [two] = pieces("보장개시일 이후에 “다라병”으로 확정된 경우", rows=[row(target="다라병", days=90), row(target="마바병", days=365)])
    for days in (90, 365):
        assert any("면책" in x for x in sum(checks(two, 면책일수=days, 보장개시일="보장개시일", 면책근거쪽=3), [])), days
    assert two.house.wait(two.covers[0]).days is None
    [one] = pieces("보장개시일 이후에 “다라병”으로 확정된 경우", rows=[row(target="다라병", days=90), row(target="마바병", days=0)])
    assert one.house.wait(one.covers[0]).days == 90


def test_a_cut_only_for_disease_names_its_target():
    [p] = pieces("가나인 경우\n※ 질병의 경우, 계약일부터 1년 미만시 50%만 지급")
    assert checks(p, 감액=HALF, 감액대상="질병") == ([], []) and "감액대상" in flagged(p, 감액=HALF)


def test_an_injury_paid_in_full_is_an_exception_of_the_cut():
    """"감액"이라는 말 없이 상해면 100% 준다고 적은 단서. 다른 회사의 규칙으로는 그 구절을 찾지 못하고, 빠뜨린 판독은 표시를 낸다."""
    p = pieces((f"가나로 확정된 경우\n{CUT}\n※ 가, 나 항목은 상해로 인한 경우 보험가입금액의 100% 지급", "세부보장별 보험가입금액(단, ②는 50%)", "가나치료비"))[0]
    v = {"꼴": RR.NO_ROW, "행없음사유": "항목별금액표", "감액": HALF_PAID}
    said = [{"대상": "상해", "자리": "지급사유"}]
    assert checks(p, **v, 감액예외=said) == ([], [])
    assert RR.exception_cell({"감액예외": said}, p.covers[0], p)[0] == "가, 나 항목은 상해로 인한 경우 보험가입금액의 100% 지급"
    assert "감액예외에 상해가 없음" in flagged(p, **v)
    assert "구절없음: 감액예외 상해" in " ".join(RR.machine_checks(p.covers[0], {**RR.DEFAULTS, **v, "번호": "R001-1", "쪽": 70, "감액예외": said}, replace(p, house=None))[0])
    plain = pieces((f"상해로 가나를 받은 경우\n{CUT}", "보험가입금액", "가나치료비"))[0]
    assert "구절없음: 감액예외 상해" in flagged(plain, 감액=HALF, 감액예외=said) and checks(plain, 감액=HALF) == ([], [])


def test_the_cut_column_of_the_other_table_is_compared():
    assert checks(pieces(f"가나인 경우\n{CUT}", rows=[row(days=0, cut=True)])[0], 감액=HALF) == ([], [])
    assert "급부 표에는 감액이 있고 표 밖의 표에는 없음" in flagged(pieces(f"가나인 경우\n{CUT}", rows=[row(days=0, cut=False)])[0], 감액=HALF)
    assert "급부 표에는 감액이 없고 표 밖의 표에는 있음" in flagged(pieces("가나인 경우", rows=[row(days=0, cut=True)])[0])


def test_cut_values_without_a_smaller_amount_go_to_the_judge():
    """추가 지급분이 가입금액의 50%인데 감액 문장도 가입금액의 50%면 얼마로 줄어드는지 문서가 말하지 않는다."""
    [p] = pieces((f"3회인 경우\n{CUT}", "보험가입금액의 50% 추가", "가나생활비"))
    assert "줄어드는 금액을 정할 수 없음" in flagged(p, 지급률=50, 감액=HALF_PAID)
    [tiers] = pieces((f"가나인 경우\n· “암”인 경우: 보험가입금액\n{CUT}\n· “갑암”인 경우: 보험가입금액의 20%", "입원 1일당", "가나입원비"))
    no_row = {"꼴": RR.NO_ROW, "행없음사유": "항목별금액표"}
    assert checks(tiers, **no_row, 감액=HALF_PAID) == ([], []) and "보험금" in flagged(tiers, **no_row, 감액=HALF)


# ---------------------------------------------------------------------------
# 지급률, 지급단위, 한도, 대상
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("reason, amount", [
    ("가나인 경우\n· 종합병원 1인실: 보험가입금액\n· 2-3인실: 보험가입금액의 50%", "입원 1일당 보험가입금액"), ("비용에 따라 지급\n- 2백만원부터 : 보험가입금액의 5%", "보험가입금액"),
    ("간병을 받은 경우", "7만원 미만인 경우 1일당 가입금액의 50% /7만원 이상인 경우 1일당 가입금액(1년미만시 지급금액의 50% 지급)"), ("수술을 받은 경우", "각 수술종류에 해당하는 세부보장의 보험가입금액"),
    ("가나인 경우\n※ 지급대상금액은 5년마다 보험가입금액에서 10%씩 체증하는 금액", "지급대상금액"), ("변호사를 선임한 경우", "실제 부담한 비용(보험가입금액 한도)"), ("벌금이 확정된 경우", "보험가입금액 한도로 실손보상")])
def test_amounts_that_one_ratio_cannot_hold(reason, amount):
    [p] = pieces((reason, amount, "가나보장"))
    assert "지급률 하나로 적음" in flagged(p)


def test_a_plain_amount_is_not_a_row_without_amount():
    plain = pieces("가나인 경우")[0]
    assert "행없음으로 적음" in flagged(plain, 꼴=RR.NO_ROW, 행없음사유="조건별지급률") and checks(plain) == ([], [])


def test_an_empty_amount_cell_needs_the_ratio_of_the_other_table():
    cover = (f"수술을 받은 경우\n{CUT}", "수술 1회당 아래 금액 지급", "가나수술비(수술1회당)")
    values = {"지급단위": "1회당", "감액": HALF}
    assert "가입금액이 적혀 있지 않은데" in flagged(pieces(cover)[0], **values)
    listed = pieces(cover, rows=[row(days=0, cut=True, percent=(100,))])[0]
    assert checks(listed, **values) == ([], []) and "비율과 다름" in flagged(pieces("가나인 경우", rows=[row(days=0, percent=(20,))])[0])
    assert "가입금액이 적혀 있지 않은데" not in flagged(pieces(cover)[0], **values, 지급률=None, 모름=[{"칸": "지급률", "이유": "금액 없음"}])


def test_units_named_only_in_the_name_or_left_open():
    [p] = pieces(("수술을 받은 경우", "보험가입금액", "가나수술비(수술1회당)"))
    assert checks(p, 지급단위="1회당") == ([], []) and "지급단위가 비어 있음" in flagged(p)
    [stay] = pieces(("간병인을 쓴 경우(연간 180일 한도)", "보험가입금액", "가나생활비(연간180일한도)"))
    limit = [{"앞말": "연간", "수": 180, "단위": "일"}]
    assert "모름에도 없음" in flagged(stay, 한도=limit) and "지급단위" not in flagged(stay, 한도=limit, 모름=[{"칸": "지급단위", "이유": "1일당이 없음"}])


@pytest.mark.parametrize("said", ["(같은 상해로 2가지 이상의 상태가 된 경우에는 1회에 한하여 지급)", "※ 동일한 질병 또는 상해로 2회 이상 받은 경우에는 1회한 지급", "(각각 1일 1회에 한하여 지급)",
                                  "※ 요실금수술은 연간 1회에 한하여"])
def test_these_counts_are_not_limits(said):
    [p] = pieces(f"가나인 경우{said}")
    assert checks(p) == ([], []) and "구절없음" in flagged(p, 한도=[{"앞말": "없음", "수": 1, "단위": "회"}])


def test_limits_keep_their_lead_and_stay_in_the_cell():
    [p] = pieces(f"{AFTER}\n※ 저마다 최초 1회 지급, 보장개시일은 계약일부터 90일이 지난 날의 다음날")
    assert checks(p, **WAIT, 한도=FIRST) == ([], []) and "한도가 비어 있음" in flagged(p, **WAIT)       # 풀이 줄에만 있는 횟수
    [yearly] = pieces("가나인 경우(연간 1회한)")
    assert "앞말이 셀(연간)과 다름" in flagged(yearly, 한도=[{"앞말": "없음", "수": 1, "단위": "회"}])
    [days] = pieces(("입원한 경우\n※ 1회 입원당 180일 한도", "입원1일당 보험가입금액", "가나입원비(1일이상30일한도)"))
    assert "일수와 다름" in flagged(days, 지급단위="1일당", 한도=[{"앞말": "없음", "수": 30, "단위": "일"}])      # 이름과 셀이 어긋나는 원문
    [visit] = pieces(("통원한 경우(1일 1회한, 1회 통원당 30일 한도)", "통원 1일당 보험가입금액", "가나통원비(1일1회,연간30일한)"))
    assert "연간 일수 한도가 셀에 없음" in flagged(visit, 지급단위="1일당", 한도=[{"앞말": "없음", "수": 30, "단위": "일"}])


def test_limit_phrase_ends_with_a_whole_word():
    [p] = pieces("가나인 경우(최초 1회에 한하며, 1년 미만시 50% 지급)")
    assert RR.limit_phrase(FIRST[0], p.covers[0], p) == "최초 1회에 한하며"


def test_payment_years_after_diagnosis_need_the_notice():
    [p] = pieces("“가나 보험금 지급기간” 이내에 치료를 받은 경우(연간1회한)\n※ 가나 보험금 지급기간 : 최초 진단확정일을 포함하여 10년까지의 기간")
    limit = [{"앞말": "연간", "수": 1, "단위": "회"}]
    assert checks(p, 한도=limit, 주의=["그밖"]) == ([], []) and "그밖이 없음" in flagged(p, 한도=limit)


def test_target_can_join_two_quoted_words():
    """이름이 같은 세부보장이 대상 암과 치료로만 갈리는 특약. 두 낱말이 모두 따옴표로 적힌 말이어야 한다."""
    [p] = pieces("“특정유사암”으로 확정되고 그 치료를 목적으로 “비급여(전액본인부담급여포함) 가나치료”를 받은 경우")
    assert checks(p, 대상="특정유사암, 가나치료") == ([], []) and checks(p, 대상="가나치료") == ([], [])
    for wrong in ("암, 가나치료", "특정유사암, 다라치료", "특정유사암, 가나", "특정유사암, 가나치료, 특정유사암"):
        assert "낱말없음: 대상" in flagged(p, 대상=wrong), wrong
    assert "낱말없음: 대상" in " ".join(RR.machine_checks(p.covers[0], {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": RR.RATIO, "지급률": 100, "대상": "특정유사암, 가나치료"}, replace(p, house=None))[0])


# ---------------------------------------------------------------------------
# 이름
# ---------------------------------------------------------------------------

def test_a_target_with_two_cancers_names_both():
    p = pieces(("보장개시일 이후에 “가나암” 또는 “다라암”으로 확정되고 “비급여(전액본인부담급여포함) 마바수술”을 받은 경우\n" + DAYS, "보험가입금액", "가나치료비"))[0]
    assert checks(p, **WAIT, 대상="가나암 또는 다라암, 마바수술") == ([], [])
    for wrong in ("가나암, 마바수술", "다라암, 마바수술", "가나암 또는 사아암, 마바수술", "다라암 또는 가나암, 마바수술", "가나암 또는 다라암, 사아수술"):
        assert "낱말없음: 대상" in flagged(p, **WAIT, 대상=wrong), wrong


def test_a_kind_of_surgery_paid_each_time_needs_the_unit():
    """세부보장 이름이 "1종"뿐이고 지급금액 칸에 단위가 없는 종별 수술비. 수술 1회당 준다는 말은 지급사유에만 있다."""
    p = pieces(("수술을 받은 경우 수술 1회당 수술 종류에 따라 지급\n1종 수술을 받은 경우", "아래 금액 지급\n1종수술비주1) 보험가입금액", "1종"))[0]
    assert "지급단위가 비어 있음" in flagged(p) and checks(p, 지급단위="1회당") == ([], [])
    assert checks(pieces(("1종 수술을 받은 경우", "아래 금액 지급\n1종수술비주1) 보험가입금액", "1종"))[0]) == ([], [])


def test_name_checks_know_the_odd_names_of_this_document():
    odd = next(n for n in HF._ODD_BRACKETS if "입술" in n)
    staged = "다라치료비(7일면책,연간1회한,1년감액지급)(간편,갱신형)"
    [p] = pieces(("가나인 경우", "보험가입금액", odd), ("가나인 경우", "보험가입금액", staged), ("가나인 경우", "보험가입금액", odd.replace("입술", "잇몸")), ("가나인 경우", "보험가입금액", "1년감액지급"))
    assert [bool(RR.name_problem(c, p)) for c in p.covers] == [False, False, True, True]
    assert all(RR.broken_brackets(n) for n in HF._ODD_BRACKETS)
    assert all(RR.name_problem(c, replace(p, house=None)) for c in p.covers)            # 다른 회사는 전과 같다


@pytest.mark.parametrize("names, plain, renewal", [
    (("가나진단비(간편)", "가나진단비(간편,갱신형)"), ("가나진단비(간편)",), ("가나진단비(간편,갱신형)",)),
    (("가나사망", "가나사망(연만기)", "가나사망(갱신형)", "나눔의행복(가나사망)"), ("가나사망", "가나사망(연만기)", "나눔의행복(가나사망)"), ("가나사망(갱신형)",)),
    (("가나비용(연간3천만원한도)(갱신형)", "가나비용(연간1천만원한도)(갱신형)"),) * 3,
    ((), (), ()),
])
def test_each_variant_gets_its_side_of_a_shared_name_cell(names, plain, renewal):
    [p] = pieces(("가나인 경우", "보험가입금액", names[0] if names else "가나진단비"), title=names[0] if names else "가나진단비", names=names)
    [kept], [renewed] = HF.pick_names([p], False), HF.pick_names([p], True)
    assert kept.names == plain and renewed.names == renewal
    assert not plain or kept.covers[0].name == plain[0] and renewed.covers[0].name == renewal[0]
    assert kept.title == p.title                                    # 추출 단위의 이름은 원문 그대로다
