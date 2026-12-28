"""흥국생명 요약서의 특약별 작은 표(blocks.HEUNGKUKLIFE).

테스트 자료는 흥국생명 요약서의 구조("- (무)특약" 제목 줄, 급부 절을 가르는 "[갱신형]" 줄, 겹쳐 적은 계약 단계와 유형 줄, 다음 단으로 이어진
표, 세부보장(종) 표, 가로줄을 그어 지운 글자)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구, 금액은 지어낸 것이다. 급부 절의 시작과 끝
제목 줄과 표 머리의 말만 설정이 찾는 글자 그대로다.
"""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from postlife.extract import blocks as B
from postlife.extract import reader_rows as RR
from postlife.extract import tables as T
from postlife.extract.blocks import HEUNGKUKLIFE, Row, Table, Text

SWITCHES = {"section_kind": None, "scope_lines": (), "merged_labels": False, "reason_cases": False, "struck": False, "drift": False,
            "detail_heads": ("", ""), "title_opens": False, "note_resumes": None, "wide_cuts": None, "counted_starts": False}


def head(*lines, page=1):
    return [Text(page, line) for line in lines]


def table(page, *rows, headless=False):
    return Table(page, rows, mode="급부", headless=headless)


def row(name, amount="1만원", reason="피보험자가 가나한 때"):
    return Row(1, name, reason, (("", amount),))


def hk(*items, layout=HEUNGKUKLIFE):
    flat = []
    for item in [head(HEUNGKUKLIFE.section_title), *items]:
        flat += item if isinstance(item, list) else [item]
    return B.pieces(flat, layout)


def views(result):
    return RR.load_pieces(T.riders_to_json(result.riders, {}, result.notes))


def chars(text, x, y, start=0):
    return [{"text": ch, "x0": x + 6 * i, "x1": x + 6 * i + 6, "top": y, "bottom": y + 8, "n": start + i,
             "at": (x + 6 * i + 3, y + 4)} for i, ch in enumerate(text)]


def hline(y, x0, x1):
    return {"x0": x0, "x1": x1, "top": y, "bottom": y, "orientation": "h"}


def vline(x, y0, y1):
    return {"x0": x, "x1": x, "top": y0, "bottom": y1, "orientation": "v"}


def grid(box, rows):
    """find_tables가 돌려주는 표 흉내. rows는 행마다 칸들."""
    return SimpleNamespace(bbox=box, cells=[c for cells in rows for c in cells], rows=[
        SimpleNamespace(cells=cells, bbox=(box[0], min(c[1] for c in cells), box[2], max(c[3] for c in cells))) for cells in rows])


# ---------------------------------------------------------------------------
# 형식의 스위치, 절, 제목 줄
# ---------------------------------------------------------------------------

def test_new_switches_are_off_for_the_other_companies():
    assert B.LAYOUTS["heungkuklife"] is HEUNGKUKLIFE
    for name, layout in B.LAYOUTS.items():
        values = {k: getattr(layout, k) for k in SWITCHES}
        if name == "heungkuklife":
            assert all(values[k] != SWITCHES[k] for k in SWITCHES)
        else:
            assert values == SWITCHES, name


@pytest.mark.parametrize("title", ["② 보험금 지급사유", "② 보험금 지급사유 예시", "+ 가나특약 ② 보험금 지급사유 예시"])
def test_section_titles_are_found_inside_a_line_of_a_two_up_page(title):
    pages = {5: "◆ 보험금 지급사유 및 가나사항\n① 상품의 구성", 6: title, 7: "주) 가나",
             8: "1. 가나한 날입니다. ◦ 치료비선지급서비스특약에 관한 사항\n가. 가나", 9: "③ 보험금 지급제한 사유 예시"}
    assert B.section_range(pages, HEUNGKUKLIFE) == T.PageRange(6, 8)


def test_rider_titles_may_miss_the_dash_or_the_mark_but_note_items_are_not_titles():
    result = hk(head("가. 주계약"), table(1, row("가나보험금")), head("나. 선택특약", "- (무)가나특약(연간2회한)(갱신형)Ⅱ "), table(1, row("가나비")),
                head("주) 1. 가나는 다음과 같습니다.", "- 새로운 가나", "- 가나특약의 다라한 날"), head("(무)다라특약S(분리형)"), table(1, row("다라비")),
                head("- 마바(특정3대바)보장특약Ⅱ"), table(1, row("마바비")))
    assert [(r.title, r.label, r.main) for r in result.riders] == [
        ("주계약", "기본계약", True), ("(무)가나특약(연간2회한)(갱신형)Ⅱ", "선택특약", False), ("(무)다라특약S(분리형)", "선택특약", False),
        ("마바(특정3대바)보장특약Ⅱ", "선택특약", False)]
    assert result.notes[0]["글"].endswith("- 새로운 가나\n- 가나특약의 다라한 날") and result.issues == []


def test_a_rider_written_twice_stays_two_pieces():
    items = [head("나. 선택특약", "- (무)가나특약"), table(1, row("가나비")), head("주) 가나합니다.", "- (무)가나특약"), table(1, row("가나비"))]
    assert [len(r.covers) for r in hk(*items).riders] == [1, 1]
    assert [len(r.covers) for r in hk(*items, layout=replace(HEUNGKUKLIFE, title_opens=False)).riders] == [2]


# ---------------------------------------------------------------------------
# 급부 절의 구간과 특약 안의 구분 줄
# ---------------------------------------------------------------------------

SECTIONS = [head("[갱신형]", "가. 주계약"), table(1, row("가나보험금")), head("나. 선택특약", "- (무)다라특약(갱신형)"), table(1, row("다라비")),
            head("- (무)마바특약(갱신형)"), table(1, row("마바비", "1만원")), head("주) 가나합니다.", "[비갱신형]", "※ 아래는 두 유형이 같습니다.", "가. 주계약"),
            table(2, row("가나보험금")), head("나. 선택특약", "- (무)마바특약(갱신형)"), table(2, row("마바비", "2만원"))]


def test_section_lines_set_the_form_of_every_piece_below():
    result = hk(*SECTIONS)
    assert [(r.segment, r.title) for r in result.riders] == [
        ("갱신형", "주계약"), ("갱신형", "(무)다라특약(갱신형)"), ("갱신형", "(무)마바특약(갱신형)"), ("비갱신형", "주계약"),
        ("비갱신형", "(무)마바특약(갱신형)")]
    assert [n["글"] for n in result.notes] == ["주) 가나합니다."]          # 구간 줄은 앞 특약의 풀이 문단에 들지 않는다
    # 추출 단위의 형은 종형명이 그 말로 시작하는 종형에만 이어진다
    names = ["갱신형 표준형", "비갱신형 표준형"]
    assert [RR.variants_for(p.segment, names) for p in views(result)] == [names[:1]] * 3 + [names[1:]] * 2
    assert {r.segment for r in hk(*SECTIONS, layout=replace(HEUNGKUKLIFE, section_kind=None)).riders} == {""}


def test_stage_and_form_lines_are_stacked_into_one_scope():
    def cover(n):
        return table(1, row("가나비", f"{n}만원"))
    base = head("[기준 : 특약가입금액 300만원]")
    result = hk(
        head("나. 선택특약", "- (무)가나특약", "[최초계약]", "1종(가형)"), base, cover(1), head("2종(나(다 제외))"), base, cover(2),
        head("[갱신계약]", "1종(가형)"), base, cover(3), head("주) 가나합니다."),
        head("- (무)통합다라특약", "[고급형]", "[최초계약]"), base, cover(4), head("[갱신계약]"), base, cover(5),
        head("[기준형]", "[최초계약]"), base, cover(6), head("[연간 4천만원 한도형]", "{1종}"), base, cover(7),
        head("- (무)마바특약", "- 2종(3회이상)"), base, cover(8), head("[3종(라 마)]"), base, cover(9), head("- (무)사아특약"), base, cover(10))
    assert [[c.only for c in r.covers] for r in result.riders] == [
        ["최초계약(1종[가형])", "최초계약(2종[나[다 제외]])", "갱신계약(1종[가형])"],
        ["최초계약(고급형)", "갱신계약(고급형)", "최초계약(기준형)", "유형(연간 4천만원 한도형, 1종)"], ["유형(2종[3회이상])", "유형(3종[라 마])"], [""]]
    # 뒤 단계가 적용범위의 숫자를 종 번호로 읽지 않으므로 읽을단계로 고를 수 있다
    kept, dropped, _ = RR.for_stages(views(result), ["최초계약(1종[가형])", "최초계약(고급형)", "유형(2종[3회이상])"])
    assert [[c.amount for c in p.covers] for p in kept] == [["1만원"], ["4만원"], ["8만원"], ["10만원"]] and len(dropped) == 6
    # 구분 줄은 그 특약의 주석으로도 남는다
    assert [n["글"] for n in result.notes][:5] == ["[최초계약]", "1종(가형)", base[0].text, "2종(나(다 제외))", base[0].text]
    off = hk(head("나. 선택특약", "- (무)가나특약", "[최초계약]"), base, cover(1), layout=replace(HEUNGKUKLIFE, scope_lines=()))
    assert off.riders[0].covers[0].only == ""


@pytest.mark.parametrize("line", ["1종수술 : 가나 수술 등", "- 1종(가나)의 경우 다라합니다.", "[가나 특약 부가시 유의사항]", "[기준 : 1종가입금액 30만원]"])
def test_note_and_base_lines_are_not_scope_lines(line):
    assert not any(p.match(line) for p in HEUNGKUKLIFE.scope_lines)


# ---------------------------------------------------------------------------
# 지급금액 칸과 지급사유 칸
# ---------------------------------------------------------------------------

COLS = B._Columns(0, 60, (200, 260, 320), ("하위 칸 1", "하위 칸 2"), "급부")


def test_cell_merged_across_the_period_and_amount_columns_is_kept_whole():
    t = SimpleNamespace(bbox=(0, 0, 320, 80))
    h = [hline(0, 0, 320), hline(20, 200, 320), hline(40, 0, 320), hline(80, 0, 320)]
    v = [vline(0, 0, 80), vline(60, 0, 80), vline(200, 0, 80), vline(260, 0, 20), vline(320, 0, 80)]
    text = [("가나비", 5, 15), ("가나한 때", 65, 15), ("1년", 205, 2), ("미만", 205, 11), ("50만원", 265, 5), ("※ 다만 가나는 5만원", 203, 25),
            ("다라비", 5, 55), ("다라한 때", 65, 55), ("1,000만원", 235, 55)]
    mine = [c for i, (s, x, y) in enumerate(text) for c in chars(s, x, y, 100 * i)]

    def read(layout):
        return [r.amounts for r in B._rows(t, mine, h, v, COLS, 0, 0, 1, True, False, layout)]
    assert read(HEUNGKUKLIFE) == [(("1년 미만", "50만원"), ("", "※ 다만 가나는 5만원")), (("", "1,000만원"),)]
    assert read(replace(HEUNGKUKLIFE, merged_labels=False)) != read(HEUNGKUKLIFE)


def test_cases_inside_the_reason_column_are_paired_with_the_amounts():
    t = SimpleNamespace(bbox=(0, 0, 320, 40))
    cols = B._Columns(0, 60, (260, 320), ("",), "급부")
    h = [hline(0, 0, 320), hline(20, 160, 320), hline(40, 0, 320)]
    v = [vline(x, 0, 40) for x in (0, 60, 160, 260, 320)]
    text = [("가나비", 5, 15), ("가나한 때", 65, 15), ("다라로", 165, 2), ("가나시", 165, 11), ("마바로 가나시", 165, 25), ("9만원", 265, 5),
            ("4만원", 265, 25)]
    mine = [c for i, (s, x, y) in enumerate(text) for c in chars(s, x, y, 100 * i)]
    [got] = B._rows(t, mine, h, v, cols, 0, 0, 1, True, False, HEUNGKUKLIFE)
    assert (got.reason.strip(), got.amounts) == ("가나한 때", (("다라로 가나시", "9만원"), ("마바로 가나시", "4만원")))
    [off] = B._rows(t, mine, h, v, cols, 0, 0, 1, True, False, replace(HEUNGKUKLIFE, reason_cases=False))
    assert "다라로" in off.reason


def test_table_continued_on_the_other_half_of_the_page_takes_the_columns_moved_sideways():
    v = [vline(x, 40, 100) for x in (400, 461, 599, 720)]
    t = SimpleNamespace(bbox=(400, 40, 720, 100), rows=[])
    got = B._drifted(t, v, COLS)
    assert (got.left, got.reason, got.subs[0], got.right) == (400, 461, 599, 720)
    assert B._continued(t, v, COLS) is None
    assert B._drifted(SimpleNamespace(bbox=(400, 40, 760, 100), rows=[]), v, COLS) is None        # 너비가 다른 표
    assert B._drifted(t, [vline(x, 40, 100) for x in (400, 500, 599, 720)], COLS) is None         # 지급사유 칸 자리가 다른 표
    assert B._drifted(t, v, None) is None


def page_of(table_grid, h, v, letters, monkeypatch, layout=HEUNGKUKLIFE, state=None):
    page = SimpleNamespace(chars=letters, rects=[], lines=[], width=300, height=400)
    monkeypatch.setattr(T, "_border_edges", lambda p: (h, v))
    monkeypatch.setattr(T, "_find", lambda p, hh, vv: [table_grid])
    misses = []
    return B.page_items(page, 3, layout, {} if state is None else state, misses), misses


def test_drifted_table_is_read_from_the_page(monkeypatch):
    box = (400, 40, 720, 60)
    h, v = [hline(40, 400, 720), hline(60, 400, 720)], [vline(x, 40, 60) for x in (400, 460, 600, 720)]
    letters = chars("가나비", 405, 45) + chars("가나한 때", 465, 45, 50) + chars("3만원", 640, 45, 90)
    t = grid(box, [[(400, 40, 460, 60), (460, 40, 600, 60), (600, 40, 720, 60)]])
    items, misses = page_of(t, h, v, letters, monkeypatch, state={"cols": COLS})
    assert [(r.name, r.reason.strip(), r.amounts) for r in items[0].rows] == [("가나비", "가나한 때", (("", "3만원"),))] and not misses
    items, misses = page_of(t, h, v, letters, monkeypatch, replace(HEUNGKUKLIFE, drift=False), {"cols": COLS})
    assert not any(isinstance(x, Table) for x in items) and len(misses) == 1


@pytest.mark.parametrize("labels", [("1년 미만", "1년 이후"), ("", "")])
def test_rows_of_the_detail_table_become_covers(labels, monkeypatch):
    box = (0, 0, 300, 120)
    rows = [[(0, 0, 60, 20), (60, 0, 300, 20)], [(0, 20, 60, 40), (60, 20, 300, 40)], [(0, 40, 160, 80), (160, 40, 300, 60)],
            [(160, 60, 230, 80), (230, 60, 300, 80)], [(0, 80, 160, 100), (160, 80, 230, 100), (230, 80, 300, 100)], [(0, 100, 160, 120), (160, 100, 300, 120)]]
    h = [hline(y, 0, 300) for y in (0, 20, 40, 80, 100, 120)] + [hline(60, 160, 300)]
    v = [vline(0, 0, 120), vline(300, 0, 120), vline(60, 0, 40), vline(160, 40, 120), vline(230, 60, 100)]
    text = [("급 여 명", 5, 5), ("지 급 사 유", 120, 5), ("통합가나비", 5, 25), ("가나한 때", 65, 25), ("세 부 보 장(종)", 5, 55), ("지급금액", 200, 45),
            (labels[0], 165, 65), (labels[1], 235, 65), ("1종 : 가암", 5, 85), ("5만원", 165, 85), ("9만원", 235, 85), ("2종 : 나암", 5, 105),
            ("8만원", 200, 105)]
    letters = [c for i, (s, x, y) in enumerate(text) for c in chars(s, x, y, 100 * i)]
    items, misses = page_of(grid(box, rows), h, v, letters, monkeypatch)
    result = hk(head("나. 선택특약", "- (무)통합가나특약"), *items)
    heads = labels if labels[0] else ("하위 칸 1", "하위 칸 2")
    assert [(c.name, c.reason, c.amount) for c in result.riders[0].covers] == [
        ("통합가나비 1종 : 가암", "가나한 때", f"{heads[0]}: 5만원\n{heads[1]}: 9만원"), ("통합가나비 2종 : 나암", "가나한 때", "8만원")]
    assert not misses and not result.issues
    items, misses = page_of(grid(box, rows), h, v, letters, monkeypatch, replace(HEUNGKUKLIFE, detail_heads=("", "")))
    assert not any(isinstance(x, Table) for x in items) and len(misses) == 1


def test_struck_letters_are_not_read(monkeypatch):
    letters = chars("- (무)가나비보장특약", 10, 20)
    mark = {"x0": letters[7]["x0"], "x1": letters[9]["x1"], "top": 23.8, "bottom": 24.2}            # "비보장" 위의 가로줄
    under = {"x0": 10, "x1": 100, "top": 28, "bottom": 28.4}                                          # 밑줄은 지운 표시가 아니다
    page = SimpleNamespace(chars=letters, rects=[mark, under], lines=[], width=300, height=400)
    monkeypatch.setattr(T, "_border_edges", lambda p: ([], []))
    monkeypatch.setattr(T, "_find", lambda p, h, v: [])
    assert [x.text.strip() for x in B.page_items(page, 1, HEUNGKUKLIFE, {}, [])] == ["- (무)가나특약"]
    assert [x.text.strip() for x in B.page_items(page, 1, replace(HEUNGKUKLIFE, struck=False), {}, [])] == ["- (무)가나비보장특약"]


def test_wide_row_of_the_table_is_a_note_between_the_stage_lines():
    wide = Row(1, None, "", wide="다만, 가나한 날부터 1년 미만이면 위 금액의 40%만 줍니다.")
    result = hk(head("나. 선택특약", "- (무)가나특약(갱신형)", "[최초계약]"), table(1, row("가나비"), wide), head("[갱신계약]"), table(1, row("가나비")))
    assert [n["글"] for n in result.notes] == ["[최초계약]", wide.wide, "[갱신계약]"]
    assert [c.only for c in result.riders[0].covers] == ["최초계약", "갱신계약"]


WIDE = "다만, 가나한 날부터 1년 미만에 다라 이외의 원인이면 위 금액의 40%만 줍니다."


def test_wide_cut_row_is_also_written_after_the_amounts_of_its_own_table():
    cut = Row(1, None, "", wide=WIDE)
    items = [head("나. 선택특약", "- (무)가나특약"), table(1, row("가나비", "3만원")), head("주) 1. 가나합니다.", "[기준 : 특약가입금액 1만원]"), table(1, row("다라비", "1만원")),
             table(1, row("마바비", "2만원"), cut, headless=True), head("- (무)사아특약"), table(1, row("사아비", "4만원"))]
    amounts = [[c.amount for c in r.covers] for r in hk(*items).riders]
    # 표 밖 글 없이 다음 단으로 이어진 표까지가 단서의 범위다. 풀이 문단 앞의 표와 다음 특약에는 걸리지 않는다
    assert amounts == [["3만원", f"1만원\n{WIDE}", f"2만원\n{WIDE}"], ["4만원"]]
    off = hk(*items, layout=replace(HEUNGKUKLIFE, wide_cuts=None))
    assert [[c.amount for c in r.covers] for r in off.riders] == [["3만원", "1만원", "2만원"], ["4만원"]]
    assert WIDE in [n["글"] for n in off.notes] and WIDE in [n["글"] for n in hk(*items).notes]
    plain = hk(head("나. 선택특약", "- (무)가나특약"), table(1, row("가나비"), Row(1, None, "", wide="※ 가나는 다라를 말합니다.")))
    assert plain.riders[0].covers[0].amount == "1만원"            # 감액 단서가 아닌 너비 전체 행은 주석일 뿐이다


def test_note_split_by_a_table_keeps_every_item():
    base = "[기준 : 특약가입금액 300만원]"
    items = [head("나. 선택특약", "- (무)가나특약", "- 1종(가)", base), table(1, row("가나비")), head("- 2종(나)", base, "주) 1. 가는 나를 말합니다."),
             table(2, row("다라비")), head("2. 가나보장개시일은 다음과 같습니다.", "3. 라는 마를 말합니다.", "- (무)사아특약", page=2), table(2, row("사아비"))]
    result = hk(*items)
    assert [(n["특약머리"], n["글"]) for n in result.notes if n["글"][0] not in "-["] == [
        ("(무)가나특약", "주) 1. 가는 나를 말합니다."), ("(무)가나특약", "2. 가나보장개시일은 다음과 같습니다.\n3. 라는 마를 말합니다.")]
    assert [c.only for c in result.riders[0].covers] == ["유형(1종[가])", "유형(2종[나])"]
    off = hk(*items, layout=replace(HEUNGKUKLIFE, note_resumes=None))
    assert not any("보장개시일" in n["글"] for n in off.notes)
    # 새 특약의 첫 표 앞에 나온 "주)"는 앞 특약의 풀이가 아니므로 읽지 않는다
    first = hk(head("나. 선택특약", "- (무)가나특약"), table(1, row("가나비")), head("- (무)사아특약", base, "주) 1. 바는 사입니다."), table(1, row("사아비")))
    assert [n["글"] for n in first.notes] == [base]
