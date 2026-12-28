"""흥국생명 추출 단위에 붙이는 기준(src/postlife/extract/heungkuklife.py)과 그 기준으로 하는 기계 검사.

특약과 담보 이름, 풀이 문단, 금액은 모두 지어낸 것이다. 풀이 문단은 기계 검사의 정규식이 찾는 낱말만 남기고 문장, 기간, 비율을
지어냈다.
"""
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from postlife.extract import blocks as B
from postlife.extract import heungkuklife as H
from postlife.extract import reader_rows as RR

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

HK = B.HEUNGKUKLIFE
BASE = "[기준 : 특약가입금액 3,000만원]"
REVIVED = "(부활(효력회복)일)"            # 계약일 뒤에 붙는 말. 없어도 읽는다
COUNTED = "가나보장개시일은 계약일부터 그 날을 포함하여 40일이 되는 날의 다음날입니다."
AFTER = "피보험자가 가나보장개시일 이후에 가나로 진단된 경우"


def cover(reason=AFTER, amount="500만원", name="가나급여금", only="", n=1):
    return RR.CoverView(f"R001-{n}", name, reason, amount, 3, only)


def piece(*covers, notes=(BASE, "주) 1. " + COUNTED), title="(무)가나특약", segment="", layout=HK):
    raw = RR.PieceView(1, title, (), "선택특약", segment, 3, 3, covers or (cover(),), tuple(notes))
    return H.with_rules([raw], layout)[0]


def value(**more):
    return {**RR.DEFAULTS, "번호": "R001-1", "쪽": 3, "꼴": RR.AMOUNT, "기준가입금액만원": 3000, "지급액만원": 500, "면책일수": 40,
            "보장개시일": "가나보장개시일", **more}


def check(v, p):
    return RR.machine_checks(p.covers[0], v, p)


# ---------------------------------------------------------------------------
# 풀이 문단의 날수
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("note, expected", [
    ("주) 1. " + COUNTED, (("가나보장개시일", 40),)),
    ("이 특약의 다라(마바포함)보장개시일은 보험계약일로부터 계약일을 포함하여 만 2년이 되는 날의 다음날입니다.", (("다라(마바포함)보장개시일", 730),)),
    ("“사아보장개시일”은 계약일부터 그 날을 포함하여 3개월이 되는 날의 다음 날로 봅니다.", (("사아보장개시일", 90),)),
    (f"이 특약의 사아보장개시일은 보험계약일{REVIVED}부터 계약일을 포함하여 50일이 되는 날의 다음날이 됩니다.", (("사아보장개시일", 50),)),
    ("다만, 부활한 계약이면 부활일부터 세어 2년이 되는 날의 다음날로 바꿉니다.", ()),
    ("보험계약일로부터 1년이 되는 시점의 전일까지 가나로 진단되면 50%만 지급합니다.", ()),
])
def test_days_come_from_the_sentence_that_defines_the_start(note, expected):
    rules = piece(notes=(BASE, note)).house
    assert rules.named == expected and rules.unread is False


def test_name_with_two_different_days_or_an_unknown_sentence_is_not_used():
    two = piece(notes=(BASE, COUNTED, COUNTED.replace("40일", "80일")))
    assert two.house.named == () and two.house.unread
    odd = piece(notes=(BASE, "가나보장개시일은 가입한 날에서 40일이 지난 날로 합니다."))
    assert odd.house.named == () and odd.house.unread
    for p in (two, odd):
        assert "숫자없음: 면책일수 40 (그 특약의 풀이 문단이 그 보장개시일의 날수를 정하지 않음)" in check(value(), p)[0]
        assert any("읽지 못했는데 면책일수가 0" in m for m in check(value(면책일수=0, 보장개시일=""), p)[1])


def test_wait_must_be_the_days_of_the_start_named_in_the_reason():
    p = piece()
    assert check(value(), p) == ([], [])
    assert any("면책일수 365" in x for x in check(value(면책일수=365), p)[0])                    # 감액 기간을 면책으로 읽은 값
    assert any("낱말없음: 보장개시일" in x for x in check(value(보장개시일="다라보장개시일"), p)[0])
    assert any("면책일수가 0 (40일)" in x for x in check(value(면책일수=0, 보장개시일=""), p)[1])
    # 이름 없는 보장개시일에 같은 특약의 다른 대상의 날수를 적은 값
    plain = piece(cover("보험기간 중 보장개시일 이후에 다라가 확인된 경우"))
    assert check(value(), plain)[0] and check(value(면책일수=0, 보장개시일=""), plain) == ([], [])
    # 더 긴 이름의 꼬리는 그 이름이 아니다
    longer = piece(cover("피보험자가 큰가나보장개시일 이후에 가나로 진단된 경우"))
    assert check(value(), longer)[0]
    assert any("읽지 못했는데 면책일수가 0" in m for m in check(value(면책일수=0, 보장개시일=""), longer)[1])


def test_wait_longer_than_three_years_is_out_of_range_even_if_the_note_says_so():
    """풀이 문단의 날수, 지급사유의 이름과 모두 같아도 1,095일을 넘는 면책은 받지 않는다."""
    long, limit = (piece(notes=(BASE, COUNTED.replace("40일", years))) for years in ("4년", "3년"))
    assert long.house.named == (("가나보장개시일", 1460),) and check(value(면책일수=1460), long)[0] == ["범위: 면책일수 1460"]
    assert check(value(면책일수=1095), limit) == ([], [])


def test_start_counted_from_an_earlier_diagnosis_takes_only_the_contract_days_of_the_rider():
    later = "주) 1. 재발가나 보장개시일은 다음과 같습니다.\n- 첫째 재발가나 : 앞선 가나의 진단일부터 세어 3년이 되는 날의 다음날"
    reason = "재발가나 보장개시일 이후에 가나가 다시 확인된 경우"
    alone = piece(cover(reason), notes=(BASE, later))
    v = value(보장개시일="재발가나 보장개시일", 주의=["그밖"])
    assert check({**v, "면책일수": 0}, alone) == ([], [])
    assert check({**v, "면책일수": 1095}, alone)[0]                       # 앞선 진단일부터 센 기간은 면책이 아니다
    assert check({**v, "면책일수": 0, "보장개시일": ""}, alone)[1]         # 이름을 빠뜨리면 표시한다
    both = piece(cover(reason), notes=(BASE, later, COUNTED.replace("40일", "70일")))
    assert check({**v, "면책일수": 70}, both) == ([], []) and check({**v, "면책일수": 0}, both)[1]


def test_first_and_later_starts_in_one_reason_are_told_apart():
    notes = (BASE, COUNTED, "둘째 가나 및 셋째 가나 보장개시일은 다음과 같습니다.\n- 둘째 가나 : 첫째 가나의 진단일부터 세어 2년")
    reason = "- 가나보장개시일 이후에 첫째 가나로 진단되었을 때\n- 둘째 가나 보장개시일 이후에 둘째 가나로 진단되었을 때"
    p = piece(cover(reason), notes=notes)
    assert p.house.later == ("둘째가나보장개시일", "셋째가나보장개시일")
    assert check(value(보장개시일="가나보장개시일", 주의=["그밖"]), p) == ([], [])
    second = piece(cover(reason.split("\n")[1]), notes=notes)              # 둘째 가나만 있는 지급사유에 "가나보장개시일"은 없다
    assert set(second.house.candidates(second.covers[0].reason)) == {"둘째가나보장개시일"}


def test_start_written_with_another_name_in_the_note_keeps_the_name_of_the_reason():
    p = piece(cover("피보험자가 당뇨병보장개시일 이후에 가나로 진단된 경우"), notes=(BASE, COUNTED.replace("가나", "당뇨")))
    assert check(value(보장개시일="당뇨병보장개시일"), p) == ([], [])
    assert check(value(보장개시일="당뇨보장개시일"), p)[0] and check(value(면책일수=0, 보장개시일=""), p)[1]


@pytest.mark.parametrize("reason", [
    "피보험자가 가나보장개시일(다만, 다라의 경우 보장개시일) 이후에 가나 또는 다라로 진단된 경우",
    "피보험자가 “가나보장개시일” 이후에 “가나” 및 보장개시일 이후에 “다라”로 진단된 경우"])
def test_targets_covered_from_the_contract_day_need_a_notice(reason):
    p = piece(cover(reason))
    assert any("면책예외가 없음" in m for m in check(value(), p)[1])
    assert check(value(주의=["면책예외"]), p) == ([], [])


def test_accident_exception_of_the_start_needs_a_notice():
    p = piece(notes=(BASE, f"{COUNTED} 재해로 생긴 때에는 보험계약일{REVIVED}을 “가나보장개시일”로 합니다."))
    assert p.house.accident and any("면책예외가 없음" in m for m in check(value(), p)[1])
    assert check(value(주의=["면책예외"]), p) == ([], [])


# ---------------------------------------------------------------------------
# 기준 가입금액, 감액, 한도
# ---------------------------------------------------------------------------

def test_base_amount_is_read_from_the_lines_of_the_same_table():
    notes = ("[고급형]", "[1종]", "[기준 : 특약가입금액 8,000만원]", "[2종]", "[기준：특약가입금액 7.000만원]", "[실속형]", "[1종]", "[기준 : 특약가입금액 :600만원]", COUNTED)
    rows = [cover(only="유형(고급형, 1종)"), cover(only="유형(고급형, 2종)", n=2), cover(only="유형(실속형, 1종)", n=3)]
    p = piece(*rows, notes=notes)

    def base(c, amount):
        return [x for x in RR.machine_checks(c, value(기준가입금액만원=amount), p)[0] if "기준가입금액만원" in x]
    assert [[a for a in (600, 7, 7000, 8000) if not base(c, a)] for c in rows] == [[8000], [7000], [600]]
    assert base(cover(only="유형(다른형)"), 7000)                              # 기준 줄이 없는 표는 어떤 금액도 받지 않는다


def test_base_lines_of_each_kind_are_matched_by_the_cover_name():
    p = piece(cover(name="1종가나급여금"), cover(name="4종가나급여금", n=2), notes=("[기준 : 1종특약가입금액 30만원]", "[기준 : 4종특약가입금액 300만원]"))
    assert [[a for a in (30, 300) if p.house.base_ok(c, a)] for c in p.covers] == [[30], [300]]


def test_cut_written_in_won_can_be_quoted_with_its_cause():
    c = cover("피보험자가 보장개시일 이후에 가나했을 때", "100만원 (단, 보험계약일부터 2년 미만에 재해 이외의 까닭으로 가나하면 40만원 지급)")
    v = value(지급액만원=100, 면책일수=0, 보장개시일="", 감액=[{"기간": 2, "단위": "년", "값": 40, "값기준": "만원"}],
              감액대상="재해 이외의 까닭")
    p = piece(c)
    assert check(v, p) == ([], []) and "40만원" in RR.exception_cell(v, c, p)[0]
    assert RR.exception_cell(v, c, replace(p, house=None))[1] == ["감액대상 재해 이외의 까닭"]      # 다른 회사의 규칙은 그대로다
    assert any("감액대상이 비어 있음" in m for m in check({**v, "감액대상": ""}, p)[1])


@pytest.mark.parametrize("start", ["계약일부터", "보험계약일부터"])      # 두 표기를 모두 읽는다(_CUT_TAIL 의 "보험"은 있어도 없어도 된다)
@pytest.mark.parametrize("form", [{}, {"꼴": RR.NO_ROW, "행없음사유": "경과기간별지급률", "지급액만원": None, "기준가입금액만원": None}])
def test_cut_at_the_end_of_the_table_is_missed_when_left_out(form, start):
    tail = f"다만, {start} 2년 미만(전날까지)에 재해 이외의 까닭으로 가나했다면 위에 적은 금액의 60%만 줍니다."
    p = piece(cover(amount=f"500만원\n{tail}"))
    cut = {"감액": [{"기간": 2, "단위": "년", "값": 60, "값기준": "보험금"}], "감액대상": "재해 이외의 까닭"}
    assert check(value(**form, **cut), p) == ([], [])
    assert any("감액 단서가 있는데 감액이 비어 있음" in m for m in check(value(**form), p)[1])


def test_cut_of_a_growing_benefit_is_confirmed_by_the_next_amount():
    p = piece(cover(amount="1년 미만: 6만원\n1년 이후 5년 미만: 12만원\n5년 이후: 30만원"))
    v = value(꼴=RR.NO_ROW, 행없음사유="경과기간별지급률", 지급액만원=None, 기준가입금액만원=None)
    cut = {"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}
    assert check({**v, "감액": [cut]}, p) == ([], [])
    assert check({**v, "감액": [{**cut, "값": 40}]}, p)[0] and check({**v, "감액": [{**cut, "기간": 5}]}, p)[0]


def test_amount_columns_without_period_heads_take_the_period_of_the_guide(monkeypatch):
    monkeypatch.setattr(H, "_UNLABELED", {"(무)가나특약": ("1년 미만", "1년 이후")})
    c = cover(amount="하위 칸 1: 250만원\n하위 칸 2: 500만원")
    v = value(감액=[{"기간": 1, "단위": "년", "값": 250, "값기준": "만원"}])
    assert check(v, piece(c)) == ([], [])
    assert any("감액 기간 1년" in x for x in check(v, piece(c, title="(무)다라특약"))[0])
    whole = piece(cover())                                                   # 기간으로 갈리지 않은 행은 그대로다
    assert whole.house.view(whole.covers[0]) is whole.covers[0]


def test_payment_period_of_a_yearly_limit_needs_a_notice():
    p = piece(cover(AFTER + ", 진단확정일을 포함하여 7년 이내에 다라를 없애거나 줄이려고 의사가 권한 마바치료를 받은 때 (연간 2회에 한함)"))
    v = value(한도=[{"앞말": "연간", "수": 2, "단위": "회"}])
    assert any("그밖이 없음" in m for m in check(v, p)[1]) and check({**v, "주의": ["그밖"]}, p) == ([], [])


# ---------------------------------------------------------------------------
# 기계 검사가 볼 글을 고치는 곳과, 두 판독이 함께 빠뜨리기 쉬운 값
# ---------------------------------------------------------------------------

HALF = {"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}
NO_AMOUNT = {"꼴": RR.NO_ROW, "지급액만원": None, "기준가입금액만원": None}


def test_amounts_split_at_ten_years_are_not_a_cut():
    p = piece(cover(amount="10년 미만: 500만원\n10년 이후: 700만원"))
    v = value(**NO_AMOUNT, 행없음사유="경과기간별지급률")
    assert check(v, p) == ([], [])
    assert check({**v, "감액": [{**HALF, "기간": 10}]}, p)[0]                       # 10년을 감액 기간으로 적은 값
    assert "10년 전후로 금액이 다른데 금액 하나로 적음" in check(value(지급액만원=700), p)[1]
    alone = piece(cover(amount="10년 미만: 500만원"))                               # 두 줄이 짝을 이루지 않으면 바꾸지 않는다
    assert any("감액이 비어 있음" in m for m in check(v, alone)[1])


@pytest.mark.parametrize("said, wrong", [
    ("(최초 24회 보증지급, 최대 종신지급)", {"앞말": "최초", "수": 24, "단위": "회"}),
    ("(여러 가나가 동일재해에 의한 경우 1회에 한함, 다라 제외)", {"앞말": "없음", "수": 1, "단위": "회"})])
def test_counts_that_are_not_a_limit(said, wrong):
    p = piece(cover(f"{AFTER} {said}"))
    assert check(value(), p) == ([], [])
    assert any("구절없음: 한도" in x for x in check(value(한도=[wrong]), p)[0])
    assert said[1:5] in p.covers[0].reason                                         # 추출 단위의 글은 그대로다


def test_cut_is_confirmed_when_some_targets_get_another_share():
    amount = "1년미만: 200만원 ※다만가나로진단되었을경우가입금액의{}% 지급\n1년이후: 400만원 ※다만가나로진단되었을경우가입금액의{}%지급"
    v = value(**NO_AMOUNT, 행없음사유="항목별금액표", 감액=[HALF])
    assert check(v, piece(cover(amount=amount.format(3, 6)))) == ([], [])
    assert check(v, piece(cover(amount=amount.format(3, 9))))[0]                    # 덧붙은 비율이 줄어드는 몫이 다르다
    assert check(v, piece(cover(amount=amount.format(3, 6).split(" ※")[0] + "\n1년이후: 400만원 ※다만가나이면가입금액의6%지급")))[0]


@pytest.mark.parametrize("unit, said", [("1회당", "(수술 1회당)"), ("1회당", "(내원1회당)"), ("1일당", "(1일당, 40일 한도)"), ("1일당", "(간병인 사용 1일당)")])
def test_unit_at_the_end_of_the_reason_is_missed_when_left_out(unit, said):
    p = piece(cover(f"{AFTER} {said}"))
    limit = [{"앞말": "없음", "수": 40, "단위": "일"}] if "한도" in said else []
    assert check(value(지급단위=unit, 한도=limit), p) == ([], [])
    assert any("지급단위가 비어 있음" in m for m in check(value(한도=limit), p)[1])
    assert check(value(**NO_AMOUNT, 행없음사유="그밖", 한도=limit), p) == ([], [])      # 금액 없는 급부는 지급단위를 적지 않는다
    assert check(value(한도=limit, 모름=[{"칸": "지급단위", "이유": "읽지 못함"}]), p) == ([], [])


def test_days_per_admission_are_not_a_unit():
    p = piece(cover(f"{AFTER} (1회 입원당 40일 한도)"))
    assert check(value(한도=[{"앞말": "1회입원당", "수": 40, "단위": "일"}]), p) == ([], [])


def test_refund_of_premiums_in_the_first_years_must_be_left_unknown():
    p = piece(cover(amount="가나를 원인으로: 100만원\n다라를 원인으로: 50만원\n다만, 계약일로부터 3년 미만에 다라하면 이미 납입한 보험료 지급"))
    v = value(**NO_AMOUNT, 행없음사유="조건별지급률")
    assert any("감액이 모름이 아님" in m for m in check(v, p)[1])
    assert check({**v, "모름": [{"칸": "감액", "이유": "비율로 적을 수 없음"}]}, p) == ([], [])


def test_cut_that_lasts_for_the_payment_period_needs_a_notice():
    reason = AFTER + ", 진단확정일을 포함하여 7년 이내에 마바치료를 받은 때 (연간 2회에 한함)"
    note = "주) 1. 첫해에 가나가 확인되면 반만 주고, 줄어든 금액을 보험금 지급기간 동안 적용하기로 합니다."
    v = value(한도=[{"앞말": "연간", "수": 2, "단위": "회"}], 주의=["그밖"], 감액=[{**HALF, "값": 250, "값기준": "만원"}])
    amount = "1년 미만: 250만원\n1년 이후: 500만원"
    p = piece(cover(reason, amount), notes=(BASE, COUNTED, note))
    assert any("지급기간중감액이 없음" in m for m in check(v, p)[1])
    assert check({**v, "주의": ["그밖", "지급기간중감액"]}, p) == ([], [])
    assert check(v, piece(cover(reason, amount))) == ([], [])                      # 그 문장이 없는 특약
    other = piece(cover(AFTER, amount), notes=(BASE, COUNTED, note))               # 같은 특약에서 지급기간이 없는 줄
    assert check({**v, "한도": [], "주의": []}, other) == ([], [])


def test_later_start_total_days_and_named_base_need_a_notice():
    later = "재발가나 보장개시일은 다음과 같습니다.\n- 첫째 재발가나 : 앞선 진단일부터 세어 3년"
    total = "한 번 입원하면 40일까지 셉니다. 누적 지급일수가 200일을 초과하면 그 뒤로는 주지 않습니다."
    cases = [(piece(cover("재발가나 보장개시일 이후에 가나가 다시 확인된 경우"), notes=(BASE, later)),
              value(면책일수=0, 보장개시일="재발가나 보장개시일")),
             (piece(notes=(BASE, COUNTED, total)), value()),
             (piece(cover(only="유형(5천만원형)"), notes=("[5천만원형]", BASE, COUNTED)), value())]
    for p, v in cases:
        [mark] = check(v, p)[1]
        assert "그밖이 없음" in mark and check({**v, "주의": ["그밖"]}, p) == ([], [])
    same = piece(cover(only="유형(연간 3천만원 한도형)"), notes=("[연간 3천만원 한도형]", BASE, COUNTED))
    assert check(value(), same) == ([], [])


# ---------------------------------------------------------------------------
# 갱신 여부와 다른 회사
# ---------------------------------------------------------------------------

def test_riders_of_the_renewal_section_are_renewal_without_the_mark():
    def years(p):
        import load_reader_product as L
        return L.renewal_years([p], 20, [])
    assert years(piece(segment="갱신형")) == {"(무)가나특약": 20}
    assert years(piece(segment="비갱신형")) == years(piece()) == {}
    assert years(piece(title="(무)가나특약(갱신형)Ⅱ", segment="비갱신형")) == {"(무)가나특약(갱신형)Ⅱ": 20}


def test_only_this_company_gets_the_rules():
    import compare_readers as CR
    import load_reader_product as L
    raw = RR.PieceView(1, "(무)가나특약", (), "선택특약", "갱신형", 3, 3, (cover(),), (BASE, COUNTED))
    for name, layout in L.LAYOUTS.items():
        [got] = H.with_rules([raw], layout)
        assert (got.house is not None and got.renewal is True) if name == "heungkuklife" else got is raw, name
    [shown] = CR.with_layout([raw], HK)
    assert isinstance(shown.house, H.HeungkukRules)
    assert RR.cover_fingerprint(shown, shown.covers[0]) == RR.cover_fingerprint(raw, raw.covers[0])      # 붙인 값은 지문에 들어가지 않는다
