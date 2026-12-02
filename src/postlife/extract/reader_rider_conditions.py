"""타사 특약 가입조건 이중 추출: 판독 파일(특약가입조건판독/1) 하나의 꼴 검사와 원문 대조, 두 판독의 대조, 판정 적용, 값 파일 줄 만들기.

판독 지시문은 docs/backfill_rider_conditions_guide.md, 실행은 scripts/compare_rider_conditions.py다. 주계약 가입조건의 두 판독 대조
(reader_conditions.py)를 본떴다. 원문 대조에 쓰는 쪽 글자는 로컬 파일(git 제외 폴더)에서 받아 인자로 넘기고, 이 모듈과 값 파일에는
원문을 두지 않는다. 시트 행은 rider_conditions.build가 만든다.

자동판정 확정의 조건: 두 판독의 값이 같고, 두 판독 모두 꼴 문제와 기계 검사 문제가 없고, 그 값에 걸린 모름이 없고, 모든 이름이
계보키나 느슨으로 하나씩 이어지고(별칭은 판정 때 확인), 범위 검사에서 빠진 특약이 없고, 대조 자료가 있으면 그것과도 같을 때.
그 밖은 판정필요다. 판정 파일({열쇠: {판정, 판정값}}. 열쇠는 가입나이면 특약계보키, 결합제약이면 번호)로 메인 세션의 판정을 넣는다.
"""
from __future__ import annotations

import collections
import json
import re
from pathlib import Path
from typing import Any, Mapping, Sequence

from .. import ids
from .rider_conditions import (AGE, CONFIRMED, CONSTRAINT, JOINS, NEEDS_JUDGE, READING_FORMAT, SEXES, TYPES, Linker,
                               fold, name_key, page_key, plain_problems, serves)

SAME, DIFF, ONE_UNKNOWN, BOTH_UNKNOWN = "같음", "다름", "한쪽모름", "둘다모름"
_TERM = re.compile(r"^(?:\d+세만기|\d+년만기|\d+년|종신|\d+~\d+년)$")
_PAY = re.compile(r"^(?:\d+년납|\d+세납|전기납|일시납)$")
_NOTE = re.compile(r"주\d+\)")


def load_pages(path: Path) -> dict[int, str]:
    """쪽 글자 파일({"pages": {"1": "...", ...}}. 로컬 작업 폴더에 둔다) → {쪽: 글자}."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    return {int(k): v for k, v in d["pages"].items()}


# ---------------------------------------------------------------------------
# 판독 하나
# ---------------------------------------------------------------------------

def form(task: Mapping[str, Any], rd: Mapping[str, Any]) -> list[str]:
    """꼴 검사: 칸 이름과 허용값, 같은 열쇠의 줄이 한 묶음에 두 번 나오지 않는가, 최저나이 ≤ 최고나이, 수치가 있으면 수치표기."""
    out = []
    if rd.get("형식") != READING_FORMAT:
        out.append(f"형식이 {READING_FORMAT}이 아님")
    if rd.get("일감") != task["일감"]:
        out.append("일감 이름이 다름")
    if rd.get("종류") != task["종류"]:
        out.append("종류가 일감과 다름")
    if task["종류"] == AGE:
        for g in rd.get("묶음", []):
            if not g.get("특약"):
                out.append(f"{g.get('묶음')}: 특약이 비었음")
            for n in g.get("종제외", []):
                if n not in g.get("특약", []):
                    out.append(f"{g.get('묶음')}: 종제외 '{n}'이 특약 목록에 없음")
            seen = set()
            for x in g.get("줄", []):
                k = (x.get("종구분"), x.get("성별"), x.get("보험기간"), x.get("납입기간"))
                if k in seen:
                    out.append(f"{g.get('묶음')}: 같은 열쇠의 줄이 두 번 {k}")
                seen.add(k)
                if x.get("성별") not in SEXES:
                    out.append(f"{g.get('묶음')}: 성별 허용값 밖 {x.get('성별')}")
                if not _TERM.match(str(x.get("보험기간"))) or not _PAY.match(str(x.get("납입기간"))):
                    out.append(f"{g.get('묶음')}: 기간 꼴 {x.get('보험기간')} {x.get('납입기간')}")
                lo, hi = x.get("최저나이"), x.get("최고나이")
                if not (isinstance(lo, int) and isinstance(hi, int)) or lo > hi:
                    out.append(f"{g.get('묶음')}: 나이 {lo}~{hi}")
    else:
        for it in rd.get("항목", []):
            if it.get("유형") not in TYPES:
                out.append(f"{it.get('번호')}: 유형 허용값 밖 {it.get('유형')}")
            if it.get("기준결합", "") not in JOINS or it.get("대상결합", "") not in JOINS:
                out.append(f"{it.get('번호')}: 결합 허용값 밖")
            if it.get("수치") is not None and not it.get("수치표기"):
                out.append(f"{it.get('번호')}: 수치가 있는데 수치표기가 없음")
            for w in it.get("근거낱말", []):
                if len(w) > 20:
                    out.append(f"{it.get('번호')}: 근거낱말이 20자를 넘음")
    return out


def machine(task: Mapping[str, Any], rd: Mapping[str, Any], pages: Mapping[int, str], linker: Linker) -> dict[str, Any]:
    """원문 대조: 이름이 그 쪽 글자에 있는가, 값을 읽은 쪽이 쪽범위 안인가, 나이와 기간 글자가 그 쪽에 있는가, 수치표기와 근거낱말이
    쪽 글자에 있는가. 범위: 일감 특약이 모두 읽혔거나 빠진특약에 있는가(가입나이)."""
    a, b = task["쪽범위"]
    last = task.get("이어읽기끝쪽", b)
    keys = {p: page_key(pages.get(p, "")) for p in range(a, last + 1)}
    flat = {p: fold(pages.get(p, "")) for p in range(a, last + 1)}
    whole = "".join(flat.values())
    problems, links = [], {}

    def on_page(name: str, page: int | None) -> bool:
        k = name_key(name)
        span = [page] if page in keys else list(keys)
        return any(k in keys[p] for p in span) or any(k[:14] in keys[p] for p in span)

    names = []
    if task["종류"] == AGE:
        for g in rd.get("묶음", []):
            names += [(n, g.get("근거쪽")) for n in g.get("특약", [])]
            for x in g.get("줄", []):
                p = x.get("쪽")
                if p not in flat:
                    problems.append(f"{g.get('묶음')}: 값을 읽은 쪽 {p}이 일감 쪽범위 밖")
                    continue
                for tok in (f"{x['최저나이']}세", f"{x['최고나이']}세", x["보험기간"], x["납입기간"]):
                    if fold(tok) not in flat[p]:
                        problems.append(f"{g.get('묶음')}: '{tok}'가 {p}쪽 글자에 없음")
    else:
        for it in rd.get("항목", []):
            names += [(n, it.get("쪽")) for n in it.get("기준", []) + it.get("대상", []) if n != "주계약"]
            if it.get("수치표기") and fold(it["수치표기"]) not in whole:
                problems.append(f"{it.get('번호')}: 수치표기 '{it['수치표기']}'가 쪽 글자에 없음")
            for w in it.get("근거낱말", []):
                if fold(w) not in whole:
                    problems.append(f"{it.get('번호')}: 근거낱말 '{w}'가 쪽 글자에 없음")
    for n, p in names:
        if not on_page(n, p):
            problems.append(f"이름 '{n}'이 쪽 글자에 없음")
        r, how = linker.link(n)
        links[n] = {"특약ID": r["특약ID"] if r else None, "원시특약명": r["원시특약명"] if r else None, "방법": how}
    coverage = None
    if task["종류"] == AGE:
        first = task["종형"][0]["종형ID"]
        read_ids = {v["특약ID"] for v in links.values() if v["특약ID"]}
        want = {ids.rider_id(first, x["원시특약명"]) for x in task["특약"]}
        skipped = {x.get("특약") for x in rd.get("빠진특약", [])}
        missing = sorted(x["원시특약명"] for x in task["특약"] if ids.rider_id(first, x["원시특약명"]) not in read_ids)
        coverage = {"일감특약": len(want), "읽고이은특약": len(read_ids & want),
                    "빠진특약": [m for m in missing if m not in skipped], "일감밖특약": len(read_ids - want)}
    return {"문제": problems, "이름잇기": links, "범위": coverage}


def check(task: Mapping[str, Any], rd: Mapping[str, Any], pages: Mapping[int, str], linker: Linker) -> dict[str, Any]:
    """판독 하나의 검사 요약(판독자가 직접 돌려 자기 파일을 고치는 데 쓴다)."""
    f = form(task, rd)
    m = machine(task, rd, pages, linker)
    return {"꼴문제": f, "기계검사문제": m["문제"], "범위": m["범위"],
            "이름잇기": {k: sum(1 for v in m["이름잇기"].values() if v["방법"] == k) for k in ("계보키", "느슨", "별칭", "여럿", "못이음")},
            "못이은이름": [n for n, v in m["이름잇기"].items() if v["특약ID"] is None],
            "느슨하게이은이름": {n: v["원시특약명"] for n, v in m["이름잇기"].items() if v["방법"] in ("느슨", "별칭")},
            "모름수": sum(len(g.get("모름", [])) for g in rd.get("묶음", []) + rd.get("항목", [])) + len(rd.get("모름", []))}


# ---------------------------------------------------------------------------
# 두 판독 대조: 가입나이
# ---------------------------------------------------------------------------

def _state(x: Any, y: Any) -> str:
    return SAME if x == y else DIFF


def age_lines(g: Mapping[str, Any], task_kind: str) -> dict[tuple, tuple]:
    """묶음의 줄 → {("", 성별, 보험기간, 납입기간): (최저, 최고)}. 일감의 종에 적용되지 않는 줄은 뺀다."""
    out = {}
    for x in g.get("줄", []):
        if serves(x.get("종구분", ""), task_kind):
            out[("", x["성별"], ids.normalize(x["보험기간"]), ids.normalize(x["납입기간"]))] = (x["최저나이"], x["최고나이"])
    return out


def limit_tuples(g: Mapping[str, Any]) -> tuple:
    def one(x):
        return (x.get("최저나이"), x.get("최고나이"), ids.normalize(x.get("보험기간") or ""), ids.normalize(x.get("납입기간") or ""),
                x.get("최저금액만원"), x.get("최고금액만원"))
    return tuple(sorted((one(x) for x in g.get("한도", [])), key=repr))


def age_specs(task: Mapping[str, Any], rd: Mapping[str, Any], lk: Linker, pages: Mapping[int, str]) -> dict[str, dict]:
    """읽은 특약마다 값 하나. 열쇠는 시트 특약계보키(이어지지 않으면 '?'+이름 열쇠)."""
    out: dict[str, dict] = {}
    forms = form(task, rd)
    for g in rd.get("묶음", []):
        m = machine(task, {"묶음": [g], "빠진특약": []}, pages, lk)
        group_forms = [f for f in forms if f.startswith(f"{g.get('묶음')}:")]
        for name in g["특약"]:
            r, how = lk.link(name)
            key = r["특약계보키"] if r else "?" + name_key(name)
            own = [p for p in m["문제"] if not p.startswith("이름 '") or f"'{name}'" in p]
            unknown = []
            for u in g.get("모름", []):
                if u.get("특약") is not None:                 # 모름이 특약 이름을 가리키면 그 특약만
                    targets = u["특약"] if isinstance(u["특약"], list) else [u["특약"]]
                    if name in targets:
                        unknown.append(u.get("칸"))
                    continue
                notes = _NOTE.findall(u.get("이유", ""))
                if notes:                                       # 이유가 주석을 가리키면 그 주석이 붙은 특약만
                    if g.get("주석표시", {}).get(name) in notes:
                        unknown.append(u.get("칸"))
                else:
                    unknown.append(u.get("칸"))
            excluded = name in g.get("종제외", [])
            out[key] = {"원문이름": name, "묶음": g["묶음"], "근거쪽": g["근거쪽"], "계약구분": g.get("계약구분", ""),
                        "주석표시": g.get("주석표시", {}).get(name, ""), "종제외": excluded,
                        "줄": {} if excluded else age_lines(g, task["종구분"]), "한도": limit_tuples(g),
                        "모름": sorted({str(x) for x in unknown}), "이름잇기": how,
                        "특약ID": r["특약ID"] if r else None, "원시특약명": r["원시특약명"] if r else None,
                        "문제": own, "꼴문제": group_forms}
    return out


def line_texts(lines: Mapping[tuple, tuple]) -> list[dict]:
    return [{"성별": k[1], "보험기간": k[2], "납입기간": k[3], "최저나이": v[0], "최고나이": v[1]}
            for k, v in sorted(lines.items(), key=lambda kv: repr(kv[0]))]


def line_diffs(a: Mapping[tuple, tuple], b: Mapping[tuple, tuple]) -> list[str]:
    out = []
    for key in sorted(set(a) | set(b), key=repr):
        label = "/".join(x for x in key if x)
        x, y = a.get(key), b.get(key)
        if x is None or y is None:
            out.append(f"{label}: 한쪽에만 있음")
        elif x != y:
            out.append(f"{label}: {x[0]}~{x[1]}세와 {y[0]}~{y[1]}세")
    return out


def load_age_crosscheck(path: Path | None, lk: Linker) -> dict[str, dict]:
    """대조 자료(제미나이 구조화 결과: 특약명, 쪽, 보험기간, 납입기간, 성별, 최저·최고가입나이) → {특약계보키: {줄, 해당없음}}."""
    if not path or not Path(path).exists():
        return {}
    sex = {"공통": "구분없음", "남성": "남자", "여성": "여자", "남자": "남자", "여자": "여자"}
    out: dict[str, dict] = {}
    for x in Path(path).read_text(encoding="utf-8").splitlines():
        if not x.strip():
            continue
        d = json.loads(x)
        r, _ = lk.link(d["특약명"])
        key = r["특약계보키"] if r else "?" + name_key(d["특약명"])
        e = out.setdefault(key, {"줄": {}, "해당없음": False})
        if d["최저가입나이"] == "해당 없음":
            e["해당없음"] = True
            continue
        e["줄"][("", sex.get(d["성별"], d["성별"]), ids.normalize(d["보험기간"]), ids.normalize(d["납입기간"]))] = \
            (int(d["최저가입나이"]), int(d["최고가입나이"]))
    return out


def _stored_age(s: Mapping[str, Any] | None) -> dict | None:
    if not s:
        return None
    return {"묶음": s["묶음"], "근거쪽": s["근거쪽"], "주석표시": s["주석표시"], "종제외": s["종제외"], "줄": line_texts(s["줄"]),
            "한도": [dict(zip(("최저나이", "최고나이", "보험기간", "납입기간", "최저금액만원", "최고금액만원"), t)) for t in s["한도"]]}


def compare_age(task: Mapping[str, Any], specs: Mapping[str, Mapping[str, dict]], names: Sequence[str],
                cross: Mapping[str, dict], covered: set[str]) -> list[dict]:
    a, b = names
    keys: list[str] = []
    for n in names:
        keys += [k for k in specs[n] if k not in keys]
    lines = []
    for k in keys:
        sa, sb = specs[a].get(k), specs[b].get(k)
        la, lb = (sa or {}).get("줄", {}), (sb or {}).get("줄", {})
        states = {"줄": _state(la, lb) if sa and sb else ONE_UNKNOWN,
                  "한도": _state(sa["한도"], sb["한도"]) if sa and sb else ONE_UNKNOWN,
                  "종제외": _state(sa["종제외"], sb["종제외"]) if sa and sb else ONE_UNKNOWN}
        ref = sa or sb
        checks = {n: ({"문제": specs[n][k]["문제"], "꼴문제": specs[n][k]["꼴문제"]} if k in specs[n]
                      else {"문제": ["판독 없음"], "꼴문제": []}) for n in names}
        links = {n: specs[n][k]["이름잇기"] if k in specs[n] else None for n in names}
        unknown = {n: (specs[n][k]["모름"] if k in specs[n] else ["판독 없음"]) for n in names}
        c = cross.get(k)
        if not cross:
            cstate = "대조자료없음"
        elif c is None:
            cstate = "대조자료에없음"
        elif c["해당없음"] and (la or lb):
            cstate = DIFF
        elif states["줄"] != SAME:
            cstate = "판독갈림"
        else:
            cstate = SAME if not line_diffs(la, c["줄"]) else DIFF
        clean = all(not checks[n]["문제"] and not checks[n]["꼴문제"] for n in names)
        linked = all(links[n] in ("계보키", "느슨") for n in names)
        auto = CONFIRMED if (all(s == SAME for s in states.values()) and clean and linked
                             and all(not unknown[n] for n in names) and cstate in (SAME, "대조자료없음")
                             and sa and sb and k in covered) else NEEDS_JUDGE
        lines.append({
            "일감": task["일감"], "특약계보키": None if k.startswith("?") else k,
            "원시특약명": ref["원시특약명"] or ref["원문이름"], "계약구분": ref["계약구분"],
            a: _stored_age(sa), b: _stored_age(sb), "일치": states, "다른줄": line_diffs(la, lb),
            "모름칸": unknown, "기계검사": checks, "이름잇기": links, "대조자료": {"상태": cstate},
            "자동판정": auto, "판정": CONFIRMED if auto == CONFIRMED else "", "판정값": None,
        })
    return lines


# ---------------------------------------------------------------------------
# 두 판독 대조: 결합제약
# ---------------------------------------------------------------------------

def _join(j: str, names: Sequence[str]) -> str:
    if not names:
        return ""
    return "하나" if len(names) == 1 and j in ("하나", "하나이상", "모두") else j


def norm_item(it: Mapping[str, Any], lk: Linker) -> dict[str, Any]:
    def keys(names):
        out = set()
        for n in names:
            if n == "주계약":
                out.add("주계약")
                continue
            r, _ = lk.link(n)
            out.add(r["특약계보키"] if r else "?" + name_key(n))
        return tuple(sorted(out))
    return {"유형": it["유형"], "기준": keys(it.get("기준", [])), "기준결합": _join(it.get("기준결합", ""), it.get("기준", [])),
            "대상": keys(it.get("대상", [])), "대상결합": _join(it.get("대상결합", ""), it.get("대상", [])),
            "수치": it.get("수치"), "단위": it.get("단위") or "", "기간동일": bool(it.get("기간동일")),
            "성별": it.get("성별") or "", "종구분": it.get("종구분") or ""}


def item_specs(task: Mapping[str, Any], rd: Mapping[str, Any], lk: Linker, pages: Mapping[int, str]) -> dict[str, dict]:
    out = {}
    forms = form(task, rd)
    for it in rd.get("항목", []):
        m = machine(task, {"항목": [it]}, pages, lk)
        out[it["번호"]] = {"항목": it, "값": norm_item(it, lk), "제약아님": False,
                           "모름": sorted({str(u.get("칸")) for u in it.get("모름", [])}),
                           "이름잇기": {n: v["방법"] for n, v in m["이름잇기"].items()},
                           "문제": m["문제"], "꼴문제": [f for f in forms if f.startswith(f"{it['번호']}:")]}
    for x in rd.get("제약아님", []):
        out.setdefault(x["번호"], {"항목": None, "값": None, "제약아님": True, "모름": [], "이름잇기": {}, "문제": [], "꼴문제": []})
    return out


_ITEM_NO = re.compile(r"^\((\d+)\)(?:-(\d+))?$")


def item_no(label: str) -> tuple[int, int]:
    m = _ITEM_NO.match(label)
    return (int(m.group(1)), int(m.group(2) or 1)) if m else (10**6, 0)


_STORED_ITEM = ("쪽", "유형", "기준", "기준결합", "대상", "대상결합", "수치", "수치표기", "단위", "기간동일", "종구분", "성별", "근거낱말")


def _stored_item(s: Mapping[str, Any] | None) -> dict | None:
    if not s:
        return None
    if s["제약아님"]:
        return {"제약아님": True}
    return {k: s["항목"].get(k) for k in _STORED_ITEM}


_GTYPE = [("동시가입 불가", "배타선택"), ("동시가입", "동시가입"), ("선행가입", "선행가입"), ("비율 한도", "합산비율한도"),
          ("성별 한정", "성별한정"), ("제약 아님", "제약아님")]


def load_item_crosscheck(path: Path | None, lk: Linker) -> dict[tuple[int, int], dict]:
    """대조 자료(제미나이 구조화 결과: 번호 REF-K<항>-<줄>, 제약유형, 기준 특약(들), 대상 특약(들)) → {(항, 줄): {유형, 기준, 대상}}."""
    if not path or not Path(path).exists():
        return {}
    out = {}
    for x in Path(path).read_text(encoding="utf-8").splitlines():
        if not x.strip():
            continue
        d = json.loads(x)
        m = re.match(r"REF-K(\d+)-(\d+)$", d["번호"])
        if not m:
            continue
        gtype = next((v for k, v in _GTYPE if k in d["제약유형"]), "기타")

        def keys(text):
            if text.strip() in ("", "-"):
                return ()
            res = set()
            for n in text.split(";"):
                r, _ = lk.link(n.strip())
                res.add(r["특약계보키"] if r else "?" + name_key(n))
            return tuple(sorted(res))
        out[(int(m.group(1)), int(m.group(2)))] = {"유형": gtype, "기준": keys(d["기준 특약(들)"]), "대상": keys(d["대상 특약(들)"])}
    return out


def _cross_item(label: str, status: str, agreed: Mapping[str, Any] | None, cross: Mapping) -> str:
    if not cross:
        return "대조자료없음"
    c = cross.get(item_no(label))
    if c is None:
        return "대조자료에없음"
    if status == "둘다제약아님":
        return SAME if c["유형"] == "제약아님" else DIFF
    if agreed is None:
        return "판독갈림"
    return SAME if all(agreed[f] == c[f] for f in ("유형", "기준", "대상")) else DIFF


def compare_items(task: Mapping[str, Any], specs: Mapping[str, Mapping[str, dict]], names: Sequence[str],
                  cross: Mapping) -> list[dict]:
    a, b = names
    labels = sorted(set(specs[a]) | set(specs[b]), key=item_no)
    # 번호가 달라도 내용이 같으면 같은 항목으로 본다: 한쪽에만 있는 번호끼리 값이 같으면 이어 붙인다
    only_a = [x for x in labels if x in specs[a] and x not in specs[b]]
    only_b = [x for x in labels if x in specs[b] and x not in specs[a]]
    pair: dict[str, str] = {}
    for x in only_a:
        for y in list(only_b):
            if specs[a][x]["값"] and specs[b][y]["값"] and specs[a][x]["값"] == specs[b][y]["값"]:
                pair[x] = y
                only_b.remove(y)
                break
    lines = []
    for label in labels:
        if label in pair.values():
            continue
        other = pair.get(label, label)
        sa, sb = specs[a].get(label), specs[b].get(other)
        va, vb = (sa or {}).get("값"), (sb or {}).get("값")
        if sa and sb and va and vb:
            states = {f: (SAME if va[f] == vb[f] else DIFF) for f in va}
            status = "둘다제약"
        elif sa and sb:
            states = {"제약여부": SAME if sa["제약아님"] == sb["제약아님"] else DIFF}
            status = "둘다제약아님" if sa["제약아님"] and sb["제약아님"] else "제약여부갈림"
        else:
            states = {"항목": ONE_UNKNOWN}
            status = "한쪽에만있음"
        checks = {n: {"문제": (specs[n][x]["문제"] if x in specs[n] else ["판독 없음"]),
                      "꼴문제": (specs[n][x]["꼴문제"] if x in specs[n] else [])}
                  for n, x in ((a, label), (b, other))}
        unknown = {a: (sa["모름"] if sa else ["판독 없음"]), b: (sb["모름"] if sb else ["판독 없음"])}
        # 별칭으로 이은 이름도 판정 때 확인한다(자동 확정하지 않는다)
        unlinked = {n: sorted(x for x, v in (s["이름잇기"] if s else {}).items() if v in ("못이음", "여럿", "별칭"))
                    for n, s in ((a, sa), (b, sb))}
        cstate = _cross_item(label, status, va if va and vb and va == vb else None, cross)
        agreed = status in ("둘다제약", "둘다제약아님") and all(s == SAME for s in states.values())
        clean = all(not checks[n]["문제"] and not checks[n]["꼴문제"] for n in names)
        auto = CONFIRMED if (agreed and clean and all(not unknown[n] for n in names) and not any(unlinked.values())
                             and cstate in (SAME, "대조자료없음")) else NEEDS_JUDGE
        lines.append({
            "일감": task["일감"], "번호": label, "다른판독번호": other if other != label else None,
            a: _stored_item(sa), b: _stored_item(sb), "상태": status, "일치": states,
            "기계검사": checks, "모름칸": unknown, "못이은이름": unlinked, "대조자료": {"상태": cstate},
            "자동판정": auto, "판정": CONFIRMED if auto == CONFIRMED else "", "판정값": None,
        })
    return lines


# ---------------------------------------------------------------------------
# 한 일감 대조, 판정, 값 파일 줄
# ---------------------------------------------------------------------------

def compare(task: Mapping[str, Any], readings: Mapping[str, Mapping[str, Any]], pages: Mapping[int, str], lk: Linker,
            crosscheck: Path | None = None) -> tuple[list[dict], dict[str, Any]]:
    """두 판독을 대조해 (줄 목록, 보고)를 낸다. readings는 {판독자: 판독}이고 차례가 판독자 차례다."""
    names = list(readings)
    report: dict[str, Any] = {"일감": task["일감"], "판독": names, "형식문제": {n: form(task, readings[n]) for n in names}}
    if task["종류"] == AGE:
        specs = {n: age_specs(task, readings[n], lk, pages) for n in names}
        report["범위"] = {n: machine(task, readings[n], pages, lk)["범위"] for n in names}
        first = task["종형"][0]["종형ID"]
        want = {ids.rider_id(first, x["원시특약명"]) for x in task["특약"]}
        both = {k for k in specs[names[0]] if k in specs[names[1]]}
        by_id = {v["특약ID"]: k for n in names for k, v in specs[n].items() if v["특약ID"]}
        covered = {by_id[i] for i in want if i in by_id and by_id[i] in both}
        lines = compare_age(task, specs, names, load_age_crosscheck(crosscheck, lk), covered)
    else:
        specs = {n: item_specs(task, readings[n], lk, pages) for n in names}
        lines = compare_items(task, specs, names, load_item_crosscheck(crosscheck, lk))
        wanted = task.get("읽을항목", [])
        report["읽을항목없는번호"] = [w for w in wanted if not any(x["번호"].startswith(w) for x in lines)]
        report["일감밖번호"] = [x["번호"] for x in lines if not any(x["번호"].startswith(w) for w in wanted)]
    report["줄수"] = len(lines)
    report["자동판정"] = dict(collections.Counter(x["자동판정"] for x in lines))
    return lines, report


def key_of(line: Mapping[str, Any]) -> str:
    return line.get("특약계보키") or line.get("번호") or line.get("원시특약명")


def apply_judgments(lines: list[dict], judgments: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """판정 파일을 줄에 넣는다. 판정사유는 값 파일에 싣지 않으므로 넣지 않는다(판정 파일에 남는다)."""
    notes = []
    index = {key_of(x): x for x in lines}
    for k, j in judgments.items():
        x = index.get(k)
        if x is None:
            notes.append(f"판정 열쇠 {k}가 값 파일에 없음")
            continue
        x["판정"], x["판정값"] = j.get("판정", ""), j.get("판정값")
    return notes


_LINE_KEEP = {
    AGE: ("일감", "특약계보키", "원시특약명", "계약구분"),
    CONSTRAINT: ("일감", "번호", "다른판독번호"),
}
_LINE_TAIL = {
    AGE: ("일치", "이름잇기", "모름칸", "대조자료", "자동판정", "판정", "판정값"),
    CONSTRAINT: ("상태", "일치", "모름칸", "대조자료", "자동판정", "판정", "판정값"),
}
_STORED_KEYS = {AGE: ("묶음", "근거쪽", "주석표시", "종제외", "줄", "한도"), CONSTRAINT: _STORED_ITEM + ("제약아님",)}
_JUDGED_EXTRA = ("근거표시", "제외", "제약아님")


def value_line(task: Mapping[str, Any], line: Mapping[str, Any], readers: Sequence[str]) -> dict[str, Any]:
    """대조 줄(로컬 값 파일의 줄) → 저장소 값 파일의 줄. 이름, 숫자, 허용값, 20자 이하 낱말만 남긴다: 기계 검사 문구, 다른 줄 문구,
    판정사유는 빼고 문제 수만 남긴다. 종형 목록과 종구분, 사업방법서 해시를 싣는다(행을 종형마다 만들 때 쓴다)."""
    kind = task["종류"]
    variants = task["종형"]
    out: dict[str, Any] = {k: line.get(k) for k in _LINE_KEEP[kind]}
    out.update({"공시상품코드": variants[0]["공시상품코드"], "사업방법서해시": task["사업방법서"]["해시"],
                "종구분": task.get("종구분", ""), "종형ID": [v["종형ID"] for v in variants]})
    for n in readers:
        v = line.get(n)
        out[n] = {k: v.get(k) for k in _STORED_KEYS[kind] if k in v} if isinstance(v, dict) else v
    out["기계검사문제수"] = {n: len((line.get("기계검사") or {}).get(n, {}).get("문제", []))
                           + len((line.get("기계검사") or {}).get(n, {}).get("꼴문제", [])) for n in readers}
    for k in _LINE_TAIL[kind]:
        out[k] = line.get(k)
    if isinstance(out.get("대조자료"), dict):
        out["대조자료"] = {"상태": out["대조자료"].get("상태")}
    jv = out.get("판정값")
    if isinstance(jv, dict):
        keep = _STORED_KEYS[kind] + _JUDGED_EXTRA
        out["판정값"] = {k: jv[k] for k in keep if k in jv}
    return out


def export_problems(lines: Sequence[Mapping[str, Any]], pages: Mapping[int, str] | None = None) -> list[str]:
    """저장소 값 파일 줄 묶음의 기계 검사: 원문 문장이 없는가(plain_problems). pages를 주면 20자를 넘는 이름 칸의 글자는 그 사업방법서
    쪽 글자 어딘가에 이름으로 있어야 한다(이름이 아닌 문장이 이름 칸에 들어간 것을 잡는다)."""
    out = []
    whole = page_key("".join(pages.values())) if pages else None
    for x in lines:
        where = f"{x.get('일감')} {key_of(x)}"
        out += plain_problems(x, where + " ")
        if whole is None:
            continue
        for slot in ("sonnet", "opus", "판정값"):
            v = x.get(slot)
            if not isinstance(v, dict):
                continue
            for n in list(v.get("기준") or []) + list(v.get("대상") or []):
                if n != "주계약" and len(n) > 20 and name_key(n)[:14] not in whole:
                    out.append(f"{where} {slot}: 이름 '{n[:20]}…'이 사업방법서 쪽 글자에 없음")
    return out
