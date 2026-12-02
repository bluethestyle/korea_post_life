"""같은 보장금액 기준 월 보험료: 같은 보장금액 기준 비교(same_benefit.py)가 낸 필요 가입금액으로 가입할 때의 월 보험료.

기획(docs/planning.md 3.3)은 총액이 아니라 비교 단위(진단 1,000만 원, 수술 100만 원, 입원일당 1만 원)당 보험료로 비교한다.
같은 보장금액 기준 비교가 표준담보마다 그 단위의 지급액을 받는 데 필요한 가입금액(가입단위 올림과 최저 가입금액을 적용한 실제
가입금액)을 이미 내므로, 그 가입금액의 보험료를 sys_보험료예시의 행으로 환산한다.

한 칸(종형 하나, 표준담보 하나)의 계산(cell)
1. 같은 보장금액 계산을 하지 못한 칸, 그 종형에 보험료 행이 하나도 없는 칸, 계산에 쓴 특약에 보험료 행이 없는 칸은 계산하지 않고
   사유를 적는다. 종형에 보험료 행이 없으면 "보험료 자료 없음"을 먼저 적는다.
2. 조건(나이 40, 50, 60세와 성별)마다, 보험료 행의 가입나이와 성별이 그 조건과 같은 행만 쓴다(보간하지 않는다). 기본 조건(영업
   인사이트의 대표 조건, same_benefit.default_cond)을 맨 앞에 둔다.
3. 월 보험료 = 가입금액 x 월납보험료원 ÷ 기준가입금액만원(원 단위 반올림). 보험료가 가입금액에 정비례한다고 가정한 환산이다.
   그 조건의 보험료 행이 여럿(보험기간이나 납입기간이 다름)이면 모두 담는다. 보험기간, 납입기간, 갱신 여부를 값마다 함께 담고, 조건이
   다른 값을 맞추지 않는다.
4. 보험료는 특약 전체의 것이다. 같은 특약의 다른 급부(같은 보장금액 계산의 따라옴)가 있으면 그 수를 담는다.
5. 함께 가입해야 하는 특약(같은 보장금액 계산의 함께: 주계약과 결합 제약)마다 그 가입금액의 월 보험료를 같은 규칙으로 환산하고
   (값이 여럿이면 첫 값), 모두 있으면 합계(계산에 쓴 특약의 첫 값 + 함께 가입하는 특약)를 낸다. 하나라도 없으면 합계를 내지 않고
   "함께 가입해야 하는 특약의 보험료 자료 없음"을 적는다(보험료 행은 있으나 최저 가입금액 자료가 없어 함께 가입하는 특약의 가입금액을
   정하지 못했으면 "함께 가입해야 하는 특약의 가입금액 미정").
우위, 열위 같은 비교 결과는 만들지 않는다. 보험기간과 납입기간이 회사마다 달라(우체국 20년만기 전기납 갱신형, 교보생명 100세만기
20년납 따위) 금액의 많고 적음이 곧 가격 차이가 아니기 때문이다.
"""
from __future__ import annotations

import collections
import math
from typing import Any, Iterable, Mapping, Sequence

from .lineup import SHORT
from .model import Cond, Data
from .sales import josa
from .same_benefit import Pool, cond_text, money

TAB = "sys_보험료예시"
AGES = (40, 50, 60)
SEXES = ("M", "F")

REASON_NO_DATA = "보험료 자료 없음"
REASON_NOT_COMPUTED = "같은 보장금액 기준 가입금액 없음"
REASON_NO_COND = "이 나이와 성별의 보험료 자료 없음"
REASON_NO_AMOUNT = "가입금액 미정"
TOTAL_NO_DATA = "함께 가입해야 하는 특약의 보험료 자료 없음"
TOTAL_NO_AMOUNT = "함께 가입해야 하는 특약의 가입금액 미정"

NOTE_PROPORTIONAL = "보험료가 가입금액에 정비례한다고 가정한 환산"
NOTE_WHOLE = "특약 전체의 보험료(같은 특약의 다른 급부 {n}개가 함께 따라옴)"
NOTE_RENEWAL = "갱신형 특약은 처음 보험기간의 보험료"
NOTE_MANY = "보험기간이나 납입기간이 다른 보험료 자료가 여럿"

EXPLAIN = ("같은 보장금액 기준 비교의 필요 가입금액(가입단위 올림과 최저 가입금액 적용)으로 가입할 때의 월 보험료입니다. "
           "보험료 예시 자료(우체국 상품 안내장, 각 사 가격공시 화면)의 월납보험료를 가입금액 비율로 환산했고, 보험료가 가입금액에 "
           "정비례한다고 가정했습니다. 나이와 성별은 자료와 같을 때만 쓰고 보간하지 않습니다. 보험기간, 납입기간, 갱신 여부가 회사마다 "
           "달라 금액을 그대로 비교하지 않으며, 비교 결과(우위, 열위)는 산출하지 않습니다. 보험료는 특약 전체의 것입니다.")
FORMULA = "월 보험료 = 가입금액 x 월납보험료 ÷ 기준 가입금액"


def won(x: int) -> str:
    return f"{x:,}원"


def half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def conditions(default: Cond) -> list[tuple[int, str]]:
    """조건 차례: 기본 조건을 맨 앞에, 나머지는 나이, 성별(남, 여) 차례."""
    out = [(a, s) for a in AGES for s in SEXES]
    if default.age is not None and default.sex in SEXES:
        first = (int(default.age), default.sex)
        out = [first] + [c for c in out if c != first]
    return out


class Premiums:
    """sys_보험료예시 행을 특약별로 찾는다."""

    def __init__(self, data: Data):
        self.data = data
        self.of: dict[str, list[dict]] = collections.defaultdict(list)
        for r in data.tables.get(TAB, []):
            base = r.get("기준가입금액만원")
            if r.get("특약ID") in data.riders and base not in (None, "") and float(base) > 0 \
                    and r.get("월납보험료원") not in (None, ""):
                self.of[r["특약ID"]].append(r)
        self.variants = {data.riders[t]["종형ID"] for t in self.of}

    def rows(self, tid: str, age: int, sex: str) -> list[dict]:
        hit = [r for r in self.of.get(tid, []) if int(r["가입나이"]) == age and r["성별"] == sex]
        return sorted(hit, key=lambda r: (str(r["보험기간구분"]), str(r["납입기간구분"]), float(r["기준가입금액만원"]),
                                          str(r.get("출처구분")), str(r["보험료행ID"])))


def value_view(data: Data, tid: str, row: Mapping[str, Any], amount: float) -> dict[str, Any]:
    rider = data.riders[tid]
    base, premium = float(row["기준가입금액만원"]), int(row["월납보험료원"])
    cycle = rider.get("갱신주기년")
    return {"보험기간": row["보험기간구분"], "납입기간": row["납입기간구분"], "갱신": bool(rider.get("갱신여부")),
            "갱신주기": None if cycle in (None, "") else int(cycle), "기준가입": _num(base), "기준보험료": premium,
            "월보험료": half_up(amount * premium / base), "출처구분": row.get("출처구분")}


def _num(x: float) -> int | float:
    return int(x) if float(x).is_integer() else round(float(x), 2)


def _empty(reasons: list[str]) -> dict[str, Any]:
    return {"계산": False, "사유": reasons, "특약명": None, "가입": None, "따라옴": 0, "조건": [], "알림": []}


def cell(data: Data, prem: Premiums, item: Mapping[str, Any], detail: Mapping[str, Any],
         conds: Sequence[tuple[int, str]]) -> dict[str, Any]:
    """한 칸의 보험료 환산. item 은 같은 보장금액 칸 결과, detail 은 Pool.details 의 같은 번호."""
    if detail.get("종형ID") not in prem.variants:
        return _empty([REASON_NO_DATA])
    if not item.get("계산") or not detail.get("특약ID") or item.get("가입") is None:
        return _empty([REASON_NOT_COMPUTED])
    tid = detail["특약ID"]
    if not prem.of.get(tid):
        return _empty([REASON_NO_DATA])
    amount = float(item["가입"])
    together = list(zip(detail.get("함께특약ID") or [], item.get("함께") or []))
    out_conds = []
    many = renew = False
    for age, sex in conds:
        rows = prem.rows(tid, age, sex)
        entry: dict[str, Any] = {"나이": age, "성별": sex, "계산": bool(rows), "사유": [] if rows else [REASON_NO_COND],
                                 "값": [], "함께": [], "합계": None, "합계사유": None}
        if rows:
            values = [value_view(data, tid, r, amount) for r in rows]
            many |= len(values) > 1
            renew |= any(v["갱신"] for v in values)
            entry["값"] = values
            total, missing = values[0]["월보험료"], []
            for x, t in together:
                got = prem.rows(x, age, sex) if t.get("가입") is not None else []
                v = value_view(data, x, got[0], float(t["가입"])) if got else None
                why = None if v else (REASON_NO_AMOUNT if t.get("가입") is None else REASON_NO_DATA)
                entry["함께"].append({"특약명": t["특약명"], "가입": t.get("가입"), "월보험료": v and v["월보험료"],
                                     "보험기간": v and v["보험기간"], "납입기간": v and v["납입기간"],
                                     "갱신": v and v["갱신"], "사유": why})
                if v is None:
                    missing.append(why)
                else:
                    total += v["월보험료"]
            if missing:
                entry["합계사유"] = TOTAL_NO_DATA if REASON_NO_DATA in missing else TOTAL_NO_AMOUNT
            else:
                entry["합계"] = total
        out_conds.append(entry)
    follow = len(item.get("따라옴") or [])
    notes = [NOTE_PROPORTIONAL]
    if follow:
        notes.append(NOTE_WHOLE.format(n=follow))
    if renew:
        notes.append(NOTE_RENEWAL)
    if many:
        notes.append(NOTE_MANY)
    done = any(c["계산"] for c in out_conds)
    return {"계산": done, "사유": [] if done else [REASON_NO_COND], "특약명": item.get("특약명"), "가입": item.get("가입"),
            "따라옴": follow, "조건": out_conds if done else [], "알림": notes if done else []}


# ---------- 글 ----------
def term_text(v: Mapping[str, Any]) -> str:
    return f"{v['보험기간']} {v['납입기간']}" + (", 갱신형" if v.get("갱신") else "")


def sentence(std_name: str, T: float | None, parts: Sequence[tuple[str, Mapping[str, Any]]], cond: Cond) -> str:
    """담보 하나의 문장(기본 조건, 각 칸 결과의 조건 첫 항목). parts 는 [(회사 이름, 보험료 칸)]."""
    who = cond_text(cond)
    at = f"기본 조건({who})" if who else "기본 조건"
    done, skipped = [], collections.OrderedDict()
    for org, c in parts:
        first = c["조건"][0] if c["계산"] and c["조건"] else None
        if first and first["계산"]:
            done.append((org, c, first))
        else:
            why = c["사유"][0] if c["사유"] else (first["사유"][0] if first and first["사유"] else REASON_NO_COND)
            skipped.setdefault(why, []).append(org)
    out = []
    if done:
        items = [f"{org} {c['특약명']} {money(c['가입'])} 월 {won(f['값'][0]['월보험료'])}({term_text(f['값'][0])})"
                 for org, c, f in done]
        what = f"{std_name} {money(T)}에 해당하는 가입금액" if T else f"{std_name}의 가입금액"
        out.append(f"{at}에서 {what}의 월 보험료는 " + ", ".join(items) + "입니다.")
        if len({term_text(f["값"][0]) for _, _, f in done}) > 1:
            out.append("보험기간과 납입기간이 달라 금액을 그대로 비교하지 않습니다.")
        totals = [f"{org} 월 {won(f['합계'])}" for org, _, f in done if f["함께"] and f["합계"] is not None]
        if totals:
            out.append("함께 가입해야 하는 특약까지 더하면 " + ", ".join(totals) + "입니다.")
        lack: dict[str, list[str]] = collections.OrderedDict()
        for org, _, f in done:
            if f["함께"] and f["합계"] is None:
                lack.setdefault(f["합계사유"], []).append(org)
        for why, orgs in lack.items():
            out.append(f"{josa(', '.join(orgs), '은')} {TOTAL_TEXT.get(why, why)} 합계를 내지 않았습니다.")
    for why, orgs in skipped.items():
        out.append(f"{josa(', '.join(orgs), '은')} {WHY_TEXT.get(why, why + '(이)라')} 월 보험료를 계산하지 않았습니다.")
    return " ".join(out)


TOTAL_TEXT = {TOTAL_NO_DATA: "함께 가입해야 하는 특약의 보험료 자료가 없어",
              TOTAL_NO_AMOUNT: "함께 가입해야 하는 특약의 가입금액(최저 가입금액 자료)이 없어"}
# 계산하지 않은 사유를 문장에 넣을 때의 글
WHY_TEXT = {REASON_NO_DATA: "보험료 자료가 없어", REASON_NOT_COMPUTED: "같은 보장금액 기준 가입금액을 계산하지 못해",
            REASON_NO_COND: "기본 조건의 나이와 성별에 맞는 보험료 자료가 없어"}


def guide(cond: Cond, conds: Iterable[tuple[int, str]]) -> dict[str, Any]:
    return {"설명": EXPLAIN, "식": FORMULA, "기준조건": {"나이": cond.age, "성별": cond.sex},
            "조건": [{"나이": a, "성별": s} for a, s in conds]}


def export(data: Data, pool: Pool, bases: Mapping[str, Mapping[str, Any]]) -> dict[str, Any]:
    """CV.같은보장금액보험료: {칸, 문장, 글}. 칸은 CV.같은보장금액칸과 같은 차례와 길이이고, 문장은 {기준종형ID: {표준담보ID: 글}}
    (기준 종형의 같은보장금액에 든 담보마다). bases 는 {기준종형ID: {"cols": [...], "같은보장금액": {...}}}."""
    prem = Premiums(data)
    conds = conditions(pool.cond)
    cells = [cell(data, prem, item, det, conds) for item, det in zip(pool.items, pool.details)]
    texts: dict[str, dict[str, str]] = {}
    for vid, b in bases.items():
        per = {}
        for sid, x in b["같은보장금액"].items():
            std = data.std[sid]
            T = std.get("비교기준단위만원")
            parts = []
            for col, k in zip(b["cols"], x["칸"]):
                if k is None:
                    continue
                code = data.variants[col].get("기관코드")
                parts.append((SHORT.get(code) or data.org_name(code), cells[k]))
            per[sid] = sentence(std["표준담보명"], None if T is None else float(T), parts, pool.cond)
        texts[vid] = per
    return {"칸": cells, "문장": texts, "글": guide(pool.cond, conds)}
