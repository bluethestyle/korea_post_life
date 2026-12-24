"""분석 화면(console4)의 비교 대상과 기본값 설정.

담당자가 정한 화면 범위를 한곳에 모은다. 시트의 행, 매핑, 검증 기록은 그대로 두고 화면 자료를 만드는 단계에서만 적용한다.
나중에 담당자 탭(hum_기준값 등)으로 옮길 때 이 모듈의 상수만 시트 값으로 바꾸면 되게 한다.

적용하는 곳
- 화면 비교에서 빼는 상품과, 화면에는 대표 종형(정밀비교)만 쓰는 상품의 관문전용 종형(excluded):
  insights.base_variants(기준 종형 목록, 담보 비교, 영업 인사이트 계산, 구성 예시, 한도 표), sales._selling(고객군 지도와
  인수기준 비교의 종형), lineup.pick_lineup(등급별 대표). 관계 그래프의 종형 노드와 시트 자료의 규모 수치(종형 수, 특약 수,
  급부 수)는 적재 자료 전체를 그대로 센다.
- 화면이 처음 여는 기준 종형: insights.order_bases(기준 종형 목록의 첫 항목. 화면 JS 는 목록의 첫 항목을 기본값으로 쓴다).
- 등급별 대표 종형(lineup.pick_lineup): 한 등급에 우리 정밀비교 판매 종형이 둘 이상이면 화면 기본 상품의 종형을 고른다.
- 보종(line_of, PRODUCT_LINES): 기준 종형과 비교하는 타사 종형은 보종이 같은 종형만이다(compare.peers). 보종에 정한 비교 범위가 있으면
  (LINE_SCOPES) 그 범위의 담보만 비교한다(insights.coverage_scope, insights.in_scope). 고객군 지도와 인수기준 비교(sales._selling)는
  건강보험 종형만 쓴다(간편심사 유형별 비교라서).
- 상해보험 기준 종형을 화면에 올릴지(injury_on, config.SCREEN_INJURY_BASES. 2026-12-22 부터 기본 켬): 끄면 우체국 상해보험 상품을
  화면 비교에서 뺀다(excluded). 보종을 맞추는 비교 상대 규칙은 켜고 끄는 것과 관계없이 늘 적용한다.
- 보장 범위 한정 상품(focus_name, FOCUS_PRODUCTS): 종형명에 보장형 표기가 없는 전용 상품(온라인암보험 등)을 모상품ID 로 정해, 그 상품이
  보장하는 대분류의 담보만 비교한다(insights.coverage_scope). 주된 보장 밖의 특약도 가진 전용 상품(암케어보험 등)은 비교할 대분류를
  따로 정한다(focus_scope, FOCUS_SCOPES).
- 급부 알림(benefit_notes): 모상품ID 와 표준담보ID(필요하면 갱신유형)로 정한 상수 문구를 같은 보장금액 비교와 가입금액 기준 보장금액 비교의 알림에 더한다.
"""
from __future__ import annotations

import argparse
from typing import Any

from .. import config
from .model import HOME_ORG, Data, _blank

# 화면 비교에서 빼는 상품(모상품ID).
# 2026-11-25 담당자 결정. 우체국통합건강보험 2504 는 실무자 의견(비교 상대로 알맞지 않음)에 따라 화면 비교에서 뺀다.
# 정답 대조와 첫 실행의 오류 사례가 제출 설명 문서의 검증 근거라 적재 자료와 매핑과 검증 기록은 지우지 않는다.
# 2026-12-14. 우체국만원의행복보험 2504 는 가입 대상을 차상위계층 이하로 한정한 공익형 상해보험이라 같은 대상의 타사 상품이 없어
# 화면 비교에서 뺀다(대상 설정 epost.json 의 근거와 조사 문서의 권고). 적재 자료와 매핑은 지우지 않는다.
# 2026-12-23. 온라인 상품 7개 가운데 넷(모상품ID 다섯. 정기보험은 1종과 2종이 따로다)은 매핑을 확정했지만 화면 비교에서 뺀다. 같은 종류의
# 타사 상품을 적재하지 않아 타사 종합형 건강보험과 비교하게 되는데, 그 결과를 상품 경쟁력으로 읽으면 안 되기 때문이다(2026-12-23 10:47
# 자료로 올려 본 측정값).
# - 온라인정기보험 1종과 2종: 급부가 사망보험금 하나와 둘뿐이다. 비교 범위를 사망보장으로 좁혀도 공통 담보 비교 4건과 7건이 모두 판정 보류
#   (지급횟수제한 문구가 없음)라 우위, 열위가 나오지 않는다. 비교 상대도 정기보험이 아니라 건강보험의 사망 특약이다.
# - 온라인치매간병보험: 급부가 치매뿐이고, 맞붙는 타사 7개사 가운데 같은 치매 담보를 가진 곳이 둘이다. 치매간병 상품은 타사 것을 적재하지 않았다.
# - 온라인어린이보험: 가입나이가 0~15세인데 맞붙는 타사 종형은 하나를 빼고 15세나 16세부터 가입한다. 화면의 기본 조건(50세)도 가입나이 밖이다.
# - 온라인입원수술보험: 급부가 종별 수술비와 질병 입원일당뿐이다. 보장대분류가 공통보장이라 보장 범위 한정 규칙(FOCUS_PRODUCTS)으로 좁힐 수
#   없고, 비교한 10건 가운데 9건이 지급 형태가 달라 우열을 매기지 않은 비교다.
# 같은 종류의 타사 상품을 적재하면 이 목록에서 빼고 보종 표(PRODUCT_LINES)에 올린다.
# 2026-12-23. 암케어보험 2603 주니어형(갱신형과 비갱신형)은 매핑을 확정했지만 화면 비교에서 뺀다. 가입나이가 0~19세인데 맞붙는 타사
# 7개사의 종형은 하나를 빼고 15세나 16세부터 가입하는 성인 상품이고, 화면의 기본 조건(50세)도 가입나이 밖이라 같은 보장금액을 계산한
# 담보가 모두 "가입연령 밖"이다(온라인어린이보험과 같은 까닭). 1년 미만 감액이 없는 주니어형을 감액이 있는 성인 상품과 비교해 나오는
# 우위도 상품 경쟁력으로 읽으면 안 된다. 타사 어린이보험이나 청소년 대상 암보험을 적재하면 다시 정한다. 기본형은 기준 종형에 올린다.
EXCLUDED_PRODUCTS: tuple[str, ...] = ("EPOST_TOTAL", "EPOST_HAPPY",
                                      "EPOST_ONLINE_TERM_BASIC", "EPOST_ONLINE_TERM_ACCIDENT", "EPOST_ONLINE_DEMENTIA",
                                      "EPOST_ONLINE_CHILD", "EPOST_ONLINE_HOSPSURG", "EPOST_CANCERCARE_JUNIOR")

# 표준담보 매핑이 끝날 때까지 화면 비교에서 빼는 상품(모상품ID).
# 2026-12-02. 우체국 상해와 재해 상품(에버리치상해, 안전벨트, 나르미안전 두 종, 어깨동무 세 종, 만원의행복)은 급부와 가입조건을
# 적재했지만, 표준담보 사전을 재해와 상해, 사망, 장해까지 넓히기 전이라 급부에 매핑이 없었다. 사전을 넓혀 매핑을 마치고 타사 상해 상품
# 셋(메리츠화재 상해안심보험2610, 현대해상 마음플러스상해종합보험 1종, 교보생명 교보일잘러케어보험)을 적재해 2026-12-14 에 에버리치상해,
# 안전벨트, 나르미안전 두 종, 어깨동무 3종(상해보장형)을 이 목록에서 빼고 보종 표(PRODUCT_LINES)에 상해보험으로 올렸다. 이 상품들을
# 기준 종형으로 화면에 올릴지는 config.SCREEN_INJURY_BASES 가 정한다(injury_on).
# 남은 둘은 그대로 둔다. 어깨동무 2종(암보장형)은 종형명의 보장형 표기가 대괄호가 아니라 괄호라서 보장 범위 한정 규칙
# (insights.FOCUS_KIND)에 걸리지 않아 건강보험 종합형처럼 비교되고, 급부가 암 진단비 둘뿐이라 상해보험으로 올려도 상해보험 비교 범위
# (LINE_SCOPES)에 드는 담보가 없다. 어깨동무 1종(생활보장형)은 주된 급부가 장애인 생활안정자금(주피보험자 사망 시)이라 타사 상해 상품과
# 겹치는 담보가 상해 후유장해 하나뿐이다. 적재 자료는 그대로 두고, 관계 그래프와 초기 버전 화면의 규모 수치에는 들어간다.
# 2026-12-22. New건강클리닉보험 2509(일반형, 실속형)는 적재한 날 매핑 확정 전까지 이 목록에 넣었다가, 급부 118행의 매핑이 모두 확정돼
# 같은 날 뺐다. 보종 표에 없는 건강보험 상품이라 네 종형이 건강보험 기준 종형으로 화면에 나온다.
# 2026-12-23. 온라인 상품 7개(모상품ID 8개)도 적재한 날 매핑 확정 전까지 이 목록에 넣었다가, 급부 66행의 매핑이 모두 확정돼 같은 날 뺐다.
# 온라인종합건강보험은 건강보험 종합형으로, 온라인암보험과 온라인3대질병보험은 건강보험의 보장 범위 한정 상품(FOCUS_PRODUCTS)으로 기준
# 종형에 올리고, 나머지 다섯 모상품ID 는 화면 비교 제외 목록(EXCLUDED_PRODUCTS)으로 옮겼다.
# 2026-12-23. 암케어보험 2603(모상품ID 는 주니어형과 기본형 둘), 암뇌심주요치료비보험(20년갱신형) 2511, 뇌심케어보험 2506(1종과 2종이 따로다)도
# 매핑 확정 전까지 이 목록에 넣었다가, 급부 421행의 매핑이 모두 확정돼 뺐다. 암케어보험 기본형, 암뇌심주요치료비보험, 뇌심케어보험은 보장
# 범위 한정 상품으로 기준 종형에 올리고, 암케어보험 주니어형은 화면 비교 제외 목록으로 옮겼다.
# 2026-12-24. 든든한건강종신보험 2506(두 종형이 모상품ID 하나), 당뇨안심보험 2504, 내가만든희망보험 2504(판매형태 일곱의 모상품ID 가 따로다)는
# 표준담보 매핑을 확정하기 전이라 더한다. 화면에 올릴지는 매핑을 확정한 뒤에 정한다.
PENDING_MAPPING_PRODUCTS: tuple[str, ...] = ("EPOST_SHOULDER_LIFE", "EPOST_SHOULDER_CANCER",
                                             "EPOST_HEALTHLIFE", "EPOST_DIABETES",
                                             "EPOST_MYHOPE_INJURY", "EPOST_MYHOPE_DISEASE", "EPOST_MYHOPE_LIVING",
                                             "EPOST_MYHOPE_DISEASE_LIVING", "EPOST_MYHOPE_DISEASE_INJURY",
                                             "EPOST_MYHOPE_LIVING_INJURY", "EPOST_MYHOPE_ALL")

# 보종. 스키마에 보종 열이 없어 모상품ID 로 찾는다(2026-12-14). 이 표에 없는 상품은 건강보험(LINE_HEALTH)이다.
# 기준 종형과 비교하는 타사 종형은 보종이 같은 종형만이고(compare.peers), 고객군 지도와 인수기준 비교는 건강보험 종형만 쓴다(sales._selling).
# 우체국 상품 가운데 보종이 상해보험인 상품을 기준 종형으로 올릴지는 config.SCREEN_INJURY_BASES 가 정한다(injury_on, excluded).
LINE_HEALTH, LINE_INJURY = "건강보험", "상해보험"
PRODUCT_LINES: dict[str, str] = {
    # 우체국 상해와 재해 상품. 나르미안전보험 2종(이륜자동차전용)은 인수기준비교 종형이라 기준 종형이 되지 않는다
    "EPOST_EVERRICH": LINE_INJURY, "EPOST_SAFETYBELT": LINE_INJURY, "EPOST_NARUMI_GENERAL": LINE_INJURY,
    "EPOST_NARUMI_BIKE": LINE_INJURY, "EPOST_SHOULDER_INJURY": LINE_INJURY, "EPOST_HAPPY": LINE_INJURY,
    # 타사 상해 상품(2026-12-14 적재). 현대해상 마음플러스상해종합보험은 1종(운전자용)이 정밀비교, 2종과 3종은 인수기준비교다
    "MERITZ_INJURY_SAFE": LINE_INJURY, "KYOBO_ILJALLER_CARE": LINE_INJURY,
    "HYUNDAI_MAEUMPLUS_DRIVER": LINE_INJURY, "HYUNDAI_MAEUMPLUS_SAFE_DRIVER": LINE_INJURY,
    "HYUNDAI_MAEUMPLUS_NON_DRIVER": LINE_INJURY,
}
# 보종별 비교 범위(보장대분류). 이 표에 있는 보종의 기준 종형은 이 대분류의 담보만 비교한다(insights.coverage_scope, in_scope).
# 건강보험은 범위를 정하지 않는다(종형명의 보장형 표기로 범위를 정하는 기존 규칙).
# 상해보험(2026-12-14 결정): 상해보장, 장해보장, 사망보장과 공통보장 전체. 상해 상품의 급부는 원인이 상해이므로 상해 상품끼리 비교할
# 때는 공통보장 담보를 이름으로 구분하지 않는다. 비용배상보장(운전자 벌금, 변호사선임비용, 교통사고처리지원금, 배상책임, 가전제품
# 수리비용 등)은 우체국이 팔 수 없는 보장이라 넣지 않고, 특정질병보장 등 그 밖의 대분류도 넣지 않는다. 범위 밖 담보의 수는 비교 범위
# 안내 문장에 적는다(sales.scope_note).
LINE_SCOPES: dict[str, tuple[str, ...]] = {LINE_INJURY: ("공통보장", "상해보장", "장해보장", "사망보장")}

# 보장 범위 한정 상품: 모상품ID → 전용 상품 표시에 적는 보장 이름("암 전용 상품"). 특정 보장만 하는 상품인데 종 구분이 없어 종형명이
# "단일"이라, 종형명의 대괄호 보장형 표기로 찾는 규칙(insights.FOCUS_KIND)에 걸리지 않는 상품을 적는다(2026-12-23). 비교 범위는 여기에
# 적지 않고 기존 규칙대로 종형이 가진 담보의 보장대분류로 정한다(insights.coverage_scope). 종형명과 ID 는 바꾸지 않는다.
# 한정하지 않으면 보유 담보가 넷이나 일곱뿐인 상품을 타사 종합형 건강보험의 모든 담보와 비교해, 비교 표의 거의 모든 행이 미보유가 된다
# (330행 → 온라인암보험 61행, 온라인3대질병보험 120행. 2026-12-23 10:47 자료). 공통보장 담보를 가진 상품은 이 표에 적어도 종합형이다.
# 다만 비교할 대분류를 정한 상품(FOCUS_SCOPES)은 가진 담보와 관계없이 그 범위로 한정한다.
# 이름은 공시 상품명과 종형명에 쓰는 말을 따른다. 뇌혈관과 심장만 보장하는 상품은 더간편건강보험의 종형명과 같은 "2대질병"이다.
FOCUS_PRODUCTS: dict[str, str] = {"EPOST_ONLINE_CANCER": "암", "EPOST_ONLINE_3CI": "3대질병",
                                  "EPOST_CANCERCARE_BASIC": "암", "EPOST_MAJORCARE": "3대질병",
                                  "EPOST_BRAINHEART_PLUS": "2대질병", "EPOST_BRAINHEART_BASIC": "2대질병"}

# 비교 범위를 정한 보장 범위 한정 상품: 모상품ID → 비교할 보장대분류(2026-12-23). FOCUS_PRODUCTS 의 상품 가운데 주된 보장 밖의 특약을 함께
# 파는 상품을 적는다. 가진 담보의 대분류로 범위를 정하면, 암케어보험은 PET 검사 특약(공통보장) 하나 때문에 종합형이 되고, 뇌심케어보험은
# 특정질병보장, 상해보장, 장해보장의 담보 넷 때문에 그 대분류의 타사 담보가 모두 비교 표에 들어온다. 이 표의 상품은 정한 대분류의 담보와,
# 그 밖의 대분류에서는 이 상품이 가진 담보만 비교한다(insights.focus_extras, in_scope. FOCUS_UNCOMPARED 의 담보는 뺀다).
CANCER_SCOPE: tuple[str, ...] = ("암보장",)
TWO_DISEASE_SCOPE: tuple[str, ...] = ("뇌혈관보장", "심장보장", "뇌심장보장")
FOCUS_SCOPES: dict[str, tuple[str, ...]] = {
    "EPOST_CANCERCARE_BASIC": CANCER_SCOPE,
    "EPOST_MAJORCARE": CANCER_SCOPE + TWO_DISEASE_SCOPE,
    "EPOST_BRAINHEART_PLUS": TWO_DISEASE_SCOPE, "EPOST_BRAINHEART_BASIC": TWO_DISEASE_SCOPE,
}
# FOCUS_SCOPES 의 상품이 정한 대분류 밖에 가졌지만 비교하지 않는 표준담보 → 비교하지 않는 이유(비교 범위 안내에 담보 이름과 함께 적는다.
# sales.scope_note 의 "라_범위한정_제외보유"). 합산 후유장해(50% 이상)는 원인을 가리지 않는 정액 급부인데, 비교하는 타사 7개사는 후유장해를
# 상해, 질병, 암, 교통재해 같은 원인별 담보로만 보장한다(2026-12-23 16:20 주간 마감 자료의 장해보장 담보에서 확인. 지급률형, 50%
# 이상과 80% 이상 지급형이 섞여 있고, 질병 후유장해만 있는 종형도 있다). 관계 자료에 원인별 담보를 합친 관계가 없어 우체국 단독 보유
# 담보(강점)로 나오므로, 관계를 정할 때까지 비교 범위 밖 담보로 둔다.
FOCUS_UNCOMPARED: dict[str, str] = {
    "STD_DS_ANY_50": "타사가 상해, 질병 등 원인별 담보로 나누어 보장하는 급부라",
}

# 급부 알림: (모상품ID, 표준담보ID) → 같은 보장금액 비교와 가입금액 기준 보장금액 비교의 알림에 더할 문구. 한 모상품ID 의 종형 가운데
# 일부에만 해당하면 (모상품ID, 표준담보ID, 갱신유형)으로 적는다(갱신유형은 sys_상품종형의 값).
# 에버리치상해보험 2504 의 재해 사망보험금 넷(휴일과 평일, 교통재해와 일반재해)은 정한 금액에 플러스적립금을 더해 지급하는데
# 플러스적립금은 공시이율에 따라 달라지고 생기지 않을 수도 있어 급부표 금액에 넣지 않았다(요약서 3쪽 주계약 표와 4쪽 주석 7).
# New건강클리닉보험 2509 의 1종(20년갱신형)은 진단보험금 일곱(실속형은 뇌출혈과 급성심근경색증이 없어 다섯)과 건강관리자금에 같은
# 규정이 있다(2026-12-22. 요약서 일반형 10~11쪽 주계약 표와 주석 2, 14쪽 주석 27, 실속형 18~19쪽 표와 주석 2). 소액암진단보험금은
# 그 주석에 없고, 2종(비갱신형)은 플러스적립금을 급부에 더하지 않으므로(플러스보험기간의 재원으로 쓴다) 넣지 않는다.
_PLUS_RESERVE = "에 플러스적립금을 더해 지급(공시이율에 따라 달라지고 생기지 않을 수도 있어 금액에는 넣지 않음)"
NOTE_PLUS_RESERVE = "사망보험금" + _PLUS_RESERVE
NOTE_PLUS_RESERVE_DX = "진단보험금" + _PLUS_RESERVE
NOTE_PLUS_RESERVE_LIVING = "건강관리자금" + _PLUS_RESERVE
# 암케어보험 2603 기본형은 주계약 암진단보험금에 같은 규정이 있다(2026-12-23. 요약서 17~18쪽 표와 주석 6, 7, 약관 별표1 112쪽). 급부표가
# 갱신형과 비갱신형을 나누지 않으므로 갱신유형을 적지 않는다.
# 온라인암보험 2504 는 가입한도를 금액이 아니라 구좌로 정한다(요약서 2쪽: 최저 1구좌, 최고 3구좌). 적재할 때 1구좌를 1,000만 원으로
# 환산했으므로(2026-12-23 결정. 대상 설정 epost.json 의 근거) 가입금액을 보이는 비교에 그 사실을 적는다.
NOTE_CANCER_UNIT = "가입한도를 구좌로 정한 상품(1구좌를 가입금액 1,000만 원으로 환산, 최고 3구좌)"
_ONLINE_CANCER = ("STD_CA_DX_GENERAL", "STD_CA_DX_HIGH", "STD_CA_DX_PSEUDO", "STD_CA_TX_CHEMORADIO")
_NEWCLINIC_DX = ("STD_CA_DX_GENERAL", "STD_BR_DX_CEREBRO", "STD_HT_DX_IHD", "STD_HT_DX_ARRHYTHMIA", "STD_IJ_DX_TRAUMATIC")
_NEWCLINIC_DX_GENERAL = _NEWCLINIC_DX + ("STD_BR_DX_HEMORRHAGE", "STD_HT_DX_AMI")
BENEFIT_NOTES: dict[tuple[str, ...], str] = {
    ("EPOST_EVERRICH", "STD_DT_INJURY_TRAFFIC"): NOTE_PLUS_RESERVE,
    ("EPOST_EVERRICH", "STD_DT_INJURY_NONTRAFFIC"): NOTE_PLUS_RESERVE,
    **{("EPOST_NEWCLINIC_GENERAL", s, "갱신"): NOTE_PLUS_RESERVE_DX for s in _NEWCLINIC_DX_GENERAL},
    **{("EPOST_NEWCLINIC_ECONOMY", s, "갱신"): NOTE_PLUS_RESERVE_DX for s in _NEWCLINIC_DX},
    ("EPOST_NEWCLINIC_GENERAL", "STD_CM_LIVING_MATURITY", "갱신"): NOTE_PLUS_RESERVE_LIVING,
    ("EPOST_NEWCLINIC_ECONOMY", "STD_CM_LIVING_MATURITY", "갱신"): NOTE_PLUS_RESERVE_LIVING,
    **{("EPOST_ONLINE_CANCER", s): NOTE_CANCER_UNIT for s in _ONLINE_CANCER},
    ("EPOST_CANCERCARE_BASIC", "STD_CA_DX_GENERAL"): NOTE_PLUS_RESERVE_DX,
}

# 화면에는 대표 종형만 쓰는 상품(모상품ID). 이 상품들은 화면의 모든 비교(기준 종형 목록, 담보 비교, 고객군 지도, 인수기준 비교,
# 영업 인사이트, 구성 예시, 한도 표, 등급별 대표)에서 비교역할구분이 정밀비교(REPRESENTATIVE_ROLE)인 종형만 쓰고 관문전용 종형은 쓰지 않는다.
# 2026-11-26 결정. 우체국하나로OK보험 2609 의 여덟 종형(종신형 WHOLE 넷, 만기형 TERM 넷)은 요약서와 사업방법서 한 벌을 함께 쓰고
# 급부와 인수기준이 대표 종형(1종과 2종의 정밀비교 종형)과 같으며 환급유형과 주계약 보험기간만 달라 화면에서 잃는 정보가 없다.
# 또 관문전용 종형의 주계약 가입나이 추출에 오류가 확인돼, 다시 추출할 때까지 화면에 쓰지 않는다. 적재 자료는 지우지 않는다.
REPRESENTATIVE_ONLY_PRODUCTS: tuple[str, ...] = ("EPOST_HANAROOK_WHOLE", "EPOST_HANAROOK_TERM")
REPRESENTATIVE_ROLE = "정밀비교"      # compare.COMPARE_ROLE 과 같은 시트 허용값

# 화면 기본 상품(모상품ID). 화면이 처음 여는 기준 종형은 이 상품의 판매 중 기준 종형 가운데 간편고지약칭이
# lineup.DEFAULT_GRADE(3.2.5)인 종형이다. 종형ID 를 적지 않으므로 개정판이 나오면 새 개정판의 종형을 고른다.
# 2026-11-25 담당자 결정. 실무자 의견(간편보험의 통상적인 표준이 3.2.5)에 따라 1종(간편가입315)에서 2종(간편가입325)으로 바꿨다.
# hum_기준값 REP_WEEKLY_UW_2(주간 변화 집계의 대표 심사유형)와는 묶지 않는다. 그 값은 초기 버전 화면과 주간 변화 집계가 쓴다.
DEFAULT_PRODUCT = "EPOST_SIMPLE"


def product_of(data: Data, vid: str) -> str | None:
    return data.variants[vid].get("모상품ID")


def off_product(data: Data, vid: str) -> bool:
    """화면 비교에서 빼는 상품(EXCLUDED_PRODUCTS)이나 매핑을 기다리는 상품(PENDING_MAPPING_PRODUCTS)의 종형인지."""
    product = product_of(data, vid)
    return product in EXCLUDED_PRODUCTS or product in PENDING_MAPPING_PRODUCTS


def excluded(data: Data, vid: str) -> bool:
    """화면 비교에서 빼는 종형인지. 화면 비교에서 빼는 상품(EXCLUDED_PRODUCTS)이나 매핑을 기다리는 상품(PENDING_MAPPING_PRODUCTS)의
    종형이거나, 상해보험 기준 종형을 끈 상태(injury_on 이 거짓)에서 우체국 상해보험 상품(is_injury_home)의 종형이거나, 화면에는 대표
    종형만 쓰는 상품(REPRESENTATIVE_ONLY_PRODUCTS)의 종형 가운데 비교역할구분이 정밀비교가 아닌 종형(관문전용 등)이면 참이다.
    타사 상해보험 상품은 켜고 끄는 것과 관계없이 빼지 않는다(비교 상대는 compare.peers 가 보종으로 거른다)."""
    product = product_of(data, vid)
    if off_product(data, vid):
        return True
    if not injury_on(data) and is_injury_home(data, vid):
        return True
    return product in REPRESENTATIVE_ONLY_PRODUCTS and data.variants[vid].get("비교역할구분") != REPRESENTATIVE_ROLE


def line_of(data: Data, vid: str) -> str:
    """종형의 보종(PRODUCT_LINES. 표에 없는 상품은 LINE_HEALTH)."""
    return PRODUCT_LINES.get(product_of(data, vid), LINE_HEALTH)


def line_scope(data: Data, vid: str) -> tuple[str, ...] | None:
    """종형의 보종에 정한 비교 범위(LINE_SCOPES 의 보장대분류). 정하지 않은 보종(건강보험)은 None."""
    return LINE_SCOPES.get(line_of(data, vid))


def focus_name(data: Data, vid: str) -> str | None:
    """보장 범위 한정 상품 표(FOCUS_PRODUCTS)에 정한 보장 이름. 표에 없는 상품은 None."""
    return FOCUS_PRODUCTS.get(product_of(data, vid))


def focus_scope(data: Data, vid: str) -> tuple[str, ...] | None:
    """보장 범위 한정 상품에 따로 정한 비교 범위(FOCUS_SCOPES 의 보장대분류). 정하지 않은 상품은 None."""
    return FOCUS_SCOPES.get(product_of(data, vid))


def injury_on(data: Data) -> bool:
    """우체국 상해보험 상품을 기준 종형으로 화면에 올리는지. model.load 가 정한 값(Data.injury_bases)이고, Data 를 직접 만들어 값이
    없으면 config.SCREEN_INJURY_BASES 다."""
    value = getattr(data, "injury_bases", None)
    return bool(config.SCREEN_INJURY_BASES) if value is None else bool(value)


def is_injury_home(data: Data, vid: str) -> bool:
    """우리 기관(HOME_ORG)의 상해보험 종형인지(보종 표 PRODUCT_LINES)."""
    return data.variants[vid].get("기관코드") == HOME_ORG and line_of(data, vid) == LINE_INJURY


# ---------- 상해보험 기준 종형 스위치의 명령 인자(site/orgs.py 의 --orgs, site/scope.py 의 --scope 와 같은 방식) ----------
ON, OFF = "on", "off"


def parse_injury(value: Any = None) -> bool:
    """--injury-bases 값이나 load 의 injury 인자를 참 거짓으로. None 은 config.SCREEN_INJURY_BASES 다."""
    if value is None:
        return bool(config.SCREEN_INJURY_BASES)
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in (ON, OFF):
        return text == ON
    raise ValueError(f"상해보험 기준 종형은 {ON} 이나 {OFF} 다: {value!r}")


def injury_is_default(on: bool) -> bool:
    """config.SCREEN_INJURY_BASES 와 같은지. 커밋되는 화면 자료는 기본값으로만 만든다."""
    return bool(on) == bool(config.SCREEN_INJURY_BASES)


def describe_injury(on: bool) -> str:
    return "상해보험 기준 종형 올림" if on else "상해보험 기준 종형 뺌(건강보험 기준 종형만)"


def add_injury_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--injury-bases", default=None, choices=(ON, OFF),
                        help="우체국 상해보험 상품을 기준 종형으로 올릴지. 주지 않으면 config.SCREEN_INJURY_BASES"
                             f"({ON if config.SCREEN_INJURY_BASES else OFF}). 기본과 다른 값의 자료는 커밋되는 자리에 쓰지 않는다")


def benefit_notes(data: Data, vid: str, sid: str) -> list[str]:
    """종형 vid 의 표준담보 sid 칸에 더할 급부 알림(BENEFIT_NOTES. 상품 전체에 정한 것과 그 갱신유형에만 정한 것). 없으면 빈 목록."""
    key = (product_of(data, vid), sid)
    found = (BENEFIT_NOTES.get(key), BENEFIT_NOTES.get((*key, data.variants[vid].get("갱신유형"))))
    return [note for note in found if note]


def default_grade() -> str:
    from .lineup import DEFAULT_GRADE      # lineup 이 이 모듈을 읽으므로 부를 때 읽는다
    return DEFAULT_GRADE


def is_default_product(data: Data, vid: str) -> bool:
    return product_of(data, vid) == DEFAULT_PRODUCT


def default_base(data: Data, bases: list[str]) -> str | None:
    """화면이 처음 여는 기준 종형. bases(기준 종형 후보) 가운데 화면 기본 상품의 판매 중 종형으로 간편고지약칭이
    lineup.DEFAULT_GRADE 인 첫 종형, 그런 종형이 없으면 화면 기본 상품의 첫 종형, 그것도 없으면 bases 의 첫 종형이다."""
    grade = default_grade()
    mine = [v for v in bases if is_default_product(data, v) and _blank(data.variants[v].get("판매종료일"))]
    for vid in mine:
        if data.variants[vid].get("간편고지약칭") == grade:
            return vid
    return mine[0] if mine else (bases[0] if bases else None)


def prefer_default_product(data: Data, found: list[str]) -> list[str]:
    """한 등급의 우리 종형 후보가 둘 이상이면 화면 기본 상품의 종형만 남긴다(그런 종형이 없으면 후보 그대로)."""
    if len(found) <= 1:
        return found
    mine = [v for v in found if is_default_product(data, v)]
    return mine or found
