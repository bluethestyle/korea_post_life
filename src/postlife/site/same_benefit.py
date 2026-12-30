"""같은 보장금액 기준 비교: 표준담보마다 기준 지급액을 받으려면 회사마다 특약을 얼마 가입해야 하는지.

가입금액의 뜻이 회사마다 달라(암 수술비는 가입금액 100만 원당 우체국 30만 원, 삼성화재 100만 원) 가입금액 단위로 환산한 지급액을
그대로 우열로 보이면 상품 구조 차이가 우열처럼 보인다. 그래서 지급액을 맞춘다(2026-12-02 결정). 기준 지급액 T 는 표준담보 사전의
비교기준단위만원(진단 1,000만 원, 수술 100만 원, 입원일당 1만 원)이다. 설계는
local/backfill/conditions_1202/설계_특약가입조건_결합제약.md 5절.

한 종형, 한 표준담보의 계산(compute)
1. 대표 급부: insights.Holding.rep(담보 비교표의 대표 급부, compare.pick_rep). 대표 급부가 금액 하나로 적을 수 없는 급부
   (차등지급, 실손보상, 분할지급, 현물급부)이거나 금액이 없으면 같은 담보의 확정 금액 급부 가운데 같은 순서로 다시 고른다.
   그런 급부가 없으면 계산하지 않고 사유를 적는다. 그 담보에 매핑 검수 대기 급부가 있어도 확정된 급부가 있으면 그것으로 계산하고
   알림에 "매핑 검수 대기 N건"을 적는다(대기 급부가 대표가 될 수 있어 알린다. 2026-12-02 실무자 답 반영. 그 전에는 계산하지 않았다).
   확정된 급부가 없으면 "매핑 검수 대기 N건"이 계산하지 못한 사유다.
   적재하지 않은 급부가 있어 대표 급부를 확정하지 못한 담보(insights.Holding.unfixed)는 계산하지 않고 사유를 적는다(2026-12-29 권고로 정함,
   실무자 미확인). 적재된 급부가 전용 특약보다 범위가 좁은 급부이면 금액이 실제보다 적게 나와 당사가 많다고 잘못 비교하기 때문이다.
   대표 급부의 보장 범위 한정이 당사와 다른 타사 칸(insights.scope_reason)도 비교 결과가 판정 보류이든 검수 대기이든 계산하지 않고 사유를
   적는다(2026-12-29 권고로 정함, 2026-12-30 판정 보류 밖의 건까지 보완, 실무자 미확인). 보장하는 대상이 다른 급부의 금액을 비교하면(KB손해보험 갑상선암 전용 급부와 갑상선암을 빼고 보장하는 우체국 급부)
   어느 쪽이 많다는 방향이 사실과 다르게 읽히기 때문이다. 같은 타사 칸도 기준 종형에 따라 한정이 같거나 다르므로 비교 건마다 정한다(scoped).
2. 필요 가입금액 = T x 기준가입금액 ÷ 기준지급금액(compare.scaled 의 역산). 가입금액 대비 비율로 적힌 급부(ratio)는
   기준가입금액 100, 기준지급금액이 지급률이라 같은 식이 T ÷ 지급률이 된다(지급률 100%면 가입금액 = 지급액).
3. 가입단위가 있으면 위로 올리고, 최저 가입금액보다 작으면 최저 가입금액으로 올린다. 가입단위는 sys_특약.가입단위만원
   (2026-12-02 추가한 선택 열)이 있으면 그 값, 없거나 비면 그 특약을 대상으로 하는 결합 제약의 근거문구("주계약 보험가입금액
   이내에서 500만원 단위")에서 읽는다. 자료가 없으면 적용하지 않고 알림에 "가입단위 자료 없음", "최저 가입금액 자료 없음"을 적는다.
4. 기본 조건(sales.representative_profile: 기준값 탭의 대표 나이와 성별)에서 Data.age_limit 로 가입 한도 안인지 본다.
   최대연동처럼 다른 특약에 걸린 한도는 5에서 따로 본다.
5. 이미 적재된 결합 제약(선행가입, 최대연동, 의무부가, 배타선택, 합산연동)을 바뀌는 것이 없을 때까지 적용해 함께 가입해야
   하는 특약과 금액을 낸다. 주계약은 늘 포함하고(최저 가입금액), 최대연동(비율)이면 기준 특약을 대상 금액 ÷ 수치 이상으로 올린다.
   합산연동이면 기준 묶음의 가입금액 합계가 대상 묶음 합계 ÷ 수치 이상이 되게 기준 묶음의 특약 하나(이미 넣은 것이 있으면 그것,
   없으면 특약 차례의 첫 특약)를 올린다. 제약묶음키로 묶은 선행가입과 의무부가는 묶음 가운데 하나만 넣는다(이미 넣은 것이 없으면
   특약 차례의 첫 특약, 가입불가 특약은 고르지 않는다). 가입불가 특약은 계산하지 않고 사유를 적으며, 함께 가입해야 하는 특약이
   가입불가이면 그 특약의 한도 판정이 "가입 불가"다.
6. 그 가입금액에서 같은 특약의 다른 급부가 얼마씩 따라오는지(표준담보 이름과 금액, 금액 없는 급부는 유형만).
7. 대표 급부가 체증형(지급횟수제한 문구에 체증, 할증, "가입 후 N년 이상". 담보 비교표의 지급 형태 꼬리표 insights.pay_tags)이면
   급부표의 기준 지급금액(첫 지급액)으로 계산했다는 알림을 적는다.

우위, 열위 같은 비교 결과는 만들지 않는다. 회사별 필요 가입금액, 함께 가입하는 특약, 한도 판정, 계산하지 못한 사유만 준다.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Any, Callable, Iterable

from . import insights as I
from . import rep as REP
from . import screen as SC
from .compare import pick_rep, scaled
from .lineup import SHORT
from .model import GROUP_COLUMN, NOT_OFFERED, SUM_LINK, Cond, Data, MAIN_KIND, _blank
from .sales import has_final, josa, representative_profile

EPS = 1e-9
KNOWN_RULES = ("선행가입", "최대연동", "의무부가", "배타선택", SUM_LINK, NOT_OFFERED)    # combo.KNOWN_RULES 와 같다
UNIT_COLUMN = "가입단위만원"
UNIT_TEXT = re.compile(r"(\d[\d,]*)\s*만\s*원\s*단위")

# 한도 판정(특약 하나). 종합은 아래 차례에서 먼저 나오는 값이다(가장 막히는 것부터)
LIMIT_NOT_OFFERED = "가입 불가"
LIMIT_AGE = "가입연령 밖"
LIMIT_EXCLUSIVE = "함께 가입 불가"
LIMIT_OVER = "한도 초과"
LIMIT_UNKNOWN_AMOUNT = "가입금액 미정"
LIMIT_NO_DATA = "한도 자료 없음"
LIMIT_IN = "한도 이내"
LIMIT_ORDER = (LIMIT_NOT_OFFERED, LIMIT_AGE, LIMIT_EXCLUSIVE, LIMIT_OVER, LIMIT_UNKNOWN_AMOUNT, LIMIT_NO_DATA, LIMIT_IN)
LIMIT_TEXT = {
    LIMIT_NOT_OFFERED: "이 종형에서는 가입할 수 없는 특약입니다(결합 제약 가입불가)",
    LIMIT_AGE: "기본 조건의 나이에 가입할 수 없습니다",
    LIMIT_EXCLUSIVE: "결합 제약(배타선택) 때문에 함께 가입할 수 없습니다",
    LIMIT_OVER: "필요 가입금액이 가입 한도를 초과합니다",
    LIMIT_UNKNOWN_AMOUNT: "최저 가입금액 자료가 없어 가입금액을 정하지 못해 한도와 대조하지 않았습니다",
    LIMIT_NO_DATA: "가입 한도 자료가 없어 한도 이내인지 확인하지 못했습니다(공시 문서에 특약별 한도가 없는 회사가 있습니다)",
    LIMIT_IN: "기본 조건의 나이에서 가입 한도 이내입니다",
}

# 알림(계산은 했고 함께 볼 것)
NOTE_NO_UNIT = "가입단위 자료 없음"
NOTE_NO_MIN = "최저 가입금액 자료 없음"
NOTE_NO_LIMIT = "한도 자료 없음"
NOTE_NO_AGE = "가입연령 자료 없음"
NOTE_EXTRACT = "추출 검수 대기 급부"
NOTE_LIMIT_PENDING = "가입 한도 검수 대기"
NOTE_RAISED = "결합 제약 때문에 가입금액을 올림"
NOTE_ALT_REP = "대표 급부가 금액 하나로 적을 수 없는 급부라 같은 담보의 금액 급부로 계산"
NOTE_STEP = "체증형 급부라 첫 지급액(급부표의 기준 지급금액)으로 계산"
NOTE_GROUP = "'중 하나 이상' 묶음의 결합 제약은 특약 차례의 첫 특약으로 계산"
NOTE_GRADED = REP.GRADED                   # "종별 차등(최고 종 기준)": 대표가 종별 수술 급부이고 최고 종 금액으로 계산
# 대표가 정액 행이고 같은 담보에 최고 종 금액을 알 수 없는 종별 수술 급부가 있음(rep.Choice.mixed, 2026-12-14 보완 C1)
NOTE_GRADE_MIXED = "같은 담보에 최고 종 금액을 알 수 없는 종별 수술 급부가 있어 정액 급부로 계산"

# 계산하지 못한 사유
REASON_UNFIXED = f"적재하지 않은 급부가 있어 {I.PENDING_REP}"      # insights.Holding.unfixed (2026-12-29 권고로 정함, 실무자 미확인)
REASON_SCOPE = "보장 범위 한정이 우체국과 다른 급부"               # insights.scope_reason (2026-12-29 권고로 정함, 실무자 미확인)
GROUPED_REASONS = (REASON_SCOPE, REASON_UNFIXED)               # 비교 건 단위의 사유. 여러 회사에 함께 나와 문장에서 회사를 모아 적는다(skip_lines)
REASON_FORM = "금액 하나로 맞출 수 없는 급부({form})"
REASON_NO_AMOUNT = "기준 금액 자료 없음"
REASON_NO_REP = "대표 급부를 정할 수 없음"
REASON_NO_UNIT_T = "표준담보 사전에 비교기준단위 없음"
REASON_NOT_OFFERED = "이 종형에서는 가입할 수 없는 특약"
REASON_TOP_UNKNOWN = REP.TOP_UNKNOWN       # "최고 종 금액을 알 수 없음": 종별 수술 급부의 최고 종 금액을 지급횟수제한에서도 산출하지 못함
REASON_EXCLUDED = "금액 비교를 하지 않는 담보({form})"    # 표준담보_정의.jsonl 의 금액비교가 거짓인 담보(rep.no_amount_form)

# 올림의 까닭
UP_UNIT, UP_MIN = "가입단위", "최저 가입금액"
CAUSE_MAIN = "주계약"

EXPLAIN = ("표준담보마다 기준 지급액(표준담보 사전의 비교기준단위: 진단 1,000만 원, 수술 100만 원, 입원일당 1만 원)을 받으려면 "
           "회사마다 특약을 얼마 가입해야 하는지 계산했습니다. 필요 가입금액은 기준 지급액 x 기준 가입금액 ÷ 기준 지급금액이고, "
           "가입단위와 최저 가입금액 자료가 있으면 올려 적용합니다. 가입 한도는 기본 조건의 나이에서 봅니다. "
           "비교 결과(우위, 열위)는 산출하지 않습니다.")
FORMULA = "필요 가입금액 = 기준 지급액 x 기준 가입금액 ÷ 기준 지급금액"


def num(x: Any) -> int | float | None:
    if x is None:
        return None
    f = float(x)
    return int(f) if f.is_integer() else round(f, 2)


def money(x: float) -> str:
    """만 원 단위 금액의 글: 1,000만 원, 1억 5,000만 원, 666.67만 원."""
    x = round(float(x), 2)
    if x >= 10000 and float(x).is_integer():
        eok, man = divmod(int(x), 10000)
        return f"{eok:,}억 원" if not man else f"{eok:,}억 {man:,}만 원"
    text = f"{int(x):,}" if float(x).is_integer() else f"{x:,.2f}".rstrip("0").rstrip(".")
    return f"{text}만 원"


# ---------- 특약 자료 ----------
def rider_unit(data: Data, tid: str) -> float | None:
    """특약의 가입단위(만 원). sys_특약.가입단위만원이 있으면 그 값, 열이 없거나(열을 더하기 전 사본) 비면 이 특약을 대상으로 하는
    결합 제약의 근거문구에서 읽는다. 없으면 None."""
    own = data.riders[tid].get(UNIT_COLUMN)
    if not _blank(own) and float(own) > 0:
        return float(own)
    vid = data.riders[tid]["종형ID"]
    for rule in data.constraints_of.get(vid, []):
        if rule.get("대상특약ID") != tid:
            continue
        m = UNIT_TEXT.search(str(rule.get("근거문구") or ""))
        if m:
            return float(m.group(1).replace(",", ""))
    return None


def rider_min(data: Data, tid: str) -> float | None:
    v = data.riders[tid].get("최소가입금액만원")
    return None if v is None else float(v)


def fit(need: float | None, unit: float | None, lo: float | None) -> tuple[float | None, list[str]]:
    """필요 금액에 가입단위 올림과 최저 가입금액 하한을 건다. need 가 None 이면 최저 가입금액(없으면 None)."""
    ups: list[str] = []
    if need is None:
        return lo, ([UP_MIN] if lo is not None else [])
    amount = need
    if unit:
        up = math.ceil(need / unit - EPS) * unit
        if up > need + EPS:
            ups.append(UP_UNIT)
        amount = up
    if lo is not None and amount < lo - EPS:
        amount = lo
        ups.append(UP_MIN)
    return amount, ups


def limit_check(data: Data, tid: str, amount: float | None, cond: Cond, fixed: Iterable[float] = ()) -> dict[str, Any]:
    """특약 하나의 한도 판정. fixed 는 만원 단위 최대연동 상한(다른 특약과 무관한 금액)."""
    if data.not_offered(tid):
        return {"판정": LIMIT_NOT_OFFERED, "상한": None, "검수대기": False}
    lim = data.age_limit(tid, cond)
    if not lim.ok:
        return {"판정": LIMIT_AGE, "상한": None, "검수대기": False}
    caps = [c for c in [lim.amount, *fixed] if c is not None]
    cap = min(caps) if caps else None
    if cap is None:
        verdict = LIMIT_NO_DATA
    elif amount is None:
        verdict = LIMIT_UNKNOWN_AMOUNT
    elif amount > cap + EPS:
        verdict = LIMIT_OVER
    else:
        verdict = LIMIT_IN
    return {"판정": verdict, "상한": num(cap), "검수대기": bool(lim.pending)}


def overall(verdicts: Iterable[str]) -> str:
    found = set(verdicts)
    return next(v for v in LIMIT_ORDER if v in found or v == LIMIT_IN)


# ---------- 결합 제약 ----------
@dataclass
class Need:
    amount: float | None
    causes: list[str]
    texts: list[str]
    picked: bool = False        # "중 하나 이상" 묶음에서 특약 차례로 골라 넣은 특약


def requirements(data: Data, vid: str, tid: str, amount: float | None) -> tuple[dict[str, Need], dict[str, list[float]], list[str]]:
    """tid 를 amount 로 가입할 때 함께 가입해야 하는 특약과 금액. 주계약은 늘 넣는다(최저 가입금액).

    돌려주는 값: ({특약ID: Need}, {특약ID: [만원 단위 최대연동 상한]}, [배타선택에 걸린 기준 특약ID]).
    combo.evaluate 의 규칙과 같지만, 그쪽은 고른 금액을 한도로 깎고 이쪽은 필요한 금액을 맞추려고 기준 특약을 올린다.
    """
    rules = [r for r in data.constraints_of.get(vid, [])
             if r.get("제약유형") in KNOWN_RULES and r.get("대상특약ID") in data.riders
             and (r["제약유형"] == NOT_OFFERED
                  or (r.get("기준특약ID") in data.riders and r["기준특약ID"] != r["대상특약ID"]))]
    order = {t: i for i, t in enumerate(data.riders_of.get(vid, []))}
    pre: dict[tuple, list[dict]] = {}          # (대상, 묶음키) -> 선행가입 행
    duty: dict[tuple, list[str]] = {}          # (기준, 묶음키) -> 의무부가 대상
    for r in rules:
        key = None if _blank(r.get(GROUP_COLUMN)) else str(r[GROUP_COLUMN])
        if key and r["제약유형"] == "선행가입":
            pre.setdefault((r["대상특약ID"], key), []).append(r)
        elif key and r["제약유형"] == "의무부가":
            items = duty.setdefault((r["기준특약ID"], key), [])
            if r["대상특약ID"] not in items:
                items.append(r["대상특약ID"])
    sums = data.sum_groups(vid)
    need: dict[str, Need] = {tid: Need(amount, [], [])}
    fixed: dict[str, list[float]] = {}
    blocked: list[str] = []

    def put(x: str, amt: float | None, cause: str, text: str | None) -> bool:
        changed = False
        if x not in need:
            need[x] = Need(amt, [], [])
            changed = True
        elif amt is not None and (need[x].amount is None or amt > need[x].amount + EPS):
            need[x].amount = amt
            changed = True
        if x != tid and cause not in need[x].causes:
            need[x].causes.append(cause)
        if x != tid and text and text not in need[x].texts:
            need[x].texts.append(text)
        return changed

    def least(x: str, at_least: float | None = None) -> float | None:
        lo = rider_min(data, x)
        if at_least is not None:
            lo = at_least if lo is None else max(lo, at_least)
        return lo

    def first(xs: Iterable[str]) -> str:
        """묶음에서 넣을 특약: 특약 차례의 첫 특약(가입불가는 피하고, 모두 가입불가면 그 가운데 첫 특약)."""
        ranked = sorted(xs, key=lambda x: order.get(x, len(order)))
        return next((x for x in ranked if not data.not_offered(x)), ranked[0])

    def floor_of(r: dict) -> float | None:
        n, unit = r.get("제약수치"), r.get("제약단위")
        return float(n) if n is not None and unit == "만원" else None

    main = data.main_rider(vid)
    if main is not None and main != tid:
        put(main, least(main), CAUSE_MAIN, None)
    for _ in range(len(rules) + 3):
        changed = False
        for r in rules:
            base, target, kind, text = r["기준특약ID"], r["대상특약ID"], r["제약유형"], r.get("근거문구") or None
            n, unit = r.get("제약수치"), r.get("제약단위")
            key = None if _blank(r.get(GROUP_COLUMN)) else str(r[GROUP_COLUMN])
            if kind == "선행가입" and key and len(pre[(target, key)]) > 1:
                members = pre[(target, key)]
                if target not in need or r is not members[0]:
                    continue
                inside = [m for m in members if m["기준특약ID"] in need]
                if inside:              # 이미 넣은 기준 특약이 있으면 그 하한만 맞춘다
                    for m in inside:
                        if floor_of(m) is not None:
                            changed |= put(m["기준특약ID"], least(m["기준특약ID"], floor_of(m)), kind, m.get("근거문구") or None)
                    continue
                pick = first(m["기준특약ID"] for m in members)
                m = next(m for m in members if m["기준특약ID"] == pick)
                changed |= put(pick, least(pick, floor_of(m)), kind, m.get("근거문구") or None)
                need[pick].picked = True
            elif kind == "선행가입" and target in need:
                changed |= put(base, least(base, floor_of(r)), kind, text)
            elif kind == "최대연동" and target in need:
                if unit == "만원" and n is not None:
                    caps = fixed.setdefault(target, [])
                    if float(n) not in caps:
                        caps.append(float(n))
                    continue
                k = float(n) if n is not None else 1.0
                t_amount = need[target].amount
                req = None if t_amount is None or k <= 0 else t_amount / k
                req, _ = fit(req, rider_unit(data, base), rider_min(data, base))
                changed |= put(base, req, kind, text)
            elif kind == "의무부가" and key and len(duty[(base, key)]) > 1:
                members = duty[(base, key)]
                if base in need and not any(x in need for x in members):
                    pick = first(members)
                    changed |= put(pick, least(pick), kind, text)
                    need[pick].picked = True
            elif kind == "의무부가" and base in need:
                changed |= put(target, least(target), kind, text)
            elif kind == "배타선택" and base in need and target in need and base not in blocked:
                blocked.append(base)
        for g in sums.values():         # 합산연동: 묶음마다 한 번
            targets = [x for x in g["targets"] if x in need and x not in g["bases"]]
            if not targets or g["k"] <= 0 or any(need[x].amount is None for x in targets):
                continue
            want = sum(need[x].amount for x in targets) / g["k"]
            have = [b for b in g["bases"] if b in need]
            have_sum = sum(need[b].amount or 0 for b in have)
            if have_sum >= want - EPS:
                continue
            pick = min(have, key=lambda b: order.get(b, len(order))) if have else first(g["bases"])
            now = need[pick].amount if pick in need and need[pick].amount is not None else 0.0
            amt, _ = fit(now + want - have_sum, rider_unit(data, pick), rider_min(data, pick))
            text = next((r.get("근거문구") for r in g["rows"] if r.get("근거문구")), None)
            changed |= put(pick, amt, SUM_LINK, text)
            if not have:
                need[pick].picked = True
        if not changed:
            break
    return need, fixed, blocked


# ---------- 대표 급부 ----------
def amount_view(view: dict[str, Any]) -> bool:
    return not view.get("form") and bool(view.get("pay")) and bool(view.get("base"))


def pending_note(h: I.Holding, sid: str) -> str | None:
    """그 담보의 매핑 검수 대기 급부 수의 글("매핑 검수 대기 2건"). 없으면 None."""
    n = len(h.waiting.get(sid) or [])
    return f"{I.PENDING_MAPPING} {n}건" if n else None


def choose(data: Data, h: I.Holding, sid: str, scoped: bool = False) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    """계산에 쓸 급부: (급부 view, 계산하지 못한 사유, 알림). 가입금액 기준 보장금액 비교(amount_basis.py)도 이 규칙을 쓴다.
    매핑 검수 대기 급부가 있어도 확정된 급부가 있으면 그것으로 고르고 알림에 "매핑 검수 대기 N건"을 적는다(2026-12-02 실무자 답 반영).
    확정된 급부가 없으면 그 글이 계산하지 못한 사유다. 적재하지 않은 급부 때문에 대표 급부를 확정하지 못한 담보(insights.Holding.unfixed)는
    비교 결과도 검수 대기라 계산하지 않는다(사유 REASON_UNFIXED. 매핑 검수 대기 급부도 있으면 그 글은 알림에 적는다).
    scoped 는 대표 급부의 보장 범위 한정이 당사와 다른 비교 건의 타사 칸인지다. 참이면 계산할 수 있는 칸도 계산하지 않는다(사유 REASON_SCOPE. 다른
    사유로 계산하지 못하는 칸은 그 사유 그대로다).
    금액 비교를 하지 않는 담보(표준담보_정의.jsonl 의 금액비교 거짓, rep.no_amount_form)는 계산하지 않는다(사유 REASON_EXCLUDED).
    수술 담보의 종별 급부(rep.py): 최고 종 금액을 알 수 없는 칸은 계산하지 않고(사유 "최고 종 금액을 알 수 없음". 같은 칸의 정액 급부로
    대신하지 않는다), 대표가 종별 급부이면 알림에 "종별 차등(최고 종 기준)"을 적는다. 지급횟수제한에 최고 종 배율이 적힌 급부는
    기준지급금액에 그 배율을 곱한 view 를 돌려준다(2026-12-02 사전 확장 6차 검토 중간-2). 대표가 정액 행이면 같은 항목에 최고 종 금액을
    알 수 없는 종별 묶음이 있어도 그 정액으로 계산하고 알림에 NOTE_GRADE_MIXED 를 적는다(2026-12-14 보완 C1)."""
    view, reasons, notes = _choose(data, h, sid)
    if scoped and not reasons:
        wait = pending_note(h, sid)
        return None, [REASON_SCOPE], [wait] if wait else []
    return view, reasons, notes


def _choose(data: Data, h: I.Holding, sid: str) -> tuple[dict[str, Any] | None, list[str], list[str]]:
    wait = pending_note(h, sid)
    pend = [wait] if wait else []
    if wait and not h.confirmed.get(sid):
        return None, pend, []
    if h.unfixed.get(sid) and REP.no_amount_form(data.std.get(sid)) is None:
        return None, [REASON_UNFIXED], pend
    rep = h.rep(sid)
    if rep is None:
        mine = h.confirmed.get(sid, [])
        if mine and all(data.not_offered(v["tid"]) for v in mine):
            return None, [REASON_NOT_OFFERED], []
        return None, [REASON_NO_REP], []
    if data.not_offered(rep["tid"]):
        return None, [REASON_NOT_OFFERED], []
    if rep.get("amountExcluded"):
        return None, [REASON_EXCLUDED.format(form=rep["form"])], []
    core = h.core(sid)
    if core.get("grade") == REP.TOP_UNKNOWN:
        return None, [REASON_TOP_UNKNOWN], []
    if core.get("gradeMixed"):
        pend = pend + [NOTE_GRADE_MIXED]
    if amount_view(rep):
        if core.get("grade") == REP.GRADED:
            factor = float(core.get("factor") or 1.0)
            view = rep if factor == 1.0 else {**rep, "pay": float(rep["pay"]) * factor}
            return view, [], pend + [NOTE_GRADED]
        return rep, [], pend
    views = [v for v in h.confirmed.get(sid, []) if amount_view(v) and not data.not_offered(v["tid"])]
    if not views:
        form = rep.get("form")
        return None, [REASON_FORM.format(form=form) if form else REASON_NO_AMOUNT], []
    caps = [data.rider_cap(v["tid"], Cond()) for v in views]
    cands = [{"i": i, "role": v["role"], "val": scaled(v["pay"], v["base"], c.amount) if c.ok else None, "pay": v["pay"],
              "base": v["base"], "ratio": v["ratio"], "wait": v["wait"], "red": v["red"], "name": v["name"],
              "limit": v.get("limit"), "tid": v["tid"], "rider": data.riders[v["tid"]]["원시특약명"]}
             for i, (v, c) in enumerate(zip(views, caps))]
    i = pick_rep(cands, data.std.get(sid))
    return views[i if i is not None else 0], [], pend + ([NOTE_ALT_REP] if rep.get("form") else [])


# ---------- 계산 ----------
def compute(data: Data, h: I.Holding, sid: str, cond: Cond, scoped: bool = False) -> dict[str, Any]:
    """한 종형(h.vid), 한 표준담보의 같은 보장금액 기준 계산 결과(화면 자료의 한 칸). 열쇠는 proto_src/console4/API.md."""
    return compute_detail(data, h, sid, cond, scoped)[0]


def compute_detail(data: Data, h: I.Holding, sid: str, cond: Cond,
                   scoped: bool = False) -> tuple[dict[str, Any], dict[str, Any]]:
    """compute 의 결과와, 화면 자료에 담지 않는 계산 정보 {특약ID, 함께특약ID}(보험료 환산 premium.py 가 쓴다).
    함께특약ID 는 결과의 함께와 같은 차례의 특약ID 목록이다. 계산하지 못했으면 특약ID 가 None 이다."""
    std = data.std.get(sid) or {}
    target = std.get("비교기준단위만원")
    view, reasons, notes = choose(data, h, sid, scoped)
    notes = notes + SC.benefit_notes(data, h.vid, sid)       # 상품과 담보로 정한 알림(screen.BENEFIT_NOTES)
    if target is None and not reasons:
        reasons = [REASON_NO_UNIT_T]
    out: dict[str, Any] = {"계산": False, "사유": reasons, "급부명": None, "특약명": None, "비율": False,
                           "기준가입": None, "기준지급": None, "필요": None, "가입": None, "가입단위": None, "최저": None,
                           "올림": [], "지급액": None, "배수": None, "한도": None, "종합": None, "함께": [], "따라옴": [],
                           "알림": notes}
    detail: dict[str, Any] = {"특약ID": None, "함께특약ID": []}
    if reasons:
        return out, detail
    T = float(target)
    tid = view["tid"]
    vid = data.riders[tid]["종형ID"]
    unit, lo = rider_unit(data, tid), rider_min(data, tid)
    need = T * float(view["base"]) / float(view["pay"])
    amount, ups = fit(need, unit, lo)
    reqs, fixed, blocked = requirements(data, vid, tid, amount)
    final = reqs[tid].amount
    if final is not None and final > amount + EPS:
        notes.append(NOTE_RAISED)
    amount = final
    pay = scaled(view["pay"], view["base"], amount)
    lim = limit_check(data, tid, amount, cond, fixed.get(tid, ()))
    if blocked:
        lim = {**lim, "판정": LIMIT_EXCLUSIVE}
    together = []
    detail = {"특약ID": tid, "함께특약ID": [x for x in reqs if x != tid]}
    for x, n in reqs.items():
        if x == tid:
            continue
        r = data.riders[x]
        together.append({"특약명": r["원시특약명"], "주계약": r["담보구분"] == MAIN_KIND, "가입": num(n.amount),
                         "까닭": list(n.causes), "근거": list(n.texts),
                         "한도": limit_check(data, x, n.amount, cond, fixed.get(x, ()))})
    if unit is None:
        notes.append(NOTE_NO_UNIT)
    if lo is None:
        notes.append(NOTE_NO_MIN)
    if lim["판정"] == LIMIT_NO_DATA or any(t["한도"]["판정"] == LIMIT_NO_DATA for t in together):
        notes.append(NOTE_NO_LIMIT)
    if data.age_limit(tid, cond).no_data:
        notes.append(NOTE_NO_AGE)
    if view["id"] in data.pending_benefit:
        notes.append(NOTE_EXTRACT)
    if lim["검수대기"] or any(t["한도"]["검수대기"] for t in together):
        notes.append(NOTE_LIMIT_PENDING)
    if any(t.kind == I.STEP for t in I.pay_tags(view.get("limit"))):
        notes.append(NOTE_STEP)
    if any(n.picked for x, n in reqs.items() if x != tid):
        notes.append(NOTE_GROUP)
    follow = []
    for bid in data.benefits_of.get(tid, []):
        if bid == view["id"]:
            continue
        v = data.benefit_view(bid)
        s = v["std"]
        # [급부명(원문), 확정 표준담보ID 또는 null, 지급액 또는 null, 금액 없는 급부의 유형 또는 null]. 담보 이름은 S.표준담보
        follow.append([v["name"], s, None if v.get("form") else num(scaled(v["pay"], v["base"], amount)), v.get("form")])
    out.update({
        "계산": True, "급부명": view["name"], "특약명": data.riders[tid]["원시특약명"], "비율": bool(view["ratio"]),
        "기준가입": num(view["base"]), "기준지급": num(view["pay"]), "필요": num(need), "가입": num(amount),
        "가입단위": num(unit), "최저": num(lo), "올림": ups, "지급액": num(pay),
        "배수": None if pay is None else round(pay / T, 4), "한도": lim,
        "종합": overall([lim["판정"]] + [t["한도"]["판정"] for t in together]),
        "함께": together, "따라옴": follow, "알림": list(dict.fromkeys(notes)),
    })
    return out, detail


# ---------- 글 ----------
def phrase(org: str, res: dict[str, Any], std_name: str, T: float) -> str:
    """한 회사의 글. 계산했으면 "{회사}은 {특약} {금액}", 아니면 "{회사}는 {사유}라 계산하지 않았습니다"."""
    if not res["계산"]:
        why = ", ".join(res["사유"])
        return f"{josa(org, '은')} {why}{'이라' if has_final(why) else '라'} 계산하지 않았습니다"
    text = f"{josa(org, '은')} {res['특약명']} {money(res['가입'])}"
    if res["지급액"] is not None and abs(res["지급액"] - T) > 1e-6:
        text += f"({std_name} {money(res['지급액'])} 보장)"
    # 결합 제약으로 함께 가입하는 특약(최저 가입금액으로만 넣은 주계약은 적지 않는다)
    extra = [f"{x['특약명']} {money(x['가입'])}" for x in res["함께"] if x["가입"] is not None and x["까닭"] != [CAUSE_MAIN]]
    if extra:
        text = josa(text, "과") + " " + ", ".join(extra)
    return text


def cond_text(cond: Cond) -> str:
    """기본 조건의 글: "50세 남성". 나이가 없으면 빈 글."""
    if cond.age is None:
        return ""
    return f"{cond.age}세" + {"M": " 남성", "F": " 여성"}.get(cond.sex or "", "")


def over_text(res: dict[str, Any]) -> str:
    """한도 초과의 글: 어느 특약이 얼마 한도에 걸리는지."""
    if res["한도"]["판정"] == LIMIT_OVER:
        x = {"특약명": res["특약명"], "가입": res["가입"], "한도": res["한도"]}
    else:
        x = next(t for t in res["함께"] if t["한도"]["판정"] == LIMIT_OVER)
    return f"{x['특약명']} {josa(money(x['가입']), '이')} 가입 한도 {josa(money(x['한도']['상한']), '을')} 초과합니다"


def skip_lines(skipped: list[tuple[str, dict[str, Any]]], line: Callable[[str, dict[str, Any]], str]) -> list[str]:
    """계산하지 못한 회사의 문장들. 회사마다 한 문장(line)이고, 보장 범위 한정이 달라 비교하지 않는 회사와 대표 급부를 확정하지 못한
    회사(GROUPED_REASONS)는 여럿일 수 있어 사유마다 한 문장으로 모아 맨 뒤에 적는다."""
    out = [line(o, r) for o, r in skipped if r["사유"] not in [[why] for why in GROUPED_REASONS]]
    for why in GROUPED_REASONS:
        orgs = [o for o, r in skipped if r["사유"] == [why]]
        if orgs:
            out.append(f"{josa(', '.join(orgs), '은')} {why}{'이라' if has_final(why) else '라'} 계산하지 않았습니다.")
    return out


def sentence(std_name: str, T: float, parts: list[tuple[str, dict[str, Any]]], cond: Cond = Cond()) -> str:
    """담보 하나의 문장. parts 는 [(회사 이름, 칸 결과)]."""
    who = cond_text(cond)
    at = f"기본 조건({who})" if who else "기본 조건"
    done = [(o, r) for o, r in parts if r["계산"]]
    skipped = [(o, r) for o, r in parts if not r["계산"]]
    out = []
    if done:
        out.append(f"{std_name} {josa(money(T), '을')} 받으려면 "
                   + ", ".join(phrase(o, r, std_name, T) for o, r in done) + "에 가입해야 합니다.")
    for o, r in done:
        if r["종합"] == LIMIT_NOT_OFFERED:
            out.append(f"{josa(o, '은')} 함께 가입해야 하는 특약 가운데 이 종형에서 가입할 수 없는 특약이 있습니다.")
        elif r["종합"] == LIMIT_OVER:
            out.append(f"{josa(o, '은')} {at}에서 {over_text(r)}.")
        elif r["종합"] == LIMIT_AGE:
            out.append(f"{josa(o, '은')} {at}의 나이에 가입할 수 없습니다.")
        elif r["종합"] == LIMIT_EXCLUSIVE:
            out.append(f"{josa(o, '은')} 결합 제약(배타선택) 때문에 함께 가입할 수 없는 특약이 있습니다.")
        elif r["종합"] == LIMIT_UNKNOWN_AMOUNT:
            out.append(f"{josa(o, '은')} 최저 가입금액 자료가 없어 함께 가입하는 특약의 가입금액을 정하지 못했습니다.")
    nodata = [o for o, r in done if r["종합"] == LIMIT_NO_DATA]
    if nodata:
        out.append(f"{josa(', '.join(nodata), '은')} 가입 한도 자료가 없어 한도 이내인지 확인하지 못했습니다.")
    out += skip_lines(skipped, lambda o, r: phrase(o, r, std_name, T) + ".")
    return " ".join(out)


# ---------- 담보 비교 자료(cover.json)에 싣기 ----------
def default_cond(data: Data) -> Cond:
    """기본 조건: 영업 인사이트의 대표 조건(sales.representative_profile)과 같은 나이와 성별."""
    p = representative_profile(data)
    return Cond(age=p.age, sex=p.sex, lo=p.age, hi=p.age) if p.age is not None else Cond()


class Pool:
    """칸 결과를 (종형ID, 표준담보ID)로 한 번만 계산하고 번호로 가리킨다(기준 종형이 달라도 같은 종형의 결과는 같다). 보장 범위 한정이 달라
    계산하지 않는 칸(scoped)은 기준 종형에 따라 정해지므로 번호를 따로 둔다. 다른 사유로 계산하지 못하는 칸은 같은 번호다."""

    def __init__(self, data: Data, cond: Cond):
        self.data, self.cond = data, cond
        self.items: list[dict[str, Any]] = []
        self.index: dict[tuple[str, str, bool], int] = {}
        self.results: dict[int, dict[str, Any]] = {}
        self.details: list[dict[str, Any]] = []      # items 와 같은 차례. 화면 자료에 담지 않는 계산 정보(compute_detail)

    def get(self, h: I.Holding, sid: str, scoped: bool = False) -> int:
        key = (h.vid, sid, scoped and not choose(self.data, h, sid)[1])
        if key not in self.index:
            res, detail = compute_detail(self.data, h, sid, self.cond, key[2])
            self.index[key] = len(self.items)
            self.items.append(res)
            self.details.append({"종형ID": h.vid, "표준담보ID": sid, **detail})
        return self.index[key]


def for_base(data: Data, vids: list[str], sids: Iterable[str], pairs: Iterable[tuple[str, str]],
             hold: dict[str, I.Holding], pool: Pool, scoped: Iterable[tuple[str, str]] = ()) -> dict[str, dict[str, Any]]:
    """기준 종형(vids[0])의 공통 담보 비교 건마다의 결과. {표준담보ID: {기준지급액, 칸, 문장}}. scoped 는 대표 급부의 보장 범위 한정이
    서로 다른 비교 건((표준담보ID, 타사 종형ID))이고, 그 타사 칸은 계산하지 않는다.
    칸은 vids 차례로 Pool 번호이고, 그 담보에 비교 건이 없는 타사 칸은 null 이다. 비교 건이 하나도 없는 담보는 싣지 않는다."""
    paired, limited = set(pairs), set(scoped)
    out: dict[str, dict[str, Any]] = {}
    for sid in sids:
        peers = [p for p in vids[1:] if (sid, p) in paired]
        if not peers:
            continue
        std = data.std[sid]
        T = std.get("비교기준단위만원")
        cells = []
        parts = []
        for v in vids:
            if v != vids[0] and v not in peers:
                cells.append(None)
                continue
            k = pool.get(hold[v], sid, (sid, v) in limited)
            cells.append(k)
            code = data.variants[v].get("기관코드")
            parts.append((SHORT.get(code) or data.org_name(code), pool.items[k]))
        text = sentence(std["표준담보명"], float(T), parts, pool.cond) if T is not None else \
            " ".join(phrase(o, r, std["표준담보명"], 0.0) + "." for o, r in parts)
        out[sid] = {"기준지급액": num(T), "칸": cells, "문장": text}
    return out


def guide(cond: Cond) -> dict[str, Any]:
    """CV.같은보장금액글: 화면이 설명에 그대로 쓰는 글."""
    return {"설명": EXPLAIN, "식": FORMULA, "기준조건": {"나이": cond.age, "성별": cond.sex},
            "한도판정": {k: LIMIT_TEXT[k] for k in LIMIT_ORDER}, "한도차례": list(LIMIT_ORDER)}
