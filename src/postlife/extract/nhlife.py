"""NH농협생명 요약서의 추출 단위에 붙이는 것: 면책 날수의 근거와 갱신 여부.

두 함수 모두 회사 형식(blocks.LifeLayout)의 스위치가 켜진 회사에서만 일하고, 다른 회사의 추출 단위는 받은 그대로 돌려준다. 붙인 값은
추출 단위의 지문에 들어가지 않는다. 교차 검증(scripts/compare_readers.py)과 적재(scripts/load_reader_product.py)가 함께 쓴다.

- with_starts(LifeLayout.note_starts): 이 회사는 면책 날수를 표 안에 적지 않고 특약마다 풀이 문단에서 보장개시일의 이름과
  계약일부터 세는 날수를 정한다. 그 이름과 날수의 짝을 PieceView.starts에 붙이고, 기계 검사(reader_rows._check_defined_wait)가
  판독 값의 보장개시일 이름과 날수를 이 짝과 대조한다.
- with_renewal(LifeLayout.kind): 1종(갱신형)과 2종(비갱신형)이 특약 이름 하나("가나특약(갱신형,비갱신형,무배당)_W")를 함께 써서 이름으로는
  갱신형인지 알 수 없다. 종마다 추출 단위가 따로인 특약은 그 추출 단위의 종(PieceView.segment)으로, 종 구분 없이 표가 하나인 특약은 종형의
  갱신유형으로 갱신 여부를 정해 PieceView.renewal에 붙인다. "(갱신형,무배당)"처럼 하나만 적힌 이름은 지금처럼 이름으로 정한다.
"""
from __future__ import annotations

import re
from dataclasses import replace
from typing import Any, Sequence

from . import miraeasset, shinhanlife, table_rules
from .reader_rows import PieceView

# 풀이 문단이 이름 붙은 보장개시일의 날수를 정하는 문장(건강플러스 상품요약서 PDF 40쪽, 73쪽 등). 이름("가나보장개시일", "다라병 보장개시일")
# 뒤에 "은"이나 "이란"이 오고, 최초계약에 한정하는 말이 끼기도 하며, 계약일부터 센 날수가 이어진다.
# 계약일부터 세는 문장만 본다(부활한 계약의 날수는 "부활을 청약한 날부터"라 걸리지 않는다). 이름 없는 "보장개시일"은 읽지 않는다
_START = re.compile(r"(?<![가-힣])(?P<name>[가-힣]*[가-힣](?<!의) ?보장개시일)[’'‘”\"]?\s*(?:은|이란)\s*(?:최초계약의\s*(?:경우\s*)?)?"
                    r"계약일부터\s*그\s*날을\s*포함하여\s*(?P<n>\d+)\s*(?P<unit>일|개월|년)이?\s*지난\s*날의\s*다음\s*날")
_BOTH = re.compile(r"\((?:[^()]*,)?갱신형,비갱신형(?:,[^()]*)?\)")      # 빈칸을 뗀 특약 이름에서


def defined_starts(notes: Sequence[str]) -> tuple[tuple[str, int], ...]:
    """풀이 문단들이 정한 (보장개시일 이름, 계약일부터의 날수). 한 이름에 날수가 둘 이상이면 넣지 않는다."""
    found: dict[str, set[int]] = {}
    for note in notes:
        for m in _START.finditer(note or ""):
            found.setdefault(m.group("name"), set()).add(table_rules._days(int(m.group("n")), m.group("unit")))
    return tuple(sorted((name, next(iter(days))) for name, days in found.items() if len(days) == 1))


def with_starts(pieces: Sequence[PieceView], layout: Any) -> list[PieceView]:
    """추출 단위마다 그 풀이 문단이 정한 보장개시일을 붙인다. 정한 것이 없는 추출 단위는 빈 튜플이다(그 특약에는 면책이 없다)."""
    if getattr(layout, "accident_notes", False):
        return miraeasset.attach(pieces)        # 미래에셋생명: 날수를 정하는 문장이 다르고 재해 예외 문장도 읽는다
    if getattr(layout, "start_names", False):         # 신한라이프는 적는 형식이 달라 규칙이 따로다
        return [replace(p, starts=shinhanlife.defined_starts(p.notes), shinhan=True) for p in pieces]
    if not getattr(layout, "note_starts", False):
        return list(pieces)
    return [replace(p, starts=defined_starts(p.notes)) for p in pieces]


def with_renewal(pieces: Sequence[PieceView], layout: Any, renewed: bool) -> list[PieceView]:
    """이름에 갱신형과 비갱신형이 함께 든 특약의 갱신 여부를 붙인다. renewed는 종형의 갱신유형이 갱신인가."""
    if getattr(layout, "kind", None) is None:
        return list(pieces)
    out = []
    for p in pieces:
        if not all(_BOTH.search(re.sub(r"\s", "", n)) for n in (p.names or (p.title,))):
            out.append(p)
        elif "갱신형" in p.segment:
            out.append(replace(p, renewal="비갱신형" not in p.segment))
        else:
            out.append(replace(p, renewal=renewed))
    return out
