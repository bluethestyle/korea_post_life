"""동양생명 요약서의 특약별 작은 표(blocks.DONGYANG).

테스트 자료는 동양생명 요약서의 구조("■ 특약(L1)" 제목 줄, 번호가 붙은 형 줄, 표 너비 전체가 칸 하나인 행, 지급금액 칸 안의 작은 표,
치료항목 표, 쪽 경계에서 잘린 칸)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구는 지어낸 것이다. 급부 절의 시작과 끝 제목 줄과 표
머리의 말만 설정이 찾는 글자 그대로다.
"""
import importlib.util
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from postlife.extract import blocks as B
from postlife.extract import reader_rows as RR
from postlife.extract import tables as T
from postlife.extract.blocks import DONGYANG, Row, Table, Text

_SPLIT = importlib.util.spec_from_file_location(
    "split_pieces_dongyang", Path(__file__).resolve().parents[1] / "scripts" / "split_pieces.py")
split_pieces = importlib.util.module_from_spec(_SPLIT)
_SPLIT.loader.exec_module(split_pieces)

SWITCHES = {"wide_rows": False, "free_labels": False, "nested_head": ("", ""), "reason_head": ("", ""), "item_heads": (), "note_box": None,
            "inner_heads": False, "side_col": False, "sub_heads": True, "edge_slack": 0.0, "spaced_ends": False,
            "lead_text": False, "bare_heads": False, "lowest_base": False, "one_scope": None, "simple_only": None, "note_waits": False}


def head(*lines, page=1):
    return [Text(page, line) for line in lines]


def dy(*items, layout=DONGYANG):
    flat = []
    for item in [head(DONGYANG.section_title), *items]:
        flat += item if isinstance(item, list) else [item]
    return B.pieces(flat, layout)


def table(page, *rows, **kw):
    return Table(page, rows, mode="급부", **kw)


def row(page, name, reason, *amounts, **kw):
    return Row(page, name, reason, tuple(a if isinstance(a, tuple) else ("", a) for a in amounts), **kw)


def chars(text, x, y, start=0):
    return [{"text": ch, "x0": x + 6 * i, "x1": x + 6 * i + 6, "top": y, "bottom": y + 8, "n": start + i,
             "at": (x + 6 * i + 3, y + 4)} for i, ch in enumerate(text)]


def hline(y, x0, x1):
    return {"x0": x0, "x1": x1, "top": y, "bottom": y, "orientation": "h"}


def vline(x, y0, y1):
    return {"x0": x, "x1": x, "top": y0, "bottom": y1, "orientation": "v"}


def grid(box, rows):
    """find_tables가 돌려주는 표 흉내. rows는 행마다 (칸들, 행 상자)."""
    return SimpleNamespace(bbox=box, cells=[c for cells, _ in rows for c in cells],
                           rows=[SimpleNamespace(cells=cells, bbox=b) for cells, b in rows])


# ---------------------------------------------------------------------------
# 형식의 스위치와 절
# ---------------------------------------------------------------------------

def test_new_switches_are_off_for_the_other_companies():
    for name, layout in B.LAYOUTS.items():
        values = {k: getattr(layout, k) for k in SWITCHES}
        if name == "dongyang":
            assert all(values[k] != SWITCHES[k] for k in SWITCHES)
        elif name == "heungkuklife":        # 흥국생명은 이 가운데 둘만 함께 쓴다
            assert values == {**SWITCHES, "wide_rows": True, "free_labels": True}
        else:
            assert values == SWITCHES, name


@pytest.mark.parametrize("title", ["나. 보험금 지급사유", "나. 보험금 지급사유 및 보험급부별 보험금 지급제한 사유"])
def test_section_is_found_by_either_title(title):
    pages = {5: "가. 상품의 구성", 6: f"가나특약\n{title}\n■ 무배당가나보험", 7: "주) 가나", 8: "다. 보험금 지급제한 사유\n가나"}
    assert B.section_range(pages, DONGYANG) == T.PageRange(6, 8)


def test_product_heading_is_the_main_piece_and_rider_names_keep_the_death_reserve_mark():
    result = dy(head("■ 무배당가나하는보장보험", "[기준: 보험가입금액 100만원]"), table(1, row(1, "가나보험금", "가나한 경우", "100만원")),
                head("■ 무배당다라특약A(L1)(최초1회한)"), table(1, row(1, "다라비", "다라한 때", "1만원")),
                head("■ 무배당다라특약A(L2)(최초1회한)"), table(1, row(1, "다라비", "다라한 때", "1만원")))
    assert [(r.title, r.label, r.main) for r in result.riders] == [
        ("주계약", "기본계약", True), ("무배당다라특약A(L1)(최초1회한)", "선택특약", False),
        ("무배당다라특약A(L2)(최초1회한)", "선택특약", False)]


# ---------------------------------------------------------------------------
# 표 밖의 줄
# ---------------------------------------------------------------------------

def test_numbered_form_lines_scope_the_covers_and_note_numbers_do_not():
    result = dy(
        head("■ 무배당가나간병특약A(L1)", "1. 1형(가나사용(다라제외))", "[기준: 세부보장 보험가입금액]"),
        table(1, row(1, "가나비", "가나한 때", "1만원")),
        head("2. 2형(가나통합서비스)", "[기준: 세부보장 보험가입금액]"), table(1, row(1, "다라비", "다라한 때", "2만원")),
        head("주)", "1. 피보험자가 가나한 경우입니다.", "2. 가나합니다."),
        head("■ 무배당통합가나특약A(L1)", "가. 남성형"), table(2, row(2, "마바비", "마바한 때", "3만원")),
        head("주)", "1. 가나합니다."), head("나. 여성형"), table(2, row(2, "마바비", "마바한 때", "4만원")),
        head("■ 무배당가나환급특약", "1. 기납입보험료형(가)"), table(3, row(3, "사아금", "사아한 때", "가입금액")))
    assert [[c.only for c in r.covers] for r in result.riders] == [
        ["가나사용(다라제외)", "가나통합서비스"], ["남성형", "여성형"], ["기납입보험료형(가)"]]
    # 번호를 뗐으므로 뒤 단계가 종 번호로 읽지 않는다
    pieces = RR.load_pieces(T.riders_to_json(result.riders, {}, result.notes))
    assert [RR.stage_of(c) for c in pieces[0].covers] == ["가나사용(다라제외)", "가나통합서비스"]
    assert [n["글"] for n in result.notes if n["특약머리"].startswith("무배당가나간병")][-1] == "주)\n1. 피보험자가 가나한 경우입니다.\n2. 가나합니다."


def test_lead_text_becomes_a_note_and_not_a_scope():
    items = [head("■ 무배당가나계좌특약A(L1)", "가입한 형태에 따라 다음 보험금을 ", "지급합니다.", "1. 가수술비", "[기준: 세부보장 보험가입금액]"),
             table(1, row(1, "가수술비", "가나한 때", "1만원")),
             head("2. 나수술비", "[기준: 세부보장 보험가입금액]"), table(1, row(1, "나수술비", "가나한 때", "1만원"))]
    result = dy(*items)
    assert [n["글"] for n in result.notes] == ["가입한 형태에 따라 다음 보험금을 지급합니다.\n1. 가수술비", "[기준: 세부보장 보험가입금액]",
                                            "2. 나수술비", "[기준: 세부보장 보험가입금액]"]
    assert [c.only for r in result.riders for c in r.covers] == ["", ""]
    assert len(dy(*items, layout=replace(DONGYANG, lead_text=False)).notes) == 2


def test_heading_without_a_table_is_reported_and_makes_no_piece():
    items = [head("■ 무배당가나면제특약A", "회사는 다음 사유가 있으면 납입을 면제합니다.", "1. 가나한 때"),
             head("■ 무배당다라특약A(L1)"), table(1, row(1, "다라비", "다라한 때", "1만원")), head("■ 무배당마바면제특약")]
    result = dy(*items)
    assert [r.title for r in result.riders] == ["무배당다라특약A(L1)"] and result.notes == []
    assert [e["이유"].split(": ")[-1] for e in result.events] == ["무배당가나면제특약A", "무배당마바면제특약"]
    assert dy(*items, layout=replace(DONGYANG, bare_heads=False)).events == []


# ---------------------------------------------------------------------------
# 표 너비 전체인 행, 이름 칸 옆 칸, 가운데 머리행
# ---------------------------------------------------------------------------

def test_wide_row_is_a_note_of_the_rider():
    # 0~100 이름 | 100~400 지급사유 | 400~500 지급금액. 20~40은 표 너비 전체가 칸 하나
    h = [hline(y, 0, 500) for y in (0, 20, 40, 80)]
    v = [vline(0, 0, 80), vline(500, 0, 80)] + [vline(x, a, b) for x in (100, 400) for a, b in ((0, 20), (40, 80))]
    cs = (chars("※ 가나병: 다라 등", 10, 26, 0) + chars("가나비", 10, 56, 20) + chars("가나한 때", 110, 56, 30) + chars("1만원", 410, 56, 40))
    t = SimpleNamespace(bbox=(0, 0, 500, 80))
    cols = B._Columns(0, 100, (400, 500), ("",), "급부")
    rows = B._rows(t, cs, h, v, cols, 20, 20, 1, layout=DONGYANG)
    assert [(r.wide, r.name, r.reason) for r in rows] == [("※ 가나병: 다라 등", None, ""), ("", "가나비", "가나한 때")]
    off = B._rows(t, cs, h, v, cols, 20, 20, 1, layout=replace(DONGYANG, wide_rows=False))
    assert [r.wide for r in off] == ["", ""] and off[0].name == "※ 가나병: 다라 등"
    result = dy(head("■ 무배당가나특약A(L1)", "[기준: 특약 보험가입금액]"), Table(1, tuple(rows), "급부"))
    assert [n["글"] for n in result.notes] == ["[기준: 특약 보험가입금액]", "※ 가나병: 다라 등"]
    assert [c.name for c in result.riders[0].covers] == ["가나비"]


def test_side_column_is_written_before_the_reason_and_kept_out_of_the_name():
    h = [hline(y, 0, 500) for y in (0, 20, 80)] + [hline(50, 80, 160)]
    v = [vline(x, 0, 80) for x in (0, 80, 160, 400, 500)]
    cs = (chars("급부명", 10, 6, 0) + chars("신체부위", 90, 6, 5) + chars("지급사유", 200, 6, 10) + chars("지급금액", 410, 6, 15)
          + chars("가나비", 10, 46, 20) + chars("머리", 90, 31, 25) + chars("팔, 손", 90, 61, 30) + chars("가나한 때", 170, 46, 40)
          + chars("1만원", 410, 46, 50))
    cells = [(0, 0, 80, 20), (80, 0, 160, 20), (160, 0, 400, 20), (400, 0, 500, 20)]
    t = grid((0, 0, 500, 80), [(cells, (0, 0, 500, 20))])
    cols, body, amount = B._header(t, cs, v, DONGYANG, None, h)
    assert cols.side == (80, "신체부위")
    [r] = B._rows(t, cs, h, v, cols, body, amount, 1, layout=DONGYANG)
    assert (r.name, r.reason) == ("가나비", "신체부위: 머리 / 팔, 손\n\n가나한 때")
    off, _, _ = B._header(t, cs, v, replace(DONGYANG, side_col=False), None, h)
    assert off.side is None and "머리" in B._rows(t, cs, h, v, off, body, amount, 1, layout=DONGYANG)[0].name
    # 쪽을 넘긴 신체부위 목록은 같은 목록에 이어진다
    items = [head("■ 무배당가나재해특약A(L1)"), table(1, r), table(2, row(2, "", "신체부위: 기타\n\n", ""))]
    [c] = dy(*items).riders[0].covers
    assert c.reason == "신체부위: 머리 / 팔, 손 / 기타\n가나한 때"


def test_header_repeated_inside_a_table_is_skipped():
    h = [hline(y, 0, 500) for y in (0, 40, 60, 100)]
    v = [vline(x, 0, 100) for x in (0, 100, 400, 500)]
    cs = (chars("가나비", 10, 16, 0) + chars("가나한 때", 110, 16, 5) + chars("1만원", 410, 16, 15)
          + chars("급 부 명", 10, 46, 20) + chars("지 급 사 유", 110, 46, 30) + chars("지 급 금 액", 410, 46, 40)
          + chars("다라비", 10, 76, 50) + chars("다라한 때", 110, 76, 55) + chars("2만원", 410, 76, 65))
    t, cols = SimpleNamespace(bbox=(0, 0, 500, 100)), B._Columns(0, 100, (400, 500), ("",), "급부")
    assert [r.name for r in B._rows(t, cs, h, v, cols, 0, 0, 1, layout=DONGYANG)] == ["가나비", "다라비"]
    assert len(B._rows(t, cs, h, v, cols, 0, 0, 1, layout=replace(DONGYANG, inner_heads=False))) == 3


def test_table_inside_the_reason_cell_is_written_as_numbered_paragraphs():
    # 지급사유 칸(100~400) 20~120 안의 작은 표(110~390, 세로선 150, 40~120). 마지막 행은 칸 아래 끝에서 닫힌다
    h = [hline(20, 0, 500), hline(120, 0, 500)] + [hline(y, 110, 390) for y in (40, 60, 90)]
    v = [vline(x, 20, 120) for x in (0, 100, 400, 500)] + [vline(150, 40, 120)]
    cs = (chars("가나비", 10, 66, 0) + chars("아래에 해당하는 경우 ", 110, 26, 10) + chars("구분", 115, 46, 30) + chars("세부 사항", 200, 46, 35)
          + chars("1", 120, 71, 45) + chars("가나한 ", 160, 64, 50) + chars("때", 160, 77, 60) + chars("2", 120, 101, 65)
          + chars("다라한 때", 160, 101, 70) + chars("1만원", 410, 66, 80))
    t, cols = SimpleNamespace(bbox=(0, 20, 500, 120)), B._Columns(0, 100, (400, 500), ("",), "급부")
    [r] = B._rows(t, cs, h, v, cols, 20, 20, 1, layout=DONGYANG)
    [c] = dy(head("■ 무배당가나특약A(L1)"), table(1, r)).riders[0].covers
    assert c.reason == "아래에 해당하는 경우\n1: 가나한 때\n2: 다라한 때"
    [off] = B._rows(t, cs, h, v, cols, 20, 20, 1, layout=replace(DONGYANG, reason_head=("", "")))
    assert "구분" in off.reason


# ---------------------------------------------------------------------------
# 지급금액 칸
# ---------------------------------------------------------------------------

def nested(top=30, bottom=90, headed=True, y1=110):
    """지급금액 칸(400~600) 안의 작은 표(410~590, 가운데 세로선 500). 바깥 세로선은 없다."""
    ys = list(range(top, bottom + 1, 20))
    h = [hline(0, 0, 600), hline(y1, 0, 600)] + [hline(y, 410, 590) for y in ys]
    v = [vline(x, 0, y1) for x in (0, 100, 400, 600)] + [vline(500, top, bottom)]
    names = ([("세부보장 급부명", "해당 지급금액")] if headed else []) + [("1종 가나비", "해당 가입금액"), ("2종 가나비", "해당 가입금액")]
    cs, n = [], 0
    for y, (a, b) in zip(ys, names):
        cs += chars(a, 412, y + 5, n) + chars(b, 505, y + 5, n + 20)
        n += 40
    return h, v, cs + chars("(다만, 50% 지급)", 420, bottom + 6, n)


def test_table_inside_the_amount_cell_is_read_as_name_and_amount_pairs():
    h, v, cs = nested()
    want = [("1종 가나비", "해당 가입금액"), ("2종 가나비", "해당 가입금액"), ("", "(다만, 50% 지급)")]
    assert B._nested_amounts(cs, h, v, (400, 600, 0, 110), DONGYANG) == want
    assert B._nested_amounts(cs, h, v, (400, 600, 0, 110), replace(DONGYANG, nested_head=("", ""))) is None
    # 다음 쪽 토막에는 머리행이 없고 세로선이 칸 위 끝에서 시작한다
    h, v, cs = nested(top=0, bottom=40, headed=False)
    assert B._nested_amounts(cs, h, v, (400, 600, 0, 110), DONGYANG) == want
    body = SimpleNamespace(bbox=(0, 0, 600, 110))
    [r] = B._rows(body, cs, h, v, B._Columns(0, 100, (400, 600), ("",), "급부"), 0, 0, 1, layout=DONGYANG)
    assert r.pairs and B.amount_text(r.amounts).split("\n") == ["1종 가나비: 해당 가입금액", "2종 가나비: 해당 가입금액", "(다만, 50% 지급)"]


def test_nested_pairs_cut_at_the_page_end_are_not_glued():
    a = row(1, "가나비", "가나한 때를 말하", ("1종 가나비", "해당 가입금액"), pairs=True)
    b = row(2, "", "는 경우", ("2종 가나비", "해당 가입금액"), pairs=True)
    [c] = dy(head("■ 무배당가나특약A(L1)"), table(1, a), table(2, b, headless=True)).riders[0].covers
    assert (c.reason, c.amount) == ("가나한 때를 말하는 경우", "1종 가나비: 해당 가입금액\n2종 가나비: 해당 가입금액")


def label_table(labels, headless=False):
    """지급금액 칸이 구분 칸(400~470)과 금액 칸(470~600)으로 갈린 표. 머리행 0~20, 본문 20~100(60에서 갈림)."""
    h = [hline(0, 0, 600), hline(20, 0, 600), hline(100, 0, 600), hline(60, 400, 600)]
    v = [vline(x, 0, 100) for x in (0, 100, 400, 600)] + [vline(470, 20, 100)]
    cs = chars("가나비", 10, 56, 0) + chars("가나한 때", 110, 56, 10)
    for k, label in enumerate(labels):
        cs += chars(label, 405, 36 + 40 * k, 30 + 40 * k) + chars(f"{k + 1}만원", 480, 36 + 40 * k, 50 + 40 * k)
    if not headless:
        cs += chars("급부명", 10, 6, 200) + chars("지급사유", 110, 6, 210) + chars("지급금액", 450, 6, 220)
    return h, v, cs


def test_label_cells_without_a_period_word_are_paired_with_their_amounts():
    h, v, cs = label_table(["가나암", "다라암"])
    heads = [(0, 0, 100, 20), (100, 0, 400, 20), (400, 0, 600, 20)]
    t = grid((0, 0, 600, 100), [(heads, (0, 0, 600, 20)), ([(0, 20, 100, 100)], (0, 20, 600, 60))])
    cols, body, amount = B._header(t, cs, v, DONGYANG, None, h)
    [r] = B._rows(t, cs, h, v, cols, body, amount, 1, DONGYANG.row_labels, layout=DONGYANG)
    assert r.amounts == (("가나암", "1만원"), ("다라암", "2만원"))
    [off] = B._rows(t, cs, h, v, cols, body, amount, 1, DONGYANG.row_labels, layout=replace(DONGYANG, free_labels=False))
    assert off.amounts[0][0] == "하위 칸 1"


def test_amount_split_is_seen_again_when_only_the_header_was_on_the_page_before():
    h, v, cs = label_table(["1년 이상", "1년 미만"], headless=True)
    h, v = [e for e in h if e["top"] != 0], [vline(e["x0"], 20, 100) for e in v]
    t = grid((0, 20, 600, 100), [([(0, 20, 100, 100)], (0, 20, 600, 60))])
    plain = B._Columns(0, 100, (400, 600), ("",), "급부")
    cols = B._split_amount(t, cs, h, v, plain, DONGYANG)
    assert cols.subs == (400, 470, 600)
    [r] = B._rows(t, cs, h, v, cols, 20, 20, 2, True, layout=DONGYANG)
    assert r.amounts == (("1년 이상", "1만원"), ("1년 미만", "2만원"))


def test_first_row_with_a_period_word_is_not_taken_as_a_sub_header():
    heads = [(0, 0, 100, 20), (100, 0, 400, 20), (400, 0, 600, 20)]
    body = [(0, 20, 100, 60), (100, 20, 400, 60), (400, 20, 600, 60)]
    t = grid((0, 0, 600, 60), [(heads, (0, 0, 600, 20)), (body, (0, 20, 600, 60))])
    v = [vline(x, 0, 60) for x in (0, 100, 400, 600)]
    cs = (chars("급부명", 10, 6, 0) + chars("지급사유", 110, 6, 10) + chars("지급금액", 410, 6, 20) + chars("가나비", 10, 36, 30)
          + chars("가나한 때", 110, 36, 40) + chars("보험료 X 납입경과월수", 410, 36, 50))
    assert B._header(t, cs, v, DONGYANG, None)[2] == 20
    assert B._header(t, cs, v, replace(DONGYANG, sub_heads=True), None)[2] == 60      # 첫 행이 하위 칸 머리로 읽혀 금액이 빈다


def test_row_lines_ending_short_of_the_cell_still_split_rows():
    h = [hline(0, 0, 500), hline(40, 2.5, 500), hline(80, 0, 500)]
    assert B._spans(h, 0, 100, 0, 80, DONGYANG.edge_slack) == [(0, 40), (40, 80)]
    assert B._spans(h, 0, 100, 0, 80) == [(0, 80)]


def test_only_the_blanks_written_in_the_pdf_split_words():
    # 가운데 맞춤 줄이 자리를 남기고 낱말 가운데서 바뀌었다. PDF의 줄 끝에는 빈칸이 없다
    cs = chars("가나 보험가입", 20, 10, 0) + chars("금액", 40, 22, 10)
    on, off = B._spaced_lines(DONGYANG), B._spaced_lines(replace(DONGYANG, spaced_ends=False))
    assert B.join_amount("\n".join(on(cs, 0, 100, 0, 40)), True) == "가나 보험가입금액"
    assert B.join_amount("\n".join(off(cs, 0, 100, 0, 40)), True) == "가나 보험가입 금액"


# ---------------------------------------------------------------------------
# 쪽 경계에서 잘린 행
# ---------------------------------------------------------------------------

def test_sentence_cut_at_the_page_end_is_one_paragraph():
    items = [head("■ 무배당가나특약A(L1)"), table(1, row(1, "가나비", "가나를 받은 경우 (최대", "1만원")),
             table(2, row(2, "", "10회 지급)", ""), headless=True)]
    assert dy(*items).riders[0].covers[0].reason == "가나를 받은 경우 (최대10회 지급)"
    assert "\n" in dy(*items, layout=replace(DONGYANG, spaced_ends=False)).riders[0].covers[0].reason


@pytest.mark.parametrize("first, second, wanted", [
    # 끝난 구분("… 확정 시") 다음은 새 칸, 끝나지 않은 구분은 이어 붙인다
    (("계약일부터 1년미만 확정 시", "50%"), ("계약일부터 1년이후 확정 시", "100%"),
     "계약일부터 1년미만 확정 시: 50%\n계약일부터 1년이후 확정 시: 100%"),
    (("최초계약의 계약일로부터 ", "50%"), ("180일 이내", ""), "최초계약의 계약일로부터 180일 이내: 50%"),
    (("가나암 또는 다라암", "가입금액"), ("", "의 10%"), "가나암 또는 다라암: 가입금액의 10%"),
    (("", "계약일로부터 180일 미만 : 10%"), ("", "계약일로부터 180일 이상 : 50%"), "계약일로부터 180일 미만 : 10%\n계약일로부터 180일 이상 : 50%"),
    (("", "가입금액 (다만, 최초"), ("", "계약일부터 1년 미만 50%)"), "가입금액 (다만, 최초계약일부터 1년 미만 50%)"),
])
def test_amount_cells_cut_at_the_page_end(first, second, wanted):
    merged = B._merge_rows(row(1, "가나비", "가나하", first), row(2, "", "는 때", second), free=True)
    assert B.amount_text(merged.amounts, True) == wanted


# ---------------------------------------------------------------------------
# 치료항목 표
# ---------------------------------------------------------------------------

HEADS = ("구분", "치료항목", "치료항목별 지급방식", "치료항목별 지급금액", "치료항목별 대상질병")
XS = (0, 100, 300, 420, 540, 640)


def item_page(top, groups, page_text=()):
    """치료항목 표 한 쪽. groups는 열마다 [(행 수, 글)]이다. 행 높이는 20."""
    n = sum(k for k, _ in groups[1])
    bottom = top + 20 + 20 * n
    h = [hline(top, 0, 640), hline(top + 20, 0, 640), hline(bottom, 0, 640)]
    v = [vline(x, top, bottom) for x in XS]
    cs, start = [], 0
    for k, name in enumerate(HEADS):
        cs += chars(name, XS[k] + 3, top + 6, start)
        start += 30
    for k, cells in enumerate(groups):
        y = top + 20
        for size, text in cells:
            cs += chars(text, XS[k] + 3, y + 10 * size - 4, start)
            start += 60
            y += 20 * size
            h.append(hline(y, XS[k], XS[k + 1]))
    for y, text in page_text:
        cs += chars(text, 0, y, start)
        start += 60
    cells = [(a, top, b, top + 20) for a, b in zip(XS, XS[1:])]
    return grid((0, top, 640, bottom), [(cells, (0, top, 640, top + 20))]), cs, h, v


FIRST = [[(1, "가나 치료(검사)"), (1, "가나 치료")], [(1, "가 검사"), (1, "나 수술")], [(1, "연간1회한"), (1, "수술1회당")],
         [(1, "5만원"), (1, "100만원")], [(1, "가암,나암"), (1, "가암,")]]
SECOND = [[(1, "(주요치료)")], [(1, "다 수술")], [(1, "수술1회당")], [(1, "50만원")], [(1, "나암")]]


def read_items(*pages, layout=DONGYANG):
    state, out = {}, []
    for number, (t, cs, h, v) in enumerate(pages, 1):
        got = B._item_table(t, cs, h, v, layout, number, state)
        swap = state.get("items", {}).pop("swap", None)
        if swap:
            out = [swap[1] if x is swap[0] else x for x in out]
        out.append(got)
    return out


def test_item_table_makes_one_cover_per_item_and_mends_cells_cut_at_the_page_end():
    first, second = read_items(item_page(600, FIRST), item_page(60, SECOND))
    assert [(r.name, r.amounts[0][1]) for r in first.rows + second.rows] == [("가 검사", "5만원"), ("나 수술", "100만원"), ("다 수술", "50만원")]
    assert first.rows[0].reason.split("\n\n") == ["구분: 가나 치료(검사)", "치료항목별 지급방식: 연간1회한", "치료항목별 대상질병: 가암,나암"]
    whole = ["구분: 가나 치료 (주요치료)", "치료항목별 지급방식: 수술1회당", "치료항목별 대상질병: 가암, 나암"]
    assert first.rows[1].reason.split("\n\n") == second.rows[0].reason.split("\n\n") == whole
    assert read_items(item_page(600, FIRST), layout=replace(DONGYANG, item_heads=())) == [None]


def test_item_cells_are_not_joined_across_a_line_of_text_or_a_finished_group():
    base = item_page(60, SECOND, [(40, "[기준: 특약 보험가입금액 8,000만원]")])
    assert "구분: (주요치료)" in read_items(item_page(600, FIRST), base)[1].rows[0].reason
    done = [[(1, "가나 치료(검사)")], [(1, "가 검사")], [(1, "연간1회한")], [(1, "5만원")], [(1, "가암,")]]
    first, second = read_items(item_page(600, done), item_page(60, SECOND))
    assert first.rows[0].reason.endswith("대상질병: 가암,") and "구분: (주요치료)" in second.rows[0].reason


def test_base_line_of_an_item_table_is_the_scope_and_picks_one_level():
    def level(page, amount, paid):
        return [Text(page, f"[기준: 특약 보험가입금액 {amount}]"),
                table(page, row(page, "가 수술", "구분: 가나(주요치료)\n\n치료항목별 지급방식: 수술1회당", paid), items=True),
                Text(page, "주)"), Text(page, "1. 가나합니다.")]
    result = dy(head("■ 무배당가나통합특약A(L1)"), level(1, "5,000만원", "50만원"), level(2, "8,000만원", "80만원"))
    [r] = result.riders
    assert [(c.name, c.amount, c.only) for c in r.covers] == [
        ("가 수술", "50만원", "최저 기준(특약 보험가입금액 5,000만원)"), ("가 수술", "80만원", "기준(특약 보험가입금액 8,000만원)")]
    assert r.covers[0].reason == "구분: 가나(주요치료)\n치료항목별 지급방식: 수술1회당"
    data = T.riders_to_json(result.riders, {"문서": "가나_상품요약서", "꼴": "dongyang"}, result.notes)
    [bundle] = split_pieces.split(data, "가나", stages=["기준(특약 보험가입금액 8,000만원)"])
    assert [c["지급금액"] for p in bundle["조각"] for c in p["세부보장"]] == ["80만원"]


# ---------------------------------------------------------------------------
# 쪽 읽기: 풀이 문단 사이의 상자
# ---------------------------------------------------------------------------

def test_example_box_is_not_counted_as_an_unread_table(monkeypatch):
    lines = [hline(100, 0, 500), hline(120, 0, 500), hline(200, 0, 500)], [vline(0, 100, 200), vline(500, 100, 200)]
    box = grid((0, 100, 500, 200), [([(0, 100, 500, 120)], (0, 100, 500, 120))])
    inner = grid((20, 130, 480, 190), [([(20, 130, 480, 150)], (20, 130, 480, 150))])
    letters = chars("보험금 지급 예시", 5, 106, 0) + chars("가나 1,000만원", 30, 140, 20)
    monkeypatch.setattr(T, "_border_edges", lambda page: lines)
    monkeypatch.setattr(T, "_numbered", lambda cs, box=None: list(cs))
    monkeypatch.setattr(T, "_find", lambda page, h, v: [box, inner])
    page = SimpleNamespace(chars=letters)

    def read(layout):
        misses = []
        items = B.page_items(page, 3, layout, {}, misses)
        return [x.text for x in items], len(misses)
    assert read(DONGYANG) == (["보험금 지급 예시", "가나 1,000만원"], 0)
    assert read(replace(DONGYANG, note_box=None))[1] == 2


def test_the_lowest_base_is_marked_by_rider_so_that_one_stage_list_picks_one_level_each():
    """가장 낮은 기준이 특약마다 다르다. 표시가 없으면 "5,000만원"을 고를 때 둘째 특약의 두 번째 기준도 함께 남는다."""
    def rider(name, *levels):
        out = [head(f"■ 무배당{name}특약A(L1)")]
        for page, level in enumerate(levels, 1):
            out += [head(f"[기준: 특약 보험가입금액 {level}]", page=page), table(page, row(page, "가 수술", "구분: 가나", f"{page}만원"), items=True)]
        return out
    items = rider("가나", "5,000만원", "8,000만원", "1억원") + rider("다라", "2,000만원", "5,000만원") + rider("마바", "5,000만원")
    result = dy(*items)
    low = "최저 기준(특약 보험가입금액 "
    assert [c.only for r in result.riders for c in r.covers] == [
        f"{low}5,000만원)", "기준(특약 보험가입금액 8,000만원)", "기준(특약 보험가입금액 1억원)", f"{low}2,000만원)",
        "기준(특약 보험가입금액 5,000만원)", "기준(특약 보험가입금액 5,000만원)"]         # 기준이 하나뿐인 특약에는 표시하지 않는다
    assert [B.base_manwon(x) for x in ("기준(특약 보험가입금액 1억원)", f"{low}2,000만원)", "남성형", "기준(각 세부보장 보험가입금액)")] == [10000, 2000, None, None]
    views = RR.load_pieces(T.riders_to_json(result.riders, {}, result.notes))
    kept, _, _ = RR.for_stages(views, [f"{low}5,000만원)", f"{low}2,000만원)"])
    assert [(p.title, [c.amount for c in p.covers]) for p in kept] == [("무배당가나특약A(L1)", ["1만원"]), ("무배당다라특약A(L1)", ["1만원"])]
    assert not any(c.only.startswith("최저") for r in dy(*items, layout=replace(DONGYANG, lowest_base=False)).riders for c in r.covers)


def test_the_same_cover_of_the_male_and_female_tables_is_one_cover():
    items = [head("■ 무배당통합가나특약A(L1)", "가. 남성형"),
             table(1, row(1, "가나암 진단비", "가나암으로 진단된 때", "1만원"), row(1, "다라암 진단비", "다라암으로 진단된 때", "1만원"), row(1, "마바암 진단비", "마바암으로 진단된 때", "1만원")),
             head("주)", "1. 가나합니다."), head("나. 여성형", page=2),
             table(2, row(2, "가나암진단비", "가나암으로 진단된 때", "1만원"), row(2, "마바암 진단비", "마바암으로 진단된 때", "2만원"), row(2, "사아암 진단비", "사아암으로 진단된 때", "1만원"))]
    result = dy(*items)
    assert [(c.name, c.page, c.only) for c in result.riders[0].covers] == [
        ("가나암 진단비", 1, "남성형/여성형"), ("다라암 진단비", 1, "남성형"), ("마바암 진단비", 1, "남성형"),
        ("마바암 진단비", 2, "여성형"), ("사아암 진단비", 2, "여성형")]                  # 금액이 다르면 합치지 않는다
    assert ["하나로 적음" in e["이유"] for e in result.events] == [True]
    assert len(dy(*items, layout=replace(DONGYANG, one_scope=None)).riders[0].covers) == 6
    # 다른 형 줄은 급부가 같아도 합치지 않는다
    other = [head("■ 무배당가나간병특약A(L1)", "1. 1형(가나사용)"), table(1, row(1, "가나비", "가나한 때", "1만원")),
             head("2. 2형(다라사용)"), table(1, row(1, "가나비", "가나한 때", "1만원"))]
    assert [c.only for c in dy(*other).riders[0].covers] == ["가나사용", "다라사용"]


SIMPLE_NOTES = head("주)", "1. 가나하면 끝납니다.", "2. 간편심사형 가입시 1년이내에는 반만 줍니다.", "3. 간편심사형 가입 시 한도도 반입니다.", "4. 다라합니다.")


@pytest.mark.parametrize("product, kept", [("무배당가나하는보장보험", False), ("무배당가나하는간편보장보험", True)])
def test_notes_only_for_the_simple_form_are_dropped_from_the_plain_summary(product, kept):
    items = [head(f"■ {product}"), table(1, row(1, "가나보험금", "가나한 때", "1만원")),
             head("■ 무배당가나특약A(L1)"), table(1, row(1, "가나비", "가나한 때", "1만원")), SIMPLE_NOTES]
    result = dy(*items)
    text = result.notes[-1]["글"]
    assert ("간편심사형" in text) is kept and "1. 가나하면" in text and "4. 다라합니다." in text
    assert any("풀이 항목 2개를 뺌" in e["이유"] for e in result.events) is not kept
    assert "간편심사형" in dy(*items, layout=replace(DONGYANG, simple_only=None)).notes[-1]["글"]
    assert "간편심사형" in dy(*items[2:]).notes[-1]["글"]          # 주계약 제목을 보지 못하면 어느 상품인지 모르므로 빼지 않는다
