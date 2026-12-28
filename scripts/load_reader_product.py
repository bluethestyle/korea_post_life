r"""초기 적재의 두 판독(교차 확인)이 판정을 마친 급부 값을, 판정 모델 없이 시트에 쓴다. 첫 회사는 메리츠화재다.

초기 적재(2026-11-20 결정)는 Gemini API와 판정 모델을 쓰지 않는다. 두 판독자(sonnet, opus)가 표 읽기(extract/tables.py)의
조각을 따로 읽고, 코드가 둘을 견주고 원문과 대조해, 메인 세션이 판정을 마친 값을 값 파일(data/crosscheck/<회사>_<공시상품코드>_
benefits_2reader.jsonl, 꼴은 data/crosscheck/README.md)에 둔다. 이 스크립트는 그 값으로 행을 만든다.

1. 대상 설정과 공시 수집 결과(index.json)로 종형 행을 만든다(variants.build). 종형 행은 모든 종형을 쓴다.
2. 정밀비교 종형마다 상품요약서 PDF에서 표를 다시 읽어 조각을 만든다. 쪽을 넘어 이어지는 표 하나인 요약서(--org meritz,
   kblife)는 tables.py, 특약마다 작은 표가 따로인 생명보험사 요약서(--org samsunglife)는 blocks.py로 읽는다(dump_tables.py,
   dump_blocks.py와 같은 조각. 교보생명도 --org kyobo로 blocks.py가 읽는다). 같은 요약서를 쓰는 종형은 한 번만 읽는다. KB라이프생명은 형(간편심사형, 일반심사형)으로 종형을
   고르고, 간편심사형 조각은 같은 형의 관문전용 종형(3.3.5)이 아니라 정밀비교 종형(3.5.5)에만 행이 된다.
   조각의 형과 종형은 reader_rows.variants_for로 잇는다("공통" 조각은 그 요약서의 모든 정밀비교 종형에 든다). 한 급부 표 안에
   종별 값이 함께 있는 요약서(삼성생명)는 대상 설정의 종형에 "읽을종"("2종")을 적고, 그 종이 아닌 조각과 줄은 빼고
   (reader_rows.for_kind) 남은 줄의 글자에서 다른 종의 토막을 뗀 뒤 행을 만든다. 조각 지문은 원래 조각으로 맞춘다.
   한 특약 안에 계약 단계마다 표가 따로 있는 요약서(교보생명의 최초계약과 갱신계약, 보장형 계약과 연장전환형 계약)는 대상
   설정의 종형에 "읽을단계"(["최초계약", "보장형 계약"])를 적고, 적용범위가 다른 계약 단계인 줄은 빼고(reader_rows.for_stages)
   행을 만든다. 배치 나누기(split_pieces.py --stage)도 같은 줄을 빼므로 검증 결과 파일에도 그 줄은 없다.
3. 값 파일의 번호마다 조각 지문(reader_rows.cover_fingerprint)을 다시 읽은 조각과 맞춰 본다. 지문이 다른 줄은 쓰지 않는다.
   한 요약서 안에서 형마다 공시상품코드가 따로 있는 상품(KB라이프생명)은 형마다 값 파일이 따로이고, 그 요약서를 쓰는 코드의
   값 파일을 모두 이어 쓴다(merged_lines).
4. reader_rows.build_rows로 특약 행과 급부 행을 만든다. 원문 구절이 들어가는 열(지급횟수제한, 감액예외)은 조각에서 잘라 쓴다.
   판정값에 지급단위근거(요약서 밖 문서의 쪽. KB라이프생명 입원 특약의 "1일당"은 약관의 그 특약 조항에만 있다)가 있으면
   공시 수집 결과에서 그 문서를 찾아 가리킨 쪽만 다시 뽑고, 그 쪽의 글자에서 지급단위 구절을 찾는다(basis_pages).
   특약별 면책기간 표가 따로 있는 요약서(현대해상)는 그 표를 칸 단위로 읽은 줄을 표 쪽 글자에 붙여 면책 날수를 대조한다
   (with_wait_table). 면책 날수의 근거가 사업방법서의 특약별 안내에만 있는 특약은 대상 설정의 면책안내로 그 쪽을 읽어 대조한다
   (src/postlife/extract/wait_guide.py. 문서로 행을 만들 때만 필요하고, 행 패키지를 읽을 때는 기계 검사를 다시 하지 않는다).
   면책 날수를 급부 표 아래 풀이와 특약별 면책기간 표에 적는 요약서(NH농협손해보험)는 두 곳의 날수를 칸 단위로 읽어 대조한다
   (tables.with_wait_marks). 두 표가 특약 이름을 다르게 적은 것은 대상 설정의 면책표특약명짝으로 잇는다.
   갱신형 특약의 갱신주기년은 대상 설정의 갱신형특약주기년이고, 갱신형특약제외에 적은 특약은 만들지 않는다.
   대상 설정의 종형 항목에 제외특약을 적으면 그 특약의 추출 단위는 그 종형에 넣지 않는다(drop_riders. 한 요약서에 여러 종이
   함께 있고 종 전용 특약을 이름으로만 구분하는 현대해상 마음플러스상해). 상품 항목에 특약명바로잡기를 적으면 요약서 표의 특약
   이름을 사업방법서의 이름으로 바꿔 행을 만든다(rename_riders. 요약서 표기에 원문부터 오류가 있는 특약). 상품 항목의 표읽기는
   그 상품의 요약서를 읽을 때만 켜는 표 읽기 보완이다(tables.with_options).
   행없음 줄은 금액 없는 급부 행(지급기준구분 차등지급, 실손보상, 분할지급, 현물급부. 두 금액은 비움)이 되고,
   그런 급부마다 작업 로그 한 줄(작업단계 추출, 대상열 지급기준구분, 결과 통과)에 판독 사유, 번호, 내용 지문을 남긴다.
   감액은 2026-12-14 부터 금액 행과 같은 규칙으로 채운다(보험금 대비 비율). 두 판독의 감액이 다르거나(값 파일을 만들 때 행없음
   판독의 감액을 비교하지 않았으면 여기서 다시 비교한다), 숫자 검사에 걸리거나, 값기준이 가입금액이나 만원이라 비율을 계산할 수
   없으면 그 행의 감액만 비우고(행은 쓴다) 요약의 주의에 건수와 사유를 남긴다(reader_rows.no_row_cut).
5. 쓰지 않는 줄: 판정이 "검토 대기"이거나 빈 줄, 행없음사유가 "그밖"인 행없음 줄(행없음 정보는 결과물 파일에만 둔다), 지문이
   다른 줄, 표 읽기가 이름을 잘못 낸 줄(reader_rows.name_problem의 보류), 기계 검사에 걸린 줄, 갱신형특약제외의 특약에 걸린 줄.
   사유별 수를 요약에 낸다.

관문전용 종형은 종형 행만 쓴다(특약과 급부는 정밀비교 종형에만 쓴다). 시트 쓰기와 작업 로그는 삼성화재 적재
(scripts/load_table_product.py)와 같다: 호출모델은 "교차 확인", 판정확률은 비운다. 쓰는 줄은 모두 판정을 마친 값이라 검토 기록은
남기지 않고, 시트에서 검토 대기였던 급부가 이번에 쓰이면 판정 통과를 남겨 대기 표시를 푼다. 끝에 종형마다 급부를 다시 뽑았다는
기록을 더한다(rerun.coverage_logs). 다시 돌리면 정밀비교 종형의 sys_상품종형, sys_특약, sys_급부 행과 관문전용 종형의 sys_상품종형
행을 새 행으로 바꾼다. sys_특약의 가입 한도(최소가입금액만원, 최대가입금액만원, 합산한도기준키)는 시트에 있던 값을 잇는다.

  python scripts/load_reader_product.py --docs out --result result/extract.json                 # 시트에 쓴다
  python scripts/load_reader_product.py --docs out --dry-run --result r.json --rows rows.json     # 쓰지 않고 행과 요약만 낸다
  python scripts/load_reader_product.py --docs out --snapshot data/snapshot --result r.json       # 사본을 시트 삼아 본다(쓰지 않음)

  python scripts/load_reader_product.py --docs out --org samsunglife --targets data/targets/samsunglife.json --dry-run --result r.json
  python scripts/load_reader_product.py --docs out --org kblife --targets data/targets/kblife.json --dry-run --result r.json
  python scripts/load_reader_product.py --docs out --org kyobo --targets data/targets/kyobo.json --dry-run --result r.json

--docs는 scripts/fetch_disclosure.py --org <회사>의 결과 폴더다(index.json과 <저장이름>.pdf). 시트 접속 정보가 없어도
--dry-run은 끝까지 돈다(빈 시트로 본다). --result에는 조각의 문장을 싣지 않는다. --rows(결과물)에는 만들어질 행과 행없음 줄의
정보가 들어가며, 행의 원문 구절 열(지급횟수제한, 감액예외)이 들어 있으므로 리포에 두지 않는다.

행 패키지(src/postlife/extract/row_package.py). Actions 러너에서 공시실 접속이 막히는 회사(삼성생명, KB라이프생명)는 로컬에서
받은 문서로 행을 만들어 패키지로 커밋하고, Actions는 문서 없이 패키지를 검증해 쓴다. 패키지는 build(문서로 행 만들기)의 결과이고,
읽는 길은 build 대신 패키지를 읽어 기존 길과 같은 finish(가입 한도 잇기, 형식 검사, ID 겹침, 작업 기록, 시트에서 빠지는 행)를
거친다. 패키지의 sys_급부 행에는 시트와 같은 원문 구절 열(지급횟수제한, 감액예외)이 들어 있다. 행없음 줄의 정보는 넣지 않는다.

  python scripts/load_reader_product.py --docs out --org samsunglife --targets data/targets/samsunglife.json \
      --rows-out data/backfill_rows/samsunglife_benefits.json                                   # 로컬: 패키지 만들기(쓰지 않음)
  python scripts/load_reader_product.py --rows-in data/backfill_rows/samsunglife_benefits.json --org samsunglife \
      --targets data/targets/samsunglife.json --result r.json                                   # Actions: 패키지로 시트에 쓰기

우체국(--org epost)은 대상 설정의 상품 항목에 "추출방식": "이중 추출"이 있는 상품(상해와 재해 상품부터)만 이 길로 쓴다
(variants.for_dual). 제미나이 배치로 적재한 기존 종형은 관문전용이라도 행을 만들지 않고, 패키지를 읽을 때도 그 종형의 행이 있으면
멈춘다(outside_dual). 표 읽기가 우체국 요약서를 읽지 못하므로 추출 단위는 로컬에서 만든 파일을 받는다(--pieces, local_pieces).
문서 폴더는 fetch_disclosure.py --org epost --dual의 결과다.

  python scripts/load_reader_product.py --docs <문서 폴더> --org epost --targets data/targets/epost.json \
      --pieces <추출 단위 폴더> --rows-out data/backfill_rows/epost_benefits.json                 # 로컬: 패키지 만들기
"""
from __future__ import annotations

import argparse
import collections
import copy
import json
import os
import re
import sys
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from load_table_product import _drop_bad_benefits, snapshot_store  # noqa: E402  스크립트 폴더는 실행할 때 sys.path에 들어 있다
from postlife.extract import blocks, job, tables, variants  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import rerun as R  # noqa: E402
from postlife.extract import row_package as P  # noqa: E402
from postlife.extract import dongyang, hanwhafire, heungkukfire, heungkuklife, lotteins, metlife, nhlife, wait_guide  # noqa: E402
from postlife.sheets_io import MemoryBackend, SheetStore  # noqa: E402
from postlife.snapshot import KST  # noqa: E402
from postlife.validate import NO_AMOUNT_BASES, check_rows  # noqa: E402
from postlife.worklog import WorkLog  # noqa: E402

MODEL = "교차 확인"                 # sys_작업로그의 호출모델
READERS = ("sonnet", "opus")
TABS_WRITTEN = job.BENEFIT_TABS
GATE_TABS = ["sys_상품종형"]       # 관문전용 종형은 종형 행만 쓴다
TARGETS = ROOT / "data" / "targets" / "meritz.json"
CROSSCHECK = ROOT / "data" / "crosscheck"

# 쓰지 않은 줄의 사유
WAITING = "검토 대기"
CHANGED = "조각 지문이 다름"
NOT_IN_VALUES = "값 파일에 없음"
NOT_IN_PIECES = "값 파일의 번호가 다시 읽은 조각에 없음"
CLASH = "값 파일 여럿에 같은 번호의 다른 줄"
NO_ROW = "행없음"
EXCLUDED = "20년 갱신주기를 고를 수 없는 갱신형 특약"
NO_YEARS = "갱신주기년이 없는 갱신형 특약"

# 요약서 급부 표의 꼴. 손해보험사 표(tables.py)와 생명보험사 특약별 작은 표(blocks.py)
Layout = tables.Layout | blocks.LifeLayout
LAYOUTS: dict[str, Layout] = {**tables.LAYOUTS, **blocks.LAYOUTS}
# 표 읽기(tables.py, blocks.py)가 요약서 형식을 모르는 회사. PDF에서 추출 단위를 다시 만들지 않고, 로컬에서 만든 추출 단위
# 파일(--pieces 폴더의 <공시상품코드>_pieces.json과 <공시상품코드>_pagetext.json)로 행을 만든다. 우체국은 급부 표의 머리행이
# "지 급 액"이고, 금액 숫자가 이미지로 들어간 요약서(나르미안전, 만원의행복, 어깨동무)는 쪽 이미지를 읽어 복원한 글자로
# 추출 단위를 만든다. 이 Layout은 형 구간 이름(common)과 면책기간 표(wait_table)의 기본값으로만 쓴다
PIECES_ONLY: dict[str, Layout] = {"epost": tables.Layout("epost")}
ORGS = sorted({**LAYOUTS, **PIECES_ONLY})
PIECES_SUFFIX, PAGES_SUFFIX = "_pieces.json", "_pagetext.json"


def layout_of(org: str) -> Layout:
    return LAYOUTS[org] if org in LAYOUTS else PIECES_ONLY[org]


def needs_pieces(org: str) -> bool:
    """요약서 PDF만으로 추출 단위를 만들 수 없어 로컬에서 만든 추출 단위(--pieces)가 있어야 하는 회사인가. 표 읽기가 형식을 모르는 회사(우체국)와
    본문이 그림인 회사(blocks.LifeLayout.page_text. 미래에셋생명. scripts/dump_blocks.py --text --page-text-out으로 만든다)다."""
    return org in PIECES_ONLY or getattr(layout_of(org), "page_text", False)


def common_of(layout: Layout) -> str:
    """형 구간이 있는 요약서에서 모든 형에 드는 조각의 형 이름. 생명보험사 꼴은 형 구간이 없다."""
    return getattr(layout, "common", "공통")


def main_renewal(riders: Sequence[dict[str, Any]], v: variants.Variant) -> None:
    """요약서 표에 이름 없이 "주계약"으로만 적힌 주계약 행(생명보험사 꼴, blocks.py)의 갱신여부와 갱신주기년을 종형의 갱신유형으로
    채운다(variants.main_row와 같은 값). 이름에 갱신형 표시가 없어 행 만들기가 비갱신으로 적기 때문이다. 이름이 있는 주계약 행
    (메리츠화재 따위)은 건드리지 않는다."""
    years = v.row["갱신주기년"] if v.row["갱신유형"] == "갱신" else None
    for r in riders:
        if r["담보구분"] == "주계약" and r["원시특약명"] == variants.MAIN_NAME:
            r["갱신여부"], r["갱신주기년"] = years is not None, years


def variant_pieces(pieces: Sequence[RR.PieceView], name: str, layout: Layout,
                   kind: str | None) -> tuple[list[RR.PieceView], list[str], list[int]]:
    """종형 하나에 드는 조각. 형으로 고르고(reader_rows.variants_for), 대상 설정의 읽을종이 있으면 그 종이 아닌 조각과 줄을
    뺀다(reader_rows.for_kind). (조각, 읽을 종이 아니어서 뺀 세부보장 번호, 통째로 뺀 조각 순번)."""
    if kind and getattr(layout, "kind", None) is not None:
        # 한 특약의 종마다 추출 단위가 따로인 형식(NH농협생명): 종형명이 종으로 시작하지 않아도 읽을종으로 추출 단위를 고른다
        mine = [p for p in pieces if RR.segment_kind(p.segment) is not None
                or name in RR.variants_for(p.segment, [name], common_of(layout))]
        return RR.for_kind(mine, kind, by_segment=True)
    in_kind = getattr(layout, "segment_in_kind", False)          # 생명보험사 꼴(blocks.LifeLayout)은 형 구간이 없다
    at_end = getattr(layout, "segment_at_end", False)
    mine = [p for p in pieces if name in RR.variants_for(p.segment, [name], common_of(layout), in_kind, at_end)]
    if not kind:
        return mine, [], []
    return RR.for_kind(mine, kind)


def variant_names(pieces: Sequence[RR.PieceView], v: variants.Variant, layout: Layout) -> list[RR.PieceView]:
    """요약서가 이름 끝의 "(비갱신형/갱신형)"으로 두 특약을 한 번에 적는 회사(tables.Layout.renewal_pairs. DB손해보험)는 세만기 종형에
    비갱신형 이름만, 갱신형 종형에 갱신형 이름만 남긴다(reader_rows.pick_renewal). 다른 회사는 그대로다. 가입조건 적재
    (load_reader_conditions.py)도 이 함수로 주계약 행을 만든다."""
    if getattr(layout, "form_names", False):         # 한화손해보험: "(갱신형포함)"이나 줄을 바꿔 비갱신형과 갱신형을 함께 적은 이름 칸
        return hanwhafire.pick_names(pieces, v.row["갱신유형"] == "갱신")
    if not getattr(layout, "renewal_pairs", False):
        return list(pieces)
    return RR.pick_renewal(pieces, v.row["갱신유형"] == "갱신")


@dataclass
class Group:
    """같은 상품요약서를 쓰는 정밀비교 종형들과 그 요약서에서 다시 읽은 조각."""
    code: str                                   # 값 파일의 공시상품코드
    variants: list[variants.Variant]
    pieces: list[RR.PieceView] = field(default_factory=list)
    used: list[str] = field(default_factory=list)          # 정밀비교 종형 하나 이상에 드는 조각의 세부보장 번호(차례대로)
    reasons: dict[str, str] = field(default_factory=dict)  # 번호 → 쓰지 않은 사유
    written: set[str] = field(default_factory=set)         # 급부 행이 된 번호
    kinds: dict[str, str] = field(default_factory=dict)    # 종형명 → 대상 설정의 읽을종(있는 종형만)
    out_of_kind: list[str] = field(default_factory=list)   # 읽을 종이 아니어서 어느 정밀비교 종형에도 들지 않은 번호
    stages: dict[str, list[str]] = field(default_factory=dict)     # 종형명 → 대상 설정의 읽을단계(있는 종형만)
    out_of_stage: list[str] = field(default_factory=list)  # 읽을 계약 단계가 아니어서 어느 정밀비교 종형에도 들지 않은 번호
    cut_cleared: dict[str, str] = field(default_factory=dict)      # 급부 행이 된 행없음 판독 번호 → 감액을 비운 사유(reader_rows.no_row_cut)
    out_of_variant: list[str] = field(default_factory=list)        # 제외특약이어서 어느 정밀비교 종형에도 들지 않은 번호


@dataclass
class Loaded(job.Report):
    counts: dict[str, dict[str, Any]] = field(default_factory=dict)      # 종형ID → 줄 수
    groups: list[Group] = field(default_factory=list)
    no_rows: dict[str, dict[str, Any]] = field(default_factory=dict)     # "공시상품코드 번호" → 행없음 정보
    excluded: dict[str, list[str]] = field(default_factory=dict)         # 공시상품코드 → 갱신형특약제외로 뺀 특약명
    clashes: dict[str, list[str]] = field(default_factory=dict)          # 탭 → 겹친 ID
    dropped: dict[str, int] = field(default_factory=dict)                # 탭 → 시트에 있었는데 이번에 빠지는 행 수
    gate_done: set[str] = field(default_factory=set)
    no_amount: dict[str, str] = field(default_factory=dict)              # 금액 없는 급부ID → 작업 로그 사유(판독 사유, 번호, 내용 지문)
    cover_names: dict[str, list[str]] = field(default_factory=dict)      # 공시상품명 → 급부를 다시 뽑은 종형ID(종형별 다시 뽑음 기록)
    package: str | None = None                                           # 행 패키지에서 읽었으면 그 경로


def value_lines(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def merged_lines(paths: Sequence[Path]) -> tuple[list[dict[str, Any]], set[str]]:
    """같은 요약서를 쓰는 코드들의 값 파일을 잇는다. 한 요약서 안에서 형마다 공시상품코드가 따로 있는 상품(KB라이프생명:
    간편심사형 331000106, 일반심사형 335000106)은 형마다 묶음과 값 파일이 따로다. 번호는 요약서의 조각 순번이라 겹치지 않는다.
    같은 번호가 두 파일에 있으면 줄이 글자까지 같을 때만 하나를 쓰고, 다르면 그 번호는 쓰지 않는다(돌려주는 집합)."""
    seen: dict[str, dict[str, Any]] = {}
    clash: set[str] = set()
    for path in paths:
        for line in value_lines(path):
            n = line["번호"]
            if n in seen and seen[n] != line:
                clash.add(n)
            seen.setdefault(n, line)
    return [line for n, line in seen.items() if n not in clash], clash


def read_pieces(pdf: Path, layout: Layout) -> tuple[list[RR.PieceView], dict[int, str]]:
    """요약서 PDF에서 급부 표를 다시 읽어 조각(번호는 조각 파일의 순번)과 쪽 글자를 돌려준다.

    손해보험사 꼴(tables.Layout)은 scripts/dump_tables.py와, 생명보험사 꼴(blocks.LifeLayout)은 scripts/dump_blocks.py와 같은 길이다.
    """
    pages = tables.page_texts(pdf)
    if isinstance(layout, blocks.LifeLayout):
        result, source = blocks.read_pdf(pdf, layout, pages=pages)
        data = tables.riders_to_json(result.riders, {"문서": pdf.stem, **source}, result.notes)
        return RR.load_pieces(data), pages
    found = tables.benefit_pages(pages, None, layout)
    read, riders = tables.read_riders_of(pdf, found.first_page, found.last_page, layout)
    data = tables.riders_to_json(riders, {"문서": pdf.stem, "쪽": [found.first_page, found.last_page]},
                                 tables.table_notes(read, layout))
    return RR.load_pieces(data), pages


def local_pieces(folder: Path, codes: Sequence[str],
                 summary: Mapping[str, Any]) -> tuple[list[RR.PieceView], dict[int, str]] | str:
    """로컬에서 만든 추출 단위(급부표조각/1)와 쪽 글자. 돌려줄 수 없으면 그 사유(글).

    codes는 그 요약서를 쓰는 공시상품코드들이다. <코드>_pieces.json이 있는 코드의 파일을 쓰고, 둘 이상이면 내용이 같아야 한다.
    추출 단위의 출처가 공시 수집 결과의 그 요약서여야 한다: 출처에 해시가 있으면 요약서 해시(앞 16자리나 sha256)와, 없으면
    출처의 문서 이름이 요약서의 저장이름과 같아야 한다. 쪽 글자(<코드>_pagetext.json, {"쪽 번호": 글자})는 면책근거쪽 대조와
    원문 구절 열(지급횟수제한, 감액예외)에 쓴다. 값 파일의 조각 지문은 이 추출 단위와 대조한다(check_values)."""
    found = [c for c in dict.fromkeys(codes) if (folder / f"{c}{PIECES_SUFFIX}").exists()]
    if not found:
        return f"추출 단위 파일({', '.join(f'{c}{PIECES_SUFFIX}' for c in dict.fromkeys(codes))})이 추출 단위 폴더에 없음"
    data = {c: json.loads((folder / f"{c}{PIECES_SUFFIX}").read_text(encoding="utf-8")) for c in found}
    code = found[0]
    if any(d != data[code] for d in data.values()):
        return f"같은 요약서를 쓰는 코드의 추출 단위 파일이 서로 다름: {', '.join(found)}"
    source = data[code].get("출처") or {}
    if source.get("해시"):
        same = source["해시"] in (summary.get("해시"), summary.get("sha256"))
    else:
        same = source.get("문서") == summary.get("저장이름")
    if not same:
        return (f"추출 단위({code}{PIECES_SUFFIX})의 출처 문서({source.get('문서')})가 공시 수집 결과의 요약서"
                f"({summary.get('저장이름')})와 다름")
    pages_file = folder / f"{code}{PAGES_SUFFIX}"
    if not pages_file.exists():
        return f"쪽 글자 파일({code}{PAGES_SUFFIX})이 추출 단위 폴더에 없음"
    pages = {int(k): v for k, v in json.loads(pages_file.read_text(encoding="utf-8")).items()}
    try:
        return RR.load_pieces(data[code]), pages
    except (KeyError, TypeError, ValueError) as e:
        return f"추출 단위({code}{PIECES_SUFFIX})를 읽지 못함: {type(e).__name__} {e}"[:300]


def with_wait_table(pdf: Path, pages: dict[int, str], pieces: Sequence[RR.PieceView], layout: Layout) -> dict[int, str]:
    """특약별 면책기간 표가 따로 있는 요약서(Layout.wait_table. 현대해상)는 그 표를 칸 단위로 읽어(tables.wait_table) 특약 이름마다
    "<이름> <N>일면책" 줄을 그 쪽 글자 뒤에 붙인다(tables.wait_lines). 판정값의 면책근거쪽이 표 쪽이면 기계 검사
    (reader_rows.wait_days_on_page)가 이 줄에서 날수를 대조한다. 두 단으로 실린 표는 쪽 글자로 풀면 줄이 섞여 이름 옆의 날수를
    찾지 못한다. 다른 꼴의 요약서는 쪽 글자를 그대로 돌려준다."""
    if not getattr(layout, "wait_table", False):
        return pages
    names = [n for p in pieces for n in (p.names or (p.title,))]
    extra = tables.wait_lines(tables.wait_table(pdf, pages), names)
    return {p: (text + "\n" + extra[p] if p in extra else text) for p, text in pages.items()}


page_subset = tables.page_subset     # 지급단위근거가 가리키는 문서의 쪽 글자


def basis_pages(index: Sequence[Mapping[str, Any]], codes: Sequence[str], readings: Mapping[str, Mapping[str, Any]],
                docs: Path) -> tuple[dict[str, dict[int, str]], list[str]]:
    """판정값의 지급단위근거가 가리키는 요약서 밖 문서(사업방법서, 약관)의 쪽 글자와 주의.

    그 요약서를 쓰는 코드(codes)의 공시 수집 결과에서 그 문서를 찾아 가리킨 쪽만 뽑는다. 문서가 없으면 주의를 남기고,
    그 줄은 기계 검사(지급단위 구절없음)에 걸려 쓰지 않는다.
    """
    wanted: dict[str, set[int]] = {}
    for v in readings.values():
        basis = v.get("지급단위근거")
        if basis and basis["문서"] != "상품요약서":
            wanted.setdefault(basis["문서"], set()).add(basis["쪽"])
    out: dict[str, dict[int, str]] = {}
    notes: list[str] = []
    for kind, numbers in sorted(wanted.items()):
        entry = next((e for e in index if e.get("상품코드") in codes and e.get("문서") == kind), None)
        pdf = docs / f"{entry['저장이름']}.pdf" if entry else None
        if pdf is None or not pdf.exists():
            notes.append(f"{', '.join(codes)}: 지급단위근거의 {kind}가 공시 수집 결과에 없어 그 문서를 가리킨 줄은 쓰지 않음")
            continue
        out[kind] = page_subset(pdf, numbers)
    return out, notes


NAMED_YEARS = re.compile(r"(\d+)\s*년\s*갱신형")
NAMED_YEARS_AFTER = re.compile(r"\(갱신형_(\d+)년\)")        # 흥국화재: 이름 끝의 "(갱신형_10년)"


def renewal_years(pieces: Sequence[RR.PieceView], years: int | None, excluded: Sequence[str]) -> dict[str, int]:
    """조각의 갱신형 특약 이름마다 갱신주기년. 갱신형특약제외에 적은 특약(빈칸 무시)과 주기가 없으면 넣지 않는다.

    이름에 "(10년갱신형)"처럼 주기가 적혀 있으면 그 연수를 쓰고, "(갱신형)"만 있으면 대상 설정의 갱신형특약주기년(years)을 쓴다
    (2026-12-23. 한 상품에 10년갱신형과 20년갱신형 특약이 함께 있는 우체국암케어보험 2603 등. 그 전에는 모든 갱신형 특약에 years 하나를
    썼다). 이름에 주기가 없고 years 도 없으면 넣지 않는다."""
    banned = {RR._squash(n) for n in excluded}
    out = {}
    for p in pieces:
        for name in p.names or (p.title,):
            if not RR.renews(name, p) or RR._squash(name) in banned:
                continue
            named = NAMED_YEARS.search(name) or NAMED_YEARS_AFTER.search(name)
            mine = int(named.group(1)) if named else years
            if mine is not None:
                out[name] = mine
    return out


def products_of(targets: Mapping[str, Any]) -> dict[tuple[str, str], Mapping[str, Any]]:
    """(공시상품코드, 종형명) → 그 종형이 든 상품 설정."""
    return {(v["공시상품코드"], v["종형명"]): product for product in targets["상품"] for v in product["종형"]}


def kinds_of(targets: Mapping[str, Any]) -> dict[tuple[str, str], str]:
    """(공시상품코드, 종형명) → 대상 설정의 읽을종("2종"). 한 급부 표 안에 종별 값이 함께 있는 요약서(삼성생명)의 정밀비교
    종형에만 적는다. 적지 않은 종형은 넣지 않는다."""
    return {(v["공시상품코드"], v["종형명"]): v["읽을종"] for product in targets["상품"] for v in product["종형"]
            if v.get("읽을종")}


def stages_of(targets: Mapping[str, Any]) -> dict[tuple[str, str], list[str]]:
    """(공시상품코드, 종형명) → 대상 설정의 읽을단계(["최초계약", "보장형 계약"]). 한 특약 안에 계약 단계마다 표가 따로 있는
    요약서(교보생명)의 정밀비교 종형에만 적는다. 적지 않은 종형은 넣지 않는다."""
    return {(v["공시상품코드"], v["종형명"]): list(v["읽을단계"]) for product in targets["상품"] for v in product["종형"]
            if v.get("읽을단계")}


EXCLUDE_KEY = "제외특약"            # 종형 항목: 그 종형에 넣지 않는 특약 [{"특약명", "몇째"(선택), "근거"}]
RENAME_KEY = "특약명바로잡기"       # 상품 항목: [{"요약서특약명", "몇째"(선택), "특약명", "근거"}]
READ_KEY = "표읽기"                 # 상품 항목: 그 상품의 요약서만 켜는 표 읽기 보완(tables.READ_OPTIONS의 값)


def excluded_of(targets: Mapping[str, Any]) -> dict[tuple[str, str], list[Mapping[str, Any]]]:
    """(공시상품코드, 종형명) → 대상 설정 종형 항목의 제외특약. 적지 않은 종형은 넣지 않는다."""
    return {(v["공시상품코드"], v["종형명"]): list(v[EXCLUDE_KEY]) for product in targets["상품"] for v in product["종형"]
            if v.get(EXCLUDE_KEY)}


def _matching(pieces: Sequence[RR.PieceView], name: str, nth: int | None, what: str) -> list[RR.PieceView]:
    """이름(빈칸 무시)이 특별약관이나 특약명들 가운데 하나와 같은 추출 단위. nth를 주면 요약서 순서로 그 번째 하나만.
    찾지 못하면 ValueError(대상 설정의 오타로 아무 일도 하지 않고 지나가지 않게)."""
    key = RR._squash(name)
    hits = [p for p in pieces if key == RR._squash(p.title) or key in {RR._squash(n) for n in p.names}]
    if nth is not None:
        hits = hits[nth - 1:nth] if 0 < nth <= len(hits) else []
    if not hits:
        raise ValueError(f"{what}의 '{name}'{f' {nth}째' if nth else ''}이(가) 요약서 추출 단위에 없음")
    return hits


def drop_riders(pieces: Sequence[RR.PieceView], entries: Sequence[Mapping[str, Any]]) -> tuple[list[RR.PieceView], list[str]]:
    """대상 설정 종형 항목의 제외특약에 적은 특약의 추출 단위를 뺀다. (남은 추출 단위, 뺀 세부보장 번호).

    한 요약서에 여러 종이 함께 있고 종 전용 특약을 이름 끝의 표시((운전자), (비운전중))로만 구분하는 상품에서, 정밀비교 종형에
    다른 종 전용 특약이 들어가지 않게 한다. 이름이 같은 추출 단위가 여럿이면(종마다 따로 적은 의무부가 특약) "몇째"로 요약서
    순서의 하나만 고른다. 뺀 추출 단위의 추출 값은 행이 되지 않는다(검증 결과 파일에 있어도 된다)."""
    drop: set[int] = set()
    for e in entries:
        drop |= {p.index for p in _matching(pieces, e["특약명"], e.get("몇째"), EXCLUDE_KEY)}
    kept = [p for p in pieces if p.index not in drop]
    return kept, [c.number for p in pieces if p.index in drop for c in p.covers]


def rename_riders(pieces: Sequence[RR.PieceView], entries: Sequence[Mapping[str, Any]]) -> list[RR.PieceView]:
    """대상 설정 상품 항목의 특약명바로잡기대로 추출 단위의 특약 이름을 바꾼다. 행을 만들기 직전에만 쓴다(조각 지문은 원래
    추출 단위로 맞춘다).

    요약서 표의 특약 이름에 원문부터 오류가 있는 특약(사업방법서에는 갱신형인데 요약서 표 이름에 갱신형이 빠짐, 앞 행의 이름을
    그대로 되풀이해 적음, 이름 안의 "/" 때문에 특약 둘로 나뉘어 읽힘)을 사업방법서 이름 하나로 바꾼다. 세부보장 이름이 원래 특약
    이름과 같으면 세부보장 이름도 바꾼다. 특약ID와 급부ID는 바꾼 이름으로 만든다(처음 적재하는 상품에만 적는다. 이미 적재한
    상품에 적으면 ID가 바뀐다)."""
    out = list(pieces)
    for e in entries:
        for hit in _matching(out, e["요약서특약명"], e.get("몇째"), RENAME_KEY):
            old = {RR._squash(hit.title)} | {RR._squash(n) for n in hit.names}
            covers = tuple(replace(c, name=e["특약명"]) if RR._squash(c.name) in old else c for c in hit.covers)
            out[out.index(hit)] = replace(hit, title=e["특약명"], names=(e["특약명"],), covers=covers)
    return out


def renames_for(settings: Mapping[str, Any], excluded: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """상품 항목의 특약명바로잡기 가운데 이 종형에 쓸 것. 특약명바로잡기는 상품에, 제외특약은 종형에 적으므로, 이름을 바로잡을 특약이
    한 종형에서만 빠지면(신한라이프 간편심사형) 그 종형에는 바꿀 추출 단위가 없다. 그 항목만 뺀다. 이름이 같은 추출 단위 가운데
    하나만 뺀 제외특약("몇째")은 나머지가 남으므로 그대로 두고, 어디에도 없는 이름은 rename_riders가 전과 같이 멈춘다."""
    gone = {RR._squash(e["특약명"]) for e in excluded if e.get("몇째") is None}
    return [e for e in settings.get(RENAME_KEY) or [] if RR._squash(e["요약서특약명"]) not in gone]


def check_values(group: Group, lines: Sequence[Mapping[str, Any]], clash: set[str] | None = None) -> dict[str, dict[str, Any]]:
    """값 파일을 다시 읽은 조각과 맞춰 보고 행 만들기에 넣을 판정 값을 고른다. 쓰지 않을 줄은 group.reasons에 사유를 남긴다.
    clash는 값 파일 여럿에 서로 다른 줄로 나온 번호(merged_lines)다."""
    found = RR.covers_by_number(group.pieces)
    used = set(group.used)
    by_number = {line["번호"]: line for line in lines}
    for n in sorted(clash or ()):
        if n in used:
            group.reasons[n] = CLASH
    for n in group.used:
        if n not in by_number and n not in group.reasons:
            group.reasons[n] = NOT_IN_VALUES
    for n, line in by_number.items():
        if n not in found:
            group.reasons[n] = NOT_IN_PIECES
        elif n in used and RR.cover_fingerprint(*found[n]) != line.get("조각지문"):
            group.reasons[n] = CHANGED
    readings = RR.final_readings(lines, *READERS)
    for n, line in by_number.items():
        if n in used and n not in group.reasons and n not in readings:
            group.reasons[n] = WAITING
    return {n: v for n, v in readings.items() if n in used and n not in group.reasons}


def load(store: SheetStore, targets: dict[str, Any], index: list[dict[str, Any]], docs: Path,
         values: Mapping[str, Path], now: datetime, dry_run: bool = False, only: Sequence[str] | None = None,
         layout: Layout = tables.MERITZ, pieces_dir: Path | None = None) -> Loaded:
    """values: {공시상품코드: 값 파일}. 같은 요약서를 쓰는 종형들은 그 가운데 값 파일이 있는 코드의 값 파일을 모두 이어 쓴다
    (merged_lines. 메리츠화재는 요약서마다 값 파일이 하나, KB라이프생명은 형마다 하나).

    급부 행의 형식 오류는 그 행만 빼고 쓴다. 상품종형이나 특약에 형식 오류나 ID 겹침이 남거나 dry_run이면 쓰지 않는다.
    대상 설정의 종형에 읽을종이 있으면 그 종이 아닌 조각과 세부보장은 그 종형의 행을 만들지 않는다(variant_pieces). 값 파일에도
    그 줄은 없다(묶음 나누기가 같은 규칙으로 뺀다). 읽을단계가 있으면 적용범위가 다른 계약 단계인 세부보장도 행을 만들지 않는다
    (reader_rows.for_stages. 배치 나누기의 --stage와 같은 줄).

    문서로 행을 만드는 단계(build)와 시트에 맞춰 쓰는 단계(finish)로 나뉜다. 행 패키지(--rows-out)는 build의 결과이고,
    패키지로 쓰는 길(--rows-in)은 build 대신 패키지를 읽어 같은 finish를 거친다.
    """
    return finish(store, build(targets, index, docs, values, only, layout, pieces_dir), now, dry_run)


def build(targets: dict[str, Any], index: list[dict[str, Any]], docs: Path, values: Mapping[str, Path],
          only: Sequence[str] | None = None, layout: Layout = tables.MERITZ, pieces_dir: Path | None = None) -> Loaded:
    """문서와 값 파일로 행을 만든다. 시트를 읽지 않고 실행 시각을 쓰지 않는다(같은 입력이면 같은 행).
    가입 한도 잇기, 형식 검사, 작업 기록, 시트 쓰기는 finish가 한다.

    대상 설정에 "추출방식": "이중 추출" 표시가 있는 상품이 있으면 그 상품의 종형만 다룬다(variants.for_dual. 우체국은 제미나이
    배치로 적재한 기존 종형이 빠지고, 표시가 없으면 관문전용 종형이라도 종형 행을 다시 쓰지 않는다).
    pieces_dir를 주면 요약서 PDF에서 표를 다시 읽지 않고 그 폴더의 추출 단위 파일을 쓴다(local_pieces)."""
    report = Loaded()
    targets = variants.for_dual(targets)
    found, problems = variants.build(targets, index)
    report.notes += problems
    if only:
        found = [v for v in found if v.row["공시상품코드"] in only]
    product = products_of(targets)
    kind_of = kinds_of(targets)
    stage_of = stages_of(targets)
    exclude_of = excluded_of(targets)

    precise = [v for v in found if not v.gate_only]
    for v in found:
        if v.gate_only:
            report.rows["sys_상품종형"].append(v.row)
            report.gate_done.add(v.id)
    shared: dict[str, list[variants.Variant]] = {}
    for v in precise:
        if not (v.summary and v.summary.get("해시")):
            report.notes.append(f"{v.row['공시상품코드']} {v.row['종형명']}: 공시 수집 결과에 상품요약서가 없어 건너뜀")
            continue
        shared.setdefault(v.summary["해시"], []).append(v)

    for group_variants in shared.values():
        codes = list(dict.fromkeys(v.row["공시상품코드"] for v in group_variants))
        same_file = [e["상품코드"] for e in index if e.get("해시") == group_variants[0].summary["해시"]]
        # 그 요약서를 쓰는 코드 가운데 값 파일이 있는 코드 모두(형마다 코드와 값 파일이 따로인 상품은 둘 이상)
        with_values = [c for c in dict.fromkeys(codes + same_file) if c in values and values[c].exists()]
        code = "+".join(with_values) or None
        first = group_variants[0]
        if code is None:
            report.notes.append(f"{', '.join(codes)}: 값 파일이 없어 급부를 쓰지 않음")
            continue
        group = Group(code, group_variants)
        if pieces_dir is not None:
            got = local_pieces(pieces_dir, list(dict.fromkeys(codes + same_file)), first.summary)
            if isinstance(got, str):
                report.notes.append(f"{', '.join(codes)}: {got}. 급부를 쓰지 않음")
                continue
            group.pieces, pages = got
        else:
            pdf = docs / f"{first.summary['저장이름']}.pdf"
            if not pdf.exists():
                report.notes.append(f"{', '.join(codes)}: 상품요약서 PDF({pdf.name})가 없어 급부를 쓰지 않음")
                continue
            options = product[(first.row["공시상품코드"], first.row["종형명"])].get(READ_KEY)
            group.pieces, pages = read_pieces(pdf, tables.with_options(layout, options) if options else layout)
            pages = with_wait_table(pdf, pages, group.pieces, layout)
            pages = tables.with_wait_marks(pdf, pages, group.pieces, layout,
                                           tables.wait_pairs(product[(first.row["공시상품코드"], first.row["종형명"])]))
        if getattr(layout, "column_lists", False):
            # 롯데손해보험: 셀에 없는 면책 날수를 PDF의 지급제한 절 목록에서 읽는다. 추출 단위를 파일에서 읽을 때도(--pieces) 목록은 파일에 없으므로 PDF를 연다
            pdf = docs / f"{first.summary['저장이름']}.pdf"
            if pdf.exists():
                pages = lotteins.with_start_lists(pdf, pages, [n for p in group.pieces for n in (p.names or (p.title,))], layout)
            else:
                report.notes.append(f"{', '.join(codes)}: 상품요약서 PDF({pdf.name})가 없어 지급제한 절의 특약 목록을 읽지 않음(목록에만 면책 날수가 있는 "
                                    "행은 기계 검사로 빠진다)")
        if getattr(layout, "form_names", False):
            # 한화손해보험: 급부 표 밖의 면책과 감액 표를 PDF에서 읽는다. 추출 단위를 파일에서 읽을 때도(--pieces) 표는 파일에 없으므로 PDF를 연다
            pdf = docs / f"{first.summary['저장이름']}.pdf"
            if pdf.exists():
                pages = hanwhafire.with_guides(pdf, pages, group.pieces, layout)
            else:
                report.notes.append(f"{', '.join(codes)}: 상품요약서 PDF({pdf.name})가 없어 급부 표 밖의 면책과 감액 표를 읽지 않음(그 표에만 면책 날수가 "
                                    "있는 행은 기계 검사로 빠진다)")
        # 표 밖의 면책 각주를 따로 읽는 회사(Layout.wait_notes)는 그 날수를 줄로 붙인다. 교차 검증(compare_readers.py)과 같은 글자다
        pages = tables.with_wait_notes(pages, [n for p in group.pieces for n in (p.names or (p.title,))], layout)
        # 급부 표와 면책 문단이 이름을 다르게 적은 특약의 짝(대상 설정의 면책문단특약명짝. 흥국화재). 다른 회사는 그대로다
        pages = heungkukfire.with_pairs(pages, layout, product[(first.row["공시상품코드"], first.row["종형명"])],
                                        [n for p in group.pieces for n in (p.names or (p.title,))])
        # 면책 날수의 근거가 요약서가 아닌 문서의 특약별 안내에만 있는 특약(대상 설정의 면책안내). 교차 검증과 같은 함수로 읽는다
        waits, notes = wait_guide.read(product[(first.row["공시상품코드"], first.row["종형명"])], index,
                                       list(dict.fromkeys(codes + same_file)), docs, group.pieces, layout)
        group.pieces = nhlife.with_starts(RR.for_layout(wait_guide.attach(group.pieces, waits), layout, pages), layout)
        group.pieces = dongyang.attach(group.pieces, layout)
        group.pieces = metlife.with_rules(group.pieces, layout)
        group.pieces = heungkuklife.with_rules(group.pieces, layout)
        group.pieces = heungkukfire.with_rules(group.pieces, layout, pages)
        group.pieces = lotteins.with_rules(group.pieces, layout)
        group.pieces = hanwhafire.with_rules(group.pieces, layout, pages)
        report.notes += notes
        chosen: dict[str, list[RR.PieceView]] = {}
        in_variant: set[str] = set()
        cut: list[str] = []
        staged: list[str] = []
        outside: list[str] = []
        for v in group_variants:
            key = (v.row["공시상품코드"], v.row["종형명"])
            if key in kind_of:
                group.kinds[v.row["종형명"]] = kind_of[key]
            chosen[v.id], dropped, _ = variant_pieces(group.pieces, v.row["종형명"], layout, kind_of.get(key))
            if product[key].get(dongyang.TWIN_KEY):
                # 급부가 같은 특약을 두 이름으로 적는 요약서(동양생명의 L1과 L2): 표시가 있는 쪽은 행을 만들지 않는다
                chosen[v.id], gone = dongyang.drop_twins(chosen[v.id], product[key][dongyang.TWIN_KEY])
                outside += gone
                report.notes.append(f"{key[0]} {key[1]}: {dongyang.TWIN_KEY}({product[key][dongyang.TWIN_KEY]['표시']})로 뺀 세부보장 {len(gone)}건")
            if key in stage_of:
                # 계약 단계 표가 따로 있는 요약서: 읽을 단계가 아닌 줄은 행을 만들지 않는다(배치 나누기의 --stage와 같은 줄)
                group.stages[v.row["종형명"]] = stage_of[key]
                chosen[v.id], gone, _ = RR.for_stages(chosen[v.id], stage_of[key], getattr(layout, "kind", None) is not None)
                staged += gone
            if key in exclude_of:
                # 한 요약서에 다른 종 전용 특약이 함께 있는 상품: 그 특약은 이 종형의 행을 만들지 않는다
                chosen[v.id], gone = drop_riders(chosen[v.id], exclude_of[key])
                outside += gone
                report.notes.append(f"{key[0]} {key[1]}: {EXCLUDE_KEY}으로 뺀 추출 단위 {len(exclude_of[key])}건, "
                                    f"세부보장 {len(gone)}건")
            chosen[v.id] = nhlife.with_renewal(chosen[v.id], layout, v.row["갱신유형"] == "갱신")
            in_variant |= {c.number for p in chosen[v.id] for c in p.covers}
            cut += dropped
            if getattr(layout, "kind", None) is not None and key not in kind_of:
                lost = sum(RR.segment_kind(p.segment) is not None for p in group.pieces) - sum(
                    RR.segment_kind(p.segment) is not None for p in chosen[v.id])
                if lost:
                    report.notes.append(f"{key[0]} {key[1]}: 대상 설정에 읽을종이 없어 종이 있는 추출 단위 {lost}건을 이 종형에 넣지 않음")
        group.used = [c.number for p in group.pieces for c in p.covers if c.number in in_variant]
        group.out_of_kind = [n for n in dict.fromkeys(cut) if n not in in_variant]
        group.out_of_stage = [n for n in dict.fromkeys(staged) if n not in in_variant]
        group.out_of_variant = [n for n in dict.fromkeys(outside) if n not in in_variant]
        lines, clash = merged_lines([values[c] for c in with_values])
        readings = check_values(group, lines, clash)
        other, notes = basis_pages(index, list(dict.fromkeys(codes + same_file)), readings, docs)
        report.notes += notes
        report.groups.append(group)
        for v in group_variants:
            mine = chosen[v.id]
            settings = product[(v.row["공시상품코드"], v.row["종형명"])]
            mine = variant_names(mine, v, layout)
            fixes = renames_for(settings, exclude_of.get((v.row["공시상품코드"], v.row["종형명"])) or [])
            if fixes:
                # 요약서 표의 이름에 원문부터 오류가 있는 특약: 사업방법서 이름으로 행을 만든다(조각 지문은 위에서 원래 추출 단위로 맞췄다)
                mine = rename_riders(mine, fixes)
                report.notes.append(f"{v.row['공시상품코드']} {v.row['종형명']}: {RENAME_KEY}로 이름을 바꾼 추출 단위 "
                                    f"{len(fixes)}건")
            banned = [x["특약명"] for x in settings.get("갱신형특약제외") or []]
            built = RR.build_rows(v.id, mine, readings, renewal_years(mine, v.plain_renewal_years, banned), pages, other)
            main_renewal(built.riders, v)
            report.rows["sys_상품종형"].append(v.row)
            report.rows["sys_특약"] += built.riders
            report.rows["sys_급부"] += built.benefits
            report.no_amount.update(no_amount_reasons(built, readings, group.pieces))
            report.done.add(v.id)
            _account(report, group, v, mine, built, banned)
            rowed = {n for nums in built.numbers.values() for n in nums}
            group.cut_cleared.update({n: why for n, why in built.cut_cleared.items() if n in rowed})
        if group.cut_cleared:
            report.notes.append(cut_cleared_note(group))

    # 같은 ID로 내용까지 같은 행은 하나만 남긴다. 형식 검사보다 먼저 해야 한다. 그러지 않으면 기본키 중복으로 둘 다 빠진다
    for tab in TABS_WRITTEN:
        job._drop_repeats(tab, report)
    report.clashes = {tab: sorted(k for k, n in collections.Counter(r[key] for r in report.rows[tab]).items() if n > 1)
                      for tab, key in (("sys_상품종형", "종형ID"), ("sys_특약", "특약ID"), ("sys_급부", "급부ID"))}
    report.clashes = {t: ids for t, ids in report.clashes.items() if ids}
    for g in report.groups:
        for v in g.variants:
            report.cover_names.setdefault(v.row["공시상품명"], []).append(v.id)
    return report


def finish(store: SheetStore, report: Loaded, now: datetime, dry_run: bool = False) -> Loaded:
    """build(또는 행 패키지)의 행을 시트에 맞춰 쓴다. 시트에 있던 가입 한도를 잇고, 형식 검사에 걸린 급부 행을 빼고, 작업 기록
    (금액 없는 급부의 추출 기록, 검토 대기 풀기, 종형별 다시 뽑음 기록)을 만들고, 시트에서 빠지는 행을 센다."""
    sheet = store.read(["sys_특약", "sys_급부", "sys_상품종형", "sys_작업로그"])
    on_sheet = {r["특약ID"]: r for r in sheet["sys_특약"]}
    for r in report.rows["sys_특약"]:       # 표는 가입 한도를 모른다. 시트에 있던 값을 잇는다(job.run과 같다)
        old = on_sheet.get(r["특약ID"], {})
        r.update({c: old.get(c) for c in job.LIMIT_COLUMNS if r.get(c) is None})
    _drop_bad_benefits(report, now)

    log = WorkLog(now, "sys_급부")
    no_amount_logs(log, report)
    coverage = [row for name, vids in report.cover_names.items() for row in R.coverage_logs(now, vids, name)]
    # 쓴 뒤의 시트에서 검토 대기로 보일 줄(시트에서 검토 대기였던 줄 따위)에 판정 통과를 남긴다. 화면과 재추출은 가장 나중 실행만 본다
    touched = report.done | report.gate_done
    after = [r for r in sheet["sys_상품종형"] if r["종형ID"] not in touched] + report.rows["sys_상품종형"]
    waiting = R.pending_benefits(report.rows["sys_급부"], report.rows["sys_특약"], after, sheet["sys_작업로그"] + coverage)
    for bid in sorted(waiting):
        log.add("판정", bid, "통과", "교차 확인: 두 판독이 같거나 원문 대조로 판정을 마친 값. 앞선 검토 대기를 풂", model=MODEL)
    report.logs += log.rows + coverage

    old_riders = {r["특약ID"] for r in sheet["sys_특약"] if r["종형ID"] in report.done}
    new_ids = {tab: {r[key] for r in report.rows[tab]} for tab, key in (("sys_특약", "특약ID"), ("sys_급부", "급부ID"))}
    report.dropped = {"sys_특약": len(old_riders - new_ids["sys_특약"]),
                      "sys_급부": len({r["급부ID"] for r in sheet["sys_급부"] if r["특약ID"] in old_riders} - new_ids["sys_급부"])}

    report.errors = {tab: e for tab in TABS_WRITTEN if (e := check_rows(tab, report.rows[tab]))}
    if report.clashes:
        report.notes.append(f"ID 겹침이 있어 쓰지 않음: {report.clashes}")
    if report.errors or report.clashes or not (report.done or report.gate_done) or dry_run:
        return report
    try:
        if report.done:
            store.replace_variants({t: [r for r in report.rows[t] if _variant_of(r, report) in report.done]
                                    for t in TABS_WRITTEN}, report.done, only=TABS_WRITTEN)
        if report.gate_done:
            store.replace_variants({"sys_상품종형": [r for r in report.rows["sys_상품종형"] if r["종형ID"] in report.gate_done]},
                                   report.gate_done, only=GATE_TABS)
        store.append("sys_작업로그", report.logs)
    except Exception as e:  # noqa: BLE001  읽은 결과는 호출한 쪽이 파일로 남길 수 있게 돌려준다
        report.write_error = f"{type(e).__name__}: {str(e)[:300]}"
        report.notes.append(f"시트에 쓰지 못함: {report.write_error}")
        return report
    report.written = True
    return report


NO_AMOUNT_COLUMN = "지급기준구분"


def cut_cleared_note(group: Group) -> str:
    """금액 없는 급부 행이 된 행없음 판독 가운데 감액을 비운 건수와 사유별 건수(사유의 앞머리만. 원문 글자는 넣지 않는다)."""
    kinds = collections.Counter(why.split(":", 1)[0].split("(", 1)[0].strip() for why in group.cut_cleared.values())
    return (f"{group.code}: 금액 없는 급부 행의 감액을 비운 행없음 판독 {len(group.cut_cleared)}건("
            + ", ".join(f"{k} {n}건" for k, n in kinds.most_common()) + ")")


def no_amount_logs(log: WorkLog, report: Loaded) -> None:
    """금액 없는 급부: 판독의 세부 사유는 시트 값이 아니라 작업 기록(작업단계 추출, 대상열 지급기준구분)에 남긴다."""
    for b in report.rows["sys_급부"]:
        if b["급부ID"] in report.no_amount and b.get("지급기준구분") in NO_AMOUNT_BASES:
            log.add("추출", b["급부ID"], "통과", report.no_amount[b["급부ID"]], model=MODEL, column=NO_AMOUNT_COLUMN,
                    after=b["지급기준구분"])


def no_amount_reasons(built: RR.Built, readings: Mapping[str, Mapping[str, Any]],
                      pieces: Sequence[RR.PieceView]) -> dict[str, str]:
    """금액 없는 급부ID → 작업 로그 사유. "판독 사유 회차별지급률, 번호 R012-3, 내용 지문 a1b2c3d4e5f6" 꼴이다.

    급부 하나에 번호가 여럿(이름과 값이 같은 줄)이면 번호마다 이어 적는다. 원문 글자는 싣지 않는다(지문만).
    """
    covers = RR.covers_by_number(pieces)
    out = {}
    for b in built.benefits:
        if b.get("지급기준구분") not in NO_AMOUNT_BASES:
            continue
        parts = []
        for n in built.numbers.get(b["급부ID"], ()):
            kind = (readings.get(n) or {}).get("행없음사유") or ""
            mark = RR.content_fingerprint(covers[n][1]) if n in covers else ""
            parts.append(f"판독 사유 {kind}, 번호 {n}, 내용 지문 {mark}")
        out[b["급부ID"]] = "; ".join(parts)
    return out


def _variant_of(row: Mapping[str, Any], report: Loaded) -> str | None:
    if "종형ID" in row:
        return row["종형ID"]
    owner = {r["특약ID"]: r["종형ID"] for r in report.rows["sys_특약"]}
    return owner.get(row.get("특약ID"))


def _account(report: Loaded, group: Group, v: variants.Variant, pieces: Sequence[RR.PieceView], built: RR.Built,
             banned: Sequence[str]) -> None:
    """한 종형의 행 수와, 그 요약서에서 쓰지 않은 줄의 사유. 사유는 줄마다 하나다(앞서 남긴 사유가 먼저다)."""
    written = {n for nums in built.numbers.values() for n in nums}
    group.written |= written
    banned_keys = {RR._squash(n) for n in banned}
    excluded = [n for n in built.skipped_riders if RR._squash(n) in banned_keys]
    if excluded:
        report.excluded.setdefault(group.code, [])
        report.excluded[group.code] += [n for n in excluded if n not in report.excluded[group.code]]
    for p in pieces:
        names = p.names or (p.title,)
        for c in p.covers:
            n = c.number
            if n in group.reasons or n in written:
                continue
            if n in built.skipped:
                why = built.skipped[n]
                group.reasons[n] = NO_ROW if why.startswith("스키마가 담지 못하는 꼴") else why
            elif all(name in built.skipped_riders for name in names):
                group.reasons[n] = EXCLUDED if all(RR._squash(x) in banned_keys for x in names) else NO_YEARS
    for n, info in built.no_rows.items():
        report.no_rows[f"{group.code} {n}"] = info
    report.counts[v.id] = {"공시상품코드": v.row["공시상품코드"], "종형명": v.row["종형명"], "특약": len(built.riders),
                           "급부": len(built.benefits), "갱신형특약제외": len(excluded)}


def reason_counts(group: Group) -> collections.Counter:
    """쓰지 않은 줄의 사유별 수. 급부 행이 된 줄(같은 줄이 다른 특약 이름으로는 행이 된 경우)은 세지 않는다."""
    kinds = collections.Counter()
    used = set(group.used)
    for n, why in group.reasons.items():
        if n in group.written or n not in used:
            continue
        kinds[why.split(":", 1)[0].split("(", 1)[0].strip()] += 1
    return kinds


def no_amount_counts(report: Loaded) -> collections.Counter:
    """쓸 급부 행 가운데 금액 없는 급부(지급기준구분이 차등지급, 실손보상, 분할지급, 현물급부)의 값별 수."""
    return collections.Counter(r["지급기준구분"] for r in report.rows["sys_급부"] if r.get("지급기준구분") in NO_AMOUNT_BASES)


def markdown(report: Loaded) -> str:
    """실행 요약. 조각의 문장은 싣지 않는다."""
    head = ["| 공시상품코드 | 종형명 | 특약 | 급부 |", "| --- | --- | --- | --- |"]
    rows = [f"| {c['공시상품코드']} | {c['종형명']} | {c['특약']} | {c['급부']} |" for c in report.counts.values()]
    total = {k: sum(c[k] for c in report.counts.values()) for k in ("특약", "급부")}
    rows.append(f"| 합계 | 정밀비교 종형 {len(report.counts)} | {total['특약']} | {total['급부']} |")
    out = f"종형 행 {len(report.rows['sys_상품종형'])} (정밀비교 {len(report.done)}, 관문전용 {len(report.gate_done)})\n\n"
    out += "\n".join(head + rows) + "\n\n"
    for g in report.groups:
        kinds = reason_counts(g)
        out += (f"{g.code} 요약서: 정밀비교 종형에 드는 세부보장 {len(g.used)}줄, 급부 행이 된 줄 {len(g.written & set(g.used))}, "
                f"쓰지 않은 줄 {sum(kinds.values())}\n")
        if g.kinds:
            out += (f"- 읽을 종({', '.join(sorted(set(g.kinds.values())))})이 아니어서 뺀 세부보장: {len(g.out_of_kind)}줄"
                    "(정밀비교 종형에 드는 줄로 세지 않음)\n")
        if g.stages:
            names = sorted({s for stages in g.stages.values() for s in stages})
            out += (f"- 읽을 계약 단계({', '.join(names)})가 아니어서 뺀 세부보장: {len(g.out_of_stage)}줄"
                    "(정밀비교 종형에 드는 줄로 세지 않음)\n")
        if g.out_of_variant:
            out += f"- {EXCLUDE_KEY}으로 뺀 세부보장: {len(g.out_of_variant)}건(정밀비교 종형에 드는 행으로 세지 않음)\n"
        out += "".join(f"- {k}: {n}\n" for k, n in kinds.most_common())
        held = sorted((n for n, why in g.reasons.items() if why.startswith(RR.HOLD) and n not in g.written), key=RR._order)
        if held:
            out += f"- 보류한 줄: {', '.join(held)}\n"
        if report.excluded.get(g.code):
            out += f"- 갱신형특약제외로 뺀 특약 {len(report.excluded[g.code])}개\n"
        out += "\n"
    bases = no_amount_counts(report)
    if bases:
        out += (f"금액 없는 급부(행없음 줄이 된 행): {sum(bases.values())}행 ("
                + ", ".join(f"{k} {n}" for k, n in bases.most_common()) + ")\n")
    out += f"ID 겹침: {report.clashes or '없음'}\n"
    out += f"형식 오류: {sum(len(e) for e in report.errors.values()) if report.errors else 0}행\n"
    out += f"시트에 있었는데 이번에 빠지는 행: 특약 {report.dropped.get('sys_특약', 0)}, 급부 {report.dropped.get('sys_급부', 0)}\n"
    out += f"작업 기록: {len(report.logs)}행 (호출모델 '{MODEL}')\n"
    if report.notes:
        out += "\n주의\n" + "\n".join(f"- {n}" for n in report.notes) + "\n"
    return out


def result_of(report: Loaded) -> dict[str, Any]:
    """--result 파일. 조각의 문장은 싣지 않는다(번호, 수, 사유의 앞머리만)."""
    return {
        "종형": report.counts,
        "종형 행": len(report.rows["sys_상품종형"]), "관문전용 종형": sorted(report.gate_done),
        "쓰지 않은 줄": {g.code: dict(reason_counts(g)) for g in report.groups},
        "쓰지 않은 줄 번호": {g.code: {n: why.split(":", 1)[0] for n, why in sorted(g.reasons.items(), key=lambda x: RR._order(x[0]))
                                     if n not in g.written and n in set(g.used)} for g in report.groups},
        **({"읽을 종이 아니어서 뺀 줄": {g.code: len(g.out_of_kind) for g in report.groups if g.kinds}}
           if any(g.kinds for g in report.groups) else {}),
        **({"읽을 단계가 아니어서 뺀 줄": {g.code: len(g.out_of_stage) for g in report.groups if g.stages}}
           if any(g.stages for g in report.groups) else {}),
        "금액 없는 급부": dict(no_amount_counts(report).most_common()),
        "갱신형특약제외": report.excluded, "ID 겹침": report.clashes, "형식 오류": report.errors,
        "시트에서 빠지는 행": report.dropped, "주의": report.notes, "기록 행 수": len(report.logs), "시트에 씀": report.written,
    }


PACKAGE_TABS = TABS_WRITTEN          # 급부 패키지의 행 탭(종형, 특약, 급부)
_UNSTAMPED = datetime(2000, 1, 1, tzinfo=KST)   # 패키지의 작업 기록을 만들 때만 쓰는 시각. 로그ID와 실행일시는 비워 둔다


def package_of(report: Loaded, org: str, targets: Path, value_files: Sequence[Path], index: Sequence[Mapping[str, Any]],
               root: Path = ROOT) -> dict[str, Any]:
    """build의 결과를 행 패키지로. 시트에 맞추는 일(가입 한도 잇기, 형식 검사, 검토 대기 풀기, 종형별 다시 뽑음 기록)은 쓸 때
    finish가 한다. 작업 기록은 금액 없는 급부의 추출 기록만 담고, 로그ID와 실행일시는 비운다(쓸 때 채운다)."""
    rows = {t: copy.deepcopy(report.rows[t]) for t in PACKAGE_TABS}
    log = WorkLog(_UNSTAMPED, "sys_급부")
    no_amount_logs(log, report)
    logs = [{**r, "로그ID": None, "실행일시": None} for r in log.rows]
    return {
        **P.header(P.BENEFITS, org, targets, value_files, index, root),
        "행수": {**{t: len(rows[t]) for t in PACKAGE_TABS}, "sys_작업로그": len(logs)},
        "정밀비교종형": sorted(report.done), "관문전용종형": sorted(report.gate_done),
        "다시뽑은종형": report.cover_names,
        "종형별": report.counts, "갱신형특약제외": report.excluded,
        "쓰지않은줄": {g.code: dict(reason_counts(g)) for g in report.groups},
        "주의": report.notes,
        "행": rows, "작업로그": logs,
    }


def from_package(package: Mapping[str, Any]) -> Loaded:
    """행 패키지를 finish에 넣을 Loaded로. 행의 형식 검사는 finish가 하고, ID 겹침은 여기서 다시 센다(패키지 값을 믿지 않는다)."""
    report = Loaded()
    rows = package.get("행") or {}
    for t in PACKAGE_TABS:
        if not isinstance(rows.get(t), list):
            raise P.PackageError(f"행 패키지에 {t} 행이 없음")
        report.rows[t] = copy.deepcopy(rows[t])
    logs = package.get("작업로그") or []
    P.check_counts(package, {**{t: len(report.rows[t]) for t in PACKAGE_TABS}, "sys_작업로그": len(logs)})
    report.done = set(package.get("정밀비교종형") or [])
    report.gate_done = set(package.get("관문전용종형") or [])
    on_rows = {r.get("종형ID") for r in report.rows["sys_상품종형"]}
    if not (report.done | report.gate_done) <= on_rows:
        raise P.PackageError(f"행 패키지의 종형 목록에 종형 행이 없는 종형이 있음: {sorted((report.done | report.gate_done) - on_rows)}")
    report.cover_names = {k: list(v) for k, v in (package.get("다시뽑은종형") or {}).items()}
    report.counts = dict(package.get("종형별") or {})
    report.excluded = dict(package.get("갱신형특약제외") or {})
    report.no_amount = {r["대상행ID"]: r["사유"] for r in logs if r.get("작업단계") == "추출" and r.get("대상열") == NO_AMOUNT_COLUMN}
    report.notes = list(package.get("주의") or [])
    report.clashes = {tab: sorted(k for k, n in collections.Counter(r.get(key) for r in report.rows[tab]).items() if n > 1)
                      for tab, key in (("sys_상품종형", "종형ID"), ("sys_특약", "특약ID"), ("sys_급부", "급부ID"))}
    report.clashes = {t: ids for t, ids in report.clashes.items() if ids}
    return report


def read_package(path: Path, org: str, targets: Path, root: Path = ROOT) -> Loaded:
    """행 패키지를 읽어 체크아웃된 저장소와 맞춰 본다(row_package.read). 그 회사의 값 파일 묶음이 패키지를 만들 때와 같아야 한다."""
    try:
        head = json.loads(Path(path).read_text(encoding="utf-8"))
        codes = {d.get("상품코드") for d in head.get("문서") or []}
    except (OSError, ValueError, AttributeError, TypeError):
        codes = set()                   # 읽지 못하는 패키지는 row_package.read가 사유를 들어 멈춘다
    expected = [p for p in default_values(org, [{"상품코드": c} for c in codes], root / "data" / "crosscheck").values()
                if p.exists()]
    report = from_package(P.read(path, P.BENEFITS, org, targets, root, expected))
    data = json.loads(Path(targets).read_text(encoding="utf-8"))
    outside = outside_dual(data, {r.get("종형ID") for t in ("sys_상품종형", "sys_특약") for r in report.rows[t]}
                           | report.done | report.gate_done)
    riders = {r.get("특약ID") for r in report.rows["sys_특약"]}
    stray = sorted({str(b.get("급부ID")) for b in report.rows["sys_급부"] if b.get("특약ID") not in riders}
                   ) if variants.has_dual(data) else []
    if outside or stray:
        raise P.PackageError(f"행 패키지에 이중 추출 대상이 아닌 종형의 행이 있음: 종형 {outside}, 특약이 패키지에 없는 급부 "
                             f"{stray[:5]}")
    report.package = str(path)
    return report


def outside_dual(targets: Mapping[str, Any], variant_ids: set[Any]) -> list[str]:
    """대상 설정에 이중 추출 표시가 있을 때(우체국), 표시가 있는 상품의 종형이 아닌 종형ID. 표시가 없으면 빈 목록이다.
    제미나이 배치로 적재한 종형의 행을 패키지로 다시 쓰지 않게 읽을 때 막는다."""
    if not variants.has_dual(dict(targets)):
        return []
    return sorted(str(v) for v in variant_ids - variants.variant_ids(variants.for_dual(dict(targets))))


def parse(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--docs", type=Path, help="fetch_disclosure.py의 결과 폴더(index.json과 요약서 PDF). --rows-in이 없으면 꼭 준다")
    p.add_argument("--targets", type=Path, default=TARGETS)
    p.add_argument("--values", action="append", default=[], metavar="코드=경로",
                   help="공시상품코드의 값 파일. 비우면 data/crosscheck/<회사>_<코드>_benefits_2reader.jsonl")
    p.add_argument("--org", default=tables.MERITZ.name, choices=ORGS,
                   help="요약서 급부 표의 꼴(회사). 값 파일 이름의 앞머리이기도 하다. epost는 --pieces로만 행을 만든다")
    p.add_argument("--pieces", type=Path, metavar="폴더",
                   help="요약서 PDF에서 표를 다시 읽지 않고 이 폴더의 추출 단위(<공시상품코드>_pieces.json)와 쪽 글자"
                        "(<공시상품코드>_pagetext.json)를 쓴다. --org epost, miraeasset은 꼭 준다")
    p.add_argument("--only", action="extend", nargs="+", help="이 공시상품코드의 종형만 처리")
    p.add_argument("--dry-run", action="store_true", help="시트에 쓰지 않는다")
    p.add_argument("--snapshot", type=Path, help="시트 대신 이 사본 폴더를 읽는다. 시트에 쓰지 않는다")
    p.add_argument("--result", type=Path, help="종형별 줄 수와 쓰지 않은 줄의 사유를 JSON으로 남길 경로")
    p.add_argument("--rows", type=Path, help="만들어질 행과 행없음 줄의 정보를 JSON으로 남길 경로(원문 구절 열이 들어 있음)")
    p.add_argument("--rows-out", type=Path, metavar="패키지",
                   help="문서로 만든 행을 행 패키지로 남긴다(보통 data/backfill_rows/<회사>_benefits.json). 시트에 쓰지 않는다")
    p.add_argument("--rows-in", type=Path, metavar="패키지",
                   help="문서 없이 이 행 패키지의 행을 검증해 쓴다(--docs, --only, --values와 함께 쓰지 않는다)")
    args = p.parse_args(argv)
    if args.rows_in and (args.docs or args.only or args.values or args.rows_out or args.pieces):
        p.error("--rows-in은 --docs, --only, --values, --rows-out, --pieces와 함께 쓰지 않습니다")
    if not args.rows_in and not args.docs:
        p.error("--docs나 --rows-in이 필요합니다")
    if args.rows_out and args.only:
        p.error("행 패키지는 회사 전체를 담습니다. --rows-out은 --only와 함께 쓰지 않습니다")
    if args.docs and needs_pieces(args.org) and not args.pieces:
        p.error(f"--org {args.org}는 요약서 표를 PDF에서 읽지 못합니다. 추출 단위 폴더(--pieces)를 주세요")
    return args


def scoped_index(targets: Mapping[str, Any], index: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """대상 설정에 이중 추출 표시가 있으면(우체국) 공시 수집 결과에서 표시가 있는 상품의 코드만 남긴다. 행 패키지의 문서 목록과
    --rows-in이 찾는 값 파일 묶음이 그 코드로만 정해진다. 표시가 없는 대상 설정(초기 적재 회사)은 그대로 둔다."""
    if not variants.has_dual(targets):
        return index
    scope = variants.codes_of(variants.for_dual(targets))
    return [e for e in index if e.get("상품코드") in scope]


def default_values(org: str, index: list[dict[str, Any]], folder: Path = CROSSCHECK) -> dict[str, Path]:
    codes = {e["상품코드"] for e in index}
    return {c: folder / f"{org}_{c}_benefits_2reader.jsonl" for c in sorted(codes)}


def main(argv: list[str] | None = None) -> int:
    args = parse(argv)
    dry_run = args.dry_run or bool(args.snapshot) or bool(args.rows_out)
    if args.snapshot:
        store = snapshot_store(args.snapshot)
    else:
        has_sheet = bool(os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON") and os.environ.get("SPREADSHEET_ID"))
        if not has_sheet and not dry_run:
            print("시트 접속 정보가 없어 건너뜁니다. 흐름만 보려면 --dry-run이나 --snapshot을 붙이세요.")
            return 0
        if has_sheet:
            from postlife.sheets_io import RestBackend

            store = SheetStore(RestBackend.from_env())
        else:
            store = SheetStore(MemoryBackend())
    if args.rows_in:
        try:
            built = read_package(args.rows_in, args.org, args.targets)
        except P.PackageError as e:
            print("행 패키지를 쓰지 않고 멈춥니다:", e)
            return 1
        built.notes.insert(0, f"행 패키지 {args.rows_in}에서 읽음(문서를 받지 않음)")
    else:
        targets = json.loads(args.targets.read_text(encoding="utf-8"))
        index = scoped_index(targets, json.loads((args.docs / "index.json").read_text(encoding="utf-8")))
        values = default_values(args.org, index)
        for item in args.values:
            code, _, path = item.partition("=")
            values[code] = Path(path)
        built = build(targets, index, args.docs, values, only=args.only, layout=layout_of(args.org),
                      pieces_dir=args.pieces)
        if args.rows_out:
            try:
                package = package_of(built, args.org, args.targets, [p for p in values.values() if p.exists()], index)
            except P.PackageError as e:
                print("행 패키지를 만들지 못했습니다:", e)
                return 1
            dry_run = True
    report = finish(store, built, datetime.now(KST), dry_run=dry_run)

    text = markdown(report)
    print(text)
    if args.result:
        args.result.parent.mkdir(parents=True, exist_ok=True)
        args.result.write_text(json.dumps(result_of(report), ensure_ascii=False, indent=1), encoding="utf-8")
    if args.rows:
        args.rows.parent.mkdir(parents=True, exist_ok=True)
        args.rows.write_text(json.dumps({"행": report.rows, "작업로그": report.logs, "행없음": report.no_rows},
                                        ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write("## 두 판독 급부 적재 (교차 확인)\n\n" + text)
    if report.write_error:
        print("시트에 쓰지 못했습니다:", report.write_error)
        return 1
    if report.errors or report.clashes:
        print("형식 검사나 ID 겹침에 걸려 시트에 쓰지 않았습니다:",
              json.dumps({"형식": report.errors, "겹침": report.clashes}, ensure_ascii=False)[:2000])
        return 1
    if not (report.done or report.gate_done):
        print("처리한 종형이 없습니다.")
        return 1
    if args.rows_out:
        P.write(args.rows_out, package)
        print(f"행 패키지를 씀: {args.rows_out} ({json.dumps(package['행수'], ensure_ascii=False)})")
        return 0
    if report.written:
        rows = report.rows
        print(f"시트에 씀: 종형 {len(rows['sys_상품종형'])}, 특약 {len(rows['sys_특약'])}, 급부 {len(rows['sys_급부'])}, "
              f"기록 {len(report.logs)}행")
    else:
        print("시트에 쓰지 않았습니다(--dry-run 또는 --snapshot).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
