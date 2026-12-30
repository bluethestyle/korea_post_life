"""시사점: 기준 종형(우체국)을 맞붙는 타사 종형과 견줘 규칙으로 뽑는 파생 값(온톨로지 설계안 2판 7절, 9절).

입력은 사본을 읽은 Data다. 비교표(compare.py)가 쓰는 것을 그대로 쓴다.
- 견줄 종형: 비교역할구분이 정밀비교인 종형. 기준 종형은 그 가운데 우리 기관(EPOST)이고 판매종료일이 빈 종형이다.
- 맞붙는 종형: compare.peers가 기준 종형마다 다른 회사에서 하나씩 고른 종형.
- 보유: compare.collect가 나눈 확정 급부의 표준담보. 매핑 검토 대기 급부(추천 표준담보가 있는 줄)는 따로 둔다.
- 대표 급부: compare.cell_core가 나이 조건 없이(Cond()) 고른 줄. 조건 우열은 두 대표 급부로 견준다. compare.pick_rep은 금액을
  모르면 조건이 엄격한 줄을 고르므로, 대표 밖에 조건이 다른 줄이 몇 줄인지 시사점에 함께 적는다(대표밖조건다른줄).
- 지급액 우열: compare.verdict의 부호를 그대로 옮긴다(새로 계산하지 않는다).
- 표준담보 관계: relations.py. 빈자리, 고유, 범위 차이를 가를 때 덮임(같은 담보, 넓은 담보, 부분 담보, 없음)을 쓴다.

조건 우열(가입 한도와 무관). 판정은 기준 종형 쪽에서 적는다(나음은 기준 종형의 조건이 낫다는 뜻).
- 면책: 면책기간일수가 작은 쪽이 낫다. 면책기간일수가 빈 줄은 비교표와 같이 0일로 본다(model.benefit_view).
- 감액: 감액이 없는 쪽이 낫다. 둘 다 있으면 경과 기간을 두 쪽의 감액 경계로 잘라 구간마다 지급률(감액이 끝나면 100%)을 견주고,
  모든 구간에서 높거나 같으면 낫고, 구간마다 엇갈리면 엇갈림이다. 구간이 하나씩이면 compare.compare_reduction과 같은 판정이다
  (기간이 짧고 지급률이 높으면 나음, 한쪽은 기간이 짧고 한쪽은 지급률이 높으면 엇갈림). 구간이 둘인 줄은 비교표가 첫 구간만 보지만,
  여기서는 구간마다 견줘 모은다. 어느 쪽이든 대표 급부의 감액예외에 글이 있으면(일부 경우에만 감액) 견주지 않고 판정 보류로 둔다.
  다만 글이 갱신계약에는 감액을 적용하지 않는다는 뜻뿐이면(renewal_only) 감액예외가 없는 급부처럼 감액을 적힌 대로 비교한다
  (2026-12-23 보완. 규칙 이름은 REVISION_1223). 화면의 비교는 새로 가입하는 최초계약의 조건을 비교하므로 갱신계약의 예외는 비교에
  영향이 없다. 재해, 특정 질병, 태아 같은 다른 예외가 함께 있거나 정해 둔 형식에서 벗어난 글은 판정 보류로 둔다. 그 글이 있는데
  감액 값이 비어 있는 급부도 판정 보류다(최초계약의 감액을 읽지 못한 것일 수 있다). 급부의 감액예외 글(exc)은 지우지 않는다.
  한 특약에 갱신형과 비갱신형이 함께 있는 상품은 글이 "1종(20년갱신형) 갱신계약의 경우"처럼 가입 형태로 시작한다(우체국 든든한건강종신보험
  2506). 그 가입 형태가 급부가 속한 갱신형 특약의 이름에 있으면 떼고 본다(exception_text. 2026-12-24 보완, REVISION_1224 의 R2).
  갱신계약에는 감액 없이 해당 보험금을 지급한다고 적은 글(메트라이프생명, NH농협생명)도 같은 뜻으로 읽는다(2026-12-29 보완, REVISION_1229
  의 T3. 권고로 정함, 실무자 미확인).
- 지급 형태: 지급횟수제한 문구에 붙인 꼬리표(pay_tags)로 견준다. 꼬리표의 종류와 숫자가 모두 같으면 같음이다.
  한쪽이 최초 1회뿐이고 다른 쪽이 되풀이 지급(연간 N회, 회당)이면서 최초 1회가 없으면 되풀이 쪽이 낫다.
  나머지 짝은 다름으로만 두고 우열에 넣지 않는다. 문구가 비었거나 꼬리표를 읽지 못한 쪽이 있으면 견주지 않고 판정 보류로 둔다.
  앞말 없이 횟수만 적은 문구("1회한", "1회에 한하여", "1회에 한함")는 최초 1회로 읽는다(2026-12-29 보완 REVISION_1229 의 T1, 2026-12-30
  보완 REVISION_1230 의 T4. 권고로 정함, 실무자 미확인).
- 금액 없는 급부(model.benefit_view의 form. 지급기준구분이 차등지급, 실손보상, 분할지급, 현물급부)가 낀 짝(2026-11-23):
  보유로는 세지만 금액 하나로 견주지 않는다. 지급 형태는 한쪽만 금액 없는 값이거나 두 쪽 값이 다르면 다름(설계 차이), 두 쪽이 같은
  금액 없는 값이면 판정 보류다. 양쪽 글은 꼬리표 대신 지급 기준으로 적는다(금액 쪽 "정액 지급", 꼬리표가 있으면 "정액 지급(최초 1회)",
  금액 없는 쪽은 값 이름). 감액은 2026-12-14 부터 금액 없는 급부에도 적는다(실무자 답 "감액을 적는다"). 금액 없는 쪽의 감액
  값이 있으면 금액 급부와 같은 규칙으로 비교하고, 비어 있으면 "감액 없음"이 아니라 아직 읽지 않은 값일 수 있어(2026-12-14 전에
  적재한 행은 모두 비어 있다) 판정 보류다. 금액 비교에서 빼는 담보의 급부(compare.collect의 amountExcluded)는 지금처럼 감액을
  판정 보류로 둔다. 면책은 그대로 비교한다. 감액이 보류이면 종합은 판정 보류이고 조건 격차는 나오지 않는다. 감액을 비교하면 종합은
  면책과 감액으로 정한다(지급 형태가 다르면 다름이라 우열에 넣지 않고, 두 쪽이 같은 금액 없는 값이면 지급 형태가 판정 보류라 종합도
  판정 보류다). 지급액은 비교표 부호 x(금액 자료 없음)를 그대로 쓰고 사유만 "지급 형태가 달라 금액을 견주지 않음"이다.
- 보장 범위 한정(2026-12-29 2차 보완, REVISION_1229_2 의 S1. 권고로 정함, 실무자 미확인): 두 대표 급부가 담보의 일부만 보장하는 한정(rep.limits:
  비급여 전용, 상급종합병원이나 종합병원 한정, 일부 암, 일부 질병, 일부 부위 따위)이 서로 다르면 면책, 감액, 지급 형태의 우열을 내지 않고 모두
  판정 보류로 둔다. 보장하는 대상이 달라 조건만 비교한 우열이 사실과 다르게 읽히기 때문이다(KB손해보험 갑상선암 전용 급부와 갑상선암을 빼고
  보장하는 우체국 급부). 두 쪽의 한정이 같으면(없는 경우 포함) 지금처럼 비교한다. 항목의 양쪽 값은 그대로 적고, 보류 사유는 한 줄이며 어느 쪽이
  무엇으로 한정됐는지 적는다. 보장금액 비교(same_benefit.py, amount_basis.py)도 한정이 서로 다른 건은 하지 않는다(검수 대기가 먼저 정해진
  건도 같다. 2026-12-30 보완).
  보류밖판정은 비운다(보류하지 않은 항목이 없다). 지급 형태도 보류라 설계 차이(지급 형태 다름)도 나오지 않는다.
- 모으기(combine): 모두 같음이면 같음, 나음만 있으면 나음, 못함만 있으면 못함, 섞이면(감액 엇갈림 포함) 엇갈림.
  판정 보류가 하나라도 있으면 판정 보류다. 나머지가 같음일 때는 물론이고, 나머지에 나음이나 못함이 있어도 보류한 항목이 판정을
  뒤집을 수 있으므로 보류로 둔다. 이때 보류한 항목을 뺀 나머지만 모은 판정은 보류밖판정에 적는다. 다름은 우열에 넣지 않는다.

시사점 유형
- 빈자리: 맞붙는 종형 가운데 둘 이상(GAP_MIN)이 가진 표준담보를 기준 종형이 갖지 않고, 넓은 담보나 부분 담보로도 덮이지 않는다.
- 범위 차이: 빈자리 조건인데 기준 종형이 넓은 담보나 부분 담보(일부만 가짐 포함)로 덮는다(방향 "기준에 없음"). 또는 기준 종형만
  그 담보를 가지는데 맞붙는 종형이 넓은 담보나 부분 담보로 덮는다(방향 "기준에만 있음"). 빈자리와 고유로 세지 않는다.
- 고유: 기준 종형이 가진 담보를 맞붙는 종형 어디도 같은 담보, 넓은 담보, 부분 담보로 갖지 않는다.
- 조건 격차: 같은 담보를 가진 맞붙는 종형과 견준 조건 우열이 못함 또는 나음. 방향마다 한 건이고 걸린 비교 종형을 모은다.
- 설계 차이: 같은 담보에서 지급 형태가 다름. 걸린 비교 종형을 모은다.

검토 대기 빼기. 대기는 '없음'이 아니라 '모름'으로 본다.
- 매핑 대기: hum_담보매핑 검토상태가 대기이고 추천 표준담보가 사전에 있는 급부(compare.collect의 두 번째 값).
  추천 표준담보가 없는 대기 급부(compare.collect의 세 번째 값)는 어느 담보에 걸리는지 모른다(종형별 수는 기준 종형 결과의
  추천없는대기급부). 맞붙는 종형의 것은 빼는 데 쓰지 않는다. 기준 종형의 것은 그 급부가 해당될 수 있는 담보(loose_groups: 같은
  원시급부명의 다른 급부가 확정된 담보와 보장대분류, 보장중분류가 같은 담보. 같은 이름의 확정 급부가 없으면 모든 담보)를 기준 종형이
  갖지 않았다고 단정하지 않도록, 그 담보의 빈자리와 범위 차이(기준에 없음)를 뺀다(2026-12-14).
- 작업 로그 대기: sys_작업로그의 사람검토이관(Data.pending_benefit. extract/rerun.py의 waiting_rows와 같은 규칙).
- 보유를 따지는 유형(빈자리, 고유, 범위 차이)은 대기 급부가 판정을 바꿀 수 있으면 뺀다. 매핑 대기 급부를 추천 담보로 확정했다고
  쳤을 때 덮임이나 가진 회사 수가 달라지거나, 담보를 가진 쪽의 그 담보 급부가 모두 작업 로그 대기라 가진 회사 수가 모자라면 뺀다.
- 적재하지 않은 급부(2026-12-29 권고로 정함, 실무자 미확인): 값이나 갱신 주기를 확인하지 못해 시트에 적재하지 않은 타사 급부의 목록
  (unloaded.py, data/seed/미적재_급부.jsonl)에서 추정 표준담보가 같은 급부가 있고 그 종형에 확정 급부가 없으면, 그 담보를 갖지 않았다고
  단정하지 않는다. 고유와 범위 차이(기준에만 있음)는 그 급부를 가졌다고 쳤을 때 덮임이 달라지는 종형이 있으면 뺀다. 매핑 대기와 달리
  뺀 시사점의 비교 종형에는 그 종형만 적는다(다른 종형의 미보유는 확인된 것이라 쌍판정을 바꾸지 않는다). 빈자리와 범위 차이(기준에
  없음)는 그 급부까지 세어야 가진 회사 수가 차는 담보를 뺀 것으로 센다. 목록에만 있는 담보로 비교할 담보를 늘리지는 않는다.
  확정 급부가 있는 종형도, 그 담보로 직접 추정되고 적재된 급부와 같은 급부가 아닌 줄(unloaded.unfixed)이 있으면 대표 급부를 확정하지 못한
  것이라 아래의 조건을 견주는 유형에서 매핑 대기와 같게 뺀다(Holding.blockers. 2026-12-29 권고로 정함, 실무자 미확인).
- 함께 보장하는 담보(2026-12-29 권고로 정함, 실무자 미확인): 타사 급부 하나가 매핑한 담보 밖의 담보도 보장하는 것을 공시 문서로 확인한 목록
  (extra_cover.py, data/seed/급부_함께보장담보.jsonl)의 담보는, 그 종형에 확정 급부도 덮는 관계 담보도 없을 때 넓은 담보로 덮는 것으로 본다
  (Holding.cover). 고유가 범위 차이(기준에만 있음)로 바뀐다. 가진 회사 수를 세는 빈자리와 기준 종형 쪽에는 쓰지 않는다.
- 보장하는지 확인하지 못한 담보(2026-12-30 권고로 정함, 실무자 미확인): 분류표가 든 약관을 확보하지 못했거나 보장하는 급부의 매핑이 정해지지 않은
  (타사 종형, 담보) 조합의 목록(unconfirmed.py, data/seed/미확인_보장담보.jsonl)은, 그 종형에 확정 급부도 관련 담보도 없을 때 적재하지 않은 급부와
  같게 고유와 범위 차이(기준에만 있음)를 뺀다(unsure_kind). 빈자리와 가진 회사 수에는 쓰지 않는다.
- 조건을 견주는 유형(조건 격차, 설계 차이)은 두 종형 가운데 한쪽이라도 그 담보에 매핑 대기 급부나 작업 로그 대기 급부가 있으면
  그 비교 종형을 뺀다. 걸린 비교 종형이 모두 빠지면 그 시사점을 뺀 것으로 센다.

우선순위 점수(score)
    점수 = 10 × 걸린 회사 수 + 분야 가중 + 유형 가중
    걸린 회사 수: 빈자리와 범위 차이(기준에 없음)는 그 담보를 가진 맞붙는 회사 수, 고유와 범위 차이(기준에만 있음)는 맞붙는 회사 수,
                  조건 격차와 설계 차이는 시사점에 든 비교 종형의 회사 수
    분야 가중: 보장대분류가 암보장, 뇌혈관보장, 심장보장, 뇌심장보장이면 5, 아니면 0
    유형 가중: 빈자리 4, 조건 격차(못함) 3, 고유 2, 조건 격차(나음) 2, 설계 차이 1, 범위 차이 0
점수가 같으면 유형 순서(빈자리, 조건 격차, 고유, 설계 차이, 범위 차이), 비교표의 담보 순서로 줄 세운다.
"""
from __future__ import annotations

import hashlib
import re
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Iterable

from . import compare as C
from . import extra_cover as XC
from . import names as N
from . import rep as REP
from . import screen as SC
from . import unconfirmed as UC
from . import unloaded as U
from .model import Cond, Data, HOME_ORG
from .relations import NONE as COVER_NONE, SAME as COVER_SAME, Cover, Relations, load_relations

# ---------- 이름 ----------
GAP, CONDITION, UNIQUE, DESIGN, SCOPE = "빈자리", "조건 격차", "고유", "설계 차이", "범위 차이"
TYPES = (GAP, CONDITION, UNIQUE, DESIGN, SCOPE)
MISSING_SIDE, ONLY_SIDE = "기준에 없음", "기준에만 있음"     # 범위 차이의 방향

# 판정 값. 화면 코드가 이 글자로 분기하고 세므로(tab4.src.js) 값은 그대로 둔다. 화면에 보일 이름은 terms.DISPLAY_GROUPS 의
# "판정 값"이다(나음은 우위, 못함은 열위)
SAME, BETTER, WORSE, MIXED, HOLD, DIFF = "같음", "나음", "못함", "엇갈림", "판정 보류", "다름"
VERDICTS = (SAME, BETTER, WORSE, MIXED, HOLD)

# 판정 보류와 비교 제외의 사유 글(화면에 그대로 보인다. 용어 대조표 96, 163)
WAIT, REDUCTION, PAY = "면책", "감액", "지급 형태"
HOLD_EXCEPTION = "감액이 일부 경우에만 적용"
HOLD_NO_TEXT = "지급횟수제한 문구가 없어 비교하지 않음"
HOLD_UNREAD = "지급 형태 문구를 읽지 못해 비교하지 않음"
HOLD_NO_REP = "대표 급부를 선택할 수 없음"
HOLD_FORM_CUT = "지급 형태가 달라 감액을 비교하지 않음"
HOLD_SAME_FORM_CUT = "금액 하나로 담기지 않는 지급 형태라 감액을 비교하지 않음"
HOLD_SAME_FORM = "두 쪽이 같은 지급 형태(금액 하나로 담기지 않음)라 비교하지 않음"
HOLD_SCOPE = "보장 범위가 한정된 급부라 조건을 비교하지 않음"      # 뒤에 어느 쪽의 어떤 한정인지 붙인다(scope_reason)
REP_ITEM = "대표 급부"                    # 항목 셋을 함께 보류한 사유의 앞말
AMOUNT_FORM = "지급 형태가 달라 금액을 비교하지 않음"
# 검수 대기 사유의 두 종류(Holding.blockers. 용어 대조표 111, 112). 사유 글은 "{종형 이름} {종류} {n}건"이다(pending_text)
PENDING_MAPPING, PENDING_EXTRACT = "매핑 검수 대기", "추출 검수 대기"
# 적재하지 않은 급부(unloaded.py) 때문에 보유 여부를 확인하지 못한 담보의 사유 글. 앞은 종형마다의 글(쌍판정), 뒤 둘은 뺀 시사점의 글이다
UNLOADED_TEXT = "{종형}에 급부를 적재하지 않은 특약이 있어 보유 여부를 확인하지 못했습니다"
UNLOADED_PEER = "비교 대상 종형에 급부를 적재하지 않은 특약이 있어 이 담보의 보유 여부를 확인하지 못했습니다"
# 확정 급부는 있지만 적재하지 않은 급부 때문에 대표 급부를 확정하지 못한 비교 건의 사유 글(Holding.blockers)과, 그 건을 세는 이름(보류 요약)
UNFIXED_TEXT = "{종형}에 이 담보로 추정되는 급부를 적재하지 않은 특약이 있어 대표 급부를 확정하지 못했습니다"
PENDING_REP = "대표 급부 미확정"
UNLOADED_COUNT = "보유 회사 수가 적재하지 않은 급부에 달려 있음"
# 보유 여부를 확인하지 못한 까닭(unsure_kind)마다의 사유 글: 종형마다의 글(쌍판정)과 뺀 시사점의 글. 뒤 둘은 미확인 조합의 목록(unconfirmed.py)의
# 사유구분이다(2026-12-30 권고로 정함, 실무자 미확인)
UNLOADED_KIND = "적재하지 않은 급부"
_NO_TABLE = "{종형}의 분류표가 든 약관을 확보하지 못해 이 담보를 보장하는지 확인하지 못했습니다"
_UNMAPPED = "{종형}에서 이 담보를 보장하는 급부의 표준담보 매핑이 정해지지 않아 비교하지 않았습니다"
UNSURE_TEXT = {UNLOADED_KIND: UNLOADED_TEXT, UC.NO_TABLE: _NO_TABLE, UC.UNMAPPED: _UNMAPPED}
UNSURE_PEER = {UNLOADED_KIND: UNLOADED_PEER, UC.NO_TABLE: _NO_TABLE.format(종형="비교 대상 종형"), UC.UNMAPPED: _UNMAPPED.format(종형="비교 대상 종형")}
FLAT_PAY = "정액 지급"                    # 금액 없는 급부와 견줄 때 금액 급부 쪽의 지급 형태 글
CUT_IN_SOURCE = "원문 확인"               # 금액 없는 급부의 감액이 비어 있을 때의 글(감액을 아직 읽지 않았을 수 있다)

GAP_MIN = 2
FOCUS_MAJORS = {"암보장", "뇌혈관보장", "심장보장", "뇌심장보장"}
FIELD_WEIGHT = 5
COMPANY_WEIGHT = 10
TYPE_WEIGHT = {(GAP, None): 4, (CONDITION, WORSE): 3, (UNIQUE, None): 2, (CONDITION, BETTER): 2, (DESIGN, None): 1,
               (SCOPE, MISSING_SIDE): 0, (SCOPE, ONLY_SIDE): 0}

# ---------- 지급 형태 꼬리표 ----------
FIRST, ANNUAL, PER_EVENT, PER_DAY, CAP, STEP, UNREAD = "최초 1회", "연간 N회", "회당", "1일당", "한도 차감", "체증", "읽지 못함"
CYCLE = "N년 주기"                        # 재진단암처럼 직전 진단일부터 N년이 지나야 다시 지급하는 급부
TAG_KINDS = (FIRST, ANNUAL, PER_EVENT, PER_DAY, CYCLE, CAP, STEP)
REPEAT_KINDS = {ANNUAL, PER_EVENT}

_FIRST = re.compile(r"최초\s*1\s*회")
_ANNUAL = re.compile(r"(?:연간|매년|(?<![가-힣])연)\s*(?:최대\s*)?(\d+)\s*회")
_YEARLY = re.compile(r"매년")
_PER_EVENT = re.compile(r"(수술|진단|사고|내원|통원|입원|치료|의료행위)?\s*1\s*회\s*당")
_PER_ACCIDENT = re.compile(r"사고(?:일자)?\s*당\s*1\s*회")
_PER_STAY = re.compile(r"1\s*회\s*(?:의\s*)?(입원|통원)\s*당")
_PER_DAY = re.compile(r"일\s*당|1\s*일\s*1\s*회|1\s*일\s*기준")
_DAY_CAP = re.compile(r"(\d+)\s*일\s*(?:을|를)?\s*(?:최고\s*)?한도")
_DAY_FROM = re.compile(r"(\d+)\s*일\s*(초과|이상)|(\d+)\s*일\s*째")
_AMOUNT_CAP = re.compile(r"(\d[\d,.]*\s*(?:억|천만|백만|만)?\s*원)\s*(?:을|를)?\s*한도")
_TOTAL_CAP = re.compile(r"연간\s*총\s*지급액|가입금액\s*한도")
_STEP = re.compile(r"체증|할증|가입\s*후\s*\d+\s*년\s*이상")
_CYCLE = re.compile(r"(\d+)\s*년\s*주기")
_CYCLE_COUNT = re.compile(r"(?<![\d.])(\d+)\s*회\s*(?:에\s*)?(?:한|까지)")   # 주기 문구 안의 보험기간 중 지급 횟수(5회한, 5회에 한하여)
# 문구 전체가 앞말 없는 1회한인 것(2026-12-29 보완 T1). 띄어쓰기를 뺀 글에 쓴다
_ONCE = re.compile(r"(?:세부보장별)?각{0,2}1회한")
# 문구 전체가 앞말 없는 1회에 한하여, 1회에 한함인 것(2026-12-30 보완 T4). 약관을 확인한 표기만 둔다. 띄어쓰기를 뺀 글에 쓴다
_ONLY_ONCE = re.compile(r"(?:각각)?1회에한하여|1회에한함")
_NOT_TOTAL = re.compile(r"(?:연간|매년|(?<![가-힣])연|최초|1\s*일)\s*(?:최대\s*)?$")


@dataclass(frozen=True)
class Tag:
    """지급 형태 꼬리표. key는 같고 다름을 가르는 값(종류와 숫자), label은 사람이 읽는 꼴이다."""
    kind: str
    key: tuple
    label: str


def _clean(text: Any) -> str:
    return " ".join(str(text or "").split())


def pay_tags(text: Any) -> tuple[Tag, ...]:
    """지급횟수제한 문구에서 읽은 지급 형태 꼬리표. 여럿 붙을 수 있다. 빈 문구는 빈 튜플, 읽지 못한 문구는 읽지 못함 꼬리표 하나.

    - 최초 1회: "최초 1회"(최초1회한, 최초 1회에 한함). 문구 전체가 "1회한", "각 1회한", "각각1회한", "세부보장별 1회한"인 것도 최초 1회다
      (2026-12-29 보완 T1. DB손해보험, 롯데손해보험, 흥국화재, KB손해보험의 요약서 표기. 약관 표본에서 진단, 치료, 수술 급부 모두 보험기간 중
      최초 1회만 지급하고 지급하면 그 보장이 소멸함을 확인했다. 권고로 정함, 실무자 미확인). 연간이나 사고당 같은 앞말이 있으면 해당하지 않는다.
      문구 전체가 "1회에 한하여", "각각 1회에 한하여", "1회에 한함"인 것도 최초 1회다(2026-12-30 보완 T4. 메트라이프생명, DB손해보험,
      삼성생명의 요약서 표기. 그 표기의 급부 16행을 모두 약관과 대조해 진단, 사망, 수술 급부를 보험기간 중 1회만 지급함을 확인했다. "각각"은
      질병이나 세부보장마다 1회라는 뜻이다. 권고로 정함, 실무자 미확인). 삼성생명 암 로봇수술보험금 1행은 갱신한 뒤의 보험기간에 다시
      지급될 수 있으나, 화면은 새로 가입하는 최초계약의 조건을 비교하므로 한 보험기간의 횟수로 읽는다
    - 연간 N회: "연간 N회", "연 N회", "매년 N회", "연간 최대 N회". 횟수 없이 "매년"만 있으면 "매년"(N 모름)
    - 회당: "수술 1회당", "진단 1회당", "1회당", "사고(일자)당 1회", 일수 한도가 없는 "1회 입원당". 문구 전체가 "1사고당",
      "동일한 질병당 1회한", "수술당 1회"인 것은 회당으로 읽지 않고 읽지 못함으로 둔다(2026-12-29 권고로 정함, 실무자 미확인). 약관 표본에서
      1사고당과 질병당은 같은 사고나 같은 질병으로 여러 번 수술해도 1회라 수술 1회당과 지급 사건의 단위가 다르다
    - 1일당: "1일당", "일당", "1일 1회", "1일 기준", 또는 일수 한도("120일 한도", "180일을 최고한도로"). 시작일("3일 초과",
      "4일 이상", "181일째")과 일수 한도를 숫자로 담는다. 1일째부터는 시작일 없음과 같게 본다
    - N년 주기: "1년주기", "2년 주기"(재진단암처럼 직전 진단일부터 N년이 지나야 다시 지급). 같은 문구에 보험기간 중 지급 횟수
      ("5회한", "5회에 한하여". 연간, 매년, 최초, 1일 뒤의 횟수는 빼고)가 있으면 그 횟수도 숫자로 담는다. 횟수가 없으면 횟수 모름
    - 한도 차감: 금액 한도("5천만원을 한도로", "500만원 한도"), "연간 총 지급액", "가입금액 한도". 연간이면 앞에 연간을 붙인다
    - 체증: "체증", "할증", "가입후 N년 이상"
    """
    s = _clean(text)
    if not s:
        return ()
    found: dict[tuple, Tag] = {}

    def add(kind: str, key: tuple, label: str) -> None:
        found.setdefault((kind, *key), Tag(kind, (kind, *key), label))

    if _FIRST.search(s):
        add(FIRST, (), "최초 1회")
    counts = sorted({int(m.group(1)) for m in _ANNUAL.finditer(s)})
    for n in counts:
        add(ANNUAL, (n,), f"연간 {n}회")
    if not counts and _YEARLY.search(s):
        add(ANNUAL, (None,), "매년")

    caps = sorted({int(m.group(1)) for m in _DAY_CAP.finditer(s)})
    events = [m.group(1) or "" for m in _PER_EVENT.finditer(s)] + ["사고" for _ in _PER_ACCIDENT.finditer(s)]
    if not caps:
        events += [m.group(1) for m in _PER_STAY.finditer(s)]
    if events:
        words = ", ".join(dict.fromkeys(e for e in events if e))
        add(PER_EVENT, (), f"{words} 1회당" if words else "1회당")
    if caps or _PER_DAY.search(s):
        start = None
        m = _DAY_FROM.search(s)
        if m:
            start = int(m.group(1)) + 1 if m.group(2) == "초과" else int(m.group(1) or m.group(3))
            start = start if start > 1 else None
        detail = ([f"{start}일째부터"] if start else []) + [f"{', '.join(map(str, caps))}일 한도"] * bool(caps)
        add(PER_DAY, (start, tuple(caps)), "1일당" + (f"({', '.join(detail)})" if detail else ""))

    years = sorted({int(m.group(1)) for m in _CYCLE.finditer(s)})
    if years:
        totals = sorted({int(m.group(1)) for m in _CYCLE_COUNT.finditer(s) if not _NOT_TOTAL.search(s[:m.start()])})
        total = totals[0] if len(totals) == 1 else None
        for n in years:
            add(CYCLE, (n, total), f"{n}년 주기" + (f"({total}회 한도)" if total else ""))

    amounts = tuple(dict.fromkeys("".join(m.group(1).replace(",", "").split()) for m in _AMOUNT_CAP.finditer(s)))
    if amounts or _TOTAL_CAP.search(s):
        yearly = "연간" in s
        add(CAP, (yearly, amounts), ("연간 " if yearly else "") + (f"{', '.join(amounts)} 한도" if amounts else "한도"))
    if _STEP.search(s):
        add(STEP, (), "체증")

    if not found:
        packed = "".join(s.split())
        if ("T1" not in OFF and _ONCE.fullmatch(packed)) or ("T4" not in OFF and _ONLY_ONCE.fullmatch(packed)):
            add(FIRST, (), "최초 1회")
    if not found:
        return (Tag(UNREAD, (UNREAD,), UNREAD),)
    return tuple(sorted(found.values(), key=lambda t: (TAG_KINDS.index(t.kind), str(t.key))))


def tag_text(tags: Iterable[Tag]) -> str:
    tags = list(tags)
    return " + ".join(t.label for t in tags) if tags else "문구 없음"


def _frequency(tags: tuple[Tag, ...]) -> str | None:
    kinds = {t.kind for t in tags}
    if kinds == {FIRST}:
        return "first"
    if kinds & REPEAT_KINDS and FIRST not in kinds:
        return "repeat"
    return None


# ---------- 감액예외 ----------
# 2026-12-23 보완의 규칙(모듈 설명의 감액). OFF 에 열쇠를 넣으면 그 규칙을 끈다(앞뒤를 비교하는 스크립트와 테스트용. rep.OFF 와 같은 방식)
REVISION_1223 = {
    "R1": "감액예외 글이 갱신계약에는 감액을 적용하지 않는다는 뜻뿐인 급부는 판정 보류로 두지 않고 감액을 적힌 대로 비교",
}
# 2026-12-24 보완의 규칙. OFF 에 열쇠를 넣으면 그 규칙을 끈다
REVISION_1224 = {
    "R2": "감액예외 글의 갱신계약 앞에 적힌 가입 형태(N종(N년갱신형))가 그 급부의 갱신형 특약 이름에 있으면 떼고 갱신계약의 예외인지 봄",
}
# 2026-12-29 보완의 규칙(화면을 20개 기관으로 넓히기 전. 권고로 정함, 실무자 미확인). OFF 에 열쇠를 넣으면 그 규칙을 끈다.
# T2(1사고당, 동일한 질병당 1회한, 수술당 1회를 회당으로 읽기)는 검토했으나 적용하지 않아 번호가 비어 있다(pay_tags 의 회당 설명)
REVISION_1229 = {
    "T1": "지급횟수제한이 앞말 없이 1회한(각 1회한, 각각 1회한, 세부보장별 1회한)뿐인 급부를 최초 1회로 읽음",
    "T3": "감액예외 글의 갱신계약 표기 추가(갱신계약의 경우 감액(삭감) 없이, 감액하지 않고 해당 보험금을 지급)",
}
# 2026-12-29 2차 보완의 규칙(20개 기관의 화면 자료를 공시 문서와 표본 대조한 뒤. 권고로 정함, 실무자 미확인). OFF 에 열쇠를 넣으면 그 규칙을 끈다
REVISION_1229_2 = {
    "S1": "두 대표 급부의 보장 범위 한정(rep.limits)이 서로 다르면 면책, 감액, 지급 형태를 비교하지 않고 판정 보류",
}
# 2026-12-30 보완의 규칙(메트라이프생명 급부 25행을 적재한 뒤. 권고로 정함, 실무자 미확인). OFF 에 열쇠를 넣으면 그 규칙을 끈다
REVISION_1230 = {
    "T4": "지급횟수제한이 앞말 없이 1회에 한하여(각각 1회에 한하여), 1회에 한함뿐인 급부를 최초 1회로 읽음",
}
OFF: set[str] = set()


@contextmanager
def before_revision_1230():
    """with 블록 안에서 2026-12-30 보완 규칙(T4)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1230)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


@contextmanager
def before_revision_1229_2():
    """with 블록 안에서 2026-12-29 2차 보완 규칙(S1)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1229_2)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


@contextmanager
def before_revision_1229():
    """with 블록 안에서 2026-12-29 보완 규칙을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1229)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


@contextmanager
def before_revision_1224():
    """with 블록 안에서 2026-12-24 보완 규칙(R2)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1224)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


@contextmanager
def before_revision_1223():
    """with 블록 안에서 2026-12-23 보완 규칙(R1)을 끈다(앞뒤 비교와 테스트용). 블록을 나오면 원래 OFF 로 돌린다."""
    saved = set(OFF)
    OFF.update(REVISION_1223)
    try:
        yield
    finally:
        OFF.clear()
        OFF.update(saved)


# 아래 패턴은 띄어쓰기와 따옴표를 뺀 글에 쓴다. 문장 전체가 맞아야 하므로 정해 둔 낱말 밖의 말(재해, 병명, 급부 이름)이 하나라도 있으면
# 맞지 않는다
_QUOTES = re.compile(r"[\s\"'“”‘’「」『』]+")
_TERM_NOTE = r"(?:계약일부터\d+년이내란)?(?:최초계약의)?계약일부터\d+년이되는시점의계약해당일전일까지를말합니다"   # 감액 기간의 뜻풀이
_TABLE = r"(?:(?:상기|위의?)(?:보험금)?지급기준표의?(?:내용중)?)?"
_CUT_TERM = r"(?:(?:최초계약의)?(?:(?:보험)?계약일부터|계약체결후|경과기간)?\d+(?:년|개월|일)(?:미만|이내)(?:에적용되는|의)?)?"
_CUT_WORD = r"(?:보험금)?감액(?:지급|기간)?(?:과관련(?:된|한)사항)?[은을]?"
_RENEWED = r"갱신(?:(?:된)?계약(?:의경우)?|시)(?:에는|에|은)?,?"
_NOT = r"(?:않습니다|않음|않는다|아니합니다|아니함)"
_NOT_APPLIED = rf"(?:적용하지{_NOT}|적용안함|미적용)"
_RENEWAL_NOTE = re.compile(
    rf"(?:다만,?|단,?)?{_TABLE}(?:{_CUT_TERM}(?:{_CUT_WORD})?{_RENEWED}{_NOT_APPLIED}"
    rf"|{_RENEWED}{_CUT_TERM}(?:{_CUT_WORD}(?:{_NOT_APPLIED}|없음)|(?:보험금을?)?감액하지{_NOT}))")
# 갱신계약에는 감액 없이 준다고 적은 형식(2026-12-29 보완 T3. 메트라이프생명, NH농협생명). '감액(삭감)'은 '감액'으로 맞춘 글에 쓴다
_RENEWAL_FULL_PAY = re.compile(
    rf"{_TABLE}{_CUT_TERM}(?:{_CUT_WORD})?{_RENEWED}(?:적용하지않고,?감액없이|감액없이|감액하지않고)해당보험금을지급(?:합니다|함)")
_CUT_ALIAS = re.compile(r"감액\(삭감\)")
_IN_BRACKETS = re.compile(rf"\({_TERM_NOTE}\)")
_SKIP = re.compile(rf"\d*|{_TERM_NOTE}|\[참고사항\]")       # 뜻에 영향이 없는 조각: 항목 번호, 감액 기간의 뜻풀이, 머리말


def renewal_only(text: str | None) -> bool:
    """감액예외 글이 갱신계약에는 감액을 적용하지 않는다는 뜻뿐인지. 글을 문장으로 나눠 문장마다 _RENEWAL_NOTE 형식이거나 뜻에 영향이
    없는 조각(_SKIP)이고, _RENEWAL_NOTE 형식이 하나 이상 있을 때만 참이다. 처음 보는 형식의 글은 거짓이다(판정 보류로 둔다).

    감액이라는 낱말 없이 갱신계약에는 적용하지 않는다고만 적은 글도 참이다. 감액예외 열의 글이라 적용하지 않는 것이 감액이다.
    갱신계약에는 감액 없이(감액하지 않고) 해당 보험금을 지급한다고 적은 문장(_RENEWAL_FULL_PAY)도 같은 뜻이다(2026-12-29 보완 T3)."""
    return _renewal_only(text, "T3" not in OFF)


@lru_cache(maxsize=None)
def _renewal_only(text: str | None, full_pay: bool) -> bool:
    s = _QUOTES.sub("", str(text or ""))
    s = _IN_BRACKETS.sub("", _CUT_ALIAS.sub("감액", s) if full_pay else s)
    parts = [p for p in re.split(r"[./]|(?=\[)", s) if not _SKIP.fullmatch(p)]
    return bool(parts) and all(_RENEWAL_NOTE.fullmatch(p) or (full_pay and _RENEWAL_FULL_PAY.fullmatch(p)) for p in parts)


# 문장 첫머리에서 갱신계약 바로 앞에 적은 갱신형 가입 형태("1종(20년갱신형) 갱신계약의 경우")
_FORM_HEAD = re.compile(r"(^|[./]\s*)(\d+\s*종\s*\(\s*(?:\d+\s*년\s*)?갱신형\s*\))\s*(?=갱신)")


def exception_text(exc: str | None, renewal_rider: str | None) -> str | None:
    """감액예외 글에서, 문장 첫머리의 갱신계약 앞에 적힌 가입 형태가 그 급부의 갱신형 특약(renewal_rider: model.benefit_view 의
    renewalRider) 이름에도 있으면 뗀 글. 그 특약의 가입 형태를 다시 적은 것뿐이라 뜻이 "갱신계약의 경우"와 같다. 갱신형 특약의 급부가
    아니거나 이름에 없는 가입 형태이면 글을 그대로 둔다(판정 보류로 남는다)."""
    if not exc or not renewal_rider or "R2" in OFF:
        return exc
    name = _QUOTES.sub("", renewal_rider)
    return _FORM_HEAD.sub(lambda m: m.group(1) if _QUOTES.sub("", m.group(2)) in name else m.group(0), exc)


def cut_exception(view: dict[str, Any]) -> bool:
    """감액을 비교하지 못하게 하는 감액예외가 있는 급부인지. 글이 갱신계약의 예외뿐이고 감액 값이 있으면 거짓이다(감액을 적힌 대로 비교)."""
    exc = view.get("exc")
    if not exc:
        return False
    return "R1" in OFF or not view.get("red") or not renewal_only(exception_text(exc, view.get("renewalRider")))


# ---------- 조건 우열 ----------
def _num_text(x: float) -> str:
    x = float(x)
    return str(int(x)) if x.is_integer() else f"{x:g}"


def months_text(months: Any) -> str:
    m = float(months)
    if m.is_integer() and int(m) % 12 == 0:
        return f"{int(m) // 12}년"
    return f"{_num_text(m)}개월"


def reduction_text(segs: list) -> str:
    if not segs:
        return "감액 없음"
    return ", ".join(f"{months_text(m)} {_num_text(float(r) * 100)}%" for m, r in sorted((float(m), float(r)) for m, r in segs))


def _rate_at(segs: list[tuple[float, float]], t: float) -> float:
    for months, rate in segs:
        if t < months:
            return rate
    return 1.0


def compare_wait(base: Any, other: Any) -> str:
    """면책기간일수. 작은 쪽이 낫다. 판정은 기준(base) 쪽."""
    b, o = float(base or 0), float(other or 0)
    if abs(b - o) < 1e-9:
        return SAME
    return BETTER if b < o else WORSE


def compare_reduction(base: list, other: list) -> str:
    """감액 구간 목록([[개월, 지급률], ...]). 판정은 기준(base) 쪽. 모듈 설명의 감액 규칙."""
    b = sorted((float(m), float(r)) for m, r in base or [])
    o = sorted((float(m), float(r)) for m, r in other or [])
    if b == o:
        return SAME
    if not b:
        return BETTER
    if not o:
        return WORSE
    signs = set()
    for t in sorted({0.0} | {m for m, _ in b + o}):
        rb, ro = _rate_at(b, t), _rate_at(o, t)
        if abs(rb - ro) > 1e-9:
            signs.add(BETTER if rb > ro else WORSE)
    if not signs:
        return SAME
    return signs.pop() if len(signs) == 1 else MIXED


def form_text(form: str | None, limit_text: Any) -> str:
    """금액 없는 급부와 견줄 때 한쪽의 지급 형태 글. 금액 없는 쪽은 값 이름, 금액 쪽은 "정액 지급"(꼬리표가 있으면 괄호에)."""
    if form:
        return form
    tags = [t for t in pay_tags(limit_text) if t.kind != UNREAD]
    return f"{FLAT_PAY}({tag_text(tags)})" if tags else FLAT_PAY


def compare_pay(base_text: Any, other_text: Any, base_form: str | None = None,
                other_form: str | None = None) -> dict[str, Any]:
    """지급 형태. 판정은 기준 쪽(같음, 나음, 못함, 다름, 판정 보류).

    base_form, other_form은 금액 없는 급부의 지급기준구분(model.benefit_view의 form)이다. 어느 한쪽에 있으면 꼬리표로 견주지
    않는다: 두 쪽 값이 다르면(한쪽만 있는 경우 포함) 다름, 같으면 판정 보류다.
    """
    if base_form or other_form:
        out = {"항목": PAY, "기준": form_text(base_form, base_text), "상대": form_text(other_form, other_text), "사유": None}
        if base_form == other_form:
            return {**out, "판정": HOLD, "사유": HOLD_SAME_FORM}
        return {**out, "판정": DIFF}
    tb, to = pay_tags(base_text), pay_tags(other_text)
    out = {"항목": PAY, "기준": tag_text(tb), "상대": tag_text(to), "사유": None}
    if not tb or not to:
        return {**out, "판정": HOLD, "사유": HOLD_NO_TEXT}
    if any(t.kind == UNREAD for t in tb + to):
        return {**out, "판정": HOLD, "사유": HOLD_UNREAD}
    if {t.key for t in tb} == {t.key for t in to}:
        return {**out, "판정": SAME}
    fb, fo = _frequency(tb), _frequency(to)
    if {fb, fo} == {"first", "repeat"}:
        return {**out, "판정": BETTER if fb == "repeat" else WORSE}
    return {**out, "판정": DIFF}


def combine(results: Iterable[str]) -> str:
    """항목 판정을 모은다(모듈 설명의 모으기 규칙). 다름은 넣지 않는다."""
    results = list(results)
    if HOLD in results:
        return HOLD
    ranked = {r for r in results if r in (BETTER, WORSE, MIXED)}
    if not ranked:
        return SAME
    if ranked == {BETTER}:
        return BETTER
    if ranked == {WORSE}:
        return WORSE
    return MIXED


def condition_signature(view: dict[str, Any]) -> tuple:
    """조건 우열에 쓰는 값을 모은 열쇠. 두 줄의 열쇠가 같으면 면책, 감액, 감액예외 유무(cut_exception), 지급 형태 꼬리표, 금액 없는 꼴이
    모두 같다.

    금액 없는 꼴(form)을 넣어, 한 칸에 금액 급부와 금액 없는 급부가 함께 있으면 금액 없는 급부가 "대표 밖에 조건이 다른 줄"로 세어진다.
    금액 급부에는 form이 없어 열쇠의 끝은 None이다.
    """
    return (float(view.get("wait") or 0), tuple(sorted((float(m), float(r)) for m, r in view.get("red") or [])),
            cut_exception(view), frozenset(t.key for t in pay_tags(view.get("limit"))), view.get("form"))


def cut_unread(view: dict[str, Any]) -> bool:
    """감액을 비교에 쓸 수 없는 급부: 감액이 빈 금액 없는 급부(빈 값이 "감액 없음"이 아니라 아직 읽지 않은 값일 수 있다)와
    금액 비교에서 빼는 담보의 급부(amountExcluded. 감액은 지금처럼 판정 보류). 금액 급부는 해당하지 않는다."""
    return bool(view.get("form")) and (bool(view.get("amountExcluded")) or not view.get("red"))


def coverage_limits(data: Data, view: dict[str, Any]) -> frozenset[tuple[str, str]]:
    """대표 급부의 보장 범위 한정(rep.limits)."""
    rider = data.riders.get(view.get("tid")) or {}
    return REP.limits(view.get("name"), rider.get("원시특약명"), view.get("limit"), data.std.get(view.get("std")))


def scope_reason(data: Data, base: dict[str, Any], other: dict[str, Any]) -> str | None:
    """두 대표 급부의 보장 범위 한정이 서로 달라 조건을 비교하지 않는 사유 글(S1). 한정이 같으면(없는 경우 포함) None."""
    if "S1" in OFF:
        return None
    b, o = coverage_limits(data, base), coverage_limits(data, other)
    if b == o:
        return None
    sides = [f"{who}: {REP.limit_text(kinds)} 한정" for who, kinds in (("우체국", b), ("타사", o)) if kinds]
    return f"{HOLD_SCOPE}({', '.join(sides)})"


def compare_conditions(base: dict[str, Any], other: dict[str, Any], scope: str | None = None) -> dict[str, Any]:
    """두 대표 급부(model.benefit_view의 꼴)의 조건 우열. 판정은 기준(base) 쪽. scope 는 보장 범위 한정이 달라 비교하지 않는 사유 글
    (scope_reason)이고, 있으면 항목 셋을 모두 판정 보류로 두고 범위보류에 그 글을 담는다."""
    wait = {"항목": WAIT, "기준": f"{_num_text(base['wait'] or 0)}일", "상대": f"{_num_text(other['wait'] or 0)}일",
            "판정": compare_wait(base["wait"], other["wait"]), "사유": None}
    bf, of = base.get("form"), other.get("form")
    bu, ou = cut_unread(base), cut_unread(other)
    red = {"항목": REDUCTION, "기준": CUT_IN_SOURCE if bu else reduction_text(base["red"]),
           "상대": CUT_IN_SOURCE if ou else reduction_text(other["red"]), "사유": None}
    if bu or ou:              # 금액 없는 급부의 빈 감액은 "감액 없음"이 아니다(읽지 않았을 수 있다). 값이 있으면 아래에서 비교한다
        red.update({"판정": HOLD, "사유": HOLD_SAME_FORM_CUT if bf == of else HOLD_FORM_CUT})
    elif cut_exception(base) or cut_exception(other):
        red.update({"판정": HOLD, "사유": HOLD_EXCEPTION})
    else:
        red["판정"] = compare_reduction(base["red"], other["red"])
    pay = compare_pay(base.get("limit"), other.get("limit"), bf, of)
    items = [wait, red, pay]
    if scope:
        return {"판정": HOLD, "보류밖판정": None, "지급형태": HOLD, "범위보류": scope,
                "항목": [{**i, "판정": HOLD, "사유": HOLD_SCOPE} for i in items]}
    overall = combine(i["판정"] for i in items)
    rest = combine(i["판정"] for i in items if i["판정"] != HOLD) if overall == HOLD else None
    return {"판정": overall, "보류밖판정": rest, "지급형태": pay["판정"], "항목": items}


AMOUNT_REASON = {"x": "금액 자료 없음", "p": "검수 대기 값이 있어 비교 결과를 보류함", "q": "매핑 검수 대기 급부만 있음",
                 "u": "타사 종형이 이 나이에 가입할 수 없음", "v": "기준 종형이 이 나이에 가입할 수 없음",
                 "n": "타사 종형에 없음", "o": "기준 종형에 없음", "": "양사 미보유"}


def amount_verdict(code: str) -> dict[str, Any]:
    """compare.verdict 부호(상대 쪽)를 기준 쪽 지급액 판정으로 옮긴다. 다섯 글자 부호의 둘째 글자가 지급액이다."""
    if len(code) == 5:
        return {"비교표부호": code, "지급액": {"+": WORSE, "-": BETTER, "=": SAME}[code[1]], "사유": None}
    return {"비교표부호": code, "지급액": None, "사유": AMOUNT_REASON.get(code, code)}


# ---------- 보유 ----------
def variant_label(data: Data, vid: str) -> str:
    """사유 글에 적는 종형 이름: "한화생명 간편가입형(1년)"(회사 이름과 표시 종형명(names.phrase_kind. 종형명이 "단일"이면 상품 이름).
    sales 의 _peer_name 과 같은 꼴)."""
    v = data.variants.get(vid) or {}
    return f"{data.org_name(v.get('기관코드'))} {N.phrase_kind(data, vid)}"


def pending_text(data: Data, vid: str, kind: str, n: int) -> str:
    """검수 대기 사유 글: "한화생명 간편가입형(1년) 추출 검수 대기 6건". kind 는 PENDING_MAPPING 이나 PENDING_EXTRACT 다."""
    return f"{variant_label(data, vid)} {kind} {n}건"


class Holding:
    """한 종형의 표준담보별 급부. compare.collect를 그대로 쓴다."""

    def __init__(self, data: Data, vid: str):
        self.data, self.vid = data, vid
        self.confirmed, self.waiting, self.loose = C.collect(data, vid)
        self.has = set(self.confirmed)
        self.possible = self.has | set(self.waiting)
        # 확정 급부가 없는 담보 가운데 적재하지 않은 급부의 추정 담보: {표준담보ID: [목록의 줄]}(unloaded.py). 보유(has)와 추정 보유(possible)에는
        # 넣지 않는다. 비교할 담보와 보장 범위를 정하는 데 쓰이는 값이라, 목록의 추정만으로 바뀌지 않게 따로 둔다
        self.unloaded = {s: rows for s, rows in U.of(data, vid).items() if s not in self.has}
        self.maybe = self.possible | set(self.unloaded)
        # 확정 급부가 있지만 대표 급부를 확정하지 못하게 하는 줄: {표준담보ID: [목록의 줄]}(unloaded.unfixed)
        self.unfixed = {s: rows for s in U.of(data, vid) if (rows := U.unfixed(data, vid, s, self.confirmed.get(s, [])))}
        # 다른 담보로 매핑한 급부가 함께 보장하는 담보: {표준담보ID: Extra}(extra_cover.py). 우체국 종형은 비어 있다. 보유(has)에는 넣지 않는다
        self.extra = XC.of(data, vid)
        # 보장하는지 확인하지 못한 담보: {표준담보ID: 사유구분}(unconfirmed.py). 우체국 종형은 비어 있다
        self.unconfirmed = UC.of(data, vid)
        self.certain = {s for s, views in self.confirmed.items() if any(v["id"] not in data.pending_benefit for v in views)}
        self._cores: dict[str, dict] = {}

    def core(self, sid: str) -> dict[str, Any]:
        if sid not in self._cores:
            self._cores[sid] = C.cell_core(self.data, self.confirmed.get(sid, []), Cond(), bool(self.waiting.get(sid)))
        return self._cores[sid]

    def rep(self, sid: str) -> dict[str, Any] | None:
        core = self.core(sid)
        return self.confirmed[sid][core["rep"]] if core.get("kind") == "ok" else None

    def cover(self, relations: Relations, sid: str, held: Iterable[str] | None = None) -> Cover:
        """담보 sid 를 보장하는 모양. held 를 주지 않으면 확정 급부의 담보(has)로 본다. 관계로 덮지 못하면 함께 보장하는 담보의 목록을 본다."""
        return XC.cover(relations, sid, self.has if held is None else held, self.extra)

    def cover_ids(self, relations: Relations, sid: str) -> list[str]:
        """담보 sid 를 관련 담보로 보장하는 근거 급부ID. 관계로 덮으면 덮는 담보의 대표 급부, 목록으로 덮으면 함께 보장하는 그 급부다."""
        found = relations.cover(sid, self.has)
        return list(self.extra[sid].benefits) if found.kind == COVER_NONE and sid in self.extra else self.rep_ids(found.via)

    def rep_ids(self, sids: Iterable[str]) -> list[str]:
        return [r["id"] for r in (self.rep(s) for s in sids if s in self.confirmed) if r]

    def blockers(self, sid: str) -> list[str]:
        """이 담보의 비교를 뺄 사유. 매핑 검수 대기 급부(표준담보 매핑을 담당자가 확인하지 않음)와 추출 검수 대기 급부(작업
        로그의 사람검토이관), 적재하지 않은 급부 때문에 대표 급부를 확정하지 못함(unfixed). 사유 앞에 종형 이름을 붙인다(pending_text,
        unfixed_text)."""
        out = []
        if self.waiting.get(sid):
            out.append(pending_text(self.data, self.vid, PENDING_MAPPING, len(self.waiting[sid])))
        logs = [v for v in self.confirmed.get(sid, []) if v["id"] in self.data.pending_benefit]
        if logs:
            out.append(pending_text(self.data, self.vid, PENDING_EXTRACT, len(logs)))
        if self.unfixed.get(sid):
            out.append(unfixed_text(self.data, self.vid))
        return out

    def other_lines(self, sid: str, rep: dict[str, Any] | None) -> int:
        """대표 급부 밖에 조건(면책, 감액, 감액예외 유무(cut_exception), 지급 형태 꼬리표)이 대표와 다른 확정 급부 수. 판정에는 쓰지 않고 적기만 한다.

        compare.pick_rep은 금액을 모를 때 조건이 엄격한 줄을 대표로 고르므로, 상대 종형에 조건이 더 나은 다른 줄이 있을 수 있다.
        """
        return len(self.other_line_ids(sid, rep))

    def other_line_ids(self, sid: str, rep: dict[str, Any] | None) -> list[str]:
        """other_lines가 세는 급부의 급부ID. 영업 인사이트의 단정 주의 목록이 근거 쪽을 적을 때 쓴다."""
        if rep is None:
            return []
        sig = condition_signature(rep)
        return [v["id"] for v in self.confirmed.get(sid, []) if v["id"] != rep["id"] and condition_signature(v) != sig]


GENERAL_MAJOR = "공통보장"
# 보장 범위를 정할 때 세지 않는 공통보장 담보의 급부유형. 사전에서 공통보장이면서 생활자금인 담보(건강관리자금, 보험료 납입지원금,
# 통합생활지원비)는 질병을 보장하는 담보가 아니라 생존이나 보험료 납입을 지원하는 급부다(coverage_scope 의 설명)
SCOPE_NEUTRAL_TYPES = ("생활자금",)
COMBINED_MAJOR, COMBINED_PARTS = "뇌심장보장", ("뇌혈관보장", "심장보장")
FOCUS_KIND = re.compile(r"\[([^\[\]]+?)보장형\]")      # 종형명의 보장형 표기("[암보장형]")


def scope_neutral(row: dict[str, Any]) -> bool:
    """보장 범위를 정할 때 세지 않는 표준담보인지: 보장대분류가 공통보장이고 급부유형이 SCOPE_NEUTRAL_TYPES 에 드는 담보."""
    return row.get("보장대분류") == GENERAL_MAJOR and row.get("급부유형") in SCOPE_NEUTRAL_TYPES


def coverage_scope(data: Data, vid: str, holding: "Holding | None" = None) -> list[str] | None:
    """보장 범위 한정 종형의 비교 범위(보장대분류 목록, compare.GROUP_ORDER 차례). 종합형이면 None.

    종형명에 "[…보장형]"(공시 종형명의 보장형 표기)이 있거나 상품이 보장 범위 한정 상품 표(screen.FOCUS_PRODUCTS. 종형명이 "단일"이라
    표기가 없는 상품, 2026-12-23)에 있고, 종형이 가진 표준담보(Holding.possible: 확정과 추천이 있는 매핑 대기)의 보장대분류에
    공통보장이 없으면 범위 한정 종형이다.
    뇌혈관보장이나 심장보장이 있으면 둘을 함께 보장하는 뇌심장보장도 범위에 넣는다. 가진 표준담보가 없으면 None 이다.

    공통보장 담보 가운데 급부유형이 생활자금인 담보(scope_neutral)는 범위 한정 여부와 비교 범위를 정할 때 세지 않는다. 이런 담보는
    질병을 보장하는 담보가 아니라 생존 시 지급하는 건강관리자금이나 보험료 납입지원금 같은 급부라서, 암보장형 종형이 건강관리자금을
    가졌다는 이유만으로 종합형이 되면 안 되기 때문이다(사전 전체로 범위를 넓히면 더간편건강보험 2504 의 [암보장형], [2대질병보장형]
    종형이 이 담보를 가진다). 그 담보는 비교 범위(공통보장)에 들지 않으므로 담보 비교 표와 시사점에서도 빠지고, 비교 범위 안내의
    범위 밖 담보 수(sales.scope_note)에 들어간다. 화면 범위의 급부유형에 생활자금이 없으면(2026-12-10 에 넓히기 전의 config.SCREEN_TYPES 가 그랬다)
    사전에 그런 담보가 없으므로 이 규칙이 없던 때와 결과가 같다.

    보종에 비교 범위를 정한 종형(screen.line_scope. 상해보험)은 종형명이나 가진 담보와 관계없이 그 범위의 보장대분류다(2026-12-14).
    비교 범위를 따로 정한 보장 범위 한정 상품(screen.focus_scope. 암케어보험 등)도 그 범위의 보장대분류다(2026-12-23). 비교할 담보를
    정한 상품(screen.focus_stds. 당뇨안심보험)은 전체를 비교하는 대분류가 없어 빈 목록이다(2026-12-24. None 이 아니다).
    담보 하나가 범위 안인지는 in_scope 로 본다."""
    fixed = SC.line_scope(data, vid)
    if fixed is None:
        fixed = SC.focus_scope(data, vid)
    if fixed is not None:
        return [m for m in C.GROUP_ORDER if m in fixed] + sorted(m for m in fixed if m not in C.GROUP_ORDER)
    if not FOCUS_KIND.search(str(data.variants[vid].get("종형명") or "")) and SC.focus_name(data, vid) is None:
        return None
    h = holding if holding is not None else Holding(data, vid)
    majors = {data.std[s]["보장대분류"] for s in h.possible if s in data.std and not scope_neutral(data.std[s])}
    if not majors or GENERAL_MAJOR in majors:
        return None
    if majors & set(COMBINED_PARTS):
        majors.add(COMBINED_MAJOR)
    return [m for m in C.GROUP_ORDER if m in majors] + sorted(m for m in majors if m not in C.GROUP_ORDER)


def _focus_outside(data: Data, vid: str) -> list[str]:
    """비교 범위를 따로 정한 보장 범위 한정 상품(screen.focus_scope)의 종형이 그 대분류와 비교하기로 정한 담보(screen.focus_stds) 밖에 가진
    표준담보(Holding.possible, 담보 순서대로). 그 밖의 종형은 빈 목록이다. 자료마다 종형 하나를 한 번만 센다."""
    fixed, named = SC.focus_scope(data, vid), SC.focus_stds(data, vid)
    if fixed is None:
        return []
    cache = data.__dict__.setdefault("_focus_outside", {})
    if vid not in cache:
        order = std_order(data)
        cache[vid] = sorted((s for s in Holding(data, vid).possible if s in data.std and data.std[s]["보장대분류"] not in fixed
                             and s not in named), key=lambda s: order[s])
    return cache[vid]


def focus_extras(data: Data, vid: str) -> list[str]:
    """비교 범위를 따로 정한 보장 범위 한정 상품의 종형이 그 대분류 밖에 가진 표준담보 가운데 비교하는 담보. 대분류는 범위 밖이어도 이
    담보만은 비교한다(in_scope). 비교하지 않기로 한 담보(screen.FOCUS_UNCOMPARED)는 뺀다(focus_uncompared)."""
    skipped = uncompared(data, vid)
    return [s for s in _focus_outside(data, vid) if s not in skipped]


def focus_uncompared(data: Data, vid: str) -> list[str]:
    """비교 범위를 따로 정한 보장 범위 한정 상품의 종형이 그 대분류 밖에 가졌지만 비교하지 않는 표준담보(screen.FOCUS_UNCOMPARED).
    비교 표와 인사이트에 나오지 않으므로 비교 범위 안내에 이름과 이유를 적는다(sales.scope_note)."""
    return [s for s in _focus_outside(data, vid) if s in SC.FOCUS_UNCOMPARED]


def uncompared(data: Data, vid: str) -> dict[str, str]:
    """기준 종형이 가졌지만 비교하지 않는 표준담보 → 이유(담보 순서대로). 보장 범위 한정 상품의 focus_uncompared 와, 종합형에도 적용하는
    screen.HELD_UNCOMPARED 의 담보다(2026-12-24). 담보 비교 표, 시사점, 치료 단계표에서 빼고 비교 범위 안내에 이름과 이유를 적는다
    (sales.scope_note). 이 담보를 갖지 않은 기준 종형에는 적용하지 않는다. 자료마다 종형 하나를 한 번만 센다."""
    cache = data.__dict__.setdefault("_uncompared", {})
    if vid not in cache:
        why = {s: SC.FOCUS_UNCOMPARED[s] for s in focus_uncompared(data, vid)}
        listed = [s for s in SC.HELD_UNCOMPARED if s in data.std]
        if listed:
            held = Holding(data, vid).possible
            why.update({s: SC.HELD_UNCOMPARED[s] for s in listed if s in held})
        order = std_order(data) if len(why) > 1 else {}
        cache[vid] = {s: why[s] for s in sorted(why, key=lambda s: order.get(s, 0))}
    return cache[vid]


def in_scope(data: Data, vid: str, scope: list[str] | None, sid: str) -> bool:
    """표준담보 sid 가 기준 종형 vid 의 비교 범위(scope, coverage_scope 의 값) 안인지. 가졌지만 비교하지 않는 담보(uncompared)는 늘 거짓이다.
    범위가 없으면(종합형) 그 밖은 모두 참이고, 있으면 담보의 보장대분류가 범위 안이어야 한다. 보종에 정한 범위(screen.LINE_SCOPES.
    상해보험)도 대분류로만 정한다(공통보장은 전체가 든다). 비교 범위를 따로 정한 보장 범위 한정 상품은 대분류가 범위 밖이어도 비교하기로
    정한 담보(screen.focus_stds)와 그 종형이 가진 담보(focus_extras)는 범위 안이다."""
    if sid in uncompared(data, vid):
        return False
    if scope is None:
        return True
    s = data.std.get(sid)
    return s is not None and (s["보장대분류"] in scope or sid in SC.focus_stds(data, vid) or sid in focus_extras(data, vid))


LOOSE_UNKNOWN = "모름"        # loose_groups 의 분류: 같은 이름의 확정 급부가 없어 해당될 수 있는 담보를 정하지 못함


def _name_key(name: Any) -> str:
    return "".join(str(name or "").split())


def _confirmed_by_name(data: Data) -> dict[str, set[str]]:
    """원시급부명(띄어쓰기를 뺀 것)마다 그 이름의 급부가 확정(자동확정, 승인, 수정)으로 매핑된 표준담보. 자료마다 한 번만 센다."""
    cache = data.__dict__.get("_confirmed_by_name")
    if cache is None:
        cache = {}
        for bid, b in data.benefits.items():
            view = data.benefit_view(bid)
            if view["std"]:
                cache.setdefault(_name_key(b.get("원시급부명")), set()).add(view["std"])
        data.__dict__["_confirmed_by_name"] = cache
    return cache


def loose_groups(data: Data, holding: "Holding") -> list[dict[str, Any]]:
    """종형의 추천 담보 없는 매핑 대기 급부(Holding.loose)가 해당될 수 있는 담보. 급부마다 {"급부ID", "급부명", "분류", "담보"}이다.
    분류는 같은 원시급부명의 다른 급부가 확정된 표준담보의 (보장대분류, 보장중분류) 목록이고, 담보는 사전에서 그 분류에 드는 표준담보다.
    같은 이름의 확정 급부가 없으면 분류는 LOOSE_UNKNOWN 이고 담보는 사전 전부다(어느 담보인지 모르므로 어느 담보도 없다고 단정하지 않는다).
    담보ID 나 이름 규칙을 적지 않고 매핑 자료에서 읽는다."""
    named = _confirmed_by_name(data)
    out = []
    for view in holding.loose:
        sids = named.get(_name_key(view.get("name")), set())
        groups = sorted({(data.std[x]["보장대분류"], data.std[x]["보장중분류"]) for x in sids if x in data.std})
        if groups:
            hit = sorted(x for x, r in data.std.items() if (r["보장대분류"], r["보장중분류"]) in groups)
            out.append({"급부ID": view["id"], "급부명": view.get("name"), "분류": groups, "담보": hit})
        else:
            out.append({"급부ID": view["id"], "급부명": view.get("name"), "분류": LOOSE_UNKNOWN, "담보": sorted(data.std)})
    return out


def _cover_key(c: Cover) -> tuple:
    return (c.kind, c.partial)


def cover_unloaded(relations: Relations, h: Holding, sid: str) -> bool:
    """적재하지 않은 급부를 가졌다고 쳤을 때 이 담보의 덮임이 달라지는지(그 담보 자체이거나, 그 담보를 덮는 넓은 담보나 부분 담보).
    규칙은 unloaded.unsure 다(초기 버전 화면과 d.json 도 같은 함수를 쓴다)."""
    return U.unsure(relations, h.has, h.waiting, h.unloaded, sid, h.extra)


def unsure_kind(relations: Relations, h: Holding, sid: str) -> str | None:
    """종형이 담보 sid 를 가졌는지 확인하지 못한 까닭(UNSURE_TEXT 의 열쇠)이나 None. 적재하지 않은 급부 때문이면 그 까닭을 먼저 적는다. 기준 종형이
    가진 담보에만 쓴다."""
    return UNLOADED_KIND if cover_unloaded(relations, h, sid) else UC.unsure(relations, h.has, h.unconfirmed, sid, h.extra)


def unsure_text(data: Data, vid: str, kind: str) -> str:
    """가졌는지 확인하지 못한 까닭의 사유 글(UNSURE_TEXT)."""
    return UNSURE_TEXT[kind].format(종형=variant_label(data, vid))


def unloaded_text(data: Data, vid: str) -> str:
    """적재하지 않은 급부의 사유 글: "메트라이프생명 360 종합보장보험에 급부를 적재하지 않은 특약이 있어 보유 여부를 확인하지 못했습니다"."""
    return unsure_text(data, vid, UNLOADED_KIND)


def unfixed_text(data: Data, vid: str) -> str:
    """대표 급부를 확정하지 못한 비교 건의 사유 글(UNFIXED_TEXT)."""
    return UNFIXED_TEXT.format(종형=variant_label(data, vid))


# ---------- 시사점 ----------
def score(kind: str, direction: str | None, companies: int, major: str) -> int:
    """우선순위 점수. 식은 모듈 설명에 있다."""
    return (COMPANY_WEIGHT * companies + (FIELD_WEIGHT if major in FOCUS_MAJORS else 0)
            + TYPE_WEIGHT.get((kind, direction if kind in (CONDITION, SCOPE) else None), 0))


def std_order(data: Data) -> dict[str, int]:
    """비교표(compare.build)와 같은 담보 순서. 대분류 순서, 중분류, 표준담보ID."""
    majors = C.GROUP_ORDER + [m for m in dict.fromkeys(s["보장대분류"] for s in data.std.values()) if m not in C.GROUP_ORDER]
    ranked = sorted(data.std.values(), key=lambda s: (majors.index(s["보장대분류"]), str(s["보장중분류"]), str(s["표준담보ID"])))
    return {s["표준담보ID"]: i for i, s in enumerate(ranked)}


class _Base:
    """기준 종형 하나와 맞붙는 종형을 견준다."""

    def __init__(self, data: Data, relations: Relations, base: str, peers: list[str], hold: dict[str, Holding],
                 order: dict[str, int]):
        self.data, self.rel, self.base, self.peers, self.order = data, relations, base, peers, order
        self.B = hold[base]
        self.P = [hold[p] for p in peers]
        self.insights: list[dict] = []
        self.dropped: list[dict] = []
        self.pairs = 0
        self.pair_list: list[dict] = []
        self.dropped_pairs: list[dict] = []
        self.held_pairs: list[dict] = []
        self.spread = {p: Counter() for p in peers}
        self.scope = coverage_scope(data, base, self.B)
        self.fixed_scope = SC.line_scope(data, base) is not None or SC.focus_scope(data, base) is not None
        self.skipped = uncompared(data, base)
        # 기준 종형의 추천 담보 없는 매핑 대기 급부가 해당될 수 있는 담보(loose_groups). 이 담보는 기준 종형에 없다고 단정하지 않는다
        self.loose = {x for g in loose_groups(data, self.B) for x in g["담보"]}

    # ---- 이름 ----
    def org(self, vid: str) -> str:
        return self.data.org_name(self.data.variants[vid].get("기관코드"))

    def std_name(self, sid: str) -> str:
        s = self.data.std.get(sid)
        return s["표준담보명"] if s else sid

    def names(self, sids: Iterable[str]) -> list[str]:
        return [self.std_name(s) for s in sids]

    def sort_key(self, sid: str) -> tuple:
        return (self.order.get(sid, len(self.order)), sid)

    # ---- 만들기 ----
    def make(self, kind: str, direction: str | None, sid: str, peers: list[str], items: list[dict], evidence: dict,
             extra: dict, amounts: dict | None = None, removed: list[dict] | None = None) -> dict:
        s = self.data.std[sid]
        v = self.data.variants[self.base]
        orgs = list(dict.fromkeys(self.data.variants[p].get("기관코드") for p in peers))
        n = len(orgs)
        key = f"{kind}|{direction or ''}|{self.base}|{sid}"
        out = {
            "시사점ID": "INS_" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12],
            "유형": kind, "방향": direction,
            "표준담보ID": sid, "표준담보명": s["표준담보명"], "보장대분류": s["보장대분류"], "보장중분류": s["보장중분류"],
            "급부유형": s["급부유형"],
            "기준종형ID": self.base, "비교종형ID": list(peers),
            "항목": items, "근거": evidence,
            "점수": score(kind, direction, n, s["보장대분류"]),
            "변수": {"담보": s["표준담보명"], "대분류": s["보장대분류"], "중분류": s["보장중분류"],
                   "기준회사": self.org(self.base), "기준종형": v.get("종형명"), "기준상품": v.get("공시상품명"),
                   "상대회사": [self.data.org_name(o) for o in orgs], "상대수": n, **extra},
        }
        if amounts is not None:
            out["지급액"] = amounts
        if removed:
            out["뺀비교종형"] = removed
        return out

    def drop(self, kind: str, direction: str | None, sid: str, peers: list[str], reasons: list[str]) -> None:
        self.dropped.append({"유형": kind, "방향": direction, "표준담보ID": sid, "표준담보명": self.std_name(sid),
                             "비교종형ID": list(peers), "사유": reasons})

    def cover_item(self, vid: str, c: Cover) -> dict[str, Any]:
        return {"종형ID": vid, "덮임": c.kind, "덮는담보": self.names(c.via), "일부만": c.partial,
                "빠진부분담보": self.names(c.missing), "좁은담보": self.names(c.narrower)}

    # ---- 기준 종형에 없는 담보: 빈자리, 범위 차이(기준에 없음) ----
    def missing_side(self) -> None:
        B = self.B
        for sid in sorted({s for h in self.P for s in h.possible} - B.has, key=self.sort_key):
            if sid not in self.data.std:
                continue
            if not in_scope(self.data, self.base, self.scope, sid):
                continue
            holders = [h for h in self.P if sid in h.has]
            maybe = [h for h in self.P if sid in h.possible]
            by_unloaded = len(maybe) < GAP_MIN       # 적재하지 않은 급부까지 세어야 가진 회사 수가 찬다
            if by_unloaded:
                maybe = [h for h in self.P if sid in h.maybe]
                if len(maybe) < GAP_MIN:
                    continue
            cov = self.rel.cover(sid, B.has)
            kind, direction = (GAP, None) if cov.kind == COVER_NONE else (SCOPE, MISSING_SIDE)
            sure = [h for h in holders if sid in h.certain]
            reasons = []
            if _cover_key(self.rel.cover(sid, B.possible)) != _cover_key(cov):
                reasons.append(f"기준 종형에 이 담보를 보장할 수 있는 {PENDING_MAPPING} 급부가 있음")
            if sid in self.loose:
                reasons.append(f"기준 종형에 이 담보에 해당될 수 있는 {PENDING_MAPPING} 급부(매핑 후보 담보 없음)가 있음")
            if len(holders) < GAP_MIN:
                reasons.append(UNLOADED_COUNT if by_unloaded else f"보유 회사 수가 {PENDING_MAPPING} 급부에 달려 있음")
            elif len(sure) < GAP_MIN:
                reasons.append(f"보유한 쪽의 이 담보 급부가 모두 {PENDING_EXTRACT}")
            if reasons:
                self.drop(kind, direction, sid, [h.vid for h in maybe], reasons)
                continue
            peers = [h.vid for h in sure]
            evidence = {"기준": B.rep_ids(cov.via if cov.held else cov.narrower),
                        "비교": {h.vid: h.rep_ids([sid]) for h in sure}}
            items = [self.cover_item(self.base, cov)]
            extra = {"가진회사": [self.org(p) for p in peers]}
            if kind == SCOPE:
                extra.update({"방향": direction, "덮임": cov.kind, "덮는담보": self.names(cov.via), "일부만": cov.partial,
                              "빠진부분담보": self.names(cov.missing)})
            else:
                extra["기준좁은담보"] = self.names(cov.narrower)
            self.insights.append(self.make(kind, direction, sid, peers, items, evidence, extra))

    # ---- 기준 종형이 가진 담보: 고유, 범위 차이(기준에만 있음), 조건 격차, 설계 차이 ----
    def held_side(self) -> None:
        B = self.B
        if not self.P:
            return
        for sid in sorted(B.has, key=self.sort_key):
            # 비교 범위를 정해 둔 기준 종형(상해보험, screen.FOCUS_SCOPES 의 상품)은 범위 밖 담보를 담보 비교 표(console4.build_cover)처럼
            # 비교하지 않는다. 가진 담보로 범위를 정하는 건강보험 범위 한정 종형은 가진 담보를 모두 본다(생활자금 담보는 범위와 관계없이
            # 본다. coverage_scope). 가졌지만 비교하지 않는 담보(uncompared)는 종합형에서도 비교하지 않는다
            if sid in self.skipped or (self.fixed_scope and not in_scope(self.data, self.base, self.scope, sid)):
                continue
            covs = {h.vid: h.cover(self.rel, sid) for h in self.P}
            same = [h for h in self.P if covs[h.vid].kind == COVER_SAME]
            if same:
                self.common(sid, same)
                continue
            kind, direction = (UNIQUE, None) if not any(c.held for c in covs.values()) else (SCOPE, ONLY_SIDE)
            reasons = []
            if any(_cover_key(h.cover(self.rel, sid, h.possible)) != _cover_key(covs[h.vid]) for h in self.P):
                reasons.append(f"비교 대상 종형에 이 담보를 보장할 수 있는 {PENDING_MAPPING} 급부가 있음")
            if sid not in B.certain:
                reasons.append(f"기준 종형의 이 담보 급부가 모두 {PENDING_EXTRACT}")
            peers = [h.vid for h in self.P]
            unsure = {h.vid: why for h in self.P if (why := unsure_kind(self.rel, h, sid))}
            if reasons:
                self.drop(kind, direction, sid, peers, reasons)
                continue
            if unsure:
                self.drop(kind, direction, sid, list(unsure), [UNSURE_PEER[k] for k in UNSURE_PEER if k in unsure.values()])
                continue
            items = [self.cover_item(h.vid, covs[h.vid]) for h in self.P]
            evidence = {"기준": B.rep_ids([sid]),
                        "비교": {h.vid: h.cover_ids(self.rel, sid) for h in self.P if covs[h.vid].held}}
            if kind == UNIQUE:
                extra = {"없는회사": [self.org(p) for p in peers]}
            else:
                extra = {"방향": direction,
                         "덮는회사": [self.org(h.vid) for h in self.P if covs[h.vid].held],
                         "덮는담보": {self.org(h.vid): self.names(covs[h.vid].via) for h in self.P if covs[h.vid].held}}
            self.insights.append(self.make(kind, direction, sid, peers, items, evidence, extra))

    def common(self, sid: str, same: list[Holding]) -> None:
        B = self.B
        rows = []
        for h in same:
            self.pairs += 1
            rb, ro = B.rep(sid), h.rep(sid)
            if rb is None or ro is None:
                res = {"판정": HOLD, "보류밖판정": None, "지급형태": HOLD,
                       "항목": [{"항목": "대표 급부", "기준": None, "상대": None, "판정": HOLD, "사유": HOLD_NO_REP}]}
            else:
                res = compare_conditions(rb, ro, scope_reason(self.data, rb, ro))
            amount = amount_verdict(C.verdict(h.core(sid), B.core(sid)))
            if amount["비교표부호"] == "x" and ((rb and rb.get("form")) or (ro and ro.get("form"))):
                amount = {**amount, "사유": AMOUNT_FORM}
            blocked = B.blockers(sid) + h.blockers(sid)
            row = {"종형ID": h.vid, "res": res, "amount": amount, "blocked": blocked,
                   "ids": (rb["id"] if rb else None, ro["id"] if ro else None),
                   "others": {"기준": B.other_lines(sid, rb), "상대": h.other_lines(sid, ro)}}
            rows.append(row)
            pair = {"표준담보ID": sid, "표준담보명": self.std_name(sid), "비교종형ID": h.vid, "판정": res["판정"],
                    "보류밖판정": res["보류밖판정"], "지급형태": res["지급형태"]}
            self.pair_list.append({**pair, "뺌": bool(blocked)})
            if blocked:
                self.dropped_pairs.append({**pair, "사유": blocked})
            else:
                self.spread[h.vid][res["판정"]] += 1
                if res["판정"] == HOLD:
                    why = ([f"{REP_ITEM}: {res['범위보류']}"] if res.get("범위보류")
                           else [f"{i['항목']}: {i['사유']}" for i in res["항목"] if i["판정"] == HOLD])
                    self.held_pairs.append({**pair, "사유": why,
                                            "항목": res["항목"]})

        def emit(kind: str, direction: str | None, hit: list[dict]) -> None:
            if not hit:
                return
            kept = [r for r in hit if not r["blocked"]]
            removed = [{"종형ID": r["종형ID"], "사유": r["blocked"]} for r in hit if r["blocked"]]
            if not kept:
                self.drop(kind, direction, sid, [r["종형ID"] for r in hit], list(dict.fromkeys(x for r in hit for x in r["blocked"])))
                return
            peers = [r["종형ID"] for r in kept]
            if kind == CONDITION:
                items = [{"종형ID": r["종형ID"], **i} for r in kept for i in r["res"]["항목"] if i["판정"] != SAME]
                extra = {"방향": direction,
                         "차이": {self.org(r["종형ID"]): [f"{i['항목']} {i['기준']} 대 {i['상대']}"
                                                         for i in r["res"]["항목"] if i["판정"] != SAME] for r in kept}}
            else:
                items = [{"종형ID": r["종형ID"], **i} for r in kept for i in r["res"]["항목"] if i["항목"] == PAY]
                pay = next(i for i in kept[0]["res"]["항목"] if i["항목"] == PAY)
                extra = {"기준지급형태": pay["기준"],
                         "상대지급형태": {self.org(r["종형ID"]): next(i["상대"] for i in r["res"]["항목"] if i["항목"] == PAY)
                                     for r in kept}}
            evidence = {"기준": [kept[0]["ids"][0]] if kept[0]["ids"][0] else [],
                        "비교": {r["종형ID"]: [r["ids"][1]] if r["ids"][1] else [] for r in kept}}
            amounts = {r["종형ID"]: r["amount"] for r in kept}
            ins = self.make(kind, direction, sid, peers, items, evidence, extra, amounts, removed)
            ins["대표밖조건다른줄"] = {r["종형ID"]: r["others"] for r in kept}
            self.insights.append(ins)

        for direction in (WORSE, BETTER):
            emit(CONDITION, direction, [r for r in rows if r["res"]["판정"] == direction])
        emit(DESIGN, None, [r for r in rows if r["res"]["지급형태"] == DIFF])

    def run(self) -> dict[str, Any]:
        self.missing_side()
        self.held_side()
        type_rank = {t: i for i, t in enumerate(TYPES)}
        self.insights.sort(key=lambda x: (-x["점수"], type_rank[x["유형"]], self.sort_key(x["표준담보ID"]), str(x["방향"])))
        v = self.data.variants[self.base]
        kept = Counter(x["유형"] for x in self.insights)
        dropped = Counter(x["유형"] for x in self.dropped)
        return {
            "종형ID": self.base, "회사": self.org(self.base), "공시상품명": v.get("공시상품명"), "종형명": v.get("종형명"),
            "심사유형": v.get("심사유형"), "간편고지약칭": v.get("간편고지약칭"), "보장범위": self.scope,
            "맞붙는종형": [{"종형ID": p, "회사": self.org(p), "공시상품명": self.data.variants[p].get("공시상품명"),
                        "종형명": self.data.variants[p].get("종형명"), "심사유형": self.data.variants[p].get("심사유형"),
                        "간편고지약칭": self.data.variants[p].get("간편고지약칭")} for p in self.peers],
            "보유담보수": {vid: len(h.has) for vid, h in [(self.base, self.B)] + [(h.vid, h) for h in self.P]},
            "추천없는대기급부": {vid: len(h.loose) for vid, h in [(self.base, self.B)] + [(h.vid, h) for h in self.P]},
            "유형별": {t: kept.get(t, 0) for t in TYPES},
            "뺀수": {t: dropped.get(t, 0) for t in TYPES},
            "비교쌍": self.pairs, "뺀비교쌍": len(self.dropped_pairs), "비교쌍목록": self.pair_list,
            "조건우열분포": {p: {k: self.spread[p].get(k, 0) for k in VERDICTS} for p in self.peers},
            "시사점": self.insights, "뺀시사점": self.dropped, "뺀비교": self.dropped_pairs, "보류비교": self.held_pairs,
        }


def base_variants(data: Data) -> tuple[list[str], list[str]]:
    """(견줄 종형, 기준 종형). 견줄 종형은 자료 기준일에 판매 중인 정밀비교 종형에서 화면 비교에서 빼는 종형(screen.excluded)을 뺀 것이고,
    기준 종형은 그 가운데 우리 기관 종형이다. 초기 버전 화면(compare.build)은 이 함수를 쓰지 않는다.
    판매가 끝난 종형(Data.ended)은 우리 기관과 타사 모두 뺀다. 인수기준 비교(sales._selling)와 같은 기준이다(2026-12-29 권고로 정함,
    실무자 미확인. 그 전에는 우리 기관만 걸러 판매가 끝난 타사 종형이 담보 비교에 남을 수 있었다).
    차례는 화면의 회사 차례(Data.screen_order. config.SCREEN_ORGS)다. 맞붙는 종형(compare.peers)과 담보 비교표의 열(cover.json 의 cols)이
    이 차례를 따른다."""
    vids = [v for v in data.screen_order if data.variants[v].get("비교역할구분") == C.COMPARE_ROLE
            and not data.ended(v) and not SC.excluded(data, v)]
    bases = [v for v in vids if data.variants[v].get("기관코드") == HOME_ORG]
    return vids, bases


def order_bases(data: Data, bases: list[str], hold: dict[str, Holding] | None = None) -> list[str]:
    """기준 종형의 화면 차례. 맨 앞은 화면이 처음 여는 기준 종형(종합형 가운데 screen.default_base), 그다음 같은 상품(모상품ID)의
    다른 종합형, 그다음 다른 종합형 상품, 끝에 보장 범위 한정 종형(coverage_scope)이다. 묶음 안은 bases 차례다.
    보장 범위 한정 종형 가운데 보종에 비교 범위를 정한 종형(screen.line_scope. 상해보험)은 건강보험 범위 한정 종형 뒤에 둔다.
    종합형이 없으면 bases 차례 그대로다. 화면 JS 는 목록의 첫 항목을 기본값으로 쓴다."""
    hold = {} if hold is None else hold
    for b in bases:
        if b not in hold:
            hold[b] = Holding(data, b)
    limited = [b for b in bases if coverage_scope(data, b, hold[b]) is not None]
    limited.sort(key=lambda b: SC.line_scope(data, b) is not None)       # 안정 정렬이라 묶음 안은 bases 차례다
    wide = [b for b in bases if b not in limited]
    if not wide:
        return list(bases)
    first = SC.default_base(data, wide)
    same = [b for b in wide if b != first and SC.product_of(data, b) == SC.product_of(data, first)]
    return [first] + same + [b for b in wide if b != first and b not in same] + limited


def org_of_benefit(data: Data, bid: str) -> str | None:
    rider = data.riders.get(data.benefits[bid].get("특약ID"))
    variant = data.variants.get(rider["종형ID"]) if rider else None
    return variant.get("기관코드") if variant else None


def pay_tag_stats(data: Data) -> dict[str, dict[str, Any]]:
    """회사별 지급 형태 꼬리표가 붙는 비율. sys_급부의 모든 줄을 센다(종형마다 되풀이되는 줄도 따로 센다)."""
    out: dict[str, dict[str, Any]] = {}
    texts: dict[str, dict[str, bool]] = {}
    for bid, b in data.benefits.items():
        org = org_of_benefit(data, bid) or "?"
        st = out.setdefault(org, {"급부": 0, "문구있음": 0, "꼬리표붙음": 0, "읽지못함": 0, "종류별": Counter()})
        st["급부"] += 1
        tags = pay_tags(b.get("지급횟수제한"))
        if not tags:
            continue
        st["문구있음"] += 1
        read = tags[0].kind != UNREAD
        st["꼬리표붙음" if read else "읽지못함"] += 1
        for t in tags:
            if t.kind != UNREAD:
                st["종류별"][t.kind] += 1
        texts.setdefault(org, {})[_clean(b.get("지급횟수제한"))] = read
    for org, st in out.items():
        seen = texts.get(org, {})
        st["비율"] = round(st["꼬리표붙음"] / st["문구있음"], 4) if st["문구있음"] else None
        st["서로다른문구"] = len(seen)
        st["꼬리표붙은서로다른문구"] = sum(seen.values())
        st["종류별"] = {k: st["종류별"].get(k, 0) for k in TAG_KINDS}
        st["회사"] = data.org_name(org)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != HOME_ORG, kv[0])))


def analyze_pair(data: Data, base: str, peers: Iterable[str], relations: Relations | None = None,
                 hold: dict[str, Holding] | None = None) -> dict[str, Any]:
    """기준 종형 하나를 고른 맞붙는 종형(peers)과 견준 결과. analyze()의 "기준" 한 줄과 같은 꼴이다.

    compare.peers가 고른 짝이 아닌 종형과 견줄 때 쓴다(영업 인사이트의 고객군 지도에서 칸마다 열린 종형끼리 견줄 때).
    hold는 종형별 보유(Holding)를 여러 번 부를 때 다시 만들지 않게 넘기는 저장소다.
    """
    relations = load_relations(within=data.std) if relations is None else relations
    hold = {} if hold is None else hold
    peers = [p for p in peers if p != base]
    for vid in [base] + peers:
        if vid not in hold:
            hold[vid] = Holding(data, vid)
    return _Base(data, relations, base, peers, hold, std_order(data)).run()


def analyze(data: Data, relations: Relations | None = None, base_ids: Iterable[str] | None = None) -> dict[str, Any]:
    """기준 종형별 시사점 목록과 요약 수치.

    relations를 주지 않으면 data/seed/표준담보_관계.jsonl을 읽는다. base_ids를 주면 그 기준 종형만 본다.
    """
    relations = load_relations(within=data.std) if relations is None else relations
    vids, bases = base_variants(data)
    if base_ids is not None:
        wanted = set(base_ids)
        bases = [b for b in bases if b in wanted]
    order = std_order(data)
    hold: dict[str, Holding] = {}
    results = []
    for b in bases:
        peers = [p for p in C.peers(data, b, vids) if p != b]
        for vid in [b] + peers:
            if vid not in hold:
                hold[vid] = Holding(data, vid)
        results.append(_Base(data, relations, b, peers, hold, order).run())
    kept = Counter(t for r in results for t, n in r["유형별"].items() for _ in range(n))
    dropped = Counter(t for r in results for t, n in r["뺀수"].items() for _ in range(n))
    return {
        "자료시각": data.meta.get("snapshot_at"),
        "담보관계수": len(relations),
        "담보관계확인": relations.check(data.std.values()),
        "기준": results,
        "요약": {
            "기준종형수": len(results),
            "시사점수": sum(kept.values()),
            "유형별": {t: kept.get(t, 0) for t in TYPES},
            "뺀수": {t: dropped.get(t, 0) for t in TYPES},
            "비교쌍": sum(r["비교쌍"] for r in results),
            "뺀비교쌍": sum(r["뺀비교쌍"] for r in results),
            "지급형태꼬리표": pay_tag_stats(data),
        },
    }
