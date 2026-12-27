"""면책 날수의 근거가 요약서가 아닌 문서의 특약별 안내에만 있는 특약(대상 설정의 면책안내).

KB손해보험 3.N.5 간편건강보험은 재진단암 계열 특약의 90일 면책기간을 요약서에 적지 않고 사업방법서의 특약별 안내에만 적는다. 판독 값의
면책근거쪽은 요약서의 쪽만 적는 칸이라 비어 있고, 기계 검사는 요약서에서 그 날수를 찾지 못한다. 대상 설정의 상품 항목에 문서와 쪽을 적어 두면
교차 검증(scripts/compare_readers.py --targets --docs)과 적재(scripts/load_reader_product.py)가 같은 함수로 그 쪽을 읽어 추출 단위에
날수를 붙이고(PieceView.guide_days), 기계 검사가 판독 값의 날수와 대조한다.

    "면책안내": {"문서": "사업방법서", "쪽": [12, 13], "근거": "…",
               "특약명짝": [{"요약서특약명": "…", "안내특약명": "…", "근거": "…"}]}

- 읽는 규칙은 요약서의 특약별 안내와 같다(tables.guide_waits). 안내 제목의 특약명과 추출 단위의 특약명이 빈칸을 빼고 같을 때만 짝짓는다.
- 특약명짝은 두 문서가 한 특약의 이름을 어순만 다르게 적은 경우에만 쓴다. 이름의 글자 구성이 다르면 오류로 멈춘다.
- 날수가 다른 값은 그대로 기계 검사에 걸린다. 문서가 없거나 안내를 읽지 못하면 날수를 붙이지 않고 주의를 남긴다.
- 원문 글자는 남기지 않는다. 문서는 로컬의 공시 수집 결과 폴더에서 그때마다 읽는다.
"""
from __future__ import annotations

import re
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping, Sequence

from . import tables
from .reader_rows import PieceView

KEY = "면책안내"


def _flat(name: str) -> str:
    return re.sub(r"\s", "", name)


def _letters(name: str) -> list[str]:
    """이름의 글자 구성(빈칸과 쉼표를 뺀 글자를 정렬한 것). 어순만 다른 이름은 같다."""
    return sorted(re.sub(r"[\s,]", "", name))


def read(product: Mapping[str, Any], index: Sequence[Mapping[str, Any]], codes: Sequence[str], docs: Path,
         pieces: Sequence[PieceView], layout: Any) -> tuple[dict[str, int], list[str]]:
    """({추출 단위의 특약명(빈칸 뗀 글): 면책 날수}, 주의). product는 대상 설정의 상품 항목, codes는 그 요약서를 쓰는 공시상품코드들이다.

    상품에 면책안내가 없으면 빈 결과다. 안내 형식을 읽지 않는 표 형식(Layout.wait_notes가 꺼짐)의 회사에 적혀 있으면 ValueError다."""
    setting = product.get(KEY)
    if not setting:
        return {}, []
    if not getattr(layout, "wait_notes", False):
        raise ValueError(f"{KEY}는 특약별 안내를 읽는 표 형식(Layout.wait_notes)의 회사에만 적습니다")
    known = {_flat(n) for p in pieces for n in (p.names or (p.title,))}
    pairs = {}
    for x in setting.get("특약명짝") or []:
        ours, theirs = _flat(x["요약서특약명"]), _flat(x["안내특약명"])
        if ours not in known:
            raise ValueError(f"{KEY}의 요약서특약명 '{x['요약서특약명']}'이(가) 요약서 추출 단위에 없음")
        if _letters(ours) != _letters(theirs):
            raise ValueError(f"{KEY}의 특약명짝은 어순만 다른 이름이어야 함: '{x['요약서특약명']}', '{x['안내특약명']}'")
        pairs[ours] = theirs
    kind, head = setting["문서"], ", ".join(codes)
    entry = next((e for e in index if e.get("상품코드") in codes and e.get("문서") == kind), None)
    pdf = docs / f"{entry['저장이름']}.pdf" if entry else None
    if pdf is None or not pdf.exists():
        return {}, [f"{head}: {KEY}의 {kind}가 공시 수집 결과에 없어 그 안내를 근거로 쓰지 않음"]
    # 안내가 쪽을 넘어 이어질 수 있어 다음 쪽까지 읽는다(그 쪽에서 시작하는 안내는 쓰지 않는다)
    texts = tables.page_subset(pdf, {n for page in setting["쪽"] for n in (page, page + 1)})
    found: dict[str, set[int]] = {}
    for page in setting["쪽"]:
        for name, days in tables.guide_waits(texts.get(page) or "", texts.get(page + 1) or ""):
            found.setdefault(name, set()).add(days)
    out = {}
    for name in sorted(known):
        days = found.get(pairs.get(name, name), set())
        if len(days) == 1:                      # 한 특약의 안내가 둘이고 날수가 다르면 쓰지 않는다
            out[name] = next(iter(days))
    missing = sorted(set(pairs) - set(out))
    return out, [f"{head}: {KEY}({kind} {', '.join(map(str, setting['쪽']))}쪽)에서 면책 날수를 읽은 특약 {len(out)}개",
                 *(f"{head}: {KEY}에서 '{n}'의 날수를 읽지 못함" for n in missing)]


def attach(pieces: Sequence[PieceView], waits: Mapping[str, int]) -> list[PieceView]:
    """특약 이름이 모두 waits에 있고 날수가 하나인 추출 단위에 그 날수를 붙인다. 나머지는 그대로다."""
    out = []
    for p in pieces:
        days = {waits.get(_flat(n), 0) for n in (p.names or (p.title,))}
        out.append(replace(p, guide_days=next(iter(days))) if len(days) == 1 and days != {0} else p)
    return out
