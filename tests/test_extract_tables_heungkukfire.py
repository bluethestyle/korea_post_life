"""흥국화재 형식(HEUNGKUKFIRE): 가로로 적은 묶음 칸, 쪽 끝에서 잘린 행의 이름과 지급금액, 지급사유 첫 줄의 세부보장 이름, 이름 칸의 풀이.

테스트 자료는 표의 칸 나뉨과 쪽 넘김 형식만 본떠 만든 가상 자료다. 담보 이름과 문구는 지어낸 것이다. 스위치마다 끈 형식의 결과도 함께
보아, 스위치가 꺼지면 테스트가 실패하게 했다.
"""
import json
from dataclasses import replace

import pytest

from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.tables import HEUNGKUKFIRE as HK
from postlife.extract.tables import PageTable, benefit_ranges, riders_from_tables, table_notes

from test_extract_tables import LinedPage

HEAD = ["구 분", "지 급 사 유", "지 급 금 액"]
SWITCHES = ("group_words", "page_cuts", "reason_heads", "name_notes", "split_amounts", "short_lines", "open_names")


def made(*pages, label="질병"):
    return [PageTable(n, [HEAD] + rows, label) for n, rows in pages]


def riders(*pages, layout=HK, label="질병"):
    return riders_from_tables(made(*pages, label=label), layout)


def off(*names):
    return replace(HK, **{n: False for n in names})


def test_heungkukfire_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["heungkukfire"] is HK
    assert all(getattr(HK, s) for s in SWITCHES)
    assert HK.group_column and HK.open_inner and HK.page_rows and HK.spaced_names and HK.doubled_names
    others = [layout for name, layout in tables.LAYOUTS.items() if name != "heungkukfire"]
    assert len(others) == 9
    # 한화손해보험 형식은 short_lines 하나만 함께 쓴다(남은 너비의 기준은 short_room으로 따로 정한다)
    assert [(layout.name, s) for layout in others for s in SWITCHES if getattr(layout, s)] == [("hanwhafire", "short_lines")]


def test_section_label_and_segment_lines():
    pages = {2: "가. 보험금 지급사유 및 지급금액 ······ 47", 47: "\uf000 가나\n가. 보험금 지급사유 및 지급금액\n(1) 기본계약", 60: "구 분",
             89: "※ 가나\n나. 보험금 지급제한 사항", 95: "가. 가나"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, HK)] == [(47, 89)]
    marks = tables._Marks()

    def after(*lines):
        tables._read_marks(lines, marks, HK)
        return marks.label, marks.segment

    assert after("(1) 기본계약") == ("기본계약", "")
    assert after("(8) 상해 및 질병", "(가나의 다라)", "(1일이상 180일한도)") == ("상해 및 질병", "")
    assert after("1) 통합간편가입형") == ("", "통합간편가입형")
    assert after("2) 일반심사형", "1) 최초입원한 날이 가나인 입원대상") == ("", "일반심사형")


# ---------------------------------------------------------------------------
# 묶음 칸(group_words)
# ---------------------------------------------------------------------------

def grouped(layout, *pages):
    """맨 왼쪽에 너비 20pt인 묶음 칸이 있는 표. pages는 쪽마다 [(묶음 글들 또는 None, 이름)]이고 None은 위 행과 병합된 묶음 칸이다."""
    marks, read = tables._Marks(segment="통합간편가입형"), []
    for n, rows in enumerate(pages, 1):
        ys = [100 + 30 * i for i in range(len(rows) + 2)]
        own = [0] + [i + 1 for i, (words, _) in enumerate(rows) if words is not None] + [len(rows) + 1]
        lines = [(20, y, 500, y) for y in ys] + [(0, ys[i], 20, ys[i]) for i in own]
        lines += [(x, 100, x, ys[-1]) for x in (0, 150, 350, 500)] + [(20, 130, 20, ys[-1])]
        texts = [(40, 110, "구분"), (160, 110, "지급사유"), (360, 110, "지급금액")]
        for i, (words, name) in enumerate(rows, 1):
            texts += [(2, ys[i] + 2 + 9 * k, w) for k, w in enumerate(words or ())]
            texts += [(30, ys[i] + 5, name), (160, ys[i] + 5, "가나인 경우"), (360, ys[i] + 5, "가입금액")]
        read += tables._page_tables(LinedPage(lines, texts), n, marks, layout)
    return [(r.title, r.label, r.main) for r in riders_from_tables(read, layout)]


def test_group_words_give_the_label_and_carry_over_the_page():
    pages = [(("기본", "계약"), "가나사망"), (("상해",), "다라입원비"), (None, "마바수술비")], [((), "사아진단비"), (("상해", "및", "질병"), "자차보장")]
    assert grouped(HK, *pages) == [("가나사망", "기본계약", True), ("다라입원비", "상해", False), ("마바수술비", "상해", False),
                                   ("사아진단비", "상해", False), ("자차보장", "상해및질병", False)]
    # 끄면 묶음 칸이 특약 이름 칸으로 읽혀 특약 이름이 묶음 이름이 된다
    assert [t for t, _, _ in grouped(off("group_words"), *pages)][:2] == ["기본계약", "상해"]


# ---------------------------------------------------------------------------
# 쪽 끝에서 잘린 행(page_cuts)
# ---------------------------------------------------------------------------

NEXT = ["자차진단비", "자차로 진단된 경우", "가입금액"]
CUTS = {
    "이름이 낱말 사이에서 갈림": (["가나보장받는 ", "보장개시일 이후에 가벼운 ", "그룹별 가입금액"], ["통합다라비(마바형)", "그룹으로 진단된 경우", ""],
                       "가나보장받는 통합다라비(마바형)", "보장개시일 이후에 가벼운 그룹으로 진단된 경우", "그룹별 가입금액"),
    "이름과 지급금액이 함께 갈림": (["간병다라입원비", "가나병원에 입원하여 ", "사용일 1일당 "], ["(가나병원)(1일-9일)", "다라를 사용한 경우", "가입금액"],
                        "간병다라입원비(가나병원)(1일-9일)", "가나병원에 입원하여 다라를 사용한 경우", "사용일 1일당 가입금액"),
    "지급금액의 다음 조건": (["가나복원비", "다라를 목적으로 ", "가입금액 : 9만원"], ["", "수술한 경우", "마바사: 3㎝이상 1㎝당 1만"],
                    "가나복원비", "다라를 목적으로 수술한 경우", "가입금액 : 9만원\n마바사: 3㎝이상 1㎝당 1만"),
}


@pytest.mark.parametrize("last, top, title, reason, amount", CUTS.values(), ids=CUTS.keys())
def test_rest_of_a_row_on_the_next_page_joins_the_row_above(last, top, title, reason, amount):
    pages = [(1, [last]), (2, [top, NEXT])]
    out = riders(*pages)
    assert [(r.title, r.first_page, r.last_page) for r in out] == [(title, 1, 2), ("자차진단비", 2, 2)]
    assert [(c.name, c.reason, c.amount) for c in out[0].covers] == [(title, reason, amount)]


def test_without_page_cuts_the_rest_of_the_name_becomes_a_rider():
    for key in ("이름이 낱말 사이에서 갈림", "이름과 지급금액이 함께 갈림"):
        last, top, title, *_ = CUTS[key]
        assert title not in [r.title for r in riders((1, [last]), (2, [top, NEXT]), layout=off("page_cuts"))]


def test_a_new_row_on_the_next_page_stays_a_new_row():
    # 지급금액이 있고 이름이 괄호 토막이 아니면 새 특약, 이름 칸이 비었고 앞 행이 문장으로 끝났으면 같은 특약의 새 세부보장
    out = riders((1, [["가나치료비", "가나로 치료한 경우", "9만원"]]), (2, [["", "다라로 치료한 경우", "3만원"], NEXT]), (3, [["마바진단비", "마바인 경우", "1만원"]]))
    assert [(r.title, [c.amount for c in r.covers]) for r in out] == [("가나치료비", ["9만원", "3만원"]), ("자차진단비", ["가입금액"]), ("마바진단비", ["1만원"])]


@pytest.mark.parametrize("last, top, joined", [
    ("· 9만원이상: 가나 약관", "· 가입금액의 75%\n· 99만원이상: 가입금액의 100%", "· 9만원이상: 가나 약관 가입금액의 75%\n· 99만원이상: 가입금액의 100%"),
    ("· 사용금액총액: 지급금액", "· 9만원이상: 가입금액의 10%", "· 사용금액총액: 지급금액\n· 9만원이상: 가입금액의 10%"),
], ids=("값만 넘어옴", "새 행이 넘어옴"))
def test_small_table_over_the_page(last, top, joined):
    pages = [(1, [["가나지원비", f"가나인 경우\n\n{last}\n", ""]]), (2, [["", f"\n{top}\n", ""], NEXT])]
    assert riders(*pages)[0].covers[0].reason == f"가나인 경우\n{joined}"
    assert riders(*pages, layout=off("page_cuts"))[0].covers[0].reason != f"가나인 경우\n{joined}"


# ---------------------------------------------------------------------------
# 지급사유 첫 줄의 세부보장 이름(reason_heads)과 이름 칸의 풀이(name_notes)
# ---------------------------------------------------------------------------

WALLET = [(1, [["가나월렛(다라병", "비급여(전액포함) \n가나수술비", "9만원"]]),
          (2, [["치료)(갱신형_9년)\n※가입금액\n*「잔고」: 가입금액에서 뺀 금액", "- 가나로 수술한 경우(1회당)", ""],
               [None, "다라입원비(1일\n-9일)\n- 다라로 입원한 경우", "입원 1일당 1만원"]])]


def test_cover_names_come_from_the_first_line_of_the_reason_and_the_note_leaves_the_name():
    r, = riders(*WALLET)
    assert r.title == "가나월렛(다라병치료)(갱신형_9년)" and RR.is_renewal(r.title)
    assert [(c.name, c.reason, c.amount, c.page) for c in r.covers] == [
        ("비급여(전액포함) 가나수술비", "- 가나로 수술한 경우(1회당)", "9만원", 1), ("다라입원비(1일-9일)", "- 다라로 입원한 경우", "입원 1일당 1만원", 2)]
    assert table_notes(made(*WALLET), HK) == [
        {"쪽": 1, "형": "", "특약머리": r.title, "글": "※가입금액\n*「잔고」: 가입금액에서 뺀 금액"}]
    plain, = riders(*WALLET, layout=off("reason_heads"))
    assert {c.name for c in plain.covers} == {r.title}
    noted, = riders(*WALLET, layout=off("name_notes"))
    assert "잔고" in noted.title and table_notes(made(*WALLET), off("name_notes")) == []


def test_note_goes_only_to_its_rider():
    data = tables.riders_to_json(riders(*WALLET, (3, [NEXT])), {"문서": "가상"}, table_notes(made(*WALLET), HK))
    first, second = RR.load_pieces(json.loads(json.dumps(data, ensure_ascii=False)))
    assert len(first.notes) == 1 and not second.notes


@pytest.mark.parametrize("rows", [
    [["가나보장", "가나로 진단된 경우\n- 새로운 가나", "가입금액"], [None, "다라로 진단된 경우\n- 새로운 다라", "가입금액"]],
    [["가나보장", "- 1차의 경우\n- 2차의 경우", "가입금액"], [None, "가나수술비\n- 가나인 때", "가입금액"]],
    [["가나보장", "가나수술비\n- 가나인 때", "가입금액"]],
], ids=("첫 줄이 문장", "첫 줄이 이름이 아닌 행이 있음", "세부보장이 하나"))
def test_reason_heads_leave_other_reasons_alone(rows):
    r, = riders((1, rows))
    assert {c.name for c in r.covers} == {"가나보장"}
    assert r.covers[0].reason.split("\n")[0] == rows[0][1].split("\n")[0]


# ---------------------------------------------------------------------------
# 위아래로 갈린 지급금액(split_amounts), 여는 괄호로 끝난 이름(open_names), 한 칸의 두 이름
# ---------------------------------------------------------------------------

def test_two_amount_cells_of_one_reason_stay_in_one_cover():
    rows = [["가나비용(다라소송)", "다라로 부담한 비용", "변호비용 : 9만원한도"], [None, None, "인지 + 송달료 : 3만원한도"], NEXT]
    out = riders((1, rows))
    assert [(r.title, [(c.reason, c.amount) for c in r.covers]) for r in out] == [
        ("가나비용(다라소송)", [("다라로 부담한 비용", "변호비용 : 9만원한도\n인지 + 송달료 : 3만원한도")]), ("자차진단비", [("자차로 진단된 경우", "가입금액")])]
    assert len(riders((1, rows), layout=off("split_amounts"))[0].covers) == 2
    # 쪽 첫 행이 앞 쪽 지급금액의 나머지이고 그 아래에 둘째 지급금액이 있는 행
    cut, = riders((1, [["가나비용", "다라로 ", "변호비용 : 9만원한도(공제 "]]), (2, [["", "부담한 비용", "1만원)"], [None, None, "인지 : 3만원한도"]]))
    assert [(c.reason, c.amount) for c in cut.covers] == [("다라로 부담한 비용", "변호비용 : 9만원한도(공제 1만원)\n인지 : 3만원한도")]


def test_a_name_that_ends_with_an_open_bracket_is_held():
    row = [["가나입원비\n(1일-9일)(", "가나로 입원한 경우", "가입금액"]]
    r, = riders((1, row))
    assert r.title == "가나입원비(1일-9일)(" and RR.broken_brackets(r.title)
    assert riders((1, row), layout=off("open_names"))[0].title == "가나입원비(1일-9일)()"
    assert riders((1, [["가나입원비(1일-9일", "가나로 입원한 경우", "가입금액"]]))[0].title == "가나입원비(1일-9일)"


def test_two_names_in_one_cell_become_rider_names():
    r, = riders((1, [["가나사망(다라형),\n마바 가나사망\n(다라형)", "가나로 사망한 경우", "가입금액"]]))
    assert r.names == ("가나사망(다라형)", "마바 가나사망(다라형)") and r.covers[0].name == "가나사망(다라형)"


# ---------------------------------------------------------------------------
# 칸을 채우지 않은 줄(short_lines)과 지급금액 자리까지 걸친 금액표(open_inner)
# ---------------------------------------------------------------------------

def cell_texts(layout, reason, amount):
    """지급사유 칸(150~350)과 지급금액 칸(350~500)에 줄을 적은 표에서 읽은 (지급사유, 지급금액)."""
    lines = [(0, y, 500, y) for y in (100, 130, 250)] + [(x, 100, x, 250) for x in (0, 150, 350, 500)]
    texts = [(10, 110, "구분"), (160, 110, "지급사유"), (360, 110, "지급금액"), (10, 150, "가나수술비")]
    texts += [(x, 140 + 12 * i, t) for x, side in ((152, reason), (352, amount)) for i, t in enumerate(side)]
    page = LinedPage(lines, texts)
    page.chars = tables._line_order(page.chars)         # LinedPage는 숫자를 되돌아가 찍는다. 이 회사의 PDF는 차례대로 찍는다
    r, = riders_from_tables(tables._page_tables(page, 1, tables._Marks(), layout), layout)
    return r.covers[0].reason, r.covers[0].amount


def test_a_line_that_ends_short_is_a_break_and_amount_conditions_are_paragraphs():
    full = "가" * 24                                    # 칸 너비를 채운 줄. 낱말 가운데에서 바뀐 줄이라 붙여 쓴다
    reason, amount = ["가나로 수술한", "경우", full, "다라", "(1회한)"], ["1종 : 가입금액", "2종 : 가입금액의 50%", "마바 1일당", "9만원"]
    assert cell_texts(HK, reason, amount) == (f"가나로 수술한 경우 {full}다라(1회한)", "1종 : 가입금액\n2종 : 가입금액의 50% 마바 1일당 9만원")
    plain = cell_texts(off("short_lines"), reason, amount)
    assert "수술한경우" in plain[0] and "가입금액2종" in plain[1]


def test_amount_table_across_the_reason_and_amount_columns():
    lines = [(0, y, 500, y) for y in (100, 130, 250)] + [(x, 100, x, 130) for x in (350,)] + [(x, 100, x, 250) for x in (0, 150, 500)]
    lines += [(170, y, 480, y) for y in (170, 195, 220)] + [(x, 170, x, 220) for x in (170, 330, 480)]
    texts = [(10, 110, "구분"), (160, 110, "지급사유"), (360, 110, "지급금액"), (10, 150, "가나지원비"), (152, 145, "가나인 경우"),
             (175, 178, "사용금액총액"), (340, 178, "지급금액"), (175, 203, "9만원이상"), (340, 203, "가입금액의 10%")]

    def read(layout):
        page = LinedPage(lines, texts)
        page.chars = tables._line_order(page.chars)
        return [(c.reason, c.amount) for r in riders_from_tables(tables._page_tables(page, 1, tables._Marks(), layout), layout) for c in r.covers]

    expected = [("가나인 경우\n· 사용금액총액: 지급금액\n· 9만원이상: 가입금액의 10%", "")]
    assert read(HK) == expected
    assert read(off("open_inner")) != expected
