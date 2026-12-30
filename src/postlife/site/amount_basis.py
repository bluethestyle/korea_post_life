"""가입금액 1,000만 원 기준 보장금액 비교: 표준담보마다 회사별 대표 급부를 같은 가입금액(1,000만 원)으로 놓았을 때의 지급액.

2026-12-02 실무자 답: "보통 진단비나 수술비는 보험가입금액 1,000만원 기준으로 비교 필요, 입원 일당은 1일당 금액 비교 필요."
가격 비교의 주된 방식이다. 같은 보장금액을 받는 데 필요한 가입금액(same_benefit.py)은 보조 정보로 남는다. 보험료 비교는 화면에
넣지 않는다(premium.py, console4.SHOW_PREMIUM).

한 종형, 한 표준담보의 계산(compute)
1. 대표 급부: same_benefit.choose 를 그대로 쓴다(담보 비교표의 대표 급부. 금액 하나로 적을 수 없는 급부면 같은 담보의 확정 금액 급부로
   다시 고른다). 매핑 검수 대기 급부가 있어도 확정된 급부가 있으면 그것으로 계산하고 알림에 "매핑 검수 대기 N건"을 적는다.
   적재하지 않은 급부가 있어 대표 급부를 확정하지 못한 담보는 계산하지 않는다(사유 same_benefit.REASON_UNFIXED). 보장 범위 한정이 당사와 달라
   조건을 비교하지 않는 타사 칸도 비교 결과가 판정 보류이든 검수 대기이든 계산하지 않는다(사유 same_benefit.REASON_SCOPE. 2026-12-29 권고로
   정함, 실무자 미확인).
2. 형식(KIND_*). 표준담보 이름이 "일당"으로 끝나면(입원일당, 통원일당) 지급 단위가 1일당인 급부다(is_daily).
   - 금액(KIND_AMOUNT): 일당이 아닌 급부(진단비, 수술비, 치료비 따위). 가입금액 1,000만 원일 때의 지급액 = 기준지급금액 x 1,000 ÷
     기준가입금액. 가입금액 대비 비율로 적힌 급부(가입금액의 N%)는 기준가입금액 100, 기준지급금액 N 이라 같은 식이다.
   - 일당 가입금액 비례(KIND_DAILY_SCALED): 일당 급부 가운데 비율 급부가 아니고, 기준가입금액이 DAILY_SCALE_MIN(100만 원) 이상이며,
     기준지급금액이 기준가입금액보다 작은 것. 특약 가입금액에 일당이 비례하는 구조다(우체국, 교보생명: 가입금액 1,000만 원에 1일당
     2만 원). 급부표의 기준 가입금액과 그때의 1일당 금액을 싣고, 가입금액 1,000만 원 기준 1일당 금액도 같은 식으로 싣는다.
   - 일당 금액으로 가입(KIND_DAILY_UNIT): 그 밖의 일당 급부. 일당 금액 자체로 가입하는 특약이다(한화생명: 가입금액 1만 원에 1일당
     1만 원, 손해보험: 가입금액의 100%를 1일당 지급). 1,000만 원으로 환산하지 않는다. 비율 급부가 아니면 급부표의 기준 가입금액과
     그때의 1일당 금액을 싣고, 비율 급부면 지급률만 싣는다.
3. 가입금액 범위: 최저는 특약의 최소가입금액만원(same_benefit.rider_min), 최고는 기본 조건(영업 인사이트의 대표 나이와 성별)의 가입 한도
   (model.age_limit: 가입조건 구간 최대, 없으면 특약 최대가입금액만원). 1,000만 원이 범위 밖이면 "1,000만 원으로 가입할 수 없음(최고
   500만 원)" 알림과 가입할 수 있는 금액(최고나 최저)에서의 지급액을 싣는다. 일당 금액으로 가입하는 특약은 범위를 보지 않는다.
4. 알림: 매핑 검수 대기, 대표를 다시 고름, 체증형(첫 지급액으로 계산), 감액 기간, 추출 검수 대기(same_benefit 의 글을 그대로 쓴다).

비교(pair): 당사(기준 종형)와 타사의 값을 나란히 두고, 둘 다 가입금액 1,000만 원 기준 값이 있으면(금액끼리, 일당 가입금액 비례끼리)
당사 대비 배수(타사 ÷ 당사)와 방향(당사가 많음, 타사가 많음, 같음)을 싣는다. 한쪽이 일당 금액으로 가입하는 특약이거나 계산하지 못했으면
방향을 내지 않고 사유를 적는다. 한쪽은 가입금액의 일부를 지급하고 다른 쪽은 가입금액이 곧 지급액(지급률 100%)이면 구조가 다르다는
알림을 함께 싣는다. 이 값은 "보장금액 비교" 항목으로 따로 두고, 면책기간, 감액, 지급 형태로 낸 비교 결과(우위, 열위)의 산출에는 넣지 않는다.
"""
from __future__ import annotations

from typing import Any, Iterable

from . import insights as I
from . import same_benefit as SB
from . import screen as SC
from .lineup import SHORT
from .model import Cond, Data
from .sales import has_final, josa, reduction_phrase

BASE_AMOUNT = 1000                 # 만 원. 가입금액 기준
DAILY_SCALE_MIN = 100              # 만 원. 일당 급부의 기준가입금액이 이 값 이상이고 1일당 금액이 그보다 작으면 가입금액 비례 구조
DAILY_SUFFIX = "일당"

KIND_AMOUNT, KIND_DAILY_SCALED, KIND_DAILY_UNIT = "금액", "일당비례", "일당가입"
KIND_TEXT = {
    KIND_AMOUNT: "가입금액에 따라 지급액이 정해지는 급부(가입금액 1,000만 원 기준 지급액)",
    KIND_DAILY_SCALED: "1일당 지급하고 1일당 금액이 특약 가입금액에 비례하는 급부(가입금액 1,000만 원 기준 1일당 금액)",
    KIND_DAILY_UNIT: "1일당 지급하고 일당 금액 자체로 가입하는 급부(1,000만 원으로 환산하지 않음)",
}

RANGE_IN, RANGE_OVER, RANGE_UNDER, RANGE_PARTIAL, RANGE_NO_DATA = (
    "범위 안", "최고 가입금액 초과", "최저 가입금액 미만", "범위 일부 자료 없음", "범위 자료 없음")
RANGE_TEXT = {
    RANGE_IN: "1,000만 원이 그 특약의 최저와 최고 가입금액 사이입니다",
    RANGE_OVER: "1,000만 원이 그 특약의 최고 가입금액(기본 조건의 나이)보다 많아 그 금액으로 가입할 수 없습니다",
    RANGE_UNDER: "1,000만 원이 그 특약의 최저 가입금액보다 적어 그 금액으로 가입할 수 없습니다",
    RANGE_PARTIAL: "최저와 최고 가입금액 가운데 하나만 자료가 있고, 있는 쪽으로는 1,000만 원으로 가입할 수 있습니다",
    RANGE_NO_DATA: "최저와 최고 가입금액 자료가 없어 1,000만 원으로 가입할 수 있는지 확인하지 못했습니다",
}

DIR_HOME, DIR_PEER, DIR_SAME = "당사가 많음", "타사가 많음", "같음"
DIR_ORDER = (DIR_HOME, DIR_SAME, DIR_PEER)
NO_DIR_SKIPPED = "계산하지 못한 쪽이 있음"
NO_DIR_UNIT = "일당 금액으로 가입하는 특약이 있어 가입금액 1,000만 원 기준으로 비교하지 않음"
NO_DIR_KIND = "형식이 달라 비교하지 않음"

NOTE_UNIT = "일당 금액으로 가입하는 특약이라 1,000만 원으로 환산하지 않음"
NOTE_OVER = "1,000만 원으로 가입할 수 없음(최고 {limit})"
NOTE_UNDER = "1,000만 원으로 가입할 수 없음(최저 {limit})"
NOTE_RED = "감액기간 있음({text})"
NOTE_STRUCT = "구조 상이: {full} 가입금액이 곧 지급액인 특약, {part} 가입금액의 일부를 지급하는 특약"

EXPLAIN = ("표준담보마다 회사별 대표 급부를 같은 가입금액으로 놓았을 때 얼마를 지급하는지 비교했습니다. 진단비, 수술비처럼 가입금액에 "
           "따라 지급액이 정해지는 급부는 가입금액 1,000만 원 기준 지급액이고, 입원일당처럼 1일당 지급하는 급부는 1일당 금액입니다. "
           "1일당 금액이 특약 가입금액에 비례하는 구조(가입금액 1,000만 원에 1일당 2만 원)는 가입금액 1,000만 원 기준 1일당 금액을 함께 "
           "적고, 일당 금액 자체로 가입하는 특약은 1,000만 원으로 환산하지 않습니다. 가입금액의 뜻이 회사마다 달라(가입금액의 일부를 "
           "지급하는 특약과 가입금액이 곧 지급액인 특약) 금액의 차이에는 상품 구조 차이가 함께 들어 있습니다. 이 비교는 면책기간, 감액, "
           "지급 형태로 낸 비교 결과에 넣지 않습니다.")
FORMULA = "가입금액 1,000만 원 기준 지급액 = 기준 지급금액 x 1,000만 원 ÷ 기준 가입금액"


def is_daily(data: Data, sid: str) -> bool:
    """지급 단위가 1일당인 표준담보: 표준담보 이름이 "일당"으로 끝난다(입원일당, 통원일당)."""
    return str((data.std.get(sid) or {}).get("표준담보명") or "").strip().endswith(DAILY_SUFFIX)


def kind_of(daily: bool, view: dict[str, Any]) -> str:
    """대표 급부의 형식(모듈 설명 2)."""
    if not daily:
        return KIND_AMOUNT
    base, pay = float(view["base"]), float(view["pay"])
    if not view.get("ratio") and base >= DAILY_SCALE_MIN and pay < base:
        return KIND_DAILY_SCALED
    return KIND_DAILY_UNIT


def at(view: dict[str, Any], amount: float | None) -> float | None:
    """가입금액이 amount 일 때의 지급액(만 원). 기준지급금액 ÷ 기준가입금액 x 가입금액."""
    if amount is None:
        return None
    return float(view["pay"]) / float(view["base"]) * float(amount)


def span(data: Data, tid: str, cond: Cond) -> tuple[float | None, float | None]:
    """(최저, 최고) 가입금액(만 원). 최고는 기본 조건의 가입 한도이고, 그 나이에 가입할 수 없으면 특약의 최대가입금액만원이다."""
    lo = SB.rider_min(data, tid)
    lim = data.age_limit(tid, cond)
    hi = lim.amount if lim.ok else data.riders[tid].get("최대가입금액만원")
    return lo, None if hi is None else float(hi)


def range_of(lo: float | None, hi: float | None, amount: float = BASE_AMOUNT) -> str:
    if hi is not None and amount > hi + SB.EPS:
        return RANGE_OVER
    if lo is not None and amount < lo - SB.EPS:
        return RANGE_UNDER
    if lo is not None and hi is not None:
        return RANGE_IN
    return RANGE_NO_DATA if lo is None and hi is None else RANGE_PARTIAL


def compute(data: Data, h: I.Holding, sid: str, cond: Cond, scoped: bool = False) -> dict[str, Any]:
    """한 종형(h.vid), 한 표준담보의 가입금액 기준 보장금액(화면 자료의 한 칸). 열쇠는 proto_src/console4/API.md. scoped 는 same_benefit.choose
    의 설명과 같다(보장 범위 한정이 달라 계산하지 않는 타사 칸)."""
    num = SB.num
    view, reasons, notes = SB.choose(data, h, sid, scoped)
    notes = notes + SC.benefit_notes(data, h.vid, sid)       # 상품과 담보로 정한 알림(screen.BENEFIT_NOTES)
    out: dict[str, Any] = {"계산": False, "사유": reasons, "형식": None, "급부명": None, "특약명": None, "비율": False,
                           "기준가입": None, "기준지급": None, "지급률": None, "곧지급액": False, "기준금액": None,
                           "지급액": None, "1일당": None, "최저": None, "최고": None, "범위": None, "가능가입": None,
                           "가능지급액": None, "알림": list(notes)}
    if reasons:
        return out
    daily = is_daily(data, sid)
    kind = kind_of(daily, view)
    tid = view["tid"]
    rate = float(view["pay"]) / float(view["base"])
    lo, hi = span(data, tid, cond)
    out.update({"계산": True, "형식": kind, "급부명": view["name"], "특약명": data.riders[tid]["원시특약명"],
                "비율": bool(view["ratio"]), "기준가입": num(view["base"]), "기준지급": num(view["pay"]),
                "지급률": round(rate, 4), "곧지급액": kind == KIND_AMOUNT and abs(rate - 1) < SB.EPS,
                "최저": num(lo), "최고": num(hi)})
    if daily and not view["ratio"]:
        out["1일당"] = num(view["pay"])            # 급부표의 기준 가입금액(기준가입)일 때의 1일당 금액
    if kind == KIND_DAILY_UNIT:
        notes.append(NOTE_UNIT)
    else:
        rng = range_of(lo, hi)
        out.update({"기준금액": BASE_AMOUNT, "지급액": num(round(at(view, BASE_AMOUNT), 2)), "범위": rng})
        if rng in (RANGE_OVER, RANGE_UNDER):
            can = hi if rng == RANGE_OVER else lo
            out.update({"가능가입": num(can), "가능지급액": num(round(at(view, can), 2))})
            notes.append(range_note(out))
    if any(t.kind == I.STEP for t in I.pay_tags(view.get("limit"))):
        notes.append(SB.NOTE_STEP)
    if view.get("red"):
        notes.append(NOTE_RED.format(text=reduction_phrase(view["red"])))
    if view["id"] in data.pending_benefit:
        notes.append(SB.NOTE_EXTRACT)
    out["알림"] = list(dict.fromkeys(notes))
    return out


# ---------- 비교 ----------
def value(cell: dict[str, Any]) -> float | None:
    """비교에 쓰는 값: 가입금액 1,000만 원 기준 지급액(일당 비례면 1일당 금액). 일당 금액으로 가입하는 특약과 계산하지 못한 칸은 None."""
    return cell["지급액"] if cell["계산"] and cell["형식"] != KIND_DAILY_UNIT else None


def pair(home: dict[str, Any], peer: dict[str, Any], home_org: str, peer_org: str) -> dict[str, Any]:
    """당사 칸과 타사 칸의 비교. {배수, 방향, 사유, 구조다름, 알림}. 배수는 타사 ÷ 당사(당사 대비 배수)."""
    out: dict[str, Any] = {"배수": None, "방향": None, "사유": None, "구조다름": False, "알림": []}
    if not home["계산"] or not peer["계산"]:
        reasons = [why for c in (home, peer) for why in c.get("사유") or []]
        out["사유"] = next((why for why in SB.GROUPED_REASONS if why in reasons), NO_DIR_SKIPPED)
        return out
    if KIND_DAILY_UNIT in (home["형식"], peer["형식"]):
        out["사유"] = NO_DIR_UNIT
        return out
    if home["형식"] != peer["형식"]:
        out["사유"] = NO_DIR_KIND
        return out
    a, b = value(home), value(peer)
    if abs(a - b) < 1e-6:
        out["방향"] = DIR_SAME
    else:
        out["방향"] = DIR_HOME if a > b else DIR_PEER
    out["배수"] = round(b / a, 4) if a else None
    if home["형식"] == KIND_AMOUNT and home["곧지급액"] != peer["곧지급액"]:
        full, part = (peer_org, home_org) if peer["곧지급액"] else (home_org, peer_org)
        out["구조다름"] = True
        out["알림"].append(NOTE_STRUCT.format(full=josa(full, "은"), part=josa(part, "은")))
    for org, c in ((home_org, home), (peer_org, peer)):
        note = range_note(c)
        if note:
            out["알림"].append(f"{org}: {note}")
    return out


def range_note(c: dict[str, Any]) -> str | None:
    """1,000만 원이 가입금액 범위 밖인 칸의 알림 글. 범위 안이거나 범위를 보지 않은 칸은 None."""
    if c.get("범위") == RANGE_OVER:
        return NOTE_OVER.format(limit=SB.money(c["가능가입"]))
    if c.get("범위") == RANGE_UNDER:
        return NOTE_UNDER.format(limit=SB.money(c["가능가입"]))
    return None


# ---------- 글 ----------
def _amount_part(org: str, c: dict[str, Any]) -> str:
    """금액 담보에서 한 회사의 말: "우체국 300만 원"."""
    return f"{org} {SB.money(c['지급액'])}"


def _daily_part(org: str, c: dict[str, Any]) -> str:
    """일당 담보에서 한 회사의 말: "우체국 2만 원(가입금액 1,000만 원 기준)", "한화생명 1만 원(가입금액 1만 원 기준)",
    "삼성화재 가입금액의 100%"."""
    if c["형식"] == KIND_DAILY_SCALED:
        return f"{org} {SB.money(c['지급액'])}(가입금액 {SB.money(BASE_AMOUNT)} 기준)"
    if c["비율"]:
        return f"{org} 가입금액의 {I._num_text(c['기준지급'])}%"
    return f"{org} {SB.money(c['1일당'])}(가입금액 {SB.money(c['기준가입'])} 기준)"


def _skip(org: str, c: dict[str, Any]) -> str:
    why = ", ".join(c["사유"])
    return f"{josa(org, '은')} {why}{'이라' if has_final(why) else '라'} 계산하지 않았습니다."


def sentence(std_name: str, daily: bool, parts: list[tuple[str, dict[str, Any]]]) -> str:
    """담보 하나의 문장. parts 는 [(회사 이름, 칸)]이고 맨 앞이 당사다."""
    done = [(o, c) for o, c in parts if c["계산"]]
    out = []
    if done and not daily:
        out.append(f"{josa(std_name, '은')} 가입금액 {SB.money(BASE_AMOUNT)} 기준으로 "
                   + ", ".join(_amount_part(o, c) for o, c in done) + "입니다.")
        full = [o for o, c in done if c["곧지급액"]]
        if full and len(full) < len(done):
            out.append(f"{josa(', '.join(full), '은')} 가입금액이 곧 지급액인 특약입니다.")
    elif done:
        out.append(f"{josa(std_name, '은')} 1일당 금액으로 " + ", ".join(_daily_part(o, c) for o, c in done) + "입니다.")
        unit = [o for o, c in done if c["형식"] == KIND_DAILY_UNIT]
        if unit:
            out.append(f"{josa(', '.join(unit), '은')} 일당 금액 자체로 가입하는 특약이라 가입금액 {SB.money(BASE_AMOUNT)}으로 "
                       "환산하지 않았습니다.")
    for o, c in done:
        if c["범위"] in (RANGE_OVER, RANGE_UNDER):
            which = "최고" if c["범위"] == RANGE_OVER else "최저"
            out.append(f"{josa(o, '은')} {SB.money(BASE_AMOUNT)}으로 가입할 수 없습니다({which} 가입금액 {SB.money(c['가능가입'])}, "
                       f"그때 {SB.money(c['가능지급액'])}).")
    out += SB.skip_lines([(o, c) for o, c in parts if not c["계산"]], _skip)
    return " ".join(out)


# ---------- 담보 비교 자료(cover.json)에 싣기 ----------
class Pool:
    """칸 결과를 (종형ID, 표준담보ID)로 한 번만 계산하고 번호로 가리킨다(same_benefit.Pool 과 같은 방식)."""

    def __init__(self, data: Data, cond: Cond):
        self.data, self.cond = data, cond
        self.items: list[dict[str, Any]] = []
        self.index: dict[tuple[str, str, bool], int] = {}

    def get(self, h: I.Holding, sid: str, scoped: bool = False) -> int:
        key = (h.vid, sid, scoped and not SB.choose(self.data, h, sid)[1])
        if key not in self.index:
            self.index[key] = len(self.items)
            self.items.append(compute(self.data, h, sid, self.cond, key[2]))
        return self.index[key]


def org_label(data: Data, vid: str) -> str:
    code = data.variants[vid].get("기관코드")
    return SHORT.get(code) or data.org_name(code)


def for_base(data: Data, vids: list[str], sids: Iterable[str], pairs: Iterable[tuple[str, str]],
             hold: dict[str, I.Holding], pool: Pool, scoped: Iterable[tuple[str, str]] = ()) -> dict[str, dict[str, Any]]:
    """기준 종형(vids[0])의 공통 담보 비교 건마다의 결과. {표준담보ID: {일당, 칸, 비교, 문장}}. scoped 는 same_benefit.for_base 와 같다.
    칸은 vids 차례로 Pool 번호이고 그 담보에 비교 건이 없는 타사 칸은 null 이다. 비교는 vids[1:] 차례로 당사 칸과의 비교(pair)이고,
    비교 건이 없는 타사는 null 이다. 비교 건이 하나도 없는 담보는 싣지 않는다(same_benefit.for_base 와 같은 담보)."""
    paired, limited = set(pairs), set(scoped)
    out: dict[str, dict[str, Any]] = {}
    for sid in sids:
        peers = [p for p in vids[1:] if (sid, p) in paired]
        if not peers:
            continue
        cells: list[int | None] = []
        for v in vids:
            cells.append(pool.get(hold[v], sid, (sid, v) in limited) if v == vids[0] or v in peers else None)
        home = pool.items[cells[0]]
        home_org = org_label(data, vids[0])
        comps = [None if k is None else pair(home, pool.items[k], home_org, org_label(data, v))
                 for v, k in zip(vids[1:], cells[1:])]
        parts = [(org_label(data, v), pool.items[k]) for v, k in zip(vids, cells) if k is not None]
        daily = is_daily(data, sid)
        out[sid] = {"일당": daily, "칸": cells, "비교": comps, "문장": sentence(data.std[sid]["표준담보명"], daily, parts)}
    return out


def guide() -> dict[str, Any]:
    """CV.가입금액기준보장글: 화면이 설명에 그대로 쓰는 글."""
    return {"설명": EXPLAIN, "식": FORMULA, "기준가입금액": BASE_AMOUNT, "형식": dict(KIND_TEXT),
            "범위": dict(RANGE_TEXT), "방향차례": list(DIR_ORDER)}
