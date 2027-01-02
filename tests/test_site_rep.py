"""대표 급부를 고르는 순서(site/rep.py, compare.pick_rep), 종별 수술비의 최고 종 금액, 금액 비교에서 빼는 담보.

순서와 시험 예는 표준담보 사전 확장안 6차 12.2절(local/backfill/dictionary_1202/확장안_v6.md, tools_v6/rep_test_v6.py)이다.
시험 예는 6차 행선지(이동 후보를 반영한 매핑)의 행이라 지금 스냅샷에는 그대로 없어서, 급부명, 특약명, 금액만 옮긴 작은 후보로 본다.
"""
from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path

import pytest

from postlife import std_notes
from postlife.site import amount_basis as AB
from postlife.site import compare as C
from postlife.site import insights as I
from postlife.site import orgs as site_orgs
from postlife.site import rep as REP
from postlife.site import same_benefit as SB
from postlife.site.model import Data, load
from test_site_same_benefit import AGE50, Book, P, V

ROOT = Path(__file__).resolve().parents[1]


def std(sid, name, kind):
    return {"표준담보ID": sid, "표준담보명": name, "급부유형": kind, "보장대분류": "공통보장", "보장중분류": "x"}


def cand(i, name, rider="특약", pay=None, base=None, val=None, role="주급부", limit=None, tid="T", ratio=False, wait=0):
    return {"i": i, "name": name, "rider": rider, "pay": pay, "base": base, "val": val, "role": role, "limit": limit,
            "tid": tid, "ratio": ratio, "wait": wait, "red": []}


# ---------- 6차 시험 예(rep_test_v6.py 의 여섯) ----------
def test_holiday_row_is_not_the_representative():
    """5차: 안전벨트 교통재해 사망은 평일 행(휴일은 범위 한정)."""
    s = std("STD_DT_INJURY_TRAFFIC", "교통재해 사망보험금", "사망")
    c = [cand(0, "휴일교통재해사망보험금", "주계약", 20000, 1000, 20000.0), cand(1, "평일교통재해사망보험금", "주계약", 10000, 1000, 10000.0)]
    assert C.pick_rep(c, s) == 1


def test_tertiary_hospital_row_is_not_the_representative():
    """5차: 뇌혈관질환 통원일당은 상급종합병원이 아닌 통원 행."""
    s = std("STD_BR_OUT", "뇌혈관질환 통원일당", "통원")
    c = [cand(0, "상급종합병원뇌혈관질환통원보험금(뇌혈관질환·상급종합병원)", "무배당 뇌질환클리닉특약N(비갱신형) 2609", 10, 1000, 10.0),
         cand(1, "뇌혈관질환통원보험금(뇌혈관질환)", "무배당 뇌질환클리닉특약N(비갱신형) 2609", 1, 1000, 1.0)]
    assert C.pick_rep(c, s) == 1
    assert REP.choose(c, s).flags == ()


def test_disease_row_first_when_amounts_differ_by_cause():
    """5차: 삼성생명 에크모는 질병 행(재해 2000, 질병 1000)."""
    s = std("STD_CM_TX_ECMO", "에크모 치료비", "치료")
    c = [cand(0, "재해통합치료비 보험금[재해 통합치료(주요치료)] 급여 부분체외순환치료 (보험연도 기준 각 연간1회한)",
              "재해통합치료비(1-5종수술보장형)특약U(Light)(갱신형,무배당)", 2000, 1000, 2000.0),
         cand(1, "질병통합치료비 보험금[질병 통합치료(주요치료)] 급여 부분체외순환치료",
              "질병통합치료비(1-5종수술보장형)특약U(Light)(갱신형,무배당)", 1000, 1000, 1000.0)]
    choice = REP.choose(c, s)
    assert choice.index == 1 and choice.by_cause


def test_disease_first_rule_applies_even_when_amounts_are_equal():
    """대표규칙 질병우선(정의 시드의 처치 담보): 금액이 같아도 질병 행이 대표다."""
    s = std("STD_CM_TX_ECMO", "에크모 치료비", "치료")
    assert REP.rule_of(s) == REP.RULE_DISEASE
    c = [cand(0, "재해 부분체외순환치료", "재해통합치료비특약", 1000, 1000, 1000.0),
         cand(1, "질병 부분체외순환치료", "질병통합치료비특약", 1000, 1000, 1000.0)]
    assert C.pick_rep(c, s) == 1
    # 기본 규칙 담보에서는 금액이 같으면 순서 2를 쓰지 않는다(이름 순서로 재해 행)
    assert C.pick_rep(c, std("STD_X", "어떤 치료비", "치료")) == 0


def test_late_start_day_is_a_limit():
    """6차(중간-2): 메리츠화재 질병 입원일당은 181일 이상 행이 아닌 1일 이상 행."""
    s = std("STD_CM_HOSP_DISEASE", "질병 입원일당", "입원")
    c = [cand(0, "질병입원일당(181일이상)(요양,정신,한방병원제외)(통합간편가입)",
              "질병입원일당(181일이상)(요양,정신,한방병원제외)(통합간편가입)", 100, 100, 100.0),
         cand(1, "질병입원일당(1일이상)(통합간편가입)", "질병입원일당(1일이상)(통합간편가입)", 100, 100, 100.0)]
    assert C.pick_rep(c, s) == 1
    assert REP.flags(c[0]["name"], c[0]["rider"], None, s)[0] == ["지급 시작일"]


def test_disease_group_name_is_not_severity():
    """6차(중간-2): 교보생명 4대중증생활습관병 특약 행을 정도 한정으로 보지 않는다."""
    s = std("STD_CV_SURG_STENT", "뇌·심장질환 스텐트삽입술·풍선혈관성형술 수술비", "수술")
    c = [cand(0, "관상동맥 스텐트삽입수술 보험금(급여)", "무배당 특정스텐트삽입수술특약(갱신형)", 100, 1000, 100.0),
         cand(1, "관상동맥성형 수술보험금", "무배당 4대중증생활습관병심장수술특약(갱신형)", 200, 1000, 200.0)]
    assert C.pick_rep(c, s) == 1
    assert REP.flags(c[1]["name"], c[1]["rider"], None, s) == ([], 0, 0.0)


def test_rider_hospital_name_does_not_limit_death_benefit():
    """6차(중간-2): 삼성생명 종합병원이상 특약의 재해사망은 병원 등급 한정이 아니다(사망 급부에는 특약명의 병원 표기를 적용하지 않음)."""
    s = std("STD_DT_INJURY", "상해사망보험금", "사망")
    c = [cand(0, "재해사망보험금", "주계약", 1000, 1000, 1000.0),
         cand(1, "재해사망보험금", "전액본인부담(비급여포함)암통합보장(연간복합치료최대3회,종합병원이상)", 6000, 6000, 6000.0)]
    assert C.pick_rep(c, s) == 1
    assert REP.flags(c[1]["name"], c[1]["rider"], None, s)[0] == []


# ---------- 6차 검토 낮음 지적의 수정 ----------
def test_treatment_name_with_severe_is_not_severity():
    """낮음-1: 현대해상 '특정중증치료(4종, 급여)'의 '중증'은 치료 이름이다."""
    s = std("STD_CV_TX_MAJOR", "뇌·심장질환 주요치료비", "치료")
    assert REP.flags("특정중증치료(4종, 급여)", "심뇌혈관질환주요치료비", None, s)[2] == 0.0
    assert REP.flags("특정중증치료(4종, 급여)", "심뇌혈관질환주요치료비", None, s)[1] == 0
    # 담보 이름에 '중증'이 있으면 모든 행이 같은 조건이라 보지 않는다
    assert REP.flags("중증치매진단비", "치매보장특약", None, std("STD_DM_DX_SEVERE", "중증치매 진단비", "진단"))[1] == 0
    assert REP.flags("당뇨병진단(중증)", "당뇨특약", None, std("STD_SD_DX_DIABETES", "당뇨병 진단비", "진단"))[1] == 2


def test_hospital_in_surgery_form_name_limits_surgery_only():
    """낮음-2: '상급종합병원수술보장형' 특약의 수술 급부는 병원 등급 한정, 같은 특약의 검사 급부는 아니다."""
    rider = "질병통합치료비(상급종합병원수술보장형)특약U(Light)(갱신형,무배당)"
    assert "병원 등급" in REP.flags("질병통합치료비 보험금", rider, None, std("STD_CM_SURG_DISEASE", "질병 수술비", "수술"))[0]
    assert REP.flags("급여 골밀도 검사", rider, None, std("STD_CM_EXAM_BMD", "골밀도 검사비", "검사"))[0] == []


def test_small_cancer_scope_names():
    """낮음-3: 제자리암, 경계성종양, 대장점막내암만 주는 행도 범위 한정이다(일반 암 담보에서)."""
    s = std("STD_CA_OUT", "암 통원일당", "통원")
    assert "범위" in REP.flags("제자리암, 경계성종양, 대장점막내암 직접치료통원", "암직접치료통원특약", None, s)[0]
    assert "범위" not in REP.flags("암직접치료통원(기타피부암, 대장점막내암 제외)", "암통원특약", None, s)[0]
    # 담보 자체가 소액암 범위이면 보지 않는다
    assert REP.flags("갑상선암 수술", "암수술특약", None, std("STD_CA_DX_THYROID", "갑상선암 수술비", "수술"))[0] == []
    # 소액암, 유사암을 한데 묶은 담보에서는 그 일부만 주는 행이 범위 한정이다(2026-12-29 2차 보완 H4)
    small = std("STD_CA_SURG_SMALL", "소액암·유사암 수술비", "수술")
    assert REP.flags("갑상선암 수술", "암수술특약", None, small)[0] == ["범위"]
    assert REP.flags("기타피부암 및 갑상선암 수술", "암수술특약", None, small)[0] == []


def test_top_grade_row_even_when_amounts_are_equal():
    """낮음-4: KB라이프 1~5종수술(분리형)처럼 다섯 종 행의 금액이 같아도 최고 종 행이 대표다."""
    s = std("STD_CM_SURG_GRADE", "종별 수술비(최고 종 기준)", "수술")
    c = [cand(i, f"1~5종수술(분리형)특약({i + 1}종)", "1~5종수술(분리형)특약", 100, 100, 1000.0, ratio=True) for i in range(5)]
    choice = REP.choose(c, s)
    assert choice.index == 4 and choice.grade == REP.GRADED and choice.factor == 1.0
    # 금액이 없어도(차등지급) 최고 종 행이 대표이고, 그 칸은 최고 종 금액을 알 수 없다
    d = [cand(i, f"질병수술Ⅳ(1-5종)(수술회당지급)({i + 1}종)", "질병수술Ⅳ(1-5종)(수술회당지급)") for i in range(5)]
    choice = REP.choose(d, s)
    assert choice.index == 4 and choice.grade == REP.TOP_UNKNOWN


def test_grade_number_does_not_beat_a_bigger_fixed_amount():
    """종 숫자는 같은 종별 묶음 안에서만 본다. 금액을 모를 때 정액 행보다 종별 행을 앞세우지 않는다(기준지급금액으로 견준다)."""
    s = std("STD_CM_SURG_SPINE", "척추질환 수술비", "수술")
    c = [cand(0, "척추질환관혈수술자금(척추질환·관혈수술)", "근골격계다빈도수술보장특약", 500, 500),
         cand(1, "척추질환수술자금(1종)", "척추질환(1-5종)수술특약", 2, 10),
         cand(2, "척추질환수술자금(3~5종)", "척추질환(1-5종)수술특약", 10, 10)]
    choice = REP.choose(c, s)
    assert choice.index == 0 and choice.grade is None
    # 묶음 안에서는 '(3~5종)' 행이 최고 종이다(1종 행과 같은 묶음)
    assert REP.grade_of(c[1]["name"], "T").family == REP.grade_of(c[2]["name"], "T").family


# ---------- 검증 지적의 수정과 더한 규칙(2026-12-02) ----------
def test_mixed_rate_and_amount_rows_compare_by_rate():
    """비율 행과 금액 행이 섞인 칸은 금액 행도 지급률(기준지급금액 ÷ 기준가입금액 × 100)로 환산해 지급률끼리 견준다(교보생명
    스텐트삽입수술비 구조: 특정스텐트삽입수술특약LH 의 100% 비율 행, 4대중증생활습관병 특약의 200/1,000 = 20% 금액 행. 가입 한도 자료가
    없어 환산 금액은 비어 있음). 지급률 숫자 100과 금액 200만 원을 같은 숫자로 견주지 않는다."""
    s = std("STD_CV_SURG_STENT", "뇌·심장질환 스텐트삽입술·풍선혈관성형술 수술비", "수술")
    c = [cand(0, "관상동맥 스텐트삽입수술 보험금(급여)", "무배당 특정스텐트삽입수술특약LH(무해약환급금형)", 100, 100, role="대등복합",
              ratio=True, tid="A"),
         cand(1, "관상동맥성형 수술보험금", "무배당 4대중증생활습관병심장수술특약(갱신형)", 200, 1000, role="대등복합", tid="B"),
         cand(2, "관상동맥 스텐트삽입수술 보험금(급여)", "무배당 특정스텐트삽입수술특약(갱신형)", 100, 1000, role="대등복합", tid="C")]
    assert C.pick_rep(c, s) == 0
    # 금액 행의 지급률이 더 크면 금액 행이 앞(1,500/1,000 = 150%)
    c2 = c + [cand(3, "관상동맥성형 수술보험금", "무배당 4대중증생활습관병심장수술특약(갱신형)", 1500, 1000, role="대등복합", tid="D")]
    assert C.pick_rep(c2, s) == 3
    # 지급률을 구할 수 없는 행(기준가입금액이 없음)은 기준지급금액이 커도 지급률을 구할 수 있는 행 뒤로 간다
    c3 = [cand(0, "가수술", "특약", 5000, None, role="대등복합"), cand(1, "나수술", "특약", 10, 100, ratio=True, role="대등복합")]
    assert C.pick_rep(c3, s) == 1
    # 지급률이 0인 행이라도 지급률을 구할 수 없는 행보다 앞이다
    c4 = [cand(0, "가수술", "특약", 5000, None, role="대등복합"), cand(1, "나수술", "특약", 0, 100, ratio=True, role="대등복합")]
    assert C.pick_rep(c4, s) == 1
    # 후보가 모두 금액 행이어도 지급률로 견준다(5차 보완 A1: 300/100 = 300%가 500/1,000 = 50%보다 앞. 4차까지는 기준지급금액으로 견주어
    # 500/1,000 이 앞이었다)
    assert C.pick_rep([cand(0, "가수술", "특약", 300, 100), cand(1, "나수술", "특약", 500, 1000)], s) == 0
    # 후보가 모두 비율 행이면 지금처럼 지급률로 견준다(100/100 = 100%가 150/300 = 50%보다 앞)
    d = [cand(0, "가수술", "특약", 150, 300, ratio=True), cand(1, "나수술", "특약", 100, 100, ratio=True)]
    assert C.pick_rep(d, s) == 1


def test_top_grade_amount_comes_from_the_highest_grade_row():
    """최고 종 금액은 묶음의 최고 종 행에서 읽는다. 최고 종 행의 금액이 비어 있으면 낮은 종에 금액이 있어도 알 수 없음이다."""
    s = std("STD_CM_SURG_GRADE", "종별 수술비(최고 종 기준)", "수술")
    # 5종 행의 금액이 비어 있고 1~4종 행에는 금액이 있음(행 차례를 섞어 둠)
    c = [cand(0, "수술자금(3종)", "수술특약", 300, 100, 300.0), cand(1, "수술자금(5종)", "수술특약"),
         cand(2, "수술자금(1종)", "수술특약", 100, 100, 100.0), cand(3, "수술자금(4종)", "수술특약", 400, 100, 400.0)]
    choice = REP.choose(c, s)
    assert choice.grade == REP.TOP_UNKNOWN and sorted(choice.unknown) == [0, 1, 2, 3]
    # 최고 종 행에만 금액이 있고 낮은 종 행은 비어 있으면 최고 종 금액을 안다
    d = [cand(0, "수술자금(1종)", "수술특약"), cand(1, "수술자금(5종)", "수술특약", 500, 100, 500.0),
         cand(2, "수술자금(2종)", "수술특약")]
    choice = REP.choose(d, s)
    assert choice.index == 1 and choice.grade == REP.GRADED and choice.unknown == []
    # 범위 행 둘('1~2종', '3~5종')의 묶음에서는 '3~5종' 행이 최고 종이다
    e = [cand(0, "수술자금(1~2종)", "수술특약", 100, 100, 100.0), cand(1, "수술자금(3~5종)", "수술특약")]
    assert REP.choose(e, s).grade == REP.TOP_UNKNOWN


def test_combined_cause_rider_is_not_injury():
    """'질병재해', '질병·재해', '질병 및 재해', '재해질병'처럼 함께 적은 이름은 원인을 가리지 않는다(재해로 보지 않음)."""
    for rider in ("전신마취(3시간이상) 질병재해통합수술보장특약(상급종합병원)", "질병·재해 수술특약", "질병 및 재해 수술특약",
                  "재해질병수술특약", "상해·질병 수술비"):
        assert REP.cause("수술자금", rider) == "미상", rider
    # 급부명에 질병과 재해를 함께 적은 행도 원인을 가리지 않는다(삼성생명 중환자실입원보험금(질병·재해) 구조. 특약명에는 원인 표기가 없음)
    for name in ("중환자실입원보험금(질병·재해)", "수술보험금(질병재해)", "입원급여금(재해 및 질병)", "입원보험금(질병 또는 재해)"):
        assert REP.cause(name, "중환자실보장특약") == "미상", name
    # 급부명에 원인이 따로 적혀 있으면 그것을 따른다
    assert REP.cause("수술자금(질병)", "질병재해통합수술특약") == "질병"
    assert REP.cause("재해수술자금", "질병·재해 수술특약") == "재해"
    assert REP.cause("재해수술자금", "수술특약") == "재해" and REP.cause("질병수술자금", "수술특약") == "질병"
    # 질병재해 특약 행이 재해 행으로 잡혀 원인별 금액이 다르다고 보지 않는다(한화생명 전신마취 수술비 구조. 5차 보완 A8 로 상급종합병원
    # 행이 종합병원 행 뒤로 가므로, 실제 자료처럼 같은 특약의 종합병원 행을 함께 두어 질병재해 특약 행이 대표인지 본다)
    s = std("STD_CM_SURG_ANESTHESIA", "전신마취 수술비", "수술")
    c = [cand(0, "종합병원 전신마취 6시간 이상 동반 수술자금", "재해통합치료보장특약(5천만원한도)", 500, 5000, 500.0),
         cand(1, "상급종합병원 전신마취 3시간 이상 동반 수술자금(10시간 이상)", "전신마취(3시간이상) 질병재해통합수술보장특약(상급종합병원)",
              1000, 1000, 1000.0),
         cand(2, "종합병원 전신마취 6시간 이상 동반 수술자금(질병)", "질병통합치료보장특약(7천만원한도)", 500, 7000, 500.0,
              role="대등복합"),
         cand(3, "종합병원 전신마취 3시간 이상 동반 수술자금(마취시간 10시간 이상)", "전신마취(3시간이상) 질병재해통합수술보장특약(종합병원)",
              1000, 1000, 1000.0)]
    choice = REP.choose(c, s)
    assert not choice.by_cause and choice.index == 3
    assert not REP.choose(c[:3], s).by_cause
    # 급부명에 질병과 재해를 함께 적은 행을 재해 행으로 보면 원인별 금액이 달라 보여 질병 행이 대표가 된다. 그렇게 보지 않는다
    s2 = std("STD_CM_ICU", "중환자실 입원일당", "입원")
    d = [cand(0, "중환자실입원보험금(질병·재해)", "중환자실보장특약", 300, 1000, 300.0),
         cand(1, "질병중환자실입원보험금", "질병중환자실특약", 100, 1000, 100.0, role="대등복합")]
    choice = REP.choose(d, s2)
    assert not choice.by_cause and choice.index == 0


def test_narrower_disease_name_is_a_scope_limit():
    """급부명에 담보 이름의 병명보다 좁은 병명만 있으면 범위 한정이다(우체국 뇌혈관질환 통원일당: 뇌출혈 통원 행이 아니라 뇌혈관질환 통원 행)."""
    s = std("STD_BR_OUT", "뇌혈관질환 통원일당", "통원")
    rider = "무배당 뇌질환클리닉특약N(비갱신형) 2609"
    c = [cand(0, "상급종합병원뇌혈관질환통원보험금(뇌혈관질환·상급종합병원)", rider, 10, 1000, 10.0),
         cand(1, "뇌출혈통원보험금(뇌출혈)", rider, 2, 1000, 2.0),
         cand(2, "뇌혈관질환통원보험금(뇌혈관질환)", rider, 1, 1000, 1.0)]
    choice = REP.choose(c, s)
    assert choice.index == 2 and choice.flags == ()
    assert REP.flags(c[1]["name"], rider, None, s)[0] == ["범위"]
    # 담보의 병명이 함께 있으면 한정이 아니다
    assert REP.flags("뇌혈관질환통원보험금(뇌졸중)", rider, None, s)[0] == []
    # 병명 포함 관계: 뇌졸중 ⊃ 뇌출혈, 뇌경색, 심장질환 ⊃ 허혈성심장질환 ⊃ 급성심근경색
    assert REP.flags("뇌경색진단", "특약", None, std("STD_BR_DX_STROKE", "뇌졸중 진단비", "진단"))[0] == ["범위"]
    assert REP.flags("허혈성심장질환통원", "특약", None, std("STD_HT_OUT", "심장질환 통원일당", "통원"))[0] == ["범위"]
    assert REP.flags("급성심근경색수술", "특약", None, std("STD_HT_SURG_IHD", "허혈성심장질환 수술비", "수술"))[0] == ["범위"]
    assert REP.flags("급성심근경색수술", "특약", None, std("STD_HT_SURG", "심장질환 수술비", "수술"))[0] == ["범위"]
    # 담보 이름에 그 좁은 병명이 있으면 보지 않는다
    assert REP.flags("뇌출혈진단", "특약", None, std("STD_BR_DX_ICH", "뇌출혈 진단비", "진단"))[0] == []
    assert REP.flags("뇌출혈수술", "특약", None, std("STD_X", "2대질병 수술비(뇌출혈, 급성심근경색증)", "수술"))[0] == []
    # 담보 이름의 '허혈성'은 허혈성심장질환으로 본다(허혈성심장질환 행은 한정이 아니고, 그보다 좁은 급성심근경색 행은 한정)
    thrombo = std("STD_HT_TX_THROMBOLYSIS", "심장질환 혈전용해치료비(허혈성, 특정심장질환 포함)", "치료")
    assert REP.flags("허혈성심장질환 혈전용해치료", "특약", None, thrombo)[0] == []
    assert REP.flags("급성심근경색 혈전용해치료", "특약", None, thrombo)[0] == ["범위"]
    # 담보 병명의 바로 아래 병명이 표에 있는 대로 모두 적혀 있으면 한정이 아니다(뇌졸중 담보의 '뇌출혈 및 뇌경색증' 진단 행)
    stroke = std("STD_BR_DX_STROKE", "뇌졸중 진단비", "진단")
    assert REP.flags("뇌출혈 및 뇌경색증 진단비", "특약", None, stroke)[0] == []
    assert REP.flags("뇌출혈 진단비", "특약", None, stroke)[0] == ["범위"]
    # 바로 아래 병명이 하나뿐인 관계(뇌혈관질환 ⊃ 뇌졸중)에서는 뇌졸중 행이 여전히 한정이다
    assert REP.flags("뇌졸중 통원", "특약", None, s)[0] == ["범위"]
    # 뇌와 심장을 함께 다루는 담보, 다른 병명 안의 '심장질환'은 보지 않는다
    assert REP.flags("급성심근경색 혈전제거술", "특약", None, std("STD_CV_TX_THROMBECTOMY", "뇌·심장질환 혈전제거술 치료비", "치료"))[0] == []
    # ('특정심장질환'은 2026-12-29 보완 G2 부터 담보 병명의 일부로 보고, 그 규칙을 끄면 병명으로 세지 않는다)
    with REP.before_revision_1229():
        assert REP.flags("특정심장질환수술", "특약", None, std("STD_HT_SURG", "심장질환 수술비", "수술"))[0] == []


def test_treatment_method_only_row_is_a_scope_limit():
    """세기조절 방사선치료만 주는 행은 방사선치료 전체를 다루는 담보에서 범위 한정이다(4차 의미 검토: 현대해상 항암방사선치료비의 대표가
    감액이 있는 세기조절 행으로 가 화면 판정이 바뀜). 담보 이름에 그 말이 있으면 보지 않는다."""
    s = std("STD_CA_TX_RADIO", "항암방사선치료비", "치료")
    c = [cand(0, "항암방사선(세기조절)치료(암(기타피부암,갑상선암제외))", "항암방사선(세기조절)치료", 100, 100, 100.0, tid="A"),
         cand(1, "항암방사선치료Ⅱ(암(유사암제외))", "항암방사선치료Ⅱ", 100, 100, 100.0, tid="B")]
    choice = REP.choose(c, s)
    assert choice.index == 1 and choice.flags == ()
    assert REP.flags(c[0]["name"], c[0]["rider"], None, s)[0] == ["범위"]
    assert REP.flags("항암방사선치료", "항암세기조절방사선치료비특약", None, s)[0] == ["범위"]          # 특약명에만 있어도 본다
    own = std("STD_CA_TX_IMRT", "항암 세기조절방사선치료비", "치료")
    assert REP.flags(c[0]["name"], c[0]["rider"], None, own)[0] == []                          # 담보 자체가 세기조절이면 한정이 아니다


def test_non_covered_only_row_is_a_scope_limit():
    """급부명이나 특약명에 '비급여'가 있어 비급여 치료만 주는 행은 범위 한정이다(대표는 지급 조건이 가장 넓은 특약)."""
    s = std("STD_CM_SURG_DISEASE", "질병 수술비", "수술")
    c = [cand(0, "질병 비급여 수술비", "질병 병원급별 수술비 특약", 100, 100, 100.0, ratio=True, tid="A"),
         cand(1, "질병 입원 수술비", "질병 입원∙통원 수술비Ⅱ", 100, 100, 100.0, ratio=True, tid="B")]
    choice = REP.choose(c, s)
    assert choice.index == 1 and choice.flags == ()
    assert REP.flags(c[0]["name"], c[0]["rider"], None, s)[0] == ["범위"]
    assert REP.flags("수술자금", "비급여 암주요치료특약", None, std("STD_CA_SURG", "암 수술비", "수술"))[0] == ["범위"]
    # 급여와 비급여를 모두 주는 표현은 한정이 아니다
    for text in ("암수술(비급여포함)", "급여·비급여 암수술", "급여/비급여 암수술", "급여 및 비급여 암수술"):
        assert REP.flags(text, "암특약", None, std("STD_CA_SURG", "암 수술비", "수술"))[0] == [], text
    # '전액본인부담(비급여포함)'은 비용의 일부만 본인이 부담하는 일반 급여 치료를 뺀 표현이라 비급여 전용과 같다(2026-12-29 2차 보완 H1)
    assert REP.flags("수술자금", "전액본인부담(비급여포함)암통합보장", None, std("STD_CA_SURG", "암 수술비", "수술"))[0] == ["범위"]
    # '비급여' 뒤 몇 글자 안에 '포함'이 오는 형태도 급여와 비급여를 모두 주는 표현이다
    multi = std("STD_CA_TX_MULTI", "암 복합치료비(연간 횟수 조건)", "치료")
    assert REP.flags("암주요치료(비급여1회이상포함)", "암주요치료특약", None, multi)[0] == []
    assert REP.flags("암주요치료(2회)", "[생활비]암주요치료(비급여1회이상포함)(연간주요치료2회및3회이상)", None, multi)[0] == []
    # 급부명을 먼저 본다: 급부명이 '급여'로 시작하거나 '(급여)' 표기가 있으면 특약명에 '비급여'가 있어도 한정이 아니다
    psma = std("STD_CA_EXAM_PSMA", "전립선암 PSMA PET 검사비", "검사")
    rider = "비급여집중암통합치료보장특약(8천만원한도)"
    assert REP.flags("급여특정PSMAPET검사(전립선암(전이포함))", rider, None, psma)[0] == []
    assert REP.flags("암재활치료(급여)", rider, None, std("STD_CA_TX_REHAB", "암 재활치료비", "치료"))[0] == []
    # 급부명에 '비급여'가 있으면 특약명과 상관없이 한정이고, 급부명에 급여, 비급여 표기가 없을 때만 특약명의 '비급여'를 본다
    assert REP.flags("비급여특정PSMAPET검사", "암검사특약", None, psma)[0] == ["범위"]
    assert REP.flags("암주요검사", "비급여암통합치료보장특약", None, std("STD_CA_EXAM", "암 검사비", "검사"))[0] == ["범위"]
    # '비급여집중' 특약은 급여 치료의 급부도 함께 있는 특약이라 이름만으로 비급여 전용으로 보지 않는다(2026-12-31 보완 K1. 그 전에는 범위 한정)
    assert REP.flags("암주요검사", rider, None, std("STD_CA_EXAM", "암 검사비", "검사"))[0] == []
    assert REP.flags("비급여암주요검사", rider, None, std("STD_CA_EXAM", "암 검사비", "검사"))[0] == ["범위"]
    with REP.before_revision_1231():
        assert REP.flags("암주요검사", rider, None, std("STD_CA_EXAM", "암 검사비", "검사"))[0] == ["범위"]
    # '입원급여금'의 '급여'는 급여 표기가 아니다
    assert REP.flags("암입원급여금", "비급여암입원특약", None, std("STD_CA_HOSP", "암 입원일당", "입원"))[0] == ["범위"]
    # 담보 이름에 '비급여'가 있으면 보지 않고, 사망 급부에는 특약명의 '비급여'를 적용하지 않는다
    assert REP.flags("비급여 수술", "특약", None, std("STD_X", "비급여 수술비", "수술"))[0] == []
    assert REP.flags("사망보험금", "비급여 암치료특약", None, std("STD_DT_DISEASE", "질병사망보험금", "사망"))[0] == []


def test_cancer_type_only_row_is_a_scope_limit():
    """3차 보완: 암 가운데 일부 암만 주는 행은 암 전체를 다루는 담보에서 범위 한정이다(메리츠화재 6AFLT 항암약물치료비, 삼성화재
    항암방사선·약물치료비(통합))."""
    chemo = std("STD_CA_TX_CHEMO", "항암약물치료비", "치료")
    rider26 = "26종 항암방사선및약물치료비(전이포함)(유사암제외)"
    c = [cand(0, "항암약물치료 간담췌암(전이포함)", rider26, 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(1, "항암약물치료 기타 호흡기 및 흉곽암(전이포함)", rider26, 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(2, "항암약물치료비(암(유사암제외))", "암진단및치료비Ⅱ", 100, 100, ratio=True, role="대등복합", tid="B")]
    choice = REP.choose(c, chemo)
    assert choice.index == 2 and choice.flags == ()
    # 암 종류별로 급부를 나눈 특약의 행은 이름에 암 종류 표현이 없어도(흉곽암) 한정이다
    assert REP.flags(c[1]["name"], rider26, None, chemo)[0] == ["범위"]
    both = std("STD_CA_TX_CHEMORADIO", "항암방사선·약물치료비(통합)", "치료")
    d = [cand(0, "[갱신형][간편]10대 주요암 항암방사선·약물 치료비(1년50%)", "[갱신형][간편]10대 주요암 항암방사선·약물 치료비(1년50%)",
              100, 100, ratio=True, tid="A"),
         cand(1, "[갱신형][간편]계속받는 항암방사선∙약물 치료비(연간1회한)(1년50%)(암)", "[갱신형][간편]계속받는 항암방사선∙약물 치료비",
              100, 100, ratio=True, tid="B")]
    assert C.pick_rep(d, both) == 1
    general = std("STD_CA_DX_GENERAL", "일반암 진단비", "진단")
    for name in ("특정소화기암 진단비", "4대특정암진단", "위암 진단비", "백혈병 진단비"):
        assert REP.flags(name, "암진단특약", None, general)[0] == ["범위"], name
    # 뒤에 '제외'나 '포함'이 붙으면 한정이 아니다
    for name in ("암 진단비(유사암 및 특정소액암 제외)", "암(10대주요암 제외) 진단비", "암(특정암 및 소액암포함)다빈치로봇수술보험금"):
        assert REP.flags(name, "암특약", None, general)[0] == [], name
    # 담보 이름에 암 종류를 정한 말이 있으면 보지 않는다(KB라이프 통합암 진단비의 T/NK세포림프종 행, N대 특정암 진단비의 위암 행)
    assert REP.flags("T/NK세포림프종 진단", "통합암(전이포함)진단특약", None,
                     std("STD_CA_DX_INTEGRATED", "통합암(전이 포함) 진단비", "진단"))[0] == []
    assert REP.flags("위암 진단", "특정암진단특약", None, std("STD_CA_DX_SPECIFIC", "N대 특정암 진단비", "진단"))[0] == []
    assert REP.flags("전립선암 PSMA PET 검사", "암검사특약", None, std("STD_CA_EXAM_PSMA", "전립선암 PSMA PET 검사비", "검사"))[0] == []
    # 암 담보가 아니면 보지 않는다
    assert REP.flags("위암 수술", "수술특약", None, std("STD_CM_SURG_DISEASE", "질병 수술비", "수술"))[0] == []
    # 소액암 계열 규칙은 그대로다
    assert REP.flags("유사암 진단비", "암진단특약", None, general)[0] == ["범위"]


def test_general_hospital_row_before_tertiary_hospital_row():
    """3차 보완: 병원 등급 한정 행끼리는 덜 좁은 행 먼저(삼성화재 뇌혈관질환 주요치료비: 상급종합병원 행이 아니라 같은 급부의 종합병원 행)."""
    s = std("STD_BR_TX_MAJOR", "뇌혈관질환 주요치료비", "치료")
    c = [cand(0, "[갱신형][간편]상급종합병원 뇌혈관질환 중환자실 입원지원금(연간1회한)(1년감액)",
              "[갱신형][간편]상급종합병원 뇌혈관∙허혈성심장질환 특정치료비Ⅲ(1년감액)", 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(1, "[갱신형][간편]종합병원 뇌혈관질환 중환자실 입원지원금(연간1회한)(1년감액)",
              "[갱신형][간편]종합병원 뇌혈관∙허혈성심장질환 특정치료비Ⅲ(1년감액)", 100, 100, ratio=True, role="대등복합", tid="B")]
    assert C.pick_rep(c, s) == 1
    assert REP.hospital_tier(c[0]["name"], c[0]["rider"], None, s) == 2
    assert REP.hospital_tier(c[1]["name"], c[1]["rider"], None, s) == 1
    assert REP.hospital_tier("상급병실(1인실)입원(종합병원이상) 보험금", "특약", None, s) == 1
    # 한정 없는 행이 있으면 그 행이 먼저다
    c2 = c + [cand(2, "뇌혈관질환 중환자실 입원지원금", "뇌혈관질환치료특약", 100, 100, ratio=True, role="대등복합", tid="C")]
    assert C.pick_rep(c2, s) == 2
    # 5차 보완(A8): 병원 등급만 다른 행(이름이 같은 행)이 없어도 종합병원 한정 행이 같은 (종형, 담보)에 있으면 상급종합병원 행을 뒤로 보낸다. 3차 보완은
    # 다른 급부의 종합병원 행뿐이면 보내지 않았다(메리츠화재 1인실 입원일당 구조: 종합병원 수술입원일당 행이 상급종합병원 입원일당 행을
    # 대신하지 않게). 실제 메리츠화재 자료에는 종합병원 질병입원일당(30일한도) 행이 있어 질병우선과 지급 일수 한도(A7)로 그 행이 대표다
    # (아래 test_real_snapshot_revision5_examples)
    one = std("STD_CM_HOSP_1P", "1인실 입원일당", "입원")
    d = [cand(0, "상급병실(1인실) 상급종합병원 일반상해입원일당(1일이상 10일한도)", "상급병실(1인실) 상급종합병원 일반상해입원일당", 100, 100,
              ratio=True, tid="A"),
         cand(1, "상급병실(1인실) 종합병원 일반상해수술입원일당(1일이상 10일한도)", "상급병실(1인실) 종합병원 일반상해수술입원일당", 100, 100,
              ratio=True, tid="B")]
    assert C.pick_rep(d, one) == 1
    d2 = d + [cand(2, "상급병실(1인실) 종합병원 질병입원일당(1일이상 30일한도)", "상급병실(1인실) 종합병원 질병입원일당", 100, 100,
                   ratio=True, tid="C")]
    assert C.pick_rep(d2, std("STD_CM_HOSP_PRIVATE", "1인실 입원일당", "입원")) == 2
    # 같은 칸에 병원 등급만 다른 행이 하나라도 있으면 상급종합병원 행은 모두 종합병원 행 뒤로 간다(한화생명 전신마취 수술비 구조: 같은
    # 급부의 다른 버전 상급종합병원 행이 남아 대표가 되지 않게)
    anes = std("STD_CM_SURG_ANESTHESIA", "전신마취 수술비", "수술")
    e = [cand(0, "상급종합병원 전신마취 3시간 이상 동반 수술자금(10시간 이상)", "전신마취 질병재해통합수술보장특약(상급종합병원)", 1000, 1000,
              tid="A"),
         cand(1, "상급종합병원 전신 마취 3시간 이상 동반 수술자금(마취시간 10시간 이상)", "전신마취 질병재해통합수술보장특약(상급종합병원)(갱신형)",
              1000, 1000, tid="B"),
         cand(2, "종합병원 전신마취 3시간 이상 동반 수술자금(마취시간 10시간 이상)", "전신마취 질병재해통합수술보장특약(종합병원)", 1000, 1000,
              tid="C")]
    assert C.pick_rep(e, anes) == 2


def test_cause_amounts_without_scaled_amount_use_rate_then_pay():
    """3차 보완: 환산 금액이 없으면(가입 한도 자료가 없는 회사) 지급률, 그것도 없으면 기준지급금액으로 원인별 금액을 견준다."""
    s = std("STD_X_TX", "어떤 치료비", "치료")
    # 지급률이 원인별로 다르다(재해 10/1,000 = 1%, 질병 10/2,000 = 0.5%): 질병 행 먼저
    c = [cand(0, "재해 치료자금", "재해통합치료보장특약", 10, 1000, role="대등복합"),
         cand(1, "질병 치료자금", "질병통합치료보장특약", 10, 2000, role="대등복합")]
    choice = REP.choose(c, s)
    assert choice.by_cause and choice.index == 1
    # 지급률이 같으면(1% 대 1%) 쓰지 않는다
    assert not REP.choose([cand(0, "재해 치료자금", "재해특약", 10, 1000), cand(1, "질병 치료자금", "질병특약", 20, 2000)], s).by_cause
    # 지급률을 구할 수 없으면 기준지급금액
    choice = REP.choose([cand(0, "재해 치료자금", "재해특약", 20, None), cand(1, "질병 치료자금", "질병특약", 10, None)], s)
    assert choice.by_cause and choice.index == 1
    # 환산 금액이 있으면 환산 금액으로 견준다(지급률이 달라도 환산 금액이 같으면 쓰지 않음)
    assert not REP.choose([cand(0, "재해 치료자금", "재해특약", 10, 1000, 100.0),
                           cand(1, "질병 치료자금", "질병특약", 10, 2000, 100.0)], s).by_cause
    # 질병과 재해를 함께 적은 행은 재해 행이 아니다(원인별 비교에 넣지 않음)
    assert not REP.choose([cand(0, "치료자금(질병 또는 재해)", "치료특약", 20, 1000), cand(1, "질병 치료자금", "질병특약", 10, 1000)], s).by_cause


# ---------- 4차 보완(2026-12-02) ----------
def test_injury_first_rule_for_suture():
    """대표규칙 재해우선(창상봉합술 치료비): 질병 행과 재해 행이 모두 있으면 금액과 관계없이 재해 행이 대표다(질병우선의 반대)."""
    s = std("STD_CM_TX_SUTURE", "창상봉합술 치료비", "치료")
    assert REP.rule_of(s) == REP.RULE_INJURY
    # 한화생명 구조: 금액(20만 원)은 같고 한도형 특약의 지급률만 다르다(재해 20/5,000, 질병 20/7,000). 기본 규칙이면 질병 행이 앞선다
    c = [cand(0, "급여 표재성 안면 및 경부 외 창상봉합술 치료자금(질병)", "질병통합치료보장특약(7천만원한도)", 20, 7000, role="대등복합"),
         cand(1, "급여 안면 및 경부 외 창상봉합술 수술자금(2종)", "재해통합치료보장특약(5천만원한도)", 20, 5000)]
    choice = REP.choose(c, s)
    assert choice.index == 1 and choice.by_cause
    assert C.pick_rep(c, std("STD_X", "어떤 치료비", "치료")) == 0
    # 질병 행의 금액이 더 커도 재해 행(삼성생명 구조는 재해 20, 질병 10 이지만 반대여도 같다)
    d = [cand(0, "질병통합치료비 보험금 급여 창상봉합술", "질병통합치료비특약", 30, 1000, role="대등복합"),
         cand(1, "재해통합치료비 보험금 급여 창상봉합술", "재해통합치료비특약", 20, 1000, role="대등복합")]
    assert C.pick_rep(d, s) == 1
    # 메리츠화재 구조: 금액과 조건이 같고 질병 행에만 감액이 있다(기본 규칙이면 감액이 있는 질병 행)
    e = [cand(0, "단순창상봉합술", "질병특정급여시술치료비", 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(1, "단순창상봉합술", "상해특정급여시술치료비", 100, 100, ratio=True, role="대등복합", tid="B")]
    e[0]["red"] = [[12, 0.5]]
    assert C.pick_rep(e, s) == 1 and C.pick_rep(e, std("STD_X", "어떤 치료비", "치료")) == 0
    # 원인을 가리지 않는 행만 있으면 쓰지 않는다
    assert not REP.choose([cand(0, "창상봉합술(질병·재해)", "특약", 10, 100), cand(1, "창상봉합술", "특약", 20, 100)], s).by_cause


def test_metastatic_cancer_only_row_is_a_cancer_type_limit():
    """전이암만 주는 행은 암 전체를 다루는 담보에서 범위 한정이다(현대해상 암 수술비의 '전이암수술'이 일반 암 행보다 앞서던 것)."""
    surg = std("STD_CA_SURG", "암 수술비", "수술")
    c = [cand(0, "전이암수술(간편맞춤고지)", "전이암수술(간편맞춤고지)", 100, 100, ratio=True, tid="A"),
         cand(1, "암수술(간편맞춤고지)(암(유사암 제외))", "암수술(간편맞춤고지)", 100, 100, ratio=True, role="대등복합", tid="B")]
    choice = REP.choose(c, surg)
    assert choice.index == 1 and choice.flags == ()
    for name in ("전이암직접치료입원일당(1-180일,요양병원제외)", "림프절전이암", "전이암 수술비Ⅱ(1년50%)"):
        assert REP.flags(name, "특약", None, std("STD_CA_HOSP", "암 입원일당", "입원"))[0] == ["범위"], name
    # 전이암을 포함한다는 표현은 한정이 아니다
    general = std("STD_CA_DX_GENERAL", "일반암 진단비", "진단")
    for name in ("암진단비(전이포함)", "원격전이포함 암진단비", "암 진단(전이 포함)"):
        assert REP.flags(name, "암진단특약", None, general)[0] == [], name
    # 담보 이름에 '전이암'이 있으면 보지 않는다(전이암 진단비의 '특정전이암' 행도 한정이 아니다)
    meta = std("STD_CA_DX_METASTATIC", "전이암 진단비", "진단")
    assert REP.flags("전이암진단비 림프절전이암", "암진단특약", None, meta)[0] == []
    assert REP.flags("전이암 및 특정암 진단비", "전이암 및 특정암 진단비", None, meta)[0] == []


def test_small_cancer_scope_looks_at_the_tail_of_each_name():
    """소액암 계열 표현마다 그 뒤에(괄호를 넘지 않고) '제외'나 '포함'이 오는지로 본다. 이름 어딘가에 '제외', '포함'이 있다고 한정이
    아닌 것으로 보지 않는다(메리츠화재 4기암 진단비의 '원격전이포함 … (유사암제외) … 특정소액암')."""
    stage4 = std("STD_CA_DX_STAGE4", "4기암 진단비", "진단")
    rider = "무배당 간편한 암진단비보장 특별약관"
    assert REP.flags("원격전이포함 4기 통합암진단비(유사암제외)(통합간편가입) 특정소액암", rider, None, stage4)[0] == ["범위"]
    assert REP.flags("원격전이포함 4기 기타피부암 및 갑상선암진단비", "원격전이포함 4기 기타피부암 및 갑상선암진단비", None,
                     stage4)[0] == ["범위"]
    hosp = std("STD_CA_HOSP", "암 입원일당", "입원")
    assert REP.flags("암직접치료입원일당(1-180일, 요양병원제외)(기타피부암, 갑상선암, 제자리암 및 경계성종양)", "암직접치료입원일당",
                     None, hosp)[0] == ["범위"]
    assert REP.flags("항암약물치료Ⅱ(감액및면책기간미적용)(유방암제외)(유사암)", "항암약물치료Ⅱ", None,
                     std("STD_CA_TX_CHEMO", "항암약물치료비", "치료"))[0] == ["범위"]
    # 그 표현 뒤에 '제외'나 '포함'이 오면 한정이 아니다
    for name in ("암직접치료입원일당(암(기타피부암 및 갑상선암 제외))", "암 진단비(유사암 및 특정소액암 제외)", "암수술(유사암포함)",
                 "기타피부암 및 갑상선암 제외(항암방사선치료)"):
        assert REP.flags(name, "암특약", None, hosp)[0] == [], name
    # 같은 괄호 안에 '암'이 따로 나열되면 암 전체와 함께 주는 표현이다(한화생명 표적항암약물허가치료자금)
    target = std("STD_CA_TX_TARGET", "표적항암약물허가치료비", "치료")
    assert REP.flags("표적항암약물허가치료자금(주사제)(암·기타피부암·갑상선암·1종)", "항암약물통합치료특약", None, target)[0] == []
    assert REP.flags("표적항암약물허가치료자금(주사제 외)(기타피부암 및 갑상선암)", "항암약물통합치료특약", None, target)[0] == ["범위"]
    # 급부명에 소액암 계열 표현이 없으면 특약명을 같은 방법으로 본다
    assert REP.flags("직접치료입원일당", "소액암입원특약", None, hosp)[0] == ["범위"]
    assert REP.flags("직접치료입원일당", "암입원특약(유사암 제외)", None, hosp)[0] == []
    # 대표: 메리츠화재 통합암 진단비 구조(특정소액암 행이 아니라 다른 부위 행)
    integ = std("STD_CA_DX_INTEGRATED", "통합암(전이 포함) 진단비", "진단")
    c = [cand(0, "특정소액암(전이포함)", "통합암진단비(전이포함)(유사암제외)", 100, 100, ratio=True, role="대등복합"),
         cand(1, "특정소화기암(전이포함)", "통합암진단비(전이포함)(유사암제외)", 100, 100, ratio=True, role="대등복합")]
    c[0]["red"] = [[12, 0.5]]
    assert C.pick_rep(c, integ) == 1


def test_small_cancer_names_are_not_matched_by_cancer_type():
    """암 종류 한정(CANCER_TYPE)은 소액암 계열 이름 안에서 맞지 않는다. 그래서 암 종류를 볼 때 소액암 계열 이름을 따로 떼지 않는다(4차
    보완에서 효과가 없는 떼기를 지움). 표현을 더할 때 이 단정이 깨지면 떼기를 되살린다."""
    for word in ("기타피부암", "갑상선암", "유사암", "소액암", "특정소액암", "제자리암", "경계성종양", "대장점막내암", "여성생식기제자리암"):
        assert REP.CANCER_TYPE.search(word) is None, word
        assert REP.SMALL.search(word), word


def test_step_up_row_goes_after_the_level_row():
    """체증형 행은 같은 칸에 체증형이 아닌 행이 있으면 이름 순서 앞에서 그 뒤로 간다(삼성화재 암 수술비, 간병인 사용 입원일당)."""
    surg = std("STD_CA_SURG", "암 수술비", "수술")
    c = [cand(0, "[갱신형][간편](체증형,수술시30%)암 수술비(유사암 포함)(1년50%)", "[갱신형][간편](체증형,수술시30%)암 수술비", 100, 100,
              ratio=True, tid="A"),
         cand(1, "[갱신형][간편]암 수술비 (유사암 제외)(1년50%)", "[갱신형][간편]암 수술비 (유사암 제외)(1년50%)", 100, 100,
              ratio=True, tid="B")]
    assert C.pick_rep(c, surg) == 1
    # 특약명에만 '체증형'이 있어도 같다
    d = [cand(0, "암 진단보험금", "무배당 암진단특약LH(체증형)", 1000, 1000), cand(1, "암 진단보험금", "무배당 암진단특약", 1000, 1000)]
    assert C.pick_rep(d, std("STD_CA_DX_GENERAL", "일반암 진단비", "진단")) == 1
    # 한정이 아니라서 금액이나 다른 조건이 앞서면 체증형 행이 대표가 된다(체증형만 다른 행끼리만 견준다)
    e = [cand(0, "(체증형)질병 입원 간병인 사용일당", "특약", 200, 100, ratio=True, tid="A"),
         cand(1, "질병 입원 간병인 사용일당", "특약", 100, 100, ratio=True, tid="B")]
    cg = std("STD_CM_HOSP_CAREGIVER", "간병인 사용 입원일당", "입원")
    assert C.pick_rep(e, cg) == 0 and REP.flags(e[0]["name"], "특약", None, cg)[0] == []
    # 담보 이름에 '체증'이 있으면 보지 않는다(이름 순서)
    assert C.pick_rep(c, std("STD_X", "체증형 암 수술비", "수술")) == 0


def test_hospital_pair_normalizes_combined_cause_names():
    """병원 등급만 다른 행을 찾을 때 '질병·재해'와 '질병 또는 재해'를 같은 표현으로 본다(한화생명 2~3인실 입원일당: 상급종합병원 행의
    '(질병·재해)'와 종합병원 행의 '(질병 또는 재해)')."""
    assert REP._without_hospital("상급종합병원 2-3인실 입원급여금(질병·재해)") == REP._without_hospital("종합병원 2-3인실 입원급여금(질병 또는 재해)")
    s = std("STD_CM_HOSP_2P3P", "2~3인실 입원일당", "입원")
    c = [cand(0, "상급종합병원 2-3인실 입원급여금(질병·재해)", "상급종합병원입원특약(2-3인실)(1-30일)", 1, 1, tid="A"),
         cand(1, "종합병원 2-3인실 입원급여금(질병 또는 재해)", "종합병원입원특약(2-3인실)(1-30일)", 1, 1, tid="B")]
    assert C.pick_rep(c, s) == 1


# ---------- 최고 종 금액(6차 검토 중간-2) ----------
SAMSUNG_8 = ("1회의 입원당 1회의 「수술 및 시술」 또는 1회의 통원당 1회의 「수술 및 시술」에 한하여 보장 / 1종, 2종, 5종 : 해당 "
             "세부보장의 가입금액의 100% 3종, 4종 : 해당 세부보장의 가입금액의 150% 6종 : 해당 세부보장의 가입금액의 200% 7종 : "
             "해당 세부보장의 가입금액의 300% 8종 : 해당 세부보장의 가입금액의 500% / 총 2개 세부보장으로 구성되어 있음")
SAMSUNG_5 = "단, 동시에 두 종류 이상의 수술을 받은 경우에는 그 수술 중 가장 높은 가입금액에 해당하는 한 종류의 수술에 대해서만 지급 / 총 5개 세부보장으로 구성되어 있음"


def test_top_grade_rate_from_the_limit_text():
    assert REP.grade_rates(SAMSUNG_8)[8] == 500.0 and REP.grade_rates(SAMSUNG_8)[3] == 150.0
    assert REP.grade_rates(SAMSUNG_5) == {}
    s = std("STD_CM_SURG_INJURY", "상해 수술비", "수술")
    c = [cand(0, "[갱신형][간편]상해 1~8종 수술비 (시술포함)", "[갱신형][간편]상해 1~8종 수술비 (시술포함)", 100, 100, 1000.0,
              limit=SAMSUNG_8, ratio=True, tid="A"),
         cand(1, "[갱신형][간편]상해 입원 수술비 (당일입원 제외)", "[갱신형][간편]상해 입원 수술비", 100, 100, 1000.0, ratio=True, tid="B")]
    choice = REP.choose(c, s)
    assert choice.index == 0 and choice.grade == REP.GRADED and choice.factor == 5.0


def test_whole_table_row_without_rates_is_unknown_and_blocks_the_fixed_row():
    """'1~5종 수술비'(총 5개 세부보장)는 최고 종 금액을 알 수 없다. 대표가 그 행이면 같은 항목의 정액 행으로 대신 비교하지 않는다."""
    s = std("STD_CM_SURG_INJURY", "상해 수술비", "수술")
    c = [cand(0, "[갱신형][간편]상해 1~5종 수술비", "[갱신형][간편]상해 1~5종 수술비", 100, 100, 1000.0, limit=SAMSUNG_5,
              ratio=True, tid="A"),
         cand(1, "상해수술비", "상해수술비", 100, 100, 1000.0, ratio=True, tid="B")]
    choice = REP.choose(c, s)
    assert choice.index == 0 and choice.grade == REP.TOP_UNKNOWN and choice.unknown == [0] and not choice.mixed
    # 수술이 아닌 담보에는 종 규칙을 쓰지 않는다
    assert REP.choose(c, std("STD_X", "어떤 치료비", "치료")).grade is None


def test_fixed_representative_is_kept_beside_an_unknown_grade_family():
    """2026-12-14 보완 C1: 대표가 정액 행이면 최고 종 금액을 알 수 없는 종별 묶음이 같은 항목에 있어도 그 정액으로 계산하고(grade 없음)
    mixed 로 알린다(현대해상, 메리츠화재 질병 수술비 구조: 정액 100% 행과 금액 없는 '(1-7종)' 행). 끄면 지금까지처럼 항목 전체를 뺀다."""
    s = std("STD_CM_SURG_DISEASE", "질병 수술비", "수술")
    c = [cand(0, "가나수술비(1-7종)[질병]", "가나수술비(1-7종)[질병]", tid="A"),
         cand(1, "가나질병수술비", "가나질병수술비", 100, 100, 1000.0, ratio=True, tid="B")]
    choice = REP.choose(c, s)
    assert choice.index == 1 and choice.grade is None and choice.mixed and choice.unknown == [0] and choice.factor == 1.0
    with REP.before_revision_1214():
        old = REP.choose(c, s)
    assert old.index == 1 and old.grade == REP.TOP_UNKNOWN and not old.mixed
    # 대표가 다른 종별 묶음의 행이면(최고 종 금액을 아는 묶음이어도) 지금처럼 뺀다(삼성화재 '1~8종'과 '1~5종'이 함께 있는 항목)
    d = [cand(0, "가나 1~5종 수술비", "가나 1~5종 수술비", 100, 100, 1000.0, limit=SAMSUNG_5, ratio=True, tid="A"),
         cand(1, "다라 1~8종 수술비", "다라 1~8종 수술비", 100, 100, 1000.0, limit=SAMSUNG_8, ratio=True, tid="B")]
    choice = REP.choose(d, s)
    assert choice.index == 1 and choice.grade == REP.TOP_UNKNOWN and not choice.mixed
    # 정액 행의 기준지급금액이 없으면(정액 행이 없으면) 지금처럼 뺀다
    e = [cand(0, "가나수술비(1-7종)[질병]", "가나수술비(1-7종)[질병]", tid="A"), cand(1, "가나질병수술비", "가나질병수술비", tid="B")]
    choice = REP.choose(e, s)
    assert choice.grade == REP.TOP_UNKNOWN and not choice.mixed


class GradeBook(Book):
    """수술 담보 하나(종별 급부의 이름과 지급횟수제한을 적을 수 있게)."""
    SURG = "STD_CM_SURG_INJURY"

    def __init__(self):
        super().__init__()
        self.t["hum_표준담보사전"].append({**self.t["hum_표준담보사전"][0], "표준담보ID": self.SURG, "표준담보명": "상해 수술비",
                                       "급부유형": "수술", "비교기준단위만원": 100, "보장대분류": "공통보장", "보장중분류": "수술비"})

    def named(self, tid, name, base, pay, limit=None, basis=None):
        bid = self.ben(tid, self.SURG, base, pay, basis=basis)
        row = next(b for b in self.t["sys_급부"] if b["급부ID"] == bid)
        row["원시급부명"], row["지급횟수제한"] = name, limit
        return bid


@pytest.fixture()
def gbook():
    b = GradeBook()
    b.main = b.rider(V, "M", "주계약", lo=1000, hi=4000, main=True)
    b.ben(b.main, None, 1000, 1000)
    b.cond(b.main, V, 15, 65, 4000)
    return b


def test_same_benefit_and_amount_basis_use_the_top_grade(gbook):
    a = gbook.rider(V, "A", "재해수술특약", lo=500, hi=2000)
    for g, pay in ((1, 10), (3, 50), (5, 300)):
        gbook.named(a, f"재해수술보험금({g}종)", 1000, pay)
    gbook.cond(a, V, 15, 65, 2000)
    data = Data(gbook.t)
    h = I.Holding(data, V)
    assert h.rep(GradeBook.SURG)["name"] == "재해수술보험금(5종)" and h.core(GradeBook.SURG)["grade"] == REP.GRADED
    r = SB.compute(data, h, GradeBook.SURG, AGE50)
    assert r["계산"] and r["급부명"] == "재해수술보험금(5종)" and SB.NOTE_GRADED in r["알림"]
    ab = AB.compute(data, h, GradeBook.SURG, AGE50)
    assert ab["계산"] and ab["지급액"] == 300 and SB.NOTE_GRADED in ab["알림"]


def test_rate_from_limit_text_scales_the_amount(gbook):
    t = gbook.rider(P, "S", "[갱신형][간편]상해 1~8종 수술비 (시술포함)")
    gbook.named(t, "[갱신형][간편]상해 1~8종 수술비 (시술포함)", 100, 100, limit=SAMSUNG_8, basis="가입금액비율")
    data = Data(gbook.t)
    h = I.Holding(data, P)
    assert h.core(GradeBook.SURG)["factor"] == 5.0
    ab = AB.compute(data, h, GradeBook.SURG, AGE50)
    assert ab["계산"] and ab["지급액"] == 5000 and ab["기준지급"] == 500 and SB.NOTE_GRADED in ab["알림"]
    sb = SB.compute(data, h, GradeBook.SURG, AGE50)
    assert sb["계산"] and sb["필요"] == 20                 # 기준 지급액 100만 원 ÷ 가입금액의 500%


def test_unknown_top_grade_is_left_out_of_amount_comparison(gbook):
    """대표가 최고 종 금액을 알 수 없는 종별 묶음의 행이면 금액 비교에서 뺀다(같은 항목의 정액 행으로 대신하지 않는다)."""
    t = gbook.rider(P, "S", "상해수술Ⅲ(1-5종)(수술회당지급)")
    for g in range(1, 6):
        gbook.named(t, f"상해수술Ⅲ(1-5종)(수술회당지급)({g}종)", None, None, basis="차등지급")
    data = Data(gbook.t)
    h = I.Holding(data, P)
    core = h.core(GradeBook.SURG)
    assert core["grade"] == REP.TOP_UNKNOWN and core["val"] is None and "gradeMixed" not in core
    for res in (SB.compute(data, h, GradeBook.SURG, AGE50), AB.compute(data, h, GradeBook.SURG, AGE50)):
        assert not res["계산"] and res["사유"] == [SB.REASON_TOP_UNKNOWN]


def test_fixed_representative_beside_unknown_grades_is_computed_with_a_note(gbook):
    """2026-12-14 보완 C1: 대표가 정액 행이면 금액을 알 수 없는 종별 묶음이 같은 항목에 있어도 정액으로 계산하고 알림을 남긴다.
    담보 비교표 항목에는 종별 표시(grade)를 붙이지 않는다(화면이 읽는 값은 GRADED, TOP_UNKNOWN 둘뿐). 끄면 지금까지처럼 뺀다."""
    t = gbook.rider(P, "S", "상해수술Ⅲ(1-5종)(수술회당지급)")
    for g in range(1, 6):
        gbook.named(t, f"상해수술Ⅲ(1-5종)(수술회당지급)({g}종)", None, None, basis="차등지급")
    f = gbook.rider(P, "F", "상해수술비")
    gbook.named(f, "상해수술비", 100, 100, basis="가입금액비율")
    data = Data(gbook.t)
    h = I.Holding(data, P)
    core = h.core(GradeBook.SURG)
    assert "grade" not in core and core["gradeMixed"] is True and h.rep(GradeBook.SURG)["name"] == "상해수술비"
    sb = SB.compute(data, h, GradeBook.SURG, AGE50)
    assert sb["계산"] and sb["급부명"] == "상해수술비" and SB.NOTE_GRADE_MIXED in sb["알림"]
    ab = AB.compute(data, h, GradeBook.SURG, AGE50)
    assert ab["계산"] and ab["급부명"] == "상해수술비" and SB.NOTE_GRADE_MIXED in ab["알림"]
    with REP.before_revision_1214():
        h2 = I.Holding(data, P)
        assert h2.core(GradeBook.SURG)["grade"] == REP.TOP_UNKNOWN
        assert SB.compute(data, h2, GradeBook.SURG, AGE50)["사유"] == [SB.REASON_TOP_UNKNOWN]


# ---------- 금액 비교 제외 ----------
def test_amount_excluded_dictionary_entries():
    notes = std_notes.notes()
    off = sorted(sid for sid, n in notes.items() if n["금액비교"] is False)
    # 2026-12-02 사전 확장의 20개에 2026-12-15 사전 보완의 넷(상해 한방치료비, 자동차사고 부상 한방치료비, 자동차사고 상해 진단비(진단
    # 주수별), 암 입통원일당(통합))을 더했다. 넷 모두 항목, 진단 주수, 치료 종류마다 금액이 달라 금액으로 비교하지 않는다.
    # 2026-12-22 사전 보완의 둘(질병, 상해 입원치료비(연간 정액))은 질병, 상해 구분과 병원 등급마다 금액이 다르다.
    # 2026-12-28 사전 보완의 여섯은 묶은 질병이나 장애, 치료 항목, 지급 주기가 급부마다 다르다.
    # 2026-12-30 사전 보완의 셋은 묶은 질병과 지급 방식, 치료 항목, 상해의 정도가 급부마다 다르다
    assert len(off) == 35
    assert REP.no_amount_form({"표준담보ID": "STD_CA_LIVING", "급부유형": "생활자금"}) == "분할지급"
    assert REP.no_amount_form({"표준담보ID": "STD_CL_LIABILITY", "급부유형": "비용"}) == "실손보상"
    assert REP.no_amount_form({"표준담보ID": "STD_IJ_DX_FRACTURE_TIER", "급부유형": "진단"}) == "차등지급"
    # 치매 장기요양 지원금 셋은 생활자금이지만 금액으로 비교한다
    assert REP.no_amount_form({"표준담보ID": "STD_DM_SVC_HOME", "급부유형": "생활자금"}) is None
    # 정의 시드에 없는 담보는 급부유형으로 정한다
    assert REP.no_amount_form({"표준담보ID": "STD_NEW", "급부유형": "비용"}) == "실손보상"
    assert REP.no_amount_form({"표준담보ID": "STD_CA_DX_GENERAL", "급부유형": "진단"}) is None
    # 금액비교가 거짓인 담보는 생활자금, 비용 유형이거나 구성이 섞인 차등 담보다
    kinds = {json.loads(l)["표준담보ID"]: json.loads(l)["급부유형"]
             for l in (ROOT / "data/seed/hum_표준담보사전.jsonl").read_text(encoding="utf-8").splitlines() if l}
    assert {sid for sid in off if kinds[sid] not in ("생활자금", "비용")} == {
        "STD_CM_TX_PROCEDURE", "STD_IJ_DX_FRACTURE_TIER", "STD_IJ_DX_BURN_TIER", "STD_IJ_TX_AUTO", "STD_IJ_SURG_FRACTURE_TIER",
        "STD_IJ_TX_KOREAN_MED", "STD_IJ_TX_KOREAN_MED_AUTO", "STD_IJ_DX_AUTO_WEEKS", "STD_CA_HOSP_OUT_INTEGRATED",
        "STD_CM_TX_HOSP_DISEASE_ANNUAL", "STD_CM_TX_HOSP_INJURY_ANNUAL", "STD_CM_DX_MAJOR3", "STD_DS_DISABLED_REG",
        "STD_SD_TX_LKL_MAJOR", "STD_SD_TX_OBESITY", "STD_DM_TX_INTEGRATED", "STD_CM_DX_MAJOR_PLUS", "STD_CM_TX_MUSCULO_INTEGRATED",
        "STD_IJ_SURG_MUSCULO_PROC"}


def test_excluded_dictionary_entry_is_not_compared_by_amount(gbook):
    book = gbook
    """금액 비교를 하지 않는 담보: 칸의 금액(val)이 비고 판정은 x, 같은 보장금액과 가입금액 기준 보장금액은 계산하지 않는다.
    급부 행의 금액은 그대로 남는다."""
    sid = "STD_CA_LIVING"
    book.t["hum_표준담보사전"].append({**book.t["hum_표준담보사전"][0], "표준담보ID": sid, "표준담보명": "암 생활자금(분할지급)",
                                   "급부유형": "생활자금", "비교기준단위만원": 100})
    for vid, key in ((V, "L"), (P, "Q")):
        t = book.rider(vid, key, "암생활자금특약", lo=100, hi=1000)
        book.ben(t, sid, 1000, 100)
        book.cond(t, vid, 15, 65, 1000)
    data = Data(book.t)
    hv, hp = I.Holding(data, V), I.Holding(data, P)
    assert hv.rep(sid)["form"] == "분할지급" and hv.rep(sid)["pay"] == 100 and hv.rep(sid)["amountExcluded"]
    assert hv.core(sid)["val"] is None
    assert C.verdict(hp.core(sid), hv.core(sid)) == "x"
    assert I.compare_conditions(hv.rep(sid), hp.rep(sid))["지급형태"] == I.HOLD
    for res in (SB.compute(data, hv, sid, AGE50), AB.compute(data, hv, sid, AGE50)):
        assert not res["계산"] and res["사유"] == [SB.REASON_EXCLUDED.format(form="분할지급")]
    # 근거 패널이 쓰는 원래 급부 줄(benefit_view)은 금액 급부 그대로다
    bid = hv.confirmed[sid][0]["id"]
    assert "form" not in data.benefit_view(bid) and data.benefit_view(bid)["pay"] == 100


# ---------- 5차 보완(2026-12-03, 표준담보 매핑을 새 사전으로 옮긴 뒤 대표 검토) ----------
def test_rev5_rate_before_pay_for_amount_rows():
    """A1: 환산 금액이 같거나 없으면 후보가 모두 금액 행이어도 지급률로 견주고, 지급률이 같으면 기준지급금액이 큰 행(한화생명 혈전용해치료비
    구조: 통합치료 특약 2,500/10,000 = 25% 행보다 전용 특약 100/100 = 100% 행)."""
    s = std("STD_CV_TX_THROMBOLYSIS", "뇌·심장질환 혈전용해치료비", "치료")
    c = [cand(0, "혈전용해치료자금", "특정순환계질환 통합치료보장특약(1억원한도)", 2500, 10000),
         cand(1, "뇌심혈관 혈전용해치료보험금", "뇌심혈관 주요치료보장특약(혈전용해치료)", 100, 100)]
    assert C.pick_rep(c, s) == 1
    # 지급률이 같으면(500/5,000, 800/8,000 모두 10%) 기준지급금액이 큰 행
    assert C.pick_rep([cand(0, "가치료", "통합치료특약(5천만원한도)", 500, 5000),
                       cand(1, "나치료", "통합치료특약(8천만원한도)", 800, 8000)], s) == 1
    # 지급률을 구할 수 없는 행(기준가입금액 없음)은 뒤로
    assert C.pick_rep([cand(0, "가치료", "특약", 5000, None), cand(1, "나치료", "특약", 10, 100)], s) == 1
    # 환산 금액이 다르면 환산 금액이 먼저다(지급률이 낮아도 환산 금액이 큰 행)
    assert C.pick_rep([cand(0, "가치료", "특약", 2500, 10000, 2500.0), cand(1, "나치료", "특약", 100, 100, 1000.0)], s) == 0


def test_rev5_treatment_rider_goes_after_surgery_rider_in_surgery_cover():
    """A2: 수술 담보에서 특약 이름에 '치료'만 있고 '수술'이 없는 특약(주요치료비, 통합치료)의 행은 뒤로(현대해상 암 수술비 구조)."""
    s = std("STD_CA_SURG", "암 수술비", "수술")
    c = [cand(0, "기타피부암 및 갑상선암 제외(암수술)", "암주요치료비Ⅳ(치료당,진단후10년)", 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(1, "암수술(암(유사암 제외))", "암수술", 100, 100, ratio=True, role="대등복합", tid="B")]
    assert C.pick_rep(c, s) == 1
    # 특약 이름에 '수술'도 있으면 치료비 특약이 아니다('질병재해수술보장특약', '1-5종수술보장형' 따위)
    d = [cand(0, "가 암수술", "암치료수술특약", 100, 100, ratio=True, role="대등복합", tid="A"),
         cand(1, "나 암수술", "암수술", 100, 100, ratio=True, role="대등복합", tid="B")]
    assert C.pick_rep(d, s) == 0
    # 수술 담보가 아니면 보지 않는다(이름 순서)
    assert C.pick_rep(c, std("STD_CA_TX_MAJOR", "암 주요치료비", "치료")) == 0
    # 같은 (종형, 담보)의 행이 모두 치료비 특약이면 보지 않는다
    e = [cand(0, "가 수술", "암주요치료비특약", 100, 100, ratio=True, tid="A"), cand(1, "나 수술", "통합치료특약", 50, 100, ratio=True, tid="B")]
    assert C.pick_rep(e, s) == 0


def test_rev5_more_scope_words():
    """A3: 범위 한정 표현 특정재해, 특정뇌동맥, N대중대질환, 여성생식기, 고액치료비, 선별급여(원시급부명). 담보 이름에 같은 표현이 있으면
    보지 않는다."""
    surg = std("STD_CM_SURG_INJURY", "상해 수술비", "수술")
    for name in ("특정재해 급여수술보험금", "특정뇌동맥질환혈관색전수술 보험금(급여)", "11대중대질환응급실내원진료비(응급,연간1회한)",
                 "여성생식기제자리암 수술급여금", "고액치료비 암수술", "선별급여 항암약물치료"):
        assert "범위" in REP.flags(name, "특약", None, surg)[0], name
    assert "범위" not in REP.flags("재해수술보험금", "특약", None, surg)[0]
    assert "범위" not in REP.flags("특정재해 수술", "특약", None, std("STD_X", "특정재해 수술비", "수술"))[0]
    # 특약명에만 있으면 보지 않는다(급부명에서 본다)
    assert "범위" not in REP.flags("재해수술보험금", "특정재해 보장특약", None, surg)[0]
    # 교보생명 상해 수술비 구조: 특정재해 행(100/1,000)이 아니라 재해수술 행(30/1,000)
    c = [cand(0, "특정재해 급여수술보험금", "무배당 급여수술(원인)특약", 100, 1000, role="대등복합", tid="A"),
         cand(1, "재해수술보험금", "무배당 재해치료보장특약", 30, 1000, role="대등복합", tid="B")]
    assert C.pick_rep(c, surg) == 1


def test_rev5_start_day_after_comma():
    """A4: 지급 시작일 표현 ', N일이상'(N ≥ 2). ', 1일이상'은 한정이 아니다."""
    s = std("STD_CM_HOSP_CAREGIVER", "간병인 사용 입원일당", "입원")
    assert "지급 시작일" in REP.flags("간병인사용입원(요양병원 제외, 4일이상 180일한도)", "특약", None, s)[0]
    assert "지급 시작일" not in REP.flags("간병인사용입원(요양병원 제외, 1일이상 180일한도)", "특약", None, s)[0]
    c = [cand(0, "가 간병인사용입원(요양병원 제외, 4일이상 180일한도)", "특약", 100, 100, ratio=True, tid="A"),
         cand(1, "나 간병인사용입원(요양병원 제외, 1일이상 180일한도)", "특약", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(c, s) == 1


def test_rev5_nursing_home_only_row_is_a_scope_limit():
    """A5: 요양병원 입원만 주는 행은 범위 한정. '요양병원 제외', '요양병원입원 제외', '요양병원및의원제외'는 한정이 아니고, 담보 이름에
    '요양병원'이 있으면 보지 않는다."""
    s = std("STD_CM_HOSP_CAREGIVER", "간병인 사용 입원일당", "입원")
    for name in ("간병인사용 요양병원 입원(1일이상 180일한도)특약", "간병인사용 일반상해입원일당(1일이상180일한도)(요양병원)"):
        assert "범위" in REP.flags(name, "특약", None, s)[0], name
    for name in ("간병인사용입원(요양병원 제외, 1일이상 180일한도)", "간병인사용입원(요양병원입원 제외)",
                 "간병인사용질병수술입원일당Ⅷ(요양병원및의원제외)(1-180일)"):
        assert "범위" not in REP.flags(name, "특약", None, s)[0], name
    # 특약명의 요양병원 한정도 본다
    assert "범위" in REP.flags("입원간병인사용급여금", "입원간병인사용(180일한도,요양병원)특약", None, s)[0]
    assert "범위" not in REP.flags("암 요양병원 입원", "특약", None, std("STD_CA_HOSP_NURSING", "암 요양병원 입원일당", "입원"))[0]
    c = [cand(0, "간병인사용 요양병원 입원(1일이상 180일한도)특약", "간병인사용 요양병원 입원특약", 100, 100, ratio=True, tid="A"),
         cand(1, "간병인사용입원(요양병원 제외, 1일이상 180일한도)Ⅱ 특약", "간병인사용입원특약", 100, 100, ratio=True, role="대등복합",
              tid="B")]
    assert C.pick_rep(c, s) == 1


def test_rev5_fewer_exclusions_first():
    """A6: 제외 표현(경증, N대, 특정, 백내장, 대장용종, 죽상경화증, 치아파절, 치아탈구, 전립선암)이 적은 행을 이름 순서 바로 앞에서 먼저."""
    s = std("STD_CM_SURG_DISEASE", "질병 수술비", "수술")
    c = [cand(0, "(간편)질병수술(백내장, 대장용종 및 경증질환제외)특약", "(간편)질병수술(백내장, 대장용종 및 경증질환제외)", 100, 100,
              ratio=True, tid="A"),
         cand(1, "(간편)질병수술특약", "(간편)질병수술특약", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(c, s) == 1
    # 특약명의 제외 표현도 센다(한화생명 '질병재해수술보장특약(10대특정질환제외)')
    d = [cand(0, "수술자금", "질병재해수술보장특약(10대특정질환제외)", 10, 10, tid="A"),
         cand(1, "수술자금(수술 보장 대상 질병 및 재해)", "질병재해수술보장특약Ⅲ", 10, 10, tid="B")]
    assert C.pick_rep(d, s) == 1
    # 금액이 크면 금액이 먼저다(제외 표현은 이름 순서 바로 앞에서만 본다)
    e = [cand(0, "질병수술(7대및경증질병제외)", "질병수술(7대및경증질병제외)", 200, 100, ratio=True, tid="A"),
         cand(1, "질병수술", "질병수술", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(e, s) == 0
    # 치아파절및치아탈구제외 같은 표현도 센다(메리츠화재 상해 수술비)
    inj = std("STD_CM_SURG_INJURY", "상해 수술비", "수술")
    f = [cand(0, "상해수술비(치아파절및치아탈구제외)(통합간편가입)", "상해수술비(치아파절및치아탈구제외)(통합간편가입)", 100, 100,
              ratio=True, tid="A"),
         cand(1, "상해수술비(통합간편가입)", "상해수술비(통합간편가입)", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(f, inj) == 1


def test_rev5_cancer_exclusion_in_rider_name_is_not_counted():
    """A6: 암 이름을 빼는 표현('전립선암 제외')은 원시급부명에서만 센다. 암 종류마다 급부를 나눈 특약 이름의 '(전립선암, …제외)'는 다른
    급부의 범위와 관계가 없다(교보생명 갑상선암 진단비: 범위가 좁은 '특정갑상선암' 급부로 가지 않는다)."""
    s = std("STD_CA_DX_THYROID", "갑상선암 진단비", "진단")
    c = [cand(0, "갑상선암 진단보험금", "소액암(전립선암,초기유방암,대장점막내암제외)진단특약", 200, 1000, tid="A"),
         cand(1, "특정갑상선암 진단보험금", "소액암진단특약", 200, 1000, tid="B")]
    assert C.pick_rep(c, s) == 0
    # 급부명에 적힌 '전립선암 제외'는 그 급부의 범위라 센다(교보생명 암 로봇수술비)
    robot = std("STD_CA_SURG_ROBOT", "암 로봇수술비", "수술")
    d = [cand(0, "암다빈치로봇 수술보험금 (갑상선암/전립선암제외)", "암다빈치로봇수술특약(갑상선암/전립선암제외)", 100, 100, ratio=True,
              tid="A"),
         cand(1, "암다빈치로봇수술보험금", "암다빈치로봇수술특약", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(d, robot) == 1
    # 특약명의 다른 제외 표현(경증, N대 따위)은 그대로 센다
    e = [cand(0, "가 진단보험금", "가특약(10대질환제외)", 200, 1000, tid="A"), cand(1, "나 진단보험금", "나특약", 200, 1000, tid="B")]
    assert C.pick_rep(e, s) == 1


def test_rev5_longer_day_limit_first():
    """A7: 지급 일수 한도('N일한도')가 긴 행을 먼저(KB라이프 질병 입원일당: 10일한도 행이 아니라 180일한도 행)."""
    s = std("STD_CM_HOSP_DISEASE", "질병 입원일당", "입원")
    c = [cand(0, "입원(1일이상 10일한도)특약", "입원(1일이상 10일한도)특약", 100, 100, ratio=True, tid="A"),
         cand(1, "입원(1일이상 180일한도)특약", "입원(1일이상 180일한도)특약", 100, 100, ratio=True, tid="B")]
    assert C.pick_rep(c, s) == 1
    # 지급횟수제한에 적힌 한도도 본다
    d = [cand(0, "가 입원일당", "특약", 100, 100, ratio=True, limit="1회 입원당 10일한도", tid="A"),
         cand(1, "나 입원일당", "특약", 100, 100, ratio=True, limit="1회 입원당 120일한도", tid="B")]
    assert C.pick_rep(d, s) == 1


def test_rev5_tertiary_hospital_row_goes_after_any_general_hospital_row():
    """A8: 상급종합병원 한정 행은 같은 (종형, 담보)에 종합병원 한정 행이 있으면 이름 대조 없이 뒤로(한화생명 1인실 입원일당: 원인 표기가 달라
    이름이 맞지 않던 상급종합병원 행과 종합병원 행)."""
    s = std("STD_X_HOSP", "어떤 입원일당", "입원")
    c = [cand(0, "상급종합병원 1인실 입원급여금(질병·재해)", "상급종합병원입원특약(1인실)(1-30일)", 1, 1, tid="A"),
         cand(1, "종합병원 1인실 입원급여금(질병)", "종합병원입원특약(1인실)(1-30일)", 1, 1, tid="B")]
    assert C.pick_rep(c, s) == 1
    # 종합병원 한정 행이 없으면 상급종합병원 행끼리는 그대로(이름 순서)
    assert C.pick_rep([c[0], cand(1, "상급종합병원 2인실 입원급여금(질병·재해)", "상급종합병원입원특약(2인실)", 1, 1, tid="C")], s) == 0


def test_rev5_row_without_pay_goes_after_row_with_pay():
    """A9: 기준지급금액이 없는 행은 주급부여도 기준지급금액이 있는 행 뒤로. 같은 (종형, 담보)의 행이 모두 없으면 보지 않는다."""
    s = std("STD_X_HOSP", "어떤 입원일당", "입원")
    c = [cand(0, "간병인사용 입원일당(plus)", "간병인사용 입원일당특약", None, None, tid="A"),
         cand(1, "간병인지원 입원일당", "간병인지원 입원일당특약", 100, 100, ratio=True, role="대등복합", tid="B")]
    assert C.pick_rep(c, s) == 1
    d = [cand(0, "가 입원일당", "특약", None, None, tid="A"), cand(1, "나 입원일당", "특약", None, None, role="대등복합", tid="B")]
    assert C.pick_rep(d, s) == 0
    # 차등지급 주급부 행(기준지급금액 없음)보다 같은 담보의 금액 급부(부수급부)가 대표다. 금액 급부가 한정 행이면 한정이 먼저라 차등지급 행이
    # 대표로 남는다(그때 금액은 같은 담보의 금액 급부로 계산한다. tests/test_site_amount_basis.py)
    e = [cand(0, "수술비", "수술비특약", None, None, tid="A"), cand(1, "수술비 일부", "수술비특약", 100, 50, role="부수급부", tid="A")]
    assert C.pick_rep(e, s) == 1
    e[1]["name"] = "상급종합병원 수술비 일부"
    assert C.pick_rep(e, s) == 0


DISEASE_FIRST_HOSP = ("STD_CM_HOSP_CAREGIVER", "STD_CM_HOSP_NURSING_SVC", "STD_CM_HOSP_PRIVATE", "STD_CM_HOSP_SEMIPRIVATE",
                      "STD_CM_HOSP_ICU")


def test_rev5_disease_first_for_room_and_care_daily_benefits():
    """B: 간병인 사용, 간호·간병통합서비스, 1인실, 2~3인실, 중환자실 입원일당은 대표규칙 질병우선(정의 시드). 이름이 비슷한 다른 담보
    (교통재해 중환자실 입원일당, 치매 간병인 사용 입원일당 따위)는 그대로다."""
    rules = {sid: n["대표규칙"] for sid, n in std_notes.notes().items()}
    assert [rules.get(sid) for sid in DISEASE_FIRST_HOSP] == [REP.RULE_DISEASE] * 5
    for sid in ("STD_IJ_HOSP_ICU_TRAFFIC", "STD_DM_HOSP_CAREGIVER", "STD_DM_HOSP_NURSING_SVC", "STD_CM_HOSP_NOCAREGIVER",
                "STD_CM_TX_ICU", "STD_CA_TX_ICU", "STD_CM_TX_CAREGIVER_COST"):
        assert rules.get(sid, REP.RULE_DEFAULT) != REP.RULE_DISEASE, sid
    # 금액이 같아도 질병 행(메리츠화재 2~3인실 입원일당 구조)
    c = [cand(0, "2-3인실 종합병원 일반상해입원일당(1일이상 30일한도)", "2-3인실 종합병원 일반상해입원일당", 100, 100, ratio=True, tid="A"),
         cand(1, "2-3인실 종합병원 질병입원일당(1일이상 30일한도)", "2-3인실 종합병원 질병입원일당", 100, 100, ratio=True, tid="B")]
    for sid in DISEASE_FIRST_HOSP:
        choice = REP.choose(c, std(sid, "x", "입원"))
        assert choice.index == 1 and choice.by_cause, sid
    assert C.pick_rep(c, std("STD_IJ_HOSP_ICU_TRAFFIC", "교통재해 중환자실 입원일당", "입원")) == 0


# ---------- 실제 스냅샷 ----------
SNAPSHOT = ROOT / "data" / "snapshot"


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_examples():
    data = load(SNAPSHOT)
    # 우체국 뇌혈관질환 통원일당(EPOST_P400083_33bf47): 상급종합병원 행(10/1,000)이 대표가 아니다
    h = I.Holding(data, "EPOST_P400083_33bf47")
    rep = h.rep("STD_BR_OUT")
    assert rep is not None and "상급종합병원" not in rep["name"]
    # 병명 범위 한정: 뇌출혈 통원 행이 아니라 한정 없는 뇌혈관질환 통원 행(EPOST_P400085_e0a7cd 도 같음)
    for vid in ("EPOST_P400083_33bf47", "EPOST_P400085_e0a7cd"):
        rep = I.Holding(data, vid).rep("STD_BR_OUT")
        assert rep is not None and "뇌출혈" not in rep["name"] and rep["name"].replace(" ", "").startswith("뇌혈관질환통원보험금")
    # 3차 보완: 암 종류 한정(메리츠화재 6AFLT 항암약물치료비는 간담췌암 행이 아니라 암(유사암제외) 일반 행, 삼성화재 항암방사선·약물치료비
    # (통합)는 10대 주요암 행이 아님. KB라이프 통합암 진단비는 림프종 행으로 가지 않음), 병원 등급(삼성화재 뇌혈관질환 주요치료비는 종합병원 행)
    data = load(SNAPSHOT, site_orgs.parse("all"))       # 사본의 모든 회사
    rep = I.Holding(data, "MERITZ_6AFLT_64162a").rep("STD_CA_TX_CHEMO")
    assert rep is not None and rep["name"].replace(" ", "") == "항암약물치료비(암(유사암제외))"
    for vid in ("SAMSUNGFIRE_ZPB357050_a9cfb1", "SAMSUNGFIRE_ZPB358050_863d5a"):
        rep = I.Holding(data, vid).rep("STD_CA_TX_CHEMORADIO")
        assert rep is not None and "10대" not in rep["name"]
        rep = I.Holding(data, vid).rep("STD_BR_TX_MAJOR")
        assert rep is not None and "종합병원" in rep["name"] and "상급종합병원" not in rep["name"]
    for vid in ("KBLIFE_331000106_2c721d", "KBLIFE_335000106_3a1c10"):
        rep = I.Holding(data, vid).rep("STD_CA_DX_INTEGRATED")
        assert rep is not None and "림프종" not in rep["name"]
    # 4차 보완: 창상봉합술 치료비는 재해 행(한화생명, 삼성생명은 재해통합 특약, 메리츠화재는 상해특정급여시술치료비)
    for vid in ("HANWHALIFE_2597_aeb54c", "SAMSUNGLIFE_LP0825003AB01K01_cd01cf", "MERITZ_6AFLT_64162a", "MERITZ_6AFMG_32c659"):
        rep = I.Holding(data, vid).rep("STD_CM_TX_SUTURE")
        assert rep is not None and REP.cause(rep["name"], data.riders[rep["tid"]]["원시특약명"]) == "재해", vid
    # 전이암 행(현대해상 암 수술비, 암 입원일당, 암 요양병원 입원일당), 체증형 행(삼성화재 암 수술비, 간병인 사용 입원일당), 소액암 행(메리츠화재
    # 통합암 진단비)이 대표가 아니다
    h = I.Holding(data, "HYUNDAI_11F0_f6ca67")
    for sid in ("STD_CA_SURG", "STD_CA_HOSP", "STD_CA_HOSP_NURSING"):
        assert "전이암" not in h.rep(sid)["name"], sid
    h = I.Holding(data, "SAMSUNGFIRE_ZPB357050_a9cfb1")
    for sid in ("STD_CA_SURG", "STD_CM_HOSP_CAREGIVER", "STD_CM_HOSP_NURSING_SVC"):
        assert "체증" not in h.rep(sid)["name"], sid
    assert "소액암" not in I.Holding(data, "MERITZ_6AFMG_32c659").rep("STD_CA_DX_INTEGRATED")["name"]
    # 금액 비교 제외 담보가 화면에 있으면(사전을 416행으로 넓히고 매핑을 옮긴 뒤) 그 담보의 대표 칸에는 금액이 없다
    for sid in [k for k, s in data.std.items() if REP.no_amount_form(s)]:
        for vid in ("HANWHALIFE_2597_aeb54c", "SAMSUNGFIRE_ZPB357050_a9cfb1", "MERITZ_6AFMG_32c659"):
            core = I.Holding(data, vid).core(sid)
            assert core.get("val") is None, (sid, vid)


# 5차 보완(2026-12-03)으로 고쳐진 실제 건: (종형ID, 표준담보ID, 대표 급부ID, 고친 규칙). 표준담보 매핑을 새 사전으로 옮긴 뒤 대표 검토의
# 문제 건 가운데 기본 기준 종형의 비교 종형인 건이다. 규칙을 하나라도 끄면 그 규칙이 적힌 건의 대표가 달라진다(A1,A2 건은 둘 가운데 하나만
# 있어도 고쳐져서 넣지 않았다)
REV5_CASES = (
    ("HANWHALIFE_2597_aeb54c", "STD_CV_TX_THROMBOLYSIS", "HANWHALIFE_2597_aeb54c_T677c8727af90_B8a5082d5", "A1"),
    ("HANWHALIFE_2597_aeb54c", "STD_CV_TX_THROMBECTOMY", "HANWHALIFE_2597_aeb54c_T58b791131d12_B433ecb7c", "A1"),
    ("HYUNDAI_11F0_f6ca67", "STD_CA_SURG", "HYUNDAI_11F0_f6ca67_Tae740ce48e1e_B99ddc728", "A2"),
    ("HYUNDAI_11F0_f6ca67", "STD_CA_SURG_SMALL", "HYUNDAI_11F0_f6ca67_Tae740ce48e1e_B65e0d382", "A2"),
    ("HANWHALIFE_2597_aeb54c", "STD_CM_SURG_INJURY", "HANWHALIFE_2597_aeb54c_T78958fd642ca_Bc4834a54", "A2,A3"),
    ("KYOBO_1001042_7e1d2f", "STD_CM_SURG_INJURY", "KYOBO_1001042_7e1d2f_Tf472ec46902b_B27a7c0ee", "A3"),
    ("KYOBO_1001042_7e1d2f", "STD_BR_SURG", "KYOBO_1001042_7e1d2f_Taff66caf146b_B825227e9", "A3"),
    ("KYOBO_1001042_7e1d2f", "STD_CA_SURG_SMALL", "KYOBO_1001042_7e1d2f_T14c28ec4d416_B045d085d", "A3"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_OUT_ER", "HYUNDAI_11F0_f6ca67_T3408ec00e8d9_Bbb586314", "A3"),
    ("KBLIFE_331000106_2c721d", "STD_CM_HOSP_CAREGIVER", "KBLIFE_331000106_2c721d_T2985996f8683_B5b9d634e", "A4,A5"),
    ("HANWHALIFE_2597_aeb54c", "STD_CM_HOSP_CAREGIVER", "HANWHALIFE_2597_aeb54c_T495e535bd166_B223cb83d", "A5,A6"),
    ("KBLIFE_331000106_2c721d", "STD_CM_SURG_DISEASE", "KBLIFE_331000106_2c721d_T8b90118e2eb6_B5d30569b", "A6"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_SURG_DISEASE", "HYUNDAI_11F0_f6ca67_T2ae599e9322a_B8f258fcb", "A6"),
    ("HANWHALIFE_2597_aeb54c", "STD_CM_SURG_DISEASE", "HANWHALIFE_2597_aeb54c_T8478b5797eba_B9932bd1a", "A6"),
    ("MERITZ_6AFMG_32c659", "STD_CM_SURG_INJURY", "MERITZ_6AFMG_32c659_Teb91fcfa6a87_B644efa28", "A6"),
    ("KBLIFE_331000106_2c721d", "STD_BR_DX_CEREBRO", "KBLIFE_331000106_2c721d_T63e5ae53d783_B32fa70c4", "A6"),
    ("KBLIFE_331000106_2c721d", "STD_HT_DX_IHD", "KBLIFE_331000106_2c721d_Tf654983bdf86_Be3b7e571", "A6"),
    ("SAMSUNGFIRE_ZPB357050_a9cfb1", "STD_CA_DX_GENERAL", "SAMSUNGFIRE_ZPB357050_a9cfb1_T849e7776e60c_B5c428b18", "A6"),
    ("KBLIFE_331000106_2c721d", "STD_CM_HOSP_DISEASE", "KBLIFE_331000106_2c721d_T875807eef1cb_B8f2d23a5", "A7"),
    ("HANWHALIFE_2597_aeb54c", "STD_CM_HOSP_PRIVATE", "HANWHALIFE_2597_aeb54c_Te6c36ab22a02_B7da2fae4", "A8,B"),
    ("MERITZ_6AFMG_32c659", "STD_CM_HOSP_PRIVATE", "MERITZ_6AFMG_32c659_T6252baa1fe14_Bdc8a91ba", "A7,B"),
    ("MERITZ_6AFMG_32c659", "STD_CM_HOSP_CAREGIVER", "MERITZ_6AFMG_32c659_Tc2a091060ed3_Bcb695d9e", "A5,A9,B"),
    ("MERITZ_6AFMG_32c659", "STD_CM_HOSP_SEMIPRIVATE", "MERITZ_6AFMG_32c659_Tb26274465762_B725cf245", "B"),
    ("MERITZ_6AFMG_32c659", "STD_CM_HOSP_NURSING_SVC", "MERITZ_6AFMG_32c659_T2837ce649b6e_Ba5e95882", "B"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_HOSP_ICU", "HYUNDAI_11F0_f6ca67_T0a7f47e0f801_B93a033fc", "B"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_HOSP_NURSING_SVC", "HYUNDAI_11F0_f6ca67_T0acabcb13844_B059dd914", "B"),
)


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision5_examples():
    """5차 보완으로 고쳐진 실제 건의 대표 급부(급부ID로 고정). 주간 마감 자료가 바뀌어 종형이나 급부가 없어지면 그 건은 건너뛰지 않고
    실패한다(급부ID가 바뀌었는지 확인할 것)."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    holdings: dict[str, I.Holding] = {}
    wrong = []
    for vid, sid, bid, _rules in REV5_CASES:
        h = holdings.setdefault(vid, I.Holding(data, vid))
        rep = h.rep(sid)
        if rep is None or rep["id"] != bid:
            wrong.append((vid, sid, rep and rep["id"]))
    assert wrong == []


# 5차 보완 2차 검토에서 A6 를 좁혀 대표가 그대로 남은 실제 건: (종형ID, 표준담보ID, 대표 급부ID). 교보생명 갑상선암 진단비는 소액암
# (전립선암, 초기유방암, 대장점막내암 제외) 진단특약의 '갑상선암 진단보험금'이고, 범위가 좁은 소액암진단특약의 '특정갑상선암 진단보험금'이
# 아니다. 암 로봇수술비는 급부명에 '전립선암 제외'가 있는 행보다 제외가 없는 '암다빈치로봇수술보험금'이다
REV5_KEPT = (
    ("KYOBO_1001031_c44797", "STD_CA_DX_THYROID", "KYOBO_1001031_c44797_T8c260da2b79e_Bfa0ab0d1"),
    ("KYOBO_1001042_7e1d2f", "STD_CA_DX_THYROID", "KYOBO_1001042_7e1d2f_Tcbe15a6ccb87_Bfa0ab0d1"),
    ("KYOBO_1001042_f440fa", "STD_CA_DX_THYROID", "KYOBO_1001042_f440fa_Tcbe15a6ccb87_Bfa0ab0d1"),
    ("KYOBO_1001042_7e1d2f", "STD_CA_SURG_ROBOT", "KYOBO_1001042_7e1d2f_Te68b7af0c471_B58594169"),
)


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision5_cancer_exclusion_in_rider_name():
    """A6 가 특약명의 '전립선암 제외'를 세지 않아 교보생명 갑상선암 진단비 대표가 '특정갑상선암' 급부로 가지 않는다(급부ID로 고정)."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    wrong = []
    for vid, sid, bid in REV5_KEPT:
        rep = I.Holding(data, vid).rep(sid)
        if rep is None or rep["id"] != bid:
            wrong.append((vid, sid, rep and rep["id"]))
    assert wrong == []


def test_rev5_rules_can_be_switched_off_for_comparison():
    """before_revision5 는 블록 안에서 A1~A9 와 B 를 모두 끄고(B 를 끄면 질병우선 다섯 담보가 기본 규칙), 블록을 나오면(예외로 나와도)
    원래 OFF 로 돌린다."""
    assert set(REP.REVISION5) == {f"A{i}" for i in range(1, 10)} | {"B"}
    assert REP.REVISION5_DISEASE_FIRST == set(DISEASE_FIRST_HOSP)
    assert REP.OFF == set()
    with REP.before_revision5():
        assert REP.OFF == set(REP.REVISION5)
        assert [REP.rule_of(std(sid, "x", "입원")) for sid in DISEASE_FIRST_HOSP] == [REP.RULE_DEFAULT] * 5
    assert REP.OFF == set()
    assert [REP.rule_of(std(sid, "x", "입원")) for sid in DISEASE_FIRST_HOSP] == [REP.RULE_DISEASE] * 5
    with pytest.raises(RuntimeError):
        with REP.before_revision5():
            raise RuntimeError
    assert REP.OFF == set()


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_before_revision5_keeps_the_old_representatives():
    """5차 보완 규칙을 모두 끄면 5차 보완으로 고쳐진 실제 건이 모두 4차 보완까지의 대표로 돌아간다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    holdings: dict[str, I.Holding] = {}
    same = []
    with REP.before_revision_1229_2(), REP.before_revision5():
        for vid, sid, bid, _rules in REV5_CASES:
            h = holdings.setdefault(vid, I.Holding(data, vid))
            rep = h.rep(sid)
            if rep is not None and rep["id"] == bid:
                same.append((vid, sid))
    assert same == []


# ---------- 2026-12-14 보완(C1~C3) ----------
def test_second_onset_row_is_a_scope_limit():
    """C2: '두번째 발생'처럼 둘째 이후의 발생에만 주는 행은 범위 한정이다(한화생명 뇌·심장질환 진단비 구조: 두 번째 발생 행 2,000/1,000,
    첫 번째 발생 행 1,000/1,000). '첫번째'는 한정이 아니고, 담보 이름에 같은 표현이 있으면 보지 않는다."""
    s = std("STD_CV_DX", "뇌·심장질환 진단비", "진단")
    for name in ("가나진단자금(뇌심 중 두번째 발생질환)", "가나진단자금(2번째 발생)", "가나 세 번째 진단금"):
        assert "범위" in REP.flags(name, "가나특약", None, s)[0], name
    assert REP.flags("가나진단자금(뇌심 중 첫번째 발생질환)", "가나특약", None, s)[0] == []
    assert "범위" not in REP.flags("[갱신형]두 번째 뇌출혈 진단비", "특약", None,
                                 std("STD_BR_DX_HEMORRHAGE_2ND", "두 번째 뇌출혈 진단비", "진단"))[0]
    c = [cand(0, "가나진단자금(뇌심 중 두번째 발생질환)", "가나특약", 2000, 1000, tid="A"),
         cand(1, "가나진단자금(뇌심 중 첫번째 발생질환)", "가나특약", 1000, 1000, tid="A")]
    assert C.pick_rep(c, s) == 1
    with REP.before_revision_1214():
        assert C.pick_rep(c, s) == 0


def test_circulatory_only_row_is_a_scope_limit_outside_circulatory_covers():
    """C3: '순환계질환' 행은 순환계 밖의 담보에서 범위 한정이다(교보생명 중환자실 입원일당 구조: 순환계질환 한정 행 10/1,000, 한정 없는
    행 3/1,000). 담보 이름에 '뇌', '심장', '순환계', '혈관'이 있으면 순환계질환이 곧 담보의 범위라서 보지 않는다."""
    icu = std("STD_CM_HOSP_ICU", "중환자실 입원일당", "입원")
    assert "범위" in REP.flags("순환계질환 가나입원보험금", "가나특약", None, icu)[0]
    assert "범위" in REP.flags("가나입원보험금(특정순환계질환)", "가나특약", None, icu)[0]
    for sid, name, kind in (("STD_CV_DX", "뇌·심장질환 진단비", "진단"), ("STD_BR_SURG", "뇌혈관질환 수술비", "수술"),
                            ("STD_HT_SURG", "심장질환 수술비", "수술"), ("STD_CV_TX_THROMBOLYSIS", "뇌·심장질환 혈전용해치료비", "치료")):
        assert "범위" not in REP.flags("순환계질환 가나치료보험금", "가나특약", None, std(sid, name, kind))[0], name
    # 특약 이름에만 있으면 보지 않는다(원시급부명만 본다)
    assert "범위" not in REP.flags("가나입원보험금", "순환계질환 가나특약", None, icu)[0]
    c = [cand(0, "가나입원보험금", "가나특약", 3, 1000, tid="A"), cand(1, "순환계질환 가나입원보험금", "다라특약", 10, 1000, tid="B")]
    assert C.pick_rep(c, icu) == 0
    with REP.before_revision_1214():
        assert C.pick_rep(c, icu) == 1


def test_partial_cap_data_does_not_decide_the_representative():
    """C4: 가입 한도 자료가 일부 특약에만 있는 항목은 환산 금액으로 비교하지 않는다(교보생명 구조: 한도가 있는 특약의 행과 없는 특약의 행이
    지급률이 같다). 한도 자료가 있는 행이 앞서지 않고 지급률, 기준지급금액, 이름 순서로 정한다. 모든 행에 환산 금액이 있으면 지금처럼
    환산 금액이 큰 행이 대표다. 기준지급금액이 없는 행은 섞임 판단에서 뺀다."""
    s = std("STD_CA_DX_THYROID", "갑상선암 진단비", "진단")
    partial = [cand(0, "나다갑상선암 진단보험금", "나다특약", 200, 1000, 2000.0, tid="A"),
               cand(1, "가나갑상선암 진단보험금", "가나특약", 200, 1000, None, tid="B")]
    assert C.pick_rep(partial, s) == 1  # 이름 순서
    with REP.before_revision_1214():
        assert C.pick_rep(partial, s) == 0  # 고치기 전: 환산 금액이 있는 행이 앞섬
    higher_rate = [cand(0, "나다갑상선암 진단보험금", "나다특약", 200, 1000, 2000.0, tid="A"),
                   cand(1, "가나갑상선암 진단보험금", "가나특약", 400, 1000, None, tid="B")]
    assert C.pick_rep(higher_rate, s) == 1  # 지급률이 큰 행
    full = [cand(0, "나다갑상선암 진단보험금", "나다특약", 200, 1000, 2000.0, tid="A"),
            cand(1, "가나갑상선암 진단보험금", "가나특약", 200, 1000, 600.0, tid="B")]
    assert C.pick_rep(full, s) == 0  # 모든 행에 환산 금액이 있으면 환산 금액이 큰 행
    with_no_pay = full + [cand(2, "다라갑상선암 진단보험금", "다라특약", None, None, None, tid="C")]
    assert C.pick_rep(with_no_pay, s) == 0  # 기준지급금액이 없는 행은 섞임으로 보지 않음


def test_revision_1214_rules_can_be_switched_off_for_comparison():
    """before_revision_1214 는 블록 안에서 C1~C4 를 끄고, 블록을 나오면(예외로 나와도) 원래 OFF 로 돌린다. 5차 보완 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1214) == {"C1", "C2", "C3", "C4"} and not set(REP.REVISION_1214) & set(REP.REVISION5)
    assert REP.OFF == set()
    with REP.before_revision_1214():
        assert REP.OFF == set(REP.REVISION_1214)
    assert REP.OFF == set()
    with pytest.raises(RuntimeError):
        with REP.before_revision_1214():
            raise RuntimeError
    assert REP.OFF == set()


# 2026-12-14 보완으로 바뀐 실제 건: (종형, 담보, 보완 뒤 대표 급부ID, 규칙). C1 은 대표가 그대로이고 금액 비교에서 빠지지 않게 된 건이다
REV1214_CASES = (
    ("HANWHALIFE_2597_20d049", "STD_CV_DX", "HANWHALIFE_2597_20d049_T1d5f6d3e8d5f_B522d7671", "C2"),
    ("HANWHALIFE_2597_3c2dbb", "STD_CV_DX", "HANWHALIFE_2597_3c2dbb_T1d5f6d3e8d5f_B522d7671", "C2"),
    ("HANWHALIFE_2597_aeb54c", "STD_CV_DX", "HANWHALIFE_2597_aeb54c_T1d5f6d3e8d5f_B522d7671", "C2"),
    ("HANWHALIFE_2597_f279bf", "STD_CV_DX", "HANWHALIFE_2597_f279bf_T1d5f6d3e8d5f_B522d7671", "C2"),
    ("KYOBO_1001031_c44797", "STD_CM_HOSP_ICU", "KYOBO_1001031_c44797_Tac193d2bf48f_Bde7e4602", "C3"),
    ("KYOBO_1001042_7e1d2f", "STD_CM_HOSP_ICU", "KYOBO_1001042_7e1d2f_T8a225d0d7c25_Bde7e4602", "C3"),
    ("KYOBO_1001042_f440fa", "STD_CM_HOSP_ICU", "KYOBO_1001042_f440fa_T8a225d0d7c25_Bde7e4602", "C3"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_SURG_INJURY", "HYUNDAI_11F0_f6ca67_Tcc7a035df888_B661714d9", "C1"),
    ("HYUNDAI_11F0_f6ca67", "STD_CM_SURG_DISEASE", "HYUNDAI_11F0_f6ca67_T2ae599e9322a_B8f258fcb", "C1"),
    ("HYUNDAI_131A_4be193", "STD_CM_SURG_INJURY", "HYUNDAI_131A_4be193_Tfb989fd7d356_Bfb989fd7", "C1"),
    ("HYUNDAI_131A_4be193", "STD_CM_SURG_DISEASE", "HYUNDAI_131A_4be193_T7110065a42bc_B7110065a", "C1"),
    ("MERITZ_6AFLT_64162a", "STD_CM_SURG_INJURY", "MERITZ_6AFLT_64162a_T3cc551eb897d_B3cc551eb", "C1"),
    ("MERITZ_6AFLT_64162a", "STD_CM_SURG_DISEASE", "MERITZ_6AFLT_64162a_T8d57130c856a_B8d57130c", "C1"),
    ("MERITZ_6AFMG_32c659", "STD_CM_SURG_INJURY", "MERITZ_6AFMG_32c659_Teb91fcfa6a87_B644efa28", "C1"),
    ("MERITZ_6AFMG_32c659", "STD_CM_SURG_DISEASE", "MERITZ_6AFMG_32c659_T6bb043f8952e_Bfc3779ed", "C1"),
    ("MERITZ_6AFMG_3b716f", "STD_CM_SURG_INJURY", "MERITZ_6AFMG_3b716f_Teb91fcfa6a87_B644efa28", "C1"),
    ("MERITZ_6AFMG_3b716f", "STD_CM_SURG_DISEASE", "MERITZ_6AFMG_3b716f_T6bb043f8952e_Bfc3779ed", "C1"),
    ("MERITZ_6AFMG_dd5aa0", "STD_CM_SURG_INJURY", "MERITZ_6AFMG_dd5aa0_Teb91fcfa6a87_B644efa28", "C1"),
    ("MERITZ_6AFMG_dd5aa0", "STD_CM_SURG_DISEASE", "MERITZ_6AFMG_dd5aa0_T6bb043f8952e_Bfc3779ed", "C1"),
)


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1214_cases():
    """2026-12-14 보완의 실제 건: 보완 뒤 대표가 기대한 급부이고, C1 건은 종별 표시 없이 금액을 계산하며 알림을 남긴다. 보완을 끄면
    C2, C3 건은 대표가 바뀌고 C1 건은 "최고 종 금액을 알 수 없음"으로 돌아간다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    wrong = []
    for vid, sid, bid, rule in REV1214_CASES:
        h = I.Holding(data, vid)
        rep, core = h.rep(sid), h.core(sid)
        ok = rep is not None and rep["id"] == bid
        if rule == "C1":
            res = SB.compute(data, h, sid, SB.default_cond(data))
            ok = ok and "grade" not in core and core.get("gradeMixed") is True and res["계산"] and SB.NOTE_GRADE_MIXED in res["알림"]
        if not ok:
            wrong.append((vid, sid))
    assert wrong == []
    back = []
    with REP.before_revision_1214():
        for vid, sid, bid, rule in REV1214_CASES:
            h = I.Holding(data, vid)
            rep, core = h.rep(sid), h.core(sid)
            if rule == "C1":
                if core.get("grade") != REP.TOP_UNKNOWN:
                    back.append((vid, sid))
            elif rep is not None and rep["id"] == bid:
                back.append((vid, sid))
    assert back == []


# ---------- 2026-12-15 보완(D1, D2) ----------
def test_narrowed_traffic_rows_are_scope_limits():
    """D1: 자동차 운전 중, 고속도로, 뺑소니와 무면허 가해 사고 피해, 자동차사고 조건, 비운전자용 행은 범위 한정이다(현대해상 1종 교통재해
    사망보험금 구조: 운전자 교통상해사망 행과 운전 중, 고속도로, 피해자 행). '운전자'(운전자용)는 한정이 아니고, 담보 이름에 같은 표현이
    있으면 그 표현은 보지 않으며, 비용 담보에서는 보지 않는다."""
    death = std("STD_DT_INJURY_TRAFFIC", "교통재해 사망보험금", "사망")
    for name in ("가나교통상해사망(자동차운전중)", "가나교통상해사망(고속도로)", "음주・뺑소니・무면허・약물(피해자)교통상해사망",
                 "비운전자용 가나교통상해사망"):
        assert "범위" in REP.flags(name, "가나특약", None, death)[0], name
    assert REP.flags("가나교통상해사망(운전자)", "가나특약", None, death)[0] == []
    assert REP.flags("운전자용 가나교통상해사망", "가나특약", None, death)[0] == []
    imaging = std("STD_CM_EXAM_IMAGING", "영상 검사비(CT, MRI, PET)", "검사")
    assert "범위" in REP.flags("자동차사고주요치료비(상해MRI검사)", "자동차사고주요치료비", None, imaging)[0]
    auto = std("STD_IJ_TX_AUTO", "자동차사고 부상치료비(부상등급별)", "치료")
    assert REP.flags("운전자용 자동차사고부상치료비(1-5급)", "가나특약", None, auto)[0] == []
    assert "범위" in REP.flags("비운전자용 자동차사고부상치료비(1-5급)", "가나특약", None, auto)[0]
    # 운전자용과 비운전자용을 함께 적은 이름은 한정이 아니다(2026-12-31 보완 K2). 끄면 비운전자용으로 본다
    for s, name in ((death, "(운전자용/비운전자용)가나교통상해사망"), (auto, "(운전자용/비운전자용) 자동차사고부상치료비(Ⅱ)")):
        assert REP.flags(name, "가나특약", None, s)[0] == [] and REP.limits(name, "가나특약", None, s) == frozenset()
        with REP.before_revision_1231():
            assert REP.flags(name, "가나특약", None, s)[0] == ["범위"] and REP.limits(name, "가나특약", None, s)
    fine = std("STD_CL_FINE", "운전자 벌금", "비용")
    assert REP.flags("자동차사고벌금(대인, 고속도로)", "가나특약", None, fine)[0] == []
    c = [cand(0, "가나교통상해사망(고속도로)", "가", 100, 100, tid="A"), cand(1, "가나교통상해사망(자동차운전중)", "나", 100, 100, tid="B"),
         cand(2, "가나교통상해사망(운전자)", "다", 100, 100, tid="C")]
    assert C.pick_rep(c, death) == 2
    with REP.before_revision_1215():
        assert C.pick_rep(c, death) == 0          # 고치기 전: 이름 순서
    pair = [cand(0, "비운전자용 가나교통상해사망", "가", 100, 100, tid="A"), cand(1, "운전자용 가나교통상해사망", "나", 100, 100, tid="B")]
    assert C.pick_rep(pair, death) == 1
    with REP.before_revision_1215():
        assert C.pick_rep(pair, death) == 0


def test_traffic_only_row_is_a_scope_limit_outside_traffic_covers():
    """D2: 교통 한정 행은 교통 담보가 아닌 담보에서 범위 한정이다(현대해상 1종 상해 후유장해 생활자금 구조: 교통상해 월지급형 행과 상해
    월지급형 행). '교통재해외', '교통재해 제외', '교통사고처리지원금'은 맞지 않고, 담보 이름에 '교통', '자동차', '스쿨존'이 있으면 보지
    않는다."""
    living = std("STD_DS_LIVING", "상해 후유장해 생활자금(분할지급)", "생활자금")
    assert "범위" in REP.flags("교통상해후유장해(운전자,50%이상, 월지급형)", "가나특약", None, living)[0]
    death = std("STD_DT_INJURY", "상해사망보험금", "사망")
    assert REP.flags("재해사망보험금(교통재해외)", "가나특약", None, death)[0] == []
    assert REP.flags("재해사망보험금(교통재해 제외)", "가나특약", None, death)[0] == []
    assert "범위" not in REP.flags("교통상해사망", "가나특약", None, std("STD_DT_INJURY_TRAFFIC", "교통재해 사망보험금", "사망"))[0]
    assert REP.flags("교통사고처리지원금(6주미만)", "가나특약", None, std("STD_CL_TRAFFIC", "교통사고처리지원금", "비용"))[0] == []
    c = [cand(0, "교통상해후유장해(50%이상, 월지급형)", "가", None, None, tid="A"),
         cand(1, "상해후유장해(50%이상, 월지급형)", "나", None, None, tid="B")]
    assert C.pick_rep(c, living) == 1
    with REP.before_revision_1215():
        assert C.pick_rep(c, living) == 0


def test_revision_1215_rules_can_be_switched_off_for_comparison():
    """before_revision_1215 는 블록 안에서 D1, D2 를 끄고, 블록을 나오면 원래 OFF 로 돌린다. 앞 보완의 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1215) == {"D1", "D2"}
    assert not set(REP.REVISION_1215) & (set(REP.REVISION5) | set(REP.REVISION_1214))
    assert REP.OFF == set()
    with REP.before_revision_1215():
        assert REP.OFF == set(REP.REVISION_1215)
    assert REP.OFF == set()
    with pytest.raises(RuntimeError):
        with REP.before_revision_1215():
            raise RuntimeError
    assert REP.OFF == set()


# 2026-12-15 보완으로 바뀐 실제 건(2026-12-14 18:15 주간 마감 자료, 8개사): (종형, 담보, 보완 뒤 대표 급부ID, 보완 전 대표 급부ID, 규칙)
REV1215_CASES = (
    ("HYUNDAI_131A_4be193", "STD_IJ_SURG_SCAR", "HYUNDAI_131A_4be193_T3862b542c0e8_B3862b542",
     "HYUNDAI_131A_4be193_Ta72fcb6fc168_Ba72fcb6f", "D1"),
    ("HYUNDAI_1960_d0f094", "STD_IJ_SURG_SCAR", "HYUNDAI_1960_d0f094_Tc73bc100f881_Bc73bc100",
     "HYUNDAI_1960_d0f094_Ta72fcb6fc168_Ba72fcb6f", "D1"),
    ("HYUNDAI_1960_d0f094", "STD_DS_LIVING", "HYUNDAI_1960_d0f094_T522aaa3ccf89_B730613f8",
     "HYUNDAI_1960_d0f094_T0b2ed69d82f3_B99abf969", "D2"),
    ("MERITZ_6AFMU_00c863", "STD_DS_INJURY_TRAFFIC", "MERITZ_6AFMU_00c863_T6c866317c27c_B28423abe",
     "MERITZ_6AFMU_00c863_Tc5c98aa857b5_B890b6ae0", "D1"),
    ("MERITZ_6AFMU_00c863", "STD_DT_INJURY_TRAFFIC", "MERITZ_6AFMU_00c863_T9ae6f604a085_B9ae6f604",
     "MERITZ_6AFMU_00c863_T2cc6184f1b28_B2cc6184f", "D1"),
    ("MERITZ_6AFMU_00c863", "STD_IJ_HOSP_TRAFFIC", "MERITZ_6AFMU_00c863_T898207221b48_Bb87c4f5c",
     "MERITZ_6AFMU_00c863_Td51c6b85937c_B9a2076d2", "D1"),
    ("MERITZ_6AFMU_00c863", "STD_IJ_TX_AUTO", "MERITZ_6AFMU_00c863_T7eaff827a0c5_Bd33b6382",
     "MERITZ_6AFMU_00c863_Tcbe5e3e1c314_B4861d7ad", "D1"),
)


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1215_cases():
    """2026-12-15 보완의 실제 건: 보완 뒤 대표가 범위가 넓은 행(운전자용, 상해 월지급형, 한정 없는 상해 흉터 성형수술)이고, 보완을 끄면
    전의 대표(비운전자용, 교통상해 월지급형, 자동차사고성형수술)로 돌아간다. 주간 마감 자료가 바뀌어 급부가 없어지면 실패한다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    wrong, back = [], []
    for vid, sid, after, before, _rule in REV1215_CASES:
        rep = I.Holding(data, vid).rep(sid)
        if rep is None or rep["id"] != after:
            wrong.append((vid, sid, rep and rep["id"]))
    with REP.before_revision_1215():
        for vid, sid, after, before, _rule in REV1215_CASES:
            rep = I.Holding(data, vid).rep(sid)
            if rep is None or rep["id"] != before:
                back.append((vid, sid, rep and rep["id"]))
    assert wrong == [] and back == []


# ---------- 2026-12-22 보완(E1. 메리츠화재 개정 문서의 제외형 급부를 범위가 넓은 담보에 매핑) ----------
IHD = ("STD_HT_DX_IHD", "허혈성심장질환 진단비", "진단")
CEREBRO = ("STD_BR_DX_CEREBRO", "뇌혈관질환 진단비", "진단")
STENOSIS = ("STD_BR_DX_INFARCT_STENOSIS", "뇌경색증, 뇌혈관 협착증 진단비", "진단")


def test_row_excluding_a_narrower_disease_is_a_scope_limit():
    """E1: 담보의 병명에서 그보다 좁은 병명을 뺀 행은 범위 한정이라, 값이 같으면 범위가 넓은 행이 대표다(메리츠화재 통합간편건강보험의
    허혈성심장질환 진단비 구조. 급부역할과 금액, 감액이 모두 같아 이름 순서로 제외형 행이 앞서던 것)."""
    ihd = std(*IHD)
    c = [cand(0, "통합2대질환진단비Ⅱ(통합간편가입) 허혈성심장질환(급성심근경색증제외)진단비", "가", 100, 100, role="대등복합"),
         cand(1, "허혈성심장질환진단및치료비Ⅱ(통합간편가입) 허혈성심장질환진단비Ⅱ", "가", 100, 100, role="대등복합"),
         cand(2, "허혈성심장질환진단비Ⅱ(통합간편가입)", "가", 100, 100, role="대등복합")]
    assert C.pick_rep(c, ihd) == 1
    with REP.before_revision_1222():
        assert C.pick_rep(c, ihd) == 0          # 고치기 전: 이름 순서
    assert C.pick_rep(c[:1], ihd) == 0          # 범위가 넓은 행이 없으면 제외형 행이 그대로 대표다
    assert REP.flags("뇌혈관질환(뇌졸중 제외)", "통합2대질환 진단비", None, std(*CEREBRO))[0] == ["범위"]


def test_disease_exclusion_outside_the_cover_disease_is_not_a_scope_limit():
    """E1 이 맞지 않는 행: 담보의 병명이 아닌 병명에서 뺀 표현, 뇌와 심장을 함께 다루는 담보, 뺀 병명이 담보의 병명보다 좁지 않은 행, 뒤의
    '제외'가 다른 말을 가리키는 행."""
    assert REP.flags("뇌졸중(뇌출혈제외)", "통합2대질환 진단비", None, std(*STENOSIS))[0] == []
    both = std("STD_CV_DX", "뇌·심장질환 진단비", "진단")
    assert REP.flags("뇌혈관질환(뇌졸중제외)", "가나특약", None, both)[0] == []
    assert REP.flags("뇌혈관질환진단비", "가나특약", None, std(*CEREBRO))[0] == []
    assert REP.flags("뇌졸중진단비(뇌혈관질환제외)", "가나특약", None, std("STD_BR_DX_STROKE", "뇌졸중 진단비", "진단"))[0] == []
    assert REP.flags("뇌혈관질환통원(뇌졸중, 요양병원제외)", "가나특약", None, std("STD_BR_OUT", "뇌혈관질환 통원일당", "통원"))[0] == []


# ---------- 2026-12-24 보완(F1. 다른 질병의 진단이 먼저 확정된 뒤에만 지급하는 행) ----------
def test_row_after_another_diagnosis_is_a_scope_limit():
    """F1: 당뇨병 진단이 확정된 뒤에만 받는 금액 큰 행은 범위 한정이라, 당뇨병 진단이 없을 때 받는 행이 대표다(우체국 당뇨안심보험의
    당뇨플러스 진단특약 구조). 그 행뿐이면 그대로 대표다."""
    s = std("STD_CA_DX_GENERAL", "일반암 진단비", "진단")
    c = [cand(0, "암진단보험금(당뇨병(당화혈색소 6.5%이상)으로 진단 확정된 후)", "가", 4000, 1000, 4000.0, role="대등복합", wait=365),
         cand(1, "암진단보험금(당뇨병(당화혈색소 6.5%이상)으로 진단 확정되지 않고)", "가", 2000, 1000, 2000.0, role="대등복합", wait=90)]
    assert C.pick_rep(c, s) == 1 and C.pick_rep(c[:1], s) == 0
    assert REP.flags(c[0]["name"], "가", None, s)[0] == ["범위", "정도"] and "범위" not in REP.flags(c[1]["name"], "가", None, s)[0]
    with REP.before_revision_1224():
        assert C.pick_rep(c, s) == 0
    # 치료 담보의 치료 기간 표현과, 진단 담보 밖의 같은 표현은 한정이 아니다
    tx = std("STD_CA_TX_MAJOR", "암 주요치료비", "치료")
    assert REP.flags("암주요치료비(연간1회한,진단후10년)", "가", None, tx)[0] == []
    assert REP.flags("암으로 진단 확정된 후 암주요치료비", "가", None, tx)[0] == []


def test_revision_1224_rule_can_be_switched_off_for_comparison():
    """before_revision_1224 는 블록 안에서 F1 을 끄고, 블록을 나오면 원래 OFF 로 돌린다. 앞 보완의 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1224) == {"F1"}
    assert not set(REP.REVISION_1224) & {*REP.REVISION5, *REP.REVISION_1214, *REP.REVISION_1215, *REP.REVISION_1222}
    with pytest.raises(RuntimeError):
        with REP.before_revision_1224():
            assert REP.OFF == set(REP.REVISION_1224)
            raise RuntimeError
    assert REP.OFF == set()


def test_revision_1222_rule_can_be_switched_off_for_comparison():
    """before_revision_1222 는 블록 안에서 E1 을 끄고, 블록을 나오면 원래 OFF 로 돌린다. 앞 보완의 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1222) == {"E1"}
    assert not set(REP.REVISION_1222) & (set(REP.REVISION5) | set(REP.REVISION_1214) | set(REP.REVISION_1215))
    assert REP.OFF == set()
    with pytest.raises(RuntimeError):
        with REP.before_revision_1222():
            assert REP.OFF == set(REP.REVISION_1222)
            raise RuntimeError
    assert REP.OFF == set()


# ---------- 2026-12-29 보완(G1~G18. 화면을 20개 기관으로 넓히기 전. 권고로 정함, 실무자 미확인) ----------
def major_std(sid, name, kind, major):
    return {**std(sid, name, kind), "보장대분류": major}


# (규칙, 담보, 좁은 급부, 넓은 급부). 급부는 (급부명, 면책기간) 또는 (급부명, 면책기간, 특약명, 기준지급금액). 규칙을 끄면 좁은 급부가 대표다
REV1229_RULE_CASES = [
    ("G1", major_std("STD_IJ_DX_BURN", "화상 진단비", "진단", "상해보장"), ("특정기간화상진단비", 0), ("화상진단비", 0)),
    ("G2", major_std(*CEREBRO, "뇌혈관보장"), ("뇌관련질환진단비(협착증)", 0), ("뇌혈관질환진단비Ⅲ", 0)),
    ("G2", major_std(*CEREBRO, "뇌혈관보장"), ("20대 뇌질환 진단보험금", 0), ("뇌혈관질환 진단보험금", 0)),
    ("G2", major_std(*IHD, "심장보장"), ("주요허혈심장질환진단비Ⅱ", 0), ("허혈심장질환진단비Ⅱ", 0)),
    ("G2", major_std("STD_HT_SURG", "심장질환 수술비", "수술", "심장보장"), ("주요심장질환 수술급여금", 90), ("심장질환수술급여금", 0)),
    ("G3", major_std("STD_HT_HOSP", "심장질환 입원일당", "입원", "심장보장"), ("허혈심장질환입원일당", 90), ("심장질환입원일당", 0)),
    ("G3", major_std("STD_HT_HOSP", "심장질환 입원일당", "입원", "심장보장"), ("허혈성심질환입원비", 90), ("심장질환입원비", 0)),
    ("G4", std("STD_CM_HOSP_ICU", "중환자실 입원일당", "입원"), ("암 중환자실 입원급여금", 90), ("중환자실 입원급여금", 0)),
    ("G4", std("STD_CM_TX_REHAB", "재활치료비", "치료"), ("골절특정재활치료(연간10회한,급여)", 0), ("상해재활치료(연간15회한,급여)", 0)),
    ("G4", major_std("STD_DS_DISEASE", "질병 후유장해 보험금(지급률형)", "장해", "장해보장"), ("2대질병후유장해(3~100%)", 0), ("질병후유장해(3~100%)", 0)),
    ("G5", major_std("STD_CA_DX_METASTATIC", "전이암 진단비", "진단", "암보장"), ("11대특정전이암진단비(간편가입) 보장", 0), ("전이암진단비(간편가입)", 0)),
    ("G5", major_std("STD_CA_TX_HORMONE", "항암호르몬약물허가치료비", "치료", "암보장"),
     ("갑상선항암호르몬약물허가치료보험금", 0), ("암 항암호르몬주요약물치료보험금", 0)),
    ("G5", major_std("STD_CA_TX_RADIATION", "항암방사선치료비", "치료", "암보장"),
     ("항암방사선치료비(남성생식기관련(전립선,음경,고환)암)", 90), ("항암방사선치료비(급여, 암(기타피부암 및 갑상선암 제외))", 0)),
    ("G6", major_std("STD_SD_DX_TB", "결핵 진단비", "진단", "특정질병보장"), ("결핵질환자산정특례대상", 90), ("결핵진단", 0)),
    ("G6", major_std("STD_SD_DX_RARE_SEVERE", "희귀질환, 중증난치질환 산정특례 진단비", "진단", "특정질병보장"),
     ("중증치매산정특례대상진단비", 365), ("중증난치질환자산정특례대상진단비", 0)),
    ("G7", std("STD_CM_HOSP_DISEASE", "질병 입원일당", "입원"), ("입원생활비(요양병원제외,연간181일이상)", 90), ("입원생활비(연간180일한도)", 0)),
    ("G8", major_std("STD_IJ_DX_FRACTURE", "골절 진단비", "진단", "상해보장"), ("골절진단비(치아제외)", 90), ("골절진단비(치아포함)", 0)),
    ("G8", std("STD_CM_TX_SUTURE", "창상봉합술 치료비", "치료"), ("창상봉합술치료비(급여,안면부,연간3회한)", 0), ("창상봉합술치료비(급여,연간3회한)", 0)),
    ("G9", major_std("STD_HT_DX_SPECIFIC", "특정심장질환 진단비(통합)", "진단", "심장보장"),
     ("심혈관특정질환Ⅰ(기타심장부정맥제외)진단비", 0), ("심혈관특정질환Ⅰ진단비", 0)),
    ("G9", std("STD_CM_LIVING", "통합생활지원비(월간 한도)", "생활자금"), ("주요산정특례(암제외)치료소득지원수당", 0), ("주요산정특례치료소득지원수당", 0)),
    ("G11", std("STD_CM_SURG_TRANSPLANT_ORGAN", "5대 장기이식 수술비", "수술"), ("3대(간,폐,신장) 장기이식수술비", 0), ("5대장기이식수술비", 0)),
    ("G12", major_std("STD_CV_EXAM_IMAGING", "뇌·심장질환 영상 검사비(CT, MRI, PET, 초음파)", "검사", "뇌심장보장"),
     ("급여6대질병 진단검사지원급여금", 90), ("급여 뇌심장질환 검사급여금", 0)),
    ("G13", std("STD_CM_DX_MAJOR3", "3대질병 진단비(암, 뇌, 심장 통합)", "진단"),
     ("당뇨병 진단 후 4대질병진단보험금", 0, "특약", 200), ("당뇨병 진단 전 4대질병진단보험금", 0, "특약", 100)),
    ("G14", major_std("STD_HT_DX_SPECIFIC", "특정심장질환 진단비(통합)", "진단", "심장보장"), ("순환계질환진단비Ⅱ(3종)", 0), ("심장질환(특정Ⅰ)진단비Ⅱ", 0)),
    ("G15", std("STD_CM_TX_REHAB", "재활치료비", "치료"), ("급여 전문재활치료 보험금", 365, "치매통합치료특약"), ("급여 재활치료보험금", 0, "통합치료특약")),
    ("G16", major_std("STD_CA_DX_SEVERE", "암 산정특례 진단비", "진단", "암보장"),
     ("중증질환자(중복암 및 재등록암) 산정특례대상보장(재등록암)", 1825), ("중증질환자(신규암(유사암제외)) 산정특례대상보장", 90)),
    ("G17", major_std("STD_DS_INJURY", "상해 후유장해 보험금(지급률형)", "장해", "장해보장"), ("일반상해후유장해(20~100%)", 0), ("일반상해후유장해(3~100%)", 0)),
    ("G18", major_std("STD_CA_HOSP", "암 입원일당", "입원", "암보장"), ("암수술입원비(1일이상20일한도)", 90), ("암직접치료입원일당(1일이상180일한도)", 0)),
]


def rev1229_cands(*rows):
    return [cand(i, r[0], r[2] if len(r) > 2 else "특약", r[3] if len(r) > 3 else 100, 100, wait=r[1]) for i, r in enumerate(rows)]


@pytest.mark.parametrize("rule, s, narrow, wide", REV1229_RULE_CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(REV1229_RULE_CASES)])
def test_rev1229_narrow_row_goes_after_the_wide_row(rule, s, narrow, wide):
    """규칙마다: 범위가 좁은 급부가 뒤로 가고, 그 규칙만 끄면 좁은 급부가 대표로 돌아간다. 좁은 급부뿐이면 그대로 대표다."""
    c = rev1229_cands(narrow, wide)
    assert C.pick_rep(c, s) == 1
    assert C.pick_rep(c[:1], s) == 0
    with REP.before_revision_1229_2():          # 남성생식기 표현은 2차 보완 H3 도 본다
        REP.OFF.add(rule)
        assert C.pick_rep(c, s) == 0
    assert REP.OFF == set()
    with REP.before_revision_1229_2(), REP.before_revision_1229():
        assert C.pick_rep(c, s) == 0


def test_rev1229_every_rule_has_a_case():
    assert {c[0] for c in REV1229_RULE_CASES} == set(REP.REVISION_1229)


@pytest.mark.parametrize("s, name", [
    # G2: 담보 이름이 일부 질병이거나, 뒤에 제외나 포함이 오거나, 다른 질병의 협착증
    (major_std("STD_HT_DX_SPECIFIC", "특정심장질환 진단비(통합)", "진단", "심장보장"), "특정심장질환진단비"),
    (major_std(*CEREBRO, "뇌혈관보장"), "뇌혈관질환진단비(특정뇌혈관질환 포함)"),
    (major_std("STD_HT_SURG", "심장질환 수술비", "수술", "심장보장"), "심장질환(심장판막협착증 포함)수술비"),
    # G8: 안면부를 뺀 행
    (std("STD_CM_TX_SUTURE", "창상봉합술 치료비", "치료"), "창상봉합술치료비(안면부제외,연간3회한)"),
    # G12, G14: 담보의 병명을 함께 적은 행은 그 병명의 행이다(우체국 3대질병진단보험금, 교보생명 순환계질환 주요치료)
    (major_std("STD_BR_DX_HEMO", "뇌출혈 진단비", "진단", "뇌혈관보장"), "3대질병진단보험금(뇌출혈)"),
    (major_std("STD_HT_DX_AMI", "급성심근경색증 진단비", "진단", "심장보장"), "3대질병진단보험금(급성심근경색증)"),
    (major_std("STD_BR_SURG", "뇌혈관질환 수술비", "수술", "뇌혈관보장"), "순환계질환(뇌)주요치료(수술)보험금"),
    (major_std("STD_HT_SURG", "심장질환 수술비", "수술", "심장보장"), "순환계질환(심)주요치료(수술)보험금"),
    # G6: 산정특례 담보의 산정특례 행, 중증치매를 뺀 행
    (major_std("STD_BR_DX_SEVERE", "뇌혈관질환 산정특례 진단비", "진단", "뇌혈관보장"), "뇌혈관질환산정특례대상진단비"),
    (major_std("STD_SD_DX_RARE_SEVERE", "희귀질환, 중증난치질환 산정특례 진단비", "진단", "특정질병보장"), "난치질환자(중증치매제외) 산정특례대상진단비"),
    # G16: 신규암과 함께 주는 행. G17: 하한 3%. G18: 암 입원일당 밖의 담보
    (major_std("STD_CA_DX_SEVERE", "암 산정특례 진단비", "진단", "암보장"), "중증질환자(신규암, 중복암) 산정특례대상보장"),
    (major_std("STD_DS_INJURY", "상해 후유장해 보험금(지급률형)", "장해", "장해보장"), "상해후유장해(3~100%)"),
    (std("STD_CM_HOSP_CAREGIVER", "간병인 사용 입원일당", "입원"), "간병인사용질병수술입원일당(1-180일)"),
])
def test_rev1229_rows_that_are_not_limited(s, name):
    assert [f for f in REP.flags(name, "특약", None, s)[0] if f != "정도"] == []
    if "3~100%" in name:
        assert REP.flags(name, "특약", None, s) == ([], 0, 0.0)


def test_rev1229_group_rows_stay_before_rows_with_more_limits():
    """G4, G5, G15 는 한정 수가 같은 행끼리만 본다: 병원 등급으로 한정된 일반 급부가 질병군 급부보다 앞서지 않는다(흥국생명 전신마취 수술비).
    담보 이름에 질병군이 있거나 생활자금, 비용 담보이면 보지 않고, 병원 이름 안의 병명과 116대질병의 끝 숫자도 질병군으로 보지 않는다."""
    s = std("STD_CM_SURG_ANESTHESIA", "전신마취 수술비", "수술")
    c = rev1229_cands(("종합병원급여 전신마취치료수술급여금", 0), ("급여 전신마취6시간 이상 동반암수술급여금", 90))
    assert C.pick_rep(c, s) == 1
    assert REP._behind(c[1], s) and not REP._behind(c[0], s)
    assert not REP._behind(cand(0, "뇌혈관질환생활자금"), std("X", "통합생활지원비(월간 한도)", "생활자금"))
    assert not REP._behind(cand(0, "3대질병진단비"), std("STD_CM_DX_MAJOR3", "3대질병 진단비(암, 뇌, 심장 통합)", "진단"))
    assert not REP._behind(cand(0, "116대질병수술비Ⅴ"), std("STD_CM_SURG_CATARACT", "백내장 수술비", "수술"))
    assert not REP._behind(cand(0, "중환자실치료비(권역심뇌혈관질환센터포함)"), std("STD_CM_TX_ICU", "중환자실 치료비", "치료"))
    assert not REP._behind(cand(0, "질병입원일당(암제외)"), std("STD_CM_HOSP_DISEASE", "질병 입원일당", "입원"))


def test_revision_1229_rules_can_be_switched_off_for_comparison():
    """before_revision_1229 는 블록 안에서 G 규칙을 모두 끄고, 블록을 나오면 원래 OFF 로 돌린다. 앞 보완의 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1229) == {f"G{n}" for n in range(1, 19) if n != 10}
    assert not set(REP.REVISION_1229) & {*REP.REVISION5, *REP.REVISION_1214, *REP.REVISION_1215, *REP.REVISION_1222, *REP.REVISION_1224}
    with pytest.raises(RuntimeError):
        with REP.before_revision_1229():
            assert REP.OFF == set(REP.REVISION_1229)
            raise RuntimeError
    assert REP.OFF == set()


# (종형, 담보, 보완 뒤 대표, 보완 앞 대표, 규칙). 2026-12-29 09:23 자료에서 대표가 바뀌는 54항목 가운데 규칙과 회사를 섞어 고른 것(2026-12-29 10:50 자료에서도 같다)
REV1229_CASES = (
    ("DB_31267_24d218", "STD_CM_TX_CAREGIVER_COST", "DB_31267_24d218_T91ac134a2926_B1b895c09",
     "DB_31267_24d218_Tf8cd02a22919_Bacff2205", "G4"),
    ("DB_31267_24d218", "STD_IJ_DX_FRACTURE", "DB_31267_24d218_T261a7cae3d2e_B0e8683e1",
     "DB_31267_24d218_T37cdf19fa0b0_B43f152e8", "G8"),
    ("DB_31267_24d218", "STD_DS_INJURY", "DB_31267_24d218_T7178be27530f_B969d08a8",
     "DB_31267_24d218_T6bd13eb66ae8_B6228e61e", "G17"),
    ("DB_30633_dbb8ee", "STD_SD_DX_RARE_SEVERE", "DB_30633_dbb8ee_T2a84ad3a0449_Bfd0c6b97",
     "DB_30633_dbb8ee_Tcb6ca9163402_B05f35c07", "G6"),
    ("DB_30633_dbb8ee", "STD_CA_DX_SEVERE", "DB_30633_dbb8ee_T6090b93731d7_Beecb92d9",
     "DB_30633_dbb8ee_Ta4e21755ffab_Bb32d3ce3", "G16"),
    ("HANWHAFIRE_HWTHEHAN_03c1dd", "STD_CM_HOSP_NURSING_SVC", "HANWHAFIRE_HWTHEHAN_03c1dd_T0b872b244a1f_B734c965c",
     "HANWHAFIRE_HWTHEHAN_03c1dd_T6e3881b5c7d4_B8dd0fd37", "G7"),
    ("HANWHAFIRE_HWTHEHAN_03c1dd", "STD_CM_TX_SUTURE", "HANWHAFIRE_HWTHEHAN_03c1dd_Tadafa27d2565_Bc27aeeab",
     "HANWHAFIRE_HWTHEHAN_03c1dd_T98a17dad5ea1_B9caf2a9d", "G8"),
    ("HANWHAFIRE_HWTHEHAN_03c1dd", "STD_HT_DX_SPECIFIC", "HANWHAFIRE_HWTHEHAN_03c1dd_Td83ab651160b_Bd83ab651",
     "HANWHAFIRE_HWTHEHAN_03c1dd_Tc55cd702d2cb_Be66b4d04", "G9"),
    ("HEUNGKUKFIRE_HK4565_d1e423", "STD_DS_INJURY", "HEUNGKUKFIRE_HK4565_d1e423_T46a8be086c6f_B3e8f1cb2",
     "HEUNGKUKFIRE_HK4565_d1e423_T943bf46b4a98_Bc64f152d", "G17"),
    ("HEUNGKUKFIRE_HK4565_d1e423", "STD_CM_TX_SUTURE", "HEUNGKUKFIRE_HK4565_d1e423_Tb6a0b2759247_B3b0e919c",
     "HEUNGKUKFIRE_HK4565_d1e423_Td140da13d20e_B119b6c4f", "G8"),
    ("HEUNGKUKLIFE_P0001901_e47a6c", "STD_CA_TX_HORMONE", "HEUNGKUKLIFE_P0001901_e47a6c_T935e24904ccf_Bbb8f3b86",
     "HEUNGKUKLIFE_P0001901_e47a6c_T63d2ef1b456e_Bfa1dc48c", "G5"),
    ("HEUNGKUKLIFE_P0001901_e47a6c", "STD_HT_SURG", "HEUNGKUKLIFE_P0001901_e47a6c_T11a14c814ff4_Bc9a16d36",
     "HEUNGKUKLIFE_P0001901_e47a6c_Ta87d2455bdac_B99bf4432", "G2"),
    ("HYUNDAI_131A_4be193", "STD_SD_DX_TB", "HYUNDAI_131A_4be193_Td4282125e2d5_Bd4282125",
     "HYUNDAI_131A_4be193_Tf0a168fd237e_Bf0a168fd", "G6"),
    ("HYUNDAI_131A_4be193", "STD_CM_TX_REHAB", "HYUNDAI_131A_4be193_Ta81d2c3af6ff_B4e37a6ad",
     "HYUNDAI_131A_4be193_Tc1e86e6fd058_B3ef7f5dd", "G4"),
    ("KB_25422_b8e712", "STD_DS_DISEASE", "KB_25422_b8e712_T3d47ec61ff90_B3dd48195",
     "KB_25422_b8e712_Ta3aa5a18fad0_Bf4135962", "G17"),
    ("KB_25422_b8e712", "STD_CA_DX_METASTATIC", "KB_25422_b8e712_T1498e0e41672_Be3ea8100",
     "KB_25422_b8e712_Tf658cf14b018_B8c1d529d", "G5"),
    ("KB_25442_802f4a", "STD_SD_DX_TB", "KB_25442_802f4a_T4aeb1ded4714_B4aeb1ded",
     "KB_25442_802f4a_Tae64fd416b6e_B7544a902", "G6"),
    ("KBLIFE_331000106_2c721d", "STD_CV_EXAM_IMAGING", "KBLIFE_331000106_2c721d_T74524f6ec1fc_B5b0b26e8",
     "KBLIFE_331000106_2c721d_T7912a2cc0e8e_B7559dcc9", "G12"),
    ("MERITZ_6AFMG_dd5aa0", "STD_CM_TX_INTEGRATED", "MERITZ_6AFMG_dd5aa0_T9bd49cac5fbe_B6e5f369e",
     "MERITZ_6AFMG_dd5aa0_Tda259ab88146_B21156894", "G4"),
    ("MERITZ_6AFLT_64162a", "STD_SD_DX_RARE_SEVERE", "MERITZ_6AFLT_64162a_T19f414ec6a25_Ba20c57c0",
     "MERITZ_6AFLT_64162a_T19f414ec6a25_Bf36871db", "G6"),
    ("MERITZ_6AFLT_64162a", "STD_DS_INJURY", "MERITZ_6AFLT_64162a_Tedd412a174d1_B39efa3d1",
     "MERITZ_6AFLT_64162a_T7f9fda9d71be_B5a7a5e8d", "G17"),
    ("NHFIRE_D31185A_23fec0", "STD_HT_DX_SPECIFIC", "NHFIRE_D31185A_23fec0_Td83ab651160b_Bd83ab651",
     "NHFIRE_D31185A_23fec0_Tc55cd702d2cb_Be66b4d04", "G9"),
    ("NHFIRE_D31185A_23fec0", "STD_CA_HOSP", "NHFIRE_D31185A_23fec0_Tf79a45ad62e2_Bcb11068e",
     "NHFIRE_D31185A_23fec0_Tb0543a634263_B30b4ff24", "G18"),
    ("SAMSUNGFIRE_ZPB446030_d5f352", "STD_CM_TX_SUTURE", "SAMSUNGFIRE_ZPB446030_d5f352_T319641261b9e_Bb69fcf78",
     "SAMSUNGFIRE_ZPB446030_d5f352_T319641261b9e_B97d5b8c0", "G8"),
    # 2026-12-31 에 더한 갱신형 특약에 이름과 조건이 같은 급부가 있어 특약 차례로 그 급부가 대표다(전에는 평준형 특약의 급부)
    ("TONGYANG_DYSIMPLEBOJANG_330373", "STD_CM_HOSP_CAREGIVER", "TONGYANG_DYSIMPLEBOJANG_330373_Tb21cbcd864a8_Ba396ace8",
     "TONGYANG_DYSIMPLEBOJANG_330373_T2116ff313413_Bca657ade", "G4"),
)


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1229_cases():
    """실제 건: 보완 뒤 대표가 범위가 넓은 급부이고, 보완을 끄면 전의 대표로 돌아간다. 주간 마감 자료가 바뀌어 급부가 없어지면 실패한다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    wrong = []
    for vid, sid, after, before, rule in REV1229_CASES:
        holding = I.Holding(data, vid)
        if holding.rep(sid)["id"] != after:
            wrong.append((vid, sid, "켬"))
        REP.OFF.add(rule)
        try:
            if I.Holding(data, vid).rep(sid)["id"] != before:
                wrong.append((vid, sid, "끔"))
        finally:
            REP.OFF.discard(rule)
    assert wrong == []


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1229_recurrent_cancer_row_is_not_the_representative():
    """흥국화재 암 산정특례 진단비의 대표는 신규암 급부(면책 90일)다. G16 을 끄면 중복암 급부나, 2026-12-29 10:50 자료부터는 면책기간이 1,825일인
    재등록암 급부가 대표가 된다(자료마다 달라 앞의 대표는 급부ID 로 보지 않는다)."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    vid, sid = "HEUNGKUKFIRE_HK4565_d1e423", "STD_CA_DX_SEVERE"
    rep = I.Holding(data, vid).rep(sid)
    assert rep["id"] == "HEUNGKUKFIRE_HK4565_d1e423_Tc95d40c95d10_B5cceaa4f" and rep["wait"] == 90
    REP.OFF.add("G16")
    try:
        assert "신규암" not in I.Holding(data, vid).rep(sid)["name"]
    finally:
        REP.OFF.discard("G16")


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1229_keeps_our_representatives():
    """우체국 급부의 대표는 2026-12-29 보완으로 바뀌지 않는다."""
    data = load(SNAPSHOT, site_orgs.parse("EPOST"))

    def reps():
        out = {}
        for vid in data.variant_order:
            holding = I.Holding(data, vid)
            for sid in holding.confirmed:
                rep = holding.rep(sid)
                out[(vid, sid)] = rep and rep["id"]
        return out
    after = reps()
    with REP.before_revision_1229():
        assert after and reps() == after


# ---------- 2026-12-29 2차 보완(H1~H9. 화면 자료를 공시 문서와 표본 대조한 뒤. 권고로 정함, 실무자 미확인) ----------
CHEMO = major_std("STD_CA_TX_CHEMO", "항암약물치료비", "치료", "암보장")
CA_MAJOR = major_std("STD_CA_TX_MAJOR", "암 주요치료비", "치료", "암보장")
CA_ROBOT = major_std("STD_CA_SURG_ROBOT", "암 로봇수술비", "수술", "암보장")
CA_SMALL_SURG = major_std("STD_CA_SURG_SMALL", "소액암·유사암 수술비", "수술", "암보장")
CA_META = major_std("STD_CA_DX_METASTATIC", "전이암 진단비", "진단", "암보장")
CA_RADCHEMO = major_std("STD_CA_TX_RADCHEMO", "항암방사선·약물치료비(통합)", "치료", "암보장")
CA_HORMONE = major_std("STD_CA_TX_HORMONE", "항암호르몬약물허가치료비", "치료", "암보장")
JOINT = std("STD_CM_SURG_JOINT_REPLACE", "인공관절치환 수술비", "수술")
HT_SURG = major_std("STD_HT_SURG", "심장질환 수술비", "수술", "심장보장")
HT_HOSP = major_std("STD_HT_HOSP", "심장질환 입원일당", "입원", "심장보장")
LKL = major_std("STD_SD_SURG_LKL", "간, 폐, 신장질환 수술비", "수술", "특정질병보장")
TOP, HOSP, SELF = (REP.LIMIT_TOP_HOSPITAL, ""), (REP.LIMIT_HOSPITAL, ""), (REP.LIMIT_NON_COVERED, "")

# (규칙, 담보, 좁은 급부, 넓은 급부). 꼴은 REV1229_RULE_CASES 와 같다
REV1229_2_RULE_CASES = [
    ("H1", CHEMO, ("하이클래스 항암약물치료비(연간1회한)", 90), ("항암약물치료비(최초1회한)", 0)),
    ("H1", CHEMO, ("항암약물치료", 90, "하이클래스 암치료비특약"), ("항암약물치료", 0, "암치료비특약")),
    ("H1", CA_MAJOR, ("암 전액본인부담(비급여포함) 특정치료비", 90), ("암 특정치료비", 0)),
    ("H2", CA_MAJOR, ("상급종합병원(국립암센터 포함) 암, 대장점막내암 주요치료급여금", 90), ("종합병원암, 대장점막내암 주요치료급여금", 0)),
    ("H3", major_std("STD_CA_DX_GENERAL", "일반암 진단비", "진단", "암보장"), ("암진단비(골,피부등전신부위암)", 90), ("암진단비(유사암제외)", 0)),
    ("H3", CA_RADCHEMO, ("통합 항암치료비(뇌,중추신경계통암)", 90), ("항암치료비(유사암포함)", 0)),
    ("H9", CA_RADCHEMO, ("통합 항암치료비(남성생식기암)", 90), ("통합 항암치료비(위,식도암)", 0)),
    ("H4", CA_SMALL_SURG, ("갑상선암 수술비", 90), ("소액암 수술비", 0)),
    ("H4", CA_SMALL_SURG, ("암수술급여금(제자리암 또는 경계성종양)", 90), ("암수술급여금(기타피부암 또는 갑상선암)", 0)),
    ("H5", JOINT, ("고관절인공관절수술비", 90), ("인공관절수술비", 0)),
    ("H6", HT_SURG, ("경피적 심장판막 성형 수술보험금", 90), ("심장질환 수술보험금", 0)),
    ("H7", LKL, ("간질환 수술비", 90), ("간·폐·신장질환 수술비", 0)),
    ("H8", CA_MAJOR, ("암 치료비 지원(기가입자용)", 90), ("종합병원 암 특정치료비", 0)),
    ("H9", CA_ROBOT, ("1형(갑상선암 또는 전립선암)", 90, "비급여 암특정치료비"), ("1형(암(갑상선암, 전립선암 제외))", 0, "비급여 암특정치료비")),
    ("H9", CA_RADCHEMO, ("소액암 항암치료비", 90), ("통합 항암치료비(혈액암)", 0)),
]


@pytest.mark.parametrize("rule, s, narrow, wide", REV1229_2_RULE_CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(REV1229_2_RULE_CASES)])
def test_rev1229_2_narrow_row_goes_after_the_wide_row(rule, s, narrow, wide):
    """규칙마다: 범위가 좁은 급부가 뒤로 가고, 그 규칙만 끄면 좁은 급부가 대표로 돌아간다. 좁은 급부뿐이면 그대로 대표다."""
    c = rev1229_cands(narrow, wide)
    assert C.pick_rep(c, s) == 1
    assert C.pick_rep(c[:1], s) == 0
    REP.OFF.add(rule)
    try:
        assert C.pick_rep(c, s) == 0
    finally:
        REP.OFF.discard(rule)
    with REP.before_revision_1229_2():
        assert C.pick_rep(c, s) == 0


def test_rev1229_2_rules_can_be_switched_off_and_every_rule_has_a_case():
    assert {c[0] for c in REV1229_2_RULE_CASES} == set(REP.REVISION_1229_2) == {f"H{n}" for n in range(1, 10)}
    with pytest.raises(RuntimeError):
        with REP.before_revision_1229_2():
            assert REP.OFF == set(REP.REVISION_1229_2)
            raise RuntimeError
    assert REP.OFF == set()


@pytest.mark.parametrize("s, name", [
    (CHEMO, "항암약물치료비(급여, 비급여)"),
    (JOINT, "인공관절치환수술비(견관절,고관절,슬관절)"),
    (CA_SMALL_SURG, "암수술보험금(갑상선암, 기타피부암, 제자리암 또는 경계성종양)"),
    (CA_SMALL_SURG, "소액암(중증 갑상선암 제외) 수술비"),
    (HT_SURG, "심장질환(심장판막 포함) 수술비"),
    (LKL, "주요간폐신장질환수술보험금(간질환, 폐질환 또는 신장질환)"),
    (major_std("STD_CA_DX_TYPE", "N대 특정암 진단비", "진단", "암보장"), "남성생식기암진단비"),
])
def test_rev1229_2_rows_that_are_not_limited(s, name):
    assert [f for f in REP.flags(name, "특약", None, s)[0] if f != "정도"] == [] and REP.limits(name, "특약", None, s) == frozenset()


@pytest.mark.parametrize("s, name, rider, expected", [
    (CHEMO, "하이클래스항암약물치료비", "특약", {SELF}),
    (CHEMO, "항암약물치료비", "종합병원 비급여 암통합치료특약", {SELF, HOSP}),
    (CA_MAJOR, "상급종합병원 암주요치료비", "특약", {TOP}),
    (CA_HORMONE, "갑상선암호르몬약물치료비", "특약", {(REP.LIMIT_CANCER, "갑상선암")}),
    (CA_ROBOT, "유방암통합치료비(비급여 암로봇수술)", "특약", {(REP.LIMIT_CANCER, "유방암"), SELF}),
    (CA_META, "림프절전이암 진단비", "특약", {(REP.LIMIT_CANCER, "림프절전이암")}),
    (CA_META, "통합전이암진단비(간편)", "특약", set()),
    (CA_META, "[갱신형]전이암 및 특정암 진단비", "특약", set()),
    (HT_HOSP, "허혈심장질환 입원비", "특약", {(REP.LIMIT_DISEASE, "허혈성심장질환")}),
    (JOINT, "고관절인공관절수술비", "특약", {(REP.LIMIT_PART, "고관절")}),
    (LKL, "췌장 절제 수술비", "특약", {(REP.LIMIT_PART, "췌장")}),
    (std("STD_CM_SURG_INJURY", "상해 수술비", "수술"), "특정재해급여수술보험금", "특약", {(REP.LIMIT_OTHER, "")}),
    # 범위 한정으로 세지 않는 것: 치아만 뺀 행, 고액암의 다른 이름, 담보보다 넓게 묶은 행
    (major_std("STD_IJ_DX_FRACTURE", "골절 진단비", "진단", "상해보장"), "재해골절(치아파절제외)보험금", "특약", set()),
    (major_std("STD_CA_DX_HIGH", "고액암 진단비", "진단", "암보장"), "10대고액치료비암진단비", "특약", set()),
])
def test_limits_tell_what_part_of_the_coverage_a_row_pays(s, name, rider, expected):
    assert REP.limits(name, rider, None, s) == frozenset(expected)


def test_limit_text_lists_the_kinds_once():
    kinds = {(REP.LIMIT_CANCER, "갑상선암"), (REP.LIMIT_CANCER, "유방암"), SELF, HOSP}
    assert REP.limit_text(kinds) == "일부 암, 비급여 치료, 종합병원 이상"


# ---------- 2026-12-29 3차 보완(J1. 권고로 정함, 실무자 미확인) ----------
ARTHRITIS = std("STD_CM_SURG_ARTHRITIS", "관절염 수술비", "수술")


@pytest.mark.parametrize("name, words", [
    ("관절증(엉덩,무릎)수술비(수술1회당)", {"엉덩", "무릎"}),
    ("관절증(엉덩, 무릎)수술비(이차성 및 상세불명제외)", {"엉덩", "무릎"}),
    ("관절염(고관절·슬관절) 수술보험금", {"고관절", "슬관절"}),
])
def test_rev1229_3_arthritis_rows_for_some_joints_are_limited(name, words):
    """J1: 관절염 담보에서 관절증, 관절염 뒤 괄호에 관절 부위만 적힌 급부는 일부 부위 한정이고 한정 없는 급부 뒤로 간다. 끄면 앞의 결과다."""
    assert REP.flags(name, "특약", None, ARTHRITIS)[0] == ["범위"]
    assert REP.limits(name, "특약", None, ARTHRITIS) == {(REP.LIMIT_PART, w) for w in words}
    c = rev1229_cands((name, 90), ("관절염수술보험금", 0))
    assert C.pick_rep(c, ARTHRITIS) == 1 and C.pick_rep(c[:1], ARTHRITIS) == 0
    with REP.before_revision_1229_3():
        assert REP.limits(name, "특약", None, ARTHRITIS) == frozenset() and C.pick_rep(c, ARTHRITIS) == 0


@pytest.mark.parametrize("s, name", [
    (ARTHRITIS, "관절염수술보험금(관절염)"),
    (ARTHRITIS, "관절염 수술자금(관절염Ⅱ)"),
    (ARTHRITIS, "관절증(무릎 제외)수술비"),
    (ARTHRITIS, "관절증수술비(수술1회당)"),
    # 담보 자체가 부위별 손상을 다루거나 관절염이 아닌 담보는 보지 않는다
    (std("STD_IJ_SURG_SITE", "특정부위 손상 수술비(관절, 척추, 힘줄)", "수술"), "상해 관절(무릎·고관절) 손상 수술비"),
    (std("STD_CM_SURG_DISEASE", "질병 수술비", "수술"), "관절증(엉덩,무릎)수술비"),
])
def test_rev1229_3_rows_that_are_not_limited(s, name):
    assert REP.flags(name, "특약", None, s)[0] == [] and REP.limits(name, "특약", None, s) == frozenset()


def test_rev1229_3_can_be_switched_off():
    assert set(REP.REVISION_1229_3) == {"J1"}
    with pytest.raises(RuntimeError):
        with REP.before_revision_1229_3():
            assert REP.OFF == {"J1"}
            raise RuntimeError
    assert REP.OFF == set()


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1229_3_only_touches_the_arthritis_rows():
    """20개 기관의 대표 급부는 3차 보완으로 바뀌지 않고, 보장 범위 한정이 새로 생긴 대표 급부는 관절증(엉덩,무릎) 수술비뿐이다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))

    def reps():
        out = {}
        for vid in data.variant_order:
            h = I.Holding(data, vid)
            for sid in h.confirmed:
                rep = h.rep(sid)
                if rep:
                    out[vid, sid] = (rep["id"], rep["name"], I.coverage_limits(data, rep))
        return out
    after = reps()
    with REP.before_revision_1229_3():
        before = reps()
    changed = {k for k in after if after[k] != before[k]}
    assert changed and {k[1] for k in changed} == {"STD_CM_SURG_ARTHRITIS"}
    for k in changed:
        assert after[k][0] == before[k][0] and after[k][1].startswith("관절증(엉덩,무릎)수술비")
        assert before[k][2] == frozenset() and {x for x, _ in after[k][2]} == {REP.LIMIT_PART}


# ---------- 2026-12-31 보완(K1~K17. 권고로 정함, 실무자 미확인) ----------
DISABILITY = major_std("STD_DB_INJURY", "상해 후유장해 보험금(지급률형)", "장해", "장해보장")
DEMENTIA_DX = major_std("STD_DM_DX_SEVERE", "중증치매 진단비", "진단", "치매간병보장")
IMAGING = std("STD_CM_EXAM_IMAGING", "영상 검사비(CT, MRI, PET)", "검사")


def test_revision_1231_rules_can_be_switched_off_for_comparison():
    """before_revision_1231 은 블록 안에서 K 규칙을 모두 끄고, 블록을 나오면 원래 OFF 로 돌린다. 앞 보완의 규칙과 열쇠가 겹치지 않는다."""
    assert set(REP.REVISION_1231) == {f"K{n}" for n in range(1, 18)}
    assert not set(REP.REVISION_1231) & {*REP.REVISION5, *REP.REVISION_1214, *REP.REVISION_1215, *REP.REVISION_1222, *REP.REVISION_1224,
                                         *REP.REVISION_1229, *REP.REVISION_1229_2, *REP.REVISION_1229_3, *I.REVISION_1231}
    with pytest.raises(RuntimeError):
        with REP.before_revision_1231():
            assert REP.OFF == set(REP.REVISION_1231)
            raise RuntimeError
    assert REP.OFF == set()


def test_disability_row_below_80_percent_is_limited_but_keeps_its_order():
    """K3: 80% 미만만 보장하는 급부는 한정의 종류로만 세고 대표를 고르는 순서는 바꾸지 않는다(80% 이상 급부가 대표가 되지 않음)."""
    below, above = "일반상해후유장해(80%미만)", "일반상해후유장해(80%이상)"
    assert REP.limits(below, "특약", None, DISABILITY) == {(REP.LIMIT_RATE, "")}
    assert REP.limits("일반상해후유장해(80% 미만)", "특약", None, DISABILITY) == {(REP.LIMIT_RATE, "")}
    assert REP.flags(below, "특약", None, DISABILITY)[0] == [] and REP.limits(above, "특약", None, DISABILITY) == frozenset()
    assert REP.limit_text({(REP.LIMIT_RATE, "")}) == "장해지급률 80% 미만"
    c = rev1229_cands((above, 0), (below, 0))
    assert C.pick_rep(c, DISABILITY) == 1
    # 담보 자체가 지급률의 구간인 담보와 장해가 아닌 담보에서는 보지 않는다
    for s in (major_std("STD_DB_X", "재해 장해보험금(지급률 3% 이상 50% 미만)", "장해", "장해보장"), std("STD_X", "상해 진단비", "진단")):
        assert REP.limits(below, "특약", None, s) == frozenset()
    with REP.before_revision_1231():
        assert REP.limits(below, "특약", None, DISABILITY) == frozenset() and C.pick_rep(c, DISABILITY) == 1


def test_imaging_exam_prefers_the_disease_row():
    """K5: 영상 검사비는 금액이 같아도 질병 급부가 대표다. 질병 급부가 없으면 상해 급부 그대로다."""
    c = rev1229_cands(("상해CT검사비", 0), ("질병CT검사비", 0))
    assert C.pick_rep(c, IMAGING) == 1 and C.pick_rep(c[:1], IMAGING) == 0
    other = std("STD_CM_EXAM_OTHER", "내시경 검사비", "검사")
    assert C.pick_rep(c, other) == 0                                     # 다른 담보의 순서는 그대로
    with REP.before_revision_1231():
        assert C.pick_rep(c, IMAGING) == 0


def test_dementia_row_limited_to_alzheimer_goes_after_the_general_row():
    """K6: 치매 진단 담보에서 알츠하이머로 한정한 급부는 뒤로 가고 한정의 종류는 일부 질병이다. 그런 급부뿐이면 그대로 대표다."""
    name = "가나알츠하이머치매진단보험금(중증 알츠하이머 치매상태)"
    c = rev1229_cands((name, 0), ("치매진단보험금(중증치매상태)", 0))
    assert C.pick_rep(c, DEMENTIA_DX) == 1 and C.pick_rep(c[:1], DEMENTIA_DX) == 0
    assert REP.limits(name, "특약", None, DEMENTIA_DX) == {(REP.LIMIT_DISEASE, REP.ALZHEIMER)}
    drug = std("STD_DM_TX_DRUG", "표적치매약물 허가치료비", "치료")
    assert REP.flags("표적치매약물허가치료비(최경증치매, 경증알츠하이머치매)", "특약", None, drug)[0] == []
    with REP.before_revision_1231():
        assert C.pick_rep(c, DEMENTIA_DX) == 0 and REP.limits(name, "특약", None, DEMENTIA_DX) == frozenset()


def test_rider_whose_parts_make_the_whole_coverage_is_not_limited(monkeypatch):
    """K4: 목록의 (특약, 담보)이면 세부보장 하나인 대표 급부의 일부 암, 일부 부위 한정을 빼고, 병원 등급과 비급여 한정은 남긴다. 목록에 없는
    특약과 목록에 있어도 다른 담보의 급부는 그대로다. 지급 형태의 글에 세부보장별을 적고 비교에 쓰는 값은 그대로다."""
    monkeypatch.setitem(REP.WHOLE_PARTS, CA_META["표준담보ID"], {"T1": "시험"})
    data = Data.__new__(Data)
    data.riders, data.std = {"T1": {"원시특약명": "전이암특약"}, "T2": {"원시특약명": "전이암특약"}}, {CA_META["표준담보ID"]: CA_META, CHEMO["표준담보ID"]: CHEMO}

    def v(tid, name, s=CA_META, limit="최초 1회한"):
        return {"tid": tid, "name": name, "std": s["표준담보ID"], "limit": limit}
    part = {(REP.LIMIT_CANCER, "림프절전이암")}
    assert I.coverage_limits(data, v("T1", "림프절전이암 진단비")) == frozenset()
    assert I.coverage_limits(data, v("T1", "상급종합병원 림프절전이암 진단비")) == {TOP}
    assert I.coverage_limits(data, v("T2", "림프절전이암 진단비")) == part
    assert I.coverage_limits(data, v("T1", "갑상선암 항암약물치료비", CHEMO)) == {(REP.LIMIT_CANCER, "갑상선암")}
    for limit, text in (("최초 1회한", "세부보장별 최초 1회"), ("연간 1회한", "세부보장별 연간 1회"), ("수술 1회당", "수술 1회당")):
        mine, plain = I.view_tags(v("T1", "림프절전이암 진단비", limit=limit)), I.view_tags(v("T2", "림프절전이암 진단비", limit=limit))
        assert I.tag_text(mine) == text and [t.key for t in mine] == [t.key for t in plain] and "세부보장별" not in I.tag_text(plain)
    with REP.before_revision_1231():
        assert I.coverage_limits(data, v("T1", "림프절전이암 진단비")) == part
        assert I.tag_text(I.view_tags(v("T1", "림프절전이암 진단비"))) == "최초 1회"


def test_chemoradiation_rider_with_parts_is_represented_by_the_uncut_part(monkeypatch):
    """K4: 항암방사선·약물치료비(통합)의 목록 특약은 고른 대표에 감액이 있고 같은 특약에 면책이 같고 감액 없는 세부보장이 있으면 그 급부가 대표다."""
    s = major_std(REP.CHEMORADIO, "항암방사선·약물치료비(통합)", "치료", "암보장")
    monkeypatch.setitem(REP.WHOLE_PARTS, REP.CHEMORADIO, {"T1": "시험"})

    def rows(tid, *free):
        cut = {**cand(0, "가나통합치료비 1종 : 유방암", pay=100, base=100, tid=tid, wait=90), "red": [[12, 0.5]]}
        return [cut] + [cand(i, f"가나통합치료비 {i}종 : 위암", pay=100, base=100, tid=t, wait=w) for i, (t, w) in enumerate(free, 2)]
    assert C.pick_rep(rows("T1", ("T1", 90)), s) == 2
    assert C.pick_rep(rows("T1", ("T9", 90), ("T1", 0)), s) == 0            # 다른 특약이나 면책이 다른 세부보장은 쓰지 않는다
    assert C.pick_rep(rows("T9", ("T9", 90)), s) == 0                        # 목록에 없는 특약
    with REP.before_revision_1231():
        assert C.pick_rep(rows("T1", ("T1", 90)), s) == 0


# K7~K14(행 추가 뒤 좁거나 조건이 붙은 급부가 대표가 된 것을 조사해 더함)
TARGET = major_std("STD_CA_TX_TARGET", "표적항암약물허가치료비", "치료", "암보장")
TYPES = major_std("STD_CA_DX_SPECIFIC", "N대 특정암 진단비", "진단", "암보장")
MAJOR_HOSP = std("STD_CM_HOSP_MAJOR", "주요 질병 입원일당", "입원")
MAJOR_SURG = std("STD_CM_SURG_MAJOR", "주요 질병 수술비", "수술")
CAREGIVER = std("STD_CM_HOSP_CAREGIVER", "간병인 사용 입원일당", "입원")
CHRONIC = major_std("STD_SD_TX_CHRONIC_DRUG", "만성질환 약물치료비", "치료", "특정질병보장")
PARTICLE = major_std("STD_CA_TX_PARTICLE", "항암양성자·중입자방사선치료비", "치료", "암보장")
PART_DISEASE, OTHER_PART = (REP.LIMIT_DISEASE, ""), (REP.LIMIT_OTHER, "")

# (규칙, 담보, 좁은 급부, 넓은 급부, 좁은 급부의 한정 종류). 꼴은 REV1229_RULE_CASES 와 같다
REV1231_RULE_CASES = [
    ("K7", TARGET, ("표적항암약물허가치료(주사제 외)", 90), ("표적항암약물허가치료", 0), set()),
    ("K7", TARGET, ("표적항암약물허가치료(치료당)", 90), ("표적항암약물허가치료(연간1회한)", 0), set()),
    ("K8", TARGET, ("표적항암약물허가치료비 연간 약물종류 2종 이상", 90), ("표적항암약물허가치료비", 0), {OTHER_PART}),
    ("K8", TARGET, ("표적항암약물허가치료비(2종 및 3종이상)", 90), ("표적항암약물허가치료비", 0), {OTHER_PART}),
    ("K9", TYPES, ("특정유전자변이 동반 가나암 진단보험금", 0, "특약", 100), ("가나암 진단보험금", 0, "특약", 20), {OTHER_PART}),
    ("K10", MAJOR_HOSP, ("성대관련질환 입원급여금", 0, "특약", 2), ("가나대 질병 입원비", 0, "특약", 1), {PART_DISEASE}),
    ("K10", MAJOR_SURG, ("하지정맥류 수술급여금", 0, "특약", 50), ("가나대 질병 수술비", 0, "특약", 20), {PART_DISEASE}),
    ("K13", LKL, ("주요간질환수술보험금(주요 간질환, 주요 폐질환 또는 주요 신장질환)", 90), ("간질환, 폐질환 또는 신장질환 수술비", 0), {PART_DISEASE}),
    ("K14", CHRONIC, ("이상지질혈증 약물치료보험금", 0, "특약", 100), ("고혈압 약물치료보험금", 0, "특약", 10), set()),
    ("K15", PARTICLE, ("항암양성자방사선치료보험금", 90), ("항암중입자방사선치료보험금", 0), set()),
    ("K15", PARTICLE, ("계속받는 항암양성자방사선치료비", 90, "특약", 200), ("항암중입자방사선치료비", 0, "특약", 100), set()),
]


@pytest.mark.parametrize("rule, s, narrow, wide, kinds", REV1231_RULE_CASES, ids=[f"{c[0]}-{i}" for i, c in enumerate(REV1231_RULE_CASES)])
def test_rev1231_narrow_row_goes_after_the_wide_row(rule, s, narrow, wide, kinds):
    """규칙마다: 좁거나 조건이 붙은 급부가 뒤로 가고 그 규칙만 끄면 대표로 돌아간다. 그런 급부뿐이면 그대로 대표다. 한정의 종류도 규칙과 함께
    없어진다(대표가 되면 insights 의 S2 가 비교에서 뺀다. K7, K14, K15 는 순서만 정한다)."""
    c = rev1229_cands(narrow, wide)
    assert C.pick_rep(c, s) == 1 and C.pick_rep(c[:1], s) == 0
    assert REP.limits(narrow[0], "특약", None, s) == kinds and REP.limits(wide[0], "특약", None, s) == frozenset()
    REP.OFF.add(rule)
    try:
        assert C.pick_rep(c, s) == 0 and REP.limits(narrow[0], "특약", None, s) == frozenset()
    finally:
        REP.OFF.discard(rule)


@pytest.mark.parametrize("s, name", [
    # 약물종류 1종 이상은 약을 쓰면 모두 지급한다. 'N종' 표기와 개수가 아닌 '및'은 개수 조건이 아니다
    (TARGET, "표적항암약물허가치료비 연간 약물종류 1종 이상"),
    (TARGET, "표적항암약물허가치료자금(2종)"),
    (TYPES, "유전자검사 지원 가나암 진단보험금"),
    # 여러 질병을 묶은 급부와, 한 질병만 다루는 담보의 급부
    (MAJOR_SURG, "3대다빈도질병(하지정맥류 포함) 수술비"),
    (std("STD_CM_SURG_VDT", "VDT질환 수술비(손목터널증후군, 힘줄, 연조직 질환)", "수술"), "손목터널증후군 수술급여금"),
    # 담보 이름에 질병군이 있거나 급부가 모든 질병을 보장하면 질병군 한정이 아니다
    (std("STD_CM_HOSP_MAJOR3", "3대질병 입원일당(암, 뇌, 심장 통합)", "입원"), "주요3대질환 입원급여금"),
    (CAREGIVER, "입원간병인사용급여금(요양병원 제외)"),
    (std("STD_CM_LIVING_PREMIUM", "보험료 납입지원금", "생활자금"), "3대질병보험료납입지원금"),
    (LKL, "주요간폐신장질환수술보험금(간질환, 폐질환 또는 신장질환)"),
    (major_std("STD_SD_HOSP_LKL", "간, 폐, 신장질환 입원일당", "입원", "특정질병보장"), "입원보험금(주요 간질환, 주요 폐질환 또는 주요 신장질환)"),
])
def test_rev1231_rows_that_are_not_limited(s, name):
    assert REP.flags(name, "특약", None, s)[0] == [] and REP.limits(name, "특약", None, s) == frozenset()


def test_heavy_ion_row_goes_first_only_among_the_rows_limited_alike():
    """K15: 중입자 급부가 더 좁으면(비급여 전용) 양성자 급부가 그대로 대표이고, 양성자 급부만 있거나 다른 담보이면 순서가 바뀌지 않는다. 양성자와
    중입자를 함께 적은 급부는 중입자 급부로 본다."""
    proton, heavy = "항암양성자방사선치료비", "항암중입자방사선치료비"
    assert C.pick_rep(rev1229_cands((proton, 0), (heavy, 0)), PARTICLE) == 1
    assert C.pick_rep(rev1229_cands((proton, 0), (heavy + "(비급여)", 0)), PARTICLE) == 0
    only = rev1229_cands((proton, 90), ("계속받는 " + proton, 0))
    assert C.pick_rep(only, PARTICLE) == 0
    with REP.before_revision_1231():
        assert C.pick_rep(only, PARTICLE) == 0
    assert C.pick_rep(rev1229_cands((proton, 90), ("항암양성자·중입자방사선치료비", 0)), PARTICLE) == 1
    assert C.pick_rep(rev1229_cands((proton, 90), (heavy, 0)), TARGET) == 0


def test_split_drug_rows_keep_their_order_where_the_coverage_is_paid_per_treatment():
    """K7: 치료당 지급하는 담보와 암보장 밖의 담보에서는 주사제, 치료당 표기를 보지 않는다."""
    c = rev1229_cands(("가나치료비(치료당)", 90), ("가나치료비", 0))
    for s in (major_std("STD_CA_TX_CHEMORADIO_PER", "항암방사선·약물치료비(치료당)", "치료", "암보장"),
              major_std("STD_DM_TX_TARGET", "표적치매약물 허가치료비", "치료", "치매간병보장")):
        assert C.pick_rep(c, s) == 0
    assert C.pick_rep(c, TARGET) == 1


# K16, K17(2027-01-02 현대해상 약관으로 급부를 더하고 매핑을 고친 뒤)
INTENSITY = major_std("STD_CA_TX_IMRT", "항암 세기조절방사선치료비", "치료", "암보장")
RADIO = major_std("STD_CA_TX_RADIO", "항암방사선치료비", "치료", "암보장")
SPLIT_RIDER = "항암방사선(세기조절)치료(치료당,진단후10년)"


@contextmanager
def rule_off(code):
    REP.OFF.add(code)
    try:
        yield
    finally:
        REP.OFF.discard(code)


def test_rider_paid_per_treatment_goes_after_the_rider_paid_once():
    """K16: 급부명에는 암의 종류만 있고 치료당은 특약명에만 있는 급부도 뒤로 간다. 그런 급부뿐이면 그대로 대표이고 한정으로 세지 않는다."""
    c = rev1229_cands(("기타피부암및갑상선암 제외", 90, SPLIT_RIDER), ("항암방사선(세기조절)치료(암)", 0, "항암방사선(세기조절)치료"))
    assert C.pick_rep(c, INTENSITY) == 1 and C.pick_rep(c[:1], INTENSITY) == 0
    assert REP.flags(c[0]["name"], SPLIT_RIDER, None, INTENSITY)[0] == [] and REP.limits(c[0]["name"], SPLIT_RIDER, None, INTENSITY) == frozenset()
    # 전용 급부가 더 좁으면(비급여 전용) 치료당 급부가 그대로 대표다
    narrow = rev1229_cands(("기타피부암및갑상선암 제외", 0, SPLIT_RIDER), ("항암방사선(세기조절)치료(비급여)", 0, "항암방사선(세기조절)치료"))
    assert C.pick_rep(narrow, INTENSITY) == 0
    with rule_off("K16"):
        assert C.pick_rep(c, INTENSITY) == 0
    with rule_off("K7"):                      # 급부명을 보는 규칙과 따로 끈다
        assert C.pick_rep(c, INTENSITY) == 1


@pytest.mark.parametrize("s, rider", [
    (major_std("STD_CA_TX_CHEMORADIO_PER", "항암방사선·약물치료비(치료당)", "치료", "암보장"), "항암약물치료(치료당)"),   # 담보 이름에 치료당
    (major_std("STD_DM_TX_TARGET", "표적치매약물 허가치료비", "치료", "치매간병보장"), "표적치매약물치료(치료당)"),   # 암보장 밖
    (major_std("STD_CA_SURG", "암 수술비", "수술", "암보장"), "가나암수술(치료당)"),                          # 수술 1회당 지급하는 수술 담보
    (INTENSITY, "항암방사선(세기조절)치료(주사제)"),                                                         # 특약명의 주사제는 보지 않음
    (INTENSITY, "항암방사선(세기조절)치료(치료별 연간1회한)"),                                               # 치료마다 한 해에 한 번
])
def test_rider_names_that_do_not_split_the_benefit_per_treatment(s, rider):
    assert C.pick_rep(rev1229_cands(("가나급부", 90, rider), ("가나급부", 0)), s) == 0


@pytest.mark.parametrize("s, name, dedicated", [(CHEMO, "항암약물치료", "항암약물치료Ⅱ"), (RADIO, "항암방사선치료", "항암방사선치료Ⅱ")])
def test_dedicated_rider_goes_before_the_part_of_a_major_treatment_rider(s, name, dedicated):
    """K17: 전용 특약의 급부가 있으면 주요치료비 특약의 세부 급부가 면책이나 이름 순서로 앞서지 않는다. 특약명의 공백은 보지 않는다."""
    major = "가나암 주요 치료비Ⅲ(연간1회한)"
    c = rev1229_cands((f"주요치료({name})", 90, major), (f"{name}(암)", 0, dedicated))
    assert C.pick_rep(c, s) == 1 and C.pick_rep(c[:1], s) == 0
    with rule_off("K17"):
        assert C.pick_rep(c, s) == 0
    # 지급률이 낮아도 전용 특약이 먼저다(금액 없는 급부를 뒤로 보내는 A9 바로 다음에서 정한다)
    assert C.pick_rep(rev1229_cands((name, 90, major, 100), (name, 0, dedicated, 20)), s) == 1
    # 전용 특약의 급부가 더 좁으면(비급여 전용, 상급종합병원, 일부 암) 주요치료비 특약의 급부가 그대로 대표다
    for narrow in (f"하이클래스{name}", f"상급종합병원 {name}", f"전이암{name}"):
        assert C.pick_rep(rev1229_cands((name, 0, major), (narrow, 0, dedicated)), s) == 0


@pytest.mark.parametrize("s, name, dedicated", [(CHEMO, "항암약물치료", "항암약물치료비"), (RADIO, "항암방사선치료", "항암방사선치료비")])
def test_dedicated_rider_without_an_amount_does_not_push_back_the_paid_major_treatment_row(s, name, dedicated):
    """K17 과 A9: 전용 특약의 급부가 모두 기준지급금액이 없으면(롯데손해보험 항암방사선치료비의 차등지급 급부) 금액이 있는 주요치료비 특약의 급부가 그대로 대표다."""
    major = "가나암주요치료비(연간1회한)"
    c = rev1229_cands((f"{name}(연간1회한)", 0, major), (f"{name}비", 90, dedicated, None))
    assert C.pick_rep(c, s) == 0 and C.pick_rep(c[1:], s) == 1
    with rule_off("K17"):
        assert C.pick_rep(c, s) == 0
    # 적용하지 않을 때는 다른 특약과 주요치료비 특약의 순서도 바꾸지 않는다
    other = rev1229_cands((name, 90, major), (name, 0, "가나암통합치료특약"), (name, 90, dedicated, None))
    assert C.pick_rep(other, s) == 0
    # 전용 특약에 금액이 있는 급부와 없는 급부가 함께 있으면 적용하고, 금액이 있는 전용 특약의 급부가 대표다
    both = rev1229_cands((name, 90, major), (name, 90, dedicated, None), (f"{name}(암)", 0, dedicated))
    assert C.pick_rep(both, s) == 2
    # 금액이 있는 전용 특약의 급부가 더 좁아 뒤에 있어도(롯데손해보험 항암약물치료비), 금액이 없는 전용 특약의 급부가 금액이 있는 주요치료비 특약의 급부를 앞서지 않는다
    narrow = rev1229_cands((name, 0, major), (name, 90, dedicated, None), (f"하이클래스{name}", 0, dedicated))
    assert C.pick_rep(narrow, s) == 0
    # 주요치료비 특약의 급부도 금액이 없으면 A9 가 순서를 정하지 않고 K17 도 적용하지 않는다(면책, 이름 같은 뒤의 순서로 정함)
    assert C.pick_rep(rev1229_cands((name, 90, major, None), (name, 0, dedicated, None)), s) == 0


@pytest.mark.parametrize("s, riders, best", [
    (CHEMO, ("가나암주요치료비", "가나암통합치료특약"), 0),                    # 전용 특약이 아닌 다른 특약
    (CHEMO, ("가나암주요치료비", "항암방사선치료특약"), 0),                    # 다른 치료의 전용 특약
    (CHEMO, ("가나암진단및치료비", "항암약물치료특약"), 0),                    # 주요치료비 특약이 아니면 순서를 바꾸지 않는다
    (CHEMO, ("가나암주요치료비(항암약물)", "가나암주요치료비"), 0),              # 이름에 약물이 있어도 주요치료비 특약이면 전용 특약이 아니다
    (CHEMO, ("가나암주요치료비", "항암약물·방사선치료특약"), 1),                # 항암약물과 항암방사선을 함께 보장하는 특약
    (TARGET, ("가나암주요치료비", "표적항암약물허가치료특약"), 0),              # 두 담보 밖
    (CA_MAJOR, ("가나암주요치료비", "항암약물치료특약"), 0),
])
def test_dedicated_rider_rule_reads_only_the_two_coverages(s, riders, best):
    c = rev1229_cands(*((n, w, r) for n, w, r in zip(("가나급부", "가나급부"), (90, 0), riders)))
    assert C.pick_rep(c, s) == best


def test_disease_group_row_of_a_general_coverage_is_limited_but_keeps_its_order():
    """K11: 공통보장 담보에서 질병군으로 좁혀진 급부는 한정의 종류로만 센다. 순서는 G4 가 정하므로 병원 등급으로 한정된 일반 급부보다 앞에 남는다."""
    name = "주요3대질환 입원간병인사용급여금(요양병원 제외)"
    assert REP.flags(name, "특약", None, CAREGIVER)[0] == [] and REP.limits(name, "특약", None, CAREGIVER) == {PART_DISEASE}
    c = rev1229_cands((name, 90), ("입원간병인사용급여금(요양병원 제외)", 0))
    assert C.pick_rep(c, CAREGIVER) == 1 and C.pick_rep(c[:1], CAREGIVER) == 0
    assert C.pick_rep(rev1229_cands((name, 0), ("종합병원 입원간병인사용급여금", 0)), CAREGIVER) == 0
    with REP.before_revision_1231():
        assert REP.limits(name, "특약", None, CAREGIVER) == frozenset() and C.pick_rep(c, CAREGIVER) == 1


def test_every_cancer_other_than_the_named_ones_is_read_as_the_whole():
    """K12: '기타피부암 및 갑상선암 이외의 암'은 그 암을 뺀 암 전체다. '초기 이외의 갑상선암'은 갑상선암만 주는 급부 그대로다."""
    name, small = "가나호르몬치료비(기타피부암 및 갑상선암이외의 암)", "가나호르몬치료비(기타피부암 및 갑상선암)"
    assert REP.limits(name, "특약", None, CA_HORMONE) == frozenset() and REP.flags(name, "특약", None, CA_HORMONE)[0] == []
    c = rev1229_cands((small, 90), (name, 0))
    assert C.pick_rep(c, CA_HORMONE) == 1
    assert REP.limits("가나호르몬치료비(초기 이외의 갑상선암)", "특약", None, CA_HORMONE) == {(REP.LIMIT_CANCER, "갑상선암")}
    with REP.before_revision_1231():
        assert {k for k, _ in REP.limits(name, "특약", None, CA_HORMONE)} == {REP.LIMIT_CANCER} and C.pick_rep(c, CA_HORMONE) == 0


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1231_representatives():
    """20개 기관에서 2026-12-31 보완(K1~K17)으로 대표 급부가 바뀌는 것은 흥국생명 두 종형의 항암방사선·약물치료비(통합), 한화손해보험 영상 검사비, 미래에셋생명
    경증과 중증 치매 진단비(K6. 2026-12-31 매핑 결정으로 알츠하이머 한정 급부가 함께 확정됨)와, 같은 날 급부 행을 더한 뒤 좁거나 조건이 붙은 급부가 대표가 되던
    현대해상과 메리츠화재 표적항암약물허가치료비(K7, K8), 삼성생명 N대 특정암 진단비(K9), 교보생명 주요 질병 입원일당(K10)과 만성질환 약물치료비(K14),
    양성자 급부와 중입자 급부가 따로 있는 14개사의 항암양성자·중입자방사선치료비(K15), 2027-01-02 에 더한 현대해상 항암 세기조절방사선치료비(K16)와 주요치료비 특약의
    세부 급부가 전용 특약의 급부를 앞서던 세 회사의 항암약물치료비와 항암방사선치료비(K17)뿐이다. K17 뒤에는 이 세 회사의 대표가 모두 전용 특약의 급부다.
    한정 없는 전용 특약의 급부에 기준지급금액이 없는 롯데손해보험은 대표가 바뀌지 않는다(A9). K15 뒤에는 중입자 급부가 있는 종형의 대표가 모두 중입자 급부다.
    한정이 바뀌는 우체국 대표 급부는 하나로OK보험의 간, 폐, 신장질환 수술비(K13)뿐이다. 목록(WHOLE_PARTS)의 특약은 모두 자료에 있다."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    assert not {t for rows in REP.WHOLE_PARTS.values() for t in rows} - set(data.riders)
    vids, _ = I.base_variants(data)

    def reps():
        out = {}
        for vid in vids:
            h = I.Holding(data, vid)
            for sid in h.confirmed:
                if (rep := h.rep(sid)):
                    out[vid, sid] = (rep["id"], I.coverage_limits(data, rep))
        return out
    after = reps()
    with REP.before_revision_1231():
        before = reps()
    moved = {(k[0].split("_")[0], k[1]) for k in after if after[k][0] != before[k][0]}
    assert moved == {("HEUNGKUKLIFE", REP.CHEMORADIO), ("HANWHAFIRE", "STD_CM_EXAM_IMAGING"),
                     ("MIRAEASSET", "STD_DM_DX_MILD"), ("MIRAEASSET", "STD_DM_DX_SEVERE"),
                     ("HYUNDAI", "STD_CA_TX_TARGET"), ("MERITZ", "STD_CA_TX_TARGET"), ("SAMSUNGLIFE", "STD_CA_DX_SPECIFIC"),
                     ("KYOBO", "STD_CM_HOSP_MAJOR"), ("KYOBO", "STD_SD_TX_CHRONIC_DRUG"),
                     ("HYUNDAI", "STD_CA_TX_IMRT"),
                     *((org, sid) for org in ("HANWHALIFE", "HYUNDAI", "SAMSUNGLIFE") for sid in REP.DEDICATED),
                     *((org, PARTICLE["표준담보ID"]) for org in (
                         "DB", "HANWHAFIRE", "HEUNGKUKFIRE", "HEUNGKUKLIFE", "HYUNDAI", "KBLIFE", "KYOBO", "LOTTE", "METLIFE", "MIRAEASSET",
                         "NHFIRE", "SAMSUNGFIRE", "SHINHANLIFE", "TONGYANG"))}
    named = {vid: (data.benefits[bid]["원시급부명"], [v["name"] for v in I.Holding(data, vid).confirmed[sid]])
             for (vid, sid), (bid, _) in after.items() if sid == PARTICLE["표준담보ID"]}
    assert all("중입자" in rep or not any("중입자" in x for x in names) for rep, names in named.values())
    assert {vid for vid, (rep, _) in named.items() if "중입자" not in rep} == {"NHFIRE_D313754_c624db"}      # 양성자 급부만 있다
    rider = {k: REP.ns(data.riders[data.benefits[after[k][0]]["특약ID"]]["원시특약명"]) for k in after if k[1] in REP.DEDICATED and after[k][0] != before[k][0]}
    assert len(rider) == 14 and all(REP.DEDICATED[k[1]] in r and REP.BUNDLE not in r for k, r in rider.items())
    ours = {k: (before[k], after[k]) for k in after if after[k] != before[k] and k[0].startswith("EPOST")}
    assert {k[1] for k in ours} == {REP.LKL_SURGERY} and len(ours) == 2
    assert all(b[0] == a[0] and b[1] == frozenset() and a[1] == {PART_DISEASE} for b, a in ours.values())


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_revision_1229_2_keeps_our_representatives_and_limits():
    """우체국 급부의 대표는 2차 보완으로 바뀌지 않는다."""
    data = load(SNAPSHOT, site_orgs.parse("EPOST"))

    def reps():
        return {(vid, sid): (I.Holding(data, vid).rep(sid) or {}).get("id") for vid in data.variant_order
                for sid in I.Holding(data, vid).confirmed}
    after = reps()
    with REP.before_revision_1229_2():
        assert after and reps() == after


@pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="스냅샷이 없음")
def test_real_snapshot_non_covered_rows_are_not_the_representative_when_a_wider_row_exists():
    """항암약물치료비의 대표가 비급여 전용 급부이면, 그 종형에는 한정이 없는 항암약물치료비 급부가 없다(20개 기관)."""
    data = load(SNAPSHOT, site_orgs.parse("all"))
    s = data.std["STD_CA_TX_CHEMO"]
    checked, wrong = 0, []
    for vid in data.variant_order:
        holding = I.Holding(data, vid)
        rep = holding.rep("STD_CA_TX_CHEMO")
        if rep is None:
            continue
        checked += 1
        if I.coverage_limits(data, rep) and any(not REP.flags(v["name"], data.riders[v["tid"]]["원시특약명"], v["limit"], s)[0]
                                                for v in holding.confirmed["STD_CA_TX_CHEMO"]):
            wrong.append((vid, rep["name"]))
    assert checked > 20 and wrong == []
