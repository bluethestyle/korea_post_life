"""시사점(site/insights.py): 지급 형태 꼬리표, 조건 우열, 시사점 네 유형과 범위 차이, 검토 대기 빼기."""
import itertools
import json
import re
from collections import Counter
from pathlib import Path

import pytest

from postlife import config
from postlife.schema import TABS
from postlife.site import compare as C
from postlife.site import insights as I
from postlife.site.model import Data, load
from postlife.site.relations import Relations
from postlife.validate import NO_AMOUNT_BASES, check_rows

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"


# ---------- 지급 형태 꼬리표 ----------
def labels(text):
    return [t.label for t in I.pay_tags(text)]


@pytest.mark.parametrize("text, expected", [
    ("최초 1회한", ["최초 1회"]),
    ("최초1회한 지급", ["최초 1회"]),
    ("암, 갑상선암, 기타피부암 또는 대장점막내암 중 최초 1회에 한함", ["최초 1회"]),
    ("연간 1회한", ["연간 1회"]),
    ("연 1회한", ["연간 1회"]),
    ("최초 진단확정일로부터 최대 10년간, 매년 1회를 한도로 지급(최대 10회 지급)", ["연간 1회"]),
    ("매년, 10년", ["매년"]),
    ("수술 1회당", ["수술 1회당"]),
    ("1회당", ["1회당"]),
    ("재해 사고일자당 1회한", ["사고 1회당"]),
    ("1일 이상 입원일수 1일당, 120일 한도", ["1일당(120일 한도)"]),
    ("3일 초과 입원일수 1일당, 60일 한도", ["1일당(4일째부터, 60일 한도)"]),
    ("1회 입원당 30일을 최고 한도로 합니다.", ["1일당(30일 한도)"]),
    ("30일을 한도로 입원1일당 일당 지급", ["1일당(30일 한도)"]),
    ("간병인 사용 1일 기준", ["1일당"]),
    ("1회당, 1일 1회한, 연간 30회한", ["연간 30회", "1회당", "1일당"]),
    ("연간 총 지급액은 5천만원을 한도로 함 / 각 치료행위별로 각각의 지급방식에 따라 약관에서 정한 금액을 지급", ["연간 5천만원 한도"]),
    ("500만원 한도 / 안면부 1cm당 14만원", ["500만원 한도"]),
    ("「수술회차별 체증 금액」 / 매 회당 30%씩 체증한 금액을 말함(최대 5회)", ["체증"]),
    ("2년주기", ["2년 주기"]),                                         # 재진단 주기(직전 진단일부터 N년)
    ("보험기간 중 3회에 한하여 / 1년주기", ["1년 주기(3회 한도)"]),    # 보험기간 중 지급 횟수를 함께 담는다
    ("2회한 지급 / 특정진단비(3년 주기, 2회한)", ["3년 주기(2회 한도)"]),
    ("연간 1회한 / 2년주기", ["연간 1회", "2년 주기"]),                 # 연간 횟수는 보험기간 중 횟수로 읽지 않는다
    ("1일 1회한 / 3년주기", ["1일당", "3년 주기"]),
    ("해당 장해지급률", ["읽지 못함"]),
    ("", []),
    (None, []),
])
def test_pay_tags(text, expected):
    assert labels(text) == expected


@pytest.mark.parametrize("text", ["1회한", "각 1회한", "각각1회한", "각각 1 회한", "세부보장별 1회한"])
def test_once_without_a_leading_word_is_first_once(text):
    """2026-12-29 보완 T1: 문구 전체가 앞말 없는 1회한이면 최초 1회. 끄면 읽지 못함이다."""
    assert I.pay_tags(text) == I.pay_tags("최초 1회한")
    assert I.compare_pay("최초 1회한", text)["판정"] == I.SAME
    I.OFF.add("T1")
    try:
        assert labels(text) == ["읽지 못함"] and I.compare_pay("최초 1회한", text)["사유"] == I.HOLD_UNREAD
    finally:
        I.OFF.discard("T1")
    with I.before_revision_1229():
        assert labels(text) == ["읽지 못함"]


ONLY_ONCE = ["1회에 한하여", "1 회에 한하여", "각각 1회에 한하여", "각각1회에 한하여", "1회에 한함"]


@pytest.mark.parametrize("text", ONLY_ONCE)
def test_only_once_without_a_leading_word_is_first_once(text):
    """2026-12-30 보완 T4: 문구 전체가 앞말 없는 1회에 한하여, 1회에 한함이면 최초 1회. 끄면 읽지 못함이고, T1 의 스위치와는 따로다."""
    assert I.pay_tags(text) == I.pay_tags("최초 1회한")
    assert I.compare_pay("최초 1회한", text)["판정"] == I.SAME
    I.OFF.add("T4")
    try:
        assert labels(text) == ["읽지 못함"] and I.compare_pay("최초 1회한", text)["사유"] == I.HOLD_UNREAD
        assert labels("각각1회한") == ["최초 1회"]
    finally:
        I.OFF.discard("T4")
    with I.before_revision_1230():
        assert labels(text) == ["읽지 못함"]
    with I.before_revision_1229():
        assert labels(text) == ["최초 1회"]


@pytest.mark.parametrize("text, expected", [
    ("연간 1회에 한하여", ["연간 1회"]),
    ("각각 연간 1회에 한하여", ["연간 1회"]),
    ("최초 1회에 한하여", ["최초 1회"]),
    ("1일 1회에 한함", ["1일당"]),
    ("동일 질환당 1회에 한함", ["읽지 못함"]),                          # "동일 질병당 1회에 한함"은 2026-12-31 보완 T7 로 읽는다
    ("동일재해당 1회에 한함", ["읽지 못함"]),
    ("월간 1회에 한함", ["읽지 못함"]),
    ("3회에 한하여", ["읽지 못함"]),
    ("11회에 한하여", ["읽지 못함"]),
    ("1회에 한하여 / 해당 장해지급률", ["읽지 못함"]),                  # 다른 말이 함께 있음
    ("각각 1회에 한함", ["읽지 못함"]),                                # 약관을 확인하지 않은 표기(주간 마감 자료에 없음)
])
def test_only_once_with_other_words_is_read_as_before(text, expected):
    assert labels(text) == expected
    with I.before_revision_1230():
        assert labels(text) == expected


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_only_once_rule_changes_no_other_limit_in_the_snapshot():
    """주간 마감 자료의 지급횟수제한 값 전체에서 T4 로 꼬리표가 달라지는 것은 대상 표기뿐이고, 모두 읽지 못함에서 최초 1회가 된다."""
    rows = (SNAPSHOT / "sys_급부.jsonl").read_text(encoding="utf-8").splitlines()
    limits = {json.loads(line)["지급횟수제한"] or "" for line in rows if line}
    after = {t: labels(t) for t in limits}
    with I.before_revision_1230():
        before = {t: labels(t) for t in limits}
    changed = {t for t in limits if before[t] != after[t]}
    packed = {"".join(t.split()) for t in ONLY_ONCE}
    assert changed == {t for t in limits if "".join(t.split()) in packed}
    assert all((before[t], after[t]) == (["읽지 못함"], ["최초 1회"]) for t in changed)


@pytest.mark.parametrize("text, expected", [
    ("월간 1회한", ["읽지 못함"]),                                     # 다른 기간의 횟수
    ("5회한", ["읽지 못함"]),
    ("하나의 보복운전당 1회에 한하여", ["읽지 못함"]),
    ("연간 1회한", ["연간 1회"]),
    ("1일 1회한", ["1일당"]),
    ("1회한 / 해당 장해지급률", ["읽지 못함"]),                          # 다른 말이 함께 있음
])
def test_once_with_other_words_is_not_first_once(text, expected):
    assert labels(text) == expected


@pytest.mark.parametrize("text", [
    "사고당", "1사고당 / × 지급률", "수술당 1회", "동일한 가나병당 1회한", "동일한 질병당 2회한", "1질병당",
    "동일재해당 1회에 한함", "하나의 보복운전당 1회에 한하여"])
def test_once_per_accident_or_disease_is_held(text):
    """약관을 확인하지 않았거나 다른 말이 함께 있는 표기는 수술 1회당과 같은 지급 형태로 읽지 않고 판정 보류로 둔다(2026-12-29). 2026-12-29 에
    함께 두었던 1사고당과 동일한 질병당 1회는 단위가 다르면 다름으로 두는 규칙과 함께 읽게 되어(2026-12-31 보완 T6, T7, T8) 아래 테스트로 옮겼다."""
    assert labels(text) == ["읽지 못함"]
    out = I.compare_pay("수술 1회당", text)
    assert out["판정"] == I.HOLD and out["사유"] == I.HOLD_UNREAD


def test_once_per_accident_wording_read_before_1229_differs_from_per_surgery():
    """2026-12-29 전부터 회당으로 읽던 표기도 단위가 사고라 수술 1회당과 다름이다(후속 확인 항목이던 것을 2026-12-31 보완 T8 로 정함. 그 전에는
    같음이었다). 꼬리표는 그대로다."""
    assert labels("동일한 재해사고당 1회") == ["사고 1회당"]
    assert I.compare_pay("수술 1회당", "동일한 재해사고당 1회")["판정"] == I.DIFF
    with I.before_revision_1231():
        assert I.compare_pay("수술 1회당", "동일한 재해사고당 1회")["판정"] == I.SAME


def test_revision_1229_rules_can_be_switched_off_for_comparison():
    assert set(I.REVISION_1229) == {"T1", "T3"} and not set(I.REVISION_1229) & {*I.REVISION_1223, *I.REVISION_1224}
    with pytest.raises(RuntimeError):
        with I.before_revision_1229():
            assert I.OFF == set(I.REVISION_1229)
            raise RuntimeError
    assert I.OFF == set()


def test_revision_1230_rules_can_be_switched_off_for_comparison():
    assert set(I.REVISION_1230) == {"T4"}
    assert not set(I.REVISION_1230) & {*I.REVISION_1223, *I.REVISION_1224, *I.REVISION_1229, *I.REVISION_1229_2}
    with pytest.raises(RuntimeError):
        with I.before_revision_1230():
            assert I.OFF == set(I.REVISION_1230)
            raise RuntimeError
    assert I.OFF == set()


# ---------- 2026-12-31 보완(T5~T13. 지급 횟수 문구) ----------
def tagged(limit, kind=None, std=None, name="시험급부"):
    """담보까지 보고 읽는 꼬리표(view_tags)의 글. kind 는 확정 표준담보의 급부유형, std 는 그 ID 다."""
    return [t.label for t in I.view_tags({"limit": limit, "stdType": kind, "std": std, "name": name})]


def test_revision_1231_rules_can_be_switched_off_for_comparison():
    others = {*I.REVISION_1223, *I.REVISION_1224, *I.REVISION_1229, *I.REVISION_1229_2, *I.REVISION_1230}
    assert {f"T{n}" for n in range(5, 14)} <= set(I.REVISION_1231) and not set(I.REVISION_1231) & others
    with pytest.raises(RuntimeError):
        with I.before_revision_1231():
            assert I.OFF == set(I.REVISION_1231)
            raise RuntimeError
    assert I.OFF == set()


@pytest.mark.parametrize("text", ["× 해당 장해지급률", "해당 장해지급률", "× 장해지급률", "× 후유장해지급률", "× 지급률",
                                  "가입금액의 3% - 100%", "가입금액의 3% ~ 100%"])
def test_disability_rate_wording_is_read_for_disability_coverage(text):
    """T5: 장해 담보의 급부이고 문구 전체가 장해지급률을 곱한다는 뜻뿐이면 장해지급률 비례. 담보를 모르면 읽지 않고, 끄면 읽지 못함이다."""
    assert tagged(text, "장해") == [I.RATE]
    assert tagged(text) == tagged(text, "치료") == labels(text) == ["읽지 못함"]
    assert tagged(text, "장해", name="상해80%미만후유장해") == ["읽지 못함"]           # 보장하는 지급률의 범위가 다르다
    with I.before_revision_1231():
        assert tagged(text, "장해") == ["읽지 못함"]


@pytest.mark.parametrize("text, expected", [
    ("1사고당 / × 지급률", ["읽지 못함"]),
    ("가입금액의 20% ~ 100%", ["읽지 못함"]),
    ("× 해당 장해지급률, 같은 재해의 장해지급률은 100%를 한도로 함", ["읽지 못함"]),        # 다른 말이 함께 있음
    ("1회에 한하여 / 해당 장해지급률", ["읽지 못함"]),
    ("× 해당 장해지급률, 최초 2회한", ["읽지 못함"]),
    ("최초 1회한", ["최초 1회"]),
    ("", []),
])
def test_disability_coverage_with_other_wording_is_read_as_before(text, expected):
    assert tagged(text, "장해") == expected == labels(text)


def test_disability_rate_is_compared_only_with_itself():
    def rate(text):
        return {"limit": text, "stdType": "장해"}
    out = I.compare_view_pay(rate("× 해당 장해지급률"), rate("가입금액의 3% - 100%"))
    assert (out["판정"], out["기준"], out["상대"], out["사유"]) == (I.SAME, I.RATE, I.RATE, None)
    # 다른 지급 형태와는 다름이고 우열을 내지 않는다
    for text in ("최초 1회한", "연간 1회한", "사고 1회당"):
        assert I.compare_view_pay(rate("× 장해지급률"), rate(text))["판정"] == I.DIFF, text
    assert I.compare_view_pay(rate("× 장해지급률"), rate(None))["판정"] == I.HOLD


@pytest.mark.parametrize("std", ["STD_DT_INJURY", "STD_DT_GENERAL", "STD_DT_INJURY_TRAFFIC", "STD_DT_CANCER"])
@pytest.mark.parametrize("text", [None, "", "  "])
def test_death_coverage_without_wording_is_first_once(std, text):
    """T9: 사망 담보 넷의 빈 문구는 최초 1회. 끄면 문구 없음이다."""
    assert I.view_tags({"limit": text, "std": std, "stdType": "사망"}) == I.pay_tags("최초 1회한")
    ours, theirs = {"limit": text, "std": std}, {"limit": "1회에 한함", "std": std}
    assert I.compare_view_pay(ours, theirs)["판정"] == I.SAME
    with I.before_revision_1231():
        assert tagged(text, "사망", std) == [] and I.compare_view_pay(ours, theirs)["사유"] == I.HOLD_NO_TEXT


def test_blank_wording_of_other_coverage_is_still_no_wording():
    others = [("STD_DT_DISEASE", "사망"), ("STD_DT_DISEASE3", "사망"), ("STD_DT_INJURY_NONTRAFFIC", "사망"),
              ("STD_DS_INJURY", "장해"), (None, None)]
    assert all(tagged("", kind, std) == [] for std, kind in others)
    assert I.compare_pay("", "최초 1회한")["사유"] == I.HOLD_NO_TEXT                    # 담보를 모르는 문구
    assert tagged("× 지급률", "사망", "STD_DT_INJURY") == ["읽지 못함"]                 # 문구가 있으면 문구를 읽는다


@pytest.mark.parametrize("text, expected", [
    ("암종별 각각 1회한", "최초 1회한"), ("암종별 각각1회한", "최초 1회한"),                 # T10
    ("매 수술시", "수술 1회당"), ("매 내원시마다", "내원 1회당"),                           # T11
])
def test_other_whole_wordings_read_as_a_known_form(text, expected):
    """T10, T11: 문구 전체가 정해 둔 표기이면 뜻이 같은 표기와 같게 읽는다. 끄면 읽지 못함이다."""
    assert I.pay_tags(text) == I.pay_tags(expected) and labels(text) != ["읽지 못함"]
    with I.before_revision_1231():
        assert labels(text) == ["읽지 못함"]


@pytest.mark.parametrize("text, expected", [
    ("기타피부암 또는 갑상선암 각각 1회한", ["읽지 못함"]),
    ("암종별 각각 연간 1회한", ["연간 1회"]),
    ("암종별 각각 2회한", ["읽지 못함"]),
    ("매 수술시마다", ["읽지 못함"]),                                  # 약관을 확인하지 않은 표기
    ("매회 지급", ["읽지 못함"]),
    ("매 내원시", ["읽지 못함"]),
])
def test_wordings_close_to_t10_and_t11_are_read_as_before(text, expected):
    assert labels(text) == expected
    with I.before_revision_1231():
        assert labels(text) == expected


DISEASE_ONCE = ["동일한 질병당 1회한", "동일 질병당 1회한", "동일한 질병당 1회에 한함", "동일 질병당 1회에 한함", "동일한 질병당 1회를 한도로 함"]


@pytest.mark.parametrize("text, expected", [
    ("1사고당", "사고 1회당"), ("1사고당 또는 하나의 질병당", "사고 또는 질병 1회당"), ("사고 또는 질병 1회당", "사고 또는 질병 1회당"),
    *((t, "질병 1회당") for t in DISEASE_ONCE)])
def test_once_per_accident_or_disease_is_read_with_its_unit(text, expected):
    """T6, T7: 문구 전체가 정해 둔 표기이면 회당 꼬리표로 읽고 단위를 글에 적는다. 수술 1회당과는 T8 로 다름이다. 끄면 이전과 같다."""
    assert labels(text) == [expected]
    assert {t.key for t in I.pay_tags(text)} == {(I.PER_EVENT,)}
    for base, other in (("수술 1회당", text), (text, "수술 1회당")):
        out = I.compare_pay(base, other)
        assert (out["판정"], out["사유"]) == (I.DIFF, None)
    with I.before_revision_1231():
        # "사고 또는 질병 1회당"은 전부터 말 없는 1회당으로 읽던 표기다
        assert labels(text) == (["1회당"] if text.startswith("사고") else ["읽지 못함"])


def test_once_per_disease_without_a_head_word_is_a_disease_unit():
    """T16: "질병 1회당"은 단위를 모르는 1회당이 아니라 질병 1회당이라 수술 1회당과 다름이다. 끄면 1회당이고 같음이다. 질병 앞에 다른 말이 이어지면 전과 같다."""
    for text in ("질병 1회당", "질병1회당 지급", "하나의 질병 1회당", "동일한 질병 1회당"):
        assert labels(text) == ["질병 1회당"]
        assert I.compare_pay("수술 1회당", text)["판정"] == I.compare_pay(text, "최초 1회한")["판정"] == I.DIFF
        assert I.compare_pay(text, "동일한 질병당 1회한")["판정"] == I.SAME
    assert labels("질병 1회당 / 연간 3회한") == ["연간 3회", "질병 1회당"]
    assert labels("질병 수술 1회당") == ["수술 1회당"]
    for text in ("재해 또는 질병 1회당", "재해 및 질병 1회당", "1회당"):
        assert labels(text) == ["1회당"] and I.compare_pay("수술 1회당", text)["판정"] == I.SAME
    I.OFF.add("T16")
    try:
        assert labels("질병 1회당") == ["1회당"] and I.compare_pay("수술 1회당", "질병 1회당")["판정"] == I.SAME
    finally:
        I.OFF.discard("T16")


@pytest.mark.parametrize("text", [
    "재해/질병 1회당", "재해, 질병 1회당", "사고 / 질병 1회당", "상해/질병 1회당", "하나의 재해 또는 하나의 질병 1회당", "동일한 재해, 동일한 질병 1회당",
    "골절/질병 1회당", "질병/재해 1회당", "질병 1회당, 재해 1회당", "재해 1회당 / 질병 1회당"])
def test_once_per_disease_written_with_another_cause_has_no_unit(text):
    """T16: 질병과 함께 재해, 사고, 상해 같은 다른 원인이 적힌 표기는 질병 단위로 읽지 않는다. 규칙을 껐을 때와 같이 단위를 모르는 1회당이다."""
    assert labels(text) == ["1회당"]
    assert I.compare_pay("수술 1회당", text)["판정"] == I.compare_pay(text, "수술 1회당")["판정"] == I.SAME
    I.OFF.add("T16")
    try:
        assert labels(text) == ["1회당"]
    finally:
        I.OFF.discard("T16")


def test_once_per_disease_after_an_annual_count_is_a_disease_unit():
    for text in ("연간 3회한 / 질병 1회당", "연간 3회, 동일한 질병 1회당"):
        assert labels(text) == ["연간 3회", "질병 1회당"]


def test_accident_or_disease_wording_with_other_counts_is_read_as_before():
    for text, expected in (("동일한 질병당 연간 1회한", "연간 1회"), ("1사고당 / 연간 3회한", "연간 3회"), ("1사고당 또는 1일당", "1일당")):
        assert labels(text) == [expected]
        with I.before_revision_1231():
            assert labels(text) == [expected]


@pytest.mark.parametrize("base, other, verdict", [
    ("사고 1회당", "1사고당", I.SAME),
    ("재해 사고일자당 1회한", "1사고당 또는 하나의 질병당", I.SAME),       # 겹치는 단위가 있다
    ("사고 1회당", "1회당", I.SAME),                                # 한쪽의 단위를 모른다
    ("사고 1회당", "진단 1회당", I.SAME),
    ("수술 1회당", "1회당", I.SAME),
    ("1사고당", "동일한 질병당 1회한", I.DIFF),
    ("1사고당", "수술 1회당", I.DIFF),
    ("수술 1회당 / 동일사고당 1회한", "수술 1회당", I.DIFF),             # 사고당 1회가 함께 있으면 사고 단위다
    ("수술 1회당 / 동일사고당 1회한", "1사고당", I.SAME),
    ("1사고당", "최초 1회한", I.BETTER),                            # 전부터 읽던 사고 1회당과 같다
    ("동일한 질병당 1회한", "최초 1회한", I.DIFF),                     # 질병 단위와 최초 1회는 우열을 내지 않는다
    ("최초 1회한", "동일한 질병당 1회한", I.DIFF),
    ("1사고당", "", I.HOLD),
    ("1사고당", "수술당 1회", I.HOLD),
])
def test_units_of_the_paid_event_decide_whether_forms_are_the_same(base, other, verdict):
    assert I.compare_pay(base, other)["판정"] == verdict


def test_units_differ_counts_as_another_condition_beside_the_representative():
    """대표 급부와 단위만 다른 급부도 조건이 다른 급부로 센다(Holding.other_line_ids, 담보 비교 표의 셀). 조건의 열쇠는 그대로다."""
    surgery, accident, plain = view(limit="수술 1회당"), view(limit="사고 1회당"), view(limit="1회당")
    assert I.condition_signature(surgery) == I.condition_signature(accident) == I.condition_signature(plain)
    assert I.condition_differs(surgery, accident) and not I.condition_differs(surgery, plain)
    assert not I.condition_differs(plain, accident) and I.condition_differs(surgery, view(limit="수술 1회당", wait=90))
    with I.before_revision_1231():
        assert not I.condition_differs(surgery, accident)


CARRIED = "연간 1회, 미사용 한도 이연(최대 5회)"
EACH = "각 치료행위별로 연간 1회에 한함"


@pytest.mark.parametrize("text, expected", [(CARRIED, CARRIED), (EACH, "치료행위별 연간 1회")])
def test_annual_count_that_can_pay_more_than_once_a_year_differs_from_annual_once(text, expected):
    """T12, T13: 한 해에 여러 번 지급될 수 있는 표기는 연간 1회와 다름이고 우열을 내지 않는다. 끄면 연간 1회로 읽는다."""
    assert labels(text) == [expected]
    assert I.compare_pay(text, text)["판정"] == I.SAME
    for base, other in ((text, "연간 1회한"), ("연간 1회한", text), (text, "수술 1회당"), (CARRIED, EACH)):
        assert I.compare_pay(base, other)["판정"] == I.DIFF, (base, other)
    with I.before_revision_1231():
        assert labels(text) == ["연간 1회"]


def test_carried_limit_and_first_once_are_not_ranked():
    assert I.compare_pay(CARRIED, "최초 1회한")["판정"] == I.compare_pay("최초 1회한", CARRIED)["판정"] == I.DIFF
    assert I.compare_pay(CARRIED, CARRIED.replace("5", "3"))["판정"] == I.DIFF


@pytest.mark.parametrize("text, expected", [
    ("연간 1회 이연", ["읽지 못함"]),                                 # 이연이 있는데 정해 둔 형식이 아니면 읽지 않는다
    ("연간 1회, 미사용 한도 이연", ["읽지 못함"]),
    ("연간 1회", ["연간 1회"]),
    ("치료구분별 각각 연간1회한", ["연간 1회"]),
    ("치료별 각각 연간 1회한", ["연간 1회"]),
    ("각 치료행위별 연간 1회에 한하여", ["연간 1회"]),
    ("각 치료행위별로 연간 1회에 한함 / 연간 5천만원을 한도로 함", ["연간 1회", "연간 5천만원 한도"]),
])
def test_wordings_close_to_t12_and_t13(text, expected):
    assert labels(text) == expected


CANCER_MAJOR = "STD_CA_TX_MAJOR"
APART = ["각 치료행위별 연간 1회에 한하여", "각 치료행위 별 연간 1회에 한하여", "각 치료행위별 연간1회", "치료별 각각 연간 1회한", "치료별 연간 1회한",
         "치료구분별 각각 연간1회한", "세부보장별 연간1회한", "세부보장별 각각 연간1회", "암수술치료 또는 암특정치료 각각 연간 1회한"]


def treatment(limit, std=CANCER_MAJOR, name="가나암 주요치료비"):
    return {"limit": limit, "std": std, "stdType": "치료", "name": name}


@pytest.mark.parametrize("text", APART)
def test_annual_count_for_each_treatment_is_read_on_a_benefit_covering_several_treatments(text):
    """T15: 여러 치료를 보장하는 담보의 급부이고 문구 전체가 치료마다 연간 횟수를 센다는 뜻뿐이면 치료행위별 연간 N회다. T13 의 표기와 같고 치료 종류와
    관계없는 연간 1회와는 다름이다(우열 없음). 끄면 연간 1회다."""
    ours, each = treatment("연간 1회, 최대 10회(진단 뒤 10년 이내, 보험연도 기준)"), treatment(EACH)
    assert tagged(text, "치료", CANCER_MAJOR) == ["치료행위별 연간 1회"]
    assert I.compare_view_pay(treatment(text), each)["판정"] == I.SAME
    for base, other in ((ours, treatment(text)), (treatment(text), ours)):
        out = I.compare_view_pay(base, other)
        assert (out["판정"], out["사유"]) == (I.DIFF, None)
    assert I.compare_view_pay(treatment(text), treatment(text.replace("1", "2")))["판정"] == I.DIFF
    assert I.compare_view_pay(treatment(text), treatment("최초 1회한"))["판정"] == I.BETTER          # 되풀이 지급과 최초 1회의 우열은 그대로다
    assert I.condition_differs(treatment("연간 1회한"), treatment(text))
    I.OFF.add("T15")
    try:
        assert tagged(text, "치료", CANCER_MAJOR) == ["연간 1회"] and I.compare_view_pay(ours, treatment(text))["판정"] == I.SAME
    finally:
        I.OFF.discard("T15")


def test_annual_count_of_one_treatment_or_with_another_limit_is_read_as_before():
    """T15 가 읽지 않는 것: 치료 한 가지의 담보나 급부, 다른 한도가 함께 적힌 문구, 치료가 아닌 것(암 구분, 기관, 수술코드)마다 세는 문구, 무엇마다인지
    적지 않은 문구, 담보를 모르는 문구."""
    annual = ["연간 1회"]
    for text in APART:
        assert labels(text) == tagged(text, "치료", "STD_CA_TX_RADIO") == tagged(text) == annual
        assert tagged(text, "치료", "STD_CV_TX_MAJOR", "가나질환 중환자실치료") == annual
    for text in ("해당 암구분별 각각 연간 1회한", "기관별 각각 연간1회한", "검사구분별 각각 연간1회한", "하나의 수술코드당 연간 1회에 한하여", "각각 연간1회한",
                 "각 연간1회한", "연간 1회한"):
        assert tagged(text, "치료", CANCER_MAJOR) == annual
    mixed = "각 치료행위별 연간 1회에 한하여 / 수술은 수술 1회당 지급하며, 항암방사선치료, 항암약물치료는 각각 연간 1회에 한하여 지급함"
    assert tagged(mixed, "치료", CANCER_MAJOR) == labels(mixed) == ["연간 1회", "수술 1회당"]
    assert tagged("각 치료행위별 연간 1회에 한하여 / 연간 5천만원을 한도로 함", "치료", CANCER_MAJOR) == ["연간 1회", "연간 5천만원 한도"]


@pytest.mark.parametrize("name", ["가나암주요치료비(치료별 연간1회한)", "수술 및혈전용해치료(가나질환)", "가나질환 치료비(혈전제거치료 또는 혈전용해치료)"])
def test_each_without_its_unit_needs_a_benefit_name_that_tells_treatments(name):
    """T15: "각각 연간1회한"은 급부명이 치료마다임을 밝힐 때만 읽는다. "각 연간1회한"은 문서에서 치료마다인 표기를 확인하지 못해 읽지 않는다."""
    for text in ("각각 연간1회한", "각각 연간 1회"):
        assert tagged(text, "치료", CANCER_MAJOR, name) == ["치료행위별 연간 1회"]
    assert tagged("각 연간1회한", "치료", CANCER_MAJOR, name) == tagged("각각 연간1회한", "치료", "STD_CA_TX_RADIO", name) == ["연간 1회"]
    assert tagged("각각 연간1회한", "치료", CANCER_MAJOR, "가나치료비(연간체증형)(특정혈전치료)") == ["연간 1회"]       # 그해의 치료 횟수마다인 급부


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_benefits_read_as_annual_for_each_treatment_in_the_snapshot():
    """T15: 우체국 급부에는 치료마다 세는 표기가 없고, 치료 한 가지만 보장하는 급부는 읽지 않는다."""
    data = load(SNAPSHOT, "all", "all")
    assert set(I.TREATMENT_BUNDLES) <= set(data.std) and all("주요치료비" in data.std[s]["표준담보명"] for s in I.TREATMENT_BUNDLES)
    read = [v for v in map(data.benefit_view, data.benefits) if any(I.EACH_TREATMENT in t.key for t in I.view_tags(v))]
    assert read and not any(v["id"].startswith("EPOST_") or "중환자실치료" in v["name"] or v["std"] not in I.TREATMENT_BUNDLES for v in read)


BENIGN = "STD_CM_SURG_BENIGN"
BY_GRADE = [("종별 연간1회한", "가나종양수술비 (1-6종)(급여,연간1회한)"), ("종별 연간 1회한", "가나종양수술비(1~5종)"),
            ("각각 연간 1회한", "가나종양수술비(1-6종)(급여,종별 연간1회한)")]


def surgery(limit, name="가나종양수술비(1-6종)", std=BENIGN, kind="수술"):
    return {"limit": limit, "std": std, "stdType": kind, "name": name}


@pytest.mark.parametrize("text, name", BY_GRADE)
def test_annual_count_for_each_surgery_grade_differs_from_annual_count(text, name):
    """T17: 급부 하나가 여러 수술 종을 함께 보장하고 종별로 각각 연간 횟수를 세면 수술종별 연간 N회다. 종과 관계없는 연간 1회, 치료행위별 연간 1회와 다름이고
    (우열 없음) 같은 표기끼리는 같음이다. 끄면 연간 1회다."""
    each, ours = surgery(text, name), surgery("연간 1회한도", "가나기관양성신생물수술보험금")
    assert tagged(text, "수술", BENIGN, name) == ["수술종별 연간 1회"]
    for base, other in ((ours, each), (each, ours), (each, treatment(EACH)), (each, surgery("종별 연간2회한"))):
        out = I.compare_view_pay(base, other)
        assert (out["판정"], out["사유"]) == (I.DIFF, None)
    assert all(I.compare_view_pay(each, surgery(*other))["판정"] == I.SAME for other in BY_GRADE)
    assert I.compare_view_pay(each, surgery("최초 1회한"))["판정"] == I.BETTER                        # 되풀이 지급과 최초 1회의 우열은 그대로다
    assert I.condition_differs(ours, each)
    I.OFF.add("T17")
    try:
        assert tagged(text, "수술", BENIGN, name) == ["연간 1회"] and I.compare_view_pay(ours, each)["판정"] == I.SAME
    finally:
        I.OFF.discard("T17")
    with I.before_revision_1231():
        assert tagged(text, "수술", BENIGN, name) == ["연간 1회"]


@pytest.mark.parametrize("text, name, expected", [
    ("종별 연간 1회한", "수술자금(1종)", ["연간 1회"]),                                # 종마다 급부가 나뉘면 그 급부의 횟수는 한 해에 한 번이다
    ("종별 연간 1회한", "수술자금(질병·5종)", ["연간 1회"]),
    ("종별 연간 1회한", "1-5종수술보험금(1종)", ["연간 1회"]),
    ("종별 연간 1회한", "수술자금", ["연간 1회"]),                                     # 여러 종을 함께 보장하는지 급부명으로 알 수 없다
    ("각각 연간 1회한", "가나종양수술비(1-6종)(급여,연간1회한)", ["연간 1회"]),            # 무엇마다인지 적지 않았다
    ("각각 연간 1회한", "가나종양수술비(1-6종)(암종별 연간1회한)", ["연간 1회"]),
    ("각각 연간 2회한", "가나종양수술비(1-6종)(종별 연간1회한)", ["연간 2회"]),             # 급부명의 횟수와 다르다
    ("연간 1회한", "가나종양수술비(1-6종)(종별 연간1회한)", ["연간 1회"]),
    ("암종별 연간 1회한", "가나종양수술비(1-6종)", ["연간 1회"]),
    ("하나의 수술코드당 연간 3회한", "수술비(1-7종, 연간3회한)", ["연간 3회"]),
    ("종별 1일 1회한, 종별 연간 3회한", "가나봉합술 수술비(1-3종)", ["연간 3회", "1일당"]),      # 다른 한도가 함께 있다
    ("종별 연간 1회한 / 연간 5천만원을 한도로 함", "가나종양수술비(1-6종)", ["연간 1회", "연간 5천만원 한도"]),
    ("각각 최초 1회한", "가나종양수술비(1-6종)(종별 최초1회한)", ["최초 1회"]),
])
def test_wordings_close_to_t17(text, name, expected):
    assert tagged(text, "수술", BENIGN, name) == expected


def test_surgery_grade_is_read_only_on_a_benefit_mapped_to_surgery():
    """T17: 담보가 확정되지 않았거나 급부유형이 수술이 아니면 읽지 않는다. 종이 수술 종이 아니라 질병 구분인 급부(순환계질환 3-5종)가 있다."""
    text, name = BY_GRADE[0]
    assert labels(text) == tagged(text, None, None, name) == tagged(text, "치료", "STD_CV_TX_MAJOR", name) == ["연간 1회"]


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_benefits_read_as_annual_for_each_surgery_grade_in_the_snapshot():
    """T17: 급부명에 수술 종의 범위가 있는 급부만 읽는다. 종마다 급부가 나뉜 한화생명 수술자금과 우체국 급부에는 적용되지 않는다."""
    data = load(SNAPSHOT, "all", "all")
    read = [v for v in map(data.benefit_view, data.benefits) if any(I.EACH_GRADE in t.key for t in I.view_tags(v))]
    assert read and all("1-6종" in v["name"] and v["std"] == BENIGN and v["id"].startswith("MERITZ_") for v in read)


def test_same_kind_with_different_event_word_is_the_same_form():
    assert {t.key for t in I.pay_tags("수술 1회당")} == {t.key for t in I.pay_tags("1회당 지급")}
    assert {t.key for t in I.pay_tags("4일 이상 입원일수 1일당, 120일한도")} == {t.key for t in I.pay_tags("3일 초과 1일당, 120일 한도")}


@pytest.mark.parametrize("base, other, verdict", [
    ("수술 1회당", "1회당", I.SAME),
    ("최초 1회한", "연간 1회한", I.WORSE),          # 기준이 최초 1회, 상대가 되풀이 지급
    ("수술 1회당", "최초 1회한", I.BETTER),
    ("수술 1회당", "연간 1회한", I.DIFF),           # 회당과 연간 1회는 우열을 매기지 않는다
    ("연간 1회한", "연간 3회한", I.DIFF),
    ("1일당, 120일 한도", "180일을 한도로 입원1일당", I.DIFF),
    ("최초 1회한", "최초 1회한, 연간 5천만원을 한도로", I.DIFF),
    ("1년주기", "2년주기", I.DIFF),                                    # 재진단 주기가 다르다
    ("1년주기, 5회한", "보험기간 중 5회에 한하여 / 1년주기", I.SAME),
    ("1년주기", "1년주기, 5회한", I.DIFF),                              # 횟수 한도 유무가 다르다
    ("2년주기", "최초 1회한", I.DIFF),                                  # 주기 지급과 최초 1회는 우열을 매기지 않는다
    ("해당 장해지급률", "최초 1회한", I.HOLD),
    ("", "최초 1회한", I.HOLD),
])
def test_compare_pay(base, other, verdict):
    out = I.compare_pay(base, other)
    assert out["판정"] == verdict
    assert out["항목"] == I.PAY
    if verdict == I.HOLD:
        assert out["사유"] in (I.HOLD_UNREAD, I.HOLD_NO_TEXT)


# ---------- 면책과 감액 ----------
def test_wait_shorter_is_better():
    assert I.compare_wait(90, 0) == I.WORSE
    assert I.compare_wait(0, 90) == I.BETTER
    assert I.compare_wait(None, 0) == I.SAME


@pytest.mark.parametrize("base, other, verdict", [
    ([], [], I.SAME),
    ([], [[12, 0.5]], I.BETTER),
    ([[12, 0.5]], [], I.WORSE),
    ([[6, 0.5]], [[12, 0.5]], I.BETTER),            # 기간이 짧다
    ([[12, 0.75]], [[12, 0.5]], I.BETTER),          # 지급률이 높다
    ([[6, 0.25]], [[12, 0.5]], I.MIXED),            # 기간은 짧고 지급률은 낮다
    ([[12, 0.5]], [[6, 0.1], [12, 0.5]], I.BETTER),  # 구간이 둘: 앞 6개월은 기준이 높고 뒤 6개월은 같다
    ([[6, 0.1], [24, 0.5]], [[12, 0.5]], I.WORSE),   # 앞 6개월 낮고, 6~12개월 같고, 12~24개월 낮다
    ([[6, 0.1], [12, 0.75]], [[12, 0.5]], I.MIXED),  # 앞 6개월은 낮고 뒤 6개월은 높다
])
def test_compare_reduction(base, other, verdict):
    assert I.compare_reduction(base, other) == verdict


def test_single_segment_reduction_agrees_with_the_comparison_table():
    # compare.compare_reduction(other, base)는 상대 쪽 부호다
    flip = {"+": I.WORSE, "-": I.BETTER, "=": I.SAME, "~": I.MIXED}
    segs = [[]] + [[[m, r]] for m, r in itertools.product((6, 12, 24), (0.25, 0.5, 0.75))]
    for base, other in itertools.product(segs, segs):
        assert I.compare_reduction(base, other) == flip[C.compare_reduction(other, base)], (base, other)


def view(wait=0, red=None, limit="최초 1회한", exc=None):
    return {"wait": wait, "red": red or [], "limit": limit, "exc": exc}


def test_reduction_exception_holds_the_reduction_and_the_whole_verdict():
    out = I.compare_conditions(view(red=[[12, 0.5]], exc="재해가 원인이면 감액 적용 안 함"), view())
    red = next(i for i in out["항목"] if i["항목"] == I.REDUCTION)
    assert (red["판정"], red["사유"]) == (I.HOLD, I.HOLD_EXCEPTION)
    assert (out["판정"], out["보류밖판정"]) == (I.HOLD, I.SAME)
    # 보류가 있으면 나머지에 나음이 있어도 보류로 두고, 나머지만 모은 판정을 따로 적는다
    out = I.compare_conditions(view(wait=0, red=[[12, 0.5]], exc="재해는 감액 없음"), view(wait=90))
    assert (out["판정"], out["보류밖판정"]) == (I.HOLD, I.BETTER)


# ---------- 2026-12-23 보완(R1. 갱신계약에만 걸리는 감액예외) ----------
RENEWAL = "갱신계약에는 1년 미만 감액을 적용하지 않음"          # 지어낸 글


@pytest.mark.parametrize("text", [
    RENEWAL,
    "갱신계약은 감액하지 않음",
    "갱신시 감액 없음",
    "갱신된 계약의 경우, 보험금 감액은 적용 안 함",
    "갱신계약의 경우에는 적용하지 않습니다.",                          # 감액예외 열의 글이라 적용하지 않는 것은 감액이다
    "3. 상기 지급기준표의 내용 중 '계약일부터 2년 이내'의 감액과 관련된 사항은 갱신 계약의 경우 적용하지 않습니다",
    "1. 1년 미만의 감액은 갱신계약에 적용하지 않음 / 2. 갱신계약은 감액하지 않음",
])
def test_renewal_only_exception_texts(text):
    assert I.renewal_only(text)


@pytest.mark.parametrize("text", [
    None, "", "   ", "3.", "[참고사항]",
    "재해는 감액하지 않음",                                         # 다른 예외
    "감액은 적용하지 않음",                                         # 갱신계약이라는 말이 없음
    f"{RENEWAL} / 재해는 감액하지 않음",                             # 갱신계약과 다른 예외가 함께 있음
    f"재해가 원인이면 감액하지 않음. {RENEWAL}",
    "재해로 진단받거나 갱신계약인 경우 감액을 적용하지 않음",
    "갱신계약에서 재해로 수술하면 감액을 적용하지 않음",
    "갱신계약의 경우 암 진단보험금의 감액은 적용하지 않음",              # 특정 급부만
    "태아가 가입한 갱신계약은 감액하지 않음",
    "최초계약과 갱신계약의 감액은 적용하지 않음",                       # 최초계약에도 걸림
    "갱신계약에도 1년 미만 감액을 적용함",                            # 반대의 뜻
    "갱신계약은 1년 미만 50% 지급",                                 # 감액 규정
    "갱신계약의 경우 면책기간을 적용하지 않음",                        # 감액이 아닌 조건
    f"{RENEWAL}. 자세한 내용은 약관 참고",                          # 정해 둔 형식 밖의 글
])
def test_other_exception_texts_are_not_renewal_only(text):
    assert not I.renewal_only(text)


def test_renewal_only_exception_compares_the_written_reduction():
    def red(out):
        return next(i for i in out["항목"] if i["항목"] == I.REDUCTION)
    half = [[12, 0.5]]
    ours = view(red=half, exc=RENEWAL)
    out = I.compare_conditions(ours, view())
    assert (red(out)["판정"], red(out)["사유"], red(out)["기준"], red(out)["상대"]) == (I.WORSE, None, "1년 50%", "감액 없음")
    assert (out["판정"], out["보류밖판정"]) == (I.WORSE, None)
    assert I.compare_conditions(view(), ours)["판정"] == I.BETTER                       # 타사 쪽 글도 같다
    assert I.compare_conditions(ours, view(red=half))["판정"] == I.SAME
    assert I.compare_conditions(ours, view(red=half, exc="갱신시 감액 없음"))["판정"] == I.SAME  # 양쪽 다
    # 다른 예외가 한쪽에라도 있으면 판정 보류다
    for base, other in ((view(red=half, exc=f"{RENEWAL} / 재해는 감액하지 않음"), view()),
                        (ours, view(red=half, exc="재해는 감액하지 않음"))):
        assert (red(I.compare_conditions(base, other))["판정"], red(I.compare_conditions(base, other))["사유"]) == (
            I.HOLD, I.HOLD_EXCEPTION)
    # 감액 값이 비어 있으면 감액 없음으로 보지 않는다(최초계약의 감액을 읽지 못한 것일 수 있다)
    assert red(I.compare_conditions(view(exc=RENEWAL), view()))["사유"] == I.HOLD_EXCEPTION


def test_condition_signature_ignores_a_renewal_only_exception():
    half = [[12, 0.5]]
    plain, renewal, accident = (I.condition_signature(view(red=half, exc=x)) for x in (None, RENEWAL, "재해는 감액하지 않음"))
    assert plain == renewal != accident
    with I.before_revision_1223():
        assert I.condition_signature(view(red=half, exc=RENEWAL)) == accident


FORM = "1종(20년갱신형) 갱신계약의 경우 1년 미만의 보험금 감액은 적용하지 않습니다"          # 가입 형태로 시작하는 글(지어낸 글)


def test_renewal_exception_headed_by_the_form_of_its_own_rider():
    """R2: 갱신계약 앞에 적힌 가입 형태가 그 급부의 갱신형 특약 이름에 있으면 갱신계약의 예외로 본다. 이름에 없는 형태, 갱신형이 아닌
    특약, 다른 예외가 섞인 글은 판정 보류 그대로다. 글만으로는(renewal_only) 통과하지 않는다."""
    rider, half = "시험진단특약 2506 1종(20년갱신형)", [[12, 0.5]]

    def held(exc, name=rider, red=half):
        return I.cut_exception(view(red=red, exc=exc, renewalRider=name))
    assert not I.renewal_only(FORM)
    assert not held(FORM) and not held(FORM.replace("1종(20년갱신형) 갱신", "1종 (20년 갱신형)갱신")) and not held(f"1. {FORM} / 2. {RENEWAL}")
    assert held(FORM, None) and held(FORM, "시험진단특약 2506 2종(비갱신형)") and held(FORM, "시험진단특약 1종(10년갱신형)")
    assert held(FORM.replace("20년", "10년")) and held(FORM.replace("1종(20년갱신형)", "2종(비갱신형)"))
    for other in (f"{FORM} / 재해는 감액하지 않음", f"재해가 원인이면 감액하지 않음. {FORM}", "1종(20년갱신형)은 감액하지 않음", "1종(20년갱신형) 재해로 인한 갱신계약은 감액하지 않음"):
        assert held(other), other
    assert held(FORM, red=[])                                   # 감액 값이 비어 있으면 판정 보류
    with I.before_revision_1224():
        assert held(FORM) and not held(RENEWAL)                 # R1 은 그대로다
    assert I.OFF == set() and set(I.REVISION_1224) == {"R2"} and not set(I.REVISION_1224) & set(I.REVISION_1223)


def test_revision_1223_rule_can_be_switched_off_for_comparison():
    """before_revision_1223 는 블록 안에서 R1 을 끄고(감액예외에 글이 있으면 모두 판정 보류), 블록을 나오면 원래 OFF 로 돌린다."""
    ours = view(red=[[12, 0.5]], exc=RENEWAL)
    assert set(I.REVISION_1223) == {"R1"} and I.OFF == set()
    with pytest.raises(RuntimeError):
        with I.before_revision_1223():
            out = I.compare_conditions(ours, view())
            assert next(i for i in out["항목"] if i["항목"] == I.REDUCTION)["사유"] == I.HOLD_EXCEPTION
            assert (out["판정"], out["보류밖판정"]) == (I.HOLD, I.SAME)
            raise RuntimeError
    assert I.OFF == set() and I.compare_conditions(ours, view())["판정"] == I.WORSE


# ---------- 2026-12-29 보완(T3. 갱신계약에는 감액 없이 지급한다고 적은 감액예외. 권고로 정함, 실무자 미확인) ----------
FULL_PAY = "갱신계약에는 감액하지 않고 해당 보험금을 지급함"          # 지어낸 글(아래 글도 형식만 같다)


@pytest.mark.parametrize("text", [
    FULL_PAY,
    "갱신계약의 경우에는 감액 없이 해당 보험금을 지급합니다.",
    "7. 상기 지급기준표의 내용 중 최초계약의 계약일부터 2년 미만의 감액(삭감)과 관련된 사항은 갱신계약은 적용하지 않고, 감액 (삭감) 없이 해당 보험금을 지급함",
])
def test_full_pay_renewal_texts_are_renewal_only(text):
    half = [[12, 0.5]]
    assert I.renewal_only(text) and not I.cut_exception(view(red=half, exc=text))
    assert I.cut_exception(view(exc=text))                                  # 감액 값이 비어 있으면 판정 보류 그대로다
    with I.before_revision_1229():
        assert not I.renewal_only(text) and I.cut_exception(view(red=half, exc=text))
        assert I.renewal_only(RENEWAL)                                      # R1 은 그대로다


@pytest.mark.parametrize("text", [
    f"재해 이외의 원인이면 50% 지급 / {FULL_PAY}",                    # 다른 예외가 함께 있음
    "최초계약과 갱신계약은 감액 없이 해당 보험금을 지급함",             # 최초계약에도 걸림
    "감액하지 않고 해당 보험금을 지급함",                             # 갱신계약이라는 말이 없음
    "갱신계약에서 재해로 수술하면 감액 없이 해당 보험금을 지급함",
    "갱신계약의 경우에는 50%를 감액하고 해당 보험금을 지급함",          # 반대의 뜻
])
def test_other_full_pay_texts_are_not_renewal_only(text):
    assert not I.renewal_only(text)


# ---------- 2026-12-31 보완(R3~R6. 일부 경우에만 감액하는 글을 읽어 나눠 비교. 권고로 정함, 실무자 미확인) ----------
# 지어낸 글(형식만 같다)
SINCE = "보험금 지급기준표의 내용 중 계약일로부터 2년미만(계약일로부터 2년이 되는 시점의 계약해당일 전일까지를 말합니다)의 감액과 관련된 사항은 갱신계약은 적용하지 않음"
MEANS = "위의 표에서 '최초계약의 계약일부터 2 년 미만'이라 함은 최초계약의 계약일로부터 2 년 미만의 기간 동안에 수술을 받는 경우를 의미하며, 갱신계약은 감액 (삭감) 없이 해당 보험금을 지급함"


@pytest.mark.parametrize("text", [
    SINCE,
    f"3. {SINCE}.",
    "7. 최초계약의 계약일로부터 2년 미만(최초계약의 계약일로부터 2년이 되는 시점의 계약해당일 전일까지를 말합니다)의 감액은 갱신계약에 적용하지 않음",
    "계약일로부터 2년 미만의 감액은 갱신계약에 적용하지 않음",
    f"5. {MEANS}",
])
def test_renewal_texts_read_by_rule_r7(text):
    """R7: 계약일로부터라고 적은 글과, 표에 적힌 최초계약의 기간을 풀이한 앞절이 있는 글도 갱신계약의 예외로 읽는다. 감액 값이 비어 있으면 판정 보류다."""
    assert I.renewal_only(text) and I.cut_case(cut(text)) is None
    assert I.cut_case(cut(text, red=[])) == I.CUT_UNREAD
    assert red_item(I.compare_conditions(view(red=HALF), cut(text)))["판정"] == I.SAME
    I.OFF.add("R7")
    try:
        assert not I.renewal_only(text) and I.cut_case(cut(text)) == I.CUT_UNREAD
        assert I.renewal_only(RENEWAL) and I.renewal_only(FULL_PAY)            # R1, T3 은 그대로다
    finally:
        I.OFF.discard("R7")


@pytest.mark.parametrize("text", [
    f"최초계약의 계약일로부터 2년 미만에 재해 이외의 원인으로 지급사유 발생시 50% 지급 / 3. {SINCE}",      # 재해 예외가 함께 있음
    f"다만, 2년 미만에 가나질환으로 지급사유 발생시 50% 지급 / {SINCE}",
    "최초계약의 경우, 계약일로부터 2년미만에 지급사유 발생시 50%를 지급함",                              # 갱신계약이라는 말이 없는 감액 규정
    "보험금 지급기준표의 내용 중 최초계약의 계약일로부터 2년미만의 감액과 관련된 사항은 최초계약의 경우 적용하지 않음",
    "보험금 지급기준표의 내용 중 가나보험금의 감액과 관련된 사항은 갱신계약의 경우 적용하지 않음",      # 특정 급부만
    MEANS.replace("계약일로부터 2 년", "계약일로부터 3 년"),                                       # 풀이의 기간이 표의 기간과 다름
    MEANS.replace("수술을 받는", "재해로 수술을 받는"),
    MEANS.replace("감액 (삭감) 없이", "50%를 감액하고"),
    MEANS.split(", 갱신계약은")[0],                                                          # 기간의 풀이뿐
    "보험금 지급기준표의 내용 중",
])
def test_other_texts_stay_unread_by_rule_r7(text):
    assert not I.renewal_only(text) and I.cut_case(cut(text)) == I.CUT_UNREAD


HALF = [[12, 0.5]]
INJURY = "계약일부터 1년 미만에 재해 이외의 원인으로 가나보험금의 지급사유가 발생한 경우 가입금액의 50% 지급"      # 지어낸 글(아래도 형식만 같다)


def cut(exc, red=HALF, **more):
    return {**view(red=red, exc=exc), "std": None, "name": "시험급부", "id": "B0", **more}


def red_item(out):
    return next(i for i in out["항목"] if i["항목"] == I.REDUCTION)


@pytest.mark.parametrize("text", [
    INJURY,
    "보험계약일로부터 2년 이내에 재해 이외의 원인으로 수술시 상기금액의 50% 감액지급",
    "최초계약의 계약일부터 1년 미만에 질병을 원인으로 지급사유 발생시 50% 감액지급하며, 재해를 원인으로 지급사유가 발생한 경우 100% 지급",
    "1년 미만 가입금액의 50% (재해 이외)",
    "재해 이외의 원인으로 인한 경우 2년 이내에는 50% 삭감지급",
    "질병인 경우 최초계약일부터 1년 미만 상기금액의 50%",
    "연간 3회한, 질병 1년미만 50%",
    "재해를 직접적인 원인으로 가나보험금의 지급사유가 발생한 경우에는 보험금 감액을 적용하지 않음",
    "재해를 직접적인 원인으로 가나보험금의 지급사유가 발생한 경우에는 경과기간 1년 미만의 보험금 감액은 적용하지 않습니다 / 갱신계약의 경우에는 적용하지 않습니다",
    "재해를 직접적인 원인으로 가나보험금 또는 다라보험금의 지급사유가 발생한 경우에는 보험금 감액은 적용하지 않습니다. 또한 갱신계약은 감액하지 않음",
    "상해로 인한 경우, 감액기간 없음",
    "'재해'로 인하여 지급사유가 발생한 경우에는 보험가입금액의 100%를 지급합니다.",
])
def test_injury_free_exception_is_read(text):
    """R3: 모든 문장이 재해는 감액하지 않는다는 형식이거나 갱신계약의 예외이면 재해 예외로 읽는다. 감액 값이 비어 있거나 규칙을 끄면 판정 보류다."""
    assert I.cut_case(cut(text)) == I.CUT_INJURY and not I.cut_exception(cut(text))
    assert I.cut_case(cut(text, red=[])) == I.CUT_UNREAD
    with I.before_revision_1231():
        assert I.cut_exception(cut(text))


@pytest.mark.parametrize("text", [
    "재해로 인한 수술시 700만원",                                          # 금액으로 적음
    "재해(가나경증상병 제외)로 인하여 지급사유가 발생한 경우에는 보험가입금액의 100%를 지급합니다",       # 재해 가운데 일부만
    '계약일부터 1년 미만에 재해 이외의 원인으로 "가나질환"에 대한 가나보험금의 지급사유가 발생한 경우 50% 지급',      # 특정 질병
    "계약일부터 1년 미만에 가나질환을 원인으로 지급사유 발생시 50% 지급",
    "계약일에 피보험자가 태아인 경우 감액하지 않음",
    "①, ②에 대하여 상해로 인한 경우, 감액기간 없음",
    f"{INJURY} / 태아는 감액하지 않음",                                       # 다른 예외가 함께 있음
    f"{INJURY}. 자세한 내용은 약관 참고",
    "재해로 인하여 지급사유가 발생한 경우에는 보험가입금액의 50%를 지급합니다",           # 전액이 아님
    "재해는 감액하지 않음",                                                # 자료에 없어 확인하지 않은 표기
    "소액암은 1년미만 50% 지급",                                            # 일반암 진단비가 아닌 담보
])
def test_other_exceptions_stay_unread(text):
    assert I.cut_case(cut(text)) == I.CUT_UNREAD


def test_exception_naming_a_disease_outside_the_benefit_name_stays_unread():
    """R3: 급부 이름 앞에 이 급부명에 없는 병명이 붙은 글은 그 병에만 감액하는 뜻일 수 있어 읽지 않는다. 병명이 급부명의 일부이면 읽는다."""
    head, tail = "계약일부터 1년 미만에 재해 이외의 원인으로 ", " 지급사유 발생시 50% 지급"
    for text in (f"{head}척추질환 가나보험금{tail}", f"{head}위암 가나급여금의{tail}",
                 "재해를 직접적인 원인으로 가나보험금 또는 척추질환보험금의 지급사유가 발생한 경우에는 보험금 감액은 적용하지 않습니다"):
        assert I.cut_case(cut(text, name="가나보험금")) == I.CUT_UNREAD
    assert I.cut_case(cut(f"{head}척추질환 가나보험금{tail}", name="척추질환 가나보험금(급여)")) == I.CUT_INJURY
    assert I.cut_case(cut(f"{head}가나보험금{tail}", name="가나보험금")) == I.cut_case(cut(f"{head}보험금{tail}", name="다라수술")) == I.CUT_INJURY


@pytest.mark.parametrize("word", ["당뇨병", "백내장", "녹내장", "통풍", "골절", "대상포진", "파킨슨병", "결핵", "고혈압", "척추질환", "위암", "뇌졸중",
                                  "척추", "당뇨병 진단을 목적으로 "])
def test_exception_with_any_other_word_at_the_benefit_name_stays_unread(word):
    """R3: 급부 이름 자리에 이 급부의 이름이 아닌 말이 있으면 병명의 목록에 없는 말이어도 읽지 않는다. 그 말이 급부명의 일부이면 읽는다."""
    texts = (f"계약일부터 1년 미만에 재해 이외의 원인으로 {word} 가나보험금 지급사유 발생시 50% 지급",
             f"재해를 직접적인 원인으로 {word} 가나보험금의 지급사유가 발생한 경우에는 보험금 감액을 적용하지 않음",
             f"재해를 직접적인 원인으로 {word} 가나보험금 또는 다라보험금의 지급사유가 발생한 경우에는 보험금 감액은 적용하지 않습니다")
    for text in texts:
        assert I.cut_case(cut(text, name="가나보험금")) == I.CUT_UNREAD
        assert I.cut_case(cut(text, name=f"{word} 가나보험금")) == I.CUT_INJURY


def test_exception_names_the_benefit_in_full_or_by_its_kind():
    """R3: 급부명 전체, 끝의 괄호를 뺀 이름, 급부명이 끝나는 종류 이름(입원급여금, 수술급여금), 이름 없이 가리키는 말만 이 급부로 본다."""
    def case(benefit, name):
        return I.cut_case(cut(f"계약일부터 1년 미만에 재해 이외의 원인으로 {benefit} 지급사유 발생시 50% 지급", name=name))
    for benefit in ("가나입원급여금(다라 제외)", "가나입원급여금", "입원급여금", "보험금", "해당 보험금"):
        assert case(benefit, "가나 입원급여금(다라 제외)") == I.CUT_INJURY
    # 괄호로 병명을 좁힌 글, 다른 급부의 이름, 급부명의 일부만 적은 글
    assert case("가나보험금(당뇨병)", "가나보험금") == case("다라보험금", "가나보험금") == case("입원급여금", "가나보험금") == I.CUT_UNREAD
    assert case("다라보험금", "가나 또는 다라보험금") == case("당뇨병 입원급여금", "가나입원급여금") == I.CUT_UNREAD
    # 급부명이 보험금이나 급여금으로 끝나지 않으면 이름을 대조할 수 없어 병명의 끝말만 본다
    assert case("가나보험금", "가나진단비") == case("가나질환보험금", "가나질환 진단비") == I.CUT_INJURY
    assert case("다라질환보험금", "가나진단비") == case("가나보험금(당뇨병)", "가나진단비") == I.CUT_UNREAD


def test_injury_free_exception_compares_disease_and_injury_apart():
    """R3, R4: 질병은 적힌 감액끼리, 재해는 양쪽을 모두 알 때만 비교해 합친다. 재해도 감액하는 것을 확인한 급부(INJURY_CUT)는 적힌 감액을 쓴다."""
    ours, listed = cut(INJURY), next(iter(I.INJURY_CUT))

    def out(other, base=ours):
        i = red_item(I.compare_conditions(base, other))
        return i["판정"], i["기준"], i["상대"]
    free = "1년 50%(재해는 감액 없음)"
    assert out(cut(None)) == (I.SAME, free, "1년 50%(재해 감액 여부 미확인)")          # 재해는 모르므로 질병의 결과만
    assert out(cut(None, name="질병시험급부")) == (I.SAME, free, "1년 50%")            # 질병만 보장하는 급부
    assert out(cut(None, id=listed)) == (I.BETTER, free, "1년 50%(재해도 감액)")
    assert out(cut(None, red=[])) == (I.WORSE, free, "감액 없음")
    assert out(cut(None, red=[[24, 0.5]])) == (I.BETTER, free, "2년 50%(재해 감액 여부 미확인)")
    assert out(cut(INJURY, red=[[24, 0.5]])) == (I.BETTER, free, "2년 50%(재해는 감액 없음)")
    # 질병의 감액이 재해의 감액을 모르는 쪽에 유리하면 재해에서 방향이 반대일 수 있어 비교하지 않는다. 확인하면 비교한다
    assert out(cut(None, red=[[6, 0.5]]))[0] == out(ours, base=cut(None, red=[[6, 0.5]]))[0] == I.HOLD
    assert out(cut(None, name="질병시험급부", red=[[6, 0.5]]))[0] == I.HOLD
    # 질병은 우위인데 재해는 열위이면 우열 혼재다
    assert out(cut(INJURY), base=cut(None, red=[[6, 0.5]], id=listed)) == (I.MIXED, "6개월 50%(재해도 감액)", free)
    # 읽지 못한 예외나 소액암만의 예외와는 비교하지 않는다
    assert out(cut("태아는 감액하지 않음"))[0] == out(cut("소액암은 1년미만 50% 지급", std="STD_CA_DX_GENERAL"))[0] == I.HOLD
    # 재해 예외가 없는 급부끼리는 글이 붙지 않고, 재해 비교 규칙(R4)만 끄면 질병의 결과만 쓴다
    assert out(cut(None, id=listed), base=cut(None)) == (I.SAME, "1년 50%", "1년 50%")
    I.OFF.add("R4")
    try:
        assert out(cut(None, id=listed)) == (I.SAME, free, "1년 50%(재해 감액 여부 미확인)")
    finally:
        I.OFF.discard("R4")
    with I.before_revision_1231():
        assert out(cut(None)) == (I.HOLD, "1년 50%", "1년 50%")


@pytest.mark.parametrize("std, texts, case, note", [
    ("STD_CA_DX_GENERAL", ["소액암은 1년미만 50% 지급", "최초계약일부터 2년 미만에 소액암으로 진단시 상기금액의 50%"], I.CUT_SMALL,
     "소액암만. 나머지 암은 감액 없음"),
    ("STD_CA_TX_CHEMORADIO", ["일부 보장의 경우 1년미만 50%"], I.CUT_PARTS, "세부보장 일부만"),
])
def test_exception_cutting_only_a_part_is_compared_in_two_parts(std, texts, case, note):
    """R5, R6: 정해 둔 담보에서만 읽고, 그 부분은 적힌 감액으로, 나머지는 감액 없음으로 비교해 합친다."""
    for text in texts:
        theirs = cut(text, std=std)
        assert I.cut_case(theirs) == case and I.cut_case({**theirs, "std": "STD_CA_SURG"}) == I.CUT_UNREAD
        assert I.cut_case({**theirs, "red": []}) == I.CUT_UNREAD
    worse = red_item(I.compare_conditions(cut(None, std=std), theirs))
    assert (worse["판정"], worse["기준"], worse["상대"]) == (I.WORSE, "1년 50%", f"1년 50%({note})")
    assert red_item(I.compare_conditions(theirs, cut(None, std=std)))["판정"] == I.BETTER
    assert red_item(I.compare_conditions(cut(None, std=std, red=[]), theirs))["판정"] == I.BETTER
    assert red_item(I.compare_conditions(cut(None, std=std, red=[[6, 0.5]]), theirs))["판정"] == I.MIXED
    assert red_item(I.compare_conditions(theirs, theirs))["사유"] == I.HOLD_EXCEPTION            # 양쪽 모두 일부만이면 보류
    with I.before_revision_1231():
        assert red_item(I.compare_conditions(cut(None, std=std), theirs))["사유"] == I.HOLD_EXCEPTION


@pytest.mark.parametrize("text", ["최초 보험가입후 1년미만에 유사암으로 진단시 50% 지급", "소액암과 제자리암은 1년미만 50% 지급", "소액암은 1년미만 50% 지급 / 태아 제외"])
def test_other_small_cancer_wordings_stay_unread(text):
    assert I.cut_case(cut(text, std="STD_CA_DX_GENERAL")) == I.CUT_UNREAD


def test_condition_signature_counts_an_injury_exception_as_another_condition():
    """재해 예외는 예외 없는 급부와 다른 조건이고 읽지 못한 예외와도 다르다. 소액암만 감액하는 급부는 나머지 암을 기준으로 감액 없음으로 센다."""
    small = cut("소액암은 1년미만 50% 지급", std="STD_CA_DX_GENERAL")
    signs = [I.condition_signature(x) for x in (cut(None), cut(INJURY), cut("태아는 감액하지 않음"), small)]
    assert len(set(signs)) == 4 and signs[3] == I.condition_signature(cut(None, red=[], std="STD_CA_DX_GENERAL"))
    assert I.condition_signature(cut("상해로 인한 경우, 감액기간 없음")) == signs[1]


@pytest.mark.parametrize("results, verdict", [
    ([I.SAME, I.SAME, I.SAME], I.SAME),
    ([I.BETTER, I.SAME, I.DIFF], I.BETTER),
    ([I.WORSE, I.SAME, I.SAME], I.WORSE),
    ([I.WORSE, I.BETTER, I.SAME], I.MIXED),
    ([I.SAME, I.MIXED, I.SAME], I.MIXED),
    ([I.SAME, I.SAME, I.HOLD], I.HOLD),
    ([I.WORSE, I.SAME, I.HOLD], I.HOLD),
    ([I.SAME, I.SAME, I.DIFF], I.SAME),
])
def test_combine(results, verdict):
    assert I.combine(results) == verdict


def test_conditions_report_values():
    out = I.compare_conditions(view(wait=90, red=[[12, 0.5]], limit="수술 1회당"), view(wait=0, limit="연간 1회한"))
    assert [(i["항목"], i["기준"], i["상대"], i["판정"]) for i in out["항목"]] == [
        ("면책", "90일", "0일", I.WORSE), ("감액", "1년 50%", "감액 없음", I.WORSE), ("지급 형태", "수술 1회당", "연간 1회", I.DIFF)]
    assert (out["판정"], out["지급형태"]) == (I.WORSE, I.DIFF)


def test_amount_verdict_is_the_comparison_table_code_turned_to_the_base_side():
    assert I.amount_verdict("b+==.")["지급액"] == I.WORSE
    assert I.amount_verdict("w-==L")["지급액"] == I.BETTER
    assert I.amount_verdict("x") == {"비교표부호": "x", "지급액": None, "사유": "금액 자료 없음"}


def test_score_formula():
    assert I.score(I.GAP, None, 2, "암보장") == 29
    assert I.score(I.CONDITION, I.WORSE, 1, "공통보장") == 13
    assert I.score(I.CONDITION, I.BETTER, 2, "심장보장") == 27
    assert I.score(I.SCOPE, I.MISSING_SIDE, 2, "뇌혈관보장") == 25


# ---------- 지어낸 세 회사 ----------
BASE, OLD, HW, SS = "EPOST_T1_aaaaaa", "EPOST_T0_eeeeee", "HANWHALIFE_T2_bbbbbb", "SAMSUNGFIRE_T3_cccccc"
STAMP = "2026-11-20T10:00:00+09:00"


def row(tab, **values):
    out = {c.name: None for c in TABS[tab].columns}
    assert not set(values) - set(out), set(values) - set(out)
    out.update(values)
    return out


def std(sid, major, name):
    return row("hum_표준담보사전", 표준담보ID=sid, 보장대분류=major, 보장중분류=major[:-2] + "시험", 표준담보명=name, 급부유형="진단",
               비교기준단위만원=1000, 사용여부=True)


class Book:
    """지어낸 사본 표를 쌓는다."""

    def __init__(self):
        self.t = {name: [] for name in ("sys_상품종형", "sys_특약", "sys_급부", "hum_담보매핑", "hum_표준담보사전", "sys_작업로그")}
        self.n = 0
        for vid, org, end in ((BASE, "EPOST", None), (OLD, "EPOST", "2026-06-16"), (HW, "HANWHALIFE", None), (SS, "SAMSUNGFIRE", None)):
            self.t["sys_상품종형"].append(row("sys_상품종형", 종형ID=vid, 기관코드=org, 공시상품명=f"{org} 시험보험", 종형명="간편가입325",
                                          비교역할구분="정밀비교", 심사유형="간편심사", 간편고지약칭="3.2.5", 적용시작일="2026-01-01",
                                          판매종료일=end, 요약서해시=f"h{vid}", 사업방법서해시=f"m{vid}"))
            self.t["sys_특약"].append(row("sys_특약", 특약ID=f"{vid}_T", 종형ID=vid, 특약계보키="T", 담보구분="선택특약",
                                      원시특약명="시험특약", 최대가입금액만원=1000))

    def ben(self, vid, sid, wait=0, red=None, limit="최초 1회한", exc=None, state="자동확정", pay=1000, logged=False, basis=None):
        """basis: 지급기준구분. 금액 없는 값(차등지급 따위)이면 두 금액을 비운다. 감액은 red, exc를 준 때만 채운다
        (2026-12-14 전에 적재한 금액 없는 급부처럼 감액이 빈 행이 기본이다)."""
        self.n += 1
        bid = f"{vid}_T_B{self.n}"
        months, rate = red or (None, None)
        base = 1000
        if basis in NO_AMOUNT_BASES:
            base = pay = None
        self.t["sys_급부"].append(row("sys_급부", 급부ID=bid, 특약ID=f"{vid}_T", 원시급부명=f"{sid} 급부{self.n}", 급부역할="주급부",
                                   기준가입금액만원=base, 기준지급금액만원=pay, 지급기준구분=basis, 면책기간일수=wait,
                                   감액개월1=months, 감액지급률1=rate,
                                   감액예외=exc, 지급횟수제한=limit, 근거문서종류="요약서", 근거문서쪽수=self.n))
        confirmed = state in ("자동확정", "승인", "수정")
        self.t["hum_담보매핑"].append(row("hum_담보매핑", 급부ID=bid, 검토상태=state, 추천표준담보ID=sid,
                                       확정표준담보ID=sid if confirmed else None, 매핑확률=0.9))
        if logged:
            self.t["sys_작업로그"].append(row("sys_작업로그", 로그ID=f"L{self.n}", 실행일시=STAMP, 작업단계="사람검토이관",
                                          대상탭="sys_급부", 대상행ID=bid, 대상열="면책기간일수", 결과="보류"))
        return bid

    def peers(self, sid, **kw):
        return [self.ben(HW, sid, **kw), self.ben(SS, sid, **kw)]


REL = Relations([
    {"관계": "통합", "넓은담보ID": "STD_CA_U", "넓은담보": None, "좁은담보ID": "STD_CA_P1", "좁은담보": None},
    {"관계": "통합", "넓은담보ID": "STD_CA_U", "넓은담보": None, "좁은담보ID": "STD_CA_P2", "좁은담보": None},
    {"관계": "통합", "넓은담보ID": "STD_CA_U2", "넓은담보": None, "좁은담보ID": "STD_CA_Q1", "좁은담보": None},
    {"관계": "통합", "넓은담보ID": "STD_CA_U2", "넓은담보": None, "좁은담보ID": "STD_CA_Q2", "좁은담보": None},
    {"관계": "포함", "넓은담보ID": "STD_BR_WIDE", "넓은담보": None, "좁은담보ID": "STD_BR_NARROW", "좁은담보": None},
])


@pytest.fixture()
def book():
    b = Book()
    names = {"STD_CA_GAP": "암 빈자리", "STD_CA_GAP2": "암 대기 빈자리", "STD_CM_ONE": "한 곳만", "STD_CM_GAP3": "대기로 둘",
             "STD_CM_GAP4": "로그 대기 보유", "STD_CA_U": "통합", "STD_CA_P1": "부분1", "STD_CA_P2": "부분2", "STD_CA_U2": "통합2",
             "STD_CA_Q1": "부분Q1", "STD_CA_Q2": "부분Q2", "STD_BR_WIDE": "넓은 뇌", "STD_BR_NARROW": "좁은 뇌",
             "STD_HT_ONLY": "우리만", "STD_CM_C1": "면책 격차", "STD_CA_C2": "지급 형태 나음", "STD_CA_C3": "지급 형태 다름",
             "STD_CA_C4": "감액 예외", "STD_CM_C5": "한쪽 로그 대기", "STD_CM_C6": "양쪽 매핑 대기"}
    major = {"CA": "암보장", "CM": "공통보장", "BR": "뇌혈관보장", "HT": "심장보장"}
    b.t["hum_표준담보사전"] = [std(sid, major[sid.split("_")[1]], name) for sid, name in names.items()]
    b.peers("STD_CA_GAP")                                          # 빈자리
    b.peers("STD_CA_GAP2"); b.ben(BASE, "STD_CA_GAP2", state="대기")  # 기준 쪽 매핑 대기 → 뺌
    b.ben(HW, "STD_CM_ONE")                                         # 한 곳만 가져 빈자리가 아님
    b.ben(HW, "STD_CM_GAP3"); b.ben(SS, "STD_CM_GAP3", state="대기")  # 가진 회사 수가 매핑 대기에 달림 → 뺌
    b.ben(HW, "STD_CM_GAP4"); b.ben(SS, "STD_CM_GAP4", logged=True)  # 한 곳은 급부가 모두 작업 로그 대기 → 뺌
    b.ben(BASE, "STD_CA_U"); b.peers("STD_CA_P1")                   # 범위 차이(기준에 없음): 기준이 통합 담보로 덮음
    b.ben(BASE, "STD_CA_Q1"); b.peers("STD_CA_U2")                  # 범위 차이(기준에 없음): 부분 담보 일부만
    b.ben(BASE, "STD_BR_NARROW"); b.peers("STD_BR_WIDE")            # 넓은 뇌는 빈자리, 좁은 뇌는 범위 차이(기준에만 있음)
    b.ben(BASE, "STD_HT_ONLY")                                      # 고유
    b.ben(BASE, "STD_CM_C1", wait=90); b.peers("STD_CM_C1", wait=0, pay=2000)  # 조건 격차(못함), 지급액도 못함
    b.ben(BASE, "STD_CA_C2", limit="수술 1회당"); b.ben(HW, "STD_CA_C2", limit="최초 1회한"); b.ben(SS, "STD_CA_C2", limit="1회당")
    b.ben(BASE, "STD_CA_C3", limit="수술 1회당"); b.ben(HW, "STD_CA_C3", limit="연간 1회한"); b.ben(SS, "STD_CA_C3", limit="수술 1회당")
    b.ben(BASE, "STD_CA_C4", red=(12, 0.5), exc="재해는 감액하지 않음"); b.peers("STD_CA_C4")  # 판정 보류
    b.ben(BASE, "STD_CM_C5", wait=90); b.ben(HW, "STD_CM_C5", logged=True); b.ben(SS, "STD_CM_C5")
    b.ben(BASE, "STD_CM_C6", wait=90); b.peers("STD_CM_C6")
    b.ben(HW, "STD_CM_C6", state="대기"); b.ben(SS, "STD_CM_C6", state="대기")
    b.ben(OLD, "STD_CM_C1")                                         # 판매가 끝난 종형은 기준이 아니다
    return b


@pytest.fixture()
def result(book):
    return I.analyze(Data(book.t), REL)


def find(base, kind, sid, direction=None):
    hit = [x for x in base["시사점"] if x["유형"] == kind and x["표준담보ID"] == sid and x["방향"] == direction]
    assert len(hit) <= 1
    return hit[0] if hit else None


def kinds(base, sid):
    return sorted((x["유형"], x["방향"] or "") for x in base["시사점"] if x["표준담보ID"] == sid)


def test_only_selling_home_variants_are_bases_and_peers_come_from_compare(result):
    assert [b["종형ID"] for b in result["기준"]] == [BASE]
    assert [p["종형ID"] for p in result["기준"][0]["맞붙는종형"]] == [HW, SS]


def test_gap_and_scope_are_told_apart(result):
    base = result["기준"][0]
    gap = find(base, I.GAP, "STD_CA_GAP")
    assert gap["비교종형ID"] == [HW, SS] and gap["점수"] == 29 and gap["근거"]["기준"] == []
    assert set(gap["근거"]["비교"]) == {HW, SS}
    assert kinds(base, "STD_CM_ONE") == []
    # 기준이 통합 담보로 덮는 부분 담보는 빈자리가 아니라 범위 차이다
    assert kinds(base, "STD_CA_P1") == [(I.SCOPE, I.MISSING_SIDE)]
    scope = find(base, I.SCOPE, "STD_CA_P1", I.MISSING_SIDE)
    assert scope["항목"][0]["덮임"] == "넓은 담보" and scope["항목"][0]["덮는담보"] == ["통합"]
    # 부분 담보를 일부만 가지면 범위 차이로 적고 빠진 부분 담보를 적는다
    part = find(base, I.SCOPE, "STD_CA_U2", I.MISSING_SIDE)
    assert (part["항목"][0]["덮임"], part["항목"][0]["일부만"], part["항목"][0]["빠진부분담보"]) == ("부분 담보", True, ["부분Q2"])
    # 좁은 담보만 가지면 넓은 담보는 빈자리이고, 좁은 담보는 상대가 넓은 담보로 덮으므로 고유가 아니다
    wide = find(base, I.GAP, "STD_BR_WIDE")
    assert wide["변수"]["기준좁은담보"] == ["좁은 뇌"] and len(wide["근거"]["기준"]) == 1
    assert kinds(base, "STD_BR_NARROW") == [(I.SCOPE, I.ONLY_SIDE)]
    assert kinds(base, "STD_HT_ONLY") == [(I.UNIQUE, "")]
    assert find(base, I.UNIQUE, "STD_HT_ONLY")["점수"] == 27
    # 기준만 가진 통합 담보를 상대가 부분 담보 일부로 덮고, 기준만 가진 부분 담보를 상대가 통합 담보로 덮는다
    only_u = find(base, I.SCOPE, "STD_CA_U", I.ONLY_SIDE)
    assert [(i["덮임"], i["일부만"], i["빠진부분담보"]) for i in only_u["항목"]] == [("부분 담보", True, ["부분2"])] * 2
    only_q1 = find(base, I.SCOPE, "STD_CA_Q1", I.ONLY_SIDE)
    assert only_q1["변수"]["덮는담보"] == {"한화생명": ["통합2"], "삼성화재": ["통합2"]}


def test_condition_gap_and_design_difference(result):
    base = result["기준"][0]
    worse = find(base, I.CONDITION, "STD_CM_C1", I.WORSE)
    assert worse["비교종형ID"] == [HW, SS]
    assert [(i["종형ID"], i["항목"], i["기준"], i["상대"]) for i in worse["항목"]] == [(HW, "면책", "90일", "0일"), (SS, "면책", "90일", "0일")]
    assert worse["변수"]["차이"] == {"한화생명": ["면책 90일 대 0일"], "삼성화재": ["면책 90일 대 0일"]}
    assert worse["지급액"][HW]["지급액"] == I.WORSE            # 지급액 우열은 비교표 부호를 옮긴 것
    assert worse["지급액"][HW]["비교표부호"][0] == "b"
    # 최초 1회 대 회당은 회당 쪽이 낫다. 같은 회당인 삼성화재와는 같음이라 시사점이 없다
    better = find(base, I.CONDITION, "STD_CA_C2", I.BETTER)
    assert better["비교종형ID"] == [HW]
    assert kinds(base, "STD_CA_C2") == [(I.CONDITION, I.BETTER)]
    # 회당 대 연간 1회는 우열 없이 설계 차이
    assert kinds(base, "STD_CA_C3") == [(I.DESIGN, "")]
    design = find(base, I.DESIGN, "STD_CA_C3")
    assert design["변수"]["상대지급형태"] == {"한화생명": "연간 1회"}


def test_held_verdict_is_not_an_insight(result):
    base = result["기준"][0]
    assert kinds(base, "STD_CA_C4") == []
    held = [x for x in base["보류비교"] if x["표준담보ID"] == "STD_CA_C4"]
    assert len(held) == 2 and all(x["사유"] == [f"감액: {I.HOLD_EXCEPTION}"] for x in held)
    assert base["조건우열분포"][HW][I.HOLD] == 1


def test_different_coverage_limits_hold_the_whole_comparison(book):
    """2026-12-29 2차 보완 S1: 두 대표 급부의 보장 범위 한정이 다르면 면책, 감액, 지급 형태를 모두 비교하지 않고 판정 보류로 둔다. 조건 격차와
    설계 차이도 나오지 않는다. 한정이 같으면 비교하고, 끄면 앞의 결과로 돌아간다."""
    by_std = {m["급부ID"]: m["확정표준담보ID"] for m in book.t["hum_담보매핑"]}
    std_of = {s["표준담보ID"]: s for s in book.t["hum_표준담보사전"]}
    for sid in ("STD_CM_C1", "STD_CA_C3"):
        std_of[sid]["급부유형"] = "치료"

    def rename(sid, owner, text):
        for b in book.t["sys_급부"]:
            if by_std[b["급부ID"]] == sid and b["특약ID"] == f"{owner}_T":
                b["원시급부명"] = text
    rename("STD_CM_C1", HW, "비급여 시험치료비")
    rename("STD_CA_C3", HW, "상급종합병원 시험치료비")
    base = I.analyze(Data(book.t), REL)["기준"][0]
    assert find(base, I.CONDITION, "STD_CM_C1", I.WORSE)["비교종형ID"] == [SS]
    assert kinds(base, "STD_CA_C3") == []
    held = {(x["표준담보ID"], x["비교종형ID"]): x for x in base["보류비교"]}
    one = held[("STD_CM_C1", HW)]
    assert one["사유"] == [f"대표 급부: {I.HOLD_SCOPE}(타사: 비급여 치료 한정)"] and one["보류밖판정"] is None
    assert [(i["항목"], i["기준"], i["상대"], i["판정"], i["사유"]) for i in one["항목"]] == [
        ("면책", "90일", "0일", I.HOLD, I.HOLD_SCOPE), ("감액", "감액 없음", "감액 없음", I.HOLD, I.HOLD_SCOPE),
        ("지급 형태", "최초 1회", "최초 1회", I.HOLD, I.HOLD_SCOPE)]
    assert held[("STD_CA_C3", HW)]["사유"] == [f"대표 급부: {I.HOLD_SCOPE}(타사: 상급종합병원 한정)"]
    # 양쪽이 같은 한정이면 비교하고, 우체국만 한정이면 보류한다
    rename("STD_CM_C1", BASE, "비급여 시험치료비")
    base = I.analyze(Data(book.t), REL)["기준"][0]
    assert find(base, I.CONDITION, "STD_CM_C1", I.WORSE)["비교종형ID"] == [HW]
    held = {(x["표준담보ID"], x["비교종형ID"]): x["사유"] for x in base["보류비교"]}
    assert held[("STD_CM_C1", SS)] == [f"대표 급부: {I.HOLD_SCOPE}(우체국: 비급여 치료 한정)"]
    with I.before_revision_1229_2():
        old = I.analyze(Data(book.t), REL)["기준"][0]
    assert find(old, I.CONDITION, "STD_CM_C1", I.WORSE)["비교종형ID"] == [HW, SS] and kinds(old, "STD_CA_C3") == [(I.DESIGN, "")]


def test_revision_1229_2_can_be_switched_off_for_comparison():
    assert set(I.REVISION_1229_2) == {"S1"}
    with pytest.raises(RuntimeError):
        with I.before_revision_1229_2():
            assert I.OFF == {"S1"}
            raise RuntimeError
    assert I.OFF == set()


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
@pytest.mark.parametrize("on", [False, True])
def test_real_snapshot_ranked_pairs_have_the_same_coverage_limits(monkeypatch, on):
    """우위, 열위, 우열 혼재, 같음인 비교 건은 비교한 두 급부의 보장 범위 한정이 같다(20개 기관). 비교한 급부는 대표 급부이거나 상급종합병원 급부끼리의
    짝이다(pair_reps. 2026-12-31 보완 S3). 짝짓는 스위치(config.SCREEN_TOP_HOSPITAL_PAIRS)를 켠 상태와 끈 상태 모두 본다."""
    monkeypatch.setattr(config, "SCREEN_TOP_HOSPITAL_PAIRS", on)
    data = load(SNAPSHOT, "all")
    ranked = 0
    for base in I.analyze(data)["기준"]:
        ours = I.Holding(data, base["종형ID"])
        theirs = {p["종형ID"]: I.Holding(data, p["종형ID"]) for p in base["맞붙는종형"]}
        for p in base["비교쌍목록"]:
            if p["판정"] == I.HOLD:
                continue
            ranked += 1
            sid = p["표준담보ID"]
            rb, ro, paired = I.pair_reps(data, ours, theirs[p["비교종형ID"]], sid)
            assert I.scope_reason(data, rb, ro) is None and (on or not paired), (base["종형ID"], p)
    assert ranked > 0


def test_renewal_only_exception_becomes_a_condition_gap(book):
    for b in book.t["sys_급부"]:
        if b["감액예외"]:
            b["감액예외"] = RENEWAL
    with I.before_revision_1223():
        old = I.analyze(Data(book.t), REL)["기준"][0]
    new = I.analyze(Data(book.t), REL)["기준"][0]
    assert kinds(old, "STD_CA_C4") == [] and old["조건우열분포"][HW][I.HOLD] == 1
    assert find(new, I.CONDITION, "STD_CA_C4", I.WORSE)["비교종형ID"] == [HW, SS]
    assert not [x for x in new["보류비교"] if x["표준담보ID"] == "STD_CA_C4"] and new["조건우열분포"][HW][I.HOLD] == 0


def test_pending_rows_are_left_out_and_counted(result):
    base = result["기준"][0]
    for sid in ("STD_CA_GAP2", "STD_CM_GAP3", "STD_CM_GAP4", "STD_CM_C6"):
        assert kinds(base, sid) == [], sid
    dropped = {(x["유형"], x["표준담보ID"]): x["사유"] for x in base["뺀시사점"]}
    # 사유 글은 종형ID 대신 종형 이름(회사 이름과 종형명)을 적는다(용어 대조표 112의 비고)
    assert dropped == {
        (I.GAP, "STD_CA_GAP2"): ["기준 종형에 이 담보를 보장할 수 있는 매핑 검수 대기 급부가 있음"],
        (I.GAP, "STD_CM_GAP3"): ["보유 회사 수가 매핑 검수 대기 급부에 달려 있음"],
        (I.GAP, "STD_CM_GAP4"): ["보유한 쪽의 이 담보 급부가 모두 추출 검수 대기"],
        (I.CONDITION, "STD_CM_C6"): ["한화생명 간편가입325 매핑 검수 대기 1건", "삼성화재 간편가입325 매핑 검수 대기 1건"],
    }
    assert not any(v in r for rs in dropped.values() for r in rs for v in (HW, SS))
    assert base["뺀수"] == {I.GAP: 3, I.CONDITION: 1, I.UNIQUE: 0, I.DESIGN: 0, I.SCOPE: 0}
    # 한쪽만 추출 검수 대기면 그 비교 종형만 빼고 시사점은 남긴다
    c5 = find(base, I.CONDITION, "STD_CM_C5", I.WORSE)
    assert c5["비교종형ID"] == [SS]
    assert c5["뺀비교종형"] == [{"종형ID": HW, "사유": ["한화생명 간편가입325 추출 검수 대기 1건"]}]
    assert base["뺀비교쌍"] == 3


def test_summary_counts_and_order(result):
    base = result["기준"][0]
    assert base["유형별"] == {I.GAP: 2, I.CONDITION: 3, I.UNIQUE: 1, I.DESIGN: 1, I.SCOPE: 5}
    assert result["요약"]["유형별"] == base["유형별"]
    assert result["요약"]["시사점수"] == 12
    scores = [x["점수"] for x in base["시사점"]]
    assert scores == sorted(scores, reverse=True)
    assert base["시사점"][0]["유형"] == I.GAP
    ids = [x["시사점ID"] for x in base["시사점"]]
    assert len(ids) == len(set(ids))
    tags = result["요약"]["지급형태꼬리표"]
    assert tags["EPOST"]["문구있음"] == tags["EPOST"]["급부"] and tags["EPOST"]["비율"] == 1.0


# ---------- 실제 사본 ----------
# 감액예외 글을 하나씩 읽고 분류한 사본의 시각과 그때의 수: (서로 다른 글, 급부 행). 다른 사본에서는 수를 비교하지 않는다
EXCEPTION_COUNTS = ("2026-12-27T09:18", {"통과": (23, 419), "보류": (95, 568)})
OTHER_CASE = re.compile(r"재해|상해|질병|질환|암|태아|수술|입원|진단|치료|사망")


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_snapshot_reduction_exceptions_are_classified():
    data = load(SNAPSHOT, "all", "all")
    rows = Counter(b["감액예외"] for b in data.benefits.values() if b.get("감액예외"))
    # 통과는 급부가 속한 특약의 이름까지 본다(가입 형태로 시작하는 글. exception_text). 같은 글은 어느 급부에서나 결과가 같다
    results: dict[str, set[bool]] = {}
    for bid, b in data.benefits.items():
        if b.get("감액예외"):
            text = I.exception_text(b["감액예외"], data.benefit_view(bid)["renewalRider"])
            results.setdefault(b["감액예외"], set()).add(I.renewal_only(text))
    assert all(len(x) == 1 for x in results.values())
    passed = {t: n for t, n in rows.items() if results[t] == {True}}
    # 표에 적힌 기간을 풀이한 앞절의 '수술을 받는 경우'는 다른 예외가 아니다(R7. 메트라이프생명 간편54대생활질환수술특약의 급부 2행)
    means = {t: n for t, n in passed.items() if "기간 동안에 수술을 받는 경우를 의미하며" in t}
    assert len(means) <= 1 and sum(means.values()) in (0, 2)
    assert passed and all("갱신" in t and (t in means or not OTHER_CASE.search(t)) for t in passed)
    # 가입 형태로 시작하는 글은 든든한건강종신보험 2506 의 1종(20년갱신형) 특약 급부 7행뿐이다(2026-12-24)
    headed = {t: n for t, n in passed.items() if not I.renewal_only(t)}
    assert all(t.startswith("1종(20년갱신형) 갱신계약의 경우") for t in headed)
    owners = {data.riders[b["특약ID"]]["종형ID"].split("_")[1] for b in data.benefits.values() if b.get("감액예외") in headed}
    assert owners <= {"P400063"} and sum(headed.values()) in (0, 7)
    stamp, counts = EXCEPTION_COUNTS
    if str(data.meta.get("snapshot_at")).startswith(stamp):
        held = {t: n for t, n in rows.items() if t not in passed}
        assert {k: (len(v), sum(v.values())) for k, v in (("통과", passed), ("보류", held))} == counts
        # 갱신이라는 낱말이 있는데 보류한 글에는 모두 다른 경우를 가리키는 낱말이 있다
        assert all(OTHER_CASE.search(t) for t in held if "갱신" in t)


# 감액예외를 cut_case 로 나눈 수: (서로 다른 글, 급부 행). 2026-12-31 에 R3~R6 이 읽는 글을 하나씩 보고 고정했다.
# 급부 행을 더하고 R7 을 넣은 뒤의 수로 바꿨다. 2027-01-02 13:05 자료에서도 수가 같다(읽지 못한 글은 R7 이 없으면 90개, 403행이다)
CUT_CASES = ("2027-01-02T13:05", {I.CUT_INJURY: (94, 448), I.CUT_SMALL: (5, 28), I.CUT_PARTS: (2, 2), I.CUT_UNREAD: (80, 373)})


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_snapshot_exceptions_read_by_revision_1231():
    """재해 예외로 읽은 글에는 모두 재해, 상해, 질병 가운데 하나가 있고 태아, 병명 같은 다른 경우의 말이 없다. 재해도 감액하는 급부의 목록은 자료에
    있으면 감액 값이 있고 감액예외 글이 없다."""
    data = load(SNAPSHOT, "all", "all")
    found: dict[str, Counter] = {}
    for bid, b in data.benefits.items():
        if b.get("감액예외") and (case := I.cut_case(data.benefit_view(bid))):
            found.setdefault(case, Counter())[b["감액예외"]] += 1
    assert all(re.search("재해|상해|질병", t) and not re.search("태아|근골격|척추|치아|에 대한", t) for t in found[I.CUT_INJURY])
    listed = [data.benefit_view(b) for b in I.INJURY_CUT if b in data.benefits]
    assert all(v["red"] and not v["exc"] for v in listed)
    stamp, counts = CUT_CASES
    if str(data.meta.get("snapshot_at")).startswith(stamp):
        assert {k: (len(v), sum(v.values())) for k, v in found.items()} == counts and len(listed) == len(I.INJURY_CUT)


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_real_snapshot_runs_and_holds_together():
    data = load(SNAPSHOT)
    result = I.analyze(data)
    s = result["요약"]
    assert s["기준종형수"] > 0 and s["시사점수"] > 0 and s["비교쌍"] > 0
    assert all(s["유형별"][t] > 0 for t in (I.GAP, I.CONDITION, I.DESIGN, I.SCOPE))
    assert result["담보관계수"] > 0 and result["담보관계확인"] == []
    assert {"EPOST", "HANWHALIFE", "SAMSUNGFIRE"} <= set(s["지급형태꼬리표"])
    assert all(st["비율"] and st["비율"] > 0 for st in s["지급형태꼬리표"].values() if st["문구있음"])
    for b in result["기준"]:
        assert data.variants[b["종형ID"]]["기관코드"] == "EPOST"
        own = set(C.collect(data, b["종형ID"])[0])
        peers = {p["종형ID"] for p in b["맞붙는종형"]}
        for ins in b["시사점"]:
            assert set(ins["비교종형ID"]) <= peers
            bids = ins["근거"]["기준"] + [x for v in ins["근거"]["비교"].values() for x in v]
            assert bids and all(x in data.benefits for x in bids)
            if ins["유형"] == I.GAP:
                assert ins["표준담보ID"] not in own
            if ins["유형"] in (I.UNIQUE, I.CONDITION, I.DESIGN):
                assert ins["표준담보ID"] in own


# ---------- 금액 하나로 담기지 않는 급부(지급기준구분 차등지급 따위) ----------
def form_book():
    b = Book()
    names = {"STD_CA_F1": "금액 없는 상대", "STD_CA_F2": "감액 견줌", "STD_CA_F3": "같은 꼴", "STD_CA_F4": "대표 밖"}
    b.t["hum_표준담보사전"] = [std(sid, "암보장", name) for sid, name in names.items()]
    b.ben(BASE, "STD_CA_F1", limit="수술 1회당"); b.ben(HW, "STD_CA_F1", wait=90, limit="연간 3회한", basis="차등지급")
    b.ben(BASE, "STD_CA_F2", red=(12, 0.5)); b.ben(HW, "STD_CA_F2", basis="실손보상")
    b.ben(BASE, "STD_CA_F3", basis="차등지급"); b.ben(HW, "STD_CA_F3", basis="차등지급")
    b.ben(BASE, "STD_CA_F4"); b.ben(HW, "STD_CA_F4"); b.ben(HW, "STD_CA_F4", basis="분할지급")
    assert check_rows("sys_급부", b.t["sys_급부"]) == {}
    return b


def test_benefit_view_carries_form_only_on_benefits_without_amount():
    data = Data(form_book().t)
    views = [data.benefit_view(bid) for bid in data.benefits]
    forms = [v for v in views if "form" in v]
    assert {v["form"] for v in forms} == {"차등지급", "실손보상", "분할지급"}
    assert all(v["base"] is None and v["pay"] is None and v["red"] == [] and v["exc"] is None for v in forms)
    assert all("form" not in v for v in views if v["pay"] is not None)


def test_benefit_without_amount_is_held_not_unique_and_its_pair_is_a_design_difference():
    result = I.analyze(Data(form_book().t), REL)["기준"][0]
    assert result["맞붙는종형"][0]["종형ID"] == HW
    # 상대가 금액 없는 급부로만 가진 담보도 보유다. 고유가 아니다
    assert kinds(result, "STD_CA_F1") == [(I.DESIGN, "")]
    pair = next(p for p in result["비교쌍목록"] if p["표준담보ID"] == "STD_CA_F1")
    assert (pair["판정"], pair["지급형태"]) == (I.HOLD, I.DIFF)
    held = next(x for x in result["보류비교"] if x["표준담보ID"] == "STD_CA_F1")
    items = {i["항목"]: i for i in held["항목"]}
    assert (items[I.REDUCTION]["판정"], items[I.REDUCTION]["사유"]) == (I.HOLD, I.HOLD_FORM_CUT)
    assert (items[I.REDUCTION]["기준"], items[I.REDUCTION]["상대"]) == ("감액 없음", I.CUT_IN_SOURCE)
    assert (items[I.PAY]["기준"], items[I.PAY]["상대"]) == ("정액 지급(수술 1회당)", "차등지급")
    assert items[I.WAIT]["판정"] == I.BETTER                # 면책은 그대로 견준다
    design = find(result, I.DESIGN, "STD_CA_F1")
    assert design["변수"]["기준지급형태"] == "정액 지급(수술 1회당)" and design["변수"]["상대지급형태"] == {"한화생명": "차등지급"}
    assert design["지급액"][HW] == {"비교표부호": "x", "지급액": None, "사유": I.AMOUNT_FORM}


def test_empty_cut_of_a_benefit_without_amount_is_not_read_as_no_cut():
    result = I.analyze(Data(form_book().t), REL)["기준"][0]
    # 기준은 1년 50% 감액, 상대는 감액 칸이 빈 실손보상. 감액 없음으로 견주면 조건 못함이 나온다
    assert (I.CONDITION, I.WORSE) not in kinds(result, "STD_CA_F2")
    assert kinds(result, "STD_CA_F2") == [(I.DESIGN, "")]
    assert next(p for p in result["비교쌍목록"] if p["표준담보ID"] == "STD_CA_F2")["판정"] == I.HOLD
    assert not [x for x in result["시사점"] if x["유형"] == I.CONDITION]


def view(red=(), form=None, exc=None, wait=0, **more):
    return {"wait": wait, "red": [list(x) for x in red], "exc": exc, "limit": "최초 1회한", **({"form": form} if form else {}), **more}


def test_cut_of_a_benefit_without_amount_is_compared_when_it_was_read():
    # 2026-12-14 실무자 답("감액을 적는다"): 금액 없는 급부의 감액 칸에 값이 있으면 금액 급부와 같은 규칙으로 비교한다
    half = [(12, 0.5)]
    res = I.compare_conditions(view(), view(half, "차등지급"))
    red = next(i for i in res["항목"] if i["항목"] == I.REDUCTION)
    assert (red["판정"], red["기준"], red["상대"]) == (I.BETTER, "감액 없음", I.reduction_text(half))
    assert (res["판정"], res["지급형태"]) == (I.BETTER, I.DIFF)        # 지급 형태가 다르면 우열에 넣지 않고 면책과 감액으로 정한다
    assert I.compare_conditions(view(half), view(half, "실손보상"))["판정"] == I.SAME
    # 같은 금액 없는 값끼리는 감액을 비교하지만 지급 형태가 판정 보류라 종합도 판정 보류다
    same = I.compare_conditions(view(half, "차등지급"), view([(12, 0.3)], "차등지급"))
    assert next(i for i in same["항목"] if i["항목"] == I.REDUCTION)["판정"] == I.BETTER
    assert (same["판정"], same["보류밖판정"]) == (I.HOLD, I.BETTER)
    # 감액예외가 있으면 금액 급부처럼 판정 보류다
    assert next(i for i in I.compare_conditions(view(half), view(half, "차등지급", exc="재해는 감액 없음"))["항목"]
                if i["항목"] == I.REDUCTION)["사유"] == I.HOLD_EXCEPTION


def test_empty_cut_of_a_benefit_without_amount_stays_held_and_excluded_coverages_keep_holding():
    half = [(12, 0.5)]
    # 빈 값은 감액 없음이 아니다(아직 읽지 않은 행일 수 있다). 한쪽에 값이 있어도 판정 보류다
    for base, other, why in ((view(half), view(form="차등지급"), I.HOLD_FORM_CUT),
                             (view(half, "차등지급"), view(form="차등지급"), I.HOLD_SAME_FORM_CUT)):
        red = next(i for i in I.compare_conditions(base, other)["항목"] if i["항목"] == I.REDUCTION)
        assert (red["판정"], red["사유"], red["상대"]) == (I.HOLD, why, I.CUT_IN_SOURCE)
    # 금액 비교에서 빼는 담보의 급부(amountExcluded)는 금액 급부라 감액 값이 있어도 지금처럼 판정 보류다
    excluded = view(half, "분할지급", amountExcluded=True)
    red = next(i for i in I.compare_conditions(view(half), excluded)["항목"] if i["항목"] == I.REDUCTION)
    assert (red["판정"], red["사유"], red["상대"]) == (I.HOLD, I.HOLD_FORM_CUT, I.CUT_IN_SOURCE)
    assert I.cut_unread(excluded) and I.cut_unread(view(form="차등지급"))
    assert not I.cut_unread(view(half, "차등지급")) and not I.cut_unread(view())


def test_a_read_cut_on_a_benefit_without_amount_can_make_a_condition_gap():
    b = form_book()
    b.t["hum_표준담보사전"].append(std("STD_CA_F5", "암보장", "감액 읽음"))
    b.ben(BASE, "STD_CA_F5"); b.ben(HW, "STD_CA_F5", basis="차등지급", red=(12, 0.5))
    assert check_rows("sys_급부", b.t["sys_급부"]) == {}
    result = I.analyze(Data(b.t), REL)["기준"][0]
    assert kinds(result, "STD_CA_F5") == sorted([(I.CONDITION, I.BETTER), (I.DESIGN, "")])
    # 감액이 빈 다른 금액 없는 급부는 그대로 판정 보류다
    assert next(p for p in result["비교쌍목록"] if p["표준담보ID"] == "STD_CA_F2")["판정"] == I.HOLD


def test_same_form_on_both_sides_is_held_not_a_design_difference():
    result = I.analyze(Data(form_book().t), REL)["기준"][0]
    assert kinds(result, "STD_CA_F3") == []
    held = next(x for x in result["보류비교"] if x["표준담보ID"] == "STD_CA_F3")
    items = {i["항목"]: i for i in held["항목"]}
    assert (items[I.PAY]["판정"], items[I.PAY]["사유"]) == (I.HOLD, I.HOLD_SAME_FORM)
    assert (items[I.REDUCTION]["판정"], items[I.REDUCTION]["사유"]) == (I.HOLD, I.HOLD_SAME_FORM_CUT)


def test_installments_are_compared_only_when_their_terms_were_checked(monkeypatch):
    """2026-12-31 보완 T14: 양쪽이 분할지급이고 지급 주기, 기간, 장해지급률을 확인한 급부이면 그 조건으로 비교한다. 모두 같으면 감액까지 비교하고, 하나라도
    다르면 지급 형태와 감액이 모두 다름이다. 확인하지 않은 급부끼리는 판정 보류, 정액과는 다름 그대로다."""
    rows = {"A": ("매월", "5년", ""), "B": ("매월", "5년", ""), "C": ("매년", "10년", "50% 이상"), "D": ("매년", "10년", "20% 이상")}
    for k, v in rows.items():
        monkeypatch.setitem(I.INSTALLMENTS, k, (*v, "시험"))
    half = [[12, 0.5]]

    def ben(bid, red=(), form="분할지급"):
        return view(red=red, form=form, id=bid, amountExcluded=True)

    def out(a, b):
        r = I.compare_conditions(a, b)
        red, pay = r["항목"][1:]
        return r["판정"], (red["기준"], red["상대"], red["판정"]), (pay["기준"], pay["상대"], pay["판정"])
    same = "분할지급(매월, 5년)"
    assert out(ben("A", half), ben("B", half)) == (I.SAME, ("1년 50%", "1년 50%", I.SAME), (same, same, I.SAME))
    assert out(ben("A", half), ben("B", [[12, 0.25]]))[0] == I.BETTER
    # 한쪽이라도 감액이 비어 있으면 감액은 판정 보류다
    assert out(ben("A"), ben("B", half)) == (I.HOLD, (I.CUT_IN_SOURCE, "1년 50%", I.HOLD), (same, same, I.SAME))
    for a, b in (("A", "C"), ("C", "D")):
        verdict, red, pay = out(ben(a, half), ben(b))
        assert verdict == I.SAME and red == ("1년 50%", I.CUT_IN_SOURCE, I.DIFF) and pay[2] == I.DIFF
    assert pay[:2] == ("분할지급(매년, 10년, 장해지급률 50% 이상)", "분할지급(매년, 10년, 장해지급률 20% 이상)")
    assert out(ben("A", half), ben("Z", half))[0] == I.HOLD                                     # 확인하지 않은 분할지급
    assert out(ben("A", half), view(red=half, id="B"))[2][2] == I.DIFF                          # 정액 급부
    assert out(ben("A", half), ben("B", half, form="차등지급"))[2][2] == I.DIFF
    with I.before_revision_1231():
        assert out(ben("A", half), ben("B", half))[1:] == (("원문 확인", "원문 확인", I.HOLD), ("분할지급", "분할지급", I.HOLD))


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_checked_installments_are_installment_benefits_in_the_snapshot():
    data = load(SNAPSHOT, "all", "all")
    assert {data.benefit_view(b).get("form") for b in I.INSTALLMENTS if b in data.benefits} == {I.INSTALLMENT}


def test_benefit_without_amount_beside_the_representative_counts_as_an_other_line():
    data = Data(form_book().t)
    result = I.analyze(data, REL)["기준"][0]
    hold = I.Holding(data, HW)
    rep = hold.rep("STD_CA_F4")
    assert "form" not in rep                                 # 금액 급부가 대표다
    assert hold.other_lines("STD_CA_F4", rep) == 1
    pair = next(p for p in result["비교쌍목록"] if p["표준담보ID"] == "STD_CA_F4")
    assert pair["판정"] == I.SAME and kinds(result, "STD_CA_F4") == []
    assert I.condition_signature(rep)[-1] is None


def test_compare_pay_with_forms():
    assert I.compare_pay("최초 1회한", None, None, "현물급부")["판정"] == I.DIFF
    assert I.compare_pay(None, None, "분할지급", "현물급부")["판정"] == I.DIFF
    out = I.compare_pay("해당 장해지급률", "연간 1회한", None, "차등지급")
    assert (out["기준"], out["상대"], out["판정"]) == ("정액 지급", "차등지급", I.DIFF)
    # 금액 급부끼리는 지금과 같다
    assert I.compare_pay("최초 1회한", "연간 1회한") == I.compare_pay("최초 1회한", "연간 1회한", None, None)
