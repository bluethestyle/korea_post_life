"""동양생명 요약서의 추출 단위에 붙이는 것: 풀이 문단의 면책 날수와 감액, 그리고 되풀이되는 (L2) 특약 빼기.

이 회사는 면책 날수를 표 안에 적지 않고 특약마다 풀이 문단에서 정한다. 회사 형식(blocks.LifeLayout.note_waits)이 켜진 회사에서만 일하고,
다른 회사의 추출 단위는 받은 그대로 돌려준다. 붙인 값은 추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과
적재(scripts/load_reader_product.py)가 함께 쓴다.

- attach: 추출 단위마다 아래를 붙인다. 기계 검사(reader_rows)가 판독 값을 이 값과 대조한다.
  - starts: 풀이 문단이 정한 보장개시일의 이름과 계약일부터의 날수. NH농협생명과 문장이 달라("계약일(다만, 부활…)부터", "보험계약일부터",
    "가나에 대한 회사의 보장개시일은") 규칙을 따로 둔다
  - item_starts: 치료항목 표(통합치료비 특약)의 세부보장마다의 이름과 날수. 표에는 보장개시일이라는 말이 없고 풀이 문단이 치료 구분을
    늘어놓아 날수를 정하며, 일부 질병은 계약일부터라고 뺀다. 그 줄의 구분이 나열에 있고 대상질병 가운데 빠지지 않은 것이 있을 때만 붙인다
  - mixed: 면책이 걸리는 대상과 계약일부터 보장하는 대상이 한 줄에 함께 있는 세부보장의 번호(주의의 면책예외를 확인한다)
  - note_cuts: 표에 없고 풀이 문단에만 있는 감액(간편심사형으로 가입할 때의 1년 이내 50%). 일반심사 요약서에서는 그 항목을
    추출 단위를 만들 때 이미 뺐다(blocks.LifeLayout.simple_only)
- drop_twins: 대상 설정의 제외특약표시. 급부가 같은 두 특약 가운데 이름에 그 표시가 있는 것을 뺀다.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Iterable, Mapping, Sequence

from . import table_rules
from .reader_rows import CoverView, PieceView, _squash

TWIN_KEY = "제외특약표시"         # 대상 설정의 상품 항목: {"표시": "(L2)", "짝": "(L1)", "근거"}

# "계약일(다만, 부활(효력회복)한 경우 부활(효력회복)일)", "보험계약일", "“보험계약일 또는 부활(효력회복)일”". 최초계약에 한정하는 말이 앞에 온다.
# "부활(효력회복)일부터 …"로 시작하는 단서 문장은 걸리지 않는다
_REVIVED = r"\(다만,[^()\n]*(?:\([^()\n]*\)[^()\n]*)*\)"
_FROM = (rf"(?:최초계약의\s*경우\s*)?[“\"]?(?:보험)?계약일\s*(?:{_REVIVED}|또는\s*부활\s*\(효력회복\)\s*일[”\"]?)?\s*부터\s*"
         r"그\s*날을\s*포함하여\s*(?P<n>\d+)\s*(?P<unit>일|개월|년)이\s*지난\s*날의\s*다음\s*날")
# 이름이 붙은 보장개시일. 이름 바로 앞은 낱말 글자가 아니다. "이 특약의 보장개시일", "…에 대한 보장개시일"처럼 이름이 없는 것은 읽지 않는다
_NAMED = re.compile(r"(?<![가-힣A-Za-z0-9])(?P<name>[가-힣0-9]*[가-힣](?<![의한]) ?보장개시일)은\s*" + _FROM)
_OF_COMPANY = re.compile(r"(?<![가-힣A-Za-z0-9])(?P<name>[가-힣]+(?:\([가-힣]+\))?)에\s*대한\s*회사의\s*보장개시일은\s*" + _FROM)
_QUOTED = r"[“”\"][^“”\"\n]+[“”\"]"
_LISTED = re.compile(rf"(?P<list>{_QUOTED}(?:\s*(?:,|및)\s*{_QUOTED})*)에\s*대한\s*보장개시일은\s*" + _FROM +
                     r"로\s*합니다\.\s*이를\s*“(?P<name>[^”\n]+보장개시일)”이라\s*합니다\."
                     rf"(?:\s*다만,\s*(?P<out>{_QUOTED}(?:\s*(?:,|및)\s*{_QUOTED})*)의\s*경우\s*“(?P=name)”은\s*계약일\s*(?:{_REVIVED})?\s*로\s*합니다"
                     r"|(?!\s*다만))")        # 뒤에 읽지 못하는 단서가 이어지면 그 문장을 쓰지 않는다
_KIND_LINE = re.compile(r"^구분:\s*(.+)$", re.M)
_TARGET_LINE = re.compile(r"^치료항목별 대상질병:\s*(.+)$", re.M)
# 풀이 문단이 둘 이상의 질병을 묶어 정의한 이름("“가나Ⅰ”이라 함은 …"). 묶인 질병에 계약일부터인 것이 있는지는 정의 문장에서 본다
_DEFINED = r"“{name}”이라\s*함은([^\n]*)"
_NOTE_CUT = re.compile(r"^\s*\d+\.\s*간편심사형\s*가입\s*시\s*이\s*특약의\s*계약일부터\s*(\d+)\s*(일|개월|년)\s*이내에[^\n]*지급사유가\s*발생한\s*경우"
                       r"[^\n]*보험금의\s*(\d+)\s*%를\s*지급합니다", re.M)
_FREE_TARGET = re.compile(r"보험기간중기타피부암")        # 보장개시일 조건 없이 바로 이어지는 대상(빈칸을 뗀 지급사유에서)


def _days(m: re.Match[str]) -> int:
    return table_rules._days(int(m.group("n")), m.group("unit"))


def defined_starts(notes: Iterable[str]) -> tuple[tuple[str, int], ...]:
    """풀이 문단들이 정한 (보장개시일 이름, 계약일부터의 날수). 한 이름에 날수가 둘 이상이면 넣지 않는다."""
    found: dict[str, set[int]] = {}
    for note in notes:
        for m in _NAMED.finditer(note or ""):
            found.setdefault(m.group("name"), set()).add(_days(m))
        for m in _OF_COMPANY.finditer(note or ""):
            found.setdefault(f"{m.group('name')} 보장개시일", set()).add(_days(m))
    return tuple(sorted((name, next(iter(days))) for name, days in found.items() if len(days) == 1))


def _names(text: str) -> set[str]:
    return {_squash(x) for x in re.findall(r"[“”\"]([^“”\"\n]+)[“”\"]", text or "")}


def _item_start(cover: CoverView, notes: Sequence[str]) -> tuple[str, int, bool] | None:
    """치료항목 표의 한 줄에 걸리는 (보장개시일 이름, 날수, 계약일부터인 대상도 함께 있는가). 걸리지 않거나 하나로 정해지지 않으면 None."""
    kind, target = _KIND_LINE.search(cover.reason), _TARGET_LINE.search(cover.reason)
    if not kind or not target:
        return None
    targets = [_squash(x) for x in target.group(1).split(",") if x.strip()]
    found = set()
    for note in notes:
        for m in _LISTED.finditer(note or ""):
            free = _names(m.group("out"))
            if _squash(kind.group(1)) not in _names(m.group("list")) or all(t in free for t in targets):
                continue
            inside = [d.group(1) for t in targets for d in re.finditer(_DEFINED.format(name=re.escape(t)), note)]
            mixed = any(t in free for t in targets) or any(f"“{x}”" in _squash(d.split("정의 및 진단확정)", 1)[-1]) for d in inside for x in free)
            found.add((m.group("name"), _days(m), mixed))
    return next(iter(found)) if len(found) == 1 else None


def note_cuts(notes: Iterable[str]) -> tuple[tuple[int, str, float], ...]:
    """풀이 문단에만 있는 감액 (기간, 단위, 받는 비율 %)."""
    return tuple(sorted({(int(m.group(1)), m.group(2), float(m.group(3))) for note in notes for m in _NOTE_CUT.finditer(note or "")}))


def attach(pieces: Sequence[PieceView], layout: Any) -> list[PieceView]:
    """추출 단위마다 풀이 문단의 면책 날수와 감액을 붙인다. 형식의 스위치(note_waits)가 꺼진 회사는 그대로다."""
    if not getattr(layout, "note_waits", False):
        return list(pieces)
    out = []
    for p in pieces:
        starts = defined_starts(p.notes)
        items = {c.number: got for c in p.covers if (got := _item_start(c, p.notes)) is not None}
        mixed = [n for n, (_, _, both) in items.items() if both]
        mixed += [c.number for c in p.covers if c.number not in items and _FREE_TARGET.search(_squash(c.reason))
                  and any(_squash(name) in _squash(c.reason) for name, _ in starts)]
        out.append(replace(p, starts=starts, item_starts=tuple((n, name, days) for n, (name, days, _) in items.items()),
                           mixed=tuple(mixed), note_cuts=note_cuts(p.notes)))
    return out


def drop_twins(pieces: Sequence[PieceView], entry: Mapping[str, Any]) -> tuple[list[PieceView], list[str]]:
    """대상 설정의 제외특약표시대로 급부가 같은 두 특약 가운데 하나를 뺀다. (남은 추출 단위, 뺀 세부보장 번호).

    이름에 표시("(L2)")가 있는 추출 단위를 빼되, 표시를 짝("(L1)")으로 바꾼 이름의 추출 단위가 있고 세부보장의 이름, 지급사유, 지급금액,
    적용범위가 빈칸을 빼고 모두 같을 때만 뺀다. 짝이 없거나 다르면, 또는 표시가 있는 특약이 하나도 없으면 ValueError다(급부가 달라졌는데
    모르고 빼거나, 설정의 오타로 아무것도 빼지 않고 지나가지 않게)."""
    mark, pair = _squash(entry["표시"]), _squash(entry["짝"])

    def body(p: PieceView) -> list[tuple[str, ...]]:
        return [tuple(_squash(x) for x in (c.name, c.reason, c.amount, c.only)) for c in p.covers]

    by_name: dict[str, list[PieceView]] = {}
    for p in pieces:
        by_name.setdefault(_squash(p.title), []).append(p)
    marked = [p for p in pieces if mark in _squash(p.title)]
    if not marked:
        raise ValueError(f"{TWIN_KEY}의 '{entry['표시']}'가 붙은 특약이 요약서 추출 단위에 없음")
    for p in marked:
        twins = by_name.get(_squash(p.title).replace(mark, pair), [])
        if len(twins) != 1 or body(twins[0]) != body(p):
            raise ValueError(f"{TWIN_KEY}: '{p.title}'의 짝 '{entry['짝']}' 특약이 없거나 급부가 다름")
    gone = {p.index for p in marked}
    return [p for p in pieces if p.index not in gone], [c.number for p in marked for c in p.covers]
