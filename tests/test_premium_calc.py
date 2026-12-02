"""같은 보장금액 기준 월 보험료 계산(src/postlife/site/premium.py). 합성 자료만 쓴다."""
from __future__ import annotations

from types import SimpleNamespace

from postlife.site import premium as PM
from postlife.site.model import Cond, Data

V, V2 = "EPOST_A_111111", "HANWHALIFE_B_222222"
MAIN, A, B, C = f"{V}_TMAIN", f"{V}_TA", f"{V}_TB", f"{V2}_TC"


def prow(tid: str, age: int, sex: str, premium: int, base: float = 1000, term: str = "20년만기", pay: str = "전기납") -> dict:
    return {"보험료행ID": f"{tid}_P{age}{sex}{term}{pay}", "특약ID": tid, "가입나이": age, "성별": sex, "보험기간구분": term,
            "납입기간구분": pay, "기준가입금액만원": base, "월납보험료원": premium, "출처구분": "안내장"}


def make_data(premiums: list[dict]) -> Data:
    variants = [{"종형ID": V, "기관코드": "EPOST", "공시상품코드": "A", "종형명": "1종"},
                {"종형ID": V2, "기관코드": "HANWHALIFE", "공시상품코드": "B", "종형명": "1종"}]
    riders = [{"특약ID": MAIN, "종형ID": V, "원시특약명": "주계약", "담보구분": "주계약", "갱신여부": False, "갱신주기년": None},
              {"특약ID": A, "종형ID": V, "원시특약명": "암진단특약", "담보구분": "선택특약", "갱신여부": True, "갱신주기년": 20},
              {"특약ID": B, "종형ID": V, "원시특약명": "의무특약", "담보구분": "선택특약", "갱신여부": False, "갱신주기년": None},
              {"특약ID": C, "종형ID": V2, "원시특약명": "타사암진단특약", "담보구분": "선택특약", "갱신여부": False, "갱신주기년": None}]
    std = [{"표준담보ID": "STD_X", "표준담보명": "일반암 진단비", "비교기준단위만원": 1000, "보장대분류": "암"}]
    return Data({"sys_상품종형": variants, "sys_특약": riders, "sys_보험료예시": premiums, "hum_표준담보사전": std})


ROWS = [prow(A, 50, "M", 12500), prow(A, 40, "M", 9000), prow(A, 40, "M", 15000, term="100세만기", pay="20년납"),
        prow(A, 60, "M", 333), prow(MAIN, 50, "M", 20000), prow(MAIN, 60, "M", 30000)]
ITEM = {"계산": True, "특약명": "암진단특약", "가입": 5000, "함께": [{"특약명": "주계약", "가입": 1000}],
        "따라옴": [["암수술", None, 100, None], ["암입원", None, 1, None]]}
DETAIL = {"종형ID": V, "표준담보ID": "STD_X", "특약ID": A, "함께특약ID": [MAIN]}
CONDS = PM.conditions(Cond(age=50, sex="M", lo=50, hi=50))


def test_conditions_put_default_first():
    assert CONDS == [(50, "M"), (40, "M"), (40, "F"), (50, "F"), (60, "M"), (60, "F")]
    assert PM.conditions(Cond()) == [(40, "M"), (40, "F"), (50, "M"), (50, "F"), (60, "M"), (60, "F")]


def test_cell_scales_premium_by_amount_and_sums_together():
    data = make_data(ROWS)
    c = PM.cell(data, PM.Premiums(data), ITEM, DETAIL, CONDS)
    assert c["계산"] and c["특약명"] == "암진단특약" and c["가입"] == 5000 and c["따라옴"] == 2
    first = c["조건"][0]
    assert (first["나이"], first["성별"], first["계산"]) == (50, "M", True)
    v = first["값"][0]
    assert v == {"보험기간": "20년만기", "납입기간": "전기납", "갱신": True, "갱신주기": 20, "기준가입": 1000, "기준보험료": 12500,
                 "월보험료": 62500, "출처구분": "안내장"}
    assert first["함께"] == [{"특약명": "주계약", "가입": 1000, "월보험료": 20000, "보험기간": "20년만기", "납입기간": "전기납",
                             "갱신": False, "사유": None}]
    assert first["합계"] == 62500 + 20000 and first["합계사유"] is None
    assert PM.NOTE_PROPORTIONAL in c["알림"] and PM.NOTE_WHOLE.format(n=2) in c["알림"] and PM.NOTE_RENEWAL in c["알림"]


def test_cell_uses_only_matching_age_and_sex():
    data = make_data(ROWS)
    c = PM.cell(data, PM.Premiums(data), ITEM, DETAIL, CONDS)
    by = {(x["나이"], x["성별"]): x for x in c["조건"]}
    assert not by[(40, "F")]["계산"] and by[(40, "F")]["사유"] == [PM.REASON_NO_COND] and by[(40, "F")]["값"] == []
    assert not by[(50, "F")]["계산"]                              # 보간하지도, 다른 성별 값을 쓰지도 않는다
    # 같은 나이에 보험기간이 다른 값이 둘이면 둘 다 담고 맞추지 않는다
    assert [(x["보험기간"], x["월보험료"]) for x in by[(40, "M")]["값"]] == [("100세만기", 75000), ("20년만기", 45000)]
    assert PM.NOTE_MANY in c["알림"]
    # 주계약의 40세 보험료가 없으면 합계를 내지 않는다
    assert by[(40, "M")]["합계"] is None and by[(40, "M")]["합계사유"] == PM.TOTAL_NO_DATA
    assert by[(40, "M")]["함께"][0]["사유"] == PM.REASON_NO_DATA
    # 원 단위 반올림(333 x 5000 / 1000 = 1665, 30000 x 1000 / 1000)
    assert by[(60, "M")]["값"][0]["월보험료"] == 1665 and by[(60, "M")]["합계"] == 1665 + 30000


def test_cell_rounds_half_up():
    data = make_data([prow(A, 50, "M", 333)])
    item = {**ITEM, "가입": 500, "함께": []}
    c = PM.cell(data, PM.Premiums(data), item, {**DETAIL, "함께특약ID": []}, CONDS)
    assert c["조건"][0]["값"][0]["월보험료"] == 167                 # 166.5 → 167
    assert c["조건"][0]["합계"] == 167                               # 함께 가입하는 특약이 없으면 그 특약의 보험료


def test_cell_reasons_when_no_data():
    data = make_data(ROWS)
    prem = PM.Premiums(data)
    no_variant = PM.cell(data, prem, {**ITEM, "특약명": "타사암진단특약"}, {**DETAIL, "종형ID": V2, "특약ID": C}, CONDS)
    assert no_variant == {"계산": False, "사유": [PM.REASON_NO_DATA], "특약명": None, "가입": None, "따라옴": 0, "조건": [],
                          "알림": []}
    not_computed = PM.cell(data, prem, {"계산": False, "가입": None}, {**DETAIL, "특약ID": None}, CONDS)
    assert not_computed["사유"] == [PM.REASON_NOT_COMPUTED]
    no_rider_rows = PM.cell(data, prem, ITEM, {**DETAIL, "특약ID": B}, CONDS)
    assert no_rider_rows["사유"] == [PM.REASON_NO_DATA]
    empty = make_data([])
    assert PM.cell(empty, PM.Premiums(empty), ITEM, DETAIL, CONDS)["사유"] == [PM.REASON_NO_DATA]


def test_total_reason_when_together_amount_is_unknown():
    data = make_data(ROWS)
    item = {**ITEM, "함께": [{"특약명": "주계약", "가입": None}]}
    c = PM.cell(data, PM.Premiums(data), item, DETAIL, CONDS)
    assert c["조건"][0]["합계"] is None and c["조건"][0]["합계사유"] == PM.TOTAL_NO_AMOUNT
    assert c["조건"][0]["함께"][0]["사유"] == PM.REASON_NO_AMOUNT


def test_sentence_lists_terms_without_verdict():
    data = make_data(ROWS)
    prem = PM.Premiums(data)
    ours = PM.cell(data, prem, ITEM, DETAIL, CONDS)
    other = {**ours, "조건": [{**ours["조건"][0], "값": [{**ours["조건"][0]["값"][0], "보험기간": "100세만기", "납입기간": "20년납",
                                                       "갱신": False}], "함께": []}]}
    none = PM.cell(data, prem, ITEM, {**DETAIL, "종형ID": V2, "특약ID": C}, CONDS)
    text = PM.sentence("일반암 진단비", 1000, [("우체국", ours), ("교보생명", other), ("한화생명", none)], Cond(age=50, sex="M"))
    assert text.startswith("기본 조건(50세 남성)에서 일반암 진단비 1,000만 원에 해당하는 가입금액의 월 보험료는 ")
    assert "우체국 암진단특약 5,000만 원 월 62,500원(20년만기 전기납, 갱신형)" in text
    assert "교보생명 암진단특약 5,000만 원 월 62,500원(100세만기 20년납)" in text
    assert "보험기간과 납입기간이 달라 금액을 그대로 비교하지 않습니다." in text
    assert "함께 가입해야 하는 특약까지 더하면 우체국 월 82,500원입니다." in text
    assert "한화생명은 보험료 자료가 없어 월 보험료를 계산하지 않았습니다." in text
    assert not any(w in text for w in ("우위", "열위", "저렴", "비싸"))


def test_export_aligns_cells_with_same_benefit_pool():
    data = make_data(ROWS)
    pool = SimpleNamespace(cond=Cond(age=50, sex="M", lo=50, hi=50), items=[ITEM, {"계산": False, "가입": None}],
                           details=[DETAIL, {"종형ID": V2, "표준담보ID": "STD_X", "특약ID": None, "함께특약ID": []}])
    bases = {V: {"cols": [V, V2], "같은보장금액": {"STD_X": {"칸": [0, 1]}}}}
    out = PM.export(data, pool, bases)
    assert len(out["칸"]) == 2 and out["칸"][0]["계산"] and out["칸"][1]["사유"] == [PM.REASON_NO_DATA]
    assert set(out["문장"]) == {V} and set(out["문장"][V]) == {"STD_X"}
    assert out["글"]["조건"][0] == {"나이": 50, "성별": "M"} and out["글"]["식"] == PM.FORMULA
