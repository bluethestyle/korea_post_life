"""화면 4: 특약 조합과 담보별 실제 지급액.

가입금액은 사용자가 화면에서 직접 고르므로 조합 계산은 화면(assets/calc.js)이 한다.
이 모듈은 (1) 화면에 넘길 종형별 조합 자료를 만들고 (2) 같은 계산 규칙을 Python으로도 갖고 있다.
시험(tests/test_site.py)이 같은 입력을 양쪽에 넣어 결과가 같은지 본다. 규칙을 고치면 calc.js도 함께 고친다.

제약 규칙
- 주계약에 가입할 수 없으면 특약도 가입할 수 없다.
- 선행가입: 기준특약에 가입해야 대상특약을 고를 수 있다. 수치(만원)가 있으면 기준특약 가입금액이 그 이상이어야 한다.
- 최대연동: 대상특약 가입금액 ≤ 기준특약 가입금액 × 제약수치(단위가 만원이면 그 금액).
- 배타선택: 기준특약에 가입하면 대상특약을 고를 수 없다.
- 의무부가: 기준특약에 가입하면 대상특약이 함께 붙는다.
- 가입금액은 특약의 최소 가입금액과 나이 구간 한도 사이에서만 고를 수 있다.
- 제약묶음키(2026-12-02 추가, 규칙의 group): 같은 대상, 같은 묶음키의 선행가입은 기준 특약 가운데 하나만 가입하면 된다
  (아니면 사유 needAny). 같은 기준, 같은 묶음키의 의무부가는 대상 특약 가운데 하나만 가입하면 되고, 하나도 고르지 않았으면
  특약 차례의 첫 특약(가입불가가 아닌 것)이 붙는다. 묶음키가 없거나 묶음에 행이 하나뿐이면 전과 같다.
- 합산연동: 같은 묶음키 행들의 기준특약 집합(기준 묶음)과 대상특약 집합(대상 묶음)에서, 대상 특약 하나의 상한은
  기준 묶음 가입금액 합계 x 제약수치 - 다른 대상 특약 가입금액 합계다. 기준 묶음에 하나도 가입하지 않았으면 needAny.
- 가입불가: 그 종형에서 고를 수 없다(사유 notOffered).
"""
from __future__ import annotations

from typing import Any

from .compare import COMPARE_ROLE, scaled
from .rep import legacy_pick
from .model import GROUP_COLUMN, NOT_OFFERED, SUM_LINK, Cond, Data, _blank, is_ratio

KNOWN_RULES = {"선행가입", "최대연동", "배타선택", "의무부가", SUM_LINK, NOT_OFFERED}


# ---------- 화면에 넘길 자료 ----------
def variant_model(data: Data, vid: str, conds: list[Cond]) -> dict[str, Any]:
    """refRatio는 ref가 비율 급부의 기준가입금액인지다. 그 금액(관례로 100만원)은 지급률을 적으려고 둔 값이라
    공시 문서의 기준 가입금액이 아니므로, 화면은 처음 넣어 두는 금액을 "계산용 예시 금액"이라고 밝힌다."""
    riders = []
    for tid in data.riders_of.get(vid, []):
        r = data.riders[tid]
        limits = [data.age_limit(tid, c) for c in conds]
        ref_bid = reference_benefit(data, tid)
        riders.append({
            "tid": tid, "min": r.get("최소가입금액만원"), "max": r.get("최대가입금액만원"),
            "ref": data.benefits[ref_bid]["기준가입금액만원"] if ref_bid else None,
            "refRatio": bool(ref_bid and is_ratio(data.benefits[ref_bid])),
            "ok": [l.ok for l in limits],
            "lim": [l.amount if l.ok else None for l in limits],
            "limPend": [l.pending for l in limits],
            "noCond": not data.condition_rows(tid),
            "benefits": list(data.benefits_of.get(tid, [])),
        })
    known = {r["tid"] for r in riders}
    rules, skipped = [], []
    for c in data.constraints_of.get(vid, []):
        rule = {"type": c["제약유형"], "base": c["기준특약ID"], "target": c["대상특약ID"],
                "num": c.get("제약수치"), "unit": c.get("제약단위"), "text": c.get("근거문구")}
        if not _blank(c.get(GROUP_COLUMN)):      # 묶음키가 있는 행만 열쇠를 싣는다(없는 자료의 화면 자료가 그대로이게)
            rule["group"] = str(c[GROUP_COLUMN])
        if rule_ok(rule, known):
            rules.append(rule)
        else:
            skipped.append(rule)
    return {"main": data.main_rider(vid), "riders": riders, "rules": rules, "skipped": skipped}


def rule_ok(rule: dict[str, Any], known: set[str]) -> bool:
    """계산에 쓸 수 있는 제약인지. 모르는 유형, 종형에 없는 특약을 가리키는 행, 묶음키나 수치가 없는 합산연동은 빼서
    skipped(화면의 "적용하지 못한 제약")에 둔다. 가입불가는 대상 특약만 본다(기준은 주계약)."""
    kind = rule["type"]
    if kind not in KNOWN_RULES or rule["target"] not in known:
        return False
    if kind == NOT_OFFERED:
        return True
    if rule["base"] not in known or rule["base"] == rule["target"]:
        return False
    if kind == SUM_LINK:
        return bool(rule.get("group")) and rule.get("num") is not None and rule.get("unit") == "비율"
    return True


def reference_benefit(data: Data, tid: str) -> str | None:
    """급부표가 기준으로 삼은 가입금액(ref)을 가진 급부. ref는 가입 한도 자료가 없는 특약을 고를 때 화면이 처음에 넣어 두는 금액이다.

    계산 규칙(evaluate)은 이 값을 쓰지 않는다. 급부마다 기준이 다르면 대표 순서(주급부, 금액 큰 순)의 첫 줄을 따른다.
    금액 급부와 비율 급부가 섞인 특약은 금액 급부의 줄을 먼저 쓴다. 비율 급부의 기준가입금액(관례로 100)은 지급률을 적으려고 둔 값이라
    공시 문서의 기준 가입금액이 아니고, 대표 순서의 "금액"도 비율 급부에서는 지급률 숫자라 금액과 견줄 수 없기 때문이다.
    금액 급부에 기준가입금액이 없을 때만 비율 급부의 줄을 쓰고, 화면은 그 금액을 계산용 예시 금액이라고 밝힌다(refRatio).
    """
    found = [bid for bid in data.benefits_of.get(tid, []) if data.benefits[bid].get("기준가입금액만원")]
    return next((bid for bid in found if not is_ratio(data.benefits[bid])), found[0] if found else None)


def build(data: Data, conds: list[Cond]) -> dict[str, Any]:
    vids = [v for v in data.variant_order if data.variants[v].get("비교역할구분") == COMPARE_ROLE]
    return {"variants": vids, "byVariant": {vid: variant_model(data, vid, conds) for vid in vids}}


# ---------- 계산 규칙 (calc.js의 evaluate, payouts와 같아야 한다) ----------
def _ceiling(rule: dict, base_amount: float | None) -> float | None:
    if rule.get("num") is None:
        return base_amount
    if rule.get("unit") == "만원":
        return float(rule["num"])
    return None if base_amount is None else base_amount * float(rule["num"])


def _groups(rules: list[dict[str, Any]], pos: dict[str, int]) -> dict[str, Any]:
    """묶음 규칙을 모은다. need: (대상, 묶음키) -> 선행가입 규칙들, duty: (기준, 묶음키) -> 의무부가 대상들,
    sums: 묶음키 -> {bases, targets, k}, off: 가입불가 대상. 차례는 규칙 차례이고 duty 의 대상은 특약 차례로 둔다."""
    need: dict[tuple, list] = {}
    duty: dict[tuple, list] = {}
    sums: dict[str, dict[str, Any]] = {}
    off: set[str] = set()
    for rule in rules:
        g = rule.get("group")
        if rule["type"] == NOT_OFFERED:
            off.add(rule["target"])
        elif rule["type"] == "선행가입" and g:
            need.setdefault((rule["target"], g), []).append(rule)
        elif rule["type"] == "의무부가" and g:
            items = duty.setdefault((rule["base"], g), [])
            if rule["target"] not in items:
                items.append(rule["target"])
        elif rule["type"] == SUM_LINK:
            x = sums.setdefault(g, {"bases": [], "targets": [], "k": float(rule["num"])})
            if rule["base"] not in x["bases"]:
                x["bases"].append(rule["base"])
            if rule["target"] not in x["targets"]:
                x["targets"].append(rule["target"])
    for items in duty.values():
        items.sort(key=lambda t: pos.get(t, len(pos)))
    return {"need": need, "duty": duty, "sums": sums, "off": off}


def evaluate(vm: dict[str, Any], k: int, want: dict[str, float | None]) -> dict[str, Any]:
    """고른 조합에 제약을 적용한다.

    vm: variant_model의 결과, k: 조건 번호, want: {특약ID: 원하는 가입금액}. 금액이 None이면 고를 수 있는 최대.
    주계약은 want에 없어도 가입한 것으로 본다.
    돌려주는 값: {"rows": [{tid, on, amount, lo, hi, reasons, forced, clamped}]}.
    reasons가 비어 있지 않으면 고를 수 없는 특약이다.
    """
    order = [r["tid"] for r in vm["riders"]]
    pos = {t: i for i, t in enumerate(order)}
    by_id = {r["tid"]: r for r in vm["riders"]}
    main = vm.get("main")
    grp = _groups(vm["rules"], pos)
    selected = {t for t in want if t in by_id} | ({main} if main in by_id else set())
    amounts: dict[str, float | None] = {}
    rows: list[dict[str, Any]] = []
    for _ in range(len(order) + 3):
        new_selected: set[str] = set()
        new_amounts: dict[str, float | None] = {}
        rows = []
        done: set[str] = set()

        def is_on(tid: str) -> bool:
            return tid in new_selected if tid in done else tid in selected

        def amount_of(tid: str) -> float | None:
            return new_amounts.get(tid) if tid in done else amounts.get(tid)

        def floor_ok(rule: dict[str, Any]) -> bool:
            return not (rule.get("num") is not None and rule.get("unit") == "만원" and (amount_of(rule["base"]) or 0) < rule["num"])

        for tid in order:
            r = by_id[tid]
            lo = r.get("min") or 0
            hi = r["lim"][k]
            reasons: list[dict[str, Any]] = []
            forced = False
            seen: set[tuple] = set()
            if tid in grp["off"]:
                reasons.append({"code": "notOffered"})
            if not r["ok"][k]:
                reasons.append({"code": "age"})
            if tid != main and (main is None or not is_on(main)):
                reasons.append({"code": "main"})
            for rule in vm["rules"]:
                if rule["target"] != tid:
                    continue
                base = rule["base"]
                g = rule.get("group")
                if rule["type"] == "선행가입" and g and len(grp["need"][(tid, g)]) > 1:
                    if ("need", g) in seen:
                        continue
                    seen.add(("need", g))
                    members = grp["need"][(tid, g)]
                    bases = [u["base"] for u in members]
                    if not any(is_on(u["base"]) and floor_ok(u) for u in members) and \
                            not (main in bases and not is_on(main)):    # 주계약이 묶음에 있고 꺼졌으면 "main" 사유와 같은 말
                        reasons.append({"code": "needAny", "bases": bases})
                elif rule["type"] == "선행가입":
                    if not is_on(base):
                        if base != main:               # 주계약이 기준이면 위의 "main" 사유와 같은 말이다
                            reasons.append({"code": "need", "base": base})
                    elif not floor_ok(rule):
                        reasons.append({"code": "needAmount", "base": base, "num": rule["num"]})
                elif rule["type"] == "최대연동":
                    if not is_on(base):
                        if base != main:
                            reasons.append({"code": "need", "base": base})
                    else:
                        top = _ceiling(rule, amount_of(base))
                        if top is not None and (hi is None or top < hi):
                            hi = top
                elif rule["type"] == "배타선택":
                    if is_on(base):
                        reasons.append({"code": "exclusive", "base": base})
                elif rule["type"] == "의무부가" and g and len(grp["duty"][(base, g)]) > 1:
                    members = grp["duty"][(base, g)]
                    first = next((t for t in members if t not in grp["off"]), None)
                    if is_on(base) and tid == first and not any(is_on(t) for t in members if t != tid):
                        forced = True
                elif rule["type"] == "의무부가":
                    if is_on(base):
                        forced = True
                elif rule["type"] == SUM_LINK:
                    if ("sum", g) in seen or tid in grp["sums"][g]["bases"]:
                        continue
                    seen.add(("sum", g))
                    x = grp["sums"][g]
                    on_bases = [b for b in x["bases"] if is_on(b)]
                    if not on_bases:
                        if not (main in x["bases"] and not is_on(main)):
                            reasons.append({"code": "needAny", "bases": list(x["bases"])})
                        continue
                    base_amounts = [amount_of(b) for b in on_bases]
                    if any(a is None for a in base_amounts):
                        continue                       # 기준 금액을 아직 모른다(다음 차례에 다시 본다)
                    total = 0.0
                    for a in base_amounts:
                        total += a
                    top = x["k"] * total
                    for t in x["targets"]:
                        if t != tid and is_on(t):
                            top -= amount_of(t) or 0
                    if top < 0:
                        top = 0.0
                    if hi is None or top < hi:
                        hi = top
                    if top <= 0 and not reasons:
                        reasons.append({"code": "belowMin", "hi": top})
            if not reasons and hi is not None and lo > hi:
                reasons.append({"code": "belowMin", "hi": hi})
            on = not reasons and (tid == main or tid in want or forced)
            amount = None
            clamped = False
            if on:
                asked = want.get(tid)
                amount = asked if asked is not None else (hi if hi is not None else (r.get("max") if r.get("max") is not None else lo))
                if hi is not None and amount > hi:
                    amount = hi
                if amount < lo:
                    amount = lo
                clamped = asked is not None and amount != asked
                new_selected.add(tid)
                new_amounts[tid] = amount
            done.add(tid)
            rows.append({"tid": tid, "on": on, "amount": amount, "lo": lo, "hi": hi,
                         "reasons": reasons, "forced": forced and on, "clamped": clamped})
        if new_selected == selected and new_amounts == amounts:
            break
        selected, amounts = new_selected, new_amounts
    return {"rows": rows}


def payouts(vm: dict[str, Any], benefits: dict[str, dict[str, Any]], rows: list[dict[str, Any]]) -> dict[str, Any]:
    """가입한 특약의 급부를 가입금액에 비례해 환산하고 표준담보별로 묶는다.

    한 표준담보에 줄이 여럿이면 더하지 않고 대표 줄을 고른다(원인이 다른 급부를 더하면 과장되기 때문). 대표는 2026-12-02 전의 규칙
    (rep.legacy_pick: 주급부 가운데 금액이 큰 줄)으로 고른다. 초기 버전 화면이 같은 계산을 calc.js 의 pickRep 으로 하므로 둘이 같아야 한다
    (tests/test_site.py 의 calc.js 맞대기). 담보 비교표의 대표 규칙(compare.pick_rep)은 2026-12-02 사전 확장 6차 순서로 바뀌었다.
    돌려주는 값: {"groups": [{std, rep, lines}], "others": [표준담보에 이어지지 않은 급부]}.
    lines의 각 줄은 {bid, val, reduced}이고 reduced는 [[개월, 감액 기간의 지급액], ...].
    """
    by_id = {r["tid"]: r for r in vm["riders"]}
    groups: dict[str, list[dict[str, Any]]] = {}
    others: list[dict[str, Any]] = []
    for row in rows:
        if not row["on"]:
            continue
        for bid in by_id[row["tid"]]["benefits"]:
            b = benefits[bid]
            val = scaled(b.get("pay"), b.get("base"), row["amount"])
            line = {"bid": bid, "val": val,
                    "reduced": [[m, None if val is None else val * rate] for m, rate in b.get("red") or []]}
            if b.get("std"):
                groups.setdefault(b["std"], []).append(line)
            else:
                others.append(line)
    out = []
    for std, lines in groups.items():
        cands = [{"i": i, "role": benefits[l["bid"]]["role"], "val": l["val"], "pay": benefits[l["bid"]].get("pay"),
                  "base": benefits[l["bid"]].get("base"), "ratio": benefits[l["bid"]].get("ratio"),
                  "wait": benefits[l["bid"]].get("wait"), "red": benefits[l["bid"]].get("red"),
                  "name": benefits[l["bid"]]["name"]} for i, l in enumerate(lines)]
        out.append({"std": std, "rep": legacy_pick(cands), "lines": lines})
    return {"groups": out, "others": others}
