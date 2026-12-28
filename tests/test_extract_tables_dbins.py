"""DB손해보험 요약서의 급부 표(DBINS). 이름 칸과 내용 칸 둘뿐이고, 지급사유와 금액이 내용 칸에 함께 적힌 표.

시험 자료는 실제 표의 칸 나뉨, 쪽 넘김, 선의 모양만 본떠 만든 것이다. 담보 이름과 문구는 지어낸 것이다. pdfplumber 없이 돈다.
"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.tables import PageTable, benefit_ranges, riders_from_tables, split_renewal

DB = tables.DBINS
HEAD = ["구분", "보장(보상)내용", ""]


def page(number, *rows, label="특별약관"):
    return PageTable(number, [HEAD, *([name, text, ""] for name, text in rows)], label, head=(1, 1, 2))


def riders(*pages, layout=DB):
    return riders_from_tables(pages, layout)


# ---------------------------------------------------------------------------
# 형식 등록, 절과 구분
# ---------------------------------------------------------------------------

def test_dbins_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["dbins"] is DB and DB.content_heads and DB.content_rows and DB.renewal_pairs and DB.wait_lists
    for name in ("samsungfire", "meritz", "kblife", "hyundai", "kbinsure"):
        layout = tables.LAYOUTS[name]
        assert not (layout.content_heads or layout.content_rows or layout.renewal_pairs or layout.wait_lists or layout.wait_list_names)


def test_section_lines_with_unmapped_blanks_and_labels():
    # 쪽 글자의 빈칸 일부가 NUL로 풀린다. 앞쪽 질문과 답의 문장에 든 같은 말은 절 제목이 아니다
    pages = {1: "A) “2. 보험금 지급사유 및 지급제한 사항”에서 정한 바에 따름", 5: "2.\0보험금\0지급사유\0및\0지급제한\0사항\n1) 가나",
             6: "구분", 9: "2) 보험금 지급제한 사항", 10: "3. 보험료"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, DB)] == [(5, 9)]
    pages[9] = "(2)\0보험금 지급제한 사항"
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, DB)] == [(5, 9)]
    marks = tables._Marks()
    tables._read_marks(["■ 특별약관(가나 관련)"], marks, DB)
    assert marks.label == "특별약관(가나 관련)"
    [main] = riders(page(5, ("가나사망", "▶ 가나한 경우\n● 가입금액 지급"), label="보통약관"))
    [other] = riders(page(5, ("가나사망", "▶ 가나한 경우\n● 가입금액 지급")))
    assert main.main is True and other.main is False


# ---------------------------------------------------------------------------
# 이름: 비갱신형과 갱신형을 한 번에 적은 표시
# ---------------------------------------------------------------------------

def test_renewal_pair_becomes_two_rider_names():
    assert split_renewal("가나진단비(다라고지)(비갱신형/갱신형)") == ("가나진단비(다라고지)", "가나진단비(다라고지)(갱신형)")
    assert split_renewal("가나진단비(다라고지)(비갱신형/갱신형) 특별약관") == ("가나진단비(다라고지)", "가나진단비(다라고지)(갱신형)")
    assert split_renewal("가나진단비(다라고지)(갱신형)") == () == split_renewal("가나진단비(관혈/비관혈)")
    [r] = riders(page(5, ("가나진단비\n(비갱신형/갱신형)", "▶ 가나한 경우\n● 가입금액 지급")))
    assert r.title == "가나진단비(비갱신형/갱신형)"                 # 원문 이름은 그대로 둔다
    assert r.names == ("가나진단비", "가나진단비(갱신형)") and r.covers[0].name == "가나진단비"
    assert [RR.is_renewal(n) for n in r.names] == [False, True]


def test_without_the_switch_the_pair_reads_as_one_renewal_rider():
    [r] = riders(page(5, ("가나진단비(비갱신형/갱신형)", "▶ 가나한 경우\n● 가입금액 지급")), layout=replace(DB, renewal_pairs=False))
    assert r.names == ("가나진단비(비갱신형/갱신형)",) and RR.is_renewal(r.names[0])


# ---------------------------------------------------------------------------
# 쪽 끝에서 잘린 행
# ---------------------------------------------------------------------------

CUT = [
    # (앞 쪽 마지막 행, 뒤 쪽 첫 행, 이은 이름)
    (("가나진단비(고지)", "▶ 가나로 진단확정"), ("", "된 경우\n● 가입금액 지급"), "가나진단비(고지)"),
    (("가나진단비", "▶ 가나로 진단확정된 경우"), ("(3종)\n(고지)", "● 가입금액 지급"), "가나진단비(3종)(고지)"),
    (("가나진단비(최초1회", "▶ 가나로 진단확정된 경우"), ("한)(고지)", "● 가입금액 지급"), "가나진단비(최초1회한)(고지)"),
    (("가나암 및", "▶ 가나로 진단확정"), ("다라암치료비(고지)", "된 경우\n● 가입금액 지급"), "가나암 및다라암치료비(고지)"),
]


@pytest.mark.parametrize("first, second, name", CUT)
def test_a_row_cut_at_the_page_end_is_joined(first, second, name):
    pages = (page(5, ("마바진단비", "▶ 마바한 경우\n● 가입금액 지급"), first), page(6, second, ("사아진단비", "▶ 사아한 경우\n● 가입금액 지급")))
    out = riders(*pages)
    assert [(r.title, r.first_page, r.last_page) for r in out] == [("마바진단비", 5, 5), (name, 5, 6), ("사아진단비", 6, 6)]
    assert out[1].covers[0].reason == "▶ 가나로 진단확정된 경우\n● 가입금액 지급" and out[1].covers[0].amount == ""


def test_without_the_switch_a_name_cut_between_words_makes_two_riders():
    first, second, _ = CUT[3]
    assert [r.title for r in riders(page(5, first), page(6, second), layout=replace(DB, content_rows=False))] == [first[0], second[0]]


def test_a_new_row_at_the_page_top_is_not_joined():
    # 앞 행에 금액 줄이 있으면 "▶" 없이 시작하는 첫 행도 새 특약이다. 이름이 괄호로 시작해도 괄호 묶음뿐이 아니면 이름의 토막이 아니다
    out = riders(page(5, ("가나진단비", "▶ 가나한 경우\n● 가입금액 지급")),
                 page(6, ("다라입원일당", "피보험자가 다라한 경우\n● 1일당 가입금액 지급")),
                 page(7, ("(가족)마바벌금", "▶ 마바한 경우\n● 가입금액 지급")))
    assert [r.title for r in out] == ["가나진단비", "다라입원일당", "(가족)마바벌금"]


# ---------------------------------------------------------------------------
# 세부보장 목록
# ---------------------------------------------------------------------------

def covers(text, layout=DB):
    [r] = riders(page(5, ("가나특약", text)), layout=layout)
    return [(c.name, c.reason) for c in r.covers]


def test_listed_covers_take_the_text_under_their_headings():
    text = ("※ 이 특별약관은 다음 2개의 세부보장으로 구성되어 있음\n-. 가나비(진단)\n-. 가나비(수술)(1사고당\n1회지급)\n"
            "<세부보장 : 가나비(진단)>\n▶ 진단된 경우\n● 가입금액 지급\n<세부보장 : 가나비(수술)(1사고당1회지급)>\n▶ 수술한 경우\n● 가입금액 지급(1회)")
    assert covers(text) == [("가나비(진단)", "▶ 진단된 경우\n● 가입금액 지급"),
                            ("가나비(수술)(1사고당1회지급)", "▶ 수술한 경우\n● 가입금액 지급(1회)")]
    [(name, reason)] = covers(text, replace(DB, content_rows=False))
    assert name == "가나특약" and "세부보장 :" in reason       # 스위치를 끄면 세부보장이 한 행으로 뭉친다


def test_headings_without_brackets_and_a_colon_before_the_reason():
    text = ("※ 이 특별약관은 다음 2개의 세부보장으로 구성되어 있음\n- 가나비(진단)\n- 가나비(수술)\n"
            "▶ 가나비(진단)\n: 진단된 경우\n● 가입금액 지급\n▶ 가나비(수술)\n: 수술한 경우\n● 가입금액 지급(1회)")
    assert covers(text) == [("가나비(진단)", "진단된 경우\n● 가입금액 지급"), ("가나비(수술)", "수술한 경우\n● 가입금액 지급(1회)")]


def test_headings_in_another_order_or_with_a_different_group_still_find_their_names():
    # 제목 줄의 차례가 목록과 다르고, 묶음 하나가 더 적히거나 빠졌다. 이름은 목록의 글자를 쓴다
    text = ("※ 이 특별약관은 다음 3개의 세부보장으로 구성되어 있음\n- 가나비(수술)(1회)\n- 가나비(방사선)(1회)\n- 가나비(입원)(1회)\n"
            "<세부보장 : 가나비(수술)(제외)(1회)>\n▶ 수술\n<세부보장 : 가나비(입원)(제외)(1회)>\n▶ 입원\n<세부보장 : 가나비(방사선)>\n▶ 방사선")
    assert covers(text) == [("가나비(수술)(1회)", "▶ 수술"), ("가나비(방사선)(1회)", "▶ 방사선"), ("가나비(입원)(1회)", "▶ 입원")]


def test_a_listed_cover_without_a_heading_is_left_blank():
    text = ("※ 이 특별약관은 다음 2개의 세부보장으로 구성되어 있음\n- 가나비(진단)\n- 가나비(검사)\n- 가나비(수술)\n"
            "<세부보장 : 가나비(진단)>\n▶ 진단\n<세부보장 : 가나비(수술)>\n▶ 수술")
    assert covers(text) == [("가나비(진단)", "▶ 진단"), ("가나비(검사)", ""), ("가나비(수술)", "▶ 수술")]


OWN = ("※ 이 특별약관은 다음 3개의 세부보장으로 구성되어 있음\n- 가나진단비(다라염)\n- 가나진단비(마바질환)\n- 가나진단비(사아 상해)\n"
       "▶ 다라염으로 진단된 경우\n● 아래의 금액 지급\n· 다라염: 1년미만 50%\n"
       "▶ 마바질환으로 진단된 경우\n● 아래의 금액 지급\n· 마바질환: 90일미만 5%\n"
       "▶ 사아상해로 진단된 경우\n● 가입금액 지급")


def test_covers_without_headings_take_their_own_paragraph():
    """제목 줄은 없지만 세부보장마다 지급사유 문단과 금액이 따로 있다. 다른 세부보장의 금액표가 섞이지 않는다."""
    assert covers(OWN) == [("가나진단비(다라염)", "▶ 다라염으로 진단된 경우\n● 아래의 금액 지급\n· 다라염: 1년미만 50%"),
                           ("가나진단비(마바질환)", "▶ 마바질환으로 진단된 경우\n● 아래의 금액 지급\n· 마바질환: 90일미만 5%"),
                           ("가나진단비(사아 상해)", "▶ 사아상해로 진단된 경우\n● 가입금액 지급")]


@pytest.mark.parametrize("old, new", [
    ("▶ 사아상해로", "▶ 그 밖의 상해로"),                    # 문단에 어느 세부보장의 낱말도 없다
    ("▶ 사아상해로", "▶ 마바질환이나 사아상해로"),            # 한 문단에 둘의 낱말이 있다
    ("▶ 사아상해로", "사아상해로"),                          # 문단 수가 세부보장 수와 다르다
    ("- 가나진단비(사아 상해)", "- 가나진단비(사아 상해)(1회)"),   # 다른 이름에 없는 괄호 묶음이 둘이다
])
def test_paragraphs_that_cannot_be_told_apart_stay_shared(old, new):
    out = covers(OWN.replace(old, new))
    assert len(out) == 3 and len({text for _, text in out}) == 1


def test_a_listed_name_missing_a_bracket_is_completed_from_the_table():
    text = ("※ 이 특별약관은 다음 2개의 세부보장으로 구성되어 있음\n- 가나 치료비(다라제외)(위)\n- 가나 치료비다라제외)(폐)\n"
            "▶ 세부보장에 해당하는 경우\n● 아래의 금액 지급\n\n· 가나치료비(다라제외)(위): 100%\n· 가나치료비(다라제외)(폐): 100%\n")
    assert [n for n, _ in covers(text)] == ["가나 치료비(다라제외)(위)", "가나 치료비(다라제외)(폐)"]
    # 금액표에 같은 글자의 이름이 없으면 그대로 두고, 행을 만들 때 보류한다
    other = covers(text.replace("· 가나치료비(다라제외)(폐)", "· 가나치료비(폐)"))
    assert other[1][0] == "가나 치료비다라제외)(폐)" and RR.broken_brackets(other[1][0])


TWICE = "▶ 피보험자가 가나로 사망한 경우\n● 가입금액 지급\n▶ 피보험자가 가나로 후유장해가 발생한 경우\n● 가입금액의 3% ~ 100% 지급"


def test_two_paid_paragraphs_become_two_covers_with_the_rider_name():
    """사망과 후유장해처럼 지급사유와 금액이 따로인 두 급부. 이름은 새로 짓지 않고 특약 이름을 쓴다(판독자가 대상을 적는다)."""
    [r] = riders(page(5, ("가나사망·후유장해\n(비갱신형/갱신형)", TWICE)))
    assert [(c.name, c.reason) for c in r.covers] == [
        ("가나사망·후유장해", "▶ 피보험자가 가나로 사망한 경우\n● 가입금액 지급"),
        ("가나사망·후유장해", "▶ 피보험자가 가나로 후유장해가 발생한 경우\n● 가입금액의 3% ~ 100% 지급")]
    # 둘째 문단이 한도나 지급 규칙이면 한 급부다
    for rule in ("▶ 연간 총 지급액은 아래의 금액을 한도로 함\n● 가나: 1천만원", "▶ 피보험자가 여러 번 수술한 경우 한 번만 지급"):
        [r] = riders(page(5, ("가나수술비", "▶ 피보험자가 수술한 경우\n● 가입금액 지급\n" + rule)))
        assert len(r.covers) == 1
    [r] = riders(page(5, ("가나사망", TWICE)), layout=replace(DB, content_rows=False))
    assert len(r.covers) == 1


def test_covers_sharing_one_reason_and_table_get_the_whole_text():
    text = ("※ 이 특별약관은 다음 2개의 세부보장으로 구성되어 있음\n-. 가나비(위)\n-. (남성의 경우)가나비(남)\n(여성의 경우)가나비(여)\n"
            "▶ 세부보장에 해당하는 경우\n● 세부보장별 아래의 금액 지급\n\n· 구분: 지급금액\n· 가나비(위): 50%\n")
    shared = "▶ 세부보장에 해당하는 경우\n● 세부보장별 아래의 금액 지급\n· 구분: 지급금액\n· 가나비(위): 50%"
    assert covers(text) == [("가나비(위)", shared), ("(남성의 경우)가나비(남)", shared), ("(여성의 경우)가나비(여)", shared)]


# ---------------------------------------------------------------------------
# 내용 칸 안의 금액표
# ---------------------------------------------------------------------------

def h(x0, x1, y):
    return tables._edge(x0, y, x1, y)


def v(x, top, bottom):
    return tables._edge(x, top, x, bottom)


def put(text, x0, top):
    """왼쪽부터 찍은 글자들. 칸을 가리는 자리(at)를 붙인다."""
    out = []
    for ch in text:
        out.append({"text": ch, "x0": x0, "x1": x0 + 5, "top": top, "bottom": top + 8})
        x0 += 5
    return out


def grid_lines(edges, texts, shaded=()):
    chars = tables._numbered([c for t in texts for c in put(*t)])
    grids = tables._grids([e for e in edges if e["orientation"] == "h"], [e for e in edges if e["orientation"] == "v"], chars, shaded)
    return [l for l in tables._grid_text(chars, grids).split("\n") if l]


def test_open_sided_table_repeats_merged_labels_on_every_row():
    # 양옆 테두리가 없고 세로선이 가로선에 닿지 않는다. 맨 왼쪽 이름은 세 행에 걸쳐 병합되고, 오른쪽 칸들만 가르는 가로선은 떠 있다
    edges = [h(0, 200, 0), h(0, 200, 20), h(68, 128, 40), h(68, 128, 60), h(142, 200, 40), h(142, 200, 60), h(0, 200, 80),
             v(60, 3, 17), v(60, 24, 76), v(135, 3, 17), v(135, 24, 35), v(135, 45, 55), v(135, 65, 76)]
    texts = [("구분", 10, 5), ("횟수", 80, 5), ("금액", 150, 5), ("가나", 10, 46), ("1회", 80, 26), ("50%", 150, 26),
             ("2회", 80, 46), ("75%", 150, 46), ("3회", 80, 66), ("100%", 150, 66), ("바깥글", 10, 100)]
    assert grid_lines(edges, texts) == ["· 구분: 횟수 금액", "· 가나: 1회 50%", "· 가나: 2회 75%", "· 가나: 3회 100%", "바깥글"]


def test_a_small_table_inside_a_merged_cell_applies_to_all_its_labels():
    # 오른쪽 칸 하나에 제 테두리가 있는 경과기간 표가 들어 있다. 행마다 짝지으면 이름마다 일부 기간만 적힌 것처럼 읽힌다
    edges = [h(0, 200, 0), h(0, 200, 20), h(0, 97, 60), h(0, 200, 100), v(97, 0, 100), v(100, 22, 98), v(150, 22, 98), v(198, 22, 98),
             h(100, 198, 22), h(100, 198, 60), h(100, 198, 98)]
    texts = [("구분", 10, 5), ("지급금액", 120, 5), ("가나", 10, 35), ("다라", 10, 75), ("1년미만", 105, 35), ("50%", 155, 35),
             ("1년이상", 105, 75), ("100%", 155, 75)]
    assert grid_lines(edges, texts) == ["· 구분: 지급금액", "· 가나/다라: 1년미만 50%", "· 가나/다라: 1년이상 100%"]


def test_one_column_table_and_shaded_header_cells():
    assert grid_lines([h(0, 100, 0), h(0, 100, 20), h(0, 100, 40)], [("한도", 10, 5), ("4천만원", 10, 25)]) == ["· 한도", "· 4천만원"]
    # 머리행 아래에 선이 없고 머리 칸에 바탕색만 칠했다
    edges = [h(0, 100, 0), v(50, 0, 60), h(0, 100, 40), h(0, 100, 60)]
    texts = [("기간", 10, 5), ("금액", 60, 5), ("가", 10, 26), ("25%", 60, 26), ("나", 10, 46), ("50%", 60, 46)]
    shaded = [h(2, 48, 18), h(52, 98, 18), h(2, 48, 2), h(52, 98, 2)]
    assert grid_lines(edges, texts, shaded) == ["· 기간: 금액", "· 가: 25%", "· 나: 50%"]
    assert grid_lines(edges, texts) != grid_lines(edges, texts, shaded)


# ---------------------------------------------------------------------------
# 쪽 읽기: 바깥 표의 선은 이름 칸과 내용 칸 둘
# ---------------------------------------------------------------------------

class ContentPage:
    """이름 칸(0~100)과 내용 칸(100~400)의 표 하나가 있는 쪽. 표는 끝까지 그은 선으로만 찾는다(find_tables)."""

    def __init__(self, rows, head=("구분", "보장(보상)내용"), extra_lines=(), extra_chars=()):
        self.bbox, self.lines, self.rects = (0, 0, 400, 600), [], []
        rows = ([head] if head else []) + rows
        ys = [100.0 + 60 * i for i in range(len(rows) + 1)]
        self.chars = [c for y, (name, text) in zip(ys, rows) for c in put(name, 10, y + 5)] + [
            c for y, (name, text) in zip(ys, rows) for k, line in enumerate(text.split("\n")) for c in put(line, 110, y + 5 + 10 * k)]
        self.chars += list(extra_chars)
        self.lines = [h(0, 400, y) for y in ys] + [v(x, ys[0], ys[-1]) for x in (0, 100, 400)] + list(extra_lines)

    def find_tables(self, settings):
        ys = sorted({e["top"] for e in settings["explicit_horizontal_lines"] if e["x1"] - e["x0"] >= 399})
        xs = sorted({e["x0"] for e in settings["explicit_vertical_lines"] if e["top"] <= ys[0] and e["bottom"] >= ys[-1]})
        rows = [SimpleNamespace(cells=[(a, t, b, u) for a, b in zip(xs, xs[1:])], bbox=(xs[0], t, xs[-1], u)) for t, u in zip(ys, ys[1:])]
        return [SimpleNamespace(bbox=(xs[0], ys[0], xs[-1], ys[-1]), rows=rows, cells=[c for r in rows for c in r.cells])]

    def crop(self, box):
        return SimpleNamespace(extract_text=lambda: "□\0특별약관" if box[1] < 50 else "")


def read(made, marks=None, layout=DB):
    return tables._page_tables(made, 1, marks or tables._Marks(), layout)


def test_content_page_is_read_with_the_amount_left_in_the_reason():
    made = ContentPage([("가나진단비", "▶\0가나한 경우\n●\0가입금액 지급"), ("다라진단비", "▶ 다라한 경우\n● 가입금액의 50% 지급")])
    read_tables = read(made)
    assert [t.label for t in read_tables] == ["특별약관"]
    assert [(r.title, r.covers[0].reason, r.covers[0].amount) for r in riders_from_tables(read_tables, DB)] == [
        ("가나진단비", "▶ 가나한 경우\n● 가입금액 지급", ""), ("다라진단비", "▶ 다라한 경우\n● 가입금액의 50% 지급", "")]
    # 스위치를 끄면 지급사유, 지급금액 머리가 없어 급부 표로 읽지 못한다
    assert read(made, layout=replace(DB, content_heads=())) == []


def test_full_width_digits_and_signs_are_read_as_half_width():
    # 기계 검사는 반각 "%"와 숫자만 찾는다. 원문이 "50％", "１년미만"으로 적은 감액도 원문에 있는 값으로 읽혀야 한다
    [table] = read(ContentPage([("가나진단비", "▶ 가나한 경우\n● 가입금액 지급단，１년미만 50％")]))
    assert table.rows[1][1].endswith("가입금액 지급단,1년미만 50%")
    [r] = riders_from_tables([table], DB)
    cover = RR.CoverView("R001-1", r.title, r.covers[0].reason, "", 1)
    cut = {**RR.DEFAULTS, "번호": "R001-1", "꼴": RR.RATIO, "지급률": 100, "감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]}
    assert RR.machine_checks(cover, cut)[0] == []


def test_hidden_tiny_digit_is_dropped():
    tiny = {"text": "1", "x0": 109.0, "x1": 109.2, "top": 166.0, "bottom": 166.5}
    [table] = read(ContentPage([("가나수술비", "50만원 지급")], extra_chars=[tiny]))
    assert table.rows[1][1] == "50만원 지급"


def test_gray_header_cells_split_the_header_from_the_first_row_but_highlights_do_not():
    lines = [h(110, 390, 163), v(250, 163, 217), h(110, 390, 217)]
    def fill(x0, x1, color):
        return {"x0": x0, "x1": x1, "top": 164.0, "bottom": 182.0, "fill": True, "stroke": False, "non_stroking_color": color}
    texts = put("기간", 120, 168) + put("금액", 260, 168) + put("1년미만", 120, 198) + put("50%", 260, 198)
    def content(color):
        made = ContentPage([("가나진단비", "")], extra_lines=lines, extra_chars=texts)
        made.rects = [fill(112, 248, color), fill(252, 388, color)]
        return [l for l in read(made)[0].rows[1][1].split("\n") if l]
    assert content((0.8471,)) == content(0.8471) == ["· 기간: 금액", "· 1년미만: 50%"]
    assert content((1.0, 1.0, 0.0)) == ["· 기간1년미만: 금액50%"]


def test_a_second_border_line_inside_the_cell_is_not_an_amount_table():
    # 내용 칸 테두리 바로 안쪽에 겹줄로 그은 선. 금액표로 보면 칸의 글 전체가 표의 칸 하나가 된다
    inner = [h(103, 400, 163), h(103, 400, 217), v(103, 163, 217)]
    [table] = read(ContentPage([("가나진단비", "▶ 가나한 경우\n● 가입금액 지급")], extra_lines=inner))
    assert table.rows[1][1] == "▶ 가나한 경우\n● 가입금액 지급"


def test_a_table_without_a_header_continues_only_in_the_same_columns():
    marks = tables._Marks()
    first = read(ContentPage([("가나배상", "▶ 가나한 경우 자기부담")]), marks)
    rest = read(ContentPage([("", "금을 뺌\n● 가입금액 한도")], head=None), marks)
    assert [t.head for t in first + rest] == [(1, 1, 2), (0, 1, 2)]
    misses = []
    assert tables._page_tables(ContentPage([("", "다른 표")], head=None), 1, tables._Marks(), DB, misses) == [] and misses


def test_pieces_keep_the_common_format_for_the_later_tools():
    data = tables.riders_to_json(riders(page(5, ("가나진단비(비갱신형/갱신형)", "▶ 가나한 경우\n● 가입금액 지급"))))
    [piece] = data["조각"]
    assert piece["특별약관"] == "가나진단비(비갱신형/갱신형)" and piece["특약명들"] == ["가나진단비", "가나진단비(갱신형)"]
    assert set(piece["세부보장"][0]) == {"보장명", "지급사유", "지급금액", "쪽", "적용범위"}
    [view] = RR.load_pieces(data)
    assert view.names == ("가나진단비", "가나진단비(갱신형)") and view.segment == "" and view.covers[0].amount == ""
