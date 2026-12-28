"""NH농협손해보험 형식(NHFIRE): 가입 형태 둘을 묶어 적은 이름, 이름의 뒷부분만 넘어온 쪽 첫 행, 지급금액 칸 안의 작은 표.

테스트 자료는 표의 칸 나뉨과 쪽 넘김 형식만 본떠 만든 가상 자료다. 담보 이름과 문구는 지어낸 것이다. 스위치마다 끈 형식의 결과도 함께
보아, 스위치가 꺼지면 테스트가 실패하게 했다.
"""
import json
from dataclasses import replace

import pytest

from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.tables import NHFIRE, PageTable, benefit_ranges, riders_from_tables

from test_extract_tables import LinedPage

HEAD = ["보 장 명", "지급사유", "지급금액"]
HEAD2 = ["보 장 명", None, "지급사유", "지급금액"]


def riders(*pages, layout=NHFIRE, head=HEAD, segment=""):
    return riders_from_tables([PageTable(n, [head] + rows, "가나관련 보장 특별약관", segment=segment) for n, rows in pages], layout)


def test_nhfire_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["nhfire"] is NHFIRE
    assert NHFIRE.paired_names and NHFIRE.name_rests and NHFIRE.sold_only and NHFIRE.amount_tables and NHFIRE.repeated_riders
    assert NHFIRE.form_space and NHFIRE.segment_at_end and NHFIRE.wait_marks
    assert NHFIRE.nested and NHFIRE.headless and NHFIRE.trailing and NHFIRE.merged and NHFIRE.main_label == "기본계약"
    others = [layout for name, layout in tables.LAYOUTS.items() if name != "nhfire"]
    assert len(others) == 9
    for layout in others:
        assert layout.paired_names is None
        assert not (layout.name_rests or layout.sold_only or layout.amount_tables or layout.repeated_riders)
        assert not (layout.form_space or layout.segment_at_end or layout.wait_marks)


def test_section_label_and_segment_lines():
    pages = {1: "차례\n1. 보험금 지급사유 및 지급금액 안내", 42: "◆ 가나\n1. 보험금 지급사유 및 지급금액", 50: "보 장 명",
             64: "2. 보험금 지급제한 사항", 65: "1) 가나"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, NHFIRE)] == [(42, 64)]
    marks = tables._Marks()

    def after(*lines):
        tables._read_marks(lines, marks, NHFIRE)
        return marks.label, marks.segment

    assert after("가. 기본계약") == ("기본계약", "")
    assert after("나. 선택계약", "1) 가나보장 특별약관", "주1) 가나보장 특별약관") == ("가나보장 특별약관", "")
    assert after("7) 기타 특별약") == ("기타 특별약", "")             # 원문에 끝 글자가 빠진 줄도 구분을 바꾼다
    assert after("1) 가나보장(다라) 특별약관의 보험기간은 다음과 같음") == ("기타 특별약", "")
    # 두 줄이 같은 형 구간을 연다. 구분은 새 구간에서 다시 적힌다
    assert after("[ 3종(가나형Ⅱ(다라0%,마바50%)(777간편심사형)) ]", "[ 4종(갱신형(777간편심사형)) ]") == ("", "777간편심사형")
    assert after("가) 기본계약") == ("기본계약", "777간편심사형")


# ---------------------------------------------------------------------------
# 가입 형태 둘을 묶어 적은 이름(paired_names)
# ---------------------------------------------------------------------------

def test_a_paired_name_becomes_one_rider_for_each_form():
    out = riders((1, [["(갱신형/세만기형) \n가나진단비(최초1회한)", "가나로 진단된 경우", "가입금액"],
                      ["갱신형 \n다라진단비", "다라로 진단된 경우", "가입금액"], ["마바진단비", "마바로 진단된 경우", "가입금액"]]))
    assert [(r.title, [(c.name, c.only) for c in r.covers]) for r in out] == [
        ("갱신형 가나진단비(최초1회한)", [("갱신형 가나진단비(최초1회한)", "갱신형")]),
        ("가나진단비(최초1회한)", [("가나진단비(최초1회한)", "세만기형")]),
        ("갱신형 다라진단비", [("갱신형 다라진단비", "")]), ("마바진단비", [("마바진단비", "")])]
    assert [RR.is_renewal(r.title) for r in out] == [True, False, True, False]
    assert out[0].covers[0].reason == out[1].covers[0].reason == "가나로 진단된 경우"


def test_the_order_and_the_words_of_the_pair_come_from_the_name():
    out = riders((1, [["(비갱신형\n/갱신형)\n가나수술비\n(777간편가입)", "다라보장", "다라로 수술한 경우", "가입금액"],
                      [None, "마바보장", "마바로 수술한 경우", None]]), head=HEAD2)
    assert [(r.title, [(c.name, c.only, c.amount) for c in r.covers]) for r in out] == [
        ("가나수술비(777간편가입)", [("다라보장", "비갱신형", "가입금액"), ("마바보장", "비갱신형", "가입금액")]),
        ("갱신형 가나수술비(777간편가입)", [("다라보장", "갱신형", "가입금액"), ("마바보장", "갱신형", "가입금액")])]


def test_the_renewal_mark_is_always_followed_by_one_space():
    """"갱신형"만 첫 줄에 적은 이름은 줄 끝에 빈칸 글자가 없는 행이 있다. 같은 이름이 행마다 다르게 붙지 않게 한 칸을 띄운다."""
    rows = [["갱신형\n가나치료비(최초1회한)", "가나로 치료한 경우", "가입금액"], ["갱신형 \n다라치료비", "다라로 치료한 경우", "가입금액"],
            ["비갱신형\n마바치료비", "마바로 치료한 경우", "가입금액"],
            ["갱신형\n사아검사비", "사아검사", "사아로 검사한 경우", "가입금액"]]
    out = riders((1, rows[:3])) + riders((1, rows[3:]), head=HEAD2)
    assert [(r.title, [c.name for c in r.covers]) for r in out] == [
        ("갱신형 가나치료비(최초1회한)", ["갱신형 가나치료비(최초1회한)"]), ("갱신형 다라치료비", ["갱신형 다라치료비"]),
        ("비갱신형마바치료비", ["비갱신형마바치료비"]), ("갱신형 사아검사비", ["사아검사"])]
    assert riders((1, rows[:1]), layout=replace(NHFIRE, form_space=False))[0].title == "갱신형가나치료비(최초1회한)"


def test_without_the_switch_the_pair_stays_in_one_name_that_reads_as_a_renewal():
    rows = (1, [["(비갱신형/갱신형)\n가나진단비", "가나로 진단된 경우", "가입금액"]])
    r, = riders(rows, layout=replace(NHFIRE, paired_names=None))
    assert r.title == "(비갱신형/갱신형)가나진단비" and RR.is_renewal(r.title)
    assert len(riders(rows)) == 2


def test_one_form_is_chosen_with_the_stage_and_kind_filters():
    """가입 형태는 읽을단계(for_stages), 이름 끝의 판매 종은 읽을종(for_kind)으로 고른다. 형태가 없는 특약은 늘 남는다."""
    out = riders((1, [["(갱신형/세만기형)\n가나진단비", "가나로 진단된 경우", "가입금액"], ["갱신형 다라진단비", "다라로 진단된 경우", "가입금액"],
                      ["마바지원(사아진단)\n(1종, 3종만 판매)", "사아로 진단된 경우", "가입금액"],
                      ["자차진단비(3종, 4종만 \n판매)", "자차로 진단된 경우", "가입금액"]]))
    assert [(r.title, r.only) for r in out[3:]] == [("마바지원(사아진단)", "1종, 3종만 판매"), ("자차진단비", "3종, 4종만 판매")]
    assert out[3].covers[0].name == "마바지원(사아진단)"
    pieces = RR.load_pieces(tables.riders_to_json(out, {"문서": "가상"}))
    left, _, _ = RR.for_stages(pieces, ["세만기형"])
    left, _, dropped = RR.for_kind(left, "4종")
    assert [p.title for p in left] == ["가나진단비", "갱신형 다라진단비", "자차진단비"] and dropped == [4]
    # 스위치를 끄면 판매하는 종이 이름에 남아 특약ID가 달라지고 종으로 고르지 못한다
    plain = riders((1, [["마바지원(사아진단)\n(1종, 3종만 판매)", "사아로 진단된 경우", "가입금액"]]), layout=replace(NHFIRE, sold_only=False))
    assert (plain[0].title, plain[0].only) == ("마바지원(사아진단)(1종, 3종만 판매)", "")


def test_pieces_survive_a_json_round_trip():
    out = riders((3, [["(비갱신형/갱신형)\n가나진단비", "가나로 진단된 경우", "가입금액"]]), segment="777간편심사형")
    saved = json.loads(json.dumps(tables.riders_to_json(out, {"문서": "가상"}), ensure_ascii=False))
    assert tables.riders_from_json(saved) == out
    # 대상 설정의 종형명이 형으로 시작하면 지금 규칙으로 이어진다. 원문 표기 그대로면 이어지지 않는다
    assert RR.variants_for("777간편심사형", ["777간편심사형 1종(가나형)", "1종(가나형(777간편심사형))"]) == ["777간편심사형 1종(가나형)"]


# ---------------------------------------------------------------------------
# 이름의 뒷부분만 넘어온 쪽 첫 행(name_rests)
# ---------------------------------------------------------------------------

FIRST = ["(비갱신형/갱신형)\n사아진단비(777간편가입)", "사아로 진단된 경우", "가입금액"]
CUTS = {
    "표시만 앞 쪽에 있음": (["(비갱신형/갱신형)", "가나로 진단된 경우", "가입금액"], ["가나진단비\n(777간편가입)", "", "※최초계약 \n1년미만 50%지급"],
                  "가나진단비(777간편가입)", "가나로 진단된 경우"),
    "괄호 토막만 넘어옴": (["(비갱신형/갱신형)\n가나진단비", "가나로 진단된 경우", "가입금액"], ["(777간편가입)", "(최초 1회한)", "※최초계약 \n1년미만 50%지급"],
                 "가나진단비(777간편가입)", "가나로 진단된 경우(최초 1회한)"),
    "괄호 안에서 갈림": (["(비갱신형/갱신형)\n가나치료비(진단후9년,", "가나로 치료를 받은", "가입금액"],
                ["연간1회한)(777간편가입)", " 경우(연간 1회한)", "※최초계약 \n1년미만 50%지급"], "가나치료비(진단후9년,연간1회한)(777간편가입)",
                "가나로 치료를 받은경우(연간 1회한)"),
}


@pytest.mark.parametrize("last, top, title, reason", CUTS.values(), ids=CUTS.keys())
def test_rest_of_a_name_on_the_next_page_joins_the_row_above(last, top, title, reason):
    pages = [(1, [FIRST, last]), (2, [top, ["(비갱신형/갱신형)\n자차진단비", "자차로 진단된 경우", "가입금액"]])]
    plain, renewal = riders(*pages)[2:4]
    assert (plain.title, renewal.title) == (title, f"갱신형 {title}")
    assert (plain.first_page, plain.last_page) == (1, 2)
    # 두 쪽에 갈린 지급금액은 한 문장이다. 문단을 가르지 않고 잇는다
    assert [(c.reason, c.amount) for c in plain.covers] == [(reason, "가입금액\n※최초계약 1년미만 50%지급")]
    assert len(riders(*pages)) == 6
    # 스위치를 끄면 지급금액이 적힌 행이 새 특약이 되어 이름과 지급금액이 두 특약으로 갈린다
    broken = riders(*pages, layout=replace(NHFIRE, name_rests=False))
    assert len(broken) > 6 and all(plain.covers[0].amount != c.amount for r in broken for c in r.covers)


def test_a_new_name_on_the_next_page_is_a_new_rider():
    rows = [["(비갱신형/갱신형)\n가나진단비(777간편가입)", "가나로 진단된 경우", "가입금액"], ["갱신형 다라진단비", "다라로 진단된 경우", "가입금액"],
            ["마바지원(다라진단)", "마바로 진단된 경우", "가입금액"]]
    for top in rows:
        assert len(riders((1, [FIRST]), (2, [top]))) == len(riders((1, [FIRST]))) + len(riders((2, [top])))


def test_amount_that_runs_over_the_page_stays_one_sentence():
    pages = [(1, [["가나지원", "가나로 진단된 경우", "가입금액의 9배를 \n가나지원기간 "]]), (2, [["", "", "동안 매년 지급 "]])]
    r, = riders(*pages)
    assert r.covers[0].amount == "가입금액의 9배를 가나지원기간 동안 매년 지급"
    assert riders(*pages, layout=replace(NHFIRE, name_rests=False))[0].covers[0].amount == "가입금액의 9배를 가나지원기간\n동안 매년 지급"


# ---------------------------------------------------------------------------
# 원문이 되풀이해 적은 특약(repeated_riders)
# ---------------------------------------------------------------------------

def test_a_rider_written_twice_is_two_riders_not_one_with_doubled_covers():
    block = [["가나치료비", "다라수술", "가나로 치료한 경우", "가입금액"], [None, "마바약물", None, "가입금액의 50%"]]
    pages = [(1, block), (2, block)]
    out = riders(*pages, head=HEAD2)
    assert [(r.title, [c.name for c in r.covers], r.first_page) for r in out] == [
        ("가나치료비", ["다라수술", "마바약물"], 1), ("가나치료비", ["다라수술", "마바약물"], 2)]
    merged, = riders(*pages, head=HEAD2, layout=replace(NHFIRE, repeated_riders=False))
    assert [c.name for c in merged.covers] == ["다라수술", "마바약물"] * 2
    # 이름을 다시 적고 다음 세부보장을 잇는 표는 같은 특약이다
    more, = riders((1, block), (2, [["가나치료비", "사아방사선", "가나로 치료한 경우", "가입금액"]]), head=HEAD2)
    assert [c.name for c in more.covers] == ["다라수술", "마바약물", "사아방사선"]


# ---------------------------------------------------------------------------
# 지급금액 칸 안의 작은 표(amount_tables)
# ---------------------------------------------------------------------------

def amount_cover(layout, right):
    """지급금액 칸 안에 두 행짜리 작은 표(1종, 2종)가 있는 표. right는 작은 표의 오른쪽 끝(바깥 표의 오른쪽 테두리는 500)."""
    lines = [(0, y, 500, y) for y in (100, 130, 250)] + [(x, 100, x, 250) for x in (0, 150, 350, 500)]
    lines += [(355, y, right, y) for y in (170, 195, 220)] + [(x, 170, x, 220) for x in (355, 425)]
    lines += [] if right == 500 else [(right, 170, right, 220)]
    texts = [(10, 110, "보장명"), (160, 110, "지급사유"), (360, 110, "지급금액"),
             (10, 180, "가나수술비"), (160, 160, "가나로 수술을 받은 경우"), (160, 200, "(다라는 제외)"),
             (360, 150, "가입금액"), (360, 178, "1종"), (430, 178, "2종"), (360, 203, "1/30"), (430, 203, "1/10")]
    page = LinedPage(lines, texts)
    page.chars = tables._line_order(page.chars)         # LinedPage는 숫자를 되돌아가 찍는다. 이 회사의 PDF는 차례대로 찍는다
    out = riders_from_tables(tables._page_tables(page, 1, tables._Marks(), layout), layout)
    return [(r.title, c.reason, c.amount) for r in out for c in r.covers]


@pytest.mark.parametrize("right", (480, 500), ids=("테두리에서 떨어짐", "오른쪽 테두리에 닿음"))
def test_two_row_amount_table_pairs_each_head_with_its_value(right):
    expected = [("가나수술비", "가나로 수술을 받은 경우(다라는 제외)", "가입금액\n· 1종: 1/30\n· 2종: 1/10")]
    assert amount_cover(NHFIRE, right) == expected
    assert amount_cover(replace(NHFIRE, amount_tables=False), right) != expected
