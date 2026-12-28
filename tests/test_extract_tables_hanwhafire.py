"""한화손해보험 형식(HANWHAFIRE): 한 칸에 적은 간편고지형과 일반고지형 이름, 들여 적은 세부보장, 조건 행, 풀이 행, 쪽 끝에서 잘린 행.

테스트 자료는 표의 칸 나뉨과 쪽 넘김 형식만 본떠 만든 가상 자료다. 담보 이름과 문구는 지어낸 것이다. 스위치마다 끈 형식의 결과도 함께
보아, 스위치가 꺼지면 테스트가 실패하게 했다.
"""
from dataclasses import replace

import pytest

from postlife.extract import hanwhafire as HF
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.tables import HANWHAFIRE as HW
from postlife.extract.tables import PageTable, benefit_ranges, riders_from_tables

from test_extract_tables import LinedPage

HEAD = ["구 분", "지급사유", "지급액"]
WIDE = ["보 장", None, "지급 사유", None, "지급 금액"]          # 이름 칸과 지급사유 칸이 각각 둘로 갈린 쪽


def riders(*pages, layout=HW, label="특별약관", head=HEAD):
    return riders_from_tables([PageTable(n, [head] + rows, label) for n, rows in pages], layout)


def summary(found):
    return [(r.title, r.parts, [(c.name, c.only, c.reason, c.amount) for c in r.covers]) for r in found]


def test_hanwhafire_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["hanwhafire"] is HW
    assert HW.form_names and HW.boxed_cells and HW.amount_heads == ("지급액", "지급금액") and HW.short_room == (17, 20)
    assert HW.merged and HW.headless and HW.line_order and HW.short_lines and not HW.inner_tables
    others = [layout for name, layout in tables.LAYOUTS.items() if name != "hanwhafire"]
    assert others and not any(layout.form_names or layout.boxed_cells for layout in others)
    assert all(layout.amount_heads == ("지급금액",) and layout.short_room == (12, 12) for layout in others)


def test_section_and_label_lines():
    pages = {2: "나-1. 보험금 지급사유 및 지급금액 ···· 65", 65: "나. 보험금 지급사유, 지급금액 및 지급제한 사항\n나-1. 보험금 지급사유 및 지급금액\n1) 보통약관",
             90: "나-2. 보험금 지급제한 사항", 95: "다-1. 가나"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, HW)] == [(65, 90)]
    marks = tables._Marks()

    def after(*lines):
        tables._read_marks(lines, marks, HW)
        return marks.label

    assert after("■ 보통약관") == "보통약관"
    assert after("■ 상해관련 특별약관") == "상해관련 특별약관"
    assert after("■ (독립특별약관) 무배당 가나입원비(갱신형) 특별약관") == "(독립특별약관) 무배당 가나입원비(갱신형) 특별약관"
    assert after("※ 지급사유의 해당 질병은 약관을 따릅니다.", "3) 독립특별약관") == "독립특별약관"


def test_amount_head_can_be_written_two_ways():
    rows = [["가나진단비", "가나인 경우", "보험가입금액"]]
    assert summary(riders((1, rows))) == [("가나진단비", (), [("가나진단비", "", "가나인 경우", "보험가입금액")])]
    assert riders((1, rows), head=["보 장", "지급 사유", "지급 금액"])[0].title == "가나진단비"
    assert riders((1, rows), layout=replace(HW, amount_heads=("지급금액",))) == []


# ---------------------------------------------------------------------------
# 한 칸에 적은 이름들
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("cell, names", [
    ("가나다진단비(간\n편)\n가나다진단비", ["가나다진단비(간편)", "가나다진단비"]),
    ("가나다사망, 가나다사망(연만기),\n가나다사망(갱신형), 라마의행복(가나다사망)", ["가나다사망", "가나다사망(연만기)", "가나다사망(갱신형)", "라마의행복(가나다사망)"]),
    ("가나다사망(간편)\n가나다사망\n나눔의행복(가나다사망)(간편)\n나눔의행복(가나다사망)",
     ["가나다사망(간편)", "가나다사망", "나눔의행복(가나다사망)(간편)", "나눔의행복(가나다사망)"]),
    ("가나다암(폐암),가나\n다암(폐암)(갱신형)", ["가나다암(폐암)", "가나다암(폐암)(갱신형)"]),
    ("가나병원1인실,2-3인실입원비(각연간\n30일한도)", ["가나병원1인실,2-3인실입원비(각연간30일한도)"]),      # 쉼표가 이름의 일부다
    ("가나다비용\n(연간1천만원한도)\n가나다비용\n(연간2천만원한도)", ["가나다비용(연간1천만원한도)", "가나다비용(연간2천만원한도)"]),
    ("가나다암(라마(간편)(갱신형포함),\n가나다암(라마)(갱신형포함)", ["가나다암(라마(간편)(갱신형포함)", "가나다암(라마)(갱신형포함)"]),   # 원문에서 괄호가 빠진 이름
    ("가나다진단비,", ["가나다진단비"]),
])
def test_names_stacked_in_one_cell(cell, names):
    assert HF.split_stacked(cell) == names


def test_renewal_mark_covers_two_riders():
    assert HF.with_renewal("가나진단비(간편)(갱신형포함)") == ("가나진단비(간편)", "가나진단비(간편,갱신형)")
    assert HF.with_renewal("가나진단비(갱신형포함)") == ("가나진단비", "가나진단비(갱신형)")
    assert HF.with_renewal("가나진단비(갱신형)") == ("가나진단비(갱신형)",)
    assert [RR.is_renewal(n) for n in HF.with_renewal("가나진단비(간편)(갱신형포함)")] == [False, True]


def test_stacked_forms_become_one_rider_each_and_stages_pick_one():
    rows = [["가나다진단비(간편)(갱신형\n포함)\n가나다진단비(갱신형포함)", "가나인 경우", "보험가입금액"],
            ["라마바수술비(간편,갱신형)", "수술을 받은 경우", "보험가입금액"],
            ["라마바수술비(갱신형)", "진단확정되고 수술을 받은 경우", "보험가입금액"],
            ["운전자비용(연만기)", "사고가 난 경우", "보험가입금액"]]
    found = riders((1, rows))
    assert [(r.title, r.parts, r.covers[0].name, r.covers[0].only) for r in found] == [
        ("가나다진단비(간편)(갱신형포함)", ("가나다진단비(간편)", "가나다진단비(간편,갱신형)"), "가나다진단비(간편)", "간편고지형"),
        ("가나다진단비(갱신형포함)", ("가나다진단비", "가나다진단비(갱신형)"), "가나다진단비", "일반고지형"),
        ("라마바수술비(간편,갱신형)", (), "라마바수술비(간편,갱신형)", "간편고지형"),
        ("라마바수술비(갱신형)", (), "라마바수술비(갱신형)", "일반고지형"),
        ("운전자비용(연만기)", (), "운전자비용(연만기)", ""),            # 두 고지형이 함께 쓰는 특약
    ]
    pieces = RR.load_pieces(tables.riders_to_json(found, {"꼴": "hanwhafire"}))
    kept, _, dropped = RR.for_stages(pieces, ["간편고지형"])
    assert [p.title for p in kept] == ["가나다진단비(간편)(갱신형포함)", "라마바수술비(간편,갱신형)", "운전자비용(연만기)"] and dropped == [2, 4]
    assert len(riders((1, rows), layout=replace(HW, form_names=False))) == 4            # 끄면 두 고지형의 이름이 한 특약으로 붙는다


def test_document_without_simple_names_has_no_form():
    found = riders((1, [["가나다사망, 가나다사망(갱신형)", "사망한 경우", "보험가입금액"]]))
    assert summary(found) == [("가나다사망, 가나다사망(갱신형)", ("가나다사망", "가나다사망(갱신형)"), [("가나다사망", "", "사망한 경우", "보험가입금액")])]


# ---------------------------------------------------------------------------
# 들여 적은 세부보장, 조건 행, 풀이 행
# ---------------------------------------------------------------------------

def test_indented_covers_take_the_form_of_the_rider_and_the_shared_note():
    rows = [["가나다암(간편),\n가나다암", None, None, None, ""],
            ["", "가나다암(폐암)(간편),\n가나다암(폐암)", "폐암인 경우", None, "보험가입금액"],
            [None, "가나다암(위암)(간편),\n가나다암(위암)", "위암인 경우", None, "보험가입금액"],
            [None, "※각 세부보장별 1회 지급", None, None, ""],
            [None, "가나다암(뇌암)(간편),\n가나다암(뇌암)", "뇌암인 경우", None, "보험가입금액"],
            [None, "※각 통원별 1회 지급", None, None, ""],
            ["라마바입원비", None, "입원한 경우", None, "보험가입금액"]]
    simple, plain, other = riders((1, rows), head=WIDE)
    assert simple.title == "가나다암(간편)" and plain.title == "가나다암" and other.title == "라마바입원비"
    assert [(c.name, c.reason) for c in simple.covers] == [
        ("가나다암(폐암)(간편)", "폐암인 경우\n※각 세부보장별 1회 지급"), ("가나다암(위암)(간편)", "위암인 경우\n※각 세부보장별 1회 지급"),
        ("가나다암(뇌암)(간편)", "뇌암인 경우\n※각 통원별 1회 지급")]
    assert [c.name for c in plain.covers] == ["가나다암(폐암)", "가나다암(위암)", "가나다암(뇌암)"]


def test_condition_rows_stay_with_their_amounts():
    rows = [["가나다입원비", "입원한 경우", "입원 1일당"],
            [None, "• 7만원 미만인 경우", "보험가입금액의 50%"],
            [None, "※ 1년 미만시 25% 지급", ""],
            [None, "• 7만원 이상인 경우", "보험가입금액"],
            [None, "※ 180일 한도", ""],
            ["라마바벌금", "사망한 경우", "3,000만원 한도"],
            [None, "다친 경우", "2,000만원 한도"],
            [None, "※ 음주 제외", ""]]
    first, second = riders((1, rows))
    assert [(c.reason, c.amount) for c in first.covers] == [
        ("입원한 경우\n· 7만원 미만인 경우: 보험가입금액의 50%\n※ 1년 미만시 25% 지급\n· 7만원 이상인 경우: 보험가입금액\n※ 180일 한도", "입원 1일당")]
    # 앞 행에 금액이 있으면 조건이 아니라 따로 지급하는 세부보장이다. 풀이는 둘 다에 붙는다
    assert [(c.reason, c.amount) for c in second.covers] == [("사망한 경우\n※ 음주 제외", "3,000만원 한도"), ("다친 경우\n※ 음주 제외", "2,000만원 한도")]
    assert len(riders((1, rows), layout=replace(HW, form_names=False))[0].covers) > 1


def test_bullets_in_every_row_are_covers():
    rows = [["가나다입원비", "• (요양병원제외) 입원한 경우", "보험가입금액"], [None, "• (요양병원) 입원한 경우", "보험가입금액"]]
    assert len(riders((1, rows))[0].covers) == 2


def test_kinds_inside_the_reason_column_share_the_first_row():
    rows = [["가나다수술비(간편)\n가나다수술비", None, "수술을 받은 경우", None, "아래 금액 지급"],
            [None, None, "1종", "1종 수술을 받은 경우", "1종수술비주1) 보험가입금액"],
            [None, None, "특정\n10대\n질병", "그 질병인 경우", "보험가입금액"],
            [None, None, None, "※ 1년 미만시 50% 지급", ""],
            [None, None, "※ 연간 3회", None, ""]]
    simple, plain = riders((1, rows), head=WIDE)
    assert [(c.name, c.reason, c.amount) for c in simple.covers] == [
        ("1종", "수술을 받은 경우\n1종 수술을 받은 경우\n※ 연간 3회", "아래 금액 지급\n1종수술비주1) 보험가입금액"),
        ("특정10대질병", "수술을 받은 경우\n그 질병인 경우\n※ 1년 미만시 50% 지급\n※ 연간 3회", "아래 금액 지급\n보험가입금액")]
    assert [c.only for c in plain.covers] == ["일반고지형"] * 2


def test_second_reason_after_inner_conditions_is_a_new_cover():
    rows = [["가나다치료비", None, "주사로 치료받은 경우", None, "치료 1회당 아래 금액 지급"],
            [None, None, "", "“암”인 경우\n※ 1년 미만시 50% 지급", "보험가입금액"],
            [None, None, None, "“갑암”인 경우", "보험가입금액의 20%"],
            [None, None, "주사 외로 치료받은 경우", None, "연간 1회한 아래 금액 지급"],
            [None, None, "", "“암”인 경우", "보험가입금액"],
            [None, None, "※ 90일이 지난 날부터 보장", None, ""]]
    assert [(c.reason, c.amount) for c in riders((1, rows), head=WIDE)[0].covers] == [
        ("주사로 치료받은 경우\n· “암”인 경우: 보험가입금액\n※ 1년 미만시 50% 지급\n· “갑암”인 경우: 보험가입금액의 20%\n※ 90일이 지난 날부터 보장",
         "치료 1회당 아래 금액 지급"),
        ("주사 외로 치료받은 경우\n· “암”인 경우: 보험가입금액\n※ 90일이 지난 날부터 보장", "연간 1회한 아래 금액 지급")]


def test_amount_paragraphs():
    rows = [["가나다합의금", "합의한 경우", "•21일 이하 : 3백만원 한도\n22일 ~ 28일 : 보험가입금액 한도"],
            ["라마바치료비", "치료받은 경우", "보험가입금액\n\n4,000만원 : 1회 1,000만원\n보험가입금액\n\n5,000만원 : 1회 2,000만원"],
            ["사아자부상금", "부상등급에 따라 지급\n※ 1급 : 보험가입금액의 2배\n2급 : 보험가입금액", "차등지급"]]
    a, b, c = riders((1, rows))
    assert a.covers[0].amount == "•21일 이하 : 3백만원 한도\n22일 ~ 28일 : 보험가입금액 한도"
    assert b.covers[0].amount == "보험가입금액 4,000만원 : 1회 1,000만원\n보험가입금액 5,000만원 : 1회 2,000만원"
    assert c.covers[0].reason == "부상등급에 따라 지급\n※ 1급 : 보험가입금액의 2배\n2급 : 보험가입금액"


# ---------------------------------------------------------------------------
# 쪽 넘김
# ---------------------------------------------------------------------------

def one(*pages):
    found = riders(*pages)
    assert len(found) == 1
    return found[0].title, [(c.reason, c.amount) for c in found[0].covers]


def test_cut_rows_are_joined():
    # 이름, 지급사유가 함께 잘린 행. 뒷부분의 지급금액은 비어 있다
    assert one((1, [["가나다수술비(수술1회", "수술 분류표에서 정한", "보험가입금액"]]), (2, [["당)", "수술을 받은 경우", ""]])) == (
        "가나다수술비(수술1회당)", [("수술 분류표에서 정한수술을 받은 경우", "보험가입금액")])
    # 괄호가 아닌 자리에서 잘린 이름. 앞 쪽 지급사유가 따옴표가 열린 채 끝났다
    assert one((1, [["가나다생활비복합치", "“복합치료(가나포함)", "보험가입금액"]]), (2, [["료비", "치료”를 받은 경우", ""]]))[0] == "가나다생활비복합치료비"
    # 지급금액만 넘어온 행
    assert one((1, [["가나다입원비", "입원한 경우", "보험가입금액의 5"]]), (2, [["", "", "0%"]])) == ("가나다입원비", [("입원한 경우", "보험가입금액의 50%")])
    # 문장 가운데서 끊긴 지급사유와 지급금액
    assert one((1, [["가나다치료비", "① 가나로", "보험가입금액(단,"]]), (2, [["", "진단확정된 경우", "수술은 50%)"]])) == (
        "가나다치료비", [("① 가나로진단확정된 경우", "보험가입금액(단,수술은 50%)")])
    # 조건 행의 금액이 잘렸으면 그 조건의 금액에 잇는다
    assert one((1, [["가나다입원비", "입원한 경우", "입원 1일당"], [None, "• 7만원 미만인 경우", "보험가입금액의 5"]]), (2, [["", "", "0%"]]))[1] == [
        ("입원한 경우\n· 7만원 미만인 경우: 보험가입금액의 50%", "입원 1일당")]


def test_cut_note_goes_on_and_a_new_note_starts():
    page = [["가나다벌금", "사망한 경우", "3,000만원"], [None, "다친 경우", "2,000만원"], [None, "※ 음주운전은", ""]]
    title, covers = one((1, page), (2, [["", "보상하지 않음", ""]]))
    assert covers == [("사망한 경우\n※ 음주운전은보상하지 않음", "3,000만원"), ("다친 경우\n※ 음주운전은보상하지 않음", "2,000만원")]
    assert one((1, page[:2]), (2, [["", "※ 음주 제외", ""]]))[1] == [("사망한 경우\n※ 음주 제외", "3,000만원"), ("다친 경우\n※ 음주 제외", "2,000만원")]


def test_complete_rows_are_not_joined():
    before = [["가나다치료비", "치료를 받은 경우(연간 1회 지급)", "보험가입금액"]]
    # 같은 특약의 다음 세부보장
    assert len(one((1, before), (2, [["", "보험기간 중에 치료를 받은 경우", "보험가입금액의 20%"]]))[1]) == 2
    # 지급금액 칸이 빈 새 특약(세부보장이 아래에 이어진다)
    assert [r.title for r in riders((1, before), (2, [["라마바치료비", "치료를 받은 경우", ""]]))] == ["가나다치료비", "라마바치료비"]


def test_second_name_of_the_cell_can_come_on_the_next_page():
    pages = (1, [["가나다진단비(간편)", "가나인 경우", "보험가입금액"], [None, "※ 최초 1회한", ""]]), (2, [["가나다진단비", "", ""]])
    assert [(r.title, r.covers[0].only, r.covers[0].reason, r.last_page) for r in riders(*pages)] == [
        ("가나다진단비(간편)", "간편고지형", "가나인 경우\n※ 최초 1회한", 2), ("가나다진단비", "일반고지형", "가나인 경우\n※ 최초 1회한", 2)]


# ---------------------------------------------------------------------------
# 선이 있는 쪽 읽기
# ---------------------------------------------------------------------------

def boxed(layout):
    """지급사유 칸 안에 왼쪽 여백(10pt)을 두고 조건 칸 둘을 그린 표. 위 행과 왼쪽 여백은 선 없이 ㄱ자로 이어진다."""
    lines = [(0, 100, 500, 100), (0, 130, 500, 130), (160, 170, 350, 170), (350, 170, 500, 170), (160, 210, 500, 210), (0, 250, 500, 250)]
    lines += [(x, 100, x, 250) for x in (0, 150, 350, 500)] + [(160, 170, 160, 250)]
    texts = [(40, 110, "구분"), (200, 110, "지급사유"), (400, 110, "지급액"), (5, 180, "가나다치료비"), (155, 145, "치료받은 경우"), (360, 145, "치료 1회당"),
             (165, 180, "“암”인 경우"), (360, 180, "보험가입금액"), (165, 220, "“갑암”인 경우"), (360, 220, "보험가입금액의 20%")]
    return riders_from_tables(tables._page_tables(LinedPage(lines, texts), 1, tables._Marks(), layout), layout)


def test_boxed_cells_keep_condition_text_out_of_the_first_row():
    reason = "치료받은 경우\n· “암”인 경우: 보험가입금액\n· “갑암”인 경우: 보험가입금액의 20%"
    assert [(c.reason, c.amount) for c in boxed(HW)[0].covers] == [(reason, "치료 1회당")]
    assert boxed(replace(HW, boxed_cells=False))[0].covers[0].reason != reason


def test_short_room_decides_whether_the_line_break_was_meant():
    def line(text, right):
        return tables._TextLine(0, text, right, 0, 0, False, 10)

    cell = (0, 0, 100, 50)
    lines = [line("보험가입금액의 5", 90), line("0%", 60)]            # 양쪽 여백을 더해 20pt
    assert [l.text for l in tables._spaced_lines(lines, cell, True, 12)][0] == "보험가입금액의 5 "
    assert [l.text for l in tables._spaced_lines(lines, cell, True, 21)][0] == "보험가입금액의 5"


def narrow(layout):
    """지급사유 칸(너비 200)의 첫 줄이 오른쪽에 16pt를, 지급금액 칸(너비 150)의 첫 줄이 양쪽을 합쳐 13pt를 남기고 바뀐 표."""
    lines = [(0, 100, 500, 100), (0, 130, 500, 130), (0, 200, 500, 200)] + [(x, 100, x, 200) for x in (0, 150, 350, 500)]
    texts = [(40, 110, "구분"), (200, 110, "지급사유"), (400, 110, "지급액"), (5, 150, "가나다치료비"),
             (157, 145, "가" * 22), (157, 165, "나다인 경우"), (353, 145, "보험가입금액의" + "가" * 10), (353, 165, "나다")]
    found = riders_from_tables(tables._page_tables(LinedPage(lines, texts), 1, tables._Marks(), layout), layout)
    return found[0].covers[0].reason, found[0].covers[0].amount


def test_the_layout_values_of_short_room_reach_both_columns():
    """형식의 short_room(지급사유 17, 지급금액 20)이 칸 읽기까지 전해지는지 본다. 기본값 12로 읽으면 두 칸 모두 낱말 가운데에 빈칸이 생긴다."""
    reason, amount = narrow(HW)
    assert reason == "가" * 22 + "나다인 경우" and amount == "보험가입금액의" + "가" * 10 + "나다"
    old = narrow(replace(HW, short_room=(12, 12)))
    assert old == ("가" * 22 + " 나다인 경우", "보험가입금액의" + "가" * 10 + " 나다")
    assert narrow(replace(HW, short_room=(17, 12))) == (reason, old[1]) and narrow(replace(HW, short_room=(12, 20))) == (old[0], amount)
