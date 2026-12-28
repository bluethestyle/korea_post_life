"""메트라이프생명 추출 단위에 붙이는 회사 기준(metlife.py)과 기계 검사, 교차 검증 스크립트의 연결, 주계약 가입나이 표의 기계 검사.

특약과 담보 이름, 문구, 금액, 날수는 지어낸 것이다. 규칙이 찾는 짧은 어구(아래 DAY 따위의 상수와 그 앞뒤 낱말)만 원문과 같고 문장의 나머지는 가상 표현이다.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
from postlife.extract import blocks as B  # noqa: E402
from postlife.extract import metlife as M  # noqa: E402
from postlife.extract import reader_conditions as RC  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402

MET = B.METLIFE
DAY = "그 날을 포함하여"
REVIVED = "부활 (효력회복) 일"
START = "보장개시일"
WHOLE = "감액 (삭감) 없이"
PERCENT = "특약보험가입금액의 100 %"
BASE = "기준 : 보험가입금액 100 만원"
AMOUNT = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "금액", "기준가입금액만원": 100, "지급액만원": 100}
CUT = "100 만원 (다만, 1 년 미만 가나시 50 만원)"
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "만원"}]

NAMED = f"주) 1. 가나합니다. 2. 가나보장개시일은 최초계약일부터 {DAY} 77일이 지난날의 다음날로 하며, 이어 간 계약은 이어 간 날로 봅니다. 다만 되살린 날부터 {DAY} 30일이 지난날의 다음날로 봅니다."
TARGET = (f"3. 약관 제 9 조 (“가나암”, “다라”의 정의) 에서 정한“가나암”보장에 대한 보장개시일은 보험계약일로부터 {DAY} 77 일이 지난날의 다음날로 봅니다.")
SPLIT = (f"3. “가나암” (다만, “다라”는 뺌) 에 대한 보장개시일은 이 특약의 보험계약일 또는 {REVIVED}부터 {DAY} 77 일이 지난 날의 다음날로 하며, "
         "“다라”, “마바”는 보장개시일은 계약일로 하고 있습니다.")
SAME_AS_MAIN = f"5. 가나에 관한 보장개시일은 주계약에 정한 {START}과 같습니다."
RENEWED = f"5. “1 년 미만”은 가나라는 뜻이고 갱신계약의 경우에는 {WHOLE} 모두 줍니다."
LATER = "6. “둘째 가나 보장개시일”은“첫째 가나”의 진단 확정일부터 2 년을 채운 뒤에 옵니다."


def piece(reason="보험기간 중 가나로 진단된 때", amount="100 만원", notes=(), base=BASE, name="가나자금"):
    c = RR.CoverView("R001-1", name, reason, amount, 1)
    return RR.PieceView(1, "무배당 가나특약", (), "선택특약", "", 1, 1, (c,), (*((base,) if base else ()), *notes))


def checks(p, layout=MET, **values):
    [p] = M.with_rules([p], layout)
    problems, marks = RR.machine_checks(p.covers[0], {**AMOUNT, **values}, p)
    return problems + marks


def wait(days, name=""):
    return {"면책일수": days, "보장개시일": name}


# ---------------------------------------------------------------------------
# 풀이 문단에서 읽는 기준
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, wanted", [
    (NAMED, {"named": (("가나보장개시일", 77),)}),
    (f"5. 이 특약의 가나보장개시일은 최초계약의 경우 보험계약일부터 {DAY} 77 일이 지난 날의 다음 날로 하며", {"named": (("가나보장개시일", 77),)}),
    (f"5. 가나보장개시일은 보험계약의 계약일부터 {DAY} 77일이 지난날의 다음날로 봅니다.", {"named": (("가나보장개시일", 77),)}),
    (f"2. “다라 보장개시일”은 최초계약일 ({REVIVED})부터 {DAY} 만 1년이 지난날의 다음날로 봅니다.", {"named": (("다라보장개시일", 365),)}),
    (f"4. “가나보장개시일은 계약일부터 {DAY} 77일이 지난날의 다음날로 봅니다.", {"named": (("가나보장개시일", 77),)}),
    (TARGET, {"targets": (("가나암", 77),)}),
    (SPLIT, {"targets": (("가나암", 77),)}),
    (SPLIT.replace("“가나암” (", "가나암 ("), {"targets": (("가나암", 77),)}),
    (f"6. 약관 제 4 조 (“네 질병”의 정의) 에서 정한“네 질병”중“가나암”에 대한 보장개시일은 보험계약일부터 {DAY} 만 77 일이 지난날의 다음날로 하며",
     {"targets": (("네질병", 77),)}),
    (LATER, {"later": ("둘째가나보장개시일",)}),
    (f"6. “재가나 {START}”은 다음 각 항을 따릅니다.", {"later": ("재가나보장개시일",)}),
    (SAME_AS_MAIN, {"as_main": True}),
    (f"5. 가나의 보장개시일은 주계약의 {START}과 같습니다.", {"as_main": True}),
    ("2. 입원보험금은 1 회 입원당 77 일을 최고한도로 봅니다.3.“가나”라 합니다.", {"stay": 77}),
    (RENEWED, {"renewed_whole": True}),
])
def test_rules_are_read_from_each_kind_of_sentence(text, wanted):
    empty = {"named": (), "targets": (), "later": (), "as_main": False, "stay": None, "renewed_whole": False, "split": (), "unread": False, "base": None}
    assert vars(M.rules_of([text])) == {**empty, **wanted}


@pytest.mark.parametrize("text", [
    f"1. 다만, 계약일로부터 {DAY} 77 일 이전에“가나암”으로 진단확정 되었을 때에는 납입을 면제하지 않습니다.",       # 납입면제 단서
    f"1. 계약일부터 {DAY} 77 일이 지난 날의 다음날 이후에 가나로 진단되면 납입을 면제합니다.",
    f"다만 가나보장개시일은 {REVIVED}부터 {DAY} 77일이 지난날의 다음날로 봅니다.",                               # 되살린 계약
    "3. 1 년 미만의 감액은 계약해당일 전일까지를 말합니다.",
    f"1. 되살린 계약이면 {REVIVED}부터 {DAY} 77일이 지난날의 다음날로 봅니다.",
])
def test_other_days_are_not_waiting_days(text):
    assert M.rules_of([text]) == M.HouseRules()


ODD = "3. 다라보장개시일은 계약일을 넣어 77일이 지난날의 다음날로 봅니다."                                              # 규칙이 읽지 못하는 표현


@pytest.mark.parametrize("text, wanted", [
    (f"가나보장개시일은 계약일부터 {DAY} 77일이 지난날의 다음날로 봅니다.\n가나보장개시일은 계약일부터 {DAY} 30일이 지난날의 다음날로 봅니다.",
     {"split": ("가나보장개시일",)}),
    (TARGET + "\n" + TARGET.replace("77", "30"), {"split": ("가나암",)}),
    (f"{NAMED}\n2. 가나보장개시일은 계약일로 합니다.", {"split": ("가나보장개시일",)}),
    ("2. 가나보장개시일은 계약일로 합니다.", {"named": (("가나보장개시일", 0),)}),
    (ODD, {"unread": True}),
    ("3. “다라”에 대한 보장개시일은 계약일을 넣어 77일이 지난날의 다음날로 봅니다.", {"unread": True}),
    ("3. “다라”의 보장개시 시점은 가입하고 77일 뒤입니다.", {"unread": True}),
    ("3. “다라”는 77일이 지나야 보장개시가 됩니다.", {"unread": True}),
    (TARGET.replace("로 봅니다.", f"로 하며, “다라”는 계약일부터 {DAY} 30일이 지난날의 다음날로 봅니다."), {"targets": (("가나암", 77),), "unread": True}),
    (f"3. “다라”는 계약일로부터 {DAY} 77일이 지난날의 다음날부터 보장합니다.", {"unread": True}),
])
def test_split_days_and_unread_sentences_are_kept(text, wanted):
    assert M.rules_of([text]) == M.HouseRules(**wanted)


@pytest.mark.parametrize("note, base", [
    (BASE, "100만원"), ("(기준:특약보험가입금액 70만원)", "70만원"), ("기준 : 500 만원", "500만원"), ("기준 : 특약보험가입금액", ""), ("주) 1. 가나합니다.", None)])
def test_basis_line_gives_the_basis_amount(note, base):
    assert M.rules_of([note]).base == base


def test_only_this_layout_attaches_the_rules():
    p = piece(notes=[NAMED])
    for layout in (None, B.KYOBO, B.NHLIFE, B.SAMSUNGLIFE, replace(MET, house_rules=False)):
        assert M.with_rules([p], layout) == [p]
    [got] = M.with_rules([p], MET)
    assert got.house and RR.cover_fingerprint(got, got.covers[0]) == RR.cover_fingerprint(p, p.covers[0])
    assert [name for name, layout in B.LAYOUTS.items() if layout.house_rules] == ["metlife"]
    # 이름 끝의 약관 조항 번호를 떼는 것은 흥국생명 형식도 함께 쓴다
    assert [name for name, layout in B.LAYOUTS.items() if layout.name_clause] == ["metlife", "heungkuklife"]


# ---------------------------------------------------------------------------
# 면책 날수와 보장개시일
# ---------------------------------------------------------------------------

def test_a_named_start_takes_only_its_own_days():
    p = piece("가나보장개시일 이후에 가나로 진단된 때", CUT, [NAMED])
    good = {"감액": HALF, **wait(77, "가나보장개시일")}
    assert checks(p, **good) == []
    for bad in (wait(365, "가나보장개시일"), wait(30, "가나보장개시일"), wait(77, "보장개시일"), wait(77, "다라보장개시일"), wait(0)):
        assert checks(p, **{**good, **bad}), bad
    assert checks(p, replace(MET, house_rules=False), **{**good, "면책일수": 365}) == []       # 끄면 감액의 1년을 면책으로 받는다


def test_stay_and_cut_conditions_are_not_waiting_days():
    p = piece("보장개시일 이후에 “마바”로 1 일 이상 입원한 때", CUT, [SPLIT])
    for days in (1, 365, 77):
        assert checks(p, 감액=HALF, **wait(days, "보장개시일")), days
    assert checks(p, 감액=HALF) == []


def test_an_unnamed_start_takes_the_days_of_the_target_in_the_reason():
    waited, free = (piece(f"약관에서 정한 보장개시일 이후에“{x}”으로 진단된 때", notes=[SPLIT]) for x in ("가나암", "다라"))
    assert checks(waited, **wait(77, "보장개시일")) == [] and any("(77일)" in x for x in checks(waited))
    assert checks(free) == []
    assert any("정하지 않음" in x for x in checks(free, **wait(77, "보장개시일")))                # 같은 특약의 다른 대상의 날수
    longer = piece("보장개시일 이후에“특정가나암”으로 진단된 때", notes=[SPLIT])
    assert checks(longer, **wait(77, "보장개시일"))                                             # 이름이 더 긴 대상
    assert checks(piece("가나암보장개시일 이후에“가나암”으로 진단된 때", notes=[SPLIT]), **wait(77, "가나암보장개시일")) == []


def test_a_start_without_days_in_the_notes_is_marked():
    p = piece("보장개시일 이후에“가나암”으로 진단된 때", notes=[f"1. 다만, 계약일로부터 {DAY} 77 일 이전에“다라”로 진단되면 납입을 면제하지 않습니다."])
    assert checks(p) == [M._NO_DAYS]
    assert checks(p, **wait(77, "보장개시일"))                                                 # 납입면제 단서의 날수를 옮긴 값
    assert checks(p, 모름=[{"칸": "면책일수", "이유": "풀이 문단에 날수가 없음"}]) == []
    for note in (NAMED, SAME_AS_MAIN):              # 이름 붙은 보장개시일을 따로 두거나 주계약과 같은 특약
        assert checks(replace(p, notes=(BASE, note))) == []


def test_zero_is_marked_when_the_reason_points_to_targets_with_different_days():
    other = TARGET.replace("가나암", "바사암").replace("77", "365")
    p = piece("보장개시일 이후에 “가나암” 또는 “바사암”으로 진단된 때", notes=[TARGET, other])
    assert any("(77, 365일)" in x for x in checks(p))
    for days in (77, 365):                                                                   # 하나로 적을 수 없는 날수
        assert any("정하지 않음" in x for x in checks(p, **wait(days, "보장개시일")))
    assert checks(replace(p, notes=(BASE, TARGET))) and checks(replace(p, notes=(BASE, TARGET)), **wait(77, "보장개시일")) == []


def test_zero_is_marked_when_the_start_in_the_reason_was_not_read():
    named, unnamed = "다라보장개시일 이후에 진단된 때", "보장개시일 이후에“자차”로 진단된 때"
    split = "\n".join(f"다라보장개시일은 계약일부터 {DAY} {n}일이 지난날의 다음날로 봅니다." for n in (77, 30))
    for reason, notes, mark in [
            (named, [NAMED, ODD], M._UNREAD_NAME),
            (named, [NAMED], M._UNREAD_NAME),                                                # 그 이름의 문장이 없음
            (named, [NAMED, split], M._SPLIT_DAYS),
            ("약관에서 정한 다라 보장개시일 이후에 진단된 때", [NAMED, split], M._SPLIT_DAYS),        # 띄어 쓴 이름
            ("“다라 보장개시일”이후에 진단된 때", [NAMED], M._UNREAD_NAME),
            (unnamed, [TARGET, ODD.replace("다라보장", "“자차”에 대한 보장")], M._UNREAD_NOTE),
            (unnamed, [TARGET, "\n".join(TARGET.replace("가나암", "자차").replace("77", n) for n in ("77", "30"))], M._SPLIT_DAYS),
            (unnamed, [SAME_AS_MAIN, ODD], M._UNREAD_NOTE),
            (unnamed, ["2. 다라보장개시일은 계약일로 합니다."], M._NO_DAYS),                      # 다른 이름을 계약일로 정했을 뿐 날수가 없음
            (unnamed, [split], M._NO_DAYS)]:                                                 # 갈린 날수가 다른 이름의 것뿐임
        assert checks(piece(reason, notes=notes)) == [mark], (reason, notes)
    twice = piece("“둘째 가나 보장개시일”이후 또는 보장개시일 이후에“자차”로 진단된 때", notes=[LATER, ODD])
    assert checks(twice, 보장개시일="둘째 가나 보장개시일") == [M._UNREAD_NOTE]
    spaced = piece("약관에서 정한 둘째 가나 보장개시일 이후에 진단된 때", notes=[LATER])
    assert checks(spaced, 보장개시일="둘째 가나 보장개시일") == []


def test_zero_is_not_marked_when_the_start_is_the_contract_day():
    at = "2. 다라보장개시일은 최초계약의 계약일로 합니다."
    assert checks(piece("다라보장개시일 이후에 진단된 때", notes=[NAMED, at])) == []
    assert checks(piece("다라보장개시일 이후에 진단된 때", notes=[NAMED, at]), **wait(77, "다라보장개시일"))
    for reason in ("보험기간 중 가나로 진단된 때", "규정 (특약의보장개시일)이 정한보장개시일 뒤에“자차”로 진단된 때"):   # 보장개시일이 없거나 빈칸 없이 이어진 앞말
        assert checks(piece(reason, notes=[NAMED])) == []
    assert checks(piece("보험기간 중 가나로 진단된 때", notes=[NAMED, ODD])) == []


def test_zero_is_marked_when_the_unread_name_ends_with_a_confirmed_name():
    """계약일로 정한 이름(다라)을 지울 때 그 이름으로 끝나는 더 긴 이름(마바다라)까지 지우지 않는다."""
    at = "2. 다라보장개시일은 계약일로 합니다."
    both = piece("다라보장개시일 또는 마바다라보장개시일 이후에 진단된 때", notes=[at, ODD.replace("다라", "마바다라")])
    assert checks(both) == [M._UNREAD_NAME]
    assert checks(piece("다라보장개시일 또는 “다라 보장개시일”이후에 진단된 때", notes=[at])) == []       # 확인한 이름만 가리키는 지급사유


def test_split_days_are_not_marked_when_the_reason_points_to_no_start():
    split = "\n".join(TARGET.replace("77", n) for n in ("77", "30"))
    assert checks(piece("“가나암”으로 진단된 때", notes=[split])) == []
    assert checks(piece("보장개시일 이후에“가나암”으로 진단된 때", notes=[split])) == [M._SPLIT_DAYS]


def test_a_start_counted_from_an_earlier_diagnosis_is_not_a_waiting_period():
    p = piece("“둘째 가나 보장개시일”이후에“둘째 가나”로 진단된 때", notes=[LATER])
    assert checks(p, 보장개시일="둘째 가나 보장개시일") == []
    assert checks(p) and checks(p, **wait(730, "둘째 가나 보장개시일"))
    both = replace(p, notes=(BASE, LATER, NAMED))                                            # 계약일부터의 날수를 따로 정한 특약
    assert checks(both, **wait(77, "둘째 가나 보장개시일")) == []
    free = replace(both, notes=(*both.notes, "7. 다라보장개시일은 계약일로 합니다."))      # 면책이 없는 이름이 함께 있어도 같다
    assert checks(free, **wait(77, "둘째 가나 보장개시일")) == []
    assert checks(both, 보장개시일="둘째 가나 보장개시일") and checks(both, **wait(77, "가나보장개시일"))


# ---------------------------------------------------------------------------
# 금액, 한도, 감액의 표기
# ---------------------------------------------------------------------------

DOUBLE = "제 1 보험기간 (가나 전): 100 만원 (다만, 1 년 미만 가나시 50 만원)\n제 2 보험기간 (가나 뒤): 200 만원"


def test_the_amount_after_the_conversion_age_is_not_taken():
    p = piece(amount=DOUBLE)
    assert checks(p, 감액=HALF) == []
    assert any("지급액만원 200" in x for x in checks(p, 지급액만원=200, 감액=HALF))
    assert checks(p, replace(MET, house_rules=False), 감액=HALF) == ["남은 숫자: 200만원"]


def test_the_basis_amount_must_be_the_one_on_the_basis_line():
    p = piece(amount="50 만원 (다만, 1 년 미만 가나시 25 만원)")
    half = [{**HALF[0], "값": 25}]
    assert checks(p, 지급액만원=50, 감액=half) == []
    assert any("기준가입금액만원 25" in x for x in checks(p, 기준가입금액만원=25, 지급액만원=50, 감액=half))
    assert checks(replace(p, notes=("기준 : 특약보험가입금액",)), 기준가입금액만원=50, 지급액만원=50, 감액=half) == ["기준 줄에 기준 가입금액의 금액이 없음"]


def test_words_beside_the_amount_do_not_leave_numbers_or_limits():
    assert checks(piece(amount=f"수술 1 회당 100 만원 ({PERCENT})"), 지급단위="1회당") == []
    assert checks(piece(amount=f"{PERCENT} 해당액 : 100만원")) == []
    ratio = {"꼴": "가입금액비율", "지급률": 100, "기준가입금액만원": None, "지급액만원": None}
    assert checks(piece(amount=f"{PERCENT} 해당액"), **ratio) == []
    visit = piece("가나로 통원한 때(통원 1회당이고 1일 1회에 한함)")
    assert checks(visit, 지급단위="1회당") == []
    assert any("한도를 가리키는 말" in x for x in checks(visit, replace(MET, house_rules=False), 지급단위="1회당"))


def test_the_total_number_of_payments_is_a_limit():
    p = piece("가나로 진단된 때 (다만, 최대 7회 지급)")
    limit = [{"앞말": "없음", "수": 7, "단위": "회"}]
    assert checks(p, 한도=limit) == [] and "최대 7회 지급" == RR.limit_phrase(limit[0], p.covers[0], M.with_rules([p], MET)[0])
    assert any("한도가 비어 있음" in x for x in checks(p))
    assert checks(p, 한도=[{**limit[0], "수": 5}]) and checks(p, replace(MET, house_rules=False), 한도=limit)


def test_one_payment_for_the_first_of_two_reasons_is_a_limit_but_a_double_fracture_is_not():
    once = [{"앞말": "없음", "수": 1, "단위": "회"}]
    p = piece("가나 또는 다라로 진단된 때 (다만, 먼저 생긴 지급사유에 대하여 1 회만 지급함)")
    assert checks(p, 한도=once) == [] and any("한도가 비어 있음" in x for x in checks(p))
    bone = piece("가나로 진단된 때 (다만, 동일한 가나로 2 가지 이상의 가나시 1 회만 지급함)")
    assert checks(bone) == [] and any("구절없음" in x for x in checks(bone, 한도=once))


def test_a_day_limit_written_only_in_the_notes_is_marked_when_missing():
    p = piece(amount="입원일수 1 일당 100 만원", notes=["주) 1. 가나라 봅니다. 5. 입원보험금은 1 회 입원당 77 일을 최고한도로 봅니다."])
    limit = {"앞말": "1회입원당", "수": 77, "단위": "일"}
    assert checks(p, 지급단위="1일당", 한도=[limit]) == []
    assert checks(p, 지급단위="1일당") == ["빠진 값: 풀이 문단에 1회 입원당 77일 한도가 있는데 한도에 없음"]
    assert any("77일 한도" in x for x in checks(p, 지급단위="1일당", 한도=[{**limit, "수": 7}]))
    assert checks(p, 지급단위="1일당", 모름=[{"칸": "한도", "이유": "가나"}]) == []
    assert checks(replace(p, covers=(replace(p.covers[0], amount="100 만원"),))) == []          # 날수로 주지 않는 세부보장


def test_a_renewal_without_the_cut_is_marked_when_missing():
    p = piece(amount=CUT, notes=[RENEWED])
    assert checks(p, 감액=HALF, 감액예외=[{"대상": "갱신계약", "자리": "주석"}]) == []
    assert checks(p, 감액=HALF) == ["빠진 값: 풀이 문단에 갱신계약에는 감액 없이 지급한다는 문장이 있는데 감액예외에 갱신계약이 없음"]
    assert checks(p, replace(MET, house_rules=False), 감액=HALF) == []
    assert checks(replace(p, notes=("5. “1 년 미만”은 최초계약의 1 년 미만이라는 뜻입니다.",)), 감액=HALF) == []


def test_a_cut_only_outside_accidents_and_a_visit_unit_are_marked_when_missing():
    p = piece(amount="100 만원 (다만, 1년 미만에 재해 이외의 원인으로 가나하면 위 금액의 50%를 줌)")
    half = [{**HALF[0], "값기준": "보험금"}]
    assert checks(p, 감액=half, 감액대상="재해 이외의 원인") == []
    assert checks(p, 감액=half) == ["빠진 값: 재해 이외의 원인일 때만 감액하는데 감액대상이 비어 있음"]
    visit = piece("가나로 통원한 날(통원 1회당이고 1일 1회에 한함)")
    assert checks(visit) == ["빠진 값: 지급사유에 통원 1회당이 있는데 지급단위가 비어 있음"] and checks(visit, 지급단위="1회당") == []


def test_a_cut_of_yearly_payments_is_checked_by_the_two_amounts():
    p = piece(amount="매년 100 만원씩 7 회 지급 (다만, 1 년 미만에 가나한 경우 50 만원씩 7 회 지급)")
    paid = {"꼴": "행없음", "행없음사유": "정기분할지급", "기준가입금액만원": None, "지급액만원": None}
    half = [{**HALF[0], "값": 50, "값기준": "보험금"}]
    assert checks(p, 감액=half, **paid) == []
    for bad in ({**half[0], "값": 40}, {**half[0], "기간": 2}):
        assert checks(p, 감액=[bad], **paid), bad
    assert checks(p, replace(MET, house_rules=False), 감액=half, **paid)
    either = piece(amount="1 년마다 100 만원씩 지급하거나 50 만원씩 지급")                      # 감액 기간의 말이 없는 두 금액
    assert any("감액 값 50%" in x for x in checks(either, 감액=half, **paid))


# ---------------------------------------------------------------------------
# 교차 검증 도구
# ---------------------------------------------------------------------------

def test_compare_uses_the_rules_when_the_pieces_file_is_of_this_layout(tmp_path):
    cover = {"보장명": "가나자금", "지급사유": "보장개시일 이후에“가나암”으로 진단된 때", "지급금액": CUT, "쪽": 1, "적용범위": ""}
    title = "무배당 가나특약"
    data = {"형식": RR.PIECES_FORMAT, "출처": {"문서": "가나_상품요약서"}, "주석": [{"쪽": 1, "형": "", "특약머리": title, "글": x} for x in (BASE, SPLIT)],
            "조각": [{"특별약관": title, "구분": "선택특약", "형": "", "첫쪽": 1, "끝쪽": 1, "주계약": False, "세부보장": [cover]}]}
    bundle = {"형식": RR.BUNDLE_FORMAT, "묶음": "N_B01", "조각": [{
        "조각번호": "R001", "쪽": [1, 1], "특약명": title, "주석": [BASE, SPLIT],
        "세부보장": [{"번호": "R001-1", "쪽": 1, "세부보장명": "가나자금", "지급사유": cover["지급사유"], "지급금액": CUT}]}]}

    def verdict(days, form="metlife"):
        data["출처"]["꼴"] = form
        value = {**AMOUNT, "감액": HALF, **wait(days, "보장개시일")}
        files = {"조각.json": data, "묶음.json": bundle,
                 **{f"{n}.json": {"형식": RR.FORMAT, "묶음": "N_B01", "판독자": n, "값": [value]} for n in ("sonnet", "opus")}}
        for name, content in files.items():
            (tmp_path / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        C.main([str(tmp_path / "묶음.json"), "--a", str(tmp_path / "sonnet.json"), "--b", str(tmp_path / "opus.json"),
                "--pieces", str(tmp_path / "조각.json"), "--out", str(tmp_path / "값.jsonl")])
        return json.loads((tmp_path / "값.jsonl").read_text(encoding="utf-8"))["자동판정"]

    assert verdict(77) == RR.CONFIRMED
    assert verdict(365) == RR.NEEDS_JUDGE                    # 감액 조건의 1년
    assert verdict(365, "kyobo") == RR.CONFIRMED             # 다른 형식은 기존 검사 그대로다


# ---------------------------------------------------------------------------
# 주계약 가입나이 표(사업방법서)의 기계 검사
# ---------------------------------------------------------------------------

AGES = """가나보험(무가나형)
가입나이 범위
보험 납입 남자(세) 여자(세)
유형 유형 최소 최대 최소 최대
- 77 세 10 년 만15 61 만15 62
- 77 세 15 년 만15 55 16 57
- 종신 종신 60 세 만15 44 만15 45
12년 갱신형 12 년 12 년 31 66 31 66
10년 갱신형 2~6 년 전기납 년 41 41
"""


def age_line(sex, term, pay, low, high):
    return {"쪽": 3, "성별": sex, "보험기간": term, "납입기간": pay, "최저나이": low, "최고나이": high, "최고나이식": ""}


def age_checks(*lines, org="METLIFE", text=AGES):
    table = {"근거쪽": 3, "근거낱말": ["무가나형"], "줄": list(lines), "한도": []}
    return RC.machine_checks(table, {"사업방법서": {3: text}}, [3, 3], org)[0]


def test_age_rows_without_the_unit_are_checked_as_a_whole_row():
    good = [age_line("남자", "77세만기", "10년납", 15, 61), age_line("여자", "77세만기", "15년납", 16, 57), age_line("여자", "종신", "60세납", 15, 45),
            age_line("구분없음", "12년", "전기납", 31, 66), age_line("남자", "12년만기", "12년납", 31, 66)]
    assert age_checks(*good) == []
    bad = [age_line("남자", "77세만기", "10년납", 15, 62),        # 여자의 최대
           age_line("남자", "77세만기", "15년납", 16, 55),        # 여자의 최소
           age_line("남자", "종신", "10년납", 15, 61),            # 다른 보험기간의 행
           age_line("구분없음", "77세만기", "10년납", 15, 61),      # 남녀가 다른 행
           age_line("여자", "10년", "전기납", 31, 41)]            # 갱신계약 표
    assert len(age_checks(*bad)) == len(bad) and all(age_checks(x) for x in bad)
    assert age_checks(good[0], text=AGES.replace("남자(세) 여자(세)", "")) != []


def test_other_companies_still_need_the_unit_beside_the_age():
    line = age_line("남자", "77세만기", "10년납", 15, 61)
    for org in (None, "NHLIFE", "DB", "KYOBO"):
        assert len(age_checks(line, org=org)) == 4, org         # 최저, 최고나이와 두 기간
    plain = "가나보험(무가나형)\n만15세~61세 77세만기 10년납"
    assert age_checks(line, org="KYOBO", text=plain) == [] and age_checks(line, text=plain) != []
