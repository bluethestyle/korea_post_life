"""롯데손해보험 요약서의 급부 표(LOTTEINS). 이름 칸과 내용 칸 둘뿐이고, 이름 칸 하나가 심사유형 행 둘에 걸쳐 병합된 표.

테스트 자료는 실제 표의 칸 나뉨, 쪽 넘김, 선의 모양만 본떠 만든 것이다. 담보 이름과 문구는 지어낸 것이다. pdfplumber 없이 돈다.
"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.tables import PageTable, benefit_ranges, riders_from_tables

LOTTE = tables.LOTTEINS
HEAD = ["보장명", "지급사유 및 지급금액", ""]
PAID = "가나한 경우 보험가입금액 지급"
SIMPLE, NORMAL = "[간편심사형Ⅱ]\n가나한 경우 아래 금액 지급", "[일반심사형]\n진단확정된 가나인 경우 아래 금액 지급"


def page(number, *rows, label="특별약관"):
    """이름이 None인 행은 이름 셀이 위 행과 병합된 행이다."""
    return PageTable(number, [HEAD, *([name, text, ""] for name, text in rows)], label, head=(1, 1, 2))


def riders(*pages, layout=LOTTE):
    return riders_from_tables(pages, layout)


def shown(found):
    return [(r.title, [(c.only, c.reason) for c in r.covers]) for r in found]


# ---------------------------------------------------------------------------
# 형식 등록, 절과 구분
# ---------------------------------------------------------------------------

def test_lotteins_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["lotteins"] is LOTTE
    assert LOTTE.content_heads and LOTTE.content_rows and LOTTE.renewal_pairs
    assert LOTTE.shared_names and LOTTE.form_rows and LOTTE.paid_sentence and LOTTE.bare_names and LOTTE.own_covers and LOTTE.column_lists
    others = [layout for name, layout in tables.LAYOUTS.items() if name != "lotteins"]
    assert len(others) == 8
    for layout in others:
        assert not (layout.shared_names or layout.paid_sentence or layout.bare_names or layout.own_covers or layout.column_lists) and layout.form_rows is None


@pytest.mark.parametrize("box, gap", [("\uf000", "\0"), ("\uf000", " "), ("□", " ")])
def test_section_lines_with_an_unmapped_box_and_blanks(box, gap):
    title = f"{box}{gap}보험금{gap}지급사유{gap}및{gap}지급금액"
    pages = {8: f"2.{gap}보험금{gap}지급사유,{gap}지급금액{gap}및{gap}지급제한사항", 9: f"가나\n{title}\n◦{gap}보통약관",
             10: "구분", 12: f"{box}{gap}보험금{gap}지급제한{gap}사항", 13: "3. 보험료"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, LOTTE)] == [(9, 12)]


def test_label_lines_and_the_main_contract():
    def label(line):
        marks = tables._Marks()
        tables._read_marks([line], marks, LOTTE)
        return marks.label
    assert [label(l) for l in ("◦ 보통약관", "◦ 특별약관", "◦ 가나 및 다라 관련 특별약관")] == ["보통약관", "특별약관", "가나 및 다라 관련 특별약관"]
    assert label("◦ 가나 특별약관 가입자는 다른 표를 본다") == ""
    [main] = riders(page(5, ("가나사망", PAID), label="보통약관"))
    [other] = riders(page(5, ("가나사망", PAID)))
    assert main.main is True and other.main is False


# ---------------------------------------------------------------------------
# 이름
# ---------------------------------------------------------------------------

def test_renewal_pair_names_and_the_word_before_the_mark():
    plain, marked = riders(page(5, ("가나진단비\n(1회한)\n(비갱신형/갱신형)", PAID), ("다라치료비\n(간편형Ⅱ)\n특별약관\n(비갱신형/갱신형)", PAID)))
    assert plain.title == "가나진단비(1회한)(비갱신형/갱신형)" and plain.names == ("가나진단비(1회한)", "가나진단비(1회한)(갱신형)")
    assert marked.title == "다라치료비(간편형Ⅱ)(비갱신형/갱신형)" and marked.names == ("다라치료비(간편형Ⅱ)", "다라치료비(간편형Ⅱ)(갱신형)")
    assert [RR.is_renewal(n) for n in marked.names] == [False, True]
    [kept] = riders(page(5, ("다라치료비(간편형Ⅱ)\n특별약관\n(비갱신형/갱신형)", PAID)), layout=replace(LOTTE, bare_names=False))
    assert kept.names[0] == "다라치료비(간편형Ⅱ)특별약관"


# ---------------------------------------------------------------------------
# 이름 칸 하나에 행 둘: 심사유형 행과 급부 둘
# ---------------------------------------------------------------------------

def test_form_rows_become_covers_with_their_scope():
    [r] = riders(page(5, ("가나입원비\n(간편형Ⅱ)", SIMPLE), (None, NORMAL)))
    assert r.title == "가나입원비(간편형Ⅱ)" and [c.name for c in r.covers] == ["가나입원비(간편형Ⅱ)"] * 2
    assert [c.only for c in r.covers] == ["간편심사형Ⅱ", "일반심사형"]
    assert r.covers[0].reason == "[간편심사형Ⅱ]\n가나한 경우 아래 금액 지급"      # 표시는 지급사유에도 남고 제 줄에 있다
    pieces = RR.load_pieces(tables.riders_to_json([r]))
    for form in ("간편심사형Ⅱ", "일반심사형"):                                    # 읽을단계로 심사유형 하나만 고를 수 있다
        [kept], dropped, _ = RR.for_stages(pieces, [form])
        assert [c.only for c in kept.covers] == [form] and len(dropped) == 1
    [plain] = riders(page(5, ("가나입원비", SIMPLE), (None, NORMAL)), layout=replace(LOTTE, form_rows=None))
    assert [c.only for c in plain.covers] == ["", ""]


def test_two_benefits_under_one_name_are_two_covers_without_a_scope():
    first, second = riders(page(5, ("가나사망·후유장해", "사망하면 보험가입금액 지급"), (None, "장해상태면 보험가입금액×지급률 지급"), ("다라진단비", PAID)))
    assert [(c.only, c.reason[:3]) for c in first.covers] == [("", "사망하"), ("", "장해상")] and second.title == "다라진단비"


# ---------------------------------------------------------------------------
# 쪽 끝에서 잘린 행
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("first, second, name", [
    (("가나진단비", "가나로 진단되면 아래 금액 지급"), ("(비갱신형/갱신형)", "1년이상 100%"), "가나진단비(비갱신형/갱신형)"),
    (("가나치료비(다라암및마바", "가나하면 아래 금액 지급 (1회한)"), ("암)(1회한)", "1년이상 100%"), "가나치료비(다라암및마바암)(1회한)"),
    (("가나치료비", "가나한 경우 아래 금액 지급"), ("", "1년이상 100%"), "가나치료비"),
    (("가나인조혈", "가나질환을 수술하면 아래 금액"), ("관치환수술비", "지급(1회한)"), "가나인조혈관치환수술비"),      # 이름이 낱말 가운데서 갈렸다
    (("가나진단비", "가나한 경우 보험가입금액 지급"), ("(비갱신형/갱신형)", ""), "가나진단비(비갱신형/갱신형)"),               # 이름만 넘어왔다
])
def test_a_row_cut_at_the_page_end_is_joined(first, second, name):
    [r] = riders(page(5, first), page(6, second))
    assert r.title == name and (r.first_page, r.last_page) == (5, 6) and len(r.covers) == 1
    assert r.covers[0].reason == f"{first[1]}{second[1]}"


def test_a_new_row_at_the_page_top_or_under_another_label_is_not_joined():
    assert len(riders(page(5, ("가나진단비", PAID)), page(6, ("다라진단비", PAID)))) == 2
    assert len(riders(page(5, ("가나진단비", "가나한 때"), label="상해 관련 특별약관"), page(6, ("다라진단비", PAID), label="질병 관련 특별약관"))) == 2


def test_the_paid_word_decides_only_with_the_switch():
    # DB손해보험의 기준(금액 줄 "●"이 아직 없으면 잘린 행)을 쓰면 문장으로 적은 표의 새 행이 모두 앞 행에 붙는다
    joined = riders(page(5, ("가나진단비", PAID)), page(6, ("다라진단비", PAID)), layout=replace(LOTTE, paid_sentence=False))
    assert [r.title for r in joined] == ["가나진단비다라진단비"]


def test_a_repeated_name_continues_the_cover_or_opens_the_next_form():
    # 심사유형 행 둘이 세 쪽에 걸친 특약. 쪽마다 이름을 다시 적는다
    [r] = riders(page(5, ("가나수술비", SIMPLE)), page(6, ("가나수술비", "1년이상 100%"), (None, NORMAL)), page(7, ("가나수술비", "1년이상 50%")))
    assert shown([r]) == [("가나수술비", [("간편심사형Ⅱ", "[간편심사형Ⅱ]\n가나한 경우 아래 금액 지급1년이상 100%"),
                                    ("일반심사형", "[일반심사형]\n진단확정된 가나인 경우 아래 금액 지급1년이상 50%")])]
    [r] = riders(page(5, ("가나수술비", SIMPLE)), page(6, ("가나수술비", NORMAL)))
    assert [(c.only, c.page) for c in r.covers] == [("간편심사형Ⅱ", 5), ("일반심사형", 6)] and r.last_page == 6


def test_a_name_cut_before_the_next_form_row_goes_to_the_name_row():
    [r] = riders(page(5, ("가나수술비", SIMPLE)), page(6, ("(비갱신형/갱신형)", NORMAL)))
    assert r.title == "가나수술비(비갱신형/갱신형)" and [(c.name, c.only) for c in r.covers] == [("가나수술비", "간편심사형Ⅱ"), ("가나수술비", "일반심사형")]


def test_the_same_rider_written_twice_on_one_page_stays_two_pieces():
    assert [r.title for r in riders(page(5, ("가나입원비", PAID), ("가나입원비", PAID)))] == ["가나입원비", "가나입원비"]


# ---------------------------------------------------------------------------
# 문단
# ---------------------------------------------------------------------------

def test_period_and_amount_lines_and_rider_headings_open_paragraphs():
    text = "가나한 경우 아래 금액\n지급\n∎ 1년 미만\n⦁ 지급금액 : 50%\n<가나진단비 특별약관>\n가[버거\n병] 뼈\n[나다] 라"
    assert riders(page(5, ("가나진단비", text)))[0].covers[0].reason.split("\n") == [
        "가나한 경우 아래 금액지급", "∎ 1년 미만", "⦁ 지급금액 : 50%", "<가나진단비 특별약관>", "가[버거병] 뼈[나다] 라"]


# ---------------------------------------------------------------------------
# 내용 셀 하나에 적힌 세부보장 여럿(own_covers)
# ---------------------------------------------------------------------------

HALF = "보험가입금액의 50% / 보험가입금액의 100%"
OWN_HALF = "그 보장 보험가입금액의 50% / 그 보장 보험가입금액의 100%"


def covers(text, name="가나치료비", layout=LOTTE):
    return [(c.name, c.reason.split("\n")) for c in riders(page(5, (name, text)), layout=layout)[0].covers]


def test_titled_benefits_in_one_cell_become_covers_with_their_own_table():
    text = ("가나치료비(다라진단)보장\n\n다라로 진단된 때 아래 금액을 준다(1회한)\n· 기간: 1년미만 / 1년이상\n· 금액: " + HALF +
            "\n\n가나치료비(마바치료(본인부담포함))보장\n\n마바치료를 하면 아래 금액 지급\n<보험가입금액 6,000만원>\n· 횟수: 1년미만 / 1년이상\n· 1회이상: 50만원 100만원")
    assert covers(text) == [
        ("가나치료비(다라진단)보장", ["다라로 진단된 때 아래 금액을 준다(1회한)", "· 기간: 1년미만 / 1년이상", f"· 금액: {HALF}"]),
        ("가나치료비(마바치료(본인부담포함))보장", ["마바치료를 하면 아래 금액 지급", "<보험가입금액 6,000만원>", "· 횟수: 1년미만 / 1년이상", "· 1회이상: 50만원 100만원"])]
    assert [name for name, _ in covers(text, layout=replace(LOTTE, own_covers=False))] == ["가나치료비"]


def test_titled_benefits_take_their_line_from_a_shared_table():
    text = ("다라진단보장\n\n다라로 진단된 때 지급(1회한)\n\n종합병원 다라치료(연간1회한)보장\n\n다라치료를 받은 때 지급\n· 횟수: 1년미만 / 1년이상\n"
            f"· 다라진단보장: {OWN_HALF}\n· 종합병원다라치료(연간1회한)보장: {OWN_HALF}")
    assert covers(text) == [
        ("다라진단보장", ["다라로 진단된 때 지급(1회한)", "· 횟수: 1년미만 / 1년이상", f"· 다라진단보장: {OWN_HALF}"]),
        ("종합병원 다라치료(연간1회한)보장", ["다라치료를 받은 때 지급", "· 횟수: 1년미만 / 1년이상", f"· 종합병원다라치료(연간1회한)보장: {OWN_HALF}"])]


def test_named_lines_of_a_cover_table_become_covers_and_keep_the_scope():
    text = ("[간편심사형Ⅱ]\n\n가나하면 세부보장마다 아래 금액 지급\n· 세부보장: 90일 미만 / 1년미만 / 1년이상\n· 다라보장: 보험가입금액의 5% " + HALF +
            "\n\n· 세부보장: 1년미만 / 1년이상\n· 마바보장: 가암 " + OWN_HALF + "\n· 마바보장: 나암 " + OWN_HALF + "\n※ 단, 보장 제외")
    [r] = riders(page(5, ("가나치료비", text)))
    assert [(c.name, c.only) for c in r.covers] == [("다라보장", "간편심사형Ⅱ"), ("마바보장", "간편심사형Ⅱ")]
    assert r.covers[0].reason.split("\n") == ["[간편심사형Ⅱ]", "가나하면 세부보장마다 아래 금액 지급", "· 세부보장: 90일 미만 / 1년미만 / 1년이상",
                                              f"· 다라보장: 보험가입금액의 5% {HALF}", "※ 단, 보장 제외"]
    assert r.covers[1].reason.split("\n")[2:] == ["· 세부보장: 1년미만 / 1년이상", f"· 마바보장: 가암 {OWN_HALF}", f"· 마바보장: 나암 {OWN_HALF}", "※ 단, 보장 제외"]


@pytest.mark.parametrize("text, names", [
    (f"수술1회당 아래 금액 지급\n· 기간: 1년 미만 / 1년 이상\n· 18대질병수술비보장: {HALF}\n· 4대질병수술비보장(다라포함): {HALF}", ["18대질병수술비보장", "4대질병수술비보장(다라포함)"]),
    (f"세부보장에 따라 아래 금액 지급\n· 기간: 1년미만 / 1년이상\n· 수술(매회): {HALF}\n· 약물치료: {HALF}", ["수술(매회)", "약물치료"]),
    (f"아래 금액 지급\n· 기간: 1년미만 / 1년이상\n· 가암: {HALF}\n· 나암: {HALF}", ["가나치료비"]),              # 가입금액 하나에 항목마다 비율이 붙는다
    (f"아래 금액 지급\n· 기간: 1년미만 / 1년이상\n· '1종'수술시: 가나수술(1종)보장의 {HALF}\n· '2종'수술시: 가나수술(2종)보장의 {HALF}", ["가나치료비"]),
    (f"세부보장에 따라 아래 금액 지급\n· 기간: 1년미만 / 1년이상\n· 금액: {HALF}", ["가나치료비"]),              # 이름이 하나뿐이다
    ("다음 치료 보장\n가나한 경우 보험가입금액 지급", ["가나치료비"]),                                      # 제목 줄이 하나뿐이다
])
def test_only_tables_with_their_own_sums_are_split(text, names):
    assert [name for name, _ in covers(text)] == names


# ---------------------------------------------------------------------------
# 쪽 읽기: 이름 셀이 병합된 행을 나누는 선과 금액표의 선
# ---------------------------------------------------------------------------

def h(x0, x1, y):
    return tables._edge(x0, y, x1, y)


def v(x, top, bottom):
    return tables._edge(x, top, x, bottom)


def put(text, x0, top):
    return [{"text": ch, "x0": x0 + 5 * i, "x1": x0 + 5 * i + 5, "top": top, "bottom": top + 8} for i, ch in enumerate(text)]


class SharedPage:
    """이름 칸(0~100) 하나에 내용 칸(100~400) 행 둘이 있는 표. 행 하나의 높이는 100pt다. 둘째 행을 나누는 선은 내용 칸에만 있다."""

    def __init__(self, first, second, extra=()):
        self.bbox, self.rects = (0, 0, 400, 600), []
        self.chars = put("보장명", 10, 105) + put("지급사유 및 지급금액", 110, 105) + put("가나입원비", 10, 220)
        for top, text in ((125, first), (225, second)):
            for k, line in enumerate(text.split("\n")):
                self.chars += put(line, 105, top + 10 * k)
        self.lines = [h(0, 400, 100), h(0, 400, 120), h(100, 400, 220), h(0, 400, 320), v(0, 100, 320), v(100, 100, 320), v(400, 100, 320)]
        for line, chars in extra:
            self.lines += line
            self.chars += chars

    def find_tables(self, settings):
        ys = sorted({e["top"] for e in settings["explicit_horizontal_lines"] if e["x0"] <= 100 and e["x1"] == 400})
        whole = {e["top"] for e in settings["explicit_horizontal_lines"] if e["x0"] == 0}
        rows = []
        for t, u in zip(ys, ys[1:]):
            name = (0, t, 100, next(y for y in ys if y >= u and y in whole)) if t in whole else None
            rows.append(SimpleNamespace(cells=[name, (100, t, 400, u)], bbox=(0 if name else 100, t, 400, u)))
        return [SimpleNamespace(bbox=(0, 100, 400, 320), rows=rows, cells=[c for r in rows for c in r.cells if c])]

    def crop(self, box):
        return SimpleNamespace(extract_text=lambda: "◦\0특별약관" if box[1] < 50 else "")


def read(made, layout=LOTTE):
    misses = []
    return tables._page_tables(made, 1, tables._Marks(), layout, misses), misses


def test_a_line_across_the_content_cell_splits_rows_and_an_amount_table_does_not():
    small = ([h(107, 390, 160), h(107, 390, 180), h(107, 390, 200), v(107, 160, 200), v(200, 160, 200), v(390, 160, 200)],
             put("구분", 120, 165) + put("1년이상", 210, 165) + put("금액", 120, 185) + put("50%", 210, 185))
    made = SharedPage("[간편심사형Ⅱ]\n가나한 경우 지급", "[일반심사형]\n다라한 경우 지급", [small])
    [table], misses = read(made)
    assert table.label == "특별약관" and not misses and [row[0] for row in table.rows] == ["보장명", "가나입원비", None]
    assert shown(riders_from_tables([table], LOTTE)) == [("가나입원비", [
        ("간편심사형Ⅱ", "[간편심사형Ⅱ]\n가나한 경우 지급\n· 구분: 1년이상\n· 금액: 50%"), ("일반심사형", "[일반심사형]\n다라한 경우 지급")])]
    [merged], _ = read(made, replace(LOTTE, shared_names=False))         # 끄면 행을 나누는 선을 금액표의 선으로 보아 한 행이 된다
    assert len(merged.rows) == 2


def test_a_short_line_ends_its_paragraph():
    full = "가" * 56                                                    # 셀 너비를 채운 줄
    [table], _ = read(SharedPage(f"가나진단보장\n{full}\n지급\n다라", "마바한 경우 지급"))
    assert riders_from_tables([table], LOTTE)[0].covers[0].reason.split("\n") == ["가나진단보장", full + "지급", "다라"]
    [table], _ = read(SharedPage(f"가나진단보장\n{full}\n지급\n다라", "마바한 경우 지급"), replace(LOTTE, paid_sentence=False))
    assert riders_from_tables([table], LOTTE)[0].covers[0].reason == f"가나진단보장{full}지급다라"


def test_pieces_keep_the_common_format_for_the_later_tools():
    data = tables.riders_to_json(riders(page(5, ("가나입원비(비갱신형/갱신형)", SIMPLE), (None, NORMAL))))
    [piece] = data["조각"]
    assert piece["특약명들"] == ["가나입원비", "가나입원비(갱신형)"]
    assert set(piece["세부보장"][0]) == {"보장명", "지급사유", "지급금액", "쪽", "적용범위"}
    [view] = RR.for_layout(RR.load_pieces(data), LOTTE)
    assert view.content and view.segment == "" and [c.amount for c in view.covers] == ["", ""]
    assert [p.names for p in RR.pick_renewal([view], False)] == [("가나입원비",)]
