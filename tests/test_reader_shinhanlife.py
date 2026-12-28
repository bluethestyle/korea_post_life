"""신한라이프 추출 단위의 기계 검사 규칙(shinhanlife.py, nhlife.with_starts, reader_rows.py)과 주계약 가입조건 검사(reader_conditions.py).

특약과 담보 이름, 문구, 비율, 기간은 지어낸 것이다. 면책 날수 규칙(shinhanlife._START)이 글자 그대로 찾는 어구(FROM, FIRST)만 원문과 같다.
"""
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
from postlife.extract import blocks as B  # noqa: E402
from postlife.extract import nhlife as N  # noqa: E402
from postlife.extract import reader_conditions as RC  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import shinhanlife as SH  # noqa: E402

SHIN = B.SHINHANLIFE
OFF = replace(SHIN, start_names=False)
FROM = "계약일[부활(효력회복)일]부터 그날을 포함하여"
FIRST = "최초계약의 계약일부터 그날을 포함하여"
NOTE = (f"주) 1. “가나보장개시일”은 {FROM} 77일이 지난날의 다음 날로 봅니다.\n"
        f"2. “다라보장개시일”은 {FIRST} 3년이 지난날의 다음 날로 보며 이어 쓰는 계약은 이은 날로 봅니다. "
        "다만, 되살린 계약은 부활일부터 그날을 포함하여 30일이 지난날의 다음 날로 봅니다.")
RATE = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "가입금액비율", "지급률": 100}
NONE = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "행없음", "행없음사유": "항목별금액표"}
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]


def piece(reason="가나로 진단된 때", amount="특약보험가입금액의 100%", notes=(), name="가나급여금", title="가나특약", only=""):
    c = RR.CoverView("R001-1", name, reason, amount, 1, only)
    return RR.PieceView(1, title, (), "선택특약", "", 1, 1, (c,), tuple(notes))


def checks(p, layout=SHIN, base=RATE, **values):
    [p] = N.with_starts([p], layout)
    problems, marks = RR.machine_checks(p.covers[0], {**base, **values}, p)
    return problems + marks


# ---------------------------------------------------------------------------
# 면책 날수
# ---------------------------------------------------------------------------

def test_starts_are_read_in_every_notation_of_this_company():
    assert SH.defined_starts([NOTE]) == (("가나보장개시일", 77), ("다라보장개시일", 1095))
    for text, found in (
            (f"3. “가나” 및 “다라 마바” 보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다.", ("가나 및 다라 마바 보장개시일", 77)),
            ("3. 마바형 계약의 가나보장개시일이란 계약일부터 그날을 포함하여 77일이 지난날의 다음 날로 봅니다.", ("가나보장개시일", 77)),
            (f"※ 가나보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다.", ("가나보장개시일", 77)),
            ("2. 이 특약의 “가나[다]라마보장개시일”이란 보험계약일부터 그 날을 포함하여 77일이 되는 날의 다음날로 봅니다.",
             ("가나[다]라마보장개시일", 77)),
            (f"3. “가나보장개시일”은 {FROM} 3년이 지난 날의 다음날로 봅니다.", ("가나보장개시일", 1095))):
        assert SH.defined_starts([text]) == (found,), text


@pytest.mark.parametrize("text", [
    "마바형 계약의 가나보장개시일은 마바형 계약의 전환일로 봅니다.",
    "“가나보장개시일”은 부활일부터 그날을 포함하여 77일이 지난날의 다음 날로 봅니다.",
    f"이 특약의 보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다.",
    f"가나의 보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다.",
    f"가나의보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다.",
    "가나상태의 진단일부터 77일이 지난 이후에 최종 진단되지 않은 경우에는 주지 않습니다.",
    f"“가나보장개시일”은 {FROM} 77일이 지난날의 다음 날로 봅니다.\n“가나보장개시일”은 {FROM} 30일이 지난날의 다음 날로 봅니다."])
def test_other_sentences_do_not_define_a_start(text):
    assert SH.defined_starts([text]) == ()


def test_only_this_layout_uses_these_rules():
    p = piece(notes=[NOTE])
    for layout in (OFF, B.KYOBO, B.SAMSUNGLIFE, None):
        assert N.with_starts([p], layout) == [p]
    [nh], [mine] = N.with_starts([p], B.NHLIFE), N.with_starts([p], SHIN)
    assert not nh.shinhan and len(nh.starts) == 1 and mine.shinhan and len(mine.starts) == 2      # NH농협생명 규칙은 이 회사 표기를 다 읽지 못한다
    assert RR.cover_fingerprint(mine, mine.covers[0]) == RR.cover_fingerprint(p, p.covers[0])
    assert C.with_layout([p], SHIN) == [mine]                          # 교차 검증과 적재가 같은 함수를 쓴다


def test_days_of_the_same_rider_do_not_pass_for_a_cover_with_an_unnamed_start():
    """한 특약의 소액 대상 세부보장은 이름 없는 보장개시일(계약일)을 쓴다. 기본 검사는 같은 특약의 풀이에 있는 77일을 근거로 받는다."""
    p = piece("보장개시일 이후에 마바로 진단된 때", notes=[NOTE])
    assert checks(p) == []
    for name in ("", "보장개시일", "가나보장개시일"):
        assert checks(p, 면책일수=77, 보장개시일=name), name
    assert checks(p, OFF, 면책일수=77, 보장개시일="보장개시일") == []         # 규칙을 끄면 통과한다


def test_the_named_start_and_its_days_must_match():
    p = piece("보장개시일(“가나”의 경우 가나보장개시일) 이후에 가나 또는 마바로 진단된 때", notes=[NOTE])
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") == []
    for bad in ({"면책일수": 1095, "보장개시일": "가나보장개시일"}, {"면책일수": 1095, "보장개시일": "다라보장개시일"},
                {"면책일수": 30, "보장개시일": "가나보장개시일"}, {"면책일수": 77, "보장개시일": "나보장개시일"}, {}):
        assert checks(p, **bad), bad
    assert any("면책일수가 0 (77일)" in x for x in checks(p))


def test_two_targets_quoted_apart_share_one_start_name():
    note = f"3. “가나” 및 “다라 마바” 보장개시일은 {FROM} 77일이 지난날의 다음 날로 봅니다."
    p = piece("“가나” 및 “다라 마바” 보장개시일 이후에 가나로 진단된 때", notes=[note])
    for name in ("가나 및 다라 마바 보장개시일", "“가나” 및 “다라 마바” 보장개시일"):
        assert checks(p, 면책일수=77, 보장개시일=name) == [], name
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") and checks(p)


def test_a_rider_without_the_days_takes_no_number():
    """지급사유는 이름 붙은 보장개시일을 가리키는데 그 특약의 풀이에 날수가 없는 특약. 다른 특약에서 본 77일도, 0도 통과하지 않는다."""
    p = piece("가나보장개시일 이후에 가나로 진단된 때", notes=["주) 1. 가나는 마바를 뺀 가나를 말합니다."])
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") and checks(p)
    assert checks(p, 모름=[{"칸": "면책일수", "이유": "날수 없음"}], 보장개시일="가나보장개시일") == []


def test_the_cut_period_is_not_taken_for_the_waiting_days():
    p = piece("가나보장개시일 이후에 진단된 때", "가나가입금액의 80% (단, 계약일부터 1년 미만이면 가나가입금액의 30%를 줌)", [NOTE])
    values = {"지급률": 80, "감액": [{**HALF[0], "값": 30, "값기준": "가입금액"}], "보장개시일": "가나보장개시일"}
    assert checks(p, **values, 면책일수=77) == []
    assert checks(p, **values, 면책일수=365)


# ---------------------------------------------------------------------------
# 지급금액 칸의 표기
# ---------------------------------------------------------------------------

def test_a_rate_with_a_zero_after_the_point_is_the_same_rate():
    p = piece(amount="특약보험가입금액의 3.0%")
    assert checks(p, 지급률=3) == [] and checks(p, OFF, 지급률=3) == ["숫자없음: 지급률 3%"]
    assert checks(p, 지급률=30) and checks(piece(amount="특약보험가입금액의 13.0%"), 지급률=3)


def cut_of(full, half, n="1년"):
    return f"가나가입금액의 {full}% (다만, 계약일부터 {n} 미만에 마바한 때에는 “가나가입금액의 {half}%”를 지급함)"


def test_a_cut_written_for_each_rate_is_checked_as_a_share_of_the_benefit():
    p = piece(amount=f"가나: {cut_of(3, 1.5)}\n다라: {cut_of(0.8, 0.4)}")
    assert checks(p, base=NONE, 감액=HALF) == [] and checks(p, OFF, base=NONE, 감액=HALF) == ["숫자없음: 감액 값 50%"]
    for bad in ({"값": 40}, {"기간": 2}):
        assert checks(p, base=NONE, 감액=[{**HALF[0], **bad}]), bad
    for amount in (f"가나: {cut_of(3, 1.5)}\n다라: {cut_of(0.8, 0.2)}",               # 비율마다 덜 주는 몫이 다르다
                   f"가나: {cut_of(3, 1.5)}\n다라: 가나가입금액의 0.8%",               # 일부 대상만 감액한다
                   f"가나: {cut_of(3, 1.5)}\n다라: {cut_of(0.8, 0.4, '2년')}"):
        assert "숫자없음: 감액 값 50%" in checks(piece(amount=amount), base=NONE, 감액=HALF), amount


def test_once_a_day_is_not_a_missed_limit():
    p = piece("가나로 다닌 때 (다닌 날 1회당, 1일 1회에 한함)")
    assert checks(p, 지급단위="1회당") == [] and checks(p, OFF, 지급단위="1회당")
    more = piece("가나로 다닌 때 (다닌 날 1회당, 1일 1회, 연간 7회에 한함)")
    assert any("한도가 비어 있음" in x for x in checks(more, 지급단위="1회당"))
    assert checks(more, 지급단위="1회당", 한도=[{"앞말": "연간", "수": 7, "단위": "회"}]) == []


def test_a_cut_for_causes_other_than_accidents_asks_for_its_target():
    p = piece(amount="가나가입금액의 80% (다만, 계약일부터 3년 미만에 재해 이외의 원인으로 마바한 때에는 가나가입금액의 30%를 줌)")
    values = {"지급률": 80, "감액": [{**HALF[0], "기간": 3, "값": 30, "값기준": "가입금액"}]}
    assert any("감액대상이 비어 있음" in x for x in checks(p, **values))
    assert checks(p, **values, 감액대상="재해 이외의 원인") == [] and checks(p, OFF, **values) == []


# ---------------------------------------------------------------------------
# 주계약 가입조건
# ---------------------------------------------------------------------------

AGES = ("가 구분 나 구분 보험기간 나이(남자) 나이(여자)\n간편심사형 만17세-min[세만기 -년납, 88 -년납,77]세\n가나형 88세만기, 10/20\n종신 년납\n"
        "일반심사형 만17세-min[세만기 -년납, 88 -년납,66]세")
LIMIT = "구 분 가 입 한 도\n주계약 가나보험(무배당) 200만 ~ 3,000만\n4 가나보험(무배당)"
SHIN_ORG = RC.BRACKET_ORG


def main_table(kind="간편심사형", cap=77, high=68, term="88세만기", low_money=200):
    line = {"쪽": 3, "성별": "구분없음", "보험기간": term, "납입기간": "20년납", "최저나이": 17, "최고나이": high, "최고나이식": f"MIN(88-납입기간,{cap})"}
    limit = {"쪽": 4, "문서": "상품요약서", "최저나이": 0, "최고나이": None, "보험기간": "", "납입기간": "", "최저금액만원": low_money, "최고금액만원": 3000}
    return {"표": "가", "근거쪽": 3, "근거낱말": [kind], "줄": [line], "한도없음": False, "한도": [limit], "모름": []}


def problems_of(table, org=SHIN_ORG):
    return RC.machine_checks(table, {"사업방법서": {3: AGES}, "상품요약서": {4: LIMIT}}, org=org)[0]


def test_the_bracket_formula_belongs_to_one_screening_type():
    assert problems_of(main_table()) == [] and problems_of(main_table("일반심사형", 66, 66)) == [] and problems_of(main_table(term="종신")) == []
    for bad in (main_table("일반심사형"), main_table(cap=66, high=66), main_table(high=67), main_table(term="80세만기", high=60)):
        assert problems_of(bad), bad
    [line] = main_table()["줄"]
    assert RC._bracket_min_in(line, ["간편심사형"], AGES)
    for changed in ({"보험기간": "80세만기"}, {"최저나이": 20}, {"최고나이식": "88-납입기간"}):       # 만기 나이가 식의 88보다 작으면 다른 값이 된다
        assert not RC._bracket_min_in({**line, **changed}, ["간편심사형"], AGES), changed
    assert problems_of(main_table(low_money=100)) == ["한도: 한도 1 금액 100만원이 상품요약서 4쪽에 없음", "한도: 한도 1 금액 3000만원이 상품요약서 4쪽에 없음"]


@pytest.mark.parametrize("org", [None, "", "KYOBO", "NHLIFE", "DB", "HYUNDAI"])
def test_other_companies_still_report_the_bracket_formula_and_the_bare_range(org):
    found = problems_of(main_table(), org)
    assert any(x.startswith("식:") for x in found) and any(x.startswith("한도:") for x in found)
