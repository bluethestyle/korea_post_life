"""메트라이프생명 요약서의 특약별 작은 표(blocks.METLIFE).

테스트 자료는 메트라이프생명 요약서의 구조("□ 무배당 특약" 제목 줄, 괄호 없는 "기준 :" 줄, "구분" 칸이 이름인 표, "주)" 풀이 문단,
보험기간별 금액 칸, 행마다 수술 종류를 적은 금액 칸, 세부보장 둘에 걸친 지급사유 칸)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구는
지어낸 것이다. 급부 절의 시작과 끝 제목 줄만 설정이 찾는 제목 그대로다.
"""
import importlib.util
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from postlife.extract import blocks as B
from postlife.extract import reader_rows as RR
from postlife.extract import tables as T
from postlife.extract.blocks import METLIFE, Row, Table, Text

_SPLIT = importlib.util.spec_from_file_location(
    "split_pieces_metlife", Path(__file__).resolve().parents[1] / "scripts" / "split_pieces.py")
split_pieces = importlib.util.module_from_spec(_SPLIT)
_SPLIT.loader.exec_module(split_pieces)

SWITCHES = {"amount_heads": None, "row_heads": None, "reason_shared": False, "glyphs": (), "name_clause": None, "house_rules": False}


def head(*lines, page=1):
    return [Text(page, line) for line in lines]


def met(*items, layout=METLIFE):
    flat = []
    for item in [head(METLIFE.section_title), *items]:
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


RIDERS = [
    head("□ 무배당 가나종합보장보험(무해약환급금형)", "기준 : 주계약 보험가입금액"),
    table(1, Row(1, "가나보험금", "가나한 경우", (("", "보험가입금액의 \n100%"),))),
    head("주) 1. 가나에는 납입을 면제합니다.", "2. 가나하면 효력이 없습니다.", "□ 무배당 다라특약(연1회한)(갱신형)",
         "기준 : 특약보험가입금액 7,000 만원"),
    table(2, Row(2, "다라\n보험금", "다라한 경우", (("", "1,000 만원"),))),
    head("주)1. 갱신계약에는 다라하지 않습니다.", "□ 무배당 마바특약 ", "(기준:특약보험가입금액 70만원)", page=2),
    table(2, Row(2, "마바보험금", "마바한 경우", (("", "30만원"),))),
    head("□ 사아서비스특약Ⅱ", "표가 없는 특약의 설명입니다.", "□ 보험 당사자간에 의한 사고의 지급제한", "안내입니다.", page=3),
    head("3. 보험금 지급제한 사유", "□ 무배당 자차특약", page=3),
]


# ---------------------------------------------------------------------------
# 제목 줄, 기준 줄, 풀이 문단
# ---------------------------------------------------------------------------

def test_metlife_switches_are_off_for_the_other_companies():
    assert B.LAYOUTS["metlife"] is METLIFE
    for name, layout in B.LAYOUTS.items():
        if name != "metlife":
            # 흥국생명은 이름 끝의 약관 조항 번호를 떼는 것만 함께 쓴다
            used = {"name_clause": METLIFE.name_clause} if name == "heungkuklife" else {}
            assert {k: getattr(layout, k) for k in SWITCHES} == {**SWITCHES, **used}, name


def test_title_lines_open_pieces_and_the_product_title_is_the_main_contract():
    result = met(*RIDERS)
    assert [(r.title, r.label, r.main) for r in result.riders] == [
        ("주계약", "기본계약", True), ("무배당 다라특약(연1회한)(갱신형)", "선택특약", False), ("무배당 마바특약", "선택특약", False)]
    assert result.issues == []


def test_clause_numbers_at_the_end_of_cover_names_are_dropped():
    names = ["가나보험금(제5조)", "가나보험금(제 7 조)", "가나보험금 (제7조 1항)", "가나보험금(제 7조제 1항)", "가나보험금(연간 1회한)", "가나보험금(제5조의 가나)"]

    def read(layout):
        result = met(head("□ 무배당 다라특약", "기준 : 특약보험가입금액 7,000 만원"),
                     table(1, *(Row(1, n, f"가나한 경우 {i}", (("", "1,000 만원"),)) for i, n in enumerate(names))), layout=layout)
        return [c.name for c in result.riders[0].covers], len(result.events)
    assert read(METLIFE) == (["가나보험금"] * 4 + names[4:], 4)
    assert read(replace(METLIFE, name_clause=None)) == (names, 0)


def test_product_titles_with_and_without_a_bracket_are_main_but_rider_titles_never_are():
    main, rider = METLIFE.parts
    for title in ("□ 무배당 가나종합보장보험(무해약환급금형)", "□ 무배당 간편 360 가나보험(갱신형)", "□ 무배당 가나보험"):
        assert main.pattern.match(title), title
    for title in ("□ 무배당 가나보험료납입지원특약", "□ 무배당 가나특약(보험)", "□ 가나서비스특약"):
        assert not main.pattern.match(title) and rider.pattern.match(title), title


def test_basis_lines_without_brackets_go_to_the_rider_below():
    notes = {n["특약머리"]: [] for n in met(*RIDERS).notes}
    for n in met(*RIDERS).notes:
        notes[n["특약머리"]].append(n["글"])
    assert notes == {
        "주계약": ["기준 : 주계약 보험가입금액", "주) 1. 가나에는 납입을 면제합니다.\n2. 가나하면 효력이 없습니다."],
        "무배당 다라특약(연1회한)(갱신형)": ["기준 : 특약보험가입금액 7,000 만원", "주)1. 갱신계약에는 다라하지 않습니다."],
        "무배당 마바특약": ["(기준:특약보험가입금액 70만원)"]}
    off = met(*RIDERS, layout=replace(METLIFE, base=B.KYOBO.base))
    assert not any(n["글"].startswith("기준") for n in off.notes)


def test_section_range_uses_the_two_numbered_titles():
    pages = {7: "◆ 급부 지급사유 및 지급제한 사항\n1. 상품의 구성", 9: "2. 보험금 지급사유\n□ 무배당 가나보험",
             10: "□ 무배당 다라특약", 11: "3. 보험금 지급제한 사유", 12: "2. 가나"}
    assert B.section_range(pages, METLIFE) == T.PageRange(9, 11)


def test_row_cut_at_the_page_end_is_joined_in_a_headless_table():
    items = [head("□ 무배당 다라특약(갱신형)", "기준 : 특약보험가입금액 700만원"),
             table(1, Row(1, "다라\n보험금", "다라로 진단된 “가,", (("", "가나부터 1년 이상 : 200 만원 \n가나부터 1"),))),
             table(2, Row(2, "", "나”일 때", (("", "년 미만 : 100 만원"),)), headless=True)]
    [r] = met(*items).riders
    assert [(c.name, c.reason, c.amount) for c in r.covers] == [
        ("다라보험금", "다라로 진단된 “가,나”일 때", "가나부터 1년 이상 : 200 만원 가나부터 1년 미만 : 100 만원")]
    assert (r.first_page, r.last_page) == (1, 2)
    [off] = met(*items, layout=replace(METLIFE, headless_cut=False)).riders
    assert len(off.covers) == 2


# ---------------------------------------------------------------------------
# 칸 읽기
# ---------------------------------------------------------------------------

def period_table():
    # 머리행 0~40: 구분 0~100, 지급사유 100~260, 지급금액 260~600 아래 "제 1 보험기간 (전환 전)" 260~430 | "제 2 …" 430~600. 본문 40~100
    top = [(0, 0, 100, 40), (100, 0, 260, 40), (260, 0, 600, 20)]
    sub = [(260, 20, 430, 40), (430, 20, 600, 40)]
    h = [hline(20, 260, 600), hline(40, 0, 600), hline(100, 0, 600)]
    v = [vline(x, 0, 100) for x in (0, 100, 260, 600)] + [vline(430, 20, 100)]
    cs = (chars("구분", 10, 15, 0) + chars("지급사유", 110, 15, 5) + chars("지급금액", 400, 5, 10)
          + chars("제 1 보험기간 (전환 전)", 270, 25, 20) + chars("제 2 보험기간 (전환 뒤)", 440, 25, 40)
          + chars("가나보험금", 10, 65, 60) + chars("가나한 때", 110, 65, 70) + chars("10만원", 270, 65, 80) + chars("20만원", 440, 65, 90))
    t = SimpleNamespace(bbox=(0, 0, 600, 100), cells=top + sub, rows=[
        SimpleNamespace(cells=top, bbox=(0, 0, 600, 20)), SimpleNamespace(cells=[None, None] + sub, bbox=(0, 20, 600, 40))])
    return t, cs, h, v


def test_insurance_period_heads_name_the_amount_columns():
    t, cs, h, v = period_table()

    def read(layout):
        cols, body_top, amount_top = B._header(t, cs, v, layout, None)
        [row] = B._rows(t, cs, h, v, cols, body_top, amount_top, 3, layout=layout)
        return row.name, B.amount_text(row.amounts, True)
    assert read(METLIFE) == ("가나보험금", "제 1 보험기간 (전환 전): 10만원\n제 2 보험기간 (전환 뒤): 20만원")
    assert "제 1 보험기간 (전환 전): 10만원" not in read(replace(METLIFE, amount_heads=None))[1]


def surgery_rows():
    # 이름 0~100, 지급사유 100~300, 하위 칸 300~400(수술 종류) | 400~500(금액). 행 둘
    h = [hline(20, 0, 500), hline(60, 300, 500), hline(100, 0, 500)]
    v = [vline(x, 20, 100) for x in (0, 100, 300, 400, 500)]
    cs = (chars("수술보험금", 10, 55, 0) + chars("수술한 때", 110, 55, 10) + chars("1 종 수술", 320, 35, 20)
          + chars("10 만원", 420, 35, 30) + chars("2 종 수술", 320, 75, 40) + chars("30 만원", 420, 75, 50))
    return SimpleNamespace(bbox=(0, 20, 500, 100)), cs, h, v, B._Columns(0, 100, (300, 400, 500), ("하위 칸 1", "하위 칸 2"), "급부")


def test_surgery_kinds_beside_the_amounts_are_paired_row_by_row():
    t, cs, h, v, cols = surgery_rows()
    [row] = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=METLIFE)
    assert B.amount_text(row.amounts) == "1 종 수술: 10 만원\n2 종 수술: 30 만원"
    [off] = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=replace(METLIFE, row_heads=None))
    assert B.amount_text(off.amounts).startswith("하위 칸 1: 1 종 수술")


def test_other_words_beside_the_amounts_are_not_paired():
    t, cs, h, v, cols = surgery_rows()
    cs = [{**c, "text": "검" if c["text"] == "종" else c["text"]} for c in cs]
    [row] = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=METLIFE)
    assert B.amount_text(row.amounts).startswith("하위 칸 1: 1 검 수술")


def shared_reason_table():
    # 지급사유 100~400이 230에서 갈린다. 왼쪽은 세부보장마다 한 칸(20~60, 60~100), 오른쪽은 둘에 걸친 한 칸
    h = [hline(20, 0, 500), hline(60, 0, 230), hline(60, 400, 500), hline(100, 0, 500)]
    v = [vline(x, 20, 100) for x in (0, 100, 230, 400, 500)]
    cs = (chars("가나보험금", 10, 35, 0) + chars("가나한 때", 110, 35, 10) + chars("하나만 지급", 240, 55, 20) + chars("10만원", 420, 35, 30)
          + chars("다라보험금", 10, 75, 40) + chars("다라한 때", 110, 75, 50) + chars("20만원", 420, 75, 60))
    return SimpleNamespace(bbox=(0, 20, 500, 100)), cs, h, v, B._Columns(0, 100, (400, 500), ("",), "급부")


def test_reason_cell_shared_by_two_covers_is_added_to_each():
    t, cs, h, v, cols = shared_reason_table()
    rows = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=METLIFE)
    [r] = met(head("□ 무배당 가나특약"), Table(3, tuple(rows), "급부")).riders
    assert [(c.name, c.reason, c.amount) for c in r.covers] == [
        ("가나보험금", "가나한 때 하나만 지급", "10만원"), ("다라보험금", "다라한 때 하나만 지급", "20만원")]
    off = B._rows(t, cs, h, v, cols, 20, 20, 3, layout=replace(METLIFE, reason_shared=False))
    assert len(off) == 1


@pytest.mark.parametrize("layout, wanted", [(METLIFE, '"가나"일 때'), (replace(METLIFE, glyphs=()), "\uf000가나\uf000일 때")])
def test_private_glyphs_are_read_as_the_letters_shown_on_the_page(monkeypatch, layout, wanted):
    page = SimpleNamespace(chars=[{k: v for k, v in c.items() if k not in ("n", "at")} for c in chars("\uf000가나\uf000일 때", 10, 10)])
    monkeypatch.setattr(B.T, "_border_edges", lambda page: ([], []))
    monkeypatch.setattr(B.T, "_find", lambda page, h, v: [])
    [line] = B.page_items(page, 1, layout, {}, [])
    assert line.text == wanted


# ---------------------------------------------------------------------------
# 뒤 도구
# ---------------------------------------------------------------------------

def test_pieces_feed_the_later_tools_unchanged():
    result = met(*RIDERS)
    data = T.riders_to_json(result.riders, {"문서": "가나_상품요약서", "꼴": "metlife"}, result.notes)
    [bundle] = split_pieces.split(data, "733")
    assert [(p["조각번호"], p["특약명"], p["주석"][0]) for p in bundle["조각"]] == [
        ("R001", "주계약", "기준 : 주계약 보험가입금액"),
        ("R002", "무배당 다라특약(연1회한)(갱신형)", "기준 : 특약보험가입금액 7,000 만원"),
        ("R003", "무배당 마바특약", "(기준:특약보험가입금액 70만원)")]
    pieces = RR.load_pieces(data)
    assert [RR.is_renewal(p.title) for p in pieces] == [False, True, False]
    assert all(RR.variants_for(p.segment, ["10년갱신형", "20년갱신형"]) == ["10년갱신형", "20년갱신형"] for p in pieces)
