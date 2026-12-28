"""롯데손해보험 추출 단위에 붙이는 기준(lotteins.py): 셀의 풀이와 지급제한 절의 목록에 적힌 면책 날수, 경과기간별 지급 비율, 한도와 지급단위.

테스트 자료는 문구의 짜임만 본떠 지어낸 것이다. 네트워크와 PDF 없이 돈다.
"""
import contextlib
import sys
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from postlife.extract import hanwhafire, heungkukfire
from postlife.extract import lotteins as LT
from postlife.extract import reader_rows as RR
from postlife.extract import tables

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_readers as C  # noqa: E402

LOTTE = tables.LOTTEINS
# 규칙(lotteins._CELL_START, _LIST_START)이 받는 두 표기. 뜻은 같고 낱말 사이의 말이 다르다
FROM = "계약일의 첫날로부터 그 날 포함해 90일이 지난 날 다음날에 시작"
AGAIN = "계약일 첫날부터 그날을 포함하여 90일 지난 날의 다음날에 시작"
WHOLE, PART = f"※ 보장은 {FROM}", f"※ 단, 가암에 대한 보장은 {AGAIN}(갱신한 계약은 갱신한 날부터)."
MARKED = "∎ 경과기간 1년 미만에 가나한 때\n⦁ 받는 금액 : 보험가입금액의 50%\n∎ 경과기간 1년 이후에 가나한 때\n⦁ 받는 금액 : 보험가입금액의 100%"
COLUMNS = "· 기간: 1년미만 / 1년이상\n· 금액: 보험가입금액의 50% / 보험가입금액의 100%"
THREE = "· 기간: 90일 미만 / 90일부터 180일 미만 / 180일부터 1년 미만 / 1년 이상\n· 금액: " + " / ".join(f"보험가입금액의 {n}%" for n in (5, 30, 50, 100))
ITEMS = "· 기간: 1년미만 / 1년이상\n· 가암: 보험가입금액의 50% / 보험가입금액의 100%\n· 나암: 보험가입금액의 10% / 보험가입금액의 20%"
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}]
HALF_PAID = [{**HALF[0], "값기준": "보험금"}]
ONCE = [{"앞말": "없음", "수": 1, "단위": "회"}]


def piece(*reasons, title="가나진단비(간편형Ⅱ)", names=None, listed=0, layout=LOTTE):
    covers = tuple(RR.CoverView(f"R001-{j}", name, reason, "", 60) for j, (name, reason) in enumerate(zip(names or [title] * len(reasons), reasons), 1))
    made = RR.PieceView(1, title, (), "특별약관", "", 60, 60, covers)
    pages = {136: tables.NotedPage.of("", (), [(RR._squash(title), listed)], ())} if listed else {}
    [out] = C.with_layout([made], layout, pages)
    return out


def checks(p, **values):
    v = {**RR.DEFAULTS, "번호": p.covers[0].number, "쪽": 60, "꼴": RR.RATIO, "지급률": 100, **values}
    return RR.machine_checks(p.covers[0], v, p)


def clean(p, **values):
    return checks(p, **values) == ([], [])


# ---------------------------------------------------------------------------
# 회사 형식에서만 붙인다
# ---------------------------------------------------------------------------

def test_rules_are_attached_only_to_this_company():
    assert isinstance(piece("가나").house, LT.LotteRules)
    # 흥국화재와 한화손해보험 형식에는 그 회사의 기준(heungkukfire.HouseRules, hanwhafire.HouseRules)이 붙는다
    others = [*(x for x in tables.LAYOUTS.values() if x not in (LOTTE, tables.HEUNGKUKFIRE, tables.HANWHAFIRE)), None]
    assert all(piece("가나", layout=x).house is None for x in others)
    assert isinstance(piece("가나", layout=tables.HEUNGKUKFIRE).house, heungkukfire.HouseRules)
    assert isinstance(piece("가나", layout=tables.HANWHAFIRE).house, hanwhafire.HouseRules)
    assert piece("가나", listed=90).guide_days == 90 and piece("가나", listed=90).house.listed == 90


# ---------------------------------------------------------------------------
# 면책 날수
# ---------------------------------------------------------------------------

def test_days_come_from_the_note_line_of_the_cell():
    p = piece(f"가암으로 진단확정된 때 보험가입금액 지급\n{WHOLE}")
    assert clean(p, 면책일수=90, 보장개시일="보장개시일") and clean(p, 면책일수=90)
    assert "숫자없음: 면책일수 180" in checks(p, 면책일수=180, 보장개시일="보장개시일")[0][0]
    assert checks(p, 면책일수=90, 보장개시일="가암보장개시일")[0] == ["낱말없음: 보장개시일"]
    assert "면책일수가 0 (90일)" in checks(p)[1][0]
    assert "면책예외가 있는데" in checks(p, 면책일수=90, 주의=["면책예외"])[1][0]
    assert clean(piece(f"가암으로 진단확정된 때 보험가입금액 지급\n※ 단, 보장은 {AGAIN}"), 면책일수=90)


def test_days_over_three_years_are_out_of_range_even_when_written():
    cell = "가암으로 진단확정된 때 보험가입금액 지급\n" + WHOLE
    assert clean(piece(cell.replace("90일", "3년")), 면책일수=1095)
    assert checks(piece(cell.replace("90일", "4년")), 면책일수=1460)[0] == ["범위: 면책일수 1460"]
    assert clean(piece(cell.replace("90일", "1095일")), 면책일수=1095)
    assert checks(piece(cell.replace("90일", "1096일")), 면책일수=1096)[0] == ["범위: 면책일수 1096"]


def test_a_note_on_some_targets_needs_the_exception_notice():
    p = piece(f"가암이나 나암으로 치료받은 때 보험가입금액 지급\n{PART}", title="항암가나치료비")
    assert clean(p, 면책일수=90, 주의=["면책예외"]) and "면책예외가 없음" in checks(p, 면책일수=90)[1][0]
    whole = piece(f"가암으로 치료받은 때 보험가입금액 지급\n{PART}", title="가암 치료비")         # 대상이 특약 이름이면 특약 전체다
    assert clean(whole, 면책일수=90) and LT.cell_start(PART, "가암 치료비") == (90, False)


def test_other_numbers_of_the_cell_are_not_days():
    p = piece(f"입원한 날마다 1일당 아래 금액을 준다 (입원 한 번에 180일 한도)\n{THREE}")
    for days in (90, 180, 365):
        assert any("숫자없음: 면책일수" in x for x in checks(p, 면책일수=days, 지급단위="1일당")[0])
    two = piece(f"가나\n{WHOLE}\n{WHOLE.replace('90일', '30일')}")                                  # 날수가 둘이면 어느 쪽도 받지 않는다
    assert checks(two, 면책일수=90)[0] and checks(two, 면책일수=30)[0] and "면책일수가 0" in checks(two)[1][0]


def test_days_of_the_list_count_only_when_the_cell_has_none():
    reason = "가암으로 진단확정된 때 보험가입금액 지급"
    assert clean(piece(reason, listed=90), 면책일수=90, 보장개시일="보장개시일", 면책근거쪽=136)
    assert "면책일수가 0 (90일)" in checks(piece(reason, listed=90))[1][0]
    assert "날수가 없음" in checks(piece(reason), 면책일수=90, 면책근거쪽=136)[0][0]
    assert clean(piece(f"{reason}\n{WHOLE.replace('90일', '30일')}", listed=90), 면책일수=30)


def test_a_start_day_without_days_is_shown_and_an_unknown_is_accepted():
    p = piece("보장개시일 이후에 가암으로 진단확정된 때 보험가입금액 지급")
    assert "날수가 없고 면책일수가 0" in checks(p)[1][0]
    assert clean(p, 모름=[{"칸": "면책일수", "이유": "날수가 적혀 있지 않음"}])


def test_listed_names_in_two_columns_take_the_days_of_the_paragraph_below():
    days = "계약(부활(효력회복))일 첫날로부터 그 날 포함해 {}일이 지난 날 다음날에 회사의 보장이 개시함."
    first = "계약일 첫날부터 그날을 포함하여 {}일 지난 날 다음날에 회사의 보장이 개시함."
    found = LT.listed_starts([
        (5, ["머리글입니다.", "∙ 가나진단비(간편형Ⅱ)", "특별약관", "(비갱신형/갱신형)", "∙ 다라치료비 특별약관(갱신형)"], ["∙ 마바입원비(1일-", "90일) 특별약", "관", "무배당 쪽 아래 글 5"]),
        (5, ["보장개시일", "가암에 의한 회사의 보장은 " + first.format(90), "나암은 처음부터 보장함."], []),
        (5, ["∙ 사아수술비 특별약관"], []),
        (6, ["∙ 자차수술비 특별약관"], ["∙ 이름만 적힌 줄"]),
        (6, ["보장개시일", days.format(30)], []),
        (6, ["∙ 카타진단비 특별약관"], ["∙ 파하진단비 특별약관"]),
        (7, ["보장개시일", "날수는 다른 문서에 있음."], []),
        (7, ["보장개시일", days.format(60)], [])])
    assert found == [("가나진단비(간편형Ⅱ)", 90, 5), ("가나진단비(간편형Ⅱ)(갱신형)", 90, 5), ("다라치료비(갱신형)", 90, 5), ("마바입원비(1일-90일)", 90, 5),
                     ("사아수술비", 30, 6), ("자차수술비", 30, 6)]                                # 날수를 읽지 못한 문단의 이름은 다음 문단에 넘기지 않는다


def test_list_days_go_to_the_page_only_for_known_names_with_one_day(monkeypatch):
    monkeypatch.setattr(LT, "_columns", lambda pdf, pages: [])
    monkeypatch.setattr(LT, "listed_starts", lambda _: [("가나", 90, 6), ("다라", 90, 6), ("다라", 30, 7), ("모르는특약", 90, 6)])
    pages = LT.with_start_lists("가짜.pdf", {6: "여섯", 7: "일곱"}, ["가 나", "다라"], LOTTE)
    assert pages[6].riders == (("가나", 90),) and pages[7].riders == () and pages[6].startswith("여섯")
    assert LT.with_start_lists(None, {6: "여섯"}, ["가나"], LOTTE) == {6: "여섯"}
    assert LT.with_start_lists("가짜.pdf", {6: "여섯"}, ["가나"], tables.DBINS) == {6: "여섯"}


NOTES = f"주) A : 회사의 보장은 {AGAIN}\nB : 회사의 보장은 계약일 첫날에 시작"
HEADS = ["특별약관", None, "회사의 보장 시기(始期)"]
NEW, AGAIN_B = ["최초계약", "A"], [None, "갱신후계약", "B"]


def test_the_timing_table_gives_days_only_to_names_without_targets():
    rows = [HEADS, ["∙ 가나진단비(간편형Ⅱ)\n∙ 다라치료비(연간1회한,\n진단후10년)(간편형Ⅱ)", None, "A"],
            ["∙ 마바수술비(간편형Ⅱ)(갱신형)", *NEW], AGAIN_B,
            ["∙ 사아치료비(간편형Ⅱ)", None, "가암 A\n나암\nB\n다암"],                              # 대상마다 시작하는 때가 다르다
            ["∙ 자차치료비(간편형Ⅱ)(갱신형)", "최초계약", "가암 A\n나암\nB"], AGAIN_B,
            ["∙ 카타진단비(간편형Ⅱ)", None, "B"],                                                     # 계약일부터 보장한다
            ["∙ 파하진단비(간편형Ⅱ)", None, "C"],                                                     # 뜻을 풀지 않은 기호
            ["∙ 거너수술비(간편형Ⅱ)(갱신형)", *NEW], [None, "갱신후계약", "A"]]                       # 갱신후계약도 늦게 시작한다
    assert LT.guided_starts([(3, rows)], {3: NOTES}) == [
        ("가나진단비(간편형Ⅱ)", 90, 3), ("다라치료비(연간1회한,진단후10년)(간편형Ⅱ)", 90, 3), ("마바수술비(간편형Ⅱ)(갱신형)", 90, 3)]


def test_the_timing_table_drops_names_it_cannot_settle():
    one = [HEADS, ["∙ 가나진단비\n∙ 다라진단비", None, "A"], ["∙ 가나진단비", None, "가암 A\n나암 B"]]      # 한 이름이 두 칸에 있고 하나는 대상을 나눈다
    assert LT.guided_starts([(3, one)], {3: NOTES}) == [("다라진단비", 90, 3)]
    # 이름이 쪽을 넘어 이어지면 앞 토막과 뒤 토막을 모두 버린다. 기호의 뜻은 다른 쪽에 있어도 된다
    cut = [(3, [HEADS, ["∙ 가나진단비\n∙ 다라진단비", None, "A"]]), (4, [HEADS, ["(갱신형)\n∙ 마바진단비", None, "A"]])]
    assert LT.guided_starts(cut, {3: "", 4: NOTES}) == [("가나진단비", 90, 3), ("마바진단비", 90, 4)]
    assert LT.guided_starts(cut, {3: NOTES.replace("90일", "30일"), 4: NOTES}) == [] == LT.guided_starts(cut, {3: "", 4: ""})


def test_the_timing_table_is_read_only_for_names_missing_from_the_list(monkeypatch):
    monkeypatch.setattr(LT, "_columns", lambda pdf, pages: [])
    monkeypatch.setattr(LT, "listed_starts", lambda _: [("가나", 90, 6), ("다라", 90, 6), ("다라", 30, 7)])
    table = SimpleNamespace(extract=lambda: [HEADS, ["∙ 가 나\n∙ 다라\n∙ 마 바\n∙ 모르는특약", None, "A"]])
    other = SimpleNamespace(extract=lambda: [["특별약관", "감액"], ["∙ 사아", "A"]])
    opened = SimpleNamespace(pages=[None, SimpleNamespace(find_tables=lambda: [other, table])])
    monkeypatch.setattr(tables, "_open", lambda _: contextlib.nullcontext(opened))
    pages = {2: f"특별약관 회사의 보장 시기(始期)\n{NOTES}", 6: "여섯", 7: "일곱"}
    out = LT.with_start_lists("가짜.pdf", pages, ["가 나", "다라", "마바", "사아"], LOTTE)
    # 목록에 있는 이름은 표에서 읽지 않는다. 목록의 날수가 갈려 정하지 못한 이름도 같다
    assert out[2].riders == (("마바", 90),) and out[6].riders == (("가나", 90),)
    reason = "보장개시일 이후에 가암으로 진단확정된 때 보험가입금액 지급"
    [p] = C.with_layout([RR.PieceView(1, "마바", (), "특별약관", "", 60, 60, (RR.CoverView("R001-1", "마바", reason, "", 60),))], LOTTE, out)
    assert clean(p, 면책일수=90, 보장개시일="보장개시일", 면책근거쪽=2) and checks(p, 면책일수=180)[0]
    [q] = C.with_layout([RR.PieceView(1, "마바(갱신형)", (), "특별약관", "", 60, 60, (RR.CoverView("R001-1", "마바(갱신형)", reason, "", 60),))], LOTTE, out)
    assert "날수가 없음" in checks(q, 면책일수=90, 면책근거쪽=2)[0][0]                                 # 이름이 다르면 그 날수를 받지 않는다


class FakePage:
    """글자 줄 [(x, y, 글)]만 가진 쪽. 너비 200, 높이 100이고 crop은 그 상자 안에서 시작하는 줄만 남긴다."""

    def __init__(self, lines, boxes=(), bbox=(0, 0, 200, 100)):
        self.lines, self.boxes, self.bbox = lines, boxes, bbox
        self.chars = [{"text": word[0], "x0": x} for x, _, word in lines]

    def crop(self, box):
        return FakePage([w for w in self.lines if box[0] <= w[0] < box[2] and box[1] <= w[1] < box[3]], bbox=box)

    def extract_text(self):
        return "\n".join(word for *_, word in sorted(self.lines, key=lambda w: w[1]))

    def find_tables(self):
        return [SimpleNamespace(bbox=b) for b in self.boxes]


def test_the_list_is_cut_at_the_start_day_boxes_and_the_gap_of_the_two_columns(monkeypatch):
    first = FakePage([(5, 5, "보험금 지급제한 사항"), (5, 20, "∙ 가나 특별약관"), (110, 20, "∙ 다라 특별약관"),
                      (5, 50, "보장개시일"), (5, 55, "가나다"), (110, 80, "∙ 마바 특별약관")], [(0, 45, 200, 65)])
    second = FakePage([(5, 10, "∙ 사아 특별약관"), (5, 40, "보장개시일 라마바")], [(0, 35, 200, 60)])
    pages = [FakePage([(5, 5, "보장개시일 앞 절")]), first, second, FakePage([(5, 5, "다음 절")])]
    monkeypatch.setattr(tables, "_open", lambda _: contextlib.nullcontext(SimpleNamespace(pages=pages)))
    texts = {n: p.extract_text() for n, p in enumerate(pages, 1)}
    found = LT._columns("가짜.pdf", texts)
    assert [x for x in found if x[1:] not in (([], []), ([""], [""]))] == [
        (2, ["보험금 지급제한 사항", "∙ 가나 특별약관"], ["∙ 다라 특별약관"]), (2, ["보장개시일", "가나다"], []), (2, [""], ["∙ 마바 특별약관"]),
        (3, ["∙ 사아 특별약관"], [""]), (3, ["보장개시일 라마바"], [])]
    assert LT._columns("가짜.pdf", {1: "보장개시일 앞 절"}) == []


class LetterPage(FakePage):
    """글자마다 자리가 있는 쪽(글자 너비 10). crop은 상자 안에 든 글자만 남겨, 단의 경계가 이름을 자르면 글이 갈린다."""

    def __init__(self, lines, boxes=(), bbox=(0, 0, 200, 100)):
        super().__init__([(x + 10 * i, y, ch) for x, y, word in lines for i, ch in enumerate(word)], boxes, bbox)

    def crop(self, box):
        kept = [w for w in self.lines if box[0] <= w[0] < box[2] and box[1] <= w[1] < box[3]]
        return LetterPage(kept, bbox=box)

    def extract_text(self):
        rows = {}
        for x, y, ch in sorted(self.lines):
            rows[y] = rows.get(y, "") + ch
        return "\n".join(rows[y] for y in sorted(rows))


def cut_into_columns(monkeypatch, *lines):
    made = LetterPage([(0, 5, "보험금 지급제한 사항"), *lines, (0, 80, "보장개시일")], [(0, 75, 200, 95)])
    monkeypatch.setattr(tables, "_open", lambda _: contextlib.nullcontext(SimpleNamespace(pages=[made])))
    return LT._columns("가짜.pdf", {1: made.extract_text()})[0]


def test_the_border_of_the_two_columns_is_the_first_mark_of_the_right_column(monkeypatch):
    # 왼쪽 이름이 쪽의 가운데(100)를 넘어 119에서 끝나고 오른쪽 단은 120에서 시작한다
    _, left, right = cut_into_columns(monkeypatch, (0, 30, "∙가나다라마바사아자차카"), (120, 30, "∙타파하"), (130, 45, "이어짐"), (0, 60, "∙거너"), (120, 60, "∙더러"))
    assert left == ["보험금 지급제한 사항", "∙가나다라마바사아자차카", "∙거너"] and right == ["∙타파하", "이어짐", "∙더러"]
    # 오른쪽 단이 가운데보다 조금 왼쪽(85)에서 시작해도 그 표시가 경계다
    _, left, right = cut_into_columns(monkeypatch, (0, 30, "∙가나다라마바사"), (85, 30, "∙타파하"))
    assert left[1:] == ["∙가나다라마바사"] and right[-1] == "∙타파하" and not any("∙타" in x for x in left)
    # 오른쪽 단에 이름이 없으면 가운데에서 나눈다. 왼쪽 단 안쪽의 표시(60)는 경계로 보지 않는다
    _, left, right = cut_into_columns(monkeypatch, (0, 30, "∙가나"), (60, 45, "∙다라"))
    assert left[1:] == ["∙가나", "∙다라"] and not any("∙" in x for x in right)


# ---------------------------------------------------------------------------
# 경과기간별 지급 비율
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, periods, rows, money", [
    (MARKED, ((1, "년"),), (("", (50, 100)),), False),
    (COLUMNS, ((1, "년"),), (("금액", (50, 100)),), False),
    (THREE, ((90, "일"), (180, "일"), (1, "년")), (("금액", (5, 30, 50, 100)),), False),
    ("· 계약: 최초계약 / 갱신후계약\n· 기간: 180일 미만 / 1년미만 / 1년이상 / 갱신후계약\n· 가: 25% 50% 100% 100%", ((180, "일"), (1, "년")), (("가", (25, 50, 100)),), False),
    ("∎ 1년 미만\n· 구분: 지급금액\n· 가암: 50%\n· 나암: 10%\n∎ 1년 이후\n· 구분: 지급금액\n· 가암: 100%\n· 나암: 20%", ((1, "년"),), (("가암", (50, 100)), ("나암", (10, 20))), False),
    ("· 구분: 지급금액\n· 9만원미만: 50%\n· 9만원이상: 100%", (), (("9만원미만", (50,)), ("9만원이상", (100,))), False),
    ("· 항목: 1년미만 / 1년이상\n· 가: 연간 1회한 3만5천원 7만원\n· 나: 수술 1회당 600만원 1,200만원", ((1, "년"),), (("가", (3.5, 7)), ("나", (600, 1200))), True),
    ("주1) 1년 미만인지는 입원하고 181일째 되는 날로 센다\n※ 1년 미만이라도 줄이지 않음", (), (), False),
])
def test_periods_and_rates_are_read_from_the_cell(text, periods, rows, money):
    assert LT.paid_in(text) == LT.Paid(periods, rows, money)


@pytest.mark.parametrize("text", [MARKED, COLUMNS])
def test_cuts_must_match_the_periods_and_rates_of_the_cell(text):
    p = piece(f"가나로 진단되면 아래 금액을 준다 (1회한)\n{text}")
    assert clean(p, 감액=HALF, 한도=ONCE) and clean(p, 감액=HALF_PAID, 한도=ONCE)
    assert any("감액 구간이 내용 셀의 구간" in x for x in checks(p, 한도=ONCE)[1])
    assert any("비율이 내용 셀의 그 구간과 다름" in x for x in checks(p, 감액=[{**HALF[0], "값": 100}], 한도=ONCE)[1])
    assert any("한도" in x for x in checks(p, 감액=HALF)[1])


def test_two_periods_are_both_needed_and_three_do_not_fit():
    two = piece("아래 금액 지급\n· 기간: 90일 미만 / 90일부터 1년 미만 / 1년이상\n· 금액: 보험가입금액의 5% / 보험가입금액의 50% / 보험가입금액의 100%")
    both = [{"기간": 90, "단위": "일", "값": 5, "값기준": "가입금액"}, *HALF]
    assert clean(two, 감액=both) and checks(two, 감액=HALF)[1]
    assert checks(two, 감액=[{**both[0], "값": 50}, {**HALF[0], "값": 50}])[1]
    three = piece(f"아래 금액 지급\n{THREE}")
    unknown = [{"칸": "감액", "이유": "구간이 셋"}]
    row = {"꼴": RR.NO_ROW, "행없음사유": "경과기간별지급률", "지급률": None}
    assert clean(three, **row, 모름=unknown)
    for values in ({"감액": both}, {"모름": unknown}, {**row, "감액": [{**x, "값기준": "보험금"} for x in both]}, row):
        assert checks(three, **values)[1]


def test_lines_with_different_rates_do_not_fit_one_rate():
    p = piece(f"가암이나 나암인 때 아래 금액 지급 (1회한)\n{ITEMS}")
    row = {"꼴": RR.NO_ROW, "행없음사유": "항목별금액표", "지급률": None, "감액": HALF_PAID}
    assert clean(p, **row, 한도=ONCE) and any("20%" in x for x in checks(p, 감액=HALF, 한도=ONCE)[1])
    assert any("줄 전체에 걸리는 한도" in x for x in checks(p, **row)[1])
    same = piece("가암이나 나암인 때 아래 금액 지급\n· 기간: 1년미만 / 1년이상\n· 가암: 보험가입금액의 50% / 보험가입금액의 100%\n· 나암: 보험가입금액의 50% / 보험가입금액의 100%")
    assert any("줄이 나뉜 금액표" in x for x in checks(same, 감액=HALF)[1])
    kinds = piece("수술 1회당 각 보장의 보험가입금액을 준다")
    assert any("종마다 가입금액" in x for x in checks(kinds, 지급단위="1회당")[1])


def test_the_paid_ratio_of_a_money_table_needs_every_line():
    table = "· 항목: 1년미만 / 1년이상\n· 가: 연간 1회한 3만5천원 7만원\n· 나: 수술 1회당 600만원 {}만원"
    row = {"꼴": RR.NO_ROW, "행없음사유": "가입금액구간별금액표", "지급률": None, "감액": HALF_PAID}
    assert clean(piece("아래 금액 지급\n" + table.format("1,200")), **row)
    assert checks(piece("아래 금액 지급\n" + table.format("2,400")), **row)[0] == ["숫자없음: 감액 값 50%"]


# ---------------------------------------------------------------------------
# 한도, 지급단위, 지급률
# ---------------------------------------------------------------------------

def test_each_time_surgery_does_not_take_the_yearly_limit_of_the_other_treatments():
    said = "가나치료마다 아래 금액을 준다 (각각 연간 1회한, 수술은 수술1회당)\n" + COLUMNS
    p = piece(said, said, title="가나돌봄비(연간1회한,수술매회)", names=["수술(매회)", "약물치료(연간1회한)"])
    assert clean(p, 감액=HALF, 지급단위="1회당") and any("지급단위가 비어" in x for x in RR.machine_checks(
        replace(p.covers[0], reason="수술1회당 보험가입금액을 준다"), {**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100}, p)[1])
    other = {**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100, "감액": HALF}
    yearly = [{"앞말": "연간", "수": 1, "단위": "회"}]
    assert RR.machine_checks(p.covers[1], {**other, "한도": yearly}, p) == ([], []) and RR.machine_checks(p.covers[1], other, p)[1]
    assert RR.unit_phrase("1회당", p.covers[0], p) == "수술1회당" and RR.limit_phrase(yearly[0], p.covers[1], p) == "각각 연간 1회한"
    other_words = piece("가나치료마다 아래 금액을 준다 (치료마다 연간 1회한. 단, 수술은 1회당 따로)\n" + COLUMNS, title="가나돌봄비(연간1회한,수술매회)", names=["수술(매회)"])
    assert clean(other_words, 감액=HALF, 지급단위="1회당")


@pytest.mark.parametrize("text, days, phrase", [
    ("(1회 입원당 151일이상 155일 한도)", 155, "1회 입원당 151일이상 155일 한도"),
    ("(1회 간병인사용 수술입원당 70일 한도)", 70, "1회 간병인사용 수술입원당 70일 한도"),
])
def test_limits_per_stay_in_the_words_of_this_company(text, days, phrase):
    p = piece(f"입원 1일당 보험가입금액을 준다 {text}")
    limit = {"앞말": "1회입원당", "수": days, "단위": "일"}
    assert RR.limit_phrase(limit, p.covers[0], p) == phrase and clean(p, 지급단위="1일당", 한도=[limit])
    assert (checks(p, 지급단위="1일당", 한도=[{**limit, "수": 151}])[1] != []) is ("151" in text)       # 보장을 시작하는 날수는 한도가 아니다
    assert RR.limit_phrase(limit, p.covers[0], replace(p, house=None)) is None


def test_disability_rates_multiplied_to_the_sum():
    said = "가나한 장해지급률이 있을 때 장해분류표가 정한 지급률을 보험가입금액에 곱한 금액 지급"
    p = piece(said)
    assert clean(piece(f"가나한 장해지급률이 있을 때 장해분류표의 지급률을 아래에 정한 금액에 곱해 지급\n{COLUMNS}"), 지급률곱=True, 감액=HALF)
    assert clean(p, 지급률곱=True) and RR.times_phrase(p.covers[0], p) == "× 장해지급률"
    assert checks(piece("장해를 입은 때 보험가입금액 지급"), 지급률곱=True)[0] == ["구절없음: 지급률곱"]
    assert RR.times_phrase(p.covers[0], replace(p, house=None)) is None
    assert "지급률곱이 false" in checks(p)[1][0]


def test_a_benefit_that_fits_one_rate_is_not_a_table():
    row = {"꼴": RR.NO_ROW, "행없음사유": "항목별금액표", "지급률": None}
    plain, table = "보험가입금액을 지급한다", f"아래 금액 지급\n{COLUMNS}"
    assert "행없음으로 적음" in checks(piece(plain), **row)[1][0] and "행없음으로 적음" in checks(piece(table), **row, 감액=HALF_PAID)[1][0]
    for said in ("각 보장의 보험가입금액 지급", f"아래 금액 지급\n{ITEMS}", f"아래 금액 지급\n{ITEMS.replace('10%', '50%').replace('20%', '100%')}", "아래 금액 지급\n· 비용: 500만원 한도"):
        assert not any("행없음으로 적음" in x for x in checks(piece(said), **row, 감액=HALF_PAID if "미만" in said else [])[1])


def test_a_limit_over_the_whole_money_table_is_not_left_out():
    table = "\n< 보험가입금액 3,000만원 >\n· 항목: 1년미만 / 1년이상\n· 가: 연간 1회한 6만원 12만원\n· (1일 1회한)"
    row = {"꼴": RR.NO_ROW, "행없음사유": "가입금액구간별금액표", "지급률": None, "감액": HALF_PAID}
    yearly = [{"앞말": "연간", "수": 1, "단위": "회"}]
    whole = piece("아래 금액을 준다 (연간1회한)" + table)
    assert clean(whole, **row, 한도=yearly) and "한도가 비어 있음" in checks(whole, **row)[1][0]
    assert clean(piece("아래 금액 지급" + table), **row)                                           # 항목의 횟수는 줄 전체의 한도가 아니다


@pytest.mark.parametrize("said, word", [("최초 1회에 한하여 보험가입금액을 준다", "최초"), ("보험가입금액을 준다 (각각 연간 1회한)", "연간"), ("연간1회에 한하여 보험가입금액을 준다", "연간")])
def test_the_word_before_the_limit_follows_the_cell(said, word):
    assert clean(piece(said), 한도=[{**ONCE[0], "앞말": word}]) and any("앞말" in x for x in checks(piece(said), 한도=ONCE)[1])
    assert clean(piece("가나인 때 보험가입금액을 준다 (1회한)\n다라인 때도 준다 (연간1회한)"), 한도=ONCE)     # 두 횟수가 함께 적힌 칸은 가리지 않는다


@pytest.mark.parametrize("said, unit, wrong", [("입원 1일당 보험가입금액을 준다", "1일당", "1회당"), ("사고1회당 보험가입금액을 준다", "1사고당", "1회당"),
                                               ("수술1회당 보험가입금액을 준다", "1회당", "1일당")])
def test_the_unit_follows_the_cell(said, unit, wrong):
    assert clean(piece(said), 지급단위=unit) and any("단위" in x for x in checks(piece(said), 지급단위=wrong)[1])


def test_yearly_benefits_within_years_after_the_diagnosis_need_both_notices():
    p = piece(f"가나로 치료받으면 아래 금액을 준다(진단 후 최대 7년간, 연간 1회한)\n{COLUMNS}")
    values = {"감액": HALF, "한도": [{"앞말": "연간", "수": 1, "단위": "회"}]}
    assert clean(p, **values, 주의=["지급기간중감액", "그밖"])
    for notices in ([], ["그밖"], ["지급기간중감액"]):
        assert "진단 뒤 정한 햇수" in checks(p, **values, 주의=notices)[1][0]


def test_the_line_whose_two_tables_disagree_needs_a_notice():
    """급부 표와 문답 표의 감액이 서로 다른 세부보장 하나(심사유형마다 한 줄)에만 주의의 그밖을 요구한다."""
    [(title, cover)] = LT._DISPUTED.items()
    said = f"가나하면 아래 금액을 준다 (연간1회한)\n{COLUMNS}"
    values = {"감액": HALF, "한도": [{"앞말": "연간", "수": 1, "단위": "회"}]}
    p = piece(said, said, title=title, names=[cover, cover])
    assert checks(p, **values)[1] == ["급부 표와 문답 표의 감액이 서로 다른 줄인데 주의에 그밖이 없음"] == checks(p, **values, 주의=["지급기간중감액"])[1]
    assert clean(p, **values, 주의=["그밖"]) and clean(p, **values, 모름=[{"칸": "주의", "이유": "두 표가 다름"}])
    assert RR.needs_review({"주의": ["그밖"]})                                                     # 그밖이 있으면 자동 확정되지 않는다
    assert clean(piece(said, title=title, names=["다른 세부보장"]), **values) and clean(piece(said, title="다른 특약", names=[cover]), **values)
