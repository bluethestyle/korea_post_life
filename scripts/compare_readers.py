"""초기 적재의 두 판독 파일을 묶음의 조각과 맞춰 견주고, 기계 검사를 돌리고, 커밋할 수 있는 값 파일을 쓴다.

두 판독(예: sonnet, opus)이 묶음 하나(scripts/split_pieces.py의 결과)를 따로 읽어 낸 판독 파일(판독값/1)을 받는다.
칸마다 같음, 다름, 한쪽모름, 둘다모름을 세고, 어긋난 줄과 기계 검사(src/postlife/extract/reader_rows.py)에 걸린 줄을 낸다.

- 자동 판정 "확정": 두 판독의 꼴이 맞고, 견줄 칸이 모두 같고, 두 판독 모두 기계 검사의 문제와 표시가 없고, 같은 조각에서
  이름이 같은 세부보장이 서로 다른 값으로 갈리지 않고, 주의에 "세부보장여럿묶임"이나 "그밖"이 없고 행없음사유가 "그밖"이
  아닌 줄. 행없음끼리 사유와 면책일수, 보장개시일, 한도가 같은 줄도 확정(행을 만들지 않음)이다.
- 같은 조각에 이름이 같은 세부보장이 여럿이면 판독마다 줄의 "대상"이 모두 있고 서로 달라야 한다. 대상이 비었거나
  서로 같으면 판정필요다(급부명 "세부보장명(대상)"이 겹친다). 대상이 서로 다른 줄은 값이 달라도 갈림으로 세지 않는다.
- 그 밖은 "판정필요". 메인 세션이 원문 쪽을 보고 값 파일의 판정 칸을 채운다: 확정(두 값이 같을 때), 판독 이름(그 판독의 값),
  수정(판정값 칸에 고친 값), 검토 대기.

묶음에 읽을종이 있으면(삼성생명처럼 한 급부 표 안에 종별 값이 함께 있는 요약서) 지급사유와 지급금액에서 다른 종의 토막을
뗀 글자로 기계 검사를 돌린다(bundle_pieces).

값 파일(--out, JSONL)은 data/crosscheck/에 둘 꼴이다. 줄마다 번호, 쪽, 특약명, 급부명, 조각지문, 두 판독의 값, 칸별 일치,
기계 검사, 자동판정, 판정, 판정값. 판독 값은 구조(숫자, 낱말, 허용값)만 담고 원문 구절과 판독자가 쓴 모름 이유는 싣지 않는다.
조각지문은 --pieces로 준 조각 파일(scripts/dump_tables.py, dump_blocks.py의 결과. 묶음을 나누기 전의 원래 조각)에서
reader_rows.cover_fingerprint로 만든다. 적재(scripts/load_reader_product.py)가 받은 요약서에서 다시 만든 조각과 맞춰 보는 값이라
묶음(읽을 종의 토막만 남긴 글자)으로 만들면 안 된다. 묶음의 번호가 조각 파일에 없거나 세부보장명이 다르면 값 파일을 쓰지 않는다.
--pieces가 없으면 조각지문 칸을 쓰지 않는다(적재에서 모든 줄이 "조각 지문이 다름"으로 빠진다).

  python scripts/compare_readers.py 묶음.json --a 묶음.sonnet.json --b 묶음.opus.json --out 값.jsonl [--report 견줌.json] [--page-text 쪽글자.json]
  python scripts/compare_readers.py 묶음폴더/6AFLT_B*.json --answers 판독폴더 --readers sonnet opus --pieces 조각.json --out 값.jsonl
    (--answers 폴더에서는 묶음마다 <묶음>.<판독자>.json을 찾는다)
  python scripts/compare_readers.py 묶음.json --check 묶음.sonnet.json     # 판독 파일 하나의 꼴만 본다

이월(--carry). 공시 문서가 같은 상품 이름으로 교체되면 쪽과 추출 단위 순번이 밀려 조각지문이 모두 달라진다. 내용이 같은
세부보장은 다시 추출하지 않고 이전 값 파일의 검증 결과를 새 번호로 옮긴다(carry). 옮기는 조건은 다음과 같고, 하나라도 맞지
않으면 옮기지 않고 다시 추출할 번호로 낸다.
- 이전 값 파일의 조각지문이 이전 추출 단위(--carry-pieces)와 같다.
- 쪽을 뺀 조각지문(이름, 지급사유, 지급금액, 적용범위, 특약 머리, 주석)이 새 추출 단위에 있고, 같은 지문의 건수가 두 문서에서 같다.
- 같은 특약 안에 이름이 같은 세부보장이 있으면 그 모두가 옮길 수 있고 건수가 같다.
- 판정이 끝난 값은 기계 검사 결과가 이전 쪽 글자와 새 쪽 글자에서 같다(면책 날수를 면책근거쪽에서 찾는 행 때문).
바꾸는 항목은 번호, 쪽, 조각지문, 면책근거쪽, 요약서를 가리키는 지급단위근거의 쪽뿐이고, 옮긴 행에는 이월({"번호", "쪽"}: 이전
문서의 값)을 적는다. 판정사유의 글은 고치지 않으므로 쪽 번호가 적혀 있으면 화면에 낸다. 새로 추출한 배치를 함께 주면 그 결과와
옮긴 행을 번호순으로 합쳐 쓴다(같은 번호는 새 추출이 먼저다).
이전 값 파일의 모델 이름은 --readers로 준다(비우면 sonnet, opus). 그 이름의 항목이 아예 없는 행이 있으면 옮기지 않고 멈춘다(missing_values). 한 모델의 값만 빈 행은 그대로 옮긴다.
요약서가 아닌 문서의 안내(대상 설정의 면책안내)가 근거인 면책 날수는 이월할 때 대조하지 않고, 적재의 기계 검사가 새 문서의 안내와 대조한다.
세부보장 표 밖의 쪽에 새로 생긴 면책과 감액은 알아채지 못한다. 이월의 한계는 docs/developer.md에 있다.

  python scripts/compare_readers.py --carry <이전 값 파일> --carry-pieces <이전 추출 단위.json> --carry-pages <이전 쪽 글자.json> \\
      --pieces <새 추출 단위.json> --page-text <새 쪽 글자.json> --out <새 값 파일> --carry-report <이월 결과.json>
  python scripts/compare_readers.py <배치 폴더>/6AFLT_B*.json --answers <추출 결과 폴더> --readers sonnet opus --carry … (위와 같음)
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
from dataclasses import replace
from pathlib import Path
from typing import Any, Mapping, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables, wait_guide  # noqa: E402
from postlife.extract import blocks, dongyang, hanwhafire, heungkukfire, heungkuklife, lotteins, metlife, nhlife  # noqa: E402

MISSING = "판독 없음"
WAITING = "검토 대기"           # 판정이 끝나지 않은 행의 판정 값(비어 있는 것과 같이 다룬다)


def _load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def layout_of(data: Any) -> Any:
    """추출 단위 파일의 출처에 적힌 표 형식(꼴). 적혀 있지 않거나(삼성화재) 모르는 이름(생명보험사)이면 None."""
    return tables.LAYOUTS.get((data.get("출처") or {}).get("꼴"))


def page_texts_of(data: Any, pages: Mapping[int, str], targets: Mapping[str, Any] | None = None,
                  docs: Path | None = None) -> dict[int, str]:
    """기계 검사에 줄 쪽 글자. 추출 단위 파일의 출처에 적힌 형식(꼴)이 표 밖의 면책 각주를 따로 읽는 회사(tables.Layout.wait_notes.
    KB손해보험)면 그 날수를 줄로 붙인다. 적재(load_reader_product.py)와 같은 글자다. 다른 회사는 받은 그대로다.
    면책 날수를 특약별 면책기간 표에도 적는 회사(tables.Layout.wait_marks. NH농협손해보험)는 docs의 요약서 PDF에서 그 표를 읽는다.
    targets와 docs를 주지 않으면 급부 표 아래 풀이만 붙이고, 표에만 날수가 있는 행은 기계 검사에 걸린다(그 행의 면책일수를 0으로 적은
    판독은 표시되지 않는다)."""
    layout = layout_of(data)
    if getattr(layout, "wait_marks", False):
        pdf = docs / f"{data['출처']['문서']}.pdf" if targets and docs else None
        product = product_of(data, targets, docs)[0] if targets and docs else {}
        return tables.with_wait_marks(pdf, pages, RR.load_pieces(data), layout, tables.wait_pairs(product))
    names = [n for p in data["조각"] for n in (p.get("특약명들") or (p["특별약관"],))]
    if getattr(layout, "start_lists", False) and targets and docs:      # 흥국화재: 급부 표와 면책 문단의 이름 짝(대상 설정의 면책문단특약명짝)
        return heungkukfire.with_pairs(pages, layout, product_of(data, targets, docs)[0], names)
    if getattr(layout, "column_lists", False):       # 셀에 없는 면책 날수를 지급제한 절의 특약 목록에서 읽는다(롯데손해보험. docs의 PDF가 있어야 한다)
        return lotteins.with_start_lists(docs / f"{data['출처']['문서']}.pdf" if targets and docs else None, pages, names, layout)
    if getattr(layout, "form_names", False):         # 급부 표 밖의 면책과 감액 표를 읽는다(한화손해보험. docs의 PDF가 있어야 한다)
        return hanwhafire.with_guides(docs / f"{data['출처']['문서']}.pdf" if targets and docs else None, pages, RR.load_pieces(data), layout)
    return tables.with_wait_notes(pages, names, layout)


def life_layout_of(data: Any) -> blocks.LifeLayout | None:
    """추출 단위 파일의 출처에 적힌 형식(꼴)이 특약별 작은 표 형식이면 그 설정. 면책 날수를 풀이 문단이 정하는 회사(NH농협생명)의 기계 검사에
    쓴다(nhlife.with_starts. 적재와 같은 함수). 다른 회사의 추출 단위는 이 설정이 있어도 바뀌지 않는다."""
    return blocks.LAYOUTS.get((data.get("출처") or {}).get("꼴"))


def with_layout(pieces: Sequence[RR.PieceView], layout: Any, pages: Mapping[int, str] | None = None) -> list[RR.PieceView]:
    """기계 검사 전에 추출 단위에 회사 형식의 기준을 붙인다: 내용 칸 하나인 표(reader_rows.for_layout. DB손해보험), 풀이 문단이 정한 면책 날수
    (nhlife.with_starts. NH농협생명), 풀이 문단이 정한 면책 날수와 감액(dongyang.attach. 동양생명), 풀이 문단의 면책 날수와 기준 줄의 금액
    (metlife.with_rules. 메트라이프생명. 흥국생명은 heungkuklife.with_rules), 특약 이름을 늘어놓은 문단의 면책 날수와 감액 목록(heungkukfire.with_rules.
    흥국화재), 셀과 지급제한 절의 면책 날수와 감액, 한도 표기(lotteins.with_rules. 롯데손해보험), 셀과 급부 표 밖의 표에 적힌 면책 날수와 감액
    (hanwhafire.with_rules. 한화손해보험). 다른 형식은 그대로다. 적재(load_reader_product.build)와 같은 함수, 같은 차례다."""
    pieces = nhlife.with_starts(RR.for_layout(pieces, layout, pages), layout)
    pieces = heungkuklife.with_rules(metlife.with_rules(dongyang.attach(pieces, layout), layout), layout)
    return hanwhafire.with_rules(lotteins.with_rules(heungkukfire.with_rules(pieces, layout, pages), layout), layout, pages)


def product_of(data: Any, targets: Mapping[str, Any], docs: Path) -> tuple[Mapping[str, Any], list[dict[str, Any]], list[str]]:
    """추출 단위의 출처 문서를 docs의 공시 수집 결과(index.json)에서 찾아 정한 (대상 설정의 상품 항목, 수집 결과, 그 문서의 공시상품코드들).
    찾지 못하면 ValueError."""
    index = _load(docs / "index.json")
    source = data.get("출처") or {}
    summary = next((e for e in index if e.get("문서") == "상품요약서" and e.get("저장이름") == source.get("문서")), None)
    if summary is None:
        raise ValueError(f"추출 단위의 출처 문서({source.get('문서')})가 공시 수집 결과의 상품요약서에 없음")
    codes = [e["상품코드"] for e in index if e.get("해시") == summary.get("해시") and e.get("문서") == "상품요약서"]
    product = next((p for p in targets["상품"] if any(v["공시상품코드"] in codes for v in p["종형"])), None)
    if product is None:
        raise ValueError(f"대상 설정에 공시상품코드 {', '.join(codes)}의 상품이 없음")
    return product, index, codes


def guide_waits_of(data: Any, targets: Mapping[str, Any], docs: Path) -> tuple[dict[str, int], list[str]]:
    """대상 설정의 면책안내(요약서가 아닌 문서의 특약별 안내)에서 읽은 (특약명 → 면책 날수, 주의). 적재와 같은 함수(wait_guide.read)로 읽는다.
    추출 단위의 출처 문서로 상품을 정한다(product_of). 찾지 못하면 ValueError."""
    product, index, codes = product_of(data, targets, docs)
    return wait_guide.read(product, index, codes, docs, RR.load_pieces(data), tables.LAYOUTS.get((data.get("출처") or {}).get("꼴")))


def bundle_pieces(bundle: Mapping[str, Any], layout: blocks.LifeLayout | None = None) -> list[RR.PieceView]:
    """묶음의 조각. 묶음에 읽을종이 있으면(한 급부 표 안에 종별 값이 함께 있는 요약서) 세부보장의 지급사유와 지급금액에서
    다른 종의 토막을 뗀 조각으로 견주고 검사한다(reader_rows.for_kind. 급부 적재가 행을 만들 때와 같은 글자). 묶음에는 이미
    그 종의 줄만 있다. layout은 추출 단위 파일의 형식(life_layout_of)이고, 종마다 추출 단위가 따로인 형식(NH농협생명)인지만 본다."""
    pieces = RR.load_pieces(bundle)
    if bundle.get("읽을종"):
        pieces, _, _ = RR.for_kind(pieces, bundle["읽을종"], getattr(layout, "kind", None) is not None)
    return pieces


def piece_prints(data: Mapping[str, Any]) -> dict[str, tuple[str, str]]:
    """조각 파일(원래 조각)의 번호마다 (세부보장명, 조각지문)."""
    return {n: (c.name, RR.cover_fingerprint(p, c)) for n, (p, c) in RR.covers_by_number(RR.load_pieces(data)).items()}


def print_problems(bundle: Mapping[str, Any], prints: Mapping[str, tuple[str, str]]) -> list[str]:
    """묶음의 번호가 조각 파일에 없거나 세부보장명이 다른 줄. 다른 문서나 다른 버전으로 만든 조각 파일이면 걸린다."""
    out = []
    for p in RR.load_pieces(bundle):
        for c in p.covers:
            if c.number not in prints:
                out.append(f"{c.number}: 조각 파일에 없는 번호")
            elif prints[c.number][0] != c.name:
                out.append(f"{c.number}: 조각 파일의 세부보장명이 묶음과 다름")
    return out


def compare_bundle(bundle: Mapping[str, Any], answers: Mapping[str, Any], names: Sequence[str],
                   pages: Mapping[int, str] | None = None,
                   prints: Mapping[str, tuple[str, str]] | None = None,
                   waits: Mapping[str, int] | None = None, layout: Any = None) -> dict[str, Any]:
    """묶음 하나와 판독 둘({판독 이름: 판독 파일 내용})을 견준다. pages는 {쪽: 쪽 글자}(면책근거쪽 확인용).
    prints는 조각 파일의 {번호: (세부보장명, 조각지문)}(piece_prints). 주면 줄마다 조각지문을 적는다.
    waits는 요약서가 아닌 문서의 특약별 안내에서 읽은 {특약명: 면책 날수}(guide_waits_of).
    layout은 추출 단위를 만든 형식(layout_of나 life_layout_of). 내용 칸 하나인 표(DB손해보험)와 풀이 문단이 면책 날수를 정하는 회사(NH농협생명)면
    적재와 같은 기준으로 검사한다(with_layout)."""
    a_name, b_name = names
    pieces = with_layout(wait_guide.attach(bundle_pieces(bundle, layout), waits or {}), layout, pages)
    found = RR.covers_by_number(pieces)
    order = [c.number for p in pieces for c in p.covers]
    parsed, errors = {}, {}
    for name in names:
        values, problems = RR.parse_readings(answers[name])
        extra = sorted(set(values) - set(found), key=RR._order)
        if extra:
            problems.append(f"묶음에 없는 번호: {', '.join(extra[:10])}{' …' if len(extra) > 10 else ''}")
            values = {k: v for k, v in values.items() if k in found}
        absent = [n for n in order if n not in values]
        if absent:
            problems.append(f"판독이 없는 번호 {len(absent)}개: {', '.join(absent[:10])}{' …' if len(absent) > 10 else ''}")
        parsed[name], errors[name] = values, problems
    a, b = parsed[a_name], parsed[b_name]
    states = RR.compare(a, b, order)
    splits = {name: RR.same_name_splits(pieces, parsed[name]) for name in names}
    split_numbers = {n for s in splits.values() for nums in s.values() for n in nums}
    unlabeled = {name: RR.same_name_unlabeled(pieces, parsed[name]) for name in names}
    unlabeled_numbers = {n for s in unlabeled.values() for nums in s.values() for n in nums}
    grouped = {c.number for p in pieces for g in RR.same_name_groups(p) for c in g}
    lines = []
    for n in order:
        piece, cover = found[n]
        checks = {}
        for name in names:
            v = parsed[name].get(n)
            problems, marks = RR.machine_checks(cover, v, piece, pages) if v else ([MISSING], [])
            if v and v.get("대상") and n not in grouped:
                problems.append("대상: 이름이 같은 줄이 없는데 대상이 있음")
            checks[name] = {"문제": problems, "표시": marks}
        same = RR.agreed(states[n]) and n in a and n in b
        clean = all(not checks[x]["문제"] and not checks[x]["표시"] for x in names)
        odd = any(RR.needs_review(parsed[x].get(n)) for x in names)
        loose = n in split_numbers or n in unlabeled_numbers
        auto = RR.CONFIRMED if same and clean and not odd and not loose else RR.NEEDS_JUDGE
        lines.append({
            "번호": n, "쪽": cover.page, "특약명": piece.title, "급부명": cover.name,
            **({"형": piece.segment} if piece.segment else {}),
            **({"조각지문": prints[n][1]} if prints is not None else {}),
            a_name: RR.stored_value(a[n]) if n in a else None,
            b_name: RR.stored_value(b[n]) if n in b else None,
            "일치": states[n],
            "기계검사": checks,
            "이름같은줄갈림": n in split_numbers,
            "대상확인필요": n in unlabeled_numbers,
            "자동판정": auto,
            "판정": RR.CONFIRMED if auto == RR.CONFIRMED else "",
            "판정값": None,
        })
    return {"묶음": bundle.get("묶음"), "판독": list(names), "형식 문제": errors, "이름같은줄갈림": splits,
            "대상확인필요": unlabeled, "줄": lines}


def check_file(bundle: Mapping[str, Any], answer: Any) -> list[str]:
    """판독 파일 하나의 꼴 문제, 빠지거나 남는 번호, 이름이 같은 줄의 대상.

    기계 검사는 돌리지 않는다(판독자가 값을 검사에 맞추지 않게). 대상은 조각의 이름만 보고 정해지는 꼴이라 여기서 본다.
    """
    pieces = bundle_pieces(bundle)
    order = [c.number for piece in pieces for c in piece.covers]
    values, problems = RR.parse_readings(answer)
    grouped = {c.number for p in pieces for g in RR.same_name_groups(p) for c in g}
    for n in order:
        v = values.get(n)
        if v and v.get("대상") and n not in grouped:
            problems.append(f"{n}: 이름이 같은 줄이 없는데 대상이 있음")
    for key, nums in RR.same_name_unlabeled(pieces, values).items():
        problems.append(f"{key.split('/', 1)[0]}: 이름이 같은 줄({', '.join(nums)})의 대상이 비었거나 서로 같음")
    if isinstance(answer, Mapping) and answer.get("묶음") != bundle.get("묶음"):
        problems.append(f"묶음 이름이 다름: {answer.get('묶음')!r}")
    absent = [n for n in order if n not in values]
    extra = sorted(set(values) - set(order), key=RR._order)
    if absent:
        problems.append(f"판독이 없는 번호 {len(absent)}개: {', '.join(absent)}")
    if extra:
        problems.append(f"묶음에 없는 번호: {', '.join(extra)}")
    return problems


# 옮기지 않은 사유
NO_OLD_PIECE = "이전 추출 단위와 조각지문이 다름"
GONE = "새 추출 단위에 없음(없어졌거나 내용이 달라짐)"
COUNT = "같은 내용의 건수가 두 문서에서 다름"
SAME_NAME = "이름이 같은 세부보장 가운데 옮기지 못하는 것이 있음"
OTHER_DOC = "지급단위근거가 다른 문서를 가리킴"
NO_PAGE = "근거 쪽을 새 문서에서 찾지 못함"
CHECKS = "기계 검사 결과가 이전 문서와 다름"


class MissingValues(ValueError):
    """이전 값 파일에 지정한 두 모델 이름의 값이 없는 행이 있음."""


def missing_values(lines: Sequence[Mapping[str, Any]], names: Sequence[str]) -> dict[str, list[str]]:
    """이전 값 파일에서 두 모델 이름의 항목이 없는 행. {번호: 항목이 없는 모델 이름들}.

    이름의 항목 자체가 없는 행만 넣는다(모델 이름이 파일과 다르다). 항목은 있고 값이 비어 있는 행(한 모델의 추출 결과가 없어
    다른 모델의 값이나 수정 값으로 판정한 행, 판정이 아직 빈 행)은 넣지 않는다. 그런 행은 있는 값만 쪽을 옮기고 그대로 옮긴다."""
    out = {}
    for line in lines:
        absent = [x for x in names if x not in line]
        if absent:
            out[line["번호"]] = absent
    return out


def matching_page(page: int, old: Mapping[int, str], new: Mapping[int, str]) -> int | None:
    """이전 문서의 쪽과 같은 글이 가장 많은 새 문서의 쪽. 겹치는 줄 수가 같으면 쪽 번호가 가까운 쪽. 이전 쪽의 줄 절반이 겹치지
    않으면 None(쪽이 없어졌거나 크게 바뀜)."""
    def rows(text: str) -> collections.Counter[str]:
        return collections.Counter(x for x in (RR._squash(line) for line in text.split("\n")) if len(x) > 3)
    want = rows(old.get(page) or "")
    if not want:
        return None
    score, _, best = max((sum((want & rows(text)).values()), -abs(n - page), n) for n, text in new.items())
    return best if score * 2 >= sum(want.values()) else None


def carry(lines: Sequence[Mapping[str, Any]], old: Sequence[RR.PieceView], new: Sequence[RR.PieceView],
          old_pages: Mapping[int, str], new_pages: Mapping[int, str], names: Sequence[str]) -> dict[str, Any]:
    """이전 값 파일의 줄을 새 추출 단위의 번호로 옮긴다. 조건은 파일 머리의 "이월".

    돌려주는 값: 줄(옮긴 행. 새 번호순), 옮기지 않음({이전 번호: 사유}), 추출할 번호(새 추출 단위에 있는데 옮긴 행이 없는 번호.
    이전 값 파일에 든 형의 추출 단위만 보고, 이전 문서에 내용이 같은 행이 있는데 값 파일에 없던 번호는 넣지 않는다).
    두 모델 이름(names)의 값이 없는 행이 있으면 MissingValues(값이 없으면 쪽을 옮기지 못하고 기계 검사도 하지 못한다)."""
    absent = missing_values(lines, names)
    if absent:
        shown = [f"{n}({', '.join(absent[n])})" for n in sorted(absent, key=RR._order)[:20]]
        raise MissingValues(f"이전 값 파일에 모델 {', '.join(names)}의 값이 없는 행 {len(absent)}개: {', '.join(shown)}"
                            f"{' …' if len(absent) > 20 else ''}. --readers가 이전 값 파일의 모델 이름과 같은지 확인하세요")
    was, now = RR.covers_by_number(old), RR.covers_by_number(new)

    def keys(found: Mapping[str, tuple[RR.PieceView, RR.CoverView]]) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for n, (p, c) in found.items():
            out.setdefault(RR.cover_fingerprint(p, replace(c, page=0)), []).append(n)
        return out

    old_keys, new_keys = keys(was), keys(now)
    to_new = {o: n for k, nums in old_keys.items() if len(new_keys.get(k, ())) == len(nums) for o, n in zip(nums, new_keys[k])}
    dropped: dict[str, str] = {}
    for line in lines:
        n = line["번호"]
        if n not in was or RR.cover_fingerprint(*was[n]) != line.get("조각지문"):
            dropped[n] = NO_OLD_PIECE
        elif n not in to_new:
            k = RR.cover_fingerprint(was[n][0], replace(was[n][1], page=0))
            dropped[n] = COUNT if k in new_keys else GONE
    old_groups = {c.number: {x.number for x in g} for p in old for g in RR.same_name_groups(p) for c in g}
    new_groups = {c.number: {x.number for x in g} for p in new for g in RR.same_name_groups(p) for c in g}
    values = RR.final_readings(lines, *names)
    moved_page: dict[int, int | None] = {}

    def page_of(page: int) -> int | None:
        if page not in moved_page:
            moved_page[page] = matching_page(page, old_pages, new_pages)
        return moved_page[page]

    def moved_value(v: Mapping[str, Any], at: tuple[int, int]) -> tuple[dict[str, Any], str | None]:
        """판독 값 하나의 쪽들을 새 문서의 쪽으로. (값, 옮기지 못한 사유)."""
        out, why = dict(v), None
        if out.get("쪽") is not None:
            out["쪽"] = at[1] if out["쪽"] == at[0] else page_of(out["쪽"])
            why = why or (NO_PAGE if out["쪽"] is None else None)
        if out.get("면책근거쪽") is not None:
            out["면책근거쪽"] = page_of(out["면책근거쪽"])
            why = why or (NO_PAGE if out["면책근거쪽"] is None else None)
        basis = out.get("지급단위근거")
        if basis:
            if basis["문서"] != "상품요약서":
                return out, OTHER_DOC
            out["지급단위근거"] = {**basis, "쪽": page_of(basis["쪽"])}
            why = why or (NO_PAGE if out["지급단위근거"]["쪽"] is None else None)
        return out, why

    kept: dict[str, dict[str, Any]] = {}
    for line in lines:
        n = line["번호"]
        if n in dropped:
            continue
        target = to_new[n]
        if {to_new.get(x) for x in old_groups.get(n, ())} != new_groups.get(target, set()):
            dropped[n] = SAME_NAME
            continue
        (old_piece, old_cover), (piece, cover) = was[n], now[target]
        out = {**line, "번호": target, "쪽": cover.page, "조각지문": RR.cover_fingerprint(piece, cover)}
        why = None
        for name in (*names, "판정값"):
            if isinstance(line.get(name), Mapping):
                out[name], problem = moved_value(line[name], (old_cover.page, cover.page))
                why = why or problem
        if not why and n in values:
            new_value = RR.final_readings([out], *names)[target]
            if RR.machine_checks(old_cover, values[n], old_piece, old_pages) != \
                    _repaged(RR.machine_checks(cover, new_value, piece, new_pages), new_value, values[n]):
                why = CHECKS
        if why:
            dropped[n] = why
            continue
        out["이월"] = {"번호": n, "쪽": line["쪽"]}
        kept[target] = out
    # 이름이 같은 세부보장은 모두 옮기거나 모두 다시 추출한다
    for n in [x for x in old_groups if x not in dropped and to_new.get(x) in kept]:
        if any(x in dropped for x in old_groups[n]):
            dropped[n] = SAME_NAME
            del kept[to_new[n]]
    segments = {was[line["번호"]][0].segment for line in lines if line["번호"] in was}
    had = {line["번호"] for line in lines}
    never_read = {to_new[o] for o in to_new if o not in had}
    need = [n for n, (p, _) in now.items() if p.segment in segments and n not in kept and n not in never_read]
    return {"줄": [kept[n] for n in sorted(kept, key=RR._order)],
            "옮기지 않음": {n: dropped[n] for n in sorted(dropped, key=RR._order)}, "추출할 번호": sorted(need, key=RR._order)}


def _repaged(found: tuple[list[str], list[str]], new: Mapping[str, Any], old: Mapping[str, Any]) -> tuple[list[str], list[str]]:
    """기계 검사 문구에 적힌 면책근거쪽을 이전 쪽으로 바꾼다(쪽 번호만 다른 같은 문제를 다르다고 보지 않게)."""
    a, b = new.get("면책근거쪽"), old.get("면책근거쪽")
    if a is None or a == b:
        return found
    return tuple([re.sub(rf"(?<!\d){a}쪽", f"{b}쪽", x) for x in part] for part in found)  # type: ignore[return-value]


def summary(results: Sequence[Mapping[str, Any]]) -> str:
    lines = [x for r in results for x in r["줄"]]
    names = results[0]["판독"] if results else ["A", "B"]
    out = [f"묶음 {len(results)}, 세부보장 {len(lines)}"]
    by_field: dict[str, collections.Counter[str]] = collections.defaultdict(collections.Counter)
    for x in lines:
        for field, state in x["일치"].items():
            by_field[field][state] += 1
    out.append("\n칸별 일치 (같음 / 다름 / 한쪽모름 / 둘다모름)")
    for field in RR.FIELDS:
        c = by_field.get(field)
        if c:
            out.append(f"- {field}: {c[RR.SAME]} / {c[RR.DIFF]} / {c[RR.ONE_UNKNOWN]} / {c[RR.BOTH_UNKNOWN]}")
    auto = collections.Counter(x["자동판정"] for x in lines)
    forms = collections.Counter((x[names[0]] or {}).get("꼴") for x in lines if x["자동판정"] == RR.CONFIRMED)
    out.append(f"\n자동판정: 확정 {auto[RR.CONFIRMED]} (꼴별 {dict(forms)}), 판정필요 {auto[RR.NEEDS_JUDGE]}")
    for r in results:
        for name, problems in r["형식 문제"].items():
            for p in problems:
                out.append(f"- 형식 문제 {r['묶음']} {name}: {p}")
    differ = [x for x in lines if x["자동판정"] != RR.CONFIRMED]
    if differ:
        out.append("\n판정이 필요한 줄")
        for x in differ:
            absent = [name for name in names if x[name] is None]
            fields = [f"{', '.join(absent)} 판독 없음"] if absent else \
                [f for f, s in x["일치"].items() if s not in (RR.SAME, RR.BOTH_UNKNOWN)]
            both = [] if absent else [f for f, s in x["일치"].items() if s == RR.BOTH_UNKNOWN]
            checks = [f"{name} {p}" for name in names for p in x["기계검사"][name]["문제"] + x["기계검사"][name]["표시"]]
            tail = checks + (["이름 같은 줄이 갈림"] if x["이름같은줄갈림"] else []) \
                + (["이름 같은 줄의 대상이 비었거나 같음"] if x.get("대상확인필요") else [])
            out.append(f"- {x['번호']} ({x['쪽']}쪽) {x['급부명'][:40]} | 다른 칸: {', '.join(fields) or '없음'}"
                       + (f" | {RR.BOTH_UNKNOWN}: {', '.join(both)}" if both else "")
                       + (f" | 검사: {'; '.join(tail)}" if tail else ""))
    kinds = collections.Counter(p.split(":", 1)[0] for x in lines for name in names for p in x["기계검사"][name]["문제"])
    marks = collections.Counter(p.split(":", 1)[0].split(" (", 1)[0] for x in lines for name in names
                                for p in x["기계검사"][name]["표시"])
    if kinds or marks:
        out.append("\n기계 검사(두 판독을 합쳐 센 수)")
        out += [f"- 문제 {k}: {n}" for k, n in kinds.most_common()]
        out += [f"- 표시 {k}: {n}" for k, n in marks.most_common()]
    return "\n".join(out)


def _with_carried(args: argparse.Namespace, lines: list[dict[str, Any]], pages: Mapping[int, str]) -> list[dict[str, Any]]:
    """새로 추출한 줄에 이월한 줄을 합친다(번호순. 같은 번호는 새 추출이 먼저). 이월 결과를 화면과 --carry-report에 낸다."""
    before = [json.loads(x) for x in args.carry.read_text(encoding="utf-8").splitlines() if x.strip()]
    old = _load(args.carry_pieces)
    old_pages = page_texts_of(old, {int(k): v for k, v in _load(args.carry_pages).items()})
    new = _load(args.pieces)
    result = carry(before, with_layout(RR.load_pieces(old), layout_of(old) or life_layout_of(old), old_pages),
                   with_layout(RR.load_pieces(new), layout_of(new) or life_layout_of(new), pages), old_pages, pages,
                   args.readers or ["sonnet", "opus"])
    fresh = {x["번호"] for x in lines}
    moved = [x for x in result["줄"] if x["번호"] not in fresh]
    need = [n for n in result["추출할 번호"] if n not in fresh]
    print(f"이월: 이전 값 {len(before)}, 옮김 {len(moved)}, 옮기지 않음 {len(result['옮기지 않음'])}, 새로 추출한 줄 {len(fresh)}, "
          f"추출할 번호 {len(need)}")
    for n, why in result["옮기지 않음"].items():
        print(f"- 옮기지 않음 {n}: {why}")
    if need:
        print(f"- 추출할 번호: {' '.join(need)}")
    for x in moved:
        if re.search(r"\d+쪽", x.get("판정사유") or ""):
            print(f"- 판정사유에 이전 문서의 쪽 번호가 있음(손으로 확인): {x['번호']}")
    if args.carry_report:
        args.carry_report.parent.mkdir(parents=True, exist_ok=True)
        args.carry_report.write_text(json.dumps(
            {"이전 값": len(before), "옮김": {x["이월"]["번호"]: x["번호"] for x in moved}, "옮기지 않음": result["옮기지 않음"],
             "새로 추출한 번호": sorted(fresh, key=RR._order), "추출할 번호": need}, ensure_ascii=False, indent=1), encoding="utf-8")
    return sorted(lines + moved, key=lambda x: RR._order(x["번호"]))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("bundles", type=Path, nargs="*", help="split_pieces.py가 쓴 묶음 파일. --carry만 쓸 때는 비운다")
    p.add_argument("--a", type=Path, help="첫째 판독 파일(묶음이 하나일 때)")
    p.add_argument("--b", type=Path, help="둘째 판독 파일(묶음이 하나일 때)")
    p.add_argument("--answers", type=Path, help="판독 파일 폴더. 묶음마다 <묶음>.<판독자>.json을 찾는다")
    p.add_argument("--readers", nargs=2, default=None, help="두 판독의 이름. 비우면 판독 파일의 판독자 칸. "
                   "--carry에서는 이전 값 파일의 모델 이름이기도 하다(비우면 sonnet, opus)")
    p.add_argument("--page-text", type=Path, help="쪽별 글자 JSON({쪽: 글자}, tables.page_texts). 조각에 없는 면책 날수를 판독의 면책근거쪽에서 찾는다")
    p.add_argument("--pieces", type=Path, help="묶음을 만든 조각 파일(dump_tables.py, dump_blocks.py의 결과). 줄마다 조각지문을 적는다")
    p.add_argument("--targets", type=Path, help="대상 설정(data/targets/<회사>.json). 상품에 면책안내가 있으면 요약서가 아닌 문서의 특약별 안내를 "
                   "면책 날수의 근거로 읽는다(적재와 같은 근거). --docs, --pieces와 함께 준다")
    p.add_argument("--docs", type=Path, help="공시 수집 결과 폴더(index.json과 PDF). --targets와 함께 준다")
    p.add_argument("--out", type=Path, help="값 파일(JSONL). data/crosscheck/에 둘 꼴")
    p.add_argument("--report", type=Path, help="견줌 결과 전체(JSON). 원문을 싣지 않지만 리포 밖에 둔다")
    p.add_argument("--check", type=Path, help="판독 파일 하나의 꼴만 본다(판독자가 내기 전에 스스로 돌린다). 견주지 않는다")
    p.add_argument("--carry", type=Path, help="교체되기 전 문서의 값 파일(JSONL). 내용이 같은 세부보장의 검증 결과를 새 번호로 옮긴다. "
                   "한계: 세부보장 표 밖의 쪽(특약별 면책기간 표 등)에 새로 생기거나 바뀐 면책과 감액은 알아채지 못하므로, 그런 문서는 "
                   "이월 전에 두 문서의 쪽 글자 전체를 따로 비교한다. 이전에도 기계 검사 문제가 있던 확정 행은 검사 결과가 같으면 근거 쪽의 "
                   "값이 바뀌어도 옮겨질 수 있다. 기계검사 메시지와 판정사유의 글에는 이전 문서의 쪽 번호가 남는다")
    p.add_argument("--carry-pieces", type=Path, help="그 값 파일을 만든 이전 추출 단위 파일. --carry와 함께 준다")
    p.add_argument("--carry-pages", type=Path, help="이전 문서의 쪽별 글자 JSON. --carry와 함께 준다")
    p.add_argument("--carry-report", type=Path, help="옮긴 수, 옮기지 않은 번호와 사유, 추출할 번호(JSON). 원문을 싣지 않는다")
    args = p.parse_args(argv)
    if args.carry and not (args.carry_pieces and args.carry_pages and args.pieces and args.page_text):
        p.error("--carry에는 --carry-pieces, --carry-pages, --pieces, --page-text가 필요합니다")
    if args.carry and args.check:
        p.error("--carry와 --check는 함께 쓰지 않습니다")
    if bool(args.targets) != bool(args.docs) or (args.targets and not args.pieces):
        p.error("--targets와 --docs는 함께, --pieces와 같이 주세요")
    if not args.bundles and not args.carry:
        p.error("묶음 파일을 주세요")

    if args.check:
        if len(args.bundles) != 1:
            p.error("--check에는 묶음 하나를 주세요")
        problems = check_file(_load(args.bundles[0]), _load(args.check))
        print("\n".join(problems) if problems else "꼴 문제 없음")
        return 1 if problems else 0

    pages = {int(k): v for k, v in _load(args.page_text).items()} if args.page_text else None
    if pages is not None and args.pieces:
        try:
            pages = page_texts_of(_load(args.pieces), pages, _load(args.targets) if args.targets else None, args.docs)
        except ValueError as e:
            p.error(str(e))
        if not args.targets and getattr(layout_of(_load(args.pieces)), "column_lists", False):
            print("--targets와 --docs를 주지 않아 지급제한 절의 특약 목록을 읽지 않음(목록에만 날수가 있는 행은 기계 검사에 걸린다)")
        if not args.targets and any(getattr(t, "exact", False) for t in pages.values()):
            print("--targets와 --docs를 주지 않아 특약별 면책기간 표를 읽지 않음(표에만 날수가 있는 행은 기계 검사에 걸리고, "
                  "그 행의 면책일수를 0으로 적은 판독은 표시되지 않는다)")
    prints = piece_prints(_load(args.pieces)) if args.pieces else None
    data = _load(args.pieces) if args.pieces else {}
    layout = layout_of(data) or life_layout_of(data)
    waits: dict[str, int] = {}
    if args.targets:
        try:
            waits, notes = guide_waits_of(_load(args.pieces), _load(args.targets), args.docs)
        except ValueError as e:
            p.error(str(e))
        print("\n".join(notes))
    results = []
    for path in args.bundles:
        bundle = _load(path)
        if prints is not None:
            wrong = print_problems(bundle, prints)
            if wrong:
                p.error(f"{path.name}: 묶음이 조각 파일과 맞지 않음 ({len(wrong)}줄): {'; '.join(wrong[:5])}")
        if args.answers:
            if not args.readers:
                p.error("--answers에는 --readers가 필요합니다")
            files = [args.answers / f"{bundle['묶음']}.{name}.json" for name in args.readers]
        else:
            if len(args.bundles) != 1 or not (args.a and args.b):
                p.error("묶음이 하나일 때 --a, --b를 주거나 --answers와 --readers를 주세요")
            files = [args.a, args.b]
        answers = [_load(f) if f.exists() else {} for f in files]
        names = args.readers or [str(x.get("판독자") or tag) for x, tag in zip(answers, ("A", "B"))]
        if names[0] == names[1]:
            names = [f"{names[0]}1", f"{names[1]}2"]
        results.append(compare_bundle(bundle, dict(zip(names, answers)), names, pages, prints, waits, layout))

    if results:
        print(summary(results))
    lines = [line for r in results for line in r["줄"]]
    if args.carry:
        try:
            lines = _with_carried(args, lines, pages or {})
        except MissingValues as e:
            p.error(str(e))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        with args.out.open("w", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
        print(f"\n값 파일: {args.out}")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
