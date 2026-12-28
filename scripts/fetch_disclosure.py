"""비교 대상 상품의 공시 문서를 받아 글자를 뽑는다. GitHub Actions에서 실행한다.

원본 PDF와 뽑은 글자는 저장소에 올리지 않는다. 실행 결과물(artifact)로만 잠시 보관한다.

삼성화재(--org samsungfire)는 상품요약서의 급부 표 조각(samsungfire_<공시상품코드>_급부표.json)도 함께 만든다.
급부가 표 하나에 이어져 있어 글자 파일로는 담보 경계를 자를 수 없기 때문이다. 급부 절이 여러 곳인 요약서는
대상 설정의 종형에 "급부구간"(구간 제목 줄. 예: "나. 8종(일반형)")을 적어 고른다. 절이 한 곳이면 적지 않는다.

초기 적재 회사(--org meritz 등, postlife.disclosure.sources에 이은 회사)는 대상 설정(data/targets/<회사>.json)의
공시상품코드마다 사업방법서와 상품요약서만 받고(KB라이프생명은 약관도 받는다. sources.Source.optional), 항목마다 파일 전체의
sha256을 더 적는다. 급부 표 조각은 만들지 않는다. --terms를 주면 약관도 함께 받고, --riders를 주면 대상 설정 대신
특약만 따로 공시하는 목록에서 이름으로 골라 받는다(둘 다 급부 적재에 쓰는 문서 폴더와 다른 폴더에 받는다).
회사마다 공시상품코드 자리의 값(상품코드, 게시 번호, 상품명)과 공시상품명이 필요한지는 sources.SOURCES에 적었다.

우체국의 이중 추출 상품(--org epost --dual)은 대상 설정(data/targets/epost.json)에서 상품 항목에 "추출방식": "이중 추출"이 있는
상품의 공시상품코드만, 판매 목록에서 이름이 아니라 코드로 골라 받는다(이름으로 고르면 "어깨동무보험"이 어깨동무연금보험까지
걸리고, 에버리치상해보험과 만원의행복보험은 이름에 "우체국"이 없다). 로컬에서 두 모델 경로의 행 패키지를 만들 문서를 받을 때
쓴다. 요청 사이를 EPOST_DUAL_PAUSE초 쉬고, 항목에 파일 전체의 sha256을 더한다. --dual이 없는 우체국 수집(Actions의
제미나이 배치)은 EPOST_NAMES로 고르는 그대로다.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from postlife.disclosure import epost, hanwha, samsungfire, sources  # noqa: E402
from postlife.disclosure.http import session  # noqa: E402
from postlife.extract import tables, variants  # noqa: E402
from postlife.extract.segment import pages_from_text  # noqa: E402
from postlife.snapshot import KST  # noqa: E402

# 우체국 비교 대상. 이름에 이 글자가 들어간 상품을 목록에서 찾는다.
EPOST_NAMES = ["우체국통합건강보험 2504", "우체국간편한건강보험(20년갱신형) 2606", "우체국더간편건강보험(갱신형) 2504",
               "우체국하나로OK보험"]
# 개정 전후 비교 시연용 직전 개정판 후보를 판매중지 목록에서 찾을 때 쓰는 글자
EPOST_PREVIOUS = ["우체국간편건강보험"]
# 삼성화재에서 받는 서류. 약관과 상품설명서는 받지 않는다.
SAMSUNGFIRE_KINDS = ("사업방법서", "상품요약서")
TERMS = "약관"              # --terms로 함께 받는 서류
# 초기 적재 회사의 요청 사이 쉬기. 시험에서 바꿔 끼운다
pause = time.sleep
EPOST_DUAL_PAUSE = 1.5      # 우체국 이중 추출 상품을 받을 때 요청 사이 쉬는 초


def pdf_pages(data: bytes) -> list[str]:
    import pdfplumber

    out = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        for page in pdf.pages:
            out.append(page.extract_text() or "")
            page.close()      # 쪽의 글자 객체를 비운다. 비우지 않으면 쪽마다 몇 MB씩 쌓여 수천 쪽인 약관에서 메모리가 모자란다
    return out


def save(out: Path, stem: str, data: bytes) -> dict:
    pages = pdf_pages(data)
    (out / f"{stem}.pdf").write_bytes(data)
    (out / f"{stem}.txt").write_text(
        "\n".join(f"\n===== {i + 1}쪽 =====\n{t}" for i, t in enumerate(pages)), encoding="utf-8")
    return {"쪽수": len(pages), "해시": hashlib.sha256(data).hexdigest()[:16], "저장이름": stem}


def fetch_hanwha(s, out: Path, targets: Path, list_only: bool) -> tuple[list[dict], list[str]]:
    """설정 파일(data/targets/hanwha.json)에 적힌 공시 상품번호의 요약서와 사업방법서를 받는다. 약관은 받지 않는다."""
    codes = sorted({v["공시상품코드"] for product in json.loads(targets.read_text(encoding="utf-8"))["상품"]
                    for v in product["종형"]})
    names = {x.code: x.name for x in hanwha.list_products(s, selling=True)}
    index, rows = [], []
    for code in codes:
        name = names.get(code, "")
        if not name:
            rows.append(f"| {code} | (판매상품 목록에 없음) | | | | |")
            continue
        for doc in hanwha.list_documents(s, code):
            if doc.kind == "약관":
                continue
            entry = {"기관": "HANWHALIFE", "상품코드": code, "상품명": name, "판매시작일": doc.start,
                     "판매종료일": doc.end, "문서": doc.kind, "파일": doc.file_name, "등록일": doc.start}
            if list_only:
                rows.append(f"| {code} | {name} | {doc.kind} | {doc.file_name} | | |")
                continue
            try:
                data = hanwha.download(s, doc)
                saved = save(out, f"hanwha_{code}_{doc.kind}", data)
            except Exception as e:  # noqa: BLE001
                print(f"  실패 {code} {doc.kind}: {e}"[:400])
                rows.append(f"| {code} | {name} | {doc.kind} | {doc.file_name} | 실패: {type(e).__name__} | |")
                continue
            index.append({**entry, **saved})
            rows.append(f"| {code} | {name} | {doc.kind} | {doc.file_name} | {saved['쪽수']} | {len(data):,} |")
    return index, rows


def save_riders(out: Path, name: str, stem: str, data: bytes, variants: list[dict]) -> dict:
    """상품요약서 PDF의 급부 표를 특별약관 단위 조각으로 잘라 JSON(name)으로 쓰고, 목록 항목에 더할 값을 돌려준다.

    stem은 방금 저장한 요약서의 저장이름이다. 급부 절의 쪽 범위는 그 글자 파일에서 찾는다.
    variants는 이 요약서를 쓰는 종형들(대상 설정의 항목)이다. 종형명으로 그 종에 해당하는 줄만 남긴다.
    한 공시상품코드에 종형이 여럿이어도 표는 하나만 쓰므로, 종형마다 남는 줄이 같지 않으면 만들지 않는다.
    급부구간도 종형마다 같아야 한다. 일부 종형에만 적혀 있으면 다른 것으로 본다(모두 비어 있으면 구간 없이 찾는다).
    """
    names = list(dict.fromkeys(v["종형명"] for v in variants))
    sections = list(dict.fromkeys(v.get("급부구간") or "" for v in variants))
    if len(sections) > 1:
        raise ValueError(f"같은 공시상품코드의 종형에 급부구간이 다르게 적혀 있습니다: {sections}")
    section = sections[0] or None
    found = tables.benefit_pages(pages_from_text((out / f"{stem}.txt").read_text(encoding="utf-8")), section)
    first, last = found.first_page, found.last_page
    riders = tables.riders_from_pdf(data, first, last)
    kept = tables.for_variant(riders, names[0])
    if any(tables.for_variant(riders, n) != kept for n in names[1:]):
        raise ValueError(f"같은 공시상품코드의 종형끼리 해당하는 줄이 달라 표 하나로 쓸 수 없습니다: {names}")
    if not kept:
        raise ValueError(f"{first}~{last}쪽에서 급부 표를 찾지 못했습니다")
    tables.write_riders(out / name, kept, {"문서": stem, "쪽": [first, last], "구간": section or "",
                                           "종": ", ".join(names)})
    return {"급부표": name, "급부표조각수": len(kept), "급부표세부보장수": sum(len(r.covers) for r in kept),
            "급부표쪽": [first, last]}


def fetch_samsungfire(s, out: Path, targets: Path,
                      list_only: bool) -> tuple[list[dict], list[str], dict[str, list[str]]]:
    """설정 파일(data/targets/samsungfire.json)에 적힌 공시상품코드의 사업방법서와 상품요약서를 받는다.

    약관과 상품설명서는 받지 않는다. 상품 목록은 한 번만 요청한다(전 상품의 서류 경로가 함께 온다).
    코드마다 지금 판매 중인 판매기간의 서류를 고르고, 상품요약서는 급부 표 조각도 만든다.
    받기 전에 그 코드의 이전 급부 표 조각 파일을 지운다. 이번에 만들지 못한 표가 폴더에 남지 않게 하려는 것이다.
    세 번째 값은 공시상품코드마다 갖추지 못한 것(사업방법서, 상품요약서, 급부표 가운데)이다. 다 갖춘 코드는 빠진다.
    """
    variants: dict[str, list[dict]] = {}
    for product in json.loads(targets.read_text(encoding="utf-8"))["상품"]:
        for v in product["종형"]:
            variants.setdefault(v["공시상품코드"], []).append(v)
    codes = sorted(variants)
    selling = samsungfire.list_products(s, selling=True)
    index, rows = [], []
    for code in codes:
        if not list_only:
            (out / f"samsungfire_{code}_급부표.json").unlink(missing_ok=True)
        periods = [x for x in selling if x.code == code and x.jong == "0"]
        if not periods:
            rows.append(f"| {code} | (판매상품 목록에 없음) | | | | |")
            continue
        product = max(periods, key=lambda x: x.start)      # 판매 중인 기간이 겹쳐 오면 가장 최근 것
        docs = {doc.kind: doc for doc in samsungfire.parse_documents(code, [product])}
        for kind in SAMSUNGFIRE_KINDS:
            doc = docs.get(kind)
            if doc is None:
                rows.append(f"| {code} | {product.name} | {kind} | (공시 목록에 서류 경로 없음) | | |")
                continue
            entry = {"기관": "SAMSUNGFIRE", "상품코드": code, "상품명": product.name, "판매시작일": product.start,
                     "판매종료일": product.end, "문서": doc.kind, "파일": doc.file_name, "등록일": doc.registered}
            if list_only:
                rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | | |")
                continue
            try:
                data = samsungfire.download(s, doc)
                saved = save(out, f"samsungfire_{code}_{doc.kind}", data)
            except Exception as e:  # noqa: BLE001
                print(f"  실패 {code} {doc.kind}: {e}"[:400])
                rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | 실패: {type(e).__name__} | |")
                continue
            rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | {saved['쪽수']} | {len(data):,} |")
            if doc.kind == "상품요약서":
                table = f"samsungfire_{code}_급부표.json"
                try:
                    made = save_riders(out, table, saved["저장이름"], data, variants[code])
                except Exception as e:  # noqa: BLE001
                    # 표를 만들지 못해도 받은 문서는 목록에 남긴다
                    print(f"  실패 {code} 급부표: {e}"[:400])
                    rows.append(f"| {code} | {product.name} | 급부표 | {table} | 실패: {type(e).__name__} | |")
                else:
                    saved = {**saved, **made}
                    first, last = made["급부표쪽"]
                    rows.append(f"| {code} | {product.name} | 급부표 | {table} | {first}~{last} | "
                                f"조각 {made['급부표조각수']}, 세부보장 {made['급부표세부보장수']} |")
            index.append({**entry, **saved})
    missing = {}
    for code in codes:
        mine = [e for e in index if e["상품코드"] == code]
        have = {e["문서"] for e in mine} | {"급부표" for e in mine if e.get("급부표")}
        lack = [k for k in (*SAMSUNGFIRE_KINDS, "급부표") if k not in have]
        if lack and not list_only:
            missing[code] = lack
    return index, rows, missing


def _waiter(src: sources.Source):
    """요청 앞에서 부르는 함수. 첫 요청 앞에서는 쉬지 않고, 그다음부터 src.pause초 쉰다."""
    asked = False

    def wait():
        nonlocal asked
        if asked and src.pause > 0:
            pause(src.pause)
        asked = True

    return wait


def _is_terms(doc: sources.Listed) -> bool:
    """약관 칸의 파일. KB라이프생명은 같은 칸에 더 걸린 파일을 "약관 추가1", "약관 추가2"로 구분한다."""
    return doc.kind == TERMS or doc.kind.startswith(TERMS + " ")


def _same_file(a: sources.Listed, b: sources.Listed) -> bool:
    """접속 모듈의 서류 객체가 같으면 같은 요청이므로 같은 파일이다. 파일 이름만 같은 것은 같다고 보지 않는다."""
    return a.handle is not None and a.handle == b.handle


def _distinct(docs) -> list[sources.Listed]:
    out: list[sources.Listed] = []
    for d in docs:
        if not any(_same_file(d, x) for x in out):
            out.append(d)
    return out


def fetch_source(src: sources.Source, s, out: Path, targets: Path, list_only: bool,
                 on: str, terms: bool = False) -> tuple[list[dict], list[str], dict[str, list[str]]]:
    """초기 적재 회사(postlife.disclosure.sources에 이은 회사)의 대상 코드마다 사업방법서와 상품요약서를 받는다.

    대상 설정 파일의 공시상품코드마다 on(기준일)에 판매 중인 판매기간을 고른다. 같은 세션으로 목록과 서류를 받고,
    요청 사이에 src.pause초 쉰다. 항목은 다른 회사와 같은 열쇠에 파일 전체의 sha256을 더한다.
    세 번째 값은 공시상품코드마다 받지 못한 서류다. 다 받은 코드는 빠진다. src.optional의 서류(KB라이프생명의 약관)는
    받으면 항목에 넣고, 받지 못해도 여기에 세지 않는다.
    종형에 "공시상품명"이 있으면 상품을 찾는 데 쓰도록 find에 넘긴다(상품명으로만 찾을 수 있는 회사가 있다).
    같은 공시상품코드의 종형끼리 공시상품명이 다르면 그 코드는 받지 않는다.
    terms(--terms)면 약관도 src.optional처럼 받는다. 한 상품에 약관 파일이 여럿이면 모두 받고 둘째부터 저장이름 끝에 _2, _3을
    붙인다. 앞 코드에서 받은 것과 같은 약관은 다시 받지 않고 앞의 저장이름을 적는다(여러 코드가 한 상품의 서류를 함께 쓰는 회사가 있다).
    """
    names: dict[str, set[str]] = {}
    for product in json.loads(targets.read_text(encoding="utf-8"))["상품"]:
        for v in product["종형"]:
            names.setdefault(v["공시상품코드"], set()).update([v["공시상품명"]] if v.get("공시상품명") else [])
    codes = sorted(names)
    index, rows, done = [], [], []
    wanted = src.kinds + src.optional + ((TERMS,) if terms and TERMS not in src.optional else ())
    wait = _waiter(src)
    for code in codes:
        if len(names[code]) > 1:
            rows.append(f"| {code} | | 공시상품명이 종형마다 다름 | {', '.join(sorted(names[code]))} | | | |")
            continue
        wait()
        try:
            found = src.find(s, code, on, next(iter(names[code]), None))
        except Exception as e:  # noqa: BLE001
            print(f"  실패 {code} 서류 목록: {e}"[:400])
            rows.append(f"| {code} | | 서류 목록 실패 | {type(e).__name__} | | | |")
            continue
        if found is None:
            rows.append(f"| {code} | (판매상품 목록에 없음) | | | | | |")
            continue
        name, docs = found
        for kind in wanted:
            every = terms and kind == TERMS          # 그 밖의 서류는 종류마다 마지막 한 건만 받는다
            picked = _distinct(d for d in docs if _is_terms(d)) if every else [d for d in docs if d.kind == kind][-1:]
            if not picked:
                rows.append(f"| {code} | {name} | {kind} | (공시 목록에 서류 경로 없음) | | | |")
            for n, doc in enumerate(picked, 1):
                entry = {"기관": src.org, "상품코드": code, "상품명": name, "판매시작일": doc.start, "판매종료일": doc.end,
                         "문서": kind, "파일": doc.file_name, "등록일": doc.registered}
                if list_only:
                    rows.append(f"| {code} | {name} | {kind} | {doc.file_name} | | | |")
                    continue
                same = next((saved for d, saved in done if _same_file(d, doc)), None) if every else None
                if same is not None:
                    index.append({**entry, **same})
                    rows.append(f"| {code} | {name} | {kind} | {doc.file_name} | (앞 코드와 같은 파일) | | |")
                    continue
                wait()
                try:
                    data = src.download(s, doc)
                    saved = save(out, f"{src.key}_{code}_{kind}" + (f"_{n}" if n > 1 else ""), data)
                except Exception as e:  # noqa: BLE001
                    print(f"  실패 {code} {kind}: {e}"[:400])
                    rows.append(f"| {code} | {name} | {kind} | {doc.file_name} | 실패: {type(e).__name__} | | |")
                    continue
                digest = hashlib.sha256(data).hexdigest()
                saved = {**saved, "sha256": digest}
                if every:
                    done.append((doc, saved))
                index.append({**entry, **saved})
                rows.append(f"| {code} | {name} | {kind} | {doc.file_name} | {saved['쪽수']} | {len(data):,} | {digest} |")
    missing = {}
    if not list_only:
        for code in codes:
            have = {e["문서"] for e in index if e["상품코드"] == code}
            lack = [k for k in src.kinds if k not in have]
            if lack:
                missing[code] = lack
    return index, rows, missing


def _squeeze(text: str) -> str:
    return re.sub(r"\s+", "", text)


def fetch_riders(src: sources.Source, s, out: Path, names: list[str], list_only: bool,
                 on: str) -> tuple[list[dict], list[str], dict[str, list[str]]]:
    """특약만 따로 공시하는 목록(src.riders)에서 이름에 names 가운데 하나가 든 특약의 사업방법서, 상품요약서, 약관을 받는다.

    목록에 있는 서류만 받는다(특약에는 약관만 있을 수 있다). list_only면 이름만 적고 특약마다의 서류 목록은 요청하지 않는다.
    대상 설정은 읽지 않는다. 저장이름은 "<회사>_특약_<특약명>_<문서>"이고 겹치면 _2부터 붙인다.
    세 번째 값은 특약마다 받지 못한 서류다. 이름이 맞는 특약이 없는 names도 여기에 적는다.
    """
    wait = _waiter(src)
    wait()
    listed = src.riders(s, names)
    found = [r for r in listed if not names or any(_squeeze(n) in _squeeze(r.name) for n in names)]
    index, rows, used = [], [], set()
    missing = {n: ["이름이 맞는 특약 없음"] for n in names if not any(_squeeze(n) in _squeeze(r.name) for r in listed)}
    if list_only:
        return [], [f"| {r.code} | {r.name} | {r.group} | | | | |" for r in found], missing
    for rider in found:
        wait()
        try:
            docs = [d for d in src.rider_docs(s, rider, on) if d.kind in src.kinds or _is_terms(d)]
        except Exception as e:  # noqa: BLE001
            print(f"  실패 {rider.name} 서류 목록: {e}"[:400])
            docs, why = [], f"서류 목록 실패: {type(e).__name__}"
        else:
            why = "기준일에 판매 중인 서류 없음"
        if not docs:
            rows.append(f"| {rider.code} | {rider.name} | {why} | | | | |")
            missing.setdefault(rider.name, []).append(why)
        for doc in _distinct(docs):
            base = f"{src.key}_특약_{re.sub('[^0-9A-Za-z가-힣]+', '_', rider.name).strip('_')[:50]}_{doc.kind.replace(' ', '')}"
            stem = next(x for x in (base, *(f"{base}_{n}" for n in range(2, len(used) + 3))) if x not in used)
            used.add(stem)
            wait()
            try:
                data = src.download(s, doc)
                saved = save(out, stem, data)
            except Exception as e:  # noqa: BLE001
                print(f"  실패 {rider.name} {doc.kind}: {e}"[:400])
                rows.append(f"| {rider.code} | {rider.name} | {doc.kind} | {doc.file_name} | 실패: {type(e).__name__} | | |")
                missing.setdefault(rider.name, []).append(doc.kind)
                continue
            digest = hashlib.sha256(data).hexdigest()
            index.append({"기관": src.org, "상품코드": rider.code, "상품명": rider.name, "판매시작일": doc.start,
                          "판매종료일": doc.end, "문서": doc.kind, "파일": doc.file_name, "등록일": doc.registered,
                          **saved, "sha256": digest})
            rows.append(f"| {rider.code} | {rider.name} | {doc.kind} | {doc.file_name} | {saved['쪽수']} | {len(data):,} | {digest} |")
    return index, rows, missing


def fetch_epost_dual(s, out: Path, targets: Path, list_only: bool,
                     on: str) -> tuple[list[dict], list[str], dict[str, list[str]]]:
    """우체국 대상 설정에서 이중 추출 표시가 있는 상품의 공시상품코드마다 서류(사업방법서, 약관, 상품요약서)를 받는다.

    판매 목록은 한 번 받고 코드로 고른다. 항목은 --dual이 없는 우체국 수집과 같은 열쇠(저장이름은 파일 이름에서 확장자를 뗀 것,
    해시는 sha256 앞 16자리)에 파일 전체의 sha256을 더한다. 여러 종이 한 파일을 함께 쓰면 한 번만 받는다.
    세 번째 값은 사업방법서나 상품요약서를 받지 못한 코드다."""
    data = json.loads(targets.read_text(encoding="utf-8"))
    codes = sorted(variants.codes_of(variants.for_dual(data))) if variants.has_dual(data) else []
    if not codes:
        return [], ["| | (대상 설정에 이중 추출 표시가 있는 상품이 없음) | | | | | |"], {}
    selling = {x.code: x for x in epost.list_products(s, selling=True)}
    index, rows, done = [], [], {}
    for code in codes:
        product = selling.get(code)
        if product is None:
            rows.append(f"| {code} | (판매상품 목록에 없음) | | | | | |")
            continue
        pause(EPOST_DUAL_PAUSE)
        try:
            docs = epost.list_documents(s, code, on)
        except Exception as e:  # noqa: BLE001
            rows.append(f"| {code} | {product.name} | 서류 목록 실패 | {type(e).__name__} | | | |")
            continue
        for doc in docs:
            entry = {"기관": "EPOST", "상품코드": code, "상품명": product.name, "판매시작일": product.start,
                     "판매종료일": product.end, "문서": doc.kind, "파일": doc.file_name, "등록일": doc.registered}
            if doc.path in done:           # 여러 종이 한 파일을 함께 쓴다
                index.append({**entry, **done[doc.path]})
                rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | (앞 코드와 같은 파일) | | |")
                continue
            if list_only:
                rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | | | |")
                continue
            pause(EPOST_DUAL_PAUSE)
            try:
                body = epost.download(s, doc)
                saved = save(out, doc.file_name.rsplit(".", 1)[0], body)
            except Exception as e:  # noqa: BLE001
                print(f"  실패 {code} {doc.kind}: {e}"[:400])
                rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | 실패: {type(e).__name__} | | |")
                continue
            digest = hashlib.sha256(body).hexdigest()
            done[doc.path] = {**saved, "sha256": digest}
            index.append({**entry, **done[doc.path]})
            rows.append(f"| {code} | {product.name} | {doc.kind} | {doc.file_name} | {saved['쪽수']} | {len(body):,} | {digest} |")
    missing = {}
    if not list_only:
        for code in codes:
            have = {e["문서"] for e in index if e["상품코드"] == code}
            lack = [k for k in ("사업방법서", "상품요약서") if k not in have]
            if lack:
                missing[code] = lack
    return index, rows, missing


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=Path("out"))
    p.add_argument("--list-only", action="store_true")
    p.add_argument("--org", default="epost", choices=["epost", "hanwha", "samsungfire", *sources.SOURCES],
                   help="받을 회사")
    p.add_argument("--targets", type=Path,
                   help="추출 대상 설정. 안 주면 삼성화재는 data/targets/samsungfire.json, 초기 적재 회사는 "
                        "data/targets/<회사>.json(예: meritz.json), 그 밖에는 data/targets/hanwha.json")
    p.add_argument("--dual", action="store_true",
                   help="우체국(--org epost)만: 대상 설정(기본 data/targets/epost.json)에서 추출방식이 '이중 추출'인 상품의 "
                        "공시상품코드만 코드로 골라 받는다(두 모델 경로의 행 패키지를 로컬에서 만들 때)")
    p.add_argument("--terms", action="store_true",
                   help="초기 적재 회사만: 사업방법서와 상품요약서에 더해 약관도 받는다. 목록에 약관이 없거나 받지 못해도 "
                        "갖추지 못한 상품으로 세지 않는다. 급부 적재에 쓰는 문서 폴더가 아닌 새 폴더를 --out으로 준다")
    p.add_argument("--riders", nargs="*", metavar="특약명 일부",
                   help="특약만 따로 공시하는 목록이 연결된 회사만(" + ", ".join(k for k, x in sources.SOURCES.items() if x.riders)
                        + "): 대상 설정 대신 그 목록에서 이름에 이 글자가 든 특약의 서류를 받는다. "
                        "이름 없이 --list-only와 함께 주면 특약 이름만 모두 적는다")
    args = p.parse_args()
    if args.dual and args.org != "epost":
        p.error("--dual은 --org epost에서만 씁니다")
    if args.terms and args.org not in sources.SOURCES:
        p.error("--terms는 초기 적재 회사(postlife.disclosure.sources)에서만 씁니다")
    if args.riders is not None:
        if args.org not in sources.SOURCES or sources.SOURCES[args.org].riders is None:
            p.error(f"--riders: {args.org}는 특약만 따로 공시하는 목록이 연결되어 있지 않습니다")
        if args.terms:
            p.error("--riders와 --terms는 함께 쓰지 않습니다(--riders는 약관도 받습니다)")
        if not args.list_only and not any(n.strip() for n in args.riders):
            p.error("--riders로 서류를 받을 때는 특약명 일부를 적습니다(이름만 보려면 --list-only)")
        args.riders = [n for n in args.riders if n.strip()]
    if args.targets is None:
        if args.dual:
            args.targets = Path("data/targets/epost.json")
        elif args.org in sources.SOURCES:
            args.targets = Path(sources.SOURCES[args.org].targets)
        else:
            args.targets = Path("data/targets/samsungfire.json" if args.org == "samsungfire" else "data/targets/hanwha.json")
    args.out.mkdir(parents=True, exist_ok=True)
    s = session()
    today = datetime.now(KST).date().isoformat()
    head = ["| 상품코드 | 상품명 | 문서 | 파일 | 쪽수 | 크기 |", "| --- | --- | --- | --- | --- | --- |"]

    if args.org in sources.SOURCES:
        src = sources.SOURCES[args.org]
        if args.riders is not None:
            index, rows, missing = fetch_riders(src, s, args.out, args.riders, args.list_only, today)
        else:
            index, rows, missing = fetch_source(src, s, args.out, args.targets, args.list_only, today, args.terms)
        (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        table = "\n".join(["| 상품코드 | 상품명 | 문서 | 파일 | 쪽수 | 크기 | sha256 |",
                           "| --- | --- | --- | --- | --- | --- | --- |"] + rows)
        if missing:
            table += "\n\n갖추지 못한 상품: " + ", ".join(f"{code}({', '.join(lack)})" for code, lack in missing.items())
        print(table)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write(f"## 공시 문서 수집 ({src.label})\n\n" + table + "\n")
        # 대상 코드 가운데 사업방법서나 상품요약서가 하나라도 빠진 것이 있으면 실패로 끝낸다
        return 0 if args.list_only or (index and not missing) else 1

    if args.org == "hanwha":
        index, rows = fetch_hanwha(s, args.out, args.targets, args.list_only)
        (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        table = "\n".join(head + rows)
        print(table)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("## 공시 문서 수집 (한화생명)\n\n" + table + "\n")
        return 0 if index or args.list_only else 1

    if args.org == "samsungfire":
        index, rows, missing = fetch_samsungfire(s, args.out, args.targets, args.list_only)
        (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        table = "\n".join(head + rows)
        if missing:
            table += "\n\n갖추지 못한 상품: " + ", ".join(f"{code}({', '.join(lack)})" for code, lack in missing.items())
        print(table)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("## 공시 문서 수집 (삼성화재)\n\n" + table + "\n")
        # 대상 코드 가운데 사업방법서, 상품요약서, 급부표 중 하나라도 빠진 것이 있으면 실패로 끝낸다.
        # 받은 문서와 목록은 위에서 이미 남겼다
        return 0 if args.list_only or (index and not missing) else 1

    if args.dual:
        index, rows, missing = fetch_epost_dual(s, args.out, args.targets, args.list_only, today)
        (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
        table = "\n".join(["| 상품코드 | 상품명 | 문서 | 파일 | 쪽수 | 크기 | sha256 |",
                           "| --- | --- | --- | --- | --- | --- | --- |"] + rows)
        if missing:
            table += "\n\n갖추지 못한 상품: " + ", ".join(f"{code}({', '.join(lack)})" for code, lack in missing.items())
        print(table)
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            with open(summary, "a", encoding="utf-8") as f:
                f.write("## 공시 문서 수집 (우체국보험, 이중 추출 상품)\n\n" + table + "\n")
        return 0 if args.list_only or (index and not missing) else 1

    selling = epost.list_products(s, selling=True)
    stopped = epost.list_products(s, selling=False)
    (args.out / "epost_products.json").write_text(
        json.dumps({"판매중": [asdict(x) for x in selling], "판매중지": [asdict(x) for x in stopped]},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"우체국 판매중 {len(selling)}개, 판매중지 {len(stopped)}개")

    targets = [(x, today) for x in selling if any(n in x.name for n in EPOST_NAMES) and "플러스보험기간" not in x.name]
    previous = [x for x in stopped if any(n in x.name for n in EPOST_PREVIOUS)]
    for x in previous:
        print(f"  직전 개정판 후보: {x.code} {x.name} ({x.start} ~ {x.end})")
    targets += [(x, x.end or today) for x in previous if "2504" in x.name or "2409" in x.name]

    rows = ["| 상품코드 | 상품명 | 문서 | 파일 | 쪽수 | 크기 |", "| --- | --- | --- | --- | --- | --- |"]
    index, done = [], {}
    for product, on in targets:
        try:
            docs = epost.list_documents(s, product.code, on)
        except Exception as e:  # noqa: BLE001
            rows.append(f"| {product.code} | {product.name} | 서류 목록 실패 | {type(e).__name__} | | |")
            continue
        for doc in docs:
            entry = {"기관": "EPOST", "상품코드": product.code, "상품명": product.name, "판매시작일": product.start,
                     "판매종료일": product.end, "문서": doc.kind, "파일": doc.file_name, "등록일": doc.registered}
            if doc.path in done:           # 여러 종이 한 파일을 함께 쓴다
                index.append({**entry, **done[doc.path]})
                continue
            if args.list_only:
                rows.append(f"| {product.code} | {product.name} | {doc.kind} | {doc.file_name} | | |")
                continue
            try:
                data = epost.download(s, doc)
                pages = pdf_pages(data)
            except Exception as e:  # noqa: BLE001
                print(f"  실패 {product.code} {doc.kind}: {e}"[:400])
                rows.append(f"| {product.code} | {product.name} | {doc.kind} | {doc.file_name} | 실패: {type(e).__name__} | |")
                continue
            stem = doc.file_name.rsplit(".", 1)[0]
            (args.out / f"{stem}.pdf").write_bytes(data)
            (args.out / f"{stem}.txt").write_text(
                "\n".join(f"\n===== {i + 1}쪽 =====\n{t}" for i, t in enumerate(pages)), encoding="utf-8")
            done[doc.path] = {"쪽수": len(pages), "해시": hashlib.sha256(data).hexdigest()[:16], "저장이름": stem}
            index.append({**entry, **done[doc.path]})
            rows.append(f"| {product.code} | {product.name} | {doc.kind} | {doc.file_name} | {len(pages)} | {len(data):,} |")

    (args.out / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    table = "\n".join(rows)
    print(table)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## 공시 문서 수집 (우체국보험)\n\n" + table + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
