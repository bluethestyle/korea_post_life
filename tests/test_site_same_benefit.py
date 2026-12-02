"""같은 보장금액 기준 비교(site/same_benefit.py): 필요 가입금액, 가입단위와 최저 가입금액, 한도 판정, 결합 제약, 따라오는 급부,
계산하지 못하는 경우. 지어낸 작은 사본으로 본다(실제 사본 자료의 규약은 tests/test_console4_data.py)."""
from __future__ import annotations

import pytest

from postlife.schema import TABS
from postlife.site import insights as I
from postlife.site import same_benefit as SB
from postlife.site.model import Cond, Data

V = "EPOST_X"                    # 우체국 시험 종형
P = "SAMSUNGFIRE_X"              # 타사 시험 종형
AGE50 = Cond(age=50, sex="M", lo=50, hi=50)
SID, SID2, SID3 = "STD_CA_DX", "STD_CA_SURG", "STD_CM_HOSP"


def row(tab, **values):
    out = {c.name: None for c in TABS[tab].columns}
    assert not set(values) - set(out), set(values) - set(out)
    out.update(values)
    return out


class Book:
    def __init__(self):
        self.t = {n: [] for n in ("sys_상품종형", "sys_특약", "sys_급부", "hum_담보매핑", "hum_표준담보사전", "sys_작업로그",
                                  "sys_가입조건", "sys_결합제약")}
        for sid, name, unit in ((SID, "암 진단비", 1000), (SID2, "암 수술비", 100), (SID3, "입원일당", 1)):
            self.t["hum_표준담보사전"].append(row("hum_표준담보사전", 표준담보ID=sid, 보장대분류="암보장", 보장중분류="암진단",
                                              표준담보명=name, 급부유형="진단", 비교기준단위만원=unit, 사용여부=True))
        for vid, org in ((V, "EPOST"), (P, "SAMSUNGFIRE")):
            self.t["sys_상품종형"].append(row("sys_상품종형", 종형ID=vid, 기관코드=org, 공시상품명="시험보험", 종형명="2종",
                                          비교역할구분="정밀비교", 심사유형="간편심사", 간편고지약칭="3.2.5", 적용시작일="2026-01-01"))
        self.n = 0

    def rider(self, vid, key, name, lo=None, hi=None, main=False):
        tid = f"{vid}_T{key}"
        self.t["sys_특약"].append(row("sys_특약", 특약ID=tid, 종형ID=vid, 특약계보키=key, 담보구분="주계약" if main else "선택특약",
                                  원시특약명=name, 최소가입금액만원=lo, 최대가입금액만원=hi))
        return tid

    def ben(self, tid, sid, base, pay, role="주급부", state="자동확정", basis=None, logged=False):
        self.n += 1
        bid = f"{tid}_B{self.n}"
        self.t["sys_급부"].append(row("sys_급부", 급부ID=bid, 특약ID=tid, 원시급부명=f"급부{self.n}", 급부역할=role,
                                   기준가입금액만원=base, 기준지급금액만원=pay, 지급기준구분=basis, 면책기간일수=0))
        if sid:
            ok = state in ("자동확정", "승인", "수정")
            self.t["hum_담보매핑"].append(row("hum_담보매핑", 급부ID=bid, 검토상태=state, 추천표준담보ID=sid,
                                           확정표준담보ID=sid if ok else None, 매핑확률=0.9))
        if logged:
            self.t["sys_작업로그"].append(row("sys_작업로그", 로그ID=f"L{self.n}", 실행일시="2026-12-01T10:00:00+09:00",
                                          작업단계="사람검토이관", 대상탭="sys_급부", 대상행ID=bid, 대상열="기준지급금액만원"))
        return bid

    def cond(self, tid, vid, lo_age, hi_age, cap):
        self.t["sys_가입조건"].append(row("sys_가입조건", 조건행ID=f"C{len(self.t['sys_가입조건'])}", 종형ID=vid, 특약ID=tid,
                                      최저가입나이=lo_age, 최고가입나이=hi_age, 구간최대가입금액만원=cap))

    def rule(self, vid, kind, base, target, num=None, unit=None, text=None):
        self.t["sys_결합제약"].append(row("sys_결합제약", 제약ID=f"R{len(self.t['sys_결합제약'])}", 종형ID=vid, 기준특약ID=base,
                                      대상특약ID=target, 제약유형=kind, 제약수치=num, 제약단위=unit, 근거문구=text))

    def calc(self, vid, sid, cond=AGE50):
        data = Data(self.t)
        return SB.compute(data, I.Holding(data, vid), sid, cond)


@pytest.fixture()
def book():
    b = Book()
    b.main = b.rider(V, "M", "주계약", lo=1000, hi=4000, main=True)
    b.ben(b.main, None, 1000, 1000)
    b.cond(b.main, V, 15, 65, 4000)
    return b


def test_amount_benefit_needs_target_times_base_over_pay_and_reports_followers(book):
    tid = book.rider(V, "A", "암보장특약", lo=500, hi=4000)
    book.ben(tid, SID, 1000, 1000)                         # 1,000만 원에 1,000만 원
    book.ben(tid, SID2, 1000, 300, role="부수급부")          # 같은 특약의 다른 급부(수술 300만 원)
    book.ben(tid, None, 1000, 50, role="부수급부")           # 표준담보에 이어지지 않은 급부
    book.cond(tid, V, 15, 65, 2000)
    r = book.calc(V, SID)
    assert r["계산"] and r["사유"] == []
    assert (r["필요"], r["가입"], r["지급액"], r["배수"], r["올림"]) == (1000, 1000, 1000, 1.0, [])
    assert r["한도"] == {"판정": SB.LIMIT_IN, "상한": 2000, "검수대기": False} and r["종합"] == SB.LIMIT_IN
    assert r["따라옴"] == [["급부3", SID2, 300, None], ["급부4", None, 50, None]]   # 급부1은 주계약
    assert [x["특약명"] for x in r["함께"]] == ["주계약"] and r["함께"][0]["가입"] == 1000 and r["함께"][0]["까닭"] == ["주계약"]
    assert SB.NOTE_NO_UNIT in r["알림"] and SB.NOTE_NO_MIN not in r["알림"]


def test_ratio_benefit_follows_the_same_formula(book):
    """가입금액 대비 비율 급부(기준가입 100, 기준지급 = 지급률)는 T ÷ 지급률이다. 지급률 100%면 가입금액 = 지급액."""
    full = book.rider(P, "R1", "진단비(100%)")
    book.ben(full, SID, 100, 100, basis="가입금액비율")
    half = book.rider(P, "R2", "수술비(50%)")
    book.ben(half, SID2, 100, 50, basis="가입금액비율")
    r = book.calc(P, SID)
    assert r["비율"] and (r["필요"], r["가입"], r["지급액"]) == (1000, 1000, 1000)
    r2 = book.calc(P, SID2)
    assert (r2["필요"], r2["가입"], r2["지급액"]) == (200, 200, 100)
    # 타사는 한도, 가입단위, 최저 가입금액 자료가 없다
    assert r["한도"]["판정"] == SB.LIMIT_NO_DATA and r["종합"] == SB.LIMIT_NO_DATA
    assert {SB.NOTE_NO_UNIT, SB.NOTE_NO_MIN, SB.NOTE_NO_LIMIT, SB.NOTE_NO_AGE} <= set(r["알림"])


def test_minimum_amount_raises_the_payout(book):
    """최저 가입금액보다 작으면 최저 가입금액으로 가입하고 지급액은 기준보다 커진다(배수)."""
    tid = book.rider(V, "S", "암수술특약", lo=500, hi=1000)
    book.ben(tid, SID2, 1000, 300)
    r = book.calc(V, SID2)
    assert r["필요"] == pytest.approx(333.33, abs=0.01)
    assert (r["가입"], r["지급액"], r["배수"], r["올림"]) == (500, 150, 1.5, [SB.UP_MIN])


def test_unit_from_rule_text_rounds_up_before_the_minimum(book):
    """가입단위는 결합 제약 근거문구("500만원 단위")에서 읽고 위로 올린다. 우체국 손 계산 예(설계 5.2절)와 같다."""
    tid = book.rider(V, "C", "암보장특약", lo=1000, hi=2000)
    book.ben(tid, SID, 2000, 3000)                           # 2,000만 원에 3,000만 원
    book.cond(tid, V, 15, 60, 2000)
    book.rule(V, "최대연동", book.main, tid, 1, "비율", "주계약 보험가입금액 이내에서 500만원 단위")
    r = book.calc(V, SID)
    assert r["가입단위"] == 500 and r["필요"] == pytest.approx(666.67, abs=0.01)
    assert (r["가입"], r["지급액"], r["배수"]) == (1000, 1500, 1.5) and r["올림"] == [SB.UP_UNIT]
    assert SB.NOTE_NO_UNIT not in r["알림"]
    main = r["함께"][0]
    assert main["가입"] == 1000 and main["까닭"] == ["주계약", "최대연동"]
    assert main["근거"] == ["주계약 보험가입금액 이내에서 500만원 단위"]


def test_max_link_raises_the_base_rider_and_checks_its_limit(book):
    """최대연동(비율)이면 기준 특약을 대상 금액 ÷ 수치 이상으로 올리고, 그 특약의 한도도 본다."""
    tid = book.rider(V, "D", "유사암특약", lo=500, hi=8000)
    book.ben(tid, SID, 1000, 200)                            # 1,000만 원에 200만 원 → 5,000만 원 필요
    book.rule(V, "최대연동", book.main, tid, 1, "비율", "특약은 주계약 보험가입금액 이내에서 가입 가능")
    r = book.calc(V, SID)
    # 이 특약은 나이별 한도 행이 없어 최대 가입금액(8,000)과 대조하고 가입연령 자료 없음을 알린다
    assert r["가입"] == 5000 and r["한도"]["판정"] == SB.LIMIT_IN and r["한도"]["상한"] == 8000
    assert SB.NOTE_NO_AGE in r["알림"]
    main = r["함께"][0]
    assert main["가입"] == 5000 and main["한도"] == {"판정": SB.LIMIT_OVER, "상한": 4000, "검수대기": False}
    assert r["종합"] == SB.LIMIT_OVER
    text = SB.sentence("암 진단비", 1000, [("우체국", r)], AGE50)
    assert "주계약 5,000만 원이 가입 한도 4,000만 원을 초과합니다" in text and "기본 조건(50세 남성)" in text


def test_fixed_amount_link_is_a_ceiling(book):
    tid = book.rider(V, "F", "특약", lo=100)
    book.ben(tid, SID, 1000, 500)
    book.rule(V, "최대연동", book.main, tid, 1000, "만원")
    r = book.calc(V, SID)
    assert r["가입"] == 2000 and r["한도"]["판정"] == SB.LIMIT_OVER and r["한도"]["상한"] == 1000


def test_limit_over_and_out_of_age(book):
    tid = book.rider(V, "O", "특약", lo=100, hi=4000)
    book.ben(tid, SID, 1000, 500)                            # 2,000만 원 필요
    book.cond(tid, V, 15, 60, 1000)
    book.cond(tid, V, 61, 70, 500)
    assert book.calc(V, SID)["한도"] == {"판정": SB.LIMIT_OVER, "상한": 1000, "검수대기": False}
    old = book.calc(V, SID, Cond(age=80, sex="M", lo=80, hi=80))
    assert old["한도"]["판정"] == SB.LIMIT_AGE and old["종합"] == SB.LIMIT_AGE


def test_prior_rider_and_mandatory_rider_are_added(book):
    first = book.rider(V, "P", "암입원수술특약", lo=500, hi=1000)
    book.ben(first, SID3, 500, 1)
    nurse = book.rider(V, "N", "요양병원암입원특약", lo=500, hi=1000)
    book.ben(nurse, SID2, 500, 100)
    forced = book.rider(V, "Z", "납입면제특약", lo=10)
    book.ben(forced, None, 10, 10)
    book.rule(V, "선행가입", first, nurse, text="암입원수술특약을 가입하는 경우에 한하여 부가")
    book.rule(V, "의무부가", nurse, forced)
    r = book.calc(V, SID2)
    together = {x["특약명"]: x for x in r["함께"]}
    assert together["암입원수술특약"]["가입"] == 500 and together["암입원수술특약"]["까닭"] == ["선행가입"]
    assert together["납입면제특약"]["가입"] == 10 and together["납입면제특약"]["까닭"] == ["의무부가"]
    assert "암입원수술특약 500만 원" in SB.phrase("우체국", r, "암 수술비", 100)


def test_exclusive_rule_blocks(book):
    a = book.rider(V, "A", "특약A", lo=100)
    book.ben(a, SID, 1000, 1000)
    b = book.rider(V, "B", "특약B", lo=100)
    book.ben(b, None, 100, 100)
    book.rule(V, "의무부가", a, b)
    book.rule(V, "배타선택", b, a)
    r = book.calc(V, SID)
    assert r["한도"]["판정"] == SB.LIMIT_EXCLUSIVE and r["종합"] == SB.LIMIT_EXCLUSIVE


def test_no_amount_benefit_is_not_computed_and_amount_line_is_used_when_there_is_one(book):
    a = book.rider(P, "A", "실손특약")
    book.ben(a, SID3, None, None, basis="실손보상")
    r = book.calc(P, SID3)
    assert not r["계산"] and r["사유"] == ["금액 하나로 맞출 수 없는 급부(실손보상)"] and r["가입"] is None
    # 괄호로 끝나는 말의 조사는 괄호 앞 말을 따른다(sales.has_final)
    assert SB.phrase("삼성화재", r, "입원일당", 1) == "삼성화재는 금액 하나로 맞출 수 없는 급부(실손보상)라 계산하지 않았습니다"
    # 같은 담보에 금액 급부가 따로 있으면 그 급부로 계산한다(대표 급부가 금액 없는 급부여도)
    b = book.rider(P, "B", "일당특약")
    book.ben(b, SID3, 1, 2, role="부수급부")
    r2 = book.calc(P, SID3)
    assert r2["계산"] and r2["특약명"] == "일당특약" and r2["가입"] == 0.5
    # 금액 없는 급부가 같은 특약에서 따라오면 유형만 적는다
    c = book.rider(P, "C", "묶음특약")
    book.ben(c, SID, 100, 100, basis="가입금액비율")
    book.ben(c, SID2, None, None, role="부수급부", basis="차등지급")
    r3 = book.calc(P, SID)
    assert r3["따라옴"] == [["급부5", SID2, None, "차등지급"]]


def test_mapping_waiting_is_computed_with_confirmed_and_flagged(book):
    """매핑 검수 대기가 남아도 확정된 급부가 있으면 그것으로 계산하고 "매핑 검수 대기 N건"을 알림에 적는다(2026-12-02 실무자 답 반영).
    확정된 급부가 없으면 그 글이 계산하지 못한 사유다. 추출 검수 대기 급부는 계산하고 알린다."""
    a = book.rider(V, "A", "암보장특약", lo=500)
    book.ben(a, SID, 1000, 1000)
    book.ben(a, SID, 1000, 2000, role="부수급부", state="대기")
    r = book.calc(V, SID)
    assert r["계산"] and r["가입"] == 1000 and r["알림"][0] == f"{I.PENDING_MAPPING} 1건"
    w = book.rider(P, "W", "대기특약")
    book.ben(w, SID3, 1, 1, state="대기")
    book.ben(w, SID3, 1, 1, state="대기")
    r0 = book.calc(P, SID3)
    assert not r0["계산"] and r0["사유"] == [f"{I.PENDING_MAPPING} 2건"] and r0["알림"] == []
    b = book.rider(P, "B", "수술특약")
    book.ben(b, SID2, 100, 100, basis="가입금액비율", logged=True)
    r2 = book.calc(P, SID2)
    assert r2["계산"] and SB.NOTE_EXTRACT in r2["알림"]


def test_fit_and_money_text():
    assert SB.fit(666.67, 500, 1000) == (1000, [SB.UP_UNIT])
    assert SB.fit(1200, 500, 1000) == (1500, [SB.UP_UNIT])
    assert SB.fit(250, None, 500) == (500, [SB.UP_MIN])
    assert SB.fit(1000, 500, 500) == (1000, [])
    assert SB.fit(None, None, None) == (None, [])
    assert [SB.money(x) for x in (1000, 1, 2.5, 15000, 20000, 666.666)] == \
        ["1,000만 원", "1만 원", "2.5만 원", "1억 5,000만 원", "2억 원", "666.67만 원"]


def test_for_base_lists_only_pairs_and_shares_pool_entries(book):
    a = book.rider(V, "A", "암보장특약", lo=500, hi=4000)
    book.ben(a, SID, 1000, 1000)
    book.ben(a, SID2, 1000, 300, role="부수급부")
    p = book.rider(P, "A", "진단비")
    book.ben(p, SID, 100, 100, basis="가입금액비율")
    data = Data(book.t)
    hold = {v: I.Holding(data, v) for v in (V, P)}
    pool = SB.Pool(data, AGE50)
    out = SB.for_base(data, [V, P], [SID, SID2], [(SID, P)], hold, pool)
    assert list(out) == [SID]                                 # 비교 건이 없는 담보(SID2)는 싣지 않는다
    assert out[SID]["칸"] == [0, 1] and out[SID]["기준지급액"] == 1000
    assert out[SID]["문장"].startswith("암 진단비 1,000만 원을 받으려면 우체국은 암보장특약 1,000만 원, 삼성화재는 진단비 1,000만 원에")
    again = SB.for_base(data, [V, P], [SID], [(SID, P)], hold, pool)
    assert again[SID]["칸"] == [0, 1] and len(pool.items) == 2
