"""신한라이프 요약서의 특약별 작은 표(blocks.SHINHANLIFE).

테스트 자료는 신한라이프 요약서의 구조("∘ 특약" 제목 줄, "가. 간편심사형" 줄, "[… 보장계약]" 줄, 표 앞의 "※" 문단, 칸마다 바탕색을 칠한
표, 구분 칸과 금액 칸의 짝)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구는 지어낸 것이다. 급부 절의 시작과 끝 제목 줄, 심사유형과
계약 단계의 이름, 심사유형에 한한 단서의 형식만 설정이 찾는 글 그대로다.
"""
import importlib.util
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from postlife.extract import blocks as B
from postlife.extract import reader_rows as RR
from postlife.extract import tables as T
from postlife.extract.blocks import SHINHANLIFE, Row, Table, Text

_SPLIT = importlib.util.spec_from_file_location(
    "split_pieces_shinhanlife", Path(__file__).resolve().parents[1] / "scripts" / "split_pieces.py")
split_pieces = importlib.util.module_from_spec(_SPLIT)
_SPLIT.loader.exec_module(split_pieces)

SWITCHES = {"cell_fills": False, "reason_more": (), "line_spaces": False, "title_spaces": False, "screens": (), "screen_only": None,
            "cover_line": None, "lead_notes": False, "shared_note": None, "name_groups": False, "plain_words": None, "label_spans": False}
CUT = "(다만, “간편심사형”에 한하여 가나보다 먼저 다라한 경우 5%를 준다)"


def head(*lines, page=1):
    return [Text(page, line) for line in lines]


def table(page, *rows):
    return Table(page, rows, mode="급부")


def row(name, reason="가나한 때", amount="특약보험가입금액의 10%", page=1, only=""):
    return Row(page, name, reason, amount if isinstance(amount, tuple) else (("", amount),), only)


def sh(*items, layout=SHINHANLIFE):
    flat = []
    for item in [head(SHINHANLIFE.section_title), *items]:
        flat += item if isinstance(item, list) else [item]
    return B.pieces(flat, layout)


def views(result):
    return RR.load_pieces(T.riders_to_json(result.riders, {}, result.notes))


def test_new_switches_are_off_for_the_other_companies():
    for name, layout in B.LAYOUTS.items():
        values = {k: getattr(layout, k) for k in SWITCHES}
        if name == "shinhanlife":
            assert all(values[k] != off for k, off in SWITCHES.items())
        else:
            assert values == SWITCHES, name


def test_section_ends_before_the_service_riders():
    pages = {16: "가나", 17: "2. 보험금 지급내용", 18: "1. 주계약", 20: "3. 제도성 특약\n[1] 가나서비스특약", 21: "3. 보험금 지급제한 사유"}
    assert B.section_range(pages, SHINHANLIFE) == T.PageRange(17, 20)
    result = sh(head("1. 주계약"), table(1, row("사망\n보험금")), head("상품요약서 18", "2. 특약", "∘ 가나특약(무배당)"), table(2, row("가나급여금")),
                head("20 신한(간편가입)가나보험 원(ONE)(무배당)", "3. 제도성 특약"), table(3, row("다라보험금")))
    assert [(r.title, r.label, r.main) for r in result.riders] == [("주계약", "기본계약", True), ("가나특약(무배당)", "선택특약", False)]


# ---------------------------------------------------------------------------
# 제목 줄
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lines, wanted", [
    (["∘ (간편)가나특약D(마바별 한번)(무배당, 해약환급금 ", "미지급형)"], "(간편)가나특약D(마바별 한번)(무배당, 해약환급금 미지급형)"),
    (["∘ (간편)가나병원(다라센터 ", "포함)마바특약(무배당, 해약환급금 ", "미지급형)"], "(간편)가나병원(다라센터 포함)마바특약(무배당, 해약환급금 미지급형)"),
    (["∘ 가나특약2.0(7회한)(무배", "당, 갱신형)"], "가나특약2.0(7회한)(무배당, 갱신형)"),
])
def test_title_lines_are_joined_by_the_blank_at_the_line_end(lines, wanted):
    [r] = sh(head(*lines), table(1, row("가나급여금"))).riders
    assert r.title == wanted
    [off] = sh(head(*lines), table(1, row("가나급여금")), layout=replace(SHINHANLIFE, title_spaces=False)).riders
    assert off.title != wanted or lines[0].endswith("무배")


def test_rider_name_with_no_refund_type_is_not_a_broken_name():
    items = [head("∘ (간편)가나특약(무배당, 해약환급금 미지급형)"), table(1, row("가나급여금"))]
    assert sh(*items).issues == []
    assert sh(*items, layout=replace(SHINHANLIFE, plain_words=None)).issues != []


# ---------------------------------------------------------------------------
# 심사유형, 보장계약, 계약 단계
# ---------------------------------------------------------------------------

SCREENED = [
    head("∘ (간편)가나주요치료특약(무배당)", "[수술 보장계약]", "가. 간편심사형"),
    table(1, row("가나수술급여금", "간편 수술")), head("※ 1년 미만 : 가나", "나. 일반심사형"),
    table(1, row("가나수술급여금", "일반 수술")), head("주) 1. 수술은 가나를 말합니다."),
    head("[약물 보장계약]", "가. 간편심사형", page=2),
    table(2, row("가나약물급여금", "간편 약물", page=2)), head("나. 일반심사형", page=2),
    table(2, row("가나약물급여금", "일반 약물", page=2)), head("주) 1. 약물은 다라를 말합니다.", page=2),
    head("∘ 다라특약(무배당)", page=3), table(3, row("다라급여금", page=3)),
]


def test_screening_lines_make_one_piece_for_each_screening_type():
    result = sh(*SCREENED)
    title = "(간편)가나주요치료특약(무배당)"
    assert [(r.title, r.segment, [(c.name, c.reason) for c in r.covers], r.first_page, r.last_page) for r in result.riders] == [
        (title, "간편심사형", [("가나수술급여금", "간편 수술"), ("가나약물급여금", "간편 약물")], 1, 2),
        (title, "일반심사형", [("가나수술급여금", "일반 수술"), ("가나약물급여금", "일반 약물")], 1, 2),
        ("다라특약(무배당)", "", [("다라급여금", "가나한 때")], 3, 3)]
    off = sh(*SCREENED, layout=replace(SHINHANLIFE, screens=()))
    assert [len(r.covers) for r in off.riders] == [4, 1]


def test_note_under_the_second_type_is_shared_when_the_first_type_has_none():
    simple, plain, other = views(sh(*SCREENED))
    assert simple.notes == ("[수술 보장계약]", "※ 1년 미만 : 가나", "주) 1. 수술은 가나를 말합니다.",
                            "[약물 보장계약]", "주) 1. 약물은 다라를 말합니다.")
    assert plain.notes == ("[수술 보장계약]", "주) 1. 수술은 가나를 말합니다.", "[약물 보장계약]", "주) 1. 약물은 다라를 말합니다.")
    assert other.notes == ()
    alone = views(sh(*SCREENED, layout=replace(SHINHANLIFE, shared_note=None)))
    assert "주) 1. 수술은 가나를 말합니다." not in alone[0].notes
    # 앞 심사유형의 표에 풀이 문단이 있으면 뒤 심사유형의 문단은 그 심사유형에만 단다
    own = views(sh(head("∘ 가나특약(무배당)", "① 간편심사형"), table(1, row("가나급여금")), head("주) 1. 간편", "② 일반심사형"),
                   table(1, row("가나급여금")), head("주) 1. 일반")))
    assert [p.notes for p in own] == [("주) 1. 간편",), ("주) 1. 일반",)]


def test_screening_type_cell_left_of_the_reason_picks_the_piece():
    result = sh(head("∘ 가나특약(무배당)"),
                table(1, row("가나급여금", "간편한 때", only="간편심사형"), row(None, "일반한 때", only="일반심사형")), head("※ 1년 미만 : 가나"))
    assert [(r.segment, [(c.name, c.reason, c.only) for c in r.covers]) for r in result.riders] == [
        ("간편심사형", [("가나급여금", "간편한 때", "")]), ("일반심사형", [("가나급여금", "일반한 때", "")])]
    assert [p.notes for p in views(result)] == [("※ 1년 미만 : 가나",)] * 2


def test_condition_bound_to_one_screening_type_splits_the_piece():
    items = [head("1. 주계약"), table(1, row("사망보험금", amount=(("", "보험가입금액의 100% \n" + CUT),))), head("주) 1. 가나"),
             head("2. 특약", "∘ 다라특약(무배당)"),
             table(1, row("다라급여금", amount=(("가 이상", "10% \n" + CUT), ("가 미만", "5% \n" + CUT))), row("마바급여금"))]
    result = sh(*items)
    assert [(r.title, r.segment, r.main) for r in result.riders] == [
        ("주계약", "간편심사형", True), ("주계약", "일반심사형", True), ("다라특약(무배당)", "간편심사형", False), ("다라특약(무배당)", "일반심사형", False)]
    simple, plain = result.riders[2:]
    assert simple.covers[0].amount == f"가 이상: 10% {CUT}\n가 미만: 5% {CUT}"
    assert plain.covers[0].amount == "가 이상: 10%\n가 미만: 5%"
    assert simple.covers[1] == plain.covers[1]
    assert [p.notes for p in views(result)[:2]] == [("주) 1. 가나",)] * 2
    assert [r.segment for r in sh(*items, layout=replace(SHINHANLIFE, screen_only=None)).riders] == ["", ""]


def test_stage_lines_scope_the_covers_and_text_above_the_first_table_is_a_note():
    items = [head("∘ 가나특약80(무배당)", "□ 보장형 계약", "※ 가나 문단", "가. 가나진단 보장계약"), table(1, row("가나급여금")),
             head("[연장형 계약]", "※ 다라 문단", "가. 가나진단 보장계약"), table(1, row("가나급여금"))]
    [p] = views(sh(*items))
    assert [c.only for c in p.covers] == ["보장형 계약", "연장형 계약"]
    assert p.notes == ("□ 보장형 계약", "※ 가나 문단", "가. 가나진단 보장계약", "[연장형 계약]", "※ 다라 문단", "가. 가나진단 보장계약")
    kept, dropped, _ = RR.for_stages([p], ["보장형 계약"])
    assert [c.number for c in kept[0].covers] == ["R001-1"] and dropped == ["R001-2"]
    [off] = views(sh(*items, layout=replace(SHINHANLIFE, lead_notes=False)))
    assert "※ 가나 문단" not in off.notes
    # 풀이 문단 안의 "가. …" 항목은 보장계약 줄이 아니다
    [q] = views(sh(head("∘ 가나특약(무배당)"), table(1, row("가나급여금")), head("주) 1. 다음을 말합니다. ", "가. 수술 : 1회당")))
    assert q.notes == ("주) 1. 다음을 말합니다. 가. 수술 : 1회당",)


def test_row_cut_at_the_page_end_keeps_the_divided_label():
    items = [head("∘ 가나특약(무배당)", "나. 일반심사형"),
             table(1, row("가나급여금", "가나를 ", (("치료행위 가 수술, 나복합", "10%"),))), head("상품요약서 1"),
             table(2, row("", "받았을 때", (("치료행위 치료", ""),), page=2)), head("주) 1. 가나", page=2)]
    [r] = sh(*items).riders
    assert [(c.reason, c.amount) for c in r.covers] == [("가나를 받았을 때", "치료행위 가 수술, 나복합치료: 10%")]
    assert (r.first_page, r.last_page) == (1, 2)


# ---------------------------------------------------------------------------
# 칸마다 바탕색을 칠한 표
# ---------------------------------------------------------------------------

BLUE, CYAN, GRAY, BLACK = (0.29, 0.53, 0.8), (0.73, 0.93, 1.0), 0.949, 0.0


class Page:
    """사각형과 글자만 있는 쪽. 표 찾기는 pdfplumber의 것을 그대로 쓴다."""
    width, height, bbox = 600, 800, (0, 0, 600, 800)
    lines, edges = [], []

    def __init__(self, cells, texts=()):
        self.rects, self.chars = [], []
        for x0, top, x1, bottom, color, *lines in cells:
            self.rects.append({"x0": x0, "top": top, "x1": x1, "bottom": bottom, "fill": True, "stroke": False, "non_stroking_color": color})
            for k, line in enumerate(lines):
                self.write(line, x0 + 3, top + 3 + 12 * k)
        for x, y, line in texts:
            self.write(line, x, y)

    def write(self, line, x, y, size=8):
        self.chars += [{"text": ch, "x0": x + 6 * i, "x1": x + 6 * i + 6, "top": y, "bottom": y + size} for i, ch in enumerate(line)]

    def find_tables(self, settings):
        # Actions 테스트 환경에는 pdfplumber 가 없다. 그때는 이 쪽을 쓰는 테스트만 건너뛴다
        return pytest.importorskip("pdfplumber.table").TableFinder(self, settings).tables


def read(page, layout=SHINHANLIFE):
    misses = []
    return B.page_items(page, 1, layout, {}, misses), misses


HEAD = [(0, 0, 100, 20, BLUE, "구분"), (100, 0, 300, 20, BLUE, "지급사유"), (300, 0, 500, 20, BLUE, "지급금액")]


def test_filled_cells_are_the_table_and_the_full_width_cell_is_a_note():
    page = Page([*HEAD, (0, 20, 100, 60, CYAN, "가나 ", "급여금"), (100, 20, 297, 60, GRAY, "가나한 ", "때"), (297, 20, 500, 60, GRAY, "10%"),
                 (2, 60, 500, 80, GRAY, "※ 1년 미만 : 가나"), (0, 780, 30, 795, BLACK, "1")], [(40, 783, "신한(간편가입)가나보험 원")])
    items, misses = read(page)
    [t] = [x for x in items if isinstance(x, Table)]
    assert t.rows == (Row(1, "가나 \n급여금", "가나한 \n때", (("", "10%"),)),)
    assert [x.text for x in items if isinstance(x, Text)][0] == "※ 1년 미만 : 가나"
    assert misses == []
    assert not [x for x in read(page, replace(SHINHANLIFE, cell_fills=False))[0] if isinstance(x, Table)]


def test_cells_without_a_head_row_are_reported():
    items, misses = read(Page([(0, 20, 100, 60, CYAN, "가나"), (100, 20, 300, 60, GRAY, "다라")]))
    assert not [x for x in items if isinstance(x, Table)]
    assert [m["이유"] for m in misses] == ["머리행이 없는 칸 2개(위쪽 20pt)"]


def test_label_column_is_paired_with_the_amount_cell_beside_it():
    # 치료행위 칸 셋 가운데 앞 둘은 금액 칸 하나를 함께 쓴다
    page = Page([(0, 0, 100, 20, BLUE, "구분"), (100, 0, 300, 20, BLUE, "지급사유"), (300, 0, 400, 20, BLUE, "치료행위"), (400, 0, 500, 20, BLUE, "지급금액"),
                 (0, 20, 100, 140, CYAN, "가나급여금"), (100, 20, 300, 140, GRAY, "가나한 때"),
                 (300, 20, 400, 60, GRAY, "가 수술"), (300, 60, 400, 100, GRAY, "나복합", "치료"), (300, 100, 400, 140, GRAY, "다 치료"),
                 (400, 20, 500, 100, GRAY, "10%"), (400, 100, 500, 140, GRAY, "5%")])
    [t] = [x for x in read(page)[0] if isinstance(x, Table)]
    assert [(r.reason, r.amounts) for r in t.rows] == [
        ("가나한 때", (("치료행위 가 수술, 나복합치료", "10%"), ("치료행위 다 치료", "5%")))]
    [off] = [x for x in read(page, replace(SHINHANLIFE, label_spans=False))[0] if isinstance(x, Table)]
    assert off.rows[0].amounts != t.rows[0].amounts


def test_condition_cells_inside_the_amount_column_follow_each_reason():
    # 금액 칸이 "지급단위(가로로 걸친 칸)", "구분 | 금액"으로 갈리고, 아래 금액 칸은 지급사유 두 행에 걸친다
    page = Page([*HEAD, (0, 20, 100, 140, CYAN, "가나급여금"), (100, 20, 300, 80, GRAY, "가나한 때"), (100, 80, 300, 140, GRAY, "다라한 때"),
                 (300, 20, 500, 40, GRAY, "【입원 1일당】"), (300, 40, 400, 60, GRAY, "가암"), (400, 40, 500, 60, GRAY, "1%"),
                 (300, 60, 400, 80, GRAY, "나암"), (300, 80, 400, 140, GRAY, "다암"), (400, 60, 500, 140, GRAY, "0.6%")])
    [t] = [x for x in read(page)[0] if isinstance(x, Table)]
    assert [(r.name, r.reason, r.amounts) for r in t.rows] == [
        ("가나급여금", "가나한 때", (("", "【입원 1일당】"), ("가암", "1%"), ("나암", "0.6%"))),
        (None, "다라한 때", (("", "【입원 1일당】"), ("다암", "0.6%")))]


def test_divided_name_cell_reads_the_group_name_and_the_lower_name():
    page = Page([*HEAD, (0, 20, 50, 100, CYAN, "가나 ", "급여금"), (50, 20, 100, 60, CYAN, "가"), (50, 60, 100, 100, CYAN, "나"),
                 (100, 20, 300, 60, GRAY, "가한 때"), (300, 20, 500, 60, GRAY, "3%"), (100, 60, 300, 100, GRAY, "나한 때"), (300, 60, 500, 100, GRAY, "2%"),
                 (0, 100, 100, 140, CYAN, "다라급여금"), (100, 100, 300, 140, GRAY, "다라한 때"), (300, 100, 500, 140, GRAY, "1%")])
    [t] = [x for x in read(page)[0] if isinstance(x, Table)]
    assert [(r.name, r.reason) for r in t.rows] == [("가나 급여금 가", "가한 때"), ("가나 급여금 나", "나한 때"), ("다라급여금", "다라한 때")]
    [off] = [x for x in read(page, replace(SHINHANLIFE, name_groups=False))[0] if isinstance(x, Table)]
    assert off.rows[0].name != "가나 급여금 가"


def test_one_reason_beside_two_screening_cells_goes_to_both_types():
    page = Page([*HEAD, (0, 20, 100, 100, CYAN, "가나급여금"), (100, 20, 150, 60, GRAY, "간편", "심사형"), (100, 60, 150, 100, GRAY, "일반", "심사형"),
                 (150, 20, 300, 100, GRAY, "가나한 때"), (300, 20, 500, 100, GRAY, "10%")], [])
    items = read(page)[0]
    result = sh(head("∘ 가나특약(무배당)"), [x for x in items if isinstance(x, Table)])
    assert [(r.segment, [(c.name, c.reason, c.amount) for c in r.covers]) for r in result.riders] == [
        ("간편심사형", [("가나급여금", "가나한 때", "10%")]), ("일반심사형", [("가나급여금", "가나한 때", "10%")])]


def test_spread_letters_are_not_blanks_and_small_marks_stay_in_the_line():
    page = Page([*HEAD, (0, 20, 100, 60, CYAN, "가나급여금"), (100, 20, 300, 60, GRAY), (300, 20, 500, 60, GRAY, "10%")])
    for i, ch in enumerate("가나한"):
        page.write(ch, 103 + 12 * i, 23)        # 양쪽 맞춤으로 벌어진 글자
    page.write("때", 140, 23)
    page.write("주", 147, 22, size=4)
    page.write("1", 151, 22, size=4)
    page.write(")", 155, 22, size=4)
    [t] = [x for x in read(page)[0] if isinstance(x, Table)]
    assert t.rows[0].reason == "가나한때주1)"
    [off] = [x for x in read(page, replace(SHINHANLIFE, line_spaces=False))[0] if isinstance(x, Table)]
    assert off.rows[0].reason.startswith("가 나 한")


def test_amount_lines_ending_with_a_percent_join_the_particle_only_as_written():
    assert B.join_amount("가나가입금액의 5%\n를 지급함)", True, True) == "가나가입금액의 5%를 지급함)"
    assert B.join_amount("가나가입금액의 100%\n(다만, 가나)", True, True) == "가나가입금액의 100% (다만, 가나)"
    assert B.join_amount("가나가입금액의 5%\n를 지급함)", True) == "가나가입금액의 5% 를 지급함)"


def test_premium_waiver_table_is_read_with_its_own_head_words():
    page = Page([(0, 0, 100, 20, BLUE, "보험종목"), (100, 0, 300, 20, BLUE, "보험료 납입면제사유"), (300, 0, 500, 20, BLUE, "보험료 납입면제금액"),
                 (0, 20, 100, 60, CYAN, "가나형"), (100, 20, 300, 60, GRAY, "가나한 때"), (300, 20, 500, 60, GRAY, "다음 회 보험료")])
    [t] = [x for x in read(page)[0] if isinstance(x, Table)]
    assert (t.mode, t.head, t.rows) == ("급부", "", (Row(1, "가나형", "가나한 때", (("", "다음 회 보험료"),)),))
    assert not [x for x in read(page, replace(SHINHANLIFE, reason_more=()))[0] if isinstance(x, Table)]


# ---------------------------------------------------------------------------
# 뒤 도구
# ---------------------------------------------------------------------------

def test_split_pieces_picks_one_screening_type_and_the_common_pieces():
    result = sh(*SCREENED)
    data = T.riders_to_json(result.riders, {"문서": "가나_상품요약서", "꼴": "shinhanlife"}, result.notes)
    [bundle] = split_pieces.split(data, "7000000", segments=["간편심사형", ""])
    assert [(p["조각번호"], p.get("형")) for p in bundle["조각"]] == [("R001", "간편심사형"), ("R003", None)]
    names = ["간편심사형(3.5.5)", "일반심사형"]
    assert [RR.variants_for(p.segment, names) for p in RR.load_pieces(data)] == [names[:1], names[1:], names]
