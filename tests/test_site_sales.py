"""영업 인사이트(site/sales.py): 가입 관문, 고객군 지도의 칸 분류와 이름, 영업 인사이트의 다섯 분류와 문장 둘, 범위 머리말,
빼는 조건, 정렬, 먼저 보일 것, 분석 담당자용 집계(단정 주의, 개정 검토, 치료 여정, 한도 표, 보류 요약), 브리핑, 내보내기.

자료는 손으로 지어낸 세 회사다. 공시 원문은 옮기지 않는다.
"""
import json
from pathlib import Path

import pytest

from postlife import config, roles
from postlife.schema import TABS
from postlife.site import console4 as C4
from postlife.site import compare as C
from postlife.site import insights as I
from postlife.site import sales as S
from postlife.site import screen as SC
from postlife.site.model import Data, load
from postlife.site.relations import Relations

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
STAMP = "2026-11-20T10:00:00+09:00"

E1, E5, EG = "EPOST_E1_aaaaaa", "EPOST_E5_aaaaaa", "EPOST_EG_aaaaaa"
H1, HG = "HANWHALIFE_H1_bbbbbb", "HANWHALIFE_HG_bbbbbb"
S1, SA, SB = "SAMSUNGFIRE_S1_cccccc", "SAMSUNGFIRE_SA_cccccc", "SAMSUNGFIRE_SB_cccccc"
UNPAID = "해약환급금 미지급형"

# 종형ID, 기관, 종형명, 심사유형, 간편고지약칭, (소견개월, 입원수술년수, 중대질병년수, 수술포함, 중대질병수), 갱신, 환급, 시작일, 가입나이
VARIANTS = [
    (E1, "EPOST", "1종(간편가입315)", "간편심사", "3.1.5", (3, 1, 5, False, 6), "갱신", "표준형", "2026-06-17", [(20, 80)]),
    (E5, "EPOST", "3종(간편가입355)", "간편심사", "3.5.5", (3, 5, 5, False, 6), "갱신", "표준형", "2026-06-17", [(20, 80)]),
    (EG, "EPOST", "4종(일반가입)", "일반심사", "일반", (None,) * 5, "갱신", "표준형", "2026-06-17", [(15, 65)]),
    (H1, "HANWHALIFE", "간편가입형(1년)", "간편심사", "3.1.5", (3, 1, 5, True, 7), "비갱신", UNPAID, "2026-10-01",
     [(15, 60), (61, 80)]),
    (HG, "HANWHALIFE", "일반가입형", "일반심사", "일반", (None,) * 5, "비갱신", UNPAID, "2026-10-01", [(15, 80)]),
    (S1, "SAMSUNGFIRE", "7종(간편315)", "간편심사", "3.1.5", (3, 1, 5, True, 5), "갱신", UNPAID, "2026-07-01", []),
    (SA, "SAMSUNGFIRE", "8종(일반형)", "일반심사", "일반", (None,) * 5, "비갱신", "표준형", "2026-07-01", []),
    (SB, "SAMSUNGFIRE", "9종(미지급형,일반고지)", "일반심사", "일반", (None,) * 5, "갱신", UNPAID, "2026-07-01", []),
]


def row(tab, **values):
    out = {c.name: None for c in TABS[tab].columns}
    assert not set(values) - set(out), set(values) - set(out)
    out.update(values)
    return out


def std(sid, major, name, kind="진단"):
    return row("hum_표준담보사전", 표준담보ID=sid, 보장대분류=major, 보장중분류=major[:-2] + "시험", 표준담보명=name, 급부유형=kind,
               비교기준단위만원=1000, 사용여부=True)


class Book:
    """지어낸 사본 표. extra는 VARIANTS와 같은 꼴의 종형을 더한다."""

    def __init__(self, skip=(), extra=()):
        self.t = {name: [] for name in ("sys_상품종형", "sys_특약", "sys_급부", "hum_담보매핑", "hum_표준담보사전", "sys_작업로그",
                                        "sys_가입조건")}
        self.n = 0
        for vid, org, kind, uw, short, ask, renew, refund, start, ages in VARIANTS + list(extra):
            if vid in skip:
                continue
            months, years, major_years, surgery, major_n = ask
            self.t["sys_상품종형"].append(row(
                "sys_상품종형", 종형ID=vid, 기관코드=org, 공시상품명="시험건강보험", 종형명=kind, 비교역할구분="정밀비교", 심사유형=uw,
                간편고지약칭=short, 고지최근소견개월=months, 고지입원수술년수=years, 고지중대질병년수=major_years,
                고지수술포함여부=surgery, 고지중대질병수=major_n, 갱신유형=renew, 환급유형=refund, 적용시작일=start,
                요약서해시=f"h{vid}", 사업방법서해시=f"m{vid}"))
            self.t["sys_특약"].append(row("sys_특약", 특약ID=f"{vid}_M", 종형ID=vid, 특약계보키="M", 담보구분="주계약",
                                      원시특약명="주계약", 최대가입금액만원=4000))
            self.t["sys_특약"].append(row("sys_특약", 특약ID=f"{vid}_T", 종형ID=vid, 특약계보키="T", 담보구분="선택특약",
                                      원시특약명="시험특약", 최대가입금액만원=1000))
            for i, (lo, hi) in enumerate(ages):
                self.t["sys_가입조건"].append(row("sys_가입조건", 조건행ID=f"{vid}_C{i}", 종형ID=vid, 보험기간구분="20년",
                                              납입기간구분="20년", 최저가입나이=lo, 최고가입나이=hi, 구간최대가입금액만원=4000 - i))

    def ben(self, vid, sid, wait=0, red=None, limit="최초 1회한", exc=None, state="자동확정", pay=1000, logged=False,
            red2=None, name=None):
        self.n += 1
        bid = f"{vid}_T_B{self.n}"
        months, rate = red or (None, None)
        months2, rate2 = red2 or (None, None)
        self.t["sys_급부"].append(row("sys_급부", 급부ID=bid, 특약ID=f"{vid}_T", 원시급부명=name or f"급부{self.n}", 급부역할="주급부",
                                   기준가입금액만원=1000, 기준지급금액만원=pay, 면책기간일수=wait, 감액개월1=months, 감액지급률1=rate,
                                   감액개월2=months2, 감액지급률2=rate2,
                                   감액예외=exc, 지급횟수제한=limit, 근거문서종류="요약서", 근거문서쪽수=self.n))
        confirmed = state in ("자동확정", "승인", "수정")
        self.t["hum_담보매핑"].append(row("hum_담보매핑", 급부ID=bid, 검토상태=state, 추천표준담보ID=sid,
                                       확정표준담보ID=sid if confirmed else None, 매핑확률=0.9))
        if logged:
            self.t["sys_작업로그"].append(row("sys_작업로그", 로그ID=f"L{self.n}", 실행일시=STAMP, 작업단계="사람검토이관",
                                          대상탭="sys_급부", 대상행ID=bid, 대상열="면책기간일수", 결과="보류"))
        return bid

    def peers(self, sid, **kw):
        return [self.ben(H1, sid, **kw), self.ben(S1, sid, **kw)]


REL = Relations([
    {"관계": "통합", "넓은담보ID": "STD_CA_U", "넓은담보": None, "좁은담보ID": "STD_CA_P1", "좁은담보": None},
    {"관계": "통합", "넓은담보ID": "STD_CA_U", "넓은담보": None, "좁은담보ID": "STD_CA_P2", "좁은담보": None},
    {"관계": "포함", "넓은담보ID": "STD_CM_WIDE", "넓은담보": None, "좁은담보ID": "STD_CM_NARROW", "좁은담보": None},
])

NAMES = {
    "STD_CA_GAP": ("암보장", "암 빈자리", "진단"), "STD_CM_WIDE": ("공통보장", "넓은 입원", "입원"),
    "STD_CM_NARROW": ("공통보장", "좁은 입원", "입원"), "STD_CA_U": ("암보장", "통합 암", "치료"),
    "STD_CA_P1": ("암보장", "부분1 암", "치료"), "STD_CA_P2": ("암보장", "부분2 암", "치료"),
    "STD_HT_ONLY": ("심장보장", "심장 입원", "입원"), "STD_CM_TOP": ("공통보장", "종별 수술비(최고 종 기준)", "수술"),
    "STD_BR_C": ("뇌혈관보장", "뇌 조건", "진단"), "STD_CA_B": ("암보장", "암 나음", "진단"),
    "STD_CM_D": ("공통보장", "면책 못함", "진단"), "STD_CM_PEND": ("공통보장", "대기 빈자리", "진단"),
    "STD_CA_H": ("암보장", "감액 예외", "진단"), "STD_CM_SWAP": ("공통보장", "근거 바꿈", "진단"),
}


def fill(b: Book) -> dict:
    b.t["hum_표준담보사전"] = [std(sid, *v) for sid, v in NAMES.items()]
    ids = {}
    b.peers("STD_CA_GAP")                                                  # Q2
    b.ben(E1, "STD_CM_NARROW"); b.peers("STD_CM_WIDE")                     # Q2, 우리는 좁은 담보만
    b.ben(E1, "STD_CA_U"); b.peers("STD_CA_P1")                            # Q1: 우리 통합 담보가 넓은 담보로 덮음
    b.ben(E1, "STD_HT_ONLY")                                               # A1(입원, 주의)
    b.ben(E1, "STD_CM_TOP")                                                # A1(이름에 "최고"가 든 자료 값)
    b.ben(E1, "STD_BR_C", red=(12, 0.5)); b.peers("STD_BR_C")              # Q3 둘, 감액이 끝나면 전액
    b.ben(E1, "STD_CA_B"); b.ben(H1, "STD_CA_B", red=(12, 0.5))            # A2: 한화생명과는 깨끗한 나음(갱신유형 다름)
    b.ben(S1, "STD_CA_B", wait=90); b.ben(S1, "STD_CA_B", red=(12, 0.5))   # 삼성화재는 대표 밖에 조건이 다른 줄 1
    b.ben(E1, "STD_CM_D", wait=90)                                         # Q3: 삼성화재만, 대표 밖 다른 줄이 있어 뺌
    b.ben(S1, "STD_CM_D", pay=2000); b.ben(S1, "STD_CM_D", limit="연간 1회한")
    b.peers("STD_CM_PEND"); b.ben(E1, "STD_CM_PEND", state="대기")        # 매핑 대기 → 뺌
    b.ben(E1, "STD_CA_H", red=(12, 0.5), exc="재해는 감액하지 않음"); b.peers("STD_CA_H", wait=90)   # 판정 보류
    ids["swap_logged"] = b.ben(H1, "STD_CM_SWAP", pay=2000, logged=True)  # 대표가 작업 로그 대기
    ids["swap_ok"] = b.ben(H1, "STD_CM_SWAP")
    b.ben(S1, "STD_CM_SWAP")
    return ids


@pytest.fixture()
def book():
    b = Book()
    b.ids = fill(b)
    return b


@pytest.fixture()
def data(book):
    return Data(book.t)


@pytest.fixture()
def analysis(data):
    return I.analyze(data, REL)


def P(**kw):
    return S.Profile(**kw)


# ---------- 짝 고르기 ----------
def test_peers_prefer_the_same_renewal_then_refund(data):
    vids = I.base_variants(data)[0]
    assert C.peers(data, EG, vids) == [EG, HG, SB]          # 같은 일반심사 가운데 갱신유형이 같은 9종(첫째인 8종이 아니라)
    assert C.peers(data, E1, vids) == [E1, H1, S1]
    without = Data(Book(skip=(SB,)).t)                        # 갱신유형이 같은 후보가 없으면 지금처럼 첫째
    assert C.peers(without, EG, I.base_variants(without)[0]) == [EG, HG, SA]


def test_analyze_pair_is_the_same_as_analyze_for_the_same_peers(data, analysis):
    base = next(b for b in analysis["기준"] if b["종형ID"] == E1)
    pair = I.analyze_pair(data, E1, [H1, S1], REL)
    assert pair["시사점"] == base["시사점"] and pair["뺀시사점"] == base["뺀시사점"]
    one = I.analyze_pair(data, E1, [H1], REL)                 # 상대가 하나면 빈자리 기준(GAP_MIN 2)에 못 미친다
    assert one["유형별"][I.GAP] == 0


# ---------- 가입 관문 ----------
@pytest.mark.parametrize("vid, profile, hit", [
    (E1, P(), S.Q_NONE),
    (E1, P(since=0.25), S.Q_HIT),
    (E1, P(since=0.99), S.Q_HIT),
    (E1, P(since=1), S.Q_NONE),                                # 기간과 같으면 질문 밖
    (E1, P(since=0.25, surgery_only=True), S.Q_NONE),          # 우체국 간편은 기간 질문이 입원만 묻는다
    (H1, P(since=0.25, surgery_only=True), S.Q_HIT),
    (E5, P(since=4), S.Q_HIT),
    (EG, P(since=4), S.Q_REVIEW),
    (EG, P(since=5), S.Q_REVIEW),                              # 일반심사는 이력과 무관하게 심사로 확인(5년 규칙을 버렸다)
    (EG, P(since=10), S.Q_REVIEW),
    (EG, P(), S.Q_REVIEW),
])
def test_question_hit(data, vid, profile, hit):
    assert S.question_hit(data.variants[vid], profile) == hit


def test_question_hit_without_the_columns_is_no_data():
    v = {"심사유형": "간편심사", "고지입원수술년수": None, "고지수술포함여부": None}
    assert S.question_hit(v, P(since=1)) == S.Q_NODATA
    assert S.question_hit(v, P(since=1, surgery_only=True)) == S.Q_NODATA
    assert S.question_hit(v, P()) == S.Q_NONE


@pytest.mark.parametrize("vid, profile, step", [
    (E1, P(), (None, S.Q_NONE)),                                          # 이력이 없으면 기간 질문에 닿지 않는다
    (E1, P(since=0.25), (S.STEP_PERIOD, S.Q_HIT)),                         # 입원 이력은 기간 마디에서 걸린다
    (E1, P(since=1), (S.STEP_PERIOD, S.Q_NONE)),
    (E1, P(since=0.25, surgery_only=True), (S.STEP_SURGERY, S.Q_NONE)),    # 기간 질문이 수술을 묻지 않는다
    (H1, P(since=0.25, surgery_only=True), (S.STEP_SURGERY, S.Q_HIT)),     # 수술만 이력은 수술 포함 여부 마디에서 걸린다
    (H1, P(since=1, surgery_only=True), (S.STEP_PERIOD, S.Q_NONE)),
    (EG, P(since=4), (S.STEP_OPINION, S.Q_REVIEW)),                        # 일반심사는 첫 고지 마디에서 심사로 확인
])
def test_question_step_splits_question_hit_by_gate(data, vid, profile, step):
    assert S.question_step(data.variants[vid], profile) == step
    assert S.question_hit(data.variants[vid], profile) == step[1]


def test_variant_stop_follows_the_variant_state(data):
    """멈춘 마디와 값은 종형 상태(variant_gate)와 하나씩 맞는다: 열림은 멈추지 않고, 걸림은 닫힘, 모름은 나이나 질문 자료 없음,
    심사로 확인은 심사로 확인이다. 모든 이력 조건과 나이에서 본다."""
    want = {S.OPEN: None, S.CLOSED: S.STOP_HIT, S.NO_AGE: S.STOP_UNKNOWN, S.NO_QUESTION: S.STOP_UNKNOWN,
            S.REVIEW: S.STOP_REVIEW}
    seen = set()
    for age in (15, 19, 30, 70):
        for since in (None, 0.25, 1, 2, 5):
            for surg in ((False,) if since is None else (False, True)):
                p = P(age=age, since=since, surgery_only=surg)
                for c in S.gate(data, p)["회사"].values():
                    for x in c["종형"]:
                        k, v = S.variant_stop(data, x, p)
                        assert v == want[x["상태"]] and (k is None) == (x["상태"] == S.OPEN), (p, x)
                        seen.add((None if k is None else S.GATE_STEPS[k], v))
    # 실제로 멈추는 마디: 가입나이(걸림, 나이 자료 없음은 모름), 기간과 수술 포함 여부(걸림), 일반심사는 최근 소견(심사로 확인)
    assert seen == {(None, None), (S.STEP_AGE, S.STOP_HIT), (S.STEP_AGE, S.STOP_UNKNOWN), (S.STEP_PERIOD, S.STOP_HIT),
                    (S.STEP_SURGERY, S.STOP_HIT), (S.STEP_OPINION, S.STOP_REVIEW)}


def test_gate_flow_counts_companies_by_how_far_they_get(data):
    groups = S.flow_groups(data, None)
    assert [g["열쇠"] for g in groups] == ["3·1·5", S.GENERAL] and groups[0]["상대코드"] == ["HANWHALIFE", "SAMSUNGFIRE"]
    # 수술만 3개월 전: 3·1·5의 두 상대는 기간 질문이 수술을 물어 수술 포함 여부 마디에서 걸리고, 일반심사는 첫 고지 마디에서 심사로 확인
    p = P(age=30, since=0.25, surgery_only=True)
    flow = S.gate_flow(data, S.gate(data, p), p)
    assert [g["열쇠"] for g in flow["유형"]] == [g["열쇠"] for g in groups]
    simple, general = flow["유형"]
    assert simple["통과수"] == [2, 2, 2, 0, 0] and simple["멈춤"] == {"3": {S.STOP_HIT: ["HANWHALIFE", "SAMSUNGFIRE"]}}
    assert general["통과수"] == [2, 0, 0, 0, 0] and general["멈춤"] == {"1": {S.STOP_REVIEW: ["HANWHALIFE", "SAMSUNGFIRE"]}}
    # 종형은 멈춘 것만 싣는다(우리 1종과 3종은 기간 질문이 수술을 묻지 않아 끝까지 통과)
    assert flow["종형"] == {EG: [1, S.STOP_REVIEW], H1: [3, S.STOP_HIT], HG: [1, S.STOP_REVIEW], S1: [3, S.STOP_HIT],
                           SA: [1, S.STOP_REVIEW], SB: [1, S.STOP_REVIEW]}
    # 입원 1년 전: 한화생명 1년은 끝까지 통과하고, 삼성화재 315는 질문은 넘지만 가입나이 자료가 없어 가입나이 마디에서 모른다
    p = P(age=30, since=1)
    simple = S.gate_flow(data, S.gate(data, p), p)["유형"][0]
    assert simple["통과수"] == [1, 1, 1, 1, 1] and simple["멈춤"] == {"0": {S.STOP_UNKNOWN: ["SAMSUNGFIRE"]}}
    # 우리 3종(5년)은 기간 마디에서 걸린다
    assert S.gate_flow(data, S.gate(data, p), p)["종형"][E5] == [2, S.STOP_HIT]


def test_gate_states_and_company_order(data):
    g = S.gate(data, P(age=30, since=1))
    by = {x["종형ID"]: x for c in g["회사"].values() for x in c["종형"]}
    assert by[E1]["상태"] == S.OPEN and by[E1]["한도만원"] == 4000
    assert by[E5]["상태"] == S.CLOSED and by[EG]["상태"] == S.REVIEW
    assert by[S1]["상태"] == S.NO_AGE and by[S1]["나이"] == S.AGE_NODATA
    assert {o: c["상태"] for o, c in g["회사"].items()} == {"EPOST": S.OPEN, "HANWHALIFE": S.OPEN, "SAMSUNGFIRE": S.NO_AGE}
    assert S.gate(data, P(age=17, since=1))["회사"]["EPOST"]["상태"] == S.REVIEW     # 간편은 나이로 닫히고 일반은 심사로 확인
    only = S.gate(data, P(age=30, renewal="비갱신"))["회사"]
    assert set(only) == {"HANWHALIFE", "SAMSUNGFIRE"} and [x["종형ID"] for x in only["SAMSUNGFIRE"]["종형"]] == [SA]


@pytest.mark.parametrize("profile, cls, nodata", [
    (P(age=30, since=0.25, surgery_only=True), S.ONLY_OPEN, []),
    (P(age=30, since=0.25), S.ALL_CLOSED, []),
    (P(age=30, since=1), S.BOTH_OPEN, ["SAMSUNGFIRE"]),
    (P(age=17, since=1), S.ONLY_CLOSED, ["SAMSUNGFIRE"]),
    (P(age=19), S.ONLY_CLOSED, ["SAMSUNGFIRE"]),                     # 일반심사 4종은 이력이 없어도 심사로 확인이라 열림이 아니다
    (P(age=30, since=1, renewal="갱신"), S.NO_DATA, ["SAMSUNGFIRE"]),   # 갱신형 상대는 삼성화재뿐이고 나이 자료가 없다
    (P(age=30, since=1, renewal="비갱신"), S.NO_DATA, []),           # 우리 비갱신 종형이 없다(자료가 없는 것과는 다르다)
])
def test_cell_classification_boundaries(data, analysis, profile, cls, nodata):
    out = S.cell(data, profile, analysis, REL)
    assert (out["분류"], out["자료없음"]) == (cls, nodata)
    assert ("안내" in out) == (cls == S.ALL_CLOSED)


def test_cell_representatives_and_counts(data, analysis):
    out = S.cell(data, P(age=30, since=1), analysis, REL)
    assert out["대표"] == E1 and out["상대대표"] == {"HANWHALIFE": H1, "SAMSUNGFIRE": S1}   # 나이 자료 없는 상대도 견준다
    assert out["수"] == {"고유": 2, "빈자리": 3, "못함": 1, "나음": 1, "대기": 1}
    # 간편이 모두 열리면 질문 기간이 가장 긴 종형이 대표다
    assert S.cell(data, P(age=30), analysis, REL)["대표"] == E5
    # 간편이 나이로 닫히면 심사로 확인이고 가입나이가 맞는 일반심사 종형이 대표이고, 상대는 바로잡은 짝(일반심사)이다
    young = S.cell(data, P(age=19), analysis, REL)
    assert young["대표"] == EG and young["상대대표"] == {"HANWHALIFE": HG, "SAMSUNGFIRE": SB}
    # 이력이 있어도 같다(일반심사 종형은 이력과 무관하게 심사로 확인). 칸의 담보 비교 숫자가 남는다
    hist = S.cell(data, P(age=17, since=1), analysis, REL)
    assert (hist["대표"], hist["상대대표"]) == (EG, {"HANWHALIFE": HG, "SAMSUNGFIRE": SB})
    assert hist["수"] == young["수"] and hist["수"] is not None
    # 열린 상대가 없으면 숫자를 비운다(우리 대표가 간편이면 상대의 일반심사 종형은 대표로 고르지 않는다)
    lone = S.cell(data, P(age=30, since=0.25, surgery_only=True), analysis, REL)
    assert lone["대표"] == E5 and lone["상대대표"] == {} and lone["수"] is None
    # 일반심사 종형도 나이로 닫히면 대표가 없다(4종은 15~65세)
    assert S.cell(data, P(age=70, since=0.25), analysis, REL)["대표"] is None


def test_segment_map_rows_columns_and_merging(data, analysis):
    m = S.segment_map(data, "M", None, analysis, REL)
    # 행 이름의 머리말은 종류 값 그대로다(화면 코드가 떼어 쓴다). 기간은 실무 표기다(용어 대조표 58)
    assert [r["이름"] for r in m["행"]] == ["입원 3개월~1년 전", "입원 1~5년 전", "입원 5년 초과 또는 없음",
                                          "수술만 3개월~1년 전", "수술만 1~5년 전", "수술만 5년 초과 또는 없음"]
    assert [S.row_label(r) for r in m["행"]][3:] == ["통원수술 3개월~1년 전", "통원수술 1~5년 전", "통원수술 5년 초과 또는 없음"]
    # 20~60과 61~65는 한도만 달라 합치고, 66~80은 우리 일반심사 종형(15~65세)이 나이로 닫혀 대표와 보조 줄이 달라 따로 둔다
    assert m["열"] == [{"lo": 15, "hi": 19}, {"lo": 20, "hi": 65}, {"lo": 66, "hi": 80}]
    grid = [[x["분류"] for x in line] for line in m["칸"]]
    # 15~19세 5년 넘음이나 없음은 우리 간편이 나이로 닫히고 4종(일반심사)은 심사로 확인이라 우리만 닫힘이다(전에는 4종이 열려 함께 열림)
    assert grid == [
        [S.ALL_CLOSED] * 3,
        [S.ONLY_CLOSED, S.BOTH_OPEN, S.BOTH_OPEN],
        [S.ONLY_CLOSED, S.BOTH_OPEN, S.BOTH_OPEN],
        [S.ALL_CLOSED, S.ONLY_OPEN, S.ONLY_OPEN],
        [S.ONLY_CLOSED, S.BOTH_OPEN, S.BOTH_OPEN],
        [S.ONLY_CLOSED, S.BOTH_OPEN, S.BOTH_OPEN],
    ]
    assert m["집계"] == {S.ONLY_OPEN: 2, S.BOTH_OPEN: 8, S.ONLY_CLOSED: 4, S.ALL_CLOSED: 4, S.NO_DATA: 0}
    assert m["칸"][1][1]["자료없음"] == ["SAMSUNGFIRE"]


# ---------- 문장 틀 ----------
def test_render_fills_values_and_particles():
    assert S.render("Q2", {"우리종형": "1종", "담보": "암 진단비"}) == "우체국 1종에는 암 진단비를 보장하는 별도 담보가 없습니다."
    assert S.render("조건_상대", {"상대": "한화생명 간편가입형(1년)", "상대조건": "감액 없음"}) == "한화생명 간편가입형(1년)은 감액 없음"
    assert S.render("조건_상대", {"상대": "삼성화재 7종 315·5", "상대조건": "감액 없음"}) == "삼성화재 7종 315·5는 감액 없음"
    assert S.render("Q_질문", {"상대회사": S.or_join(["한화생명", "삼성화재"]), "담보": "부정맥 진단비"}) == \
        "한화생명이나 삼성화재에는 부정맥 진단비가 있던데요."
    assert S.and_join(["가", "나", "다"]) == "가, 나와 다"


@pytest.mark.parametrize("word, final", [
    ("간편가입형(1년)", True), ("단일", True), ("삼성화재", False), ("10", True), ("50%", False), ("THE FIT", False),
    # 괄호로 끝나는 말은 괄호 앞 말의 받침을 따른다(괄호 묶음이 이어 붙어도 모두 걷는다)
    ("1종(간편가입315)", True), ("2종(간편가입325)", True), ("유사암 진단비(통합)", False),
    ("8종(해약환급금 미지급형,일반고지)", True), ("새로고침(2607.5)(자동갱신형)", True), ("1일당(4일째부터, 60일 한도)", True),
    # 괄호 뒤에 글자가 더 있으면 지금처럼 마지막 글자를 본다. 괄호 앞에 말이 없으면 괄호 안을 본다
    ("7종(해약환급금 미지급형) 315·5", False), ("통합암(전이 포함) 진단비", False), ("(통합)", True)])
def test_has_final(word, final):
    assert S.has_final(word) == final


def test_particles_after_a_closing_parenthesis():
    assert S.josa("2종(간편가입325)", "가") == "2종(간편가입325)이"
    assert S.josa("1종(간편가입315)", "는") == "1종(간편가입315)은"
    assert S.josa("유사암 진단비(통합)", "이") == "유사암 진단비(통합)가"
    assert S.josa("7종(해약환급금 미지급형) 315·5", "가") == "7종(해약환급금 미지급형) 315·5가"
    assert S.and_join(["2종(간편가입325)", "3종(간편가입355)", "4종(일반가입)"]) == "2종(간편가입325), 3종(간편가입355)과 4종(일반가입)"


def test_render_refuses_missing_values():
    with pytest.raises(S.TemplateValueMissing):
        S.render("Q2", {"우리종형": "1종", "담보": ""})
    with pytest.raises(S.TemplateValueMissing):
        S.render("Q2", {"우리종형": "1종"})
    assert S.render("Q2", {"우리종형": 0, "담보": "암"}).startswith("우체국 0에는")   # 0은 빈 값이 아니다


def test_render_refuses_forbidden_words(monkeypatch):
    for tid, tpl in S.TEMPLATES.items():
        assert S.forbidden_in(S._SLOT.sub(" ", tpl)) == [], tid
    with pytest.raises(S.ForbiddenWordError):
        S.render("G1", {"이력": "업계 최초로 최종 입원 시점이 1~2년 전", "소견개월": 3, "중대년수": 5, "우리종형": "1종",
                        "상대문장": "가."})
    monkeypatch.setitem(S.TEMPLATES, "시험", "{담보:은} 가장 좋은 담보입니다.")
    with pytest.raises(S.ForbiddenWordError):
        S.render("시험", {"담보": "암"})
    # 자료에서 온 이름은 사실을 옮긴 것이라 검사하지 않는다
    assert S.render("Q2", {"우리종형": "1종", "담보": "종별 수술비(최고 종 기준)"}).endswith("보장하는 별도 담보가 없습니다.")
    # 타사 종형 이름도 공시 자료의 값이다. 종형명에 금지어와 같은 글자("실속형")가 들어 있어도 문장을 낸다
    near = S.render("라_가까운유형", {"간편고지약칭": "3.2.5", "관문만종형": "가나손해보험 30종(실속형)",
                                 "가까운종형": "가나손해보험 32종(세만기형,실속형)"})
    assert "가나손해보험 32종(세만기형,실속형)" in near and "가나손해보험 30종(실속형)" in near
    assert {"관문만종형", "가까운종형"} <= S.DATA_KEYS


# ---------- 응대 포인트 ----------
@pytest.fixture()
def pts(data, analysis):
    return S.points(data, E1, P(age=30, since=0.25, surgery_only=True), analysis, REL)


def by_code(result, code):
    return [x for x in result["포인트"] if x["세부"] == code]


def by_sid(result, sid):
    hit = [x for x in result["포인트"] if x["표준담보ID"] == sid]
    assert len(hit) == 1, sid
    return hit[0]


def test_gate_points_only_open(pts):
    g1 = by_code(pts, "G1")
    assert len(g1) == 1 and g1[0]["원문대조"] and g1[0]["근거"][0] == {"종형ID": E1, "문서": "사업방법서", "쪽": None, "급부ID": None}
    assert g1[0]["원문대조글"] == "사업방법서 원문 확인 필요"
    # 본문은 분석 문장, 카드의 답은 고객에게 하는 말이다
    # 우리 종형과 상대 종형의 질문을 햇수로 적는다("같은 기간에"라고 쓰지 않는다)
    assert g1[0]["문장"] == (
        "최종 통원수술 시점이 3개월~1년 전이고 최근 3개월 이내 필요소견과 5년 이내 중대질병에 해당하지 않는 고객은 "
        "우체국 1종(간편가입315)의 고지항목(1년 이내 입원)에 해당하지 않습니다. 한화생명 간편가입형(1년)과 삼성화재 7종(간편315)은 "
        "1년 이내의 입원과 수술을 고지 대상으로 합니다. 가입 여부는 청약 후 인수심사로 결정됩니다.")
    assert g1[0]["카드질문"] is None and g1[0]["카드답"] == (
        "최종 통원수술 시점이 3개월~1년 전이고 최근 3개월 이내 필요소견과 5년 이내 중대질병에 해당하지 않으시면, "
        "우체국 1종(간편가입315)의 고지항목(1년 이내 입원)에는 해당하지 않습니다. 한화생명 간편가입형(1년)과 삼성화재 7종(간편315)은 "
        "1년 이내의 입원과 수술을 고지 대상으로 합니다. 가입 여부는 청약 후 인수심사로 결정됩니다.")
    assert "같은 기간" not in g1[0]["문장"] + g1[0]["카드답"]
    g3 = by_code(pts, "G3")
    assert [x["비교종형ID"] for x in g3] == [[H1], [S1]]
    assert g3[0]["문장"] == ("최근 1년 이내 입원·수술 고지항목에서 우체국 1종(간편가입315)은 입원을, 한화생명 간편가입형(1년)은 "
                            "입원과 수술을 고지 대상으로 합니다. 5년 이내 중대질병 고지항목의 질병 수는 우체국 6개, 한화생명 7개입니다.")
    assert g3[0]["카드답"] == g3[0]["문장"] and g3[0]["원문대조글"] == "사업방법서 원문 확인 필요"


def test_gate_point_only_closed_leaves_out_companies_without_age_data(data, analysis):
    r = S.points(data, E1, P(age=17, since=1), analysis, REL)
    g2 = by_code(r, "G2")
    assert len(g2) == 1 and not by_code(r, "G1")
    # 17세가 우체국 일반심사 종형(4종, 15~65세)의 가입나이 안이라 그 종형으로 심사를 받을 수 있다고 덧붙인다
    assert g2[0]["문장"] == ("17세는 우체국 1종(간편가입315)의 가입나이(20~80세) 범위 밖입니다. 한화생명 간편가입형(1년)의 가입나이는 "
                            "15~80세입니다. 우체국에서는 일반심사 종형(4종(일반가입), 15~65세)으로 인수심사를 받을 수 있습니다.")
    assert {"세부": "G2", "사유": "가입나이 미수집: 삼성화재"}.items() <= next(x for x in r["뺀포인트"] if x["세부"] == "G2").items()
    # 일반심사 기준 종형에는 고지 질문 포인트가 없다
    assert not any(x["종류"] == S.GATE for x in S.points(data, EG, P(age=30, since=0.25, surgery_only=True), analysis, REL)["포인트"])


def test_lead_points(pts):
    a1 = by_sid(pts, "STD_HT_ONLY")
    assert a1["세부"] == "A1" and a1["주의"] == S.TEMPLATES["A1_주의"]
    # 입원 담보의 주의는 "주의"에 싣고 문장(카드 답도 같다) 끝에도 붙인다
    assert a1["문장"] == ("심장 입원은 우체국 1종(간편가입315)에 있는 별도 담보입니다. 비교한 한화생명, 삼성화재 상품에는 이 담보를 "
                         "보장하는 별도 급부가 없습니다. 타사의 일반 입원 담보에서 동일한 입원 사유로 보험금이 지급될 수 있습니다.")
    assert a1["카드답"] == a1["문장"]
    assert a1["목적"] == ["3대 질병", "입원과 수술"] and a1["회사수"] == "비교한 2개사 가운데 2개사"
    top = by_sid(pts, "STD_CM_TOP")                                 # 담보명에 "최고"가 들어도 자료 값이라 낸다
    assert top["세부"] == "A1" and top["주의"] is None and S.TEMPLATES["A1_주의"] not in top["문장"]
    a2 = by_sid(pts, "STD_CA_B")
    assert a2["세부"] == "A2" and a2["비교종형ID"] == [H1] and a2["구조다름"] and a2["브리핑"] is False
    # 동사 문장으로 적고, 양쪽이 같은 면책(0일)은 적지 않는다
    assert a2["문장"] == ("암 나음은 우체국 1종(간편가입315)이 감액기간이 없고, 한화생명 간편가입형(1년)은 가입 후 1년까지 "
                         "보험금의 50%를 지급합니다.")
    assert a2["값"]["우리조건"] == "면책 0일, 감액 없음"                # 명사 꼴 값은 그대로 남긴다


def test_ask_points(pts, book):
    q1 = by_sid(pts, "STD_CA_P1")
    assert q1["세부"] == "Q1" and q1["분류"] == S.RELATED and q1["카드질문"] == "한화생명이나 삼성화재에는 부분1 암이 있던데요."
    assert q1["카드답"] == ("우체국 1종(간편가입315)에는 부분1 암을 보장하는 별도 담보가 없습니다. 통합 암의 지급사유에 해당하면 "
                          "그 담보로 지급됩니다. 금액과 지급 횟수는 다를 수 있어 약관으로 확인해 드리겠습니다.")
    assert q1["문장"] == ("한화생명과 삼성화재에 있는 부분1 암을 보장하는 별도 담보는 우체국 1종(간편가입315)에 없습니다. 통합 암의 "
                         "지급사유에 해당하면 그 담보로 지급됩니다. 금액과 지급 횟수는 다를 수 있어 약관 확인이 필요합니다.")
    wide = by_sid(pts, "STD_CM_WIDE")
    assert wide["세부"] == "Q2" and wide["좁은담보"] == ["좁은 입원"] and wide["꼬리표"] == [S.REVISION_TAG]
    assert wide["문장"] == ("한화생명과 삼성화재에 있는 넓은 입원은 우체국 1종(간편가입315)에 없습니다. "
                           "우체국에는 이보다 좁은 좁은 입원만 있습니다.")
    assert wide["카드답"] == ("우체국 1종(간편가입315)에는 넓은 입원을 보장하는 별도 담보가 없습니다. "
                            "우체국에는 이보다 좁은 좁은 입원만 있습니다.")
    q3 = by_sid(pts, "STD_BR_C")
    assert q3["분류"] == S.DEFEND and q3["카드질문"] == "뇌 조건은 한화생명이나 삼성화재와 지급 조건이 다르다던데요."
    # 동사 문장으로 적고, 절이 같은 상대는 묶는다
    assert q3["카드답"] == ("맞습니다. 뇌 조건은 우체국 1종(간편가입315)이 가입 후 1년까지 보험금의 50%를 지급하고, "
                          "한화생명 간편가입형(1년)과 삼성화재 7종(간편315)은 감액기간이 없습니다. "
                          "1년이 지나면 모두 보험금 전액을 지급합니다.")
    assert q3["문장"] == q3["카드답"].removeprefix("맞습니다. ")
    # 대표가 작업 로그 대기인 근거는 같은 담보의 확정 급부로 바꾼다
    swap = by_sid(pts, "STD_CM_SWAP")
    assert book.ids["swap_ok"] in [e["급부ID"] for e in swap["근거"]]
    assert book.ids["swap_logged"] not in [e["급부ID"] for e in swap["근거"]]
    assert all(e["문서"] == "요약서" and isinstance(e["쪽"], int) for e in swap["근거"])


def test_dropped_points_have_reasons(pts):
    dropped = {(x["세부"], x["표준담보ID"]): x["사유"] for x in pts["뺀포인트"]}
    assert dropped[("A2", "STD_CA_B")].startswith("대표 급부 외에 조건이 다른 급부가 있음(삼성화재")
    assert dropped[("Q3", "STD_CM_D")].startswith("대표 급부 외에 조건이 다른 급부가 있음(삼성화재")
    assert dropped[("Q2", "STD_CM_PEND")].startswith("검수 대기:")
    assert dropped[("A2", "STD_CA_H")].startswith("조건 판정 보류: 감액")
    kept = {x["표준담보ID"] for x in pts["포인트"]}
    assert not kept & {"STD_CM_D", "STD_CM_PEND", "STD_CA_H"}


def test_header_names_every_peer_and_structure(pts):
    q2 = by_sid(pts, "STD_CA_GAP")
    assert q2["머리말"] == ("비교 기준: 한화생명 시험건강보험 간편가입형(1년)(2026-10-01), "
                           "삼성화재 시험건강보험 7종(간편315)(2026-07-01) / 구조 상이: 우체국 갱신, 표준형 대 "
                           f"한화생명 비갱신, {UNPAID}; 삼성화재 갱신, {UNPAID}")
    assert all(x["머리말"].startswith("비교 기준: ") for x in pts["포인트"])
    s = pts["범위"]
    assert [r["구조다름"] for r in s["상대"]] == [True, True] and s["회사수"] == 2
    assert s["문장"].endswith("타사별 공통 담보 7건을 모두 비교했습니다.") and s["뺀비교쌍"] == 0


def test_points_and_scope_take_only_selling_home_variants(data, analysis):
    # 기준 종형은 판매 중인 정밀비교 우체국 종형뿐이다. 경쟁사 종형을 기준으로 받으면 그 앞에 "우체국"을 붙여 틀린 문장을 낸다.
    for vid in (H1, HG, S1, SA):
        with pytest.raises(ValueError, match="기준 종형"):
            S.points(data, vid, P(age=30), analysis, REL)
        with pytest.raises(ValueError, match="기준 종형"):
            S.scope(data, vid, [E1], analysis, REL)
    with pytest.raises(ValueError, match="종형이 없음"):
        S.points(data, "EPOST_NONE_000000", P(age=30), analysis, REL)
    # 판매를 마친 우체국 종형도 받지 않는다
    b = Book()
    fill(b)
    next(v for v in b.t["sys_상품종형"] if v["종형ID"] == E5)["판매종료일"] = "2026-09-30"
    ended = Data(b.t)
    with pytest.raises(ValueError, match="기준 종형"):
        S.points(ended, E5, P(age=30), None, REL)
    assert S.points(ended, E1, P(age=30), None, REL)["기준종형ID"] == E1
    # 지도 칸은 우리 대표를 판매 중인 종형에서만 고르므로 그대로 돈다
    assert S.cell(ended, P(age=30), None, REL)["대표"] == E1


@pytest.mark.parametrize("segs, text", [
    ([], "감액 없음"),
    ([[12, 0.5]], "1년까지 보험금의 50% 지급"),
    ([[12, 0.1]], "1년까지 보험금의 10% 지급"),          # 10%는 받는 비율이다(90% 감액)
    ([[12, 0.5], [6, 0.25]], "6개월까지 보험금의 25%, 1년까지 50% 지급"),
    ([[2, 0.1], [12, 0.5]], "2개월까지 보험금의 10%, 1년까지 50% 지급"),
])
def test_reduction_wording_says_the_paid_rate(segs, text):
    assert S._cond_value({"red": segs}, I.REDUCTION) == text


INJURY = "재해를 직접적인 원인으로 가나보험금의 지급사유가 발생한 경우에는 보험금 감액을 적용하지 않음"          # 지어낸 글


def test_condition_sentence_tells_what_the_reduction_exception_changes(monkeypatch):
    """2026-12-31 보완: 감액 값은 같고 재해의 감액만 다르거나 소액암만 감액하는 급부는 문장에 그 차이를 적는다. 적힌 감액만 적으면 양쪽 문장이 같다."""
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"] += [std("STD_CM_EX", "공통보장", "시험 진단비"), std("STD_CA_DX_GENERAL", "암보장", "시험 암 진단비"),
                            std("STD_CM_EX2", "공통보장", "시험 검사비", "검사")]
    cut = {"red": (12, 0.5)}
    b.ben(E1, "STD_CM_EX", exc=INJURY, **cut)
    listed = b.ben(H1, "STD_CM_EX", **cut)
    b.ben(E1, "STD_CA_DX_GENERAL", **cut)
    b.ben(H1, "STD_CA_DX_GENERAL", exc="소액암은 1년미만 50% 지급", **cut)
    b.ben(E1, "STD_CM_EX2", exc=f"{INJURY} / 갱신계약은 감액하지 않음", **cut)
    b.ben(H1, "STD_CM_EX2")
    monkeypatch.setitem(I.INJURY_CUT, listed, "시험")
    r = S.points(Data(b.t), E1, P(age=30), None, REL)
    a2 = by_sid(r, "STD_CM_EX")
    assert a2["세부"] == "A2" and a2["문장"] == (
        "시험 진단비는 우체국 1종(간편가입315)이 가입 후 1년까지 보험금의 50%를 지급하고 재해는 감액하지 않고, 한화생명 간편가입형(1년)은 "
        "가입 후 1년까지 보험금의 50%를 지급하며 재해도 감액합니다. "
        "한화생명과 비교하면 질병이 원인일 때의 감액은 같고 재해가 원인일 때의 감액만 다릅니다.")
    assert a2["값"]["우리조건"] == "면책 0일, 1년까지 보험금의 50% 지급(재해는 감액 없음)"
    assert a2["값"]["상대문장"].endswith("면책 0일, 1년까지 보험금의 50% 지급(재해도 감액)")
    assert by_sid(r, "STD_CA_DX_GENERAL")["문장"] == (
        "시험 암 진단비는 우체국 1종(간편가입315)이 가입 후 1년까지 보험금의 50%를 지급하고, 한화생명 간편가입형(1년)은 소액암만 가입 후 "
        "1년까지 보험금의 50%를 지급하고 나머지 암은 감액하지 않습니다. 1년이 지나면 둘 다 보험금 전액을 지급합니다.")
    q3 = by_sid(r, "STD_CM_EX2")
    assert q3["세부"] == "Q3" and q3["문장"].endswith("보험금 전액을 지급합니다. 우체국도 재해가 원인이거나 갱신계약이면 감액하지 않습니다.")
    with I.before_revision_1231():
        old = S.points(Data(b.t), E1, P(age=30), None, REL)
    assert not {"STD_CM_EX", "STD_CA_DX_GENERAL", "STD_CM_EX2"} & {x["표준담보ID"] for x in old["포인트"]}


def test_condition_sentence_tells_that_parts_are_counted_apart(monkeypatch):
    """세부보장을 합치면 담보 전체가 되는 타사 특약(rep.WHOLE_PARTS)은 세부보장마다 지급 횟수를 따로 센다고 덧붙인다."""
    b = Book()
    fill(b)
    monkeypatch.setitem(I.REP.WHOLE_PARTS, "STD_BR_C", {f"{H1}_T": "시험"})
    text = by_sid(S.points(Data(b.t), E1, P(age=30), None, REL), "STD_BR_C")["문장"]
    assert text.endswith(" 한화생명은 세부보장마다 지급 횟수를 따로 셉니다.")
    with I.REP.before_revision_1231():
        assert "세부보장" not in by_sid(S.points(Data(b.t), E1, P(age=30), None, REL), "STD_BR_C")["문장"]


def test_reduction_sentence_with_low_paid_rates():
    # 지급률이 50%가 아닌 급부(10%, 25%에서 50%로 오르는 두 단계)가 조건 못함 문장에 들어가도 받는 비율로 읽힌다
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CM_LOW", "공통보장", "낮은 지급률"))
    b.ben(E1, "STD_CM_LOW", red=(12, 0.1))
    b.ben(H1, "STD_CM_LOW", red=(6, 0.25), red2=(12, 0.5))
    b.ben(S1, "STD_CM_LOW")
    d = Data(b.t)
    r = S.points(d, E1, P(age=30, since=1), None, REL)
    q3 = by_sid(r, "STD_CM_LOW")
    assert q3["세부"] == "Q3"
    assert q3["카드답"] == ("맞습니다. 낮은 지급률은 우체국 1종(간편가입315)이 가입 후 1년까지 보험금의 10%를 지급하고, "
                          "한화생명 간편가입형(1년)은 가입 후 6개월까지 보험금의 25%, 1년까지 50%를 지급하고, "
                          "삼성화재 7종(간편315)은 감액기간이 없습니다. 1년이 지나면 모두 보험금 전액을 지급합니다.")
    assert q3["문장"] == q3["카드답"].removeprefix("맞습니다. ")
    assert "감액 1년 10%" not in q3["문장"] and "감액 6개월 25%" not in q3["문장"]


def test_order_ids_and_brief(pts, data):
    codes = [x["세부"] for x in pts["포인트"]]
    assert codes[:3] == ["G1", "G3", "G3"]
    lead = [x["표준담보ID"] for x in pts["포인트"] if x["종류"] == S.LEAD]
    assert lead == ["STD_CA_B", "STD_HT_ONLY", "STD_CM_TOP"]       # 점수 27, 27(담보 순서), 22
    ask = [x["표준담보ID"] for x in pts["포인트"] if x["종류"] == S.ASK]
    assert ask == ["STD_CA_GAP", "STD_BR_C", "STD_CA_P1", "STD_CM_SWAP", "STD_CM_WIDE"]   # 29, 28, 25, 24, 24
    ids = [x["포인트ID"] for x in pts["포인트"]]
    assert len(set(ids)) == len(ids) and all(i.startswith("PT_") and len(i) == 15 for i in ids)
    assert pts["집계"] == {"G1": 1, "G2": 0, "G3": 2, "A1": 2, "A2": 1, "Q1": 1, "Q2": 3, "Q3": 1}
    # 브리핑: 세부마다 1건(G1, G3, A1, Q1, Q3, Q2) 뒤 남는 두 자리를 점수순(Q2 24, 24)으로. 구조 다름 A2(STD_CA_B)는 뺀다
    brief = S.brief(pts)
    assert [x["표준담보ID"] or x["세부"] for x in brief] == ["G1", "G3", "STD_HT_ONLY", "STD_CA_P1", "STD_BR_C",
                                                          "STD_CA_GAP", "STD_CM_SWAP", "STD_CM_WIDE"]
    # 카드: 남는 자리를 개정 검토 후보가 아닌 포인트(A1 22, 두 번째 G3)로 먼저 채우고, 조건 열위를 관련 담보 안내 앞에 둔다
    card = S.brief(pts, for_card=True)
    assert [x["표준담보ID"] or x["세부"] for x in card] == ["G1", "G3", "G3", "STD_HT_ONLY", "STD_CM_TOP", "STD_BR_C",
                                                         "STD_CA_P1", "STD_CA_GAP"]
    assert [x["표준담보ID"] for x in S.brief(pts, purpose="암") if x["분류"] != S.GATE_DIFF] == ["STD_CA_P1", "STD_CA_GAP"]
    # 같은 조건이면 포인트ID가 같다(analyze 결과 없이 다시 돌려도)
    assert ids == [x["포인트ID"] for x in S.points(data, E1, pts["조건"], None, REL)["포인트"]]


# ---------- 다섯 분류와 문장 둘 ----------
def test_categories_do_not_overlap(pts, data, analysis):
    assert set(S.CATEGORY) == set(S.CODES) and set(S.CATEGORY.values()) == set(S.CATEGORIES)
    assert set(S.CARD_ORDER) == set(S.CATEGORIES)
    for r in (pts, S.points(data, E1, P(age=17, since=1), analysis, REL), S.points(data, EG, P(age=30), analysis, REL)):
        assert all(x["분류"] == S.CATEGORY[x["세부"]] for x in r["포인트"])
        assert sum(r["분류집계"].values()) == len(r["포인트"])
        # 한 담보는 한 분류에만 든다(관문 포인트는 담보가 없다)
        sids = [x["표준담보ID"] for x in r["포인트"] if x["표준담보ID"]]
        assert len(sids) == len(set(sids))
    assert pts["분류집계"] == {S.GATE_DIFF: 3, S.STRENGTH: 3, S.RELATED: 1, S.DEFEND: 1, S.REVISE: 3}
    # 뺀 포인트에도 분류가 붙는다
    assert all(x["분류"] == S.CATEGORY[x["세부"]] for x in pts["뺀포인트"])


def test_analysis_sentence_and_card_are_separate(pts):
    talk = ("있던데요", "맞습니다", "드리겠습니다", "않으시면")
    for x in pts["포인트"]:
        assert x["문장"] and x["카드답"]
        assert not any(w in x["문장"] for w in talk), x["문장"]          # 본문은 창구 말투를 쓰지 않는다
        if x["세부"] in ("Q1", "Q2", "Q3"):
            assert x["카드질문"] and x["카드답"] != x["문장"]
        elif x["세부"] == "G1":
            assert x["카드질문"] is None and "않으시면" in x["카드답"]
        else:                                                              # G2, G3, A1, A2는 분석 문장을 카드에도 쓴다
            assert x["카드질문"] is None and x["카드답"] == x["문장"]
        assert (x["원문대조글"] == S.SOURCE_CHECK_TEXT) == x["원문대조"] == (x["분류"] == S.GATE_DIFF)


# ---------- 단정 주의 목록 ----------
def design_book():
    """한화생명과 지급 형태만 다른 담보(1일당, 일수 한도가 다름)를 더한 자료."""
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CM_DAY", "공통보장", "시험 입원일당", "입원"))
    b.ben(E1, "STD_CM_DAY", limit="1일당 120일 한도")
    b.ben(H1, "STD_CM_DAY", limit="1일당 180일 한도")
    return b


def test_caution_lists_two_kinds():
    data = Data(design_book().t)
    analysis = I.analyze(data, REL)
    r = S.points(data, E1, P(age=30), analysis, REL)
    items = S.caution(data, E1, analysis, REL, pts=r)
    other = [x for x in items if x["종류"] == S.CAUTION_OTHER]
    pay = [x for x in items if x["종류"] == S.CAUTION_PAY]
    # (가) 상대가 대표 급부 밖에 조건이 다른 줄을 가져 A2, Q3에서 뺀 담보. 상대 하나마다 한 건
    assert [(x["표준담보ID"], x["상대종형ID"]) for x in other] == [("STD_CA_B", [S1]), ("STD_CM_D", [S1])]
    ca_b = other[0]
    assert ca_b["문장"] == ("암 나음은 삼성화재 7종(간편315)이 조건이 다른 특약을 함께 판매해 우열을 판단하지 않았습니다"
                           "(비교한 급부 외에 조건이 다른 급부가 1개 더 있음).")
    assert "대표 급부 밖" not in " ".join(x["문장"] for x in items)
    assert [e["구분"] for e in ca_b["근거"]] == ["대표", "대표", "대표 밖"]
    assert [e["종형ID"] for e in ca_b["근거"]] == [E1, S1, S1] and all(isinstance(e["쪽"], int) for e in ca_b["근거"])
    assert ca_b["대표밖줄"] == {S1: {"기준": 0, "상대": 1}}
    # 같은 담보를 한화생명과 견준 조건 나음은 본문에 남고, 패널이 함께 보일 수 있게 포인트ID를 단다
    assert ca_b["같은담보포인트"] == [by_sid(r, "STD_CA_B")["포인트ID"]]
    assert "판정" not in ca_b and "세부" not in ca_b                       # 대표끼리의 판정은 싣지 않는다
    # (나) 지급 형태가 달라 우열을 매기지 않은 담보. 무엇이 다른지(여기서는 한도 일수만)와 양쪽 지급 형태를 그대로 적는다
    assert [x["표준담보ID"] for x in pay] == ["STD_CM_DAY"]
    assert pay[0]["문장"] == ("시험 입원일당은 지급 한도 일수가 달라 우열을 판단하지 않았습니다. 우체국 1종(간편가입315)은 "
                             "1일당(120일 한도), 한화생명 간편가입형(1년)은 1일당(180일 한도)입니다.")
    assert pay[0]["우리지급형태"] == "1일당(120일 한도)" and pay[0]["상대지급형태"] == {H1: "1일당(180일 한도)"}
    assert [e["종형ID"] for e in pay[0]["근거"]] == [E1, H1]
    # 지급 형태 다름은 조건 열위로 세지 않는다
    assert "STD_CM_DAY" not in {x["표준담보ID"] for x in r["포인트"]}
    # 검토 대기로 뺀 것(모름)은 단정 주의가 아니다
    assert not {"STD_CM_PEND", "STD_CA_H"} & {x["표준담보ID"] for x in items}
    assert pay[0]["같은상대조건포인트"] == []


def test_condition_gap_and_pay_form_on_the_same_pair_do_not_contradict():
    """같은 담보, 같은 상대에서 감액은 못하고 지급 형태는 다른 경우(점검 결함 5).

    조건 열위 문장에는 우열을 매기지 않은 지급 형태를 적지 않고, 단정 주의 문장은 지급 형태로만 범위를 좁혀 조건 열위 항목을 가리킨다.
    """
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CM_DAY", "공통보장", "시험 입원일당", "입원"))
    b.ben(E1, "STD_CM_DAY", red=(12, 0.5), limit="1일당 120일 한도")
    b.ben(H1, "STD_CM_DAY", limit="1일당 180일 한도")
    data = Data(b.t)
    r = S.points(data, E1, P(age=30), None, REL)
    q3 = by_sid(r, "STD_CM_DAY")
    assert (q3["세부"], q3["분류"], q3["비교종형ID"]) == ("Q3", S.DEFEND, [H1])
    assert q3["문장"] == ("시험 입원일당은 우체국 1종(간편가입315)이 가입 후 1년까지 보험금의 50%를 지급하고, "
                         "한화생명 간편가입형(1년)은 감액기간이 없습니다. 1년이 지나면 둘 다 보험금 전액을 지급합니다.")
    assert "지급 형태" not in q3["카드답"] and q3["견준항목"] == ["감액"]
    pay = [x for x in S.caution(data, E1, None, REL, pts=r) if x["종류"] == S.CAUTION_PAY]
    assert [x["표준담보ID"] for x in pay] == ["STD_CM_DAY"]
    # 가리키는 분류는 화면 이름(조건 열위 방어의 표시 이름)으로 적는다
    assert pay[0]["문장"] == ("시험 입원일당의 지급 한도 일수는 서로 달라 우열을 판단하지 않았습니다. 우체국 1종(간편가입315)은 "
                             "1일당(120일 한도), 한화생명 간편가입형(1년)은 1일당(180일 한도)입니다. "
                             "한화생명 간편가입형(1년)과 비교한 감액 조건은 열위 담보에 따로 적었습니다.")
    assert pay[0]["같은상대조건포인트"] == [q3["포인트ID"]]


@pytest.mark.parametrize("direction", ["A2", "Q3"])
def test_pay_form_ranked_for_one_peer_only_is_not_written_for_the_other(direction):
    """같은 담보에서 지급 형태로 우열이 난 상대(삼성화재: 최초 1회)와 지급 형태의 우열을 매기지 않은 상대(한화생명: 연간 1회)가 한 포인트에 함께
    있으면 지급 형태는 앞의 상대에만 적는다. 단정 주의 문장은 한화생명의 지급 형태를 우열로 적었다고 하지 않는다(2026-12-29)."""
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_HT_OP", "심장보장", "시험 수술비", "수술"))
    cut = {"red": (12, 0.5)}
    if direction == "A2":
        b.ben(E1, "STD_HT_OP", limit="수술 1회당")
        b.ben(H1, "STD_HT_OP", limit="연간 1회한", **cut)
        b.ben(S1, "STD_HT_OP", limit="최초 1회한", **cut)
    else:
        b.ben(E1, "STD_HT_OP", limit="최초 1회한", **cut)
        b.ben(H1, "STD_HT_OP", limit="1일당 120일 한도")
        b.ben(S1, "STD_HT_OP", limit="수술 1회당")
    data = Data(b.t)
    r = S.points(data, E1, P(age=30), None, REL)
    x = by_sid(r, "STD_HT_OP")
    assert x["세부"] == direction and x["비교종형ID"] == [H1, S1]
    assert S.PAY_ITEM not in x["견준항목"] and x["일부상대항목"] == {S.PAY_ITEM: [S1]}
    for text in (x["문장"], x["카드답"]):
        assert text.count("지급 형태가") == 2                     # 우체국과 삼성화재
        hanwha = text[text.index("한화생명"):text.index("삼성화재")]
        assert "지급 형태" not in hanwha and ("보험금의 50%" in hanwha) == (direction == "A2")
    pay = [c for c in S.caution(data, E1, None, REL, pts=r) if c["종류"] == S.CAUTION_PAY and c["표준담보ID"] == "STD_HT_OP"]
    assert len(pay) == 1 and pay[0]["상대종형ID"] == [H1] and pay[0]["같은상대조건포인트"] == [x["포인트ID"]]
    tail = pay[0]["문장"].split("한화생명 간편가입형(1년)과 비교한 ")[1]
    assert tail == f"{S.and_join(x['견준항목'])} 조건은 {S.terms.name(x['분류'])}에 따로 적었습니다." and "지급 형태" not in tail


def test_benefit_without_amount_gets_a_caution_sentence_and_no_condition_point():
    """상대가 금액 하나로 담기지 않는 급부(차등지급)로만 가진 담보. 우리 쪽은 감액이 있고 면책이 짧다.

    감액 칸이 빈 상대를 "감액 없음"으로 견주면 조건 열위(Q3)가 나온다. 감액은 판정 보류라 조건 우열 포인트가 없고,
    지급 형태가 다름이라 단정 주의 목록에 "정액 지급"과 값 이름으로 적힌다.
    """
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CM_FORM", "공통보장", "시험 수술비", "수술"))
    b.ben(E1, "STD_CM_FORM", red=(12, 0.5), limit="수술 1회당")
    bid = b.ben(H1, "STD_CM_FORM", wait=90, limit="연간 3회한")
    for r in b.t["sys_급부"]:
        if r["급부ID"] == bid:
            r.update({"지급기준구분": "차등지급", "기준가입금액만원": None, "기준지급금액만원": None})
    data = Data(b.t)
    r = S.points(data, E1, P(age=30), None, REL)
    assert "STD_CM_FORM" not in {x["표준담보ID"] for x in r["포인트"]}
    dropped = [x for x in r["뺀포인트"] if x["표준담보ID"] == "STD_CM_FORM"]
    assert dropped and all(x["사유"].startswith("조건 판정 보류: ") for x in dropped)
    pay = [x for x in S.caution(data, E1, None, REL, pts=r) if x["종류"] == S.CAUTION_PAY and x["표준담보ID"] == "STD_CM_FORM"]
    assert len(pay) == 1
    assert pay[0]["문장"] == ("시험 수술비는 지급 형태가 달라 우열을 판단하지 않았습니다. 우체국 1종(간편가입315)은 "
                             "정액 지급(수술 1회당), 한화생명 간편가입형(1년)은 차등지급입니다.")
    assert pay[0]["우리지급형태"] == "정액 지급(수술 1회당)" and pay[0]["상대지급형태"] == {H1: "차등지급"}


def test_different_coverage_limits_are_listed_as_not_comparable():
    """2026-12-31 보완 S2: 두 대표 급부의 보장 범위 한정이 달라 조건을 비교하지 않은 건은 단정 주의(보장 범위 상이)로 분류한다. 한정의 글이 같은 상대는
    한 건으로 묶고, 검수 대기로 뺀 건은 넣지 않는다. 끄면 목록에 없다."""
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"] += [std(f"STD_CM_T{i}", "공통보장", f"시험 치료비{i}", "치료") for i in range(1, 4)]
    for i, (h, s) in enumerate((("비급여 시험치료비", "비급여 시험치료비"), ("비급여 시험치료비", "상급종합병원 시험치료비"), ("비급여 시험치료비", "시험치료비")), 1):
        b.ben(E1, f"STD_CM_T{i}", name="시험치료비", red=(12, 0.5))
        b.ben(H1, f"STD_CM_T{i}", name=h, logged=i == 3)
        b.ben(S1, f"STD_CM_T{i}", name=s)
    data = Data(b.t)

    def listed():
        r = S.points(data, E1, P(age=30), None, REL)
        return r, [x for x in S.caution(data, E1, None, REL, pts=r) if x["종류"] == S.CAUTION_SCOPE]
    r, items = listed()
    assert [(x["표준담보ID"], x["상대종형ID"], x["한정"]) for x in items] == [
        ("STD_CM_T1", [H1, S1], "타사: 비급여 치료 한정"), ("STD_CM_T2", [H1], "타사: 비급여 치료 한정"), ("STD_CM_T2", [S1], "타사: 상급종합병원 한정")]
    assert items[0]["문장"] == ("시험 치료비1은 한화생명 간편가입형(1년), 삼성화재 7종(간편315)과 비교한 급부의 보장 범위가 서로 달라"
                              "(타사: 비급여 치료 한정) 우열을 판단하지 않았습니다.")
    assert [(e["종형ID"], e["구분"]) for e in items[0]["근거"]] == [(E1, "대표"), (H1, "대표"), (S1, "대표")]
    assert not {"STD_CM_T1", "STD_CM_T2"} & {x["표준담보ID"] for x in r["포인트"]} and by_sid(r, "STD_CM_T3")["비교종형ID"] == [S1]
    out = S.export(data, None, REL)
    # 브리핑 (라)의 문장은 목록과 같은 수를 적는다. 규칙을 끄면(보장 범위 상이가 없으면) 문장과 값이 전과 같다
    def said():
        line = next(x for x in S.export(data, None, REL)["기준별"][E1]["브리핑"] if x["줄"] == "라")
        return line["문장"].split("우열을 판단하지 않은 비교는 ")[1].split(". ")[0], line["값"].get("보장범위상이수"), line["틀"]
    with I.before_revision_1231():
        before = said()
    assert before[1] is None and "보장 범위가" not in before[0] and "라_보류_범위" not in before[2]
    now = said()
    assert now[0] == before[0].removesuffix("입니다") + ", 보장 범위가 상이한 것 3건입니다" and now[1] == 3 and "라_보류_범위" in now[2]
    CV = C4.build_cover(data, json.loads(C4.dumps(out)), REL)
    row = CV["b"][E1]["쌍판정"]["STD_CM_T1"]
    assert row == [["단정 주의", [S.CAUTION_SCOPE]]] * 2
    pair = next(x for x in CV["b"][E1]["rows"] if x[0] == "STD_CM_T1")[2][H1]
    assert (pair["v"], pair["f"], pair["h"]) == (I.HOLD, I.HOLD, None) and {i[3] for i in pair["it"]} == {I.HOLD}      # 비교 항목의 값은 그대로
    assert CV["b"][E1]["쌍판정"]["STD_CM_T3"][0][0] == "검토 대기"
    with I.before_revision_1231():
        assert listed()[1] == []


def test_top_hospital_benefits_are_compared_with_each_other(monkeypatch):
    """2026-12-31 보완 S3(스위치 config.SCREEN_TOP_HOSPITAL_PAIRS 를 켠 상태): 정해 둔 담보에서 두 대표 급부의 한정이 다르고 양쪽에 상급종합병원 한정만 있는 급부가 있으면 그 급부끼리 비교한다. 지급 형태가
    다르면 감액이 달라도 조건 우열을 내지 않는다. 셀의 대표와 다른 상대의 비교는 그대로이고, 비교한 두 급부의 번호를 rp 에 둔다.
    기본인 끈 상태에서는 그 비교 건이 판정 보류로 남고 rp 도 포인트도 없다."""
    assert config.SCREEN_TOP_HOSPITAL_PAIRS is False                                          # 화면 코드가 rp 를 읽게 된 뒤에 켠다
    monkeypatch.setattr(config, "SCREEN_TOP_HOSPITAL_PAIRS", True)
    tail = " 상급종합병원 이용이 지급 조건인 급부끼리 비교했습니다."

    def run(limit="통원 1회당", sid="STD_CA_OUT", ours=True):
        b = Book()
        fill(b)
        b.t["hum_표준담보사전"].append(std(sid, "암보장", "시험 통원일당", "통원"))
        b.ben(E1, sid, name="시험통원보험금", limit="통원 1회당")
        if ours:
            b.ben(E1, sid, name="상급종합병원 시험통원보험금", limit=limit)
        b.ben(H1, sid, name="상급종합병원 시험통원일당", limit="통원 1회당", red=(12, 0.5))
        b.ben(S1, sid, name="시험통원일당", limit="통원 1회당", wait=90)
        data = Data(b.t)
        r = S.points(data, E1, P(age=30), None, REL)
        CV = C4.build_cover(data, json.loads(C4.dumps(S.export(data, None, REL))), REL)
        ben = {x[0]: k for k, x in enumerate(CV["ben"])}
        row = next(x for x in CV["b"][E1]["rows"] if x[0] == sid)
        return (CV["b"][E1]["쌍판정"][sid], row, ben, {tuple(x["비교종형ID"]): x for x in r["포인트"] if x["표준담보ID"] == sid},
                [x for x in S.caution(data, E1, None, REL, pts=r) if x["표준담보ID"] == sid])
    # 한도가 같으면 상급종합병원 급부끼리 감액을 비교한다. 삼성화재와는 대표 급부끼리 비교하고 포인트도 따로다
    pairs, row, ben, points, cautions = run()
    assert pairs == [["나음", []], ["나음", []]] and cautions == []
    assert row[1][0]["r"] == ben["시험통원보험금"] and "rp" not in row[2][S1]
    assert row[2][H1]["rp"] == [ben["상급종합병원 시험통원보험금"], ben["상급종합병원 시험통원일당"]]
    assert set(points) == {(H1,), (S1,)} and len({x["포인트ID"] for x in points.values()}) == 2
    assert points[(H1,)]["세부"] == "A2" and points[(H1,)]["문장"].endswith(tail) and tail not in points[(S1,)]["문장"]
    # 연간 한도가 있어 지급 형태가 다르면 감액이 우위여도 단순 비교 불가이고 조건 우위 포인트를 내지 않는다
    pairs, row, _, points, cautions = run(limit="연간 10회한")
    assert pairs[0] == ["단정 주의", [S.CAUTION_PAY]] and not any(H1 in x for x in points)
    assert [i[3] for i in row[2][H1]["it"]] == ["같음", "나음", "다름"]
    text = next(x["문장"] for x in cautions if x["상대종형ID"] == [H1])
    assert "우체국 1종(간편가입315)은 연간 10회, 한화생명 간편가입형(1년)은 통원 1회당입니다." in text and text.endswith(tail)
    # 우체국에 상급종합병원 급부가 없거나 정해 두지 않은 담보이거나 규칙을 끄면 보장 범위 상이다
    I.OFF.add("S3")
    try:
        off = run()
    finally:
        I.OFF.discard("S3")
    for pairs, row, *_ in (run(ours=False), run(sid="STD_CM_OUT"), off):
        assert pairs[0] == ["단정 주의", [S.CAUTION_SCOPE]] and not any("rp" in q for q in row[2].values())
    # 스위치를 끄면 짝지을 급부가 있는 건은 판정 보류로 남는다. 다른 상대의 비교와, 짝지을 급부가 없거나 정해 두지 않은 담보의 건은 켰을 때와 같다
    others = {limit: run(limit=limit)[0][1] for limit in ("통원 1회당", "연간 10회한")}
    monkeypatch.setattr(config, "SCREEN_TOP_HOSPITAL_PAIRS", False)
    for limit, other in others.items():
        pairs, row, ben, points, cautions = run(limit=limit)
        assert pairs == [["판정 보류", ["대표 급부: 보장 범위가 한정된 급부라 조건을 비교하지 않음(타사: 상급종합병원 한정)"]], other]
        assert not any(H1 in x for x in points) and not any(H1 in x["상대종형ID"] for x in cautions)
        assert not any("rp" in q for q in row[2].values()) and row[1][0]["r"] == ben["시험통원보험금"]
        assert [i[3] for i in row[2][H1]["it"]] == ["판정 보류"] * 3
    for pairs, *_ in (run(ours=False), run(sid="STD_CM_OUT")):
        assert pairs[0] == ["단정 주의", [S.CAUTION_SCOPE]]


def test_tuberculosis_registration_is_compared_only_when_nothing_favors_the_other_side():
    """2026-12-31 보완 S4: 결핵 진단비에서 타사의 산정특례 등록 조건은 나머지 조건이 같거나 우체국이 우위일 때만 비교하고 문장에 등록 조건을 적는다.
    우체국이 불리하거나 지급 형태가 다르면 보장 범위 상이다."""
    def run(ours, theirs, name="결핵산정특례대상 진단비", sid="STD_SD_DX_TB"):
        b = Book()
        fill(b)
        b.t["hum_표준담보사전"].append(std(sid, "특정질병보장", "시험 결핵 진단비"))
        b.ben(E1, sid, name="결핵진단보험금", **ours)
        b.ben(H1, sid, name=name, **theirs)
        data = Data(b.t)
        r = S.points(data, E1, P(age=30), None, REL)
        cautions = [x["종류"] for x in S.caution(data, E1, None, REL, pts=r) if x["표준담보ID"] == sid]
        return [x for x in r["포인트"] if x["표준담보ID"] == sid], cautions
    cut = {"red": (12, 0.5)}
    points, cautions = run({}, cut)
    assert [x["세부"] for x in points] == ["A2"] and cautions == []
    assert points[0]["문장"].endswith(" 한화생명은 산정특례 대상으로 등록해야 지급합니다.")
    assert run({}, {}) == ([], [])                                                              # 조건이 같으면 같음
    for ours, theirs in ((cut, {}), ({}, {**cut, "limit": "연간 1회한 / 2년주기"}), ({}, {"wait": 90, "exc": "태아는 감액하지 않음", **cut})):
        assert run(ours, theirs) == ([], [S.CAUTION_SCOPE])
    assert run({}, cut, name="중증질환자 산정특례대상 진단비", sid="STD_SD_DX_OTHER") == ([], [S.CAUTION_SCOPE])      # 다른 담보에는 쓰지 않는다
    I.OFF.add("S4")
    try:
        assert run({}, cut) == ([], [S.CAUTION_SCOPE])
    finally:
        I.OFF.discard("S4")


# ---------- 개정 검토 목록 ----------
def test_revision_candidates_fold_by_middle_class(pts, data):
    groups = S.revision_candidates(data, pts)
    assert [(g["대분류"], g["중분류"], g["담보수"], g["좁은담보만수"]) for g in groups] == [
        ("암보장", "암시험", 1, 0), ("공통보장", "공통시험", 2, 1)]
    swap, wide = groups[1]["담보"]
    assert (swap["표준담보ID"], wide["표준담보ID"]) == ("STD_CM_SWAP", "STD_CM_WIDE")
    assert wide["우리상태"] == "좁은 담보만: 좁은 입원" and swap["우리상태"] == "미보유"
    assert wide["가진상대수"] == 2 and wide["가진상대"] == ["한화생명", "삼성화재"] and wide["가진종형ID"] == [H1, S1]
    # 근거는 우리 좁은 담보와 상대가 가진 담보의 쪽이다
    assert [e["종형ID"] for e in wide["근거"]] == [E1, H1, S1] and all(e["쪽"] for e in wide["근거"])
    assert sum(g["담보수"] for g in groups) == pts["분류집계"][S.REVISE]


# ---------- 치료 여정 격자 ----------
def test_journey_counts_confirmed_holdings(data, analysis):
    grid = S.journey(data, E1, None, analysis, REL)
    assert grid["행"] == ["암보장", "뇌혈관보장", "심장보장", "공통보장"] and grid["열"] == list(S.JOURNEY_TYPES)
    ours, hanwha, samsung = grid["종형"]
    assert (ours["종형ID"], hanwha["종형ID"], samsung["종형ID"]) == (E1, H1, S1)
    assert ours["칸"]["암보장"] == {"진단": 2, "수술": 0, "치료": 1, "입원": 0, "통원": 0}
    assert ours["칸"]["공통보장"] == {"진단": 1, "수술": 1, "치료": 0, "입원": 1, "통원": 0}
    assert ours["합계"] == {"진단": 4, "수술": 1, "치료": 1, "입원": 2, "통원": 0} and ours["전체"] == 8
    # 매핑 대기 급부만 있는 담보(STD_CM_PEND)는 세지 않는다
    assert "STD_CM_PEND" not in ours["담보"]["공통보장"]["진단"]
    assert hanwha["합계"] == {"진단": 6, "수술": 0, "치료": 1, "입원": 1, "통원": 0}
    assert sum(hanwha["합계"].values()) == hanwha["전체"]


# ---------- 한도 표 ----------
def test_limit_steps_for_selling_home_variants():
    b = Book()
    fill(b)
    # 우체국 1종의 가입조건을 두 구간(한도 다름)으로 나눈다
    b.t["sys_가입조건"] = [r for r in b.t["sys_가입조건"] if r["종형ID"] != E1] + [
        row("sys_가입조건", 조건행ID=f"{E1}_D0", 종형ID=E1, 보험기간구분="20년", 납입기간구분="20년", 최저가입나이=20,
            최고가입나이=65, 구간최대가입금액만원=4000),
        row("sys_가입조건", 조건행ID=f"{E1}_D1", 종형ID=E1, 보험기간구분="20년", 납입기간구분="20년", 최저가입나이=66,
            최고가입나이=80, 구간최대가입금액만원=2000)]
    rows = S.limit_steps(Data(b.t))
    assert [r["종형ID"] for r in rows] == [E1, E5, EG]
    one = rows[0]
    assert one["이름"] == "1종(간편가입315)" and one["심사"] == "간편심사" and one["성별같음"]
    assert one["구간"]["M"] == [{"lo": 20, "hi": 65, "max": 4000, "pend": False}, {"lo": 66, "hi": 80, "max": 2000, "pend": False}]
    assert rows[2]["구간"]["M"] == [{"lo": 15, "hi": 65, "max": 4000, "pend": False}]


# ---------- 보류 요약 ----------
def test_pending_summary_by_major_class():
    b = Book()
    fill(b)
    b.ben(E1, "STD_BR_C", state="대기")          # 우리 쪽 매핑 대기: 뇌 조건의 두 쌍을 뺀다
    b.ben(H1, "STD_CA_B", logged=True)            # 한화생명 쪽 작업 로그 대기: 암 나음의 한 쌍을 뺀다
    data = Data(b.t)
    s = S.pending_summary(data, E1, None, REL)
    assert (s["공통담보쌍"], s["뺀쌍"], s["견준쌍"]) == (7, 3, 4)
    assert [{k: v for k, v in r.items() if k != "기관별"} for r in s["대분류"]] == [
        {"대분류": "암보장", "공통담보쌍": 4, "뺀쌍": 1, "견준쌍": 3, "상대별": {H1: 1, S1: 0}},
        {"대분류": "뇌혈관보장", "공통담보쌍": 2, "뺀쌍": 2, "견준쌍": 0, "상대별": {H1: 1, S1: 1}},
        {"대분류": "공통보장", "공통담보쌍": 1, "뺀쌍": 0, "견준쌍": 1, "상대별": {H1: 0, S1: 0}},
    ]
    assert s["사유별"] == {"매핑 검수 대기": 2, "추출 검수 대기": 1}
    assert sum(r["공통담보쌍"] for r in s["대분류"]) == s["공통담보쌍"]
    # 기관별(2026-11-23): 같은 수를 상대 회사마다 나눈 것. 회사 값을 모두 더하면 전체 값이다(화면은 고른 범위의 회사 값만 더한다)
    h, sf = data.variants[H1]["기관코드"], data.variants[S1]["기관코드"]
    # 한화생명과 견준 쌍: 암 둘(그 가운데 작업 로그 대기 하나), 뇌 하나(매핑 대기). 삼성화재: 암 둘, 뇌 하나(매핑 대기), 공통 하나
    assert s["기관별"] == {
        h: {"공통담보쌍": 3, "뺀쌍": 2, "견준쌍": 1, "사유별": {"매핑 검수 대기": 1, "추출 검수 대기": 1}},
        sf: {"공통담보쌍": 4, "뺀쌍": 1, "견준쌍": 3, "사유별": {"매핑 검수 대기": 1, "추출 검수 대기": 0}},
    }
    assert [r["기관별"] for r in s["대분류"]] == [
        {h: {"공통담보쌍": 2, "뺀쌍": 1, "견준쌍": 1}, sf: {"공통담보쌍": 2, "뺀쌍": 0, "견준쌍": 2}},
        {h: {"공통담보쌍": 1, "뺀쌍": 1, "견준쌍": 0}, sf: {"공통담보쌍": 1, "뺀쌍": 1, "견준쌍": 0}},
        {h: {"공통담보쌍": 0, "뺀쌍": 0, "견준쌍": 0}, sf: {"공통담보쌍": 1, "뺀쌍": 0, "견준쌍": 1}},
    ]
    for key in ("공통담보쌍", "뺀쌍", "견준쌍"):
        assert sum(x[key] for x in s["기관별"].values()) == s[key]
    # 브리핑 (라)는 견준 쌍(공통 담보에서 검토 대기를 뺀 것)과 기준 종형 전체의 보유 수를 두 문장으로 가른다(점검 결함 2)
    line = S.briefing(data, E1, P(age=30), None, REL)[3]
    assert line["문장"].startswith("타사별 공통 담보 비교 7건 가운데 검수 대기 3건을 제외한 4건을 비교했고, ")
    assert ". 확정 급부 기준 보유 담보는 우체국 1종(간편가입315) 8개(진단 4, 수술 1, 치료 1, 입원 2, 통원 0), " \
        in line["문장"]
    assert (line["값"]["공통담보쌍"], line["값"]["뺀비교쌍"], line["값"]["견준쌍"]) == (7, 3, 4)


# ---------- 먼저 보일 것 ----------
def fake(code, score, sid, brief=True):
    return {"세부": code, "분류": S.CATEGORY[code], "점수": score, "표준담보ID": sid, "브리핑": brief}


def test_pick_puts_one_per_detail_first_then_fills_by_score():
    rows = [fake("Q2", 29, "a"), fake("Q2", 28, "b"), fake("Q3", 20, "c"), fake("Q1", 19, "d"), fake("Q3", 18, "e"),
            fake("A2", 40, "z", brief=False)]
    # 세부마다 1건(Q1 d, Q3 c, Q2 a) 뒤 남는 한 자리는 점수순(Q2 b). 브리핑에서 빼는 포인트(z)는 넣지 않는다
    assert [x["표준담보ID"] for x in S.pick(rows, 4)] == ["d", "c", "a", "b"]
    # 카드는 조건 열위와 관련 담보 안내를 개정 검토 후보보다 먼저 채우고 앞에 둔다
    assert [x["표준담보ID"] for x in S.pick(rows, 4, for_card=True)] == ["c", "e", "d", "a"]
    # 자리가 세부 수보다 적으면 앞 차례의 세부가 먼저 들어간다
    assert [x["표준담보ID"] for x in S.pick(rows, 2)] == ["d", "c"]
    assert [x["표준담보ID"] for x in S.pick(rows, 2, for_card=True)] == ["c", "d"]
    assert S.pick([], 4) == [] and len(S.pick(rows, 10)) == 5


def test_pick_on_points_keeps_one_of_each_detail(pts):
    picked = S.pick(pts["포인트"], 6)
    assert sorted(x["세부"] for x in picked) == sorted(["G1", "G3", "A1", "Q1", "Q3", "Q2"])
    assert [x["세부"] for x in S.pick(pts["포인트"], 3)] == ["G1", "G3", "A1"]


# ---------- 지도 칸의 이름 ----------
EN = "EPOST_EN_aaaaaa"
NONRENEW_GENERAL = (EN, "EPOST", "단일", "일반심사", "일반", (None,) * 5, "비갱신", "표준형", "2026-06-17", [(15, 65)])


def test_map_cell_labels_notes_and_closed_reasons(data, analysis):
    m = S.segment_map(data, "M", None, analysis, REL)
    cells = m["칸"]
    label = [[x["라벨"] for x in line] for line in cells]
    assert label[0] == ["간편 모두 닫힘"] * 3 and label[3] == ["간편 모두 닫힘", "우리 간편만 열림", "우리 간편만 열림"]
    assert label[1] == ["우리 간편 닫힘", "함께 열림", "함께 열림"]
    # 라벨은 간편심사 종형만 본다. 일반심사 종형은 이력과 무관하게 심사로 확인이라 열리지 않아, 안쪽 분류와 라벨이 갈리는 칸이 없다
    # (전에는 15~19세 이력 없음 두 칸에서 일반심사 4종이 열려 안쪽 분류가 함께 열림이었다)
    split = [(i, j) for i, line in enumerate(cells) for j, x in enumerate(line) if x["라벨"] != S.LABELS[x["분류"]]]
    assert split == [] and label[2][0] == label[5][0] == "우리 간편 닫힘"
    assert cells[2][0]["대표"] == cells[0][0]["대표"] == EG       # 두 칸 모두 4종(심사로 확인)이 대표다
    # 15~19세 입원 3개월~1년 전: 우리 간편은 나이와 고지항목으로 닫히고 4종(일반)이 일반심사 대상
    assert (cells[0][0]["보조"], cells[0][0]["닫힌사유"]) == ("일반심사 대상", ["나이", "고지항목"])
    assert (cells[0][1]["보조"], cells[0][1]["닫힌사유"]) == ("일반심사 대상", ["고지항목"])
    # 66~80세는 4종(15~65세)도 나이로 닫혀 일반심사 대상이 아니다
    assert (cells[0][2]["보조"], cells[0][2]["닫힌사유"]) == ("", ["고지항목"])
    # 15~19세 입원 1~5년 전: 1종은 질문을 넘지만 나이로 닫히고, 3종은 질문에 걸린다
    assert (cells[1][0]["보조"], cells[1][0]["닫힌사유"]) == ("일반심사 대상", ["나이", "고지항목"])
    # 열린 칸에는 보조와 닫힌 사유가 없다(우열 판정어도 없다). 우리 간편이 전용 상품으로만 열린 칸은 예외로 보조가 있다
    # (test_site_screen.py::test_limited_only_cell_note_and_landscape_count)
    for x in (cells[3][1], cells[2][1]):
        assert (x["보조"], x["닫힌사유"]) == ("", [])
    assert not any(w in x["라벨"] for line in cells for x in line for w in ("나음", "못함", "유리", "불리"))


def test_nonrenewal_filter_closes_for_lack_of_a_simple_variant(data, analysis):
    # 우리 비갱신 종형이 없으면 자료 없음이고, 닫힌 까닭은 비갱신 간편 종형이 없어서다
    out = S.cell(data, P(age=30, since=1, renewal="비갱신"), analysis, REL)
    assert (out["라벨"], out["보조"], out["닫힌사유"]) == ("자료 없음", "", ["비갱신 간편 종형 없음"])
    # 우리 비갱신 일반심사 종형(단일)이 있으면: 이력이 있는 칸은 우리 간편 닫힘이고 일반심사로 확인, 닫힌 까닭은 나이가 아니다
    d = Data(Book(extra=[NONRENEW_GENERAL]).t)
    m = S.segment_map(d, "M", "비갱신", None, REL)
    assert m["열"] == [{"lo": 15, "hi": 65}, {"lo": 66, "hi": 80}]
    hist = m["칸"][1]                                    # 입원 1~5년 전
    assert [(x["라벨"], x["보조"], x["닫힌사유"]) for x in hist] == [
        ("우리 간편 닫힘", "일반심사 대상", ["비갱신 간편 종형 없음"]),
        ("우리 간편 닫힘", "", ["비갱신 간편 종형 없음"])]          # 66세부터는 단일도 나이로 닫히지만 사유는 같다
    # 이력 없는 칸도 우리 비갱신 간편 종형이 없어 우리 간편 닫힘이다(일반심사 단일만 열린다. 점검 결함 1)
    assert (m["칸"][2][0]["라벨"], m["칸"][2][0]["보조"], m["칸"][2][0]["닫힌사유"]) == (
        "우리 간편 닫힘", "일반심사 대상", ["비갱신 간편 종형 없음"])


def test_map_label_reads_only_simple_variants(data, analysis):
    """우리 간편이 닫히고 일반심사 종형만 열린 칸은 함께 열림이 아니라 우리 간편 닫힘이다(점검 결함 1).

    15~19세 이력 없음: 우리 간편(20세부터)은 나이로 닫히고 일반심사 4종(15~65세)은 심사로 확인이다. 일반심사 종형은 열리지 않으므로
    안쪽 분류도 우리만 닫힘이다(전에는 4종이 열려 함께 열림이었다).
    """
    out = S.cell(data, P(age=17), analysis, REL)
    assert out["분류"] == S.ONLY_CLOSED and out["회사"]["EPOST"] == S.REVIEW
    assert (out["라벨"], out["보조"], out["닫힌사유"]) == ("우리 간편 닫힘", "일반심사 대상", ["나이"])
    # 우리 비갱신 일반심사 종형(단일)만 열린 칸: 닫힌 까닭은 비갱신 간편 종형이 없어서다
    d = Data(Book(extra=[NONRENEW_GENERAL]).t)
    x = S.cell(d, P(age=30, renewal="비갱신"), None, REL)
    assert (x["라벨"], x["보조"], x["닫힌사유"]) == ("우리 간편 닫힘", "일반심사 대상", ["비갱신 간편 종형 없음"])
    # 지도 세 장의 모든 칸(합친 열은 양 끝 나이): 자료 없음이 아니면 우리 간편이 열린 칸만 열림 라벨이고,
    # 우리 간편이 열리지 않은 칸은 모두 닫힌 사유가 있다
    opened = (S.LABELS[S.ONLY_OPEN], S.LABELS[S.BOTH_OPEN])
    for renewal in (None, "갱신", "비갱신"):
        m = S.segment_map(d, "M", renewal, None, REL)
        for r, line in zip(m["행"], m["칸"]):
            for c, x in zip(m["열"], line):
                for age in (c["lo"], c["hi"]):
                    p = P(age=age, sex="M", since=r["since"], surgery_only=r["종류"] == S.SURGERY_ONLY, renewal=renewal)
                    home = S.gate(d, p)["회사"].get("EPOST")
                    simple_open = bool(home) and any(
                        y["상태"] == S.OPEN and d.variants[y["종형ID"]]["심사유형"] == S.SIMPLE for y in home["종형"])
                    if x["라벨"] != S.LABELS[S.NO_DATA]:
                        assert (x["라벨"] in opened) == simple_open, (renewal, r["이름"], c, x["라벨"])
                    assert bool(x["닫힌사유"]) != simple_open, (renewal, r["이름"], c, x["닫힌사유"])


def test_cell_gate_points_stay_inside_the_renewal_filter(data, analysis):
    """갱신 거르개 지도 칸의 관문 포인트는 거르개 안의 상대와만 견준다(점검 결함 3)."""
    ctx = S._Ctx(data, analysis, REL)
    m = S.segment_map(data, "M", "갱신", None, ctx=ctx)
    seen = 0
    for r in m["행"]:
        for c in m["열"]:
            p = P(age=c["lo"], sex="M", since=r["since"], surgery_only=r["종류"] == S.SURGERY_ONLY, renewal="갱신")
            found, _ = S.cell_gate_points(ctx, p)
            for x in found:
                seen += 1
                assert all(data.variants[v]["갱신유형"] == "갱신" for v in x["비교종형ID"]), x["문장"]
    assert seen
    # 우리 간편만 열린 칸의 G1은 거르개 안의 삼성화재만 적는다(비갱신 한화생명은 적지 않는다)
    found, base = S.cell_gate_points(ctx, P(age=30, sex="M", since=0.25, surgery_only=True, renewal="갱신"))
    g1 = [x for x in found if x["세부"] == "G1"]
    assert base == E5 and len(g1) == 1 and g1[0]["비교종형ID"] == [S1] and "한화생명" not in g1[0]["문장"]
    # 거르개가 없으면 지금처럼 기준 종형의 짝(한화생명, 삼성화재)과 견준다
    found, _ = S.cell_gate_points(ctx, P(age=30, sex="M", since=0.25, surgery_only=True))
    assert next(x for x in found if x["세부"] == "G1")["비교종형ID"] == [H1, S1]


def test_cell_counts_use_the_five_categories(data, analysis):
    """칸의 인사이트 수는 다섯 분류 이름으로 낸다. 관문 차이는 그 칸의 관문 포인트 수다(점검 결함 4)."""
    ctx = S._Ctx(data, analysis, REL)
    p = P(age=30, since=1)
    out = S.cell(data, p, None, ctx=ctx)
    assert list(out["분류수"]) == [*S.CATEGORIES, S.PENDING_COUNT]
    # 대표(1종)와 상대 대표가 1종의 짝과 같으므로 1종의 분류집계와 같다
    assert (out["대표"], list(out["상대대표"].values())) == (E1, [H1, S1])
    assert {c: out["분류수"][c] for c in S.CATEGORIES} == S.points(data, E1, p, None, ctx=ctx)["분류집계"]
    assert out["분류수"][S.GATE_DIFF] == len(S.cell_gate_points(ctx, p)[0]) == 2
    assert out["분류수"][S.PENDING_COUNT] == out["수"]["대기"]
    # 견줄 상대가 없는 칸도 관문 차이는 센다. 시사점에서 오는 수는 비운다(None)
    lone = S.cell(data, P(age=30, since=0.25, surgery_only=True), None, ctx=ctx)
    assert lone["수"] is None and lone["분류수"][S.GATE_DIFF] == 1
    assert all(lone["분류수"][c] is None for c in (S.STRENGTH, S.RELATED, S.DEFEND, S.REVISE, S.PENDING_COUNT))


# ---------- 브리핑 다섯 줄 ----------
def test_briefing_five_lines(data, analysis):
    lines = S.briefing(data, E1, P(age=30), analysis, REL)
    assert [x["줄"] for x in lines] == ["가", "나", "다", "라", "마"]
    assert [x["범위"] for x in lines] == [S.SCOPE_ALL, S.SCOPE_ALL, S.SCOPE_BASE, S.SCOPE_BASE, S.SCOPE_BASE]
    assert [x["갈곳"] for x in lines] == [S.TAB_MARKET, S.TAB_MARKET, S.TAB_GATE, S.TAB_COMPARE, S.TAB_INSIGHT]
    text = {x["줄"]: x["문장"] for x in lines}
    # 라벨 다섯 가운데 0칸이 아닌 라벨은 모두 적고(칸 수의 합이 전체칸수), 나이 자료가 없는 상대 회사를 덧붙인다
    # 행 이름은 화면 이름(통원수술)으로 적는다
    assert text["가"] == ("18개 고객군 가운데 우체국 간편만 가입 가능한 고객군은 2개(통원수술 3개월~1년 전 20~80세), "
                         "함께 가입 가능한 고객군은 8개, 우체국 간편 가입이 제한되어 일반심사 대상인 고객군은 4개, "
                         "간편 가입이 모두 제한된 고객군은 4개입니다. "
                         "삼성화재는 가입나이 자료가 없어 고객군별 가입 가능 현황에서 가입 가능 여부 미확인 타사로 집계합니다.")
    assert sum(lines[0]["값"]["라벨별"].values()) == lines[0]["값"]["전체칸수"] == 18
    assert lines[0]["값"]["나이자료없음회사"] == ["삼성화재"] and lines[0]["값"]["관문만칸수"] == 0
    assert text["나"] == "비교할 우체국 직전 개정 자료는 없고, 최근 수집한 시장 동향은 없습니다."
    # 고지 범위가 다른 곳은 타사 수로 세고, 한도는 나이를 밝힌다
    assert text["다"] == ("기준 종형 우체국 1종(간편가입315)의 가입나이는 20~80세(30세 기준 주계약 가입한도 4,000만원)이고, "
                         "고지 범위가 상이한 타사는 2개사, 갱신이나 해약환급금 구조가 상이한 타사는 2개사입니다.")
    assert lines[2]["값"]["관문차이상대"] == ["한화생명", "삼성화재"]
    assert lines[2]["원문대조글"] == S.SOURCE_CHECK_TEXT
    # 비교 건과 보유 수를 가른다. 보유 수는 공통 담보 쌍 안이 아니라 종형 전체이고(점검 결함 2), 상대 종형의 보유 수도 적는다.
    # 줄마다 두 문장 이하다(비교 건과 우열 보류를 한 문장으로 잇는다)
    assert text["라"] == ("타사별 공통 담보 7건을 모두 비교했고, 우열을 판단하지 않은 비교는 조건이 다른 특약을 동시 판매한 것 2건, "
                         "지급 형태가 상이한 것 0건입니다. 확정 급부 기준 보유 담보는 우체국 1종(간편가입315) 8개(진단 4, "
                         "수술 1, 치료 1, 입원 2, 통원 0), 비교 대상 종형은 한화생명 간편가입형(1년) 8개, "
                         "삼성화재 7종(간편315) 9개입니다.")
    assert lines[3]["값"]["보유수"] == 8 and lines[3]["값"]["진단수"] == 4
    assert [r["보유수"] for r in lines[3]["값"]["상대보유"]] == [8, 9]
    # 다섯 분류를 모두 적고 합을 앞에 적는다(분류는 화면 이름). 매핑 대기로 뺀 시사점이 있어 "검수를 마친 범위에서"라는 전제를 붙인다
    assert text["마"] == ("검수를 마친 범위에서 나온 영업 인사이트는 모두 10건으로, 인수기준 차이 2건, 우위 담보 3건(심장 입원, "
                         "종별 수술비(최고 종 기준) 등), 관련 담보 1건, 열위 담보 1건, 미보유 담보 3건입니다.")
    assert lines[4]["값"]["검토전제"] is True and lines[4]["값"]["전체수"] == 10
    assert all(x["문장"].count(". ") <= 1 for x in lines)                  # 줄마다 한두 문장
    assert lines[0]["값"]["라벨별"]["간편 모두 닫힘"] == 4


def test_briefing_zero_cases_do_not_raise():
    # 상대가 없고 급부도 없는 자료: 0건 틀로 가른다
    d = Data(Book(skip=(H1, HG, S1, SA, SB)).t)
    text = {x["줄"]: x["문장"] for x in S.briefing(d, E1, P(age=30), None, REL)}
    # 상대가 없어 모든 칸이 자료 없음이다. 그 라벨을 적는다(전에는 "닫혀 일반심사로 확인할 곳은 없습니다"로 끝나 칸이 빠졌다).
    # 열은 20~65, 66~80세 둘이다: 15~19세는 일반심사 종형만 있는 구간이라 지도에 넣지 않는다(sales.map_columns, 2026-12-22)
    assert text["가"] == ("12개 고객군 가운데 우체국 간편만 가입 가능한 고객군은 없고, 함께 가입 가능한 고객군은 없고, "
                         "우체국 간편 가입이 제한된 고객군은 없고, 타사의 가입 가능 여부 자료가 없어 분류하지 못한 고객군은 12개입니다.")
    assert text["다"] == ("기준 종형 우체국 1종(간편가입315)의 가입나이는 20~80세(30세 기준 주계약 가입한도 4,000만원)이고, "
                         "비교 대상 종형은 없습니다.")
    assert text["라"] == ("비교한 공통 담보는 없고, 우열을 판단하지 않은 비교는 없습니다. "
                         "확정 급부 기준 우체국 1종(간편가입315)의 보유 담보는 없습니다.")
    assert text["마"] == "수집된 자료에서 나온 영업 인사이트는 없습니다."
    # 나이 밖, 나이 없는 조건, 일반심사 기준 종형, 가입조건 자료 없음
    full = Data(Book().t)
    assert S.briefing(full, E1, P(age=17), None, REL)[2]["문장"].startswith(
        "기준 종형 우체국 1종(간편가입315)의 가입나이는 20~80세(17세는 가입나이 범위 밖)이고")
    assert S.briefing(full, E1, P(), None, REL)[2]["문장"].startswith(
        "기준 종형 우체국 1종(간편가입315)의 가입나이는 20~80세이고, ")
    general = S.briefing(full, EG, P(age=30), None, REL)[2]
    assert "일반심사 종형이라 간편심사 고지항목은 비교하지 않았으며" in general["문장"]
    assert (general["값"]["관문상태"], general["값"]["질문"]) == (S.REVIEW, S.Q_REVIEW)   # 이력이 없어도 심사로 확인
    b = Book(skip=(H1, HG, S1, SA, SB))
    b.t["sys_가입조건"] = []
    bare = {x["줄"]: x["문장"] for x in S.briefing(Data(b.t), E1, P(age=30), None, REL)}
    assert bare["가"] == "고객군별 가입 가능 현황 표를 만들 가입조건 자료가 없습니다."
    assert bare["다"].startswith("기준 종형 우체국 1종(간편가입315)의 가입나이 자료는 없고")
    # 공통 담보가 모두 검수 대기일 때
    held = S._line_position({"범위": {"비교쌍": 3, "뺀비교쌍": 3}},
                            {"종형": [{"합계": dict.fromkeys(S.JOURNEY_TYPES, 1), "전체": 6, "기타": 1}]}, [], "1종")
    assert held["문장"] == ("타사별 공통 담보 비교 3건이 모두 검수 대기여서 비교한 건은 없고, 우열을 판단하지 않은 비교는 없습니다. "
                           "확정 급부 기준 보유 담보는 우체국 1종 6개(진단 1, 수술 1, 치료 1, 입원 1, 통원 1, 기타 1)입니다.")
    # 앞세울 강점만 없을 때(관문 차이도 0건으로 적는다)
    only = S._line_insight({"분류집계": {S.GATE_DIFF: 0, S.STRENGTH: 0, S.RELATED: 2, S.DEFEND: 0, S.REVISE: 1}, "포인트": []})
    assert only["문장"] == ("수집된 자료에서 나온 영업 인사이트는 모두 3건으로, 인수기준 차이 0건, 우위 담보 0건, 관련 담보 2건, "
                          "열위 담보 0건, 미보유 담보 1건입니다.")
    # 관문 차이만 있을 때도 마_없음으로 가지 않는다. 검토 대기로 뺀 비교쌍이 있으면 전제를 붙인다
    gate = S._line_insight({"분류집계": {S.GATE_DIFF: 1, S.STRENGTH: 0, S.RELATED: 0, S.DEFEND: 0, S.REVISE: 0}, "포인트": [],
                            "범위": {"뺀비교쌍": 2, "뺀시사점": 0}})
    assert gate["문장"] == ("검수를 마친 범위에서 나온 영업 인사이트는 모두 1건으로, 인수기준 차이 1건, 우위 담보 0건, "
                          "관련 담보 0건, 열위 담보 0건, 미보유 담보 0건입니다.")
    none = S._line_insight({"분류집계": dict.fromkeys(S.CATEGORIES, 0), "포인트": [], "범위": {"뺀비교쌍": 2}})
    assert none["문장"] == "검수를 마친 범위에서 나온 영업 인사이트는 없습니다."


def revision_book(summaries=("시험 소식", "시험 소식"), media=(None, None)):
    """직전 개정판(EO)과 지금 개정판(E1)이 있는 우체국 자료, 시장 소식 둘(핵심요약과 매체명은 summaries, media)."""
    eo = ("EPOST_EO_aaaaaa", "EPOST", "1종(간편가입315)", "간편심사", "3.1.5", (3, 1, 5, False, 6), "갱신", "표준형",
          "2025-04-01", [(20, 80)])
    b = Book(skip=(E5, EG, HG, SA, SB), extra=[eo])
    b.t["hum_표준담보사전"] = [std(sid, *v) for sid, v in NAMES.items()]
    for v in b.t["sys_상품종형"]:
        if v["종형ID"] in (E1, eo[0]):
            v.update(종형계보키="EPOST_L|간편심사|3.1.5", 개정판ID="R2" if v["종형ID"] == E1 else "R1")
        if v["종형ID"] == eo[0]:
            v["판매종료일"] = "2026-06-16"
    b.ben(E1, "STD_CM_TOP", pay=1000, name="수술급부")
    b.ben(eo[0], "STD_CM_TOP", pay=500, name="수술급부")           # 변경(지급액)
    b.ben(E1, "STD_CA_GAP", name="새급부")                          # 신설
    b.ben(eo[0], "STD_HT_ONLY", name="옛급부")                      # 종료
    b.t["hum_기준값"] = [row("hum_기준값", 기준키="기사선별_통과", 수치값=0.7)]
    b.t["sys_시장동향"] = [
        row("sys_시장동향", 동향ID=f"T{i}", 수집주차="2026-W47", 발표일자="2026-11-18", 기관코드="HANWHALIFE", 분류유형="신담보출시",
            관련표준담보ID=sid, 핵심요약=summaries[i], 매체명=media[i], 출처URL=f"https://example.invalid/{i}", 수집경로="시험",
            판정확률=0.9)
        for i, sid in enumerate(["STD_CM_TOP", None])]
    return Data(b.t, {"snapshot_at": STAMP})


def test_revision_summary_and_market_line():
    data = revision_book()
    rev = S.revision_summary(data)
    assert rev["수"] == {"신설": 1, "변경": 1, "종료": 1, "전체": 3}
    assert [(x["종류"], x["열쇠"], x["항목"]) for x in rev["담보"]] == [
        ("신설", "STD_CA_GAP", ["급부 추가"]), ("변경", "STD_CM_TOP", ["지급액", "최대 가입 시 지급액"]),
        ("종료", "STD_HT_ONLY", ["급부 삭제"])]
    assert rev["짝"] == [{"전": "EPOST_EO_aaaaaa", "후": E1, "신설": 1, "변경": 1, "종료": 1}]
    news = S.news_summary(data)
    assert (news["건수"], news["연결"], news["주차"]) == (2, 1, "2026-W47")
    line = S.briefing(data, E1, P(age=30), None, REL)[1]
    # 개정 변동을 센 상품의 이름(공시상품명)을 적는다
    # 개정 종류는 화면 이름으로 적는다(종료는 삭제). 값의 열쇠(개정종료)와 개정변동의 종류 값은 그대로다
    assert line["문장"] == ("시험건강보험의 직전 개정 대비 변경 담보는 3개(신설 1, 변경 1, 삭제 1)이고, "
                           "최근 수집한 시장 동향은 2건(표준담보와 연결된 것 1건)입니다.")
    assert (line["값"]["개정신설"], line["값"]["개정변경"], line["값"]["개정종료"]) == (1, 1, 1)
    assert (line["값"]["개정상품목록"], line["값"]["개정전상품목록"]) == (["시험건강보험"], ["시험건강보험"])
    assert (line["범위"], line["구역"]) == (S.SCOPE_ALL, "상품 개정과 시장 동향")


def test_news_summaries_are_marked_as_quotes():
    """시장 소식 요약은 보도를 옮긴 글이라 금지어 검사 대신 인용으로 표시한다(점검 결함 6). 문구는 지어낸 것이다."""
    data = revision_book(summaries=("시험사가 업계 최초로 시험 특약을 내놓았다", "시험사가 보험료를 낮춘 시험 상품을 냈다"),
                         media=("시험일보", None))
    news = S.news_summary(data)
    assert news["인용안내"] == S.NEWS_QUOTE_NOTE and not S.forbidden_in(S.NEWS_QUOTE_NOTE)
    by_url = {it["출처URL"]: it for it in news["소식"]}
    first, second = by_url["https://example.invalid/0"], by_url["https://example.invalid/1"]
    assert all(it["인용"] is True for it in news["소식"])
    assert (first["출처표시"], first["주의표현"]) == ("시험일보 보도 요약", ["업계", "최초"])
    assert (second["출처표시"], second["주의표현"]) == ("보도 요약", ["보험료"])
    # 요약은 바꾸지 않고 그대로 싣는다
    assert first["요약"] == "시험사가 업계 최초로 시험 특약을 내놓았다"
    out = S.export(data, None, REL)
    assert out["시장소식"]["인용안내"] == S.NEWS_QUOTE_NOTE
    assert all(it["인용"] for it in out["시장소식"]["소식"])


# ---------- 내보내기 ----------
def data_strings(data):
    """금지어 검사에서 뺄 자료 값: 표준담보명, 회사명, 공시상품명, 종형명, 급부명, 지급 형태 꼬리표."""
    out = {s["표준담보명"] for s in data.std.values()}
    for vid, v in data.variants.items():
        out |= {data.org_name(v["기관코드"]), str(v.get("공시상품명") or ""), str(v.get("종형명") or ""), S.full_name(data, vid)}
    for b in data.benefits.values():
        out.add(str(b.get("원시급부명") or ""))
        out |= {t.label for t in I.pay_tags(b.get("지급횟수제한"))}
    return sorted((s for s in out if s), key=len, reverse=True)


def generated_texts(out):
    """내보내기에서 코드가 만든 글: 포인트의 문장과 카드 문답, 브리핑, 단정 주의, 범위.

    시장 소식의 요약(시장소식.소식[].요약)은 보도를 옮긴 글이라 여기서 세지 않는다. 인용 표시와 주의표현이 붙는지는
    quote_misses로 따로 본다.
    """
    for x in out["포인트"].values():
        yield from (t for t in (x["문장"], x["카드질문"], x["카드답"]) if t)
    for b in out["기준별"].values():
        yield from (x["문장"] for x in b["브리핑"])
        yield from (x["문장"] for x in b["단정주의"])
        if b["범위"]["문장"]:
            yield b["범위"]["문장"]
    yield from out["글"]
    yield out["시장소식"]["인용안내"]
    yield from (x["글"] for x in out.get("주석", []))


def forbidden_hits(data, out):
    names = data_strings(data)
    hits = []
    for text in generated_texts(out):
        rest = text
        for name in names:
            rest = rest.replace(name, " ")
        hits += [(w, text) for w in S.forbidden_in(rest)]
    return hits


def quote_misses(out):
    """시장 소식 가운데 인용 표시가 없거나, 요약에 든 금지어와 보험료 글이 주의표현에 빠진 것."""
    misses = []
    for it in out["시장소식"]["소식"]:
        text = str(it["요약"] or "")
        want = S.forbidden_in(text) + (["보험료"] if "보험료" in text else [])
        if it.get("인용") is not True or not it.get("출처표시") or it.get("주의표현") != want:
            misses.append(it["동향ID"])
    return misses


def test_export_shape_and_no_forbidden_words(data, analysis):
    out = S.export(data, analysis, REL)
    json.dumps(out, ensure_ascii=False)                    # 그대로 JSON으로 쓸 수 있다
    assert {"자료시각", "고지", "기준종형", "종형", "표준담보", "기준별", "지도", "한도표", "개정변동", "시장소식", "포인트", "글"} <= set(out)
    assert out["고지"] == "공모전 시연용 화면이며 영업 자료가 아닙니다"
    assert [b["종형ID"] for b in out["기준종형"]] == [E1, E5, EG]
    assert {k: out["기준종형"][0][k] for k in ("이름", "심사", "갱신", "환급")} == {
        "이름": "1종(간편가입315)", "심사": "간편심사", "갱신": "갱신", "환급": "표준형"}
    for vid, b in out["기준별"].items():
        assert {"맞붙는종형", "범위", "포인트", "뺀포인트", "단정주의", "개정검토", "치료여정", "보류요약", "브리핑", "먼저"} <= set(b)
        assert [x["줄"] for x in b["브리핑"]] == ["가", "나", "다", "라", "마"]
        assert all(p in out["포인트"] for p in b["포인트"] + b["먼저"]["브리핑"] + b["먼저"]["카드"])
        assert set(b["먼저"]["카드"]) <= set(b["포인트"])
        assert all(d["포인트ID"] in out["포인트"] for g in b["개정검토"] for d in g["담보"])
        assert all(isinstance(c["머리말"], int) and c["머리말"] < len(out["글"]) for c in b["단정주의"])
    for x in out["포인트"].values():
        assert {"분류", "세부", "문장", "카드질문", "카드답", "머리말", "근거", "점수", "목적", "구조다름", "원문대조"} <= set(x)
        assert out["글"][x["머리말"]].startswith("비교 기준: ")
        assert all(v in out["종형"] for v in x["비교종형ID"])
    assert set(out["지도"]) == {"전체", "갱신", "비갱신"}
    whole = out["지도"]["전체"]
    assert sum(whole["라벨별"].values()) == len(whole["행"]) * len(whole["열"]) == 18
    for line in whole["칸"]:
        for c in line:
            assert {"라벨", "보조", "닫힌사유", "회사", "대표", "상대대표", "분류수", "자료없음", "관문포인트"} <= set(c)
            assert all(p in out["포인트"] for p in c["관문포인트"])
            # 칸의 인사이트 수는 다섯 분류 이름이고, 관문 차이는 그 칸의 관문 포인트 수다(점검 결함 4)
            assert list(c["분류수"]) == [*S.CATEGORIES, S.PENDING_COUNT]
            assert c["분류수"][S.GATE_DIFF] == len(c["관문포인트"])
    # 수술만 3개월~1년 전 20~65세(우리 간편만 열림): 그 칸의 관문 포인트에 G1이 있다
    only = whole["칸"][3][1]
    assert only["라벨"] == "우리 간편만 열림" and "G1" in [out["포인트"][p]["세부"] for p in only["관문포인트"]]
    # 입원 1~5년 전 15~19세(우리 간편 닫힘): 나이로만 닫힌 1종을 기준으로 G2를 낸다
    young = whole["칸"][1][0]
    assert young["관문기준"] == E1 and "G2" in [out["포인트"][p]["세부"] for p in young["관문포인트"]]
    # 같은 포인트는 한 번만 싣는다(G3는 종형 목록과 여러 칸에서 같은 포인트ID다)
    assert len(out["글"]) == len(set(out["글"]))
    assert forbidden_hits(data, out) == []


# ---------- 관문전용 종형과 모르는 상대 ----------
HZ = "HANWHALIFE_HZ_bbbbbb"
ZERO_YEAR = (HZ, "HANWHALIFE", "간편가입형(0년)", "간편심사", "3.0.5", (3, 0, 5, None, 7), "비갱신", UNPAID, "2026-10-01",
             [(15, 60), (61, 80)])


def gate_book():
    """한화생명에 입원과 수술의 기간 질문이 없는 관문전용 종형(간편가입형(0년))을 더한 자료. 급부는 모으지 않았다."""
    b = Book(extra=[ZERO_YEAR])
    next(v for v in b.t["sys_상품종형"] if v["종형ID"] == HZ)["비교역할구분"] = S.GATE_ROLE
    b.t["sys_특약"] = [r for r in b.t["sys_특약"] if r["특약ID"] != f"{HZ}_T"]      # 주계약 행만 있다
    fill(b)
    return b


@pytest.fixture()
def gated():
    return Data(gate_book().t)


@pytest.mark.parametrize("profile", [P(since=0.25), P(since=4), P(since=0.25, surgery_only=True)])
def test_question_hit_without_a_period_question(gated, profile):
    # 고지입원수술년수 0은 기간 질문이 없다는 뜻이라 이력이 있어도 해당 없음이다(수술 여부를 따지기 전에 본다)
    assert S.question_hit(gated.variants[HZ], profile) == S.Q_NONE
    blank = {**gated.variants[HZ], "고지입원수술년수": None}
    assert S.question_hit(blank, profile) == S.Q_NODATA                    # 빈칸은 지금처럼 자료 없음이다


@pytest.mark.parametrize("us, others, cls", [
    (S.OPEN, [S.CLOSED, None], S.NO_DATA),          # 모르는 상대가 열려 있을 수 있다
    (S.CLOSED, [S.CLOSED, None], S.NO_DATA),
    (S.OPEN, [None], S.NO_DATA),
    (S.OPEN, [S.OPEN, None], S.BOTH_OPEN),          # 열린 상대가 있으면 모르는 상대와 무관하다
    (S.CLOSED, [S.OPEN, None], S.ONLY_CLOSED),
    (S.OPEN, [S.CLOSED, S.CLOSED], S.ONLY_OPEN),
    (S.CLOSED, [S.CLOSED], S.ALL_CLOSED),
    (None, [S.OPEN], S.NO_DATA),
])
def test_unknown_peer_keeps_only_open_and_all_closed_out(us, others, cls):
    assert S._by_sides(us, others) == cls


def test_cell_with_an_unknown_peer_and_no_open_peer_is_no_data():
    # 한화생명 간편 종형이 없으면(일반심사만 있어 간편은 닫힘), 삼성화재 간편(나이 자료 없음)만 모르는 상대로 남는다
    d = Data(Book(skip=(H1,)).t)
    out = S.cell(d, P(age=30, since=1), None, REL)
    assert out["라벨"] == S.LABELS[S.NO_DATA] and out["자료없음"] == ["SAMSUNGFIRE"]
    assert "SAMSUNGFIRE" in S.simple_classify(d, S.gate(d, P(age=30, since=1)))[1]


def test_gate_only_variant_is_in_the_gate_but_not_in_reps_or_map_rows(gated, data):
    assert HZ in S.gate_targets(gated) and HZ not in S.targets(gated)
    assert S.since_cuts(gated) == S.since_cuts(data)                       # 0년이 지도 행의 경계에 끼지 않는다
    m = S.segment_map(gated, "M", None, None, REL)
    plain = S.segment_map(data, "M", None, None, REL)
    assert m["행"] == plain["행"] and len(m["행"]) == 6 and m["열"] == plain["열"]
    for line in m["칸"]:
        for x in line:
            assert x["대표"] != HZ and HZ not in x["상대대표"].values()
    assert HZ not in I.base_variants(gated)[0] and HZ not in C.peers(gated, E1, I.base_variants(gated)[0])


def test_cell_open_only_through_a_gate_only_variant(gated, data):
    # 입원 3개월~1년 전: 우리 간편과 한화생명 1년, 삼성화재 315는 질문에 걸리고 한화생명 0년만 열린다
    before = S.cell(data, P(age=30, since=0.25), None, REL)
    out = S.cell(gated, P(age=30, since=0.25), None, REL)
    assert before["라벨"] == S.LABELS[S.ALL_CLOSED] and out["라벨"] == S.LABELS[S.ONLY_CLOSED]
    assert out["관문만수집"] == [{"기관코드": "HANWHALIFE", "종형ID": HZ, "이름": "한화생명 간편가입형(0년)",
                                "안내": "인수기준만 수집(담보 미수집)"}]
    # 우리 간편이 닫혀 우리 대표는 심사로 확인인 4종이고, 상대도 일반심사 종형과 견준다(관문전용 0년과는 견주지 않는다)
    assert out["열린종형"]["HANWHALIFE"] == [HZ] and out["대표"] == EG
    assert out["상대대표"] == {"HANWHALIFE": HG, "SAMSUNGFIRE": SB} and out["수"] is not None
    # 수술만 3개월~1년 전: 우리만 열렸던 칸이 함께 열림이 되지만, 한화생명과는 담보를 견주지 않는다(대표가 없다)
    lone = S.cell(gated, P(age=30, since=0.25, surgery_only=True), None, REL)
    assert lone["라벨"] == S.LABELS[S.BOTH_OPEN] and lone["대표"] == E5 and lone["상대대표"] == {} and lone["수"] is None
    assert [y["종형ID"] for y in lone["관문만수집"]] == [HZ]
    # 정밀비교 종형도 열린 회사에는 적지 않는다
    assert S.cell(gated, P(age=30, since=1), None, REL)["관문만수집"] == []


def test_gate_points_name_the_gate_only_variant(gated):
    ctx = S._Ctx(gated, None, REL)
    found, base = S.cell_gate_points(ctx, P(age=30, sex="M", since=0.25))
    g2 = [x for x in found if x["세부"] == "G2"]
    assert base == E1 and len(g2) == 1 and g2[0]["비교종형ID"] == [HZ] and g2[0]["관문만수집"] is True
    assert g2[0]["문장"] == ("최종 입원 시점이 3개월~1년 전인 고객은 우체국 1종(간편가입315)의 고지항목에 해당합니다. "
                            "한화생명 간편가입형(0년)은 입원·수술 고지항목이 없습니다. 가입 여부는 청약 후 인수심사로 결정됩니다.")
    assert g2[0]["머리말"].startswith("인수기준만 수집: 한화생명 시험건강보험 간편가입형(0년)(2026-10-01, 담보 미수집)")
    # 나이로 닫힌 칸: 한화생명에서 열린 종형이 0년뿐이면 그 가입나이를 적는다
    found, base = S.cell_gate_points(ctx, P(age=17, sex="M", since=0.5, surgery_only=True))
    g2 = next(x for x in found if x["세부"] == "G2")
    assert base == E5 and g2["문장"] == ("17세는 우체국 3종(간편가입355)의 가입나이(20~80세) 범위 밖입니다. "
                                        "한화생명 간편가입형(0년)의 가입나이는 15~80세입니다. "
                                        "우체국에서는 일반심사 종형(4종(일반가입), 15~65세)으로 인수심사를 받을 수 있습니다.")
    # 간편이 모두 닫힌 칸은 지금처럼 관문 기준이 없다
    plain = S._Ctx(Data(Book().t), None, REL)
    assert S.cell_gate_points(plain, P(age=30, sex="M", since=0.25)) == ([], None)


def test_shorter_question_of_a_peer_company_is_a_g3_point(gated, data):
    r = S.points(gated, E1, P(age=30), None, REL)
    g3 = [x for x in r["포인트"] if x["세부"] == "G3"]
    short = [x for x in g3 if x["비교종형ID"] == [HZ]]
    assert len(short) == 1 and short[0]["관문만수집"] is True and short[0]["분류"] == S.GATE_DIFF
    assert short[0]["문장"] == ("한화생명은 입원·수술 고지항목이 없는 간편가입형(0년)을 함께 판매합니다. "
                               "이 종형은 고지항목과 주계약 가입조건만 수집했고 담보는 수집하지 않았습니다.")
    assert short[0]["머리말"].startswith("인수기준만 수집: ")
    assert [x["비교종형ID"] for x in g3 if x not in short] == [x["비교종형ID"] for x in by_code(
        S.points(data, E1, P(age=30), None, REL), "G3")]                   # 짝과 견준 G3은 그대로다
    # 브리핑 (다)의 관문차이수는 맞붙는 상대와 견준 G3이 있는 상대 수다(짝이 아닌 0년은 세지 않는다)
    line = S.briefing(gated, E1, P(age=30), None, REL)[2]
    assert line["값"]["관문차이수"] == 2 and "고지 범위가 상이한 타사는 2개사" in line["문장"]
    # 짝의 기간이 더 짧지 않으면(우리 1년, 3.0.5만 짧다) 다른 종형은 적지 않는다
    assert not [x for x in by_code(S.points(data, E1, P(age=30), None, REL), "G3") if x.get("관문만수집")]


def test_new_gate_sentences_pass_the_forbidden_word_check(gated):
    for tid in ("G2_질문", "G2_상대_질문없음", "G3_질문없음", "G3_짧은", "G3_미수집", "머리말_관문"):
        assert S.forbidden_in(S._SLOT.sub(" ", S.TEMPLATES[tid])) == [], tid
    assert S.render("G3_짧은", {"상대회사": "한화생명", "상대기간": 1, "상대범위": "입원과 수술", "상대종형": "간편가입형(1년)"}) == \
        "한화생명은 1년 이내의 입원과 수술을 고지 대상으로 하는 간편가입형(1년)을 함께 판매합니다."
    with pytest.raises(S.ForbiddenWordError):
        S.render("G2_질문", {"이력": "업계 최초로 최종 입원 시점이 3개월~1년 전", "우리종형": "1종", "상대문장": "가."})
    out = S.export(gated, None, REL)
    assert forbidden_hits(gated, out) == []
    texts = [x["문장"] for x in out["포인트"].values() if x.get("관문만수집")]
    assert texts and all(S.forbidden_in(t) == [] for t in texts)


def test_export_keeps_gate_only_variants_out_of_the_bases(gated):
    out = S.export(gated, None, REL)
    assert [b["종형ID"] for b in out["기준종형"]] == [E1, E5, EG]
    assert all(HZ not in b["맞붙는종형"] for b in out["기준별"].values())
    assert out["종형"][HZ]["비교역할"] == "관문전용"
    cells = [x for m in out["지도"].values() for line in m["칸"] for x in line]
    assert all("관문만수집" in x for x in cells) and any(x["관문만수집"] for x in cells)
    assert all(y["종형ID"] in out["종형"] for x in cells for y in x["관문만수집"])
    assert all(out["글"][x["머리말"]].startswith(("비교 기준: ", "인수기준만 수집: ")) for x in out["포인트"].values())


def gate_book_as(role):
    """gate_book 과 같은 자료에 인수기준만 모은 종형(간편가입형(0년))의 비교역할구분만 role 로 둔 것."""
    b = Book(extra=[ZERO_YEAR])
    next(v for v in b.t["sys_상품종형"] if v["종형ID"] == HZ)["비교역할구분"] = role
    b.t["sys_특약"] = [r for r in b.t["sys_특약"] if r["특약ID"] != f"{HZ}_T"]
    fill(b)
    return b


def test_new_gate_role_value_gives_the_same_screen_data_as_the_old_value():
    """비교역할구분의 새 값(인수기준비교)과 옛 값(관문전용)은 같은 뜻이다. 인수기준 비교 대상 선별(gate_targets), 판별(gate_only),
    영업 인사이트(export)와 인수기준 비교 탭 자료(console4.build_gate, gate.json)가 같고, 영업 인사이트의 종형.비교역할에만 값 글자가 그대로 나간다."""
    old, new = Data(gate_book_as(roles.GATE_LEGACY).t), Data(gate_book_as(roles.GATE).t)
    assert S.gate_only(old, HZ) and S.gate_only(new, HZ)
    assert S.gate_targets(new) == S.gate_targets(old) and HZ in S.gate_targets(new)
    assert S.targets(new) == S.targets(old) and HZ not in S.targets(new)
    a, b = S.export(old, None, REL), S.export(new, None, REL)
    assert a["종형"][HZ]["비교역할"] == roles.GATE_LEGACY and b["종형"][HZ]["비교역할"] == roles.GATE
    assert any(x["관문만수집"] for m in b["지도"].values() for line in m["칸"] for x in line)
    b["종형"][HZ]["비교역할"] = roles.GATE_LEGACY
    assert json.dumps(b, ensure_ascii=False, sort_keys=True) == json.dumps(a, ensure_ascii=False, sort_keys=True)
    g_old, g_new = C4.build_gate(old), C4.build_gate(new)
    assert g_new == g_old and g_new["종형정보"][HZ]["관문전용"] is True


def test_export_lists_every_open_variant_of_a_cell():
    # 정밀비교 종형 옆에서만 열리는 관문전용 종형(질문 기간 3년)도 칸의 열린종형에 있으므로 "종형"에 실려야 한다(점검 결함)
    three = ("HANWHALIFE_H3_bbbbbb", "HANWHALIFE", "간편가입형(3년)", "간편심사", "3.3.5", (3, 3, 5, True, 7), "비갱신", UNPAID,
             "2026-10-01", [(15, 60), (61, 80)])
    b = Book(extra=[ZERO_YEAR, three])
    for v in b.t["sys_상품종형"]:
        if v["종형ID"] in (HZ, three[0]):
            v["비교역할구분"] = S.GATE_ROLE
    b.t["sys_특약"] = [r for r in b.t["sys_특약"] if r["특약ID"] not in (f"{HZ}_T", f"{three[0]}_T")]
    fill(b)
    d = Data(b.t)
    out = S.export(d, None, REL)
    cells = [x for m in out["지도"].values() for line in m["칸"] for x in line]
    opened = {v for x in cells for ids in x["열린종형"].values() for v in ids}
    assert three[0] in opened and three[0] not in {y["종형ID"] for x in cells for y in x["관문만수집"]}
    assert opened <= set(out["종형"]), opened - set(out["종형"])
    assert out["종형"][three[0]]["비교역할"] == S.GATE_ROLE


def test_briefing_first_line_without_our_only_open_cells(gated):
    seg = S.segment_map(gated, "M", None, None, REL)
    line = S.briefing(gated, E1, P(age=30), None, REL, seg=seg)[0]
    assert line["값"]["우리간편만열림칸수"] == 0 and line["틀"][0] == "가_우리만_없음"
    labels = line["값"]["라벨별"]
    assert sum(labels.values()) == line["값"]["전체칸수"] == 18
    # 우리 간편 닫힘 8칸 가운데 66~80세 입원 3개월~1년 전은 4종(15~65세)도 나이로 닫혀 일반심사 확인이 붙지 않는다
    assert (labels["우리 간편 닫힘"], line["값"]["우리간편닫힘칸수"]) == (8, 7)
    # 열린 상대 종형이 관문전용(0년)뿐인 칸은 입원과 수술만의 3개월~1년 전 여섯 칸이다
    assert (line["값"]["관문만칸수"], line["값"]["관문만종형"]) == (6, ["한화생명 간편가입형(0년)"])
    # 관문만 열린 칸과 나이 자료가 없는 상대는 둘째 문장 하나로 잇는다(줄마다 두 문장 이하)
    assert line["문장"] == (f"18개 고객군 가운데 우체국 간편만 가입 가능한 고객군은 없고, 함께 가입 가능한 고객군은 "
                           f"{labels['함께 열림']}개, 우체국 간편 가입이 제한된 고객군은 8개(그 가운데 일반심사 대상 7개)입니다. "
                           "6개 고객군에서 가입 가능한 타사 상품은 우체국에 없는 간편심사 유형(한화생명 간편가입형(0년))뿐이고, "
                           "삼성화재는 가입나이 자료가 없어 고객군별 가입 가능 현황에서 가입 가능 여부 미확인 타사로 집계합니다.")
    assert line["틀"] == ["가_우리만_없음", "가_함께", "가_닫힘_일부", "가_관문만", "가_나이자료없음"]


@pytest.mark.parametrize("ages, count", [
    ([(15, 65)], 2),       # 15~65세 칸에는 담보를 수집한 삼성화재 종형도 가입 가능하다. 66~80세 두 칸만 남는다
    ([(15, 70)], 0),       # 66~80세 칸은 삼성화재가 일부 나이만 가입 가능하므로 세지 않는다
    ([(15, 80)], 0),
])
def test_briefing_counts_only_cells_where_every_open_peer_is_gate_only(ages, count):
    """문장 "N개 고객군에서 가입 가능한 타사 상품은 담보를 수집하지 않은 종형뿐"은 다른 타사가 담보를 수집한 종형으로 가입 가능한 칸을 세지
    않는다. 칸의 관문만수집은 회사마다의 값이라 그대로 남는다(2026-12-29)."""
    other = ("SAMSUNGFIRE_S0_cccccc", "SAMSUNGFIRE", "10종(간편305)", "간편심사", "3.0.5", (3, 0, 5, True, 5), "비갱신", UNPAID,
             "2026-07-01", ages)
    b = Book(extra=[ZERO_YEAR, other])
    next(v for v in b.t["sys_상품종형"] if v["종형ID"] == HZ)["비교역할구분"] = S.GATE_ROLE
    b.t["sys_특약"] = [r for r in b.t["sys_특약"] if r["특약ID"] != f"{HZ}_T"]
    fill(b)
    d = Data(b.t)
    seg = S.segment_map(d, "M", None, None, REL)
    assert sum(1 for line in seg["칸"] for x in line if x["관문만수집"]) == 6
    line = S.briefing(d, E1, P(age=30), None, REL, seg=seg)[0]
    assert line["값"]["관문만칸수"] == count
    assert line["값"]["관문만종형"] == (["한화생명 간편가입형(0년)"] if count else [])
    assert (f"{count}개 고객군에서 가입 가능한 타사 상품은" in line["문장"]) == bool(count) == ("가_관문만" in line["틀"])
    if not count:
        assert "가입 가능한 타사 상품은" not in line["문장"] and "가_관문만_같은유형" not in line["틀"]


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
@pytest.mark.parametrize("renewal", [None, "갱신", "비갱신"])
def test_real_snapshot_gate_only_sentence_matches_the_map(renewal):
    """20개 기관 자료에서 문장의 칸 수와 종형 목록이 지도 칸에서 직접 센 것과 같고, 센 칸은 그 열의 모든 나이에서 가입 가능한 타사 종형이 모두
    담보를 수집하지 않은 종형이다."""
    data = load(SNAPSHOT, "all")
    seg = S.segment_map(data, "M", renewal, None)
    spots = [(r, c, x) for r, line in zip(seg["행"], seg["칸"]) for c, x in zip(seg["열"], line)
             if x["관문만수집"] and {y["기관코드"] for y in x["관문만수집"]} == {
                 o for o, s in x["회사"].items() if o != "EPOST" and s in (S.OPEN, S.PARTIAL)}]
    line = S._line_landscape(data, seg)
    kinds = {y["종형ID"]: y["이름"] for _, _, x in spots for y in x["관문만수집"]}
    assert line["값"]["관문만칸수"] == len(spots) and sorted(line["값"]["관문만종형"]) == sorted(kinds.values())
    if spots:
        assert f"{len(spots)}개 고객군에서 가입 가능한 타사 상품은" in line["문장"]
        assert len(kinds) < S.MANY or f"모두 {len(kinds)}개)뿐" in line["문장"]
    else:
        assert "가입 가능한 타사 상품은" not in line["문장"]
    for r, c, _ in spots:
        for age in range(c["lo"], c["hi"] + 1):
            opened = [y["종형ID"] for o, g in S.gate(data, S._row_profile(r, age, "M", renewal))["회사"].items() if o != "EPOST"
                      for y in g["종형"] if y["상태"] == S.OPEN]
            assert opened and all(S.gate_only(data, v) for v in opened), (r["이름"], age)


# ---------- 고지 질문 범위 열(질병 목록, 소견 범위)과 일반심사 규칙 ----------
# 질병 이름은 지어낸 것이다(공시 원문을 옮기지 않는다)
OURS = "가병, 나병, 다병, 라병, 마병, 바병"
HANWHA_LIST = "가병, 나병, 다병, 라병, 마병, 바병, 사병"         # 한화생명만 사병을 묻는다
SAMSUNG_LIST = "가병, 나병, 다병, 라병, 바병"                    # 우체국만 마병을 묻는다


def scoped(lists=None, opinions=None, **variants):
    """fill한 자료의 종형 행에 고지중대질병목록(lists), 고지소견범위(opinions)와 그 밖의 열(variants: 종형ID → 고칠 열)을 적는다."""
    b = Book()
    fill(b)
    for v in b.t["sys_상품종형"]:
        vid = v["종형ID"]
        if lists and vid in lists:
            v["고지중대질병목록"] = lists[vid]
        if opinions and vid in opinions:
            v["고지소견범위"] = opinions[vid]
        v.update(variants.get(vid, {}))
    return Data(b.t)


def g3_of(data, base=E1, profile=None):
    r = S.points(data, base, profile or P(age=30), None, REL)
    return {x["비교종형ID"][0]: x for x in r["포인트"] if x["세부"] == "G3"}


ALL_LISTS = {E1: OURS, E5: OURS, H1: HANWHA_LIST, S1: SAMSUNG_LIST}
ALL_OPINIONS = {E1: "서면", E5: "서면", H1: "서면과 진료기록부", S1: "서면과 진료기록부"}


def test_g3_names_the_diseases_only_one_side_asks(data):
    before = g3_of(data)
    after = g3_of(scoped(lists=ALL_LISTS))
    # 포인트ID는 짝의 종형ID로 가르는 기존 규칙 그대로다
    assert {k: x["포인트ID"] for k, x in after.items()} == {k: x["포인트ID"] for k, x in before.items()}
    assert after[H1]["문장"] == ("최근 1년 이내 입원·수술 고지항목에서 우체국 1종(간편가입315)은 입원을, 한화생명 간편가입형(1년)은 "
                                "입원과 수술을 고지 대상으로 합니다. 5년 이내 중대질병 고지항목의 질병 수는 우체국 6개, 한화생명 "
                                "7개입니다(한화생명만 고지 대상으로 하는 질병: 사병).")
    assert after[S1]["문장"].endswith("질병 수는 우체국 6개, 삼성화재 5개입니다(우체국만 고지 대상으로 하는 질병: 마병).")
    assert after[H1]["값"]["상대만질병"] == "사병" and "우리만질병" not in after[H1]["값"]
    assert after[H1]["차이항목"] == ["입원·수술 고지 범위", "중대질병 고지항목"]
    # 목록이 한쪽이라도 비면 지금 문장 그대로다
    half = g3_of(scoped(lists={E1: OURS, S1: SAMSUNG_LIST}))
    assert half[H1]["문장"] == before[H1]["문장"] and half[S1]["문장"] != before[S1]["문장"]
    # 양쪽 모두 한쪽만 묻는 질병이 있으면 둘 다 적는다(질병 수가 같아도 이름이 다르면 중대질병 질문이 다르다)
    both = g3_of(scoped(lists={E1: OURS, S1: "가병, 나병, 다병, 라병, 바병, 아병"},
                        **{S1: {"고지중대질병수": 6, "고지수술포함여부": False}}))
    assert both[S1]["문장"] == ("5년 이내 중대질병 고지항목의 질병 수는 우체국 1종(간편가입315) 6개, 삼성화재 7종(간편315) 6개입니다"
                               "(우체국만 고지 대상으로 하는 질병: 마병; 삼성화재만 고지 대상으로 하는 질병: 아병).")
    assert both[S1]["틀"] == "G3_질병수_목록" and half[S1]["틀"] == "G3_목록"


def test_g3_counts_the_same_disease_written_differently_once(data):
    """표기만 다른 같은 질병(간경화와 간경화증, 뇌졸중과 뇌졸중증)은 한쪽만 고지 대상으로 하는 질병이 아니다."""
    ours = "암, 협심증, 심근경색, 심장판막증, 간경화증, 뇌졸중증"
    like_us = {"고지수술포함여부": False, "고지중대질병수": 6}
    # 표기만 다르면 중대질병 고지항목의 차이가 없어 G3이 없다
    same = scoped(lists={E1: ours, S1: "암, 협심증, 심근경색, 뇌졸중, 간경화, 심장판막증"}, **{S1: like_us})
    assert S1 not in g3_of(same) and S.scope_diff(same, E1, S1) is None
    # 다른 질병이 있으면 그 질병만 적고, 적는 이름은 그 회사의 표기 그대로다. 질병 수는 정규화한 수와 같다
    out = g3_of(scoped(lists={E1: ours, S1: "암, 간경화, 협심증, 심근경색, 뇌졸중"}, **{S1: {**like_us, "고지중대질병수": 5}}))
    assert out[S1]["문장"].endswith("6개, 삼성화재 7종(간편315) 5개입니다(우체국만 고지 대상으로 하는 질병: 심장판막증).")
    assert out[S1]["값"]["상대질병목록"] == "암, 간경화, 협심증, 심근경색, 뇌졸중" and "상대만질병" not in out[S1]["값"]
    raw = g3_of(scoped(lists={E1: "암, 협심증, 심근경색, 심장판막증, 가병, 뇌졸중증", S1: "암, 협심증, 심근경색, 심장판막증, 간경화, 뇌졸중"},
                       **{S1: like_us}))
    assert raw[S1]["문장"].endswith("(우체국만 고지 대상으로 하는 질병: 가병; 삼성화재만 고지 대상으로 하는 질병: 간경화).")
    # 고지중대질병수가 비면 이름을 센다. 표기만 다른 이름이 한 목록에 함께 있으면 하나로 센다
    assert S.disease_count({"고지중대질병수": None, "고지중대질병목록": "간경화, 간경화증, 암"}) == 2
    assert S.disease_count({"고지중대질병수": None, "고지중대질병목록": None}) is None


def test_g3_wider_disease_name_covers_the_narrow_one(data):
    """타사의 특정뇌혈관질환은 뇌졸중을 포함하므로 뇌졸중증을 우체국만 고지 대상으로 하는 질병으로 적지 않는다(반대쪽도 같다). 특정뇌혈관질환도
    타사만의 질병으로 적지 않고 더 넓게 고지 대상으로 하는 질병으로 따로 적는다. 질병 수는 그 회사 고지항목의 수 그대로다."""
    ours = "암, 협심증, 심근경색, 심장판막증, 간경화증, 뇌졸중증"
    wide = "암, 협심증, 심근경색, 간경화증, 심장판막증, 특정뇌혈관질환"
    like_us = {"고지수술포함여부": False, "고지중대질병수": 6}
    out = g3_of(scoped(lists={E1: ours, S1: wide}, **{S1: like_us}))[S1]
    assert out["문장"] == ("5년 이내 중대질병 고지항목의 질병 수는 우체국 1종(간편가입315) 6개, 삼성화재 7종(간편315) 6개입니다"
                         "(삼성화재가 뇌졸중증을 포함해 더 넓게 고지 대상으로 하는 질병: 특정뇌혈관질환).")
    assert out["값"]["상대넓은질병"] == "특정뇌혈관질환" and not {"우리만질병", "상대만질병", "우리넓은질병"} & set(out["값"])
    assert out["차이항목"] == ["중대질병 고지항목"]
    more = g3_of(scoped(lists={E1: ours, S1: wide + ", 투석중인 만성신장질환"}, **{S1: {**like_us, "고지중대질병수": 7}}))[S1]
    assert more["문장"].endswith("7개입니다(삼성화재만 고지 대상으로 하는 질병: 투석중인 만성신장질환; 삼성화재가 뇌졸중증을 포함해 더 넓게 "
                               "고지 대상으로 하는 질병: 특정뇌혈관질환).")
    back = g3_of(scoped(lists={E1: wide, S1: ours}, **{S1: like_us}))[S1]
    assert back["문장"].endswith("(우체국이 뇌졸중증을 포함해 더 넓게 고지 대상으로 하는 질병: 특정뇌혈관질환).")
    # 다른 쪽이 뇌졸중을 고지 대상으로 하지 않으면 그 회사만의 질병이다
    alone = g3_of(scoped(lists={E1: "암, 협심증, 심근경색, 심장판막증, 간경화증, 가병", S1: wide}, **{S1: like_us}))[S1]
    assert alone["문장"].endswith("(우체국만 고지 대상으로 하는 질병: 가병; 삼성화재만 고지 대상으로 하는 질병: 특정뇌혈관질환).")


def test_g3_adds_the_recent_opinion_scope(data):
    out = g3_of(scoped(lists=ALL_LISTS, opinions=ALL_OPINIONS))
    assert out[H1]["문장"].endswith(
        "(한화생명만 고지 대상으로 하는 질병: 사병). 최근 3개월 이내 필요소견 항목에서 우체국은 진단서나 소견서 같은 서면에 "
        "적힌 소견을, 한화생명은 진료기록부에 적고 설명하거나 권유한 소견까지 고지 대상으로 합니다.")
    assert out[H1]["차이항목"] == ["입원·수술 고지 범위", "중대질병 고지항목", "필요소견 항목"]
    assert out[H1]["카드답"] == out[H1]["문장"]
    # 범위가 같으면 적지 않는다
    same = g3_of(scoped(opinions={E1: "서면", H1: "서면", S1: "서면"}))
    assert "필요소견 항목" not in same[H1]["문장"] and "필요소견 항목" not in same[S1]["문장"]


def test_g3_appears_when_only_the_opinion_scope_differs(data):
    # 삼성화재 7종을 우체국과 같은 질문(입원만, 질병 6개, 같은 목록)으로 고치고 소견 범위만 다르게 둔다
    like_us = {"고지수술포함여부": False, "고지중대질병수": 6}
    d = scoped(lists={E1: OURS, S1: OURS}, opinions={E1: "서면", S1: "서면과 진료기록부"}, **{S1: like_us})
    out = g3_of(d)
    assert out[S1]["문장"] == ("최근 3개월 이내 필요소견 항목에서 우체국은 진단서나 소견서 같은 서면에 적힌 소견을, "
                              "삼성화재는 진료기록부에 적고 설명하거나 권유한 소견까지 고지 대상으로 합니다.")
    assert out[S1]["포인트ID"] == S.point_id("G3", E1, None, S1) and out[S1]["차이항목"] == ["필요소견 항목"]
    assert out[S1]["분류"] == S.GATE_DIFF and out[S1]["원문대조"]
    # 소견 범위도 같으면 그 짝의 G3은 없다
    assert S1 not in g3_of(scoped(lists={E1: OURS, S1: OURS}, opinions={E1: "서면", S1: "서면"}, **{S1: like_us}))
    # 브리핑 (다)는 이 짝도 고지 질문 범위가 다른 상대로 센다
    line = S.briefing(d, E1, P(age=30), None, REL)[2]
    assert line["값"]["관문차이수"] == 2 and line["값"]["관문차이상대"] == ["한화생명", "삼성화재"]
    # 그 회사의 기관코드(정렬). 화면이 고른 비교 범위로 다시 셀 때 이 목록과 범위의 교집합 크기만 센다
    assert line["값"]["관문차이상대코드"] == ["HANWHALIFE", "SAMSUNGFIRE"]
    assert len(line["값"]["구조다름회사코드"]) == line["값"]["구조다름회사수"]


def test_scope_sentences_pass_the_forbidden_word_check():
    for tid in ("G3_목록", "G3_질병수_목록", "G3_한쪽질병", "G3_소견", "가_관문만", "가_관문만_같은유형", "가_나이자료없음",
                "가_닫힘_일부", "가_모두닫힘", "가_모름", "라_보유_상대", "라_보유_없음_상대", "마_검토후", "마_없음_검토후"):
        assert S.forbidden_in(S._SLOT.sub(" ", S.TEMPLATES[tid])) == [], tid
    assert all(S.forbidden_in(t) == [] for t in S.OPINION_TEXT.values())
    d = scoped(lists=ALL_LISTS, opinions=ALL_OPINIONS)
    out = S.export(d, None, REL)
    assert forbidden_hits(d, out) == []


def test_general_variant_is_always_review_and_adds_no_map_boundary():
    # 일반심사 종형은 이력과 무관하게 심사로 확인이다. 지도 행의 경계에 5년을 더하지 않는다
    d = Data(Book(skip=(E5,)).t)                     # 간편 기간 질문이 모두 1년
    assert S.since_cuts(d) == [0.25, 1]
    assert [r["이름"] for r in S.map_rows(d)] == ["입원 3개월~1년 전", "입원 1년 초과 또는 없음",
                                                   "수술만 3개월~1년 전", "수술만 1년 초과 또는 없음"]
    for since in (None, 0.25, 1, 5, 20):
        assert S.variant_gate(d, EG, P(age=30, since=since))["상태"] == S.REVIEW
        assert S.variant_gate(d, EG, P(age=70, since=since))["상태"] == S.CLOSED          # 나이로 닫힘은 그대로
    assert not hasattr(S, "GENERAL_CLEAR_YEARS")


def test_general_note_and_rep_need_a_matching_age(data, analysis):
    # 66~80세: 우리 간편은 고지 질문에 걸리고 4종(15~65세)은 나이로 닫혀 일반심사로 확인할 수 없다(보조 줄, 대표 없음)
    out = S.cell(data, P(age=70, since=0.25), analysis, REL)
    assert (out["라벨"], out["보조"], out["대표"]) == ("간편 모두 닫힘", "", None)
    # 우리 대표가 간편이면 상대의 일반심사 종형은 대표 후보가 아니다. 우리 대표가 일반심사이면 상대도 일반심사로 견준다
    ctx = S._Ctx(data, analysis, REL)
    g = S.gate(data, P(age=30, since=0.25, surgery_only=True))
    assert S.peer_reps(ctx, g, E5) == {}
    g = S.gate(data, P(age=30, since=0.25))
    assert S.our_rep(data, g["회사"]["EPOST"]) == EG
    assert S.peer_reps(ctx, g, EG) == {"HANWHALIFE": HG, "SAMSUNGFIRE": SB}     # 삼성화재 9종은 나이 자료가 없어도 견준다


def test_briefing_first_line_names_a_gate_only_type_we_also_sell():
    # 한화생명 관문전용 종형이 우리 3종과 같은 기간(5년)이면 "우체국에 없는 고지 유형"이라고 적지 않는다
    five = ("HANWHALIFE_H5_bbbbbb", "HANWHALIFE", "간편가입형(5년입원)", "간편심사", "3.5.5", (3, 5, 5, False, 7), "비갱신", UNPAID,
            "2026-10-01", [(15, 80)])
    b = Book(extra=[five])
    next(v for v in b.t["sys_상품종형"] if v["종형ID"] == five[0])["비교역할구분"] = S.GATE_ROLE
    b.t["sys_특약"] = [r for r in b.t["sys_특약"] if r["특약ID"] != f"{five[0]}_T"]
    fill(b)
    d = Data(b.t)
    line = S.briefing(d, E1, P(age=30), None, REL)[0]
    assert line["값"]["관문만종형"] == ["한화생명 간편가입형(5년입원)"] and "가_관문만_같은유형" in line["틀"]
    assert "가입 가능한 타사 상품은 담보를 수집하지 않은 종형(한화생명 간편가입형(5년입원))뿐이고" in line["문장"]
    assert "우체국에 없는 간편심사 유형" not in line["문장"]


def test_no_age_companies_and_product_names():
    d = Data(Book().t)
    assert S.no_age_companies(d) == ["삼성화재"] and S.no_age_companies(d, "비갱신") == ["삼성화재"]
    assert S.no_age_orgs(d) == ["SAMSUNGFIRE"]
    # 브리핑 (가)는 이름과 함께 기관코드(정렬)를 싣는다. 화면이 고른 비교 범위로 거를 때 쓴다
    first = S.briefing(d, E1, P(age=30), None, REL)[0]["값"]
    assert first["나이자료없음회사"] == ["삼성화재"] and first["나이자료없음회사코드"] == ["SAMSUNGFIRE"]
    b = Book()
    b.t["sys_가입조건"].append(row("sys_가입조건", 조건행ID="S_C", 종형ID=S1, 보험기간구분="20년", 납입기간구분="20년",
                                최저가입나이=20, 최고가입나이=80, 구간최대가입금액만원=3000))
    assert S.no_age_companies(Data(b.t)) == []                      # 한 종형이라도 가입나이 자료가 있으면 빼지 않는다
    b = Book()
    for v in b.t["sys_상품종형"]:
        if v["기관코드"] == "EPOST":
            v["공시상품명"] = f"시험간편건강보험 2606 {v['종형명']}"
    e = Data(b.t)
    assert S.product_names(e, [E1, E5, EG]) == (
        f"시험간편건강보험 2606 1종(간편가입315), {S.josa('3종(간편가입355)', '과')} 4종(일반가입)")
    assert S.product_names(e, [H1]) == "시험건강보험"                 # 공시상품명이 종형명으로 끝나지 않으면 그대로


def test_export_carries_fixed_notes(data, analysis):
    out = S.export(data, analysis, REL)
    notes = out["주석"]
    assert [x["열쇠"] for x in notes] == ["지도전제", "간편청약제한", "수술만행", "일반심사"]
    assert all(x["글"] and x["출처"] and set(x["탭"]) <= set(S.TABS) for x in notes)
    assert all(S.forbidden_in(x["글"]) == [] for x in notes)
    by = {x["열쇠"]: x for x in notes}
    assert "사업방법서" in by["간편청약제한"]["출처"] and "직전 3개월" in by["간편청약제한"]["글"]
    assert by["일반심사"]["글"] == "일반심사 종형은 이력과 관계없이 인수심사로 결정합니다."
    # 주석의 탭은 탭 값(화면 코드가 탭 이름 글자로 주석을 고른다) 그대로이고, 글과 출처는 화면 이름으로 적는다
    assert by["간편청약제한"]["탭"] == [S.TAB_MARKET, S.TAB_GATE] == ["고객군과 시장", "가입 관문"]
    assert by["지도전제"]["출처"] == "인수기준 산출 규칙(영업 인사이트 흐름 설계안)"
    assert by["수술만행"]["글"] == "'통원수술' 행은 입원 없이 받은 수술이며, 입원을 동반한 수술은 입원 행으로 분류합니다."
    json.dumps(notes, ensure_ascii=False)


# ---------- 문장 틀 다듬기(문장 검토 반영) ----------
def test_q2_card_answer_keeps_the_narrower_cover(pts):
    # 좁은 담보만 가진 Q2는 카드 답에도 "이보다 좁은 … 만 있습니다"를 붙인다(전에는 card_tail을 넘기지 않아 카드 답에서 빠졌다)
    wide = by_sid(pts, "STD_CM_WIDE")
    narrow = S.render("Q2_좁은", {"우리종형": "1종(간편가입315)", "좁은담보": ["좁은 입원"]})
    assert wide["문장"].endswith(narrow) and wide["카드답"].endswith(narrow)
    assert "좁은 입원" in wide["카드답"]
    # 좁은 담보가 없으면 붙이지 않는다
    gap = by_sid(pts, "STD_CA_GAP")
    assert "좁은" not in gap["카드답"] and "좁은" not in gap["문장"]


def test_connective_joins_clauses():
    assert S._connective("면책기간이 90일입니다") == "면책기간이 90일이고"
    assert S._connective("감액기간이 없습니다.") == "감액기간이 없고"
    assert S._connective("가입 후 1년까지 보험금의 50%를 지급합니다") == "가입 후 1년까지 보험금의 50%를 지급하고"
    assert S._connective("가입 가능 여부 미확인 타사로 셉니다.") == "가입 가능 여부 미확인 타사로 세고"
    assert S._connective("13건을 비교했습니다.") == "13건을 비교했고"
    assert S._connect(["가는 1입니다.", "나는 없습니다.", "다는 2입니다."]) == "가는 1이고, 나는 없고, 다는 2입니다."
    with pytest.raises(ValueError):
        S._connective("끝이 다른 절")


def test_scope_sentence_is_split_into_short_sentences(pts):
    s = pts["범위"]
    assert s["문장"] == ("비교한 상품은 한화생명 시험건강보험 간편가입형(1년)(2026-10-01 기준)과 삼성화재 시험건강보험 "
                        "7종(간편315)(2026-07-01 기준)입니다. 갱신과 해약환급금 구조는 우체국이 갱신, 표준형이고 한화생명은 비갱신, "
                        f"{UNPAID}, 삼성화재는 갱신, {UNPAID}입니다. 타사별 공통 담보 7건을 모두 비교했습니다.")
    assert "/" not in s["문장"] and "구조 상이:" not in s["문장"]
    # 범위 머리말(화면의 표식)은 그대로다
    assert s["머리말"].startswith("비교 기준: 한화생명 시험건강보험 간편가입형(1년)(2026-10-01), ")
    # 구조가 같은 상대만 있으면 구조 문장을 뺀다
    b = Book()
    fill(b)
    for v in b.t["sys_상품종형"]:
        if v["종형ID"] in (H1, S1):
            v.update(갱신유형="갱신", 환급유형="표준형")
    same = S.points(Data(b.t), E1, P(age=30), None, REL)["범위"]["문장"]
    assert "구조" not in same and same.endswith("타사별 공통 담보 7건을 모두 비교했습니다.")


def test_pay_difference_names_what_differs():
    def caution_of(base_limit, peer_limit, s1_limit=None):
        b = Book()
        fill(b)
        b.t["hum_표준담보사전"].append(std("STD_CM_DAY", "공통보장", "시험 입원일당", "입원"))
        b.ben(E1, "STD_CM_DAY", limit=base_limit)
        b.ben(H1, "STD_CM_DAY", limit=peer_limit)
        if s1_limit:
            b.ben(S1, "STD_CM_DAY", limit=s1_limit)
        d = Data(b.t)
        r = S.points(d, E1, P(age=30), None, REL)
        return next(x for x in S.caution(d, E1, None, REL, pts=r) if x["종류"] == S.CAUTION_PAY)

    assert "지급 한도 일수가 달라" in caution_of("1일당 120일 한도", "1일당 180일 한도")["문장"]
    start = caution_of("4일 이상 입원시 1일당 120일 한도", "1일당 120일 한도")["문장"]
    assert start.startswith("시험 입원일당은 지급 시작일이 달라 우열을 판단하지 않았습니다.")
    # 시작일이 없는 쪽은 꼬리표 글 그대로 적고 첫날부터라고 적지 않는다
    assert "1일당(120일 한도)입니다." in start and "첫날" not in start
    both = caution_of("4일 이상 입원시 1일당 60일 한도", "1일당 90일 한도")["문장"]
    assert "지급 시작일과 한도 일수가 달라" in both
    # 상대가 여럿이면 다른 것을 모두 모은다(한화생명은 한도 일수만, 삼성화재는 시작일까지)
    many = caution_of("1일당 120일 한도", "1일당 180일 한도", "181일째부터 1일당 185일 한도")
    assert "지급 시작일과 한도 일수가 달라" in many["문장"] and many["상대종형ID"] == [H1, S1]
    # 1일당 밖의 꼬리표가 다르면 지급 형태로 적는다
    other = caution_of("수술 1회당", "연간 1회한")["문장"]
    assert "지급 형태가 달라 우열을 판단하지 않았습니다." in other


def test_condition_sentence_names_a_shared_waiting_period_first():
    # 면책 기간이 양쪽 모두 90일로 같고 감액만 다르면 면책을 앞에 적고, 감액은 동사 문장으로 적는다
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CA_W", "암보장", "면책 같은 암"))
    b.ben(E1, "STD_CA_W", wait=90, red=(12, 0.5))
    b.ben(H1, "STD_CA_W", wait=90)
    r = S.points(Data(b.t), E1, P(age=30), None, REL)
    q3 = by_sid(r, "STD_CA_W")
    assert q3["세부"] == "Q3" and q3["틀"] == "Q3_분석_면책같음"
    assert q3["문장"] == ("면책 같은 암의 면책기간은 두 상품 모두 90일입니다. 우체국 1종(간편가입315)은 가입 후 1년까지 보험금의 "
                         "50%를 지급하고, 한화생명 간편가입형(1년)은 감액기간이 없습니다. 1년이 지나면 둘 다 보험금 전액을 지급합니다.")
    assert q3["카드답"] == "맞습니다. " + q3["문장"]
    assert not any(w in q3["문장"] for w in ("지급이고", "감액 없음입니다"))          # 명사 조각 문장을 쓰지 않는다
    # 면책이 다르면 앞에 적지 않고 차이로 적는다
    b = Book()
    fill(b)
    b.t["hum_표준담보사전"].append(std("STD_CA_W", "암보장", "면책 다른 암"))
    b.ben(E1, "STD_CA_W", wait=90)
    b.ben(H1, "STD_CA_W")
    r = S.points(Data(b.t), E1, P(age=30), None, REL)
    q3 = by_sid(r, "STD_CA_W")
    assert q3["틀"] == "Q3_분석" and q3["문장"] == ("면책 다른 암은 우체국 1종(간편가입315)이 면책기간이 90일이고, "
                                                  "한화생명 간편가입형(1년)은 면책기간이 없습니다.")


def test_g2_adds_our_general_variant_only_when_the_age_fits(data, analysis):
    with_general = by_code(S.points(data, E1, P(age=17, since=1), analysis, REL), "G2")[0]
    assert with_general["문장"].endswith("우체국에서는 일반심사 종형(4종(일반가입), 15~65세)으로 인수심사를 받을 수 있습니다.")
    # 우체국 일반심사 종형이 없으면 덧붙이지 않는다
    d = Data(Book(skip=(EG,)).t)
    plain = by_code(S.points(d, E1, P(age=17, since=1), None, REL), "G2")[0]
    assert plain["문장"] == ("17세는 우체국 1종(간편가입315)의 가입나이(20~80세) 범위 밖입니다. "
                            "한화생명 간편가입형(1년)의 가입나이는 15~80세입니다.")


def test_question_text_for_the_g1_parenthesis(data):
    assert S.question_text(data.variants[E1]) == "1년 이내 입원"
    assert S.question_text(data.variants[H1]) == "1년 이내 입원과 수술"
    assert S.question_text({**data.variants[E1], "고지수술포함여부": None}) == "고지기간 1년"
    assert S.question_text({**data.variants[E1], "고지입원수술년수": 0}) == "입원·수술 고지항목 없음"
    assert S.question_text(data.variants[EG]) is None
    # 입원·수술 고지항목이 없는(0년) 우체국 종형의 G1은 "고지항목(입원·수술 고지항목 없음)에 해당하지 않습니다" 대신 전용 문장을 쓴다
    b = Book()
    fill(b)
    for v in b.t["sys_상품종형"]:
        if v["종형ID"] == E1:
            v["고지입원수술년수"] = 0
    g1 = by_code(S.points(Data(b.t), E1, P(age=30, since=0.25), None, REL), "G1")
    assert len(g1) == 1 and g1[0]["틀"] == "G1_분석_질문없음"
    assert "우체국 1종(간편가입315)은 입원·수술 고지항목이 없어 고지 대상에 해당하지 않습니다." in g1[0]["문장"]
    assert "고지항목(입원·수술 고지항목 없음)" not in g1[0]["문장"] + g1[0]["카드답"]
    assert "않으시면" in g1[0]["카드답"] and "우체국 1종(간편가입315)은 입원·수술 고지항목이 없어" in g1[0]["카드답"]


def test_reworded_sentences_pass_the_forbidden_word_check(data, analysis):
    for tid in ("G2_일반", "질문_기간", "질문_기간만", "A2_면책같음", "Q3_면책같음", "Q3_분석_면책같음", "절_면책", "절_면책없음",
                "절_감액", "절_감액없음", "절_감액_재해제외", "절_감액_재해포함", "절_감액_재해모름", "절_감액_소액암만", "절_감액_일부만",
                "단서_재해만", "단서_재해갱신", "단서_재해면책", "단서_세부보장", "단서_산정특례", "단서_간폐범위", "주의_범위", "라_보류_범위", "절_지급", "조건절_상대", "범위_상품", "범위_상품_관문", "범위_구조", "구조_상대",
                "범위_대기", "범위_쌍없음"):
        assert S.forbidden_in(S._SLOT.sub(" ", S.TEMPLATES[tid])) == [], tid
    assert all(S.forbidden_in(x) == [] for x in (S.PAY_DIFF_DAYS, S.PAY_DIFF_START, S.PAY_DIFF_BOTH, S.PAY_DIFF_FORM))
    # 지급 형태 꼬리표("최초 1회")는 자료 값이라 조건문에 들어도 포인트를 빼지 않는다
    assert S.render("절_지급", {"지급형태": "최초 1회"}) == "지급 형태가 최초 1회입니다"
    out = S.export(data, analysis, REL)
    assert forbidden_hits(data, out) == []
    # 브리핑은 줄마다 두 문장 이하다
    assert all(x["문장"].count(". ") <= 1 for b in out["기준별"].values() for x in b["브리핑"])


# ---------- 실제 사본 ----------
@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_real_snapshot_export_runs():
    data = load(SNAPSHOT)
    out = S.export(data)
    size = len(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    # 크기 기준은 두지 않는다. 600KB 상한은 내부에서 근거 없이 잡았던 값이고, 회사가 열아홉 곳으로 늘면 자료가 몇 배가 된다
    # (2026-11-23 사용자: 화면 크기 한도는 필요 없다). GitHub가 경고하는 파일 크기(50MB)만 넘지 않는지 본다. 지금 약 674KB
    assert size < 50_000_000, size
    assert forbidden_hits(data, out) == []
    assert quote_misses(out) == []
    # 일반심사 규칙을 바꿔도 지도 행의 경계는 그대로다(12행)
    assert S.since_cuts(data) == [0.25, 1, 2, 3, 4, 5] and all(len(m["행"]) == 12 for m in out["지도"].values())
    assert [x["열쇠"] for x in out["주석"]] == [x["열쇠"] for x in S.NOTES]
    for b in out["기준별"].values():
        assert [x["줄"] for x in b["브리핑"]] == ["가", "나", "다", "라", "마"] and all(x["문장"] for x in b["브리핑"])
        assert all(out["포인트"][p]["분류"] in S.CATEGORIES for p in b["포인트"])
        # 지급 형태 다름과 조건 우열이 같은 담보, 같은 상대에 함께 있으면 조건 문장에 지급 형태를 적지 않고 주의 문장이 그 포인트를 가리킨다
        for c in b["단정주의"]:
            if c["종류"] != S.CAUTION_PAY:
                continue
            for pid in c["같은상대조건포인트"]:
                assert S.PAY_ITEM not in out["포인트"][pid]["견준항목"] and "따로 적었습니다" in c["문장"]
    for key, m in out["지도"].items():
        for line in m["칸"]:
            for x in line:
                # 열림 라벨 칸에는 우리 간편 종형이 열려 있다(점검 결함 1)
                simple = [v for v in x["열린종형"].get("EPOST", []) if out["종형"][v]["심사"] == S.SIMPLE]
                assert (x["라벨"] in (S.LABELS[S.ONLY_OPEN], S.LABELS[S.BOTH_OPEN])) <= bool(simple)
                assert bool(simple) or x["닫힌사유"], (key, x)
                # 거르개 지도의 관문 포인트는 거르개 안의 상대와만 견준다(점검 결함 3)
                if m["갱신유형"]:
                    assert all(out["종형"][v]["갱신"] == m["갱신유형"] for p in x["관문포인트"]
                               for v in out["포인트"][p]["비교종형ID"])


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="사본 없음")
def test_real_snapshot_runs():
    data = load(SNAPSHOT)
    analysis = I.analyze(data)
    m = S.segment_map(data, "M", None, analysis)
    assert sum(m["집계"].values()) == len(m["행"]) * len(m["열"]) and len(m["행"]) >= 2
    vids = I.base_variants(data)[0]
    for b in analysis["기준"]:
        base = data.variants[b["종형ID"]]
        for p in b["맞붙는종형"]:
            peer = data.variants[p["종형ID"]]
            # 같은 등급에 갱신유형이 같은 후보가 있었으면 그 후보를 골랐다(후보는 보종이 같은 종형. screen.line_of)
            same = [v for v in vids if data.variants[v]["기관코드"] == peer["기관코드"]
                    and SC.line_of(data, v) == SC.line_of(data, b["종형ID"])
                    and C._uw_key(data.variants[v]) == C._uw_key(base) and data.variants[v].get("갱신유형") == base.get("갱신유형")]
            assert SC.line_of(data, p["종형ID"]) == SC.line_of(data, b["종형ID"]), (b["종형ID"], p["종형ID"])
            if same and C._uw_key(peer) == C._uw_key(base):
                assert peer.get("갱신유형") == base.get("갱신유형"), (b["종형ID"], p["종형ID"])
        r = S.points(data, b["종형ID"], S.Profile(age=50, sex="M", since=2), analysis)
        for x in r["포인트"]:
            # 관문전용 종형을 적은 관문 포인트는 머리말이 "인수기준만 수집:"으로 시작하거나 "담보 미수집"을 포함한다
            assert x["머리말"].startswith(("비교 기준: ", "인수기준만 수집: ")) and x["근거"] and x["문장"]
            assert not x.get("관문만수집") or "담보 미수집" in x["머리말"]
            assert all(e["급부ID"] is None or e["급부ID"] not in data.pending_benefit for e in x["근거"])
