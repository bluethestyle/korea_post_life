"""흥국화재 추출 단위에 붙이는 회사 기준(heungkukfire.py)과 기계 검사, 교차 검증과 적재 스크립트의 연결.

특약과 담보 이름, 문구, 날수, 비율은 지어낸 것이다. 규칙이 찾는 짧은 어구(아래 상수)만 원문과 같고 문장의 나머지는 가상 표현이다.
"""
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import load_reader_product as L  # noqa: E402
from postlife.extract import heungkukfire as H  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables as T  # noqa: E402

HK = T.HEUNGKUKFIRE
OPEN = "◇ 특정보장의 책임개시일 가상"
FIRST = "보험기간의 첫날(가상(다시 시작)한 날)부터 그 날을 포함하여"
AFTER = "지난날의 다음날부터 가상합니다."
CUTS = "◇ 가입 후 1년미만 보험사고의 가상 목록: 1년미만 발생시 가입금액의 40% 가상은 아래와 같습니다."
VOID = "◇ 계약의 무효"
START = "보장개시일 이후 가나로 진단된 때"
RATIO = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "가입금액비율", "지급률": 100}
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}]


def waits_page(*bullets):
    return {7: "\n".join([OPEN, *bullets, "◇ 다른 절"])}


def day(names, n, unit="일"):
    return f"ㆍ{names} 보장(갱신형 보장 포함)은 {FIRST} {n}{unit}이 {AFTER}"


def piece(name="가나진단비", reason=START, amount="가입금액", covers=None, segment=""):
    rows = covers or [(name, reason, amount)]
    made = tuple(RR.CoverView(f"R001-{k}", n, r, a, 1) for k, (n, r, a) in enumerate(rows, 1))
    return RR.PieceView(1, name, (), "질병", segment, 1, 1, made)


def checks(p, pages, at=0, layout=HK, **values):
    [p] = H.with_rules([p], layout, pages)
    problems, marks = RR.machine_checks(p.covers[at], {**RATIO, "번호": p.covers[at].number, **values}, p, pages)
    return problems, marks


def wait(days, name="보장개시일"):
    return {"면책일수": days, "보장개시일": name if days else ""}


# ---------------------------------------------------------------------------
# 문단 읽기
# ---------------------------------------------------------------------------

def test_listed_waits_reads_every_form_of_the_paragraph():
    pages = {
        2: "\uf000 이 상품의 보장개시일은 회사가 가상\n단, 가나진단비, 다라수술비(마바,\n사아포함) 등은 " + f"{FIRST} 40일이 {AFTER}",
        3: "\uf000 다른 문답\n타파진단비 " + f"{FIRST} 30일이 {AFTER}",                       # 문답이 끝난 뒤의 글은 읽지 않는다
        7: "\n".join([OPEN, f"ㆍ 아래 보장은 {FIRST} 77일이 {AFTER} 다만 갑상선암, 기타피부암, 제자리암 및 경계성종양은 첫날부터 가상합니다.",
                      "- 자차진단비, 카타치료비. 파하검사비,", "거너", "수술비", day("요로가상진단비", 2, "년").replace("2년이", "2년(가상을 더합니다.)이"),
                      "ㆍ두번가상특약 보장의 경우, “첫번째암”은 가상보장의 40일 면책기간을 적용한다고 가상합니다."]),
        8: "\n".join(["ㆍ다시가상진단비 보장은 앞선 가상암 진단 확정일부터 2년 뒤에 시작한다고 가상합니다.", "◇ 끝", day("너더진단비", 5)]),
    }
    listed, minor = H.listed_waits(pages)
    assert minor and [(x.name, x.items, x.days, x.later) for x in listed] == [
        ("가나진단비", (), 40, False), ("다라수술비(마바,사아포함)", (), 40, False),
        ("자차진단비", (), 77, False), ("카타치료비", (), 77, False), ("파하검사비", (), 77, False), ("거너수술비", (), 77, False),
        ("요로가상진단비", (), 730, False), ("두번가상특약", (), 40, True), ("다시가상진단비", (), None, True)]


@pytest.mark.parametrize("text, wanted", [
    ("가나비中[다라,마바],사아비", [("가나비", ("다라", "마바")), ("사아비", ())]),
    ("가나비(1회)中다라비", [("가나비(1회)", ("다라비",))]),
    ("가나비(연간30회한)중암,사아비", [("가나비(연간30회한)", ("암",)), ("사아비", ())]),
    ("중증가나비,집중다라비(3회)", [("중증가나비", ()), ("집중다라비(3회)", ())]),                    # 이름 안의 "중"은 묶음이 아니다
    # 닫는 대괄호가 빠진 묶음: 어디서 끝나는지 모르므로 안의 이름은 세부보장으로도 특약으로도 돌려준다
    ("가나비中[다라[1기],마바,사아비中[자차]", [("가나비", ("다라[1기]", "마바")), ("다라[1기]", ()), ("마바", ()), ("사아비", ("자차",))]),
    ("가나비中[다라,마바", [("가나비", ("다라", "마바")), ("다라", ()), ("마바", ())]),
])
def test_listed_names_keep_the_covers_with_their_rider(text, wanted):
    assert H.listed_names(text) == wanted


def test_names_are_compared_without_the_marks_one_side_leaves_out():
    assert H.name_key("가나Ⅲ진단비(건강고지형)(갱신형_10년)") == H.name_key("가나 III 진단비")
    assert H.name_key("간호․간병 가상비") == H.name_key("간호·간병가상비")
    assert H.name_key("가나진단비(유사암)") != H.name_key("가나진단비(유사암제외)")                    # 괄호의 말이 다르면 다른 특약이다


def test_listed_cuts_reads_the_steps_of_each_group():
    pages = {9: "\n".join([
        CUTS, "ㆍ 가나진단비, 다라수술비", "(1회한)(갱신형 보장의 최초계약 포함)",
        "*** 마바진단비의 경우 보험계약일 기준 25일 미만 발생시 보험가입금액의 15%, 그 뒤 1년미만 발생시 보험가입금액의 45% 가상",
        "◇ 가입 후 2년미만 발생시 가입금액의 35% 가상은 아래와 같습니다.", "사아치료비, 자차치료비"]),
        10: f"◇ 카타수술비의 경우 가입 후 155일 미만 발생 시 가입금액의 35%, 1년미만 보험사고 발생 시 보험가입금액의 45%를 가상합니다.\n{VOID}\nㆍ 파하진단비"}
    year, two = ((1, "년", 40),), ((2, "년", 35),)
    assert [(x.name, x.steps) for x in H.listed_cuts(pages)] == [
        ("가나진단비", year), ("다라수술비(1회한)", year), ("마바진단비", ((25, "일", 15), (1, "년", 45))),
        ("사아치료비", two), ("자차치료비", two), ("카타수술비", ((155, "일", 35), (1, "년", 45)))]


@pytest.mark.parametrize("clause, wanted", [
    ("(단, 다라수술비(1회한)의 경우 150일미만 35%지급)", ((150, "일", 35), (1, "년", 40))),       # 구간이 있는 단서는 목록의 구간에 더한다
    ("(단, 150일미만 가입금액의 35%)", ((150, "일", 35), (1, "년", 40))),                     # 이름이 없으면 바로 앞의 특약
    ("(단, 다라수술비(1회한)의 경우 1년미만 20%)", ((1, "년", 20),)),                          # 기간이 같으면 단서의 비율
    ("(단, 다라수술비(1회한)는 가상의 경우에 한함)", ((1, "년", 40),)),                         # 구간이 없는 단서
    ("(단, 없는수술비의 경우 150일미만 35%)", ((1, "년", 40),)),                               # 다른 특약을 가리키는 단서
])
def test_listed_cuts_reads_the_clause_after_a_name(clause, wanted):
    pages = {9: "\n".join([CUTS, "ㆍ 가나진단비, 다라수술비(1회한)", clause + ", 마바치료비 中 [사아], 자차진단비", VOID])}
    year = ((1, "년", 40),)
    assert [(x.name, x.items, x.steps) for x in H.listed_cuts(pages)] == [
        ("가나진단비", (), year), ("다라수술비(1회한)", (), wanted), ("마바치료비", ("사아",), year), ("자차진단비", (), year)]


def test_a_cut_with_the_steps_of_the_clause_agrees_with_the_list():
    pages = {9: "\n".join([CUTS, "ㆍ 가나진단비(단, 가나진단비의 경우 150일미만 35%), 다라진단비", VOID])}
    both = [{"기간": 150, "단위": "일", "값": 35, "값기준": "보험금"}, {"기간": 1, "단위": "년", "값": 40, "값기준": "보험금"}]
    p = piece(reason="가나로 진단된 때(150일미만 35%, 1년미만 40%)")
    assert checks(p, pages, 감액=both) == ([], [])
    assert "감액 목록과 다름" in checks(p, pages, 감액=both[1:])[1][0]
    other = piece("다라진단비", "다라로 진단된 때(150일미만 35%, 1년미만 40%)")
    assert "감액 목록과 다름" in checks(other, pages, 감액=both)[1][0]             # 단서는 그 특약에만 걸린다


def guide(*lines, page=5):
    return {page: "\n".join(lines)}


CANCER_FIRST = "“첫번째암”은 암관련보장의"


def test_guided_waits_reads_the_first_item_of_each_rider():
    pages = {
        5: "\n".join(["8) 가나치료비(1회한)", "가) 가나치료는 가상 문장입니다.", "9) 다시가나진단비(대기형)", "(가상)", f"가) 가상 나이인 경우 {CANCER_FIRST} 40일 면",
                      "책기간을 적용합니다.", "나) 가상 범위 문장", f"10) 마바진단비 특별약관", f"가) {CANCER_FIRST} 2년 면"]),
        6: "\n".join(["책기간을 적용합니다.", "11) 사아진단비, 자차진단비", f"가) {CANCER_FIRST} 40일 면책기간을 적용합니다.",         # 제목이 특약 하나가 아니면 읽지 않는다
                      "12) 카타진단비", "가) 가상 문장", f"나) {CANCER_FIRST} 40일 면책기간을 적용합니다."])}                     # 첫 항목이 아니면 읽지 않는다
    assert [(x.name, x.days, x.later) for x in H.guided_waits(pages)] == [("다시가나진단비(대기형)(가상)", 40, True), ("마바진단비", 730, True)]
    assert H.guided_waits({}) == []


def test_days_from_the_guide_settle_only_that_rider():
    pages = guide("9) 가나진단비", f"가) {CANCER_FIRST} 40일 면책기간을 적용합니다.", "나) 가상")
    assert checks(piece(), pages, 주의=["그밖"], **wait(40)) == ([], [])
    assert "주의에 그밖이 없음" in checks(piece(), pages, **wait(40))[1][0]
    assert "날수가 없음" in checks(piece("마바진단비"), pages, 주의=["그밖"], **wait(40))[0][0]
    assert "이 특약 날수는 40일" in checks(piece(), pages, 주의=["그밖"], **wait(730))[0][0]


# ---------------------------------------------------------------------------
# 면책 날수의 검사
# ---------------------------------------------------------------------------

PAGES = waits_page(day("가나진단비", 40), day("다라진단비", 2, "년"))


def test_waiting_days_come_from_the_paragraph_of_the_same_rider():
    assert checks(piece(), PAGES, **wait(40)) == ([], [])
    problems, marks = checks(piece(), PAGES, layout=T.KBINSURE, **wait(40))        # 스위치가 꺼진 형식은 문단을 읽지 않는다
    assert problems and not marks


@pytest.mark.parametrize("name, days, why", [
    ("가나진단비", 730, "이 특약 날수는 40일"),                        # 다른 특약의 날수
    ("마바진단비", 40, "이 특약의 날수가 없음"),                        # 문단에 없는 특약
    ("가나진단비(유사암)", 40, "이 특약의 날수가 없음"),                 # 이름이 비슷한 다른 특약
])
def test_wrong_days_are_problems(name, days, why):
    problems, _ = checks(piece(name), PAGES, **wait(days))
    assert len(problems) == 1 and why in problems[0]


def test_a_cut_period_is_not_a_waiting_period():
    p = piece("마바진단비", f"{START}(1년미만 50%)")
    problems, _ = checks(p, PAGES, 감액=HALF, **wait(365))
    assert problems and "숫자없음: 면책일수 365" in problems[0]


@pytest.mark.parametrize("name, reason, shown", [
    ("가나진단비", START, "40일"),                                     # 문단에 날수가 있는데 0
    ("가나진단비", "가나로 진단된 때", "40일"),                          # 급부 표가 보장개시일을 가리키지 않아도 표시한다
    ("마바진단비", START, "특약의 날수가 없고"),                         # 보장개시일을 가리키는데 어느 문단에도 없다
    ("마바진단비", "보장 개시일 이후 가나로 진단된 때", "특약의 날수가 없고"),
])
def test_zero_days_never_pass_in_silence(name, reason, shown):
    problems, marks = checks(piece(name, reason), PAGES)
    assert problems == [] and len(marks) == 1 and shown in marks[0]


def test_zero_days_are_right_when_nothing_points_to_a_start():
    assert checks(piece("마바진단비", "가나로 진단된 때"), PAGES) == ([], [])


@pytest.mark.parametrize("reason, shown", [
    ("보험계약일부터 40일이 지난 뒤 마바로 진단된 때", "40일"),            # 보장개시일이라는 말 없이 날수만 적은 지급사유
    ("가입일부터 그 날을 포함하여 2개월이 경과한 후 마바로 진단된 때", "60일"),
    ("가입 후 40일 이후에 마바로 진단된 때", "40일"),
])
def test_zero_days_are_marked_when_the_reason_counts_days_without_naming_a_start(reason, shown):
    problems, marks = checks(piece("마바진단비", reason), PAGES)
    assert problems == [] and len(marks) == 1 and shown in marks[0] and "면책일수가 0" in marks[0]
    assert checks(piece("마바진단비", reason), PAGES, 모름=[{"칸": "면책일수", "이유": "가상"}]) == ([], [])


@pytest.mark.parametrize("reason", [
    "마바로 40일이상 입원한 때", "가상 사고일부터 40일 이내에 마바로 진단된 때", "마바로 진단된 때 ※ 계약일부터 2년 이후에 해당해도 가상의 절반",
    "마바로 진단된 때 ※ 계약일부터 2년이 지나지 않아 가나하면 가상의 절반", "마바로 진단된 때 ※ 계약일부터 2년이 지나기 전에 가나하면 가상의 절반",      # 감액 기간을 말하는 부정형
    "마바로 진단된 때 ※ 계약일부터 2년이 경과하지 않은 때에는 가상의 절반",
])
def test_other_day_counts_are_not_taken_for_a_waiting_period(reason):
    assert checks(piece("마바진단비", reason), PAGES) == ([], [])


def test_days_that_the_table_does_not_mention_are_marked():
    problems, marks = checks(piece(reason="가나로 진단된 때"), PAGES, **wait(40))
    assert problems == [] and "보장개시일을 가리키지 않음" in marks[0]


def test_days_in_the_cell_come_first():
    cell = START + "\n* 보장개시일은 보험계약일부터 그날을 포함하여 4년이 지난 날의 다음날"
    problems, _ = checks(piece(reason=cell), PAGES, **wait(1460))
    assert problems == ["범위: 면책일수 1460"]                            # 날수의 상한은 다른 회사와 같다
    short = piece("마바진단비", "가나로 진단된 때(1회한, 40일면책)")
    assert checks(short, PAGES, 한도=[{"앞말": "없음", "수": 1, "단위": "회"}], **wait(40)) == ([], [])


def test_covers_with_their_own_names_take_only_the_listed_cover():
    pages = waits_page(day("가나특약 中 [다라치료[4기암], 마바치료]", 40))
    covers = [("다라치료비(4기암)", START, "가입금액"), ("사아치료비", START, "가입금액")]
    p = piece("가나특약", covers=covers)
    assert checks(p, pages, 0, **wait(40)) == ([], [])
    problems, _ = checks(p, pages, 1, **wait(40))
    assert problems and "날수가 없음" in problems[0]                       # 문단에 적히지 않은 세부보장
    assert "날수가 없고" in checks(p, pages, 1)[1][0]


def test_a_rider_listed_in_part_needs_the_exception_notice():
    pages = waits_page(day("가나비(연간9회한) 중 암", 40))
    p = piece("가나비(연간9회한)")
    limit = {"한도": [{"앞말": "연간", "수": 9, "단위": "회"}]}
    assert "면책예외" in checks(p, pages, **limit, **wait(40))[1][0]
    assert checks(p, pages, 주의=["면책예외"], **limit, **wait(40)) == ([], [])


def test_two_different_days_are_not_settled_by_one_number():
    pages = waits_page(day("가나비 中 [다라, 마바]", 40), day("가나비 中 [사아]", 2, "년"))
    for days in (40, 730):
        assert "세부보장마다 날수가 다름" in checks(piece("가나비"), pages, **wait(days))[0][0]


@pytest.mark.parametrize("reason, mixed", [
    ("보장개시일 이후 가암, 갑상선암 또는 기타피부암이 생긴 때", True),
    ("보장개시일 이후 가상의 3대질병이 생긴 때", True),
    ("보장개시일 이후 가암(갑상선암 및 나암 제외)으로 진단된 때\n* 유사암 : 갑상선암, 제자리암", False),
    ("보장개시일 이후 가상의 중증갑상선암이 생긴 때", False),
])
def test_minor_cancers_in_the_reason_need_the_exception_notice(reason, mixed):
    minor = "다만 갑상선암, 기타피부암, 제자리암 및 경계성종양은 첫날부터 가상합니다."
    pages = waits_page(day("가나진단비", 40), "ㆍ" + minor)
    marks = checks(piece(reason=reason), pages, **wait(40))[1]
    assert bool(marks) is mixed and all("면책예외" in m for m in marks)
    assert checks(piece(reason=reason), PAGES, **wait(40)) == ([], [])       # 그 단서가 없는 문서


def test_a_start_counted_from_an_earlier_diagnosis_is_reviewed():
    later = f"ㆍ가나진단비 보장의 “첫번째 암”은 {FIRST} 40일이 지난날의 다음날부터이고 그 뒤는 앞선 가상암 진단 확정일부터 2년이 {AFTER}"
    pages = waits_page(later)
    assert "그밖" in checks(piece(), pages, **wait(40))[1][0]
    assert checks(piece(), pages, 주의=["그밖"], **wait(40)) == ([], [])
    assert checks(piece(), pages, 주의=["그밖"], **wait(730))[0]             # 앞선 진단일부터 세는 2년은 면책 날수가 아니다


# ---------------------------------------------------------------------------
# 감액 목록과 이 회사의 표기
# ---------------------------------------------------------------------------

LISTED = {9: "\n".join([CUTS, "ㆍ 가나진단비, 다라비 中 [마바치료], 사아비 中 [자차치료]", VOID])}
PLAIN = "가나로 진단된 때"


def test_a_later_start_in_the_reason_is_reviewed_even_when_the_paragraph_is_silent():
    p = piece("가나진단비", "가암과 「첫번째 암 이후 암」 가상의 보장개시일 이후 진단된 때")
    assert "주의에 그밖이 없음" in checks(p, PAGES, **wait(40))[1][0]
    assert checks(p, PAGES, 주의=["그밖"], **wait(40)) == ([], [])


def test_a_rider_on_the_cut_list_without_a_cut_is_marked():
    assert "감액이 비어 있음" in checks(piece(reason=PLAIN), LISTED)[1][0]
    assert checks(piece("카타진단비", PLAIN), LISTED) == ([], [])
    assert checks(piece(reason=PLAIN + "(1년미만 50%)"), LISTED, 감액=HALF) == ([], [])
    other = [{"기간": 2, "단위": "년", "값": 50, "값기준": "가입금액"}]
    assert "감액 목록과 다름" in checks(piece(reason=PLAIN + "(2년미만 50%)"), LISTED, 감액=other)[1][0]
    named = piece("다라비", covers=[("마바치료비", PLAIN, "가입금액"), ("타파치료비", PLAIN, "가입금액")])
    assert checks(named, LISTED, 0)[1] and checks(named, LISTED, 1) == ([], [])        # 목록에 적힌 세부보장만
    assert "(세부보장 일부)" in checks(piece("사아비", PLAIN), LISTED)[1][0]


@pytest.mark.parametrize("reason, values, word", [
    (PLAIN + "(질병 1년미만 50%)", {"감액": HALF}, "감액대상"),
    (PLAIN + "(1회한, 다라 보장의 경우 1년미만 50%)", {"감액": HALF, "한도": [{"앞말": "없음", "수": 1, "단위": "회"}]}, "감액대상"),
    (PLAIN + "(연간1회한, 최대 7회까지)", {"한도": [{"앞말": "연간", "수": 1, "단위": "회"}]}, "그밖"),
    (PLAIN + "(1년미만 50%)\n※ 차년도별 지급금액은 가입금액의 50%", {"감액": HALF}, "지급기간중감액"),
])
def test_values_that_both_readers_may_drop_are_marked(reason, values, word):
    problems, marks = checks(piece(reason=reason), {}, **values)
    assert problems == [] and [word in m for m in marks] == [True]


def test_house_spellings_are_accepted_only_here():
    typo = piece(reason=PLAIN, amount="가밉금액")
    for p, values in ((typo, {}), (piece(reason="가나로 온 때", amount="매 내원시마다 가입금액"), {"지급단위": "1회당"}),
                      (piece(reason="수술을 받은 때(사고당)"), {"지급단위": "1사고당"}), (piece(reason="수술을 받은 때(수술당 1회)"), {"지급단위": "1회당"})):
        assert checks(p, {}, **values) == ([], [])
        assert checks(p, {}, layout=T.KBINSURE, **values)[0]
    scar = piece(reason="사고일로부터 2년 이내에 수술을 받은 때(1사고당 500만원한도)")
    assert checks(scar, {}) == ([], [])
    wrong = [{"기간": 2, "단위": "년", "값": 50, "값기준": "가입금액"}]
    assert any("감액 기간" in x for x in checks(scar, {}, 감액=wrong)[0])


def test_payment_words_in_the_name_are_not_a_sentence():
    for name in ("가나진단비(5년간매월지급)", "가나수술비(1년미만50%감액지급)"):
        p = piece(name)
        [mine] = H.with_rules([p], HK, {})
        assert RR.name_problem(p.covers[0], p) and RR.name_problem(mine.covers[0], mine) == ""
    [broken] = H.with_rules([piece("가나로 진단된 경우 지급")], HK, {})
    assert RR.name_problem(broken.covers[0], broken)


# ---------------------------------------------------------------------------
# 다른 회사와 스크립트 연결
# ---------------------------------------------------------------------------

def test_other_companies_keep_their_pieces_as_they_are():
    p = piece()
    for layout in (None, *(x for x in T.LAYOUTS.values() if x is not HK)):
        assert H.with_rules([p], layout, PAGES) == [p] and H.with_pairs(PAGES, layout, {H.PAIR_KEY: [{"없는": "짝"}]}, []) == PAGES
    assert C.with_layout([p], HK, PAGES)[0].house.waits and C.with_layout([p], T.KBINSURE, PAGES) == [p]
    assert replace(H.with_rules([p], HK, PAGES)[0], house=None) == p


def test_paired_names_reach_the_checks_through_the_pages():
    entry = {"요약서특약명": "가나 (다라)진단비", "문단특약명": "가나진단비", "근거": "가상"}
    p = piece("가나(다라)진단비")
    assert checks(p, PAGES, **wait(40))[0]
    pages = H.with_pairs(PAGES, HK, {H.PAIR_KEY: [entry]}, [p.title])
    assert pages == PAGES and checks(p, pages, **wait(40)) == ([], [])
    for wrong in ({"요약서특약명": "없는진단비"}, {"문단특약명": "없는진단비"}):
        with pytest.raises(ValueError, match="없는진단비"):
            H.with_pairs(PAGES, HK, {H.PAIR_KEY: [{**entry, **wrong}]}, [p.title])


@pytest.mark.parametrize("name, years", [
    ("가나비(갱신형_1년)", 1), ("가나비(갱신형_5년)", 5), ("가나비(갱신형_10년)", 10), ("가나비(다라)(갱신형_20년)", 20),
    ("가나비(10년갱신형)", 10), ("가나비(갱신형)", 7)])
def test_the_renewal_period_is_read_from_the_name(name, years):
    p = piece(name)
    assert RR.is_renewal(name) and L.renewal_years([p], 7, []) == {name: years}
    assert L.renewal_years([p], 7, [name]) == {}


# ---------------------------------------------------------------------------
# 지급 횟수와 지급 방식
# ---------------------------------------------------------------------------

def limit(lead, n, unit="회"):
    return {"한도": [{"앞말": lead, "수": n, "단위": unit}]}


STAY = {"지급단위": "1일당"}


def test_house_spellings_of_the_limits():
    first = piece("가나지원보장", "가나로 진단된 때(최초진단확정 1회한)")
    assert checks(first, {}, **limit("최초", 1)) == ([], [])
    assert checks(first, {}, **limit("최초", 2))[0] and checks(first, {}, layout=T.KBINSURE, **limit("최초", 1))[0]
    stay = piece("가나입원비(1일-180일)", "가나로 입원한 때", "입원 1일당 가입금액")
    assert checks(stay, {}, **STAY, **limit("없음", 180, "일")) == ([], [])
    assert checks(stay, {}, **STAY, **limit("없음", 90, "일"))[0]
    assert "범위로 적혀 있는데" in checks(stay, {}, **STAY)[1][0]
    assert not any("범위로" in m for m in checks(stay, {}, 모름=[{"칸": "한도", "이유": "가상"}], **STAY)[1])


def test_the_days_in_the_cell_beat_the_range_in_the_name():
    p = piece("가나입원비(1일-90일)", "가나로 입원한 때(1일이상 180일한도)", "입원 1일당 가입금액")
    assert checks(p, {}, **STAY, **limit("없음", 180, "일")) == ([], [])
    assert "칸의 일수와 다름" in " ".join(checks(p, {}, **STAY, **limit("없음", 90, "일"))[1])


def test_a_yearly_limit_for_each_operation_keeps_its_subject():
    p = piece("가나수술비", "가나로 수술을 받은 때 하나의 「가상 수술」당 연간 1회에 한하여 지급")
    [q] = H.with_rules([p], HK, {})
    x = limit("연간", 1)["한도"][0]
    assert RR.limit_phrase(x, q.covers[0], q) == "하나의 「가상 수술」당 연간 1회에 한하여"
    assert RR.limit_phrase(x, p.covers[0], p) == "연간 1회에 한하여"                     # 다른 회사는 그대로다


@pytest.mark.parametrize("name, reason, values, word", [
    ("가나입원비(요양병원)", "가나로 입원한 때", {}, "지급단위가 비어"),
    ("가나수술동반입원비", "가나로 수술하고 입원한 때", {}, "지급단위가 비어"),
    ("가나후유장해(20~100%)", "가나로 장해가 남은 때", {}, "지급률곱이 거짓"),
    ("가나치료비(한도이연형)", "가나로 치료한 때 *연간 보장한도에 따라 지급", {}, "담을 수 없는"),
    ("가나용종제거비(용종개수당)", "가나 용종을 없앤 때", {}, "담을 수 없는"),
])
def test_payment_ways_the_table_leaves_out_are_marked(name, reason, values, word):
    problems, marks = checks(piece(name, reason), {}, **values)
    assert not problems and len(marks) == 1 and word in marks[0]


def test_payment_ways_pass_when_the_reader_says_so():
    lost = lambda name: {"모름": [{"칸": name, "이유": "가상"}]}
    assert checks(piece("가나입원비", "가나로 입원한 때"), {}, **lost("지급단위")) == ([], [])
    assert checks(piece("가나후유장해(3~100%)", "가나로 장해가 남은 때"), {}, **lost("지급률곱")) == ([], [])
    assert checks(piece("가나후유장해(80%이상)", "가나로 장해가 남은 때"), {}) == ([], [])           # 정액 후유장해
    assert checks(piece("가나치료비", "가나로 치료한 때 *연간 보장한도에 따라 지급"), {}, 주의=["그밖"]) == ([], [])
    table = {"꼴": "행없음", "행없음사유": "조건별지급률", "지급률": None}
    assert checks(piece("가나입원비", "가나로 입원한 때"), {}, **table) == ([], [])
