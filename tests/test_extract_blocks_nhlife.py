"""NH농협생명 요약서의 특약별 작은 표(blocks.NHLIFE).

테스트 자료는 NH농협생명 요약서의 구조("■ 특약" 제목 줄, "-1종(갱신형)" 종 줄, "• 가나형" 줄, "주)" 풀이 문단, 쪽마다 다시 적는
머리행, 두 단으로 모아 찍은 쪽, 치료항목 칸이 있는 표)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구는 지어낸 것이다. 급부 절의
시작과 끝 제목 줄만 설정이 찾는 제목 그대로다.
"""
import importlib.util
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from postlife.extract import blocks as B
from postlife.extract import reader_rows as RR
from postlife.extract import tables as T
from postlife.extract.blocks import NHLIFE, Row, Table, Text

_SPLIT = importlib.util.spec_from_file_location(
    "split_pieces_nhlife", Path(__file__).resolve().parents[1] / "scripts" / "split_pieces.py")
split_pieces = importlib.util.module_from_spec(_SPLIT)
_SPLIT.loader.exec_module(split_pieces)

SWITCHES = {"two_up": False, "kind": None, "reason_split": False, "item_word": "", "headless_cut": False,
            "line_ends": False, "amount_cells": False, "note_starts": False}


def head(*lines, page=1):
    return [Text(page, line) for line in lines]


def nh(*items, layout=NHLIFE):
    flat = []
    for item in [head(NHLIFE.section_title), *items]:
        flat += item if isinstance(item, list) else [item]
    return B.pieces(flat, layout)


def table(page, *rows, headless=False):
    return Table(page, rows, mode="급부", headless=headless)


def chars(text, x, y, start=0):
    return [{"text": ch, "x0": x + 6 * i, "x1": x + 6 * i + 6, "top": y, "bottom": y + 8, "n": start + i,
             "at": (x + 6 * i + 3, y + 4)} for i, ch in enumerate(text)]


def hline(y, x0, x1):
    return {"x0": x0, "x1": x1, "top": y, "bottom": y, "orientation": "h"}


def vline(x, y0, y1):
    return {"x0": x, "x1": x, "top": y0, "bottom": y1, "orientation": "v"}


KINDS = [
    head("■ 가나진단특약(갱신형,비갱", "신형,무배당)_W", "-1종(갱신형)", "(기준 : 특약가입금액 1,000만원)"),
    table(1, Row(1, "가나\n진단자금", "가나로 진단확정 되었을 때", (("", "1,000만원"),))),
    head("주) 1. 갱신계약의 경우에는 감액하지 않습니다.", "- 1 -"),
    head("-2종(비갱신형)(체증형)", "(기준 : 특약가입금액 1,000만원)", page=2),
    table(2, Row(2, "가나\n진단자금", "가나로 진단확정 되었을 때", (("", "500만원"),))),
    head("주) 1. 계약일부터 1년이 지나야 합니다.", page=2),
    head("■ 다라특약(무배당)_W", "(기준 : 특약가입금액 100만원)", page=2),
    table(2, Row(2, "다라자금", "다라를 받은 경우", (("", "100만원"),))),
]


# ---------------------------------------------------------------------------
# 제목 줄, 종 줄, 형 줄
# ---------------------------------------------------------------------------

def test_new_switches_are_off_for_the_other_companies():
    # 메트라이프생명 형식은 이 가운데 넷을 함께 쓴다(머리 말은 그 회사 표의 말이다)
    used = {"metlife": {"item_word": "수술종류", "headless_cut": True, "line_ends": True, "amount_cells": True}}
    for name, layout in B.LAYOUTS.items():
        values = {k: getattr(layout, k) for k in SWITCHES}
        if name == "dongyang":          # 동양생명은 쪽 넘김과 줄 끝, 지급금액 칸 스위치 셋만 함께 쓴다
            assert {k for k in SWITCHES if values[k] != SWITCHES[k]} == {"headless_cut", "line_ends", "amount_cells"}
            continue
        if name == "heungkuklife":      # 흥국생명은 그 셋에 두 단 읽기를 더해 함께 쓴다
            assert {k for k in SWITCHES if values[k] != SWITCHES[k]} == {"two_up", "headless_cut", "line_ends", "amount_cells"}
            continue
        assert (values == {**SWITCHES, **used.get(name, {})}) == (name != "nhlife"), name
    assert set(B.LAYOUTS) == {"samsunglife", "kyobo", "nhlife", "dongyang", "metlife", "miraeasset", "shinhanlife", "heungkuklife"}


def test_main_contract_heading_with_spaced_letters_is_the_main_piece():
    [r] = nh(head("■ 주 계 약", "(기준 : 보험가입금액 1,000만원)"),
             table(1, Row(1, "가나보험금", "가나한 경우", (("", "1,000만원"),)))).riders
    assert (r.title, r.label, r.main, r.segment) == ("주계약", "기본계약", True, "")


def test_kind_lines_split_a_rider_into_pieces_and_keep_their_notes_apart():
    result = nh(*KINDS)
    title = "가나진단특약(갱신형,비갱신형,무배당)_W"
    assert [(r.title, r.segment, [c.only for c in r.covers]) for r in result.riders] == [
        (title, "1종(갱신형)", [""]), (title, "2종(비갱신형)", ["체증형"]), ("다라특약(무배당)_W", "", [""])]
    pieces = RR.load_pieces(T.riders_to_json(result.riders, {}, result.notes))
    assert pieces[0].notes == ("-1종(갱신형)", "(기준 : 특약가입금액 1,000만원)", "주) 1. 갱신계약의 경우에는 감액하지 않습니다.")
    assert pieces[1].notes == ("-2종(비갱신형)(체증형)", "(기준 : 특약가입금액 1,000만원)", "주) 1. 계약일부터 1년이 지나야 합니다.")
    assert pieces[2].notes == ("(기준 : 특약가입금액 100만원)",)
    # 종 줄을 읽지 않으면 두 종이 한 추출 단위에 섞인다
    off = nh(*KINDS, layout=replace(NHLIFE, kind=None))
    assert [len(r.covers) for r in off.riders] == [2, 1]


def test_kind_pieces_join_variants_by_the_kind_at_the_head_of_the_variant_name():
    names = ["1종(갱신형) 1형(가나형)", "2종(비갱신형) 1형(가나형)"]
    pieces = RR.load_pieces(T.riders_to_json(nh(*KINDS).riders))
    assert [RR.variants_for(p.segment, names) for p in pieces] == [names[:1], names[1:], names]


def test_form_lines_scope_the_covers_below_without_their_number():
    result = nh(
        head("■ 가나통합특약(갱신형,무배당)_W", "-1종(갱신형)", "▪ 1형(가나가입형)"),
        table(1, Row(1, "가나치료비", "가나한 경우", (("", "10만원"),))),
        head("▪ 3형(355다라가입형Ⅱ)"),
        table(1, Row(1, "가나치료비", "가나한 경우", (("", "20만원"),))),
        head("[공통 주석사항]", "주) 1. 두 형에 모두 적용합니다."),
        head("■ 마바생활특약(무배당)_H", "• 12회 확정지급형", page=2),
        table(2, Row(2, "마바자금", "마바한 경우", (("", "매월 10만원"),))))
    assert [[c.only for c in r.covers] for r in result.riders] == [["가나가입형", "355다라가입형Ⅱ"], ["12회 확정지급형"]]
    assert [n["글"] for n in result.notes if n["특약머리"].startswith("가나")] == [
        "-1종(갱신형)", "▪ 1형(가나가입형)", "▪ 3형(355다라가입형Ⅱ)", "주) 1. 두 형에 모두 적용합니다."]


def test_scope_name_drops_only_the_number_of_a_kind_or_form():
    assert B.scope_name("1종(갱신형)") == "갱신형"
    assert B.scope_name("3형(355가나형Ⅱ)") == "355가나형Ⅱ"
    assert B.scope_name("⁀2형가나가입형Ⅱ‿") == B.scope_name("︵2형가나가입형Ⅱ︶") == "가나가입형Ⅱ"
    assert B.scope_name("(기본형)") == "기본형"
    assert B.scope_name("12회 확정지급형") == "12회 확정지급형"
    assert B.scope_name("") == ""


def test_section_end_is_found_inside_a_line_of_a_two_up_page():
    pages = {6: "가. 상품의 구성", 7: "나. 보험금 지급사유 및 보험급부별 보험금 지급제한 사유\n■ 주 계 약",
             8: "2. 이 특약은 가나합니다. 4. 일반적인 보험금 지급제한 사유", 9: "가. 가나"}
    assert B.section_range(pages, NHLIFE) == T.PageRange(7, 8)


# ---------------------------------------------------------------------------
# 쪽을 넘는 행
# ---------------------------------------------------------------------------

def test_row_cut_in_a_headless_continued_table_is_joined_only_for_this_layout():
    items = [head("■ 가나통합특약(무배당)_W"),
             table(1, Row(1, "가나치료비", "치료를 받은 경우", (("가 치료", "10만원"), ("나 치료", "20만원")))),
             table(2, Row(2, "", "", (("다 치료", "30만원"),)), Row(2, "다라치료비", "다라한 경우", (("", "5만원"),)), headless=True)]
    [r] = nh(*items).riders
    assert [(c.name, c.amount) for c in r.covers] == [
        ("가나치료비", "가 치료: 10만원\n나 치료: 20만원\n다 치료: 30만원"), ("다라치료비", "5만원")]
    [off] = nh(*items, layout=replace(NHLIFE, headless_cut=False)).riders
    assert len(off.covers) == 3 and off.covers[1].reason == ""


def test_scope_cell_of_a_row_cut_at_the_page_end_is_kept():
    [r] = nh(head("■ 가나특약(무배당)_H"),
             table(1, Row(1, "가나비", "가나로 입원하", (("", "2만원"),), only="⁀3형가나가입형‿")),
             table(2, Row(2, "", "였을 때", (("", ""),)))).riders
    assert [(c.reason, c.amount, c.only) for c in r.covers] == [("가나로 입원하였을 때", "2만원", "가나가입형")]


# ---------------------------------------------------------------------------
# 칸 읽기
# ---------------------------------------------------------------------------

def test_two_up_pages_are_read_left_half_first():
    boxes = []
    wide = SimpleNamespace(width=800, height=600, bbox=(0, 0, 800, 600), crop=lambda b: boxes.append(b) or b)
    tall = SimpleNamespace(width=400, height=600, bbox=(0, 0, 400, 600))
    assert B._views(wide, NHLIFE) == [(0, 0, 400, 600), (400, 0, 800, 600)] == boxes
    assert B._views(tall, NHLIFE) == [tall]
    assert B._views(wide, B.KYOBO) == [wide]


def scoped_table():
    # 이름 0~100, 지급사유 100~400(둘째 행부터 100~140 형 칸 | 140~400), 지급금액 400~500
    h = [hline(20, 0, 500), hline(60, 0, 500), hline(100, 140, 500), hline(140, 0, 500)]
    v = [vline(x, 20, 140) for x in (0, 100, 400, 500)] + [vline(140, 60, 140)]
    cs = (chars("가나자금", 10, 30, 0) + chars("가나한 때", 110, 30, 10) + chars("1만원", 410, 30, 20)
          + chars("다라급여금", 10, 95, 30) + chars("2형", 110, 90, 40) + chars("다", 110, 100, 45) + chars("형", 110, 110, 46)
          + chars("다라한 때", 150, 70, 50) + chars("2만원", 410, 70, 60) + chars("마바한 때", 150, 110, 70) + chars("3만원", 410, 110, 80))
    return SimpleNamespace(bbox=(0, 20, 500, 140)), cs, h, v, B._Columns(0, 100, (400, 500), ("",), "급부")


def test_scope_cell_inside_the_reason_column_is_read_apart_from_the_reason():
    t, cs, h, v, cols = scoped_table()
    rows = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=NHLIFE)
    assert [(r.name, r.reason, r.only) for r in rows] == [
        ("가나자금", "가나한 때", ""), ("다라급여금", "다라한 때", "2형다형"), (None, "마바한 때", "2형다형")]
    assert [r.amounts for r in rows] == [(("", "1만원"),), (("", "2만원"),), (("", "3만원"),)]
    off = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=replace(NHLIFE, reason_split=False))
    assert len(off) == 2 and "2형" in off[1].reason


def test_amount_cells_beside_one_reason_stay_on_their_own_lines():
    h = [hline(20, 0, 500), hline(60, 300, 500), hline(100, 0, 500)]
    v = [vline(x, 20, 100) for x in (0, 100, 300, 500)]
    cs = (chars("가나급여금", 10, 50, 0) + chars("가나한 때", 110, 50, 10) + chars("7만원 미만인 경우 10만원", 310, 35, 20)
          + chars("7만원 이상인 경우 20만원", 310, 75, 40))
    t, cols = SimpleNamespace(bbox=(0, 20, 500, 100)), B._Columns(0, 100, (300, 500), ("",), "급부")
    [row] = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=NHLIFE)
    assert B.amount_text(row.amounts) == "7만원 미만인 경우 10만원\n7만원 이상인 경우 20만원"
    [off] = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=replace(NHLIFE, amount_cells=False))
    assert B.amount_text(off.amounts) == "7만원 미만인 경우 10만원 7만원 이상인 경우 20만원"


def item_table():
    # 머리행 0~40(지급금액 200~500 아래 치료항목 200~300 | 가형 300~400 | 나형 400~500). 본문 40~120: 항목 둘
    top = [(0, 0, 100, 40), (100, 0, 200, 40), (200, 0, 500, 20)]
    sub = [(200, 20, 300, 40), (300, 20, 400, 40), (400, 20, 500, 40)]
    h = [hline(40, 0, 500), hline(60, 300, 500), hline(80, 200, 500), hline(120, 0, 500)]
    v = [vline(x, 0, 120) for x in (0, 100, 200, 300, 500)] + [vline(400, 20, 60)]
    cs = (chars("급부명", 10, 10, 0) + chars("지급사유", 110, 10, 5) + chars("지급금액", 210, 5, 10)
          + chars("치료항목", 210, 25, 20) + chars("가형", 310, 25, 30) + chars("나형", 410, 25, 35)
          + chars("가나치료비", 10, 75, 40) + chars("가나한 때", 110, 75, 50)
          + chars("가 수술", 210, 55, 60) + chars("700", 330, 42, 70) + chars("만원", 333, 51, 75)
          + chars("900만원", 420, 45, 80) + chars("(연간1회한)", 360, 66, 90)
          + chars("나 검사", 210, 95, 110) + chars("5만원", 380, 95, 120))
    t = SimpleNamespace(bbox=(0, 0, 500, 120), cells=top + sub, rows=[
        SimpleNamespace(cells=top, bbox=(0, 0, 500, 20)), SimpleNamespace(cells=[None, None] + sub, bbox=(0, 20, 500, 40))])
    return t, cs, h, v


def test_item_column_pairs_each_item_with_the_amount_of_every_form():
    t, cs, h, v = item_table()
    cols, body_top, amount_top = B._header(t, cs, v, NHLIFE, None)
    assert (cols.subs, cols.labels, cols.items) == ((200, 300, 400, 500), ("치료항목", "가형", "나형"), True)
    assert (body_top, amount_top) == (40, 40)
    [row] = B._rows(t, cs, h, v, cols, body_top, amount_top, 3, layout=NHLIFE)
    assert (row.name, row.reason) == ("가나치료비", "가나한 때")
    assert B.amount_text(row.amounts, True) == "가 수술: 가형 700만원, 나형 900만원 (연간1회한)\n나 검사: 5만원"
    off, _, _ = B._header(t, cs, v, replace(NHLIFE, item_word=""), None)
    assert not off.items


# ---------------------------------------------------------------------------
# 줄 끝
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("lines, wanted", [
    # (글, 왼쪽 끝). 칸은 0~100. 글자 너비 6
    ([("계약일부터 가나다라마바 ", 5), ("사아자차", 5)], "계약일부터 가나다라마바 사아자차"),       # PDF에 적힌 줄 끝 빈칸
    ([("가나다라마바사아자차카타파하거", 5), ("너의 치료", 5)], "가나다라마바사아자차카타파하거너의 치료"),   # 칸을 꽉 채워 낱말 가운데서 바뀐 줄
    ([("입원일수", 38), ("1일당 1만원", 29)], "입원일수 1일당 1만원"),                              # 자리를 남기고 바꾼 가운데 맞춤 줄
    ([("700", 41), ("만원", 44)], "700만원"),                                                    # 숫자와 단위
    ([("가나다라마바사아자차카타파경우", 5), ("사용일수", 38)], "가나다라마바사아자차카타파경우 사용일수"),
    ([("가나다라마바사아자차카타파하술", 5), ("및 가나 치료", 5)], "가나다라마바사아자차카타파하술 및 가나 치료"),    # 붙여 쓰지 않는 낱말로 시작하는 줄
    ([("가나다라마바사아자차카타파기준", 5), ("연간 1회한", 5)], "가나다라마바사아자차카타파기준 연간 1회한"),
    ([("가나다라마바사아자차카타파하또", 5), ("는 가나 치료", 5)], "가나다라마바사아자차카타파하또는 가나 치료"),     # 낱말 가운데서 바뀐 줄
])
def test_line_ends_tell_words_apart(lines, wanted):
    cs, n = [], 0
    for k, (text, x) in enumerate(lines):
        cs += chars(text, x, 10 + 12 * k, n)
        n += len(text)
    got = "\n".join(B._worded_lines(cs, 0, 100, 0, 60))
    assert B.join_amount(got, True) == wanted


def test_reason_and_note_lines_keep_the_blank_at_the_line_end():
    items = [head("■ 가나특약(무배당)_H"),
             table(1, Row(1, "가나비", "가나로 직접적인 \n치료를 받았\n을 때", (("", "입원일수 \n1일당 2만원"),))),
             head("주) 1. 이 특약은 가나일 ", "이후 보장합", "니다.")]
    result = nh(*items)
    [c] = result.riders[0].covers
    assert (c.reason, c.amount) == ("가나로 직접적인 치료를 받았을 때", "입원일수 1일당 2만원")
    assert result.notes[-1]["글"] == "주) 1. 이 특약은 가나일 이후 보장합니다."
    off = nh(*items, layout=replace(NHLIFE, line_ends=False)).riders[0].covers[0]
    assert (off.reason, off.amount) == ("가나로 직접적인치료를 받았을 때", "입원일수1일당 2만원")


# ---------------------------------------------------------------------------
# 뒤 도구
# ---------------------------------------------------------------------------

def test_pieces_file_feeds_split_pieces_by_kind():
    result = nh(*KINDS)
    data = T.riders_to_json(result.riders, {"문서": "가나_상품요약서"}, result.notes)
    [bundle] = split_pieces.split(data, "N0000001", segments=["2종(비갱신형)", ""])
    assert [(p["조각번호"], p.get("형")) for p in bundle["조각"]] == [("R002", "2종(비갱신형)"), ("R003", None)]
    assert bundle["조각"][0]["세부보장"][0]["적용범위"] == "체증형"
    assert bundle["조각"][0]["주석"][-1].startswith("주) 1. 계약일부터")


def test_kind_option_drops_the_pieces_of_the_other_kind_for_this_layout_only():
    """--kind로 읽을 종을 주면 형이 다른 종인 추출 단위만 빠지고, 형이 없는 추출 단위는 남는다. 다른 형식의 파일은 형을 보지 않는다."""
    result = nh(*KINDS)
    data = T.riders_to_json(result.riders, {"문서": "가나_상품요약서", "꼴": "nhlife"}, result.notes)
    dropped = split_pieces.Dropped()
    [bundle] = split_pieces.split(data, "N0000001", kind="2종", dropped=dropped)
    assert [p["조각번호"] for p in bundle["조각"]] == ["R002", "R003"] and dropped.pieces == ["R001"]
    assert bundle["읽을종"] == "2종"
    other = {**data, "출처": {"문서": "가나_상품요약서", "꼴": "samsunglife"}}
    [bundle] = split_pieces.split(other, "N0000001", kind="2종")
    assert [p["조각번호"] for p in bundle["조각"]] == ["R001", "R002", "R003"]


def test_gap_option_keeps_pieces_on_alternate_pages_in_one_bundle():
    pieces = [{"_index": i, "첫쪽": page, "끝쪽": page} for i, page in enumerate((1, 3, 5, 9), 1)]
    assert [[i for i, _ in g] for g in split_pieces.groups(pieces, 10)] == [[1], [2], [3], [4]]
    assert [[i for i, _ in g] for g in split_pieces.groups(pieces, 10, 1)] == [[1, 2, 3], [4]]
    assert [[i for i, _ in g] for g in split_pieces.groups(pieces, 4, 3)] == [[1, 2], [3], [4]]
