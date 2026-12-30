"""가입금액 1,000만 원 기준 보장금액 비교(site/amount_basis.py): 환산, 일당 급부의 두 구조 구분, 가입금액 범위 밖, 구조 차이 알림,
매핑 검수 대기, 비교의 방향과 배수, 문장. 지어낸 작은 사본으로 본다(실제 사본 자료의 규약은 tests/test_console4_data.py)."""
from __future__ import annotations

import pytest

from postlife.site import amount_basis as AB
from postlife.site import insights as I
from postlife.site import same_benefit as SB
from postlife.site.model import Data
from test_site_same_benefit import AGE50, Book, P, SID, SID2, V

SID_DAY = "STD_CA_HOSP"


class AmountBook(Book):
    def __init__(self):
        super().__init__()
        self.t["hum_표준담보사전"].append({**self.t["hum_표준담보사전"][0], "표준담보ID": SID_DAY, "표준담보명": "암 입원일당",
                                       "급부유형": "입원", "비교기준단위만원": 1})

    def amount(self, vid, sid):
        data = Data(self.t)
        return AB.compute(data, I.Holding(data, vid), sid, AGE50)


@pytest.fixture()
def book():
    b = AmountBook()
    b.main = b.rider(V, "M", "주계약", lo=1000, hi=4000, main=True)
    b.ben(b.main, None, 1000, 1000)
    b.cond(b.main, V, 15, 65, 4000)
    return b


def test_amount_benefit_is_scaled_to_ten_million(book):
    a = book.rider(V, "A", "암수술특약", lo=500, hi=2000)
    book.ben(a, SID2, 1000, 300)
    book.cond(a, V, 15, 65, 2000)
    r = book.amount(V, SID2)
    assert r["계산"] and r["형식"] == AB.KIND_AMOUNT and r["지급액"] == 300 and r["기준금액"] == 1000
    assert r["지급률"] == 0.3 and not r["곧지급액"] and r["범위"] == AB.RANGE_IN and r["최저"] == 500 and r["최고"] == 2000
    # 가입금액 100만 원에 30만 원으로 적힌 급부도 1,000만 원이면 300만 원, 비율 급부(가입금액의 100%)는 1,000만 원
    b = book.rider(P, "B", "수술비")
    book.ben(b, SID2, 100, 100, basis="가입금액비율")
    rp = book.amount(P, SID2)
    assert rp["지급액"] == 1000 and rp["곧지급액"] and rp["비율"] and rp["범위"] == AB.RANGE_NO_DATA


def test_out_of_range_reports_the_amount_that_can_be_bought(book):
    a = book.rider(P, "A", "수술비", lo=10, hi=500)
    book.ben(a, SID2, 100, 100, basis="가입금액비율")
    r = book.amount(P, SID2)
    assert r["범위"] == AB.RANGE_OVER and r["지급액"] == 1000 and r["가능가입"] == 500 and r["가능지급액"] == 500
    assert "1,000만 원으로 가입할 수 없음(최고 500만 원)" in r["알림"]
    lo = book.rider(V, "L", "진단특약", lo=2000, hi=4000)
    book.ben(lo, SID, 2000, 2000)
    r2 = book.amount(V, SID)
    assert r2["범위"] == AB.RANGE_UNDER and r2["가능가입"] == 2000 and r2["가능지급액"] == 2000
    assert "1,000만 원으로 가입할 수 없음(최저 2,000만 원)" in r2["알림"]


def test_daily_benefits_split_by_structure(book):
    """일당 급부: 기준가입금액이 100만 원 이상이고 1일당 금액이 그보다 작으면 가입금액 비례(1,000만 원 기준 1일당 금액도 싣는다),
    일당 금액 자체로 가입하는 특약(가입금액 1만 원에 1일당 1만 원, 가입금액의 100%)은 1,000만 원으로 환산하지 않는다."""
    a = book.rider(V, "D", "암입원특약", lo=500, hi=1000)
    book.ben(a, SID_DAY, 2000, 4)                   # 가입금액 2,000만 원에 1일당 4만 원
    r = book.amount(V, SID_DAY)
    assert r["형식"] == AB.KIND_DAILY_SCALED and r["1일당"] == 4 and r["기준가입"] == 2000 and r["지급액"] == 2
    assert r["기준금액"] == 1000 and r["범위"] == AB.RANGE_IN
    u = book.rider(P, "U", "입원일당특약")
    book.ben(u, SID_DAY, 1, 1)
    ru = book.amount(P, SID_DAY)
    assert ru["형식"] == AB.KIND_DAILY_UNIT and ru["1일당"] == 1 and ru["지급액"] is None and ru["범위"] is None
    assert AB.NOTE_UNIT in ru["알림"]
    assert AB.kind_of(True, {"base": 100, "pay": 100, "ratio": True}) == AB.KIND_DAILY_UNIT
    assert AB.kind_of(True, {"base": 1000, "pay": 1000, "ratio": False}) == AB.KIND_DAILY_UNIT
    assert AB.kind_of(True, {"base": 10, "pay": 5, "ratio": False}) == AB.KIND_DAILY_UNIT
    assert AB.kind_of(False, {"base": 1, "pay": 1, "ratio": False}) == AB.KIND_AMOUNT


def test_pair_direction_multiple_and_structure_note(book):
    home = {"계산": True, "형식": AB.KIND_AMOUNT, "지급액": 300, "곧지급액": False, "범위": AB.RANGE_IN, "알림": []}
    full = {**home, "지급액": 1000, "곧지급액": True, "범위": AB.RANGE_OVER, "가능가입": 500}
    p = AB.pair(home, full, "우체국", "삼성화재")
    assert p["방향"] == AB.DIR_PEER and p["배수"] == 3.3333 and p["구조다름"]
    assert p["알림"] == ["구조 상이: 삼성화재는 가입금액이 곧 지급액인 특약, 우체국은 가입금액의 일부를 지급하는 특약",
                        "삼성화재: 1,000만 원으로 가입할 수 없음(최고 500만 원)"]
    same = AB.pair(home, {**home}, "우체국", "한화생명")
    assert same["방향"] == AB.DIR_SAME and same["배수"] == 1.0 and not same["구조다름"]
    less = AB.pair(home, {**home, "지급액": 250}, "우체국", "한화생명")
    assert less["방향"] == AB.DIR_HOME and less["배수"] == 0.8333
    unit = {"계산": True, "형식": AB.KIND_DAILY_UNIT, "지급액": None, "곧지급액": False, "범위": None, "알림": []}
    scaled = {**unit, "형식": AB.KIND_DAILY_SCALED, "지급액": 2}
    q = AB.pair(scaled, unit, "우체국", "한화생명")
    assert q["방향"] is None and q["배수"] is None and q["사유"] == AB.NO_DIR_UNIT
    skipped = AB.pair(home, {"계산": False}, "우체국", "현대해상")
    assert skipped["방향"] is None and skipped["사유"] == AB.NO_DIR_SKIPPED
    # 대표 급부를 확정하지 못한 쪽이 있으면 비교하지 않는 사유에도 그 글을 적는다
    unfixed = AB.pair(home, {"계산": False, "사유": [SB.REASON_UNFIXED]}, "우체국", "동양생명")
    assert unfixed["방향"] is None and unfixed["배수"] is None and unfixed["사유"] == SB.REASON_UNFIXED


def test_scope_held_pair_has_no_amount_and_no_direction(book):
    """보장 범위 한정이 달라 판정 보류로 둔 비교 건은 보장금액 비교 두 가지 모두에서 타사의 금액과 방향을 내지 않는다(2026-12-29 권고로 정함,
    실무자 미확인). 같은 타사 급부라도 보류하지 않은 기준 종형과의 비교에는 금액이 그대로 있다."""
    a = book.rider(V, "A", "암보장특약", lo=500, hi=4000)
    book.ben(a, SID, 1000, 50)
    book.ben(a, SID2, 1000, 300, role="부수급부")
    p = book.rider(P, "A", "진단비")
    book.ben(p, SID, 100, 100, basis="가입금액비율")
    q = book.rider(P, "B", "수술비")
    book.ben(q, SID2, None, None, basis="차등지급")
    data = Data(book.t)
    hold = {v: I.Holding(data, v) for v in (V, P)}
    why = "보장 범위 한정이 우체국과 다른 급부"
    assert SB.REASON_SCOPE == why
    pairs = [(SID, P), (SID2, P)]
    for calc, amounts in ((AB, ("지급액", "기준지급", "1일당", "가능지급액")), (SB, ("필요", "가입", "지급액"))):
        pool = calc.Pool(data, AGE50)
        plain = calc.for_base(data, [V, P], [SID, SID2], pairs, hold, pool)
        held = calc.for_base(data, [V, P], [SID, SID2], pairs, hold, pool, scoped=pairs)
        assert pool.items[plain[SID]["칸"][1]]["계산"] and "1,000만 원" in plain[SID]["문장"]
        assert held[SID]["칸"][0] == plain[SID]["칸"][0]                    # 우체국 칸은 그대로다
        cell = pool.items[held[SID]["칸"][1]]
        assert not cell["계산"] and cell["사유"] == [why] and all(cell[k] is None for k in amounts)
        assert held[SID]["문장"].endswith(f"삼성화재는 {why}라 계산하지 않았습니다.")
        # 다른 사유로 계산하지 못하는 칸은 그 사유 그대로이고 번호도 같다
        assert held[SID2]["칸"] == plain[SID2]["칸"]
        # 보류한 뒤에 다시 계산해도 보류하지 않은 비교 건의 번호와 금액은 바뀌지 않는다
        assert calc.for_base(data, [V, P], [SID, SID2], pairs, hold, pool) == plain
        if calc is AB:
            assert plain[SID]["비교"][0]["방향"] == AB.DIR_PEER and plain[SID]["비교"][0]["배수"] == 20.0
            assert held[SID]["비교"][0] == {"배수": None, "방향": None, "사유": why, "구조다름": False, "알림": []}


def test_sentence_groups_orgs_by_the_shared_reason():
    home = {"계산": True, "형식": AB.KIND_AMOUNT, "지급액": 300, "곧지급액": False, "범위": AB.RANGE_IN, "알림": []}
    skip = [("한화생명", SB.REASON_SCOPE), ("동양생명", SB.REASON_UNFIXED), ("삼성화재", "기준 금액 자료 없음"), ("현대해상", SB.REASON_SCOPE)]
    text = AB.sentence("암 수술비", False, [("우체국", home)] + [(o, {"계산": False, "사유": [why]}) for o, why in skip])
    assert text.endswith("삼성화재는 기준 금액 자료 없음이라 계산하지 않았습니다. "
                         "한화생명, 현대해상은 보장 범위 한정이 우체국과 다른 급부라 계산하지 않았습니다. "
                         "동양생명은 적재하지 않은 급부가 있어 대표 급부 미확정이라 계산하지 않았습니다.")


def test_mapping_waiting_is_computed_with_note_and_rule_is_shared(book):
    """매핑 검수 대기가 남아도 확정된 급부로 계산하고 알림을 붙인다. 대표 급부는 같은 보장금액 계산과 같은 규칙(same_benefit.choose)이다."""
    a = book.rider(V, "A", "암보장특약", lo=500, hi=4000)
    book.ben(a, SID, 1000, 1000)
    book.ben(a, SID, 1000, 2000, role="부수급부", state="대기")
    r = book.amount(V, SID)
    assert r["계산"] and r["지급액"] == 1000 and f"{I.PENDING_MAPPING} 1건" in r["알림"]
    data = Data(book.t)
    s = SB.compute(data, I.Holding(data, V), SID, AGE50)
    assert (s["특약명"], s["급부명"]) == (r["특약명"], r["급부명"])
    w = book.rider(P, "W", "대기특약")
    book.ben(w, SID, 1000, 1000, state="대기")
    rw = book.amount(P, SID)
    assert not rw["계산"] and rw["사유"] == [f"{I.PENDING_MAPPING} 1건"] and rw["지급액"] is None


def test_form_benefit_falls_back_or_reports_reason(book):
    a = book.rider(P, "A", "수술비")
    book.ben(a, SID2, None, None, basis="차등지급")
    r = book.amount(P, SID2)
    assert not r["계산"] and r["사유"] == ["금액 하나로 맞출 수 없는 급부(차등지급)"]
    book.ben(a, SID2, 100, 50, role="부수급부", basis="가입금액비율")
    r2 = book.amount(P, SID2)
    # 2026-12-03 대표 급부 5차 보완(A9): 기준지급금액이 없는 차등지급 주급부 행보다 금액 급부가 대표라 바로 계산한다(대신 계산했다는 알림 없음)
    assert r2["계산"] and r2["지급액"] == 500 and SB.NOTE_ALT_REP not in r2["알림"]
    # 금액 급부가 한정 행(상급종합병원)이면 차등지급 행이 대표로 남고, 금액은 같은 담보의 금액 급부로 계산한다
    book.t["sys_급부"][-1]["원시급부명"] = "상급종합병원 수술비"
    r3 = book.amount(P, SID2)
    assert r3["계산"] and r3["지급액"] == 500 and SB.NOTE_ALT_REP in r3["알림"]


def test_sentence_lists_orgs_and_notes(book):
    home = {"계산": True, "형식": AB.KIND_AMOUNT, "지급액": 300, "곧지급액": False, "범위": AB.RANGE_IN, "알림": []}
    peer1 = {**home, "지급액": 250}
    peer2 = {**home, "지급액": 1000, "곧지급액": True, "범위": AB.RANGE_OVER, "가능가입": 500, "가능지급액": 500}
    skip = {"계산": False, "사유": ["금액 하나로 맞출 수 없는 급부(차등지급)"]}
    text = AB.sentence("암 수술비", False, [("우체국", home), ("한화생명", peer1), ("삼성화재", peer2), ("현대해상", skip)])
    assert text == ("암 수술비는 가입금액 1,000만 원 기준으로 우체국 300만 원, 한화생명 250만 원, 삼성화재 1,000만 원입니다. "
                    "삼성화재는 가입금액이 곧 지급액인 특약입니다. 삼성화재는 1,000만 원으로 가입할 수 없습니다(최고 가입금액 500만 원, "
                    "그때 500만 원). 현대해상은 금액 하나로 맞출 수 없는 급부(차등지급)라 계산하지 않았습니다.")
    # 대표 급부를 확정하지 못한 회사는 한 문장으로 모아 맨 뒤에 적는다
    unfixed = {"계산": False, "사유": [SB.REASON_UNFIXED]}
    grouped = AB.sentence("암 수술비", False, [("우체국", home), ("동양생명", unfixed), ("현대해상", skip), ("미래에셋생명", unfixed)])
    assert grouped == ("암 수술비는 가입금액 1,000만 원 기준으로 우체국 300만 원입니다. 현대해상은 금액 하나로 맞출 수 없는 급부(차등지급)라 계산하지 "
                       "않았습니다. 동양생명, 미래에셋생명은 적재하지 않은 급부가 있어 대표 급부 미확정이라 계산하지 않았습니다.")
    day = {"계산": True, "형식": AB.KIND_DAILY_SCALED, "지급액": 2, "범위": AB.RANGE_IN, "비율": False}
    unit = {"계산": True, "형식": AB.KIND_DAILY_UNIT, "지급액": None, "범위": None, "비율": False, "1일당": 1, "기준가입": 1}
    rate = {**unit, "비율": True, "기준지급": 100}
    text2 = AB.sentence("암 입원일당", True, [("우체국", day), ("한화생명", unit), ("삼성화재", rate)])
    assert text2 == ("암 입원일당은 1일당 금액으로 우체국 2만 원(가입금액 1,000만 원 기준), 한화생명 1만 원(가입금액 1만 원 기준), "
                     "삼성화재 가입금액의 100%입니다. 한화생명, 삼성화재는 일당 금액 자체로 가입하는 특약이라 가입금액 1,000만 원으로 "
                     "환산하지 않았습니다.")
    assert not any(w in text + text2 for w in ("우위", "열위", "나음", "못함"))


def test_for_base_shares_pool_and_lists_only_pairs(book):
    a = book.rider(V, "A", "암보장특약", lo=500, hi=4000)
    book.ben(a, SID, 1000, 1000)
    book.ben(a, SID2, 1000, 300, role="부수급부")
    p = book.rider(P, "A", "진단비")
    book.ben(p, SID, 100, 100, basis="가입금액비율")
    data = Data(book.t)
    hold = {v: I.Holding(data, v) for v in (V, P)}
    pool = AB.Pool(data, AGE50)
    out = AB.for_base(data, [V, P], [SID, SID2], [(SID, P)], hold, pool)
    assert list(out) == [SID] and out[SID]["칸"] == [0, 1] and out[SID]["일당"] is False
    assert out[SID]["비교"][0]["방향"] == AB.DIR_SAME and not out[SID]["비교"][0]["구조다름"]
    again = AB.for_base(data, [V, P], [SID], [(SID, P)], hold, pool)
    assert again[SID]["칸"] == [0, 1] and len(pool.items) == 2
    assert AB.guide()["기준가입금액"] == 1000 and AB.guide()["방향차례"] == list(AB.DIR_ORDER)
