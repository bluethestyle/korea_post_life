"""타사가 담보를 보장하는지 확인하지 못한 조합의 목록(2026-12-30 권고로 정함, 실무자 미확인).

우체국 단독 보유로 계산된 비교 건을 공시 문서와 모두 대조했을 때, 분류표가 든 약관을 확보하지 못해 그 회사가 담보를 보장하는지 확인하지 못했거나,
보장하는 급부는 있는데 표준담보 매핑이 정해지지 않아 화면에 적을 관련 담보가 없는 (타사 종형, 표준담보) 조합이 있었다. 이 조합을 우체국
단독 보유로 내지 않고 검수 대기로 낸다(insights.unsure_kind, console4.pair_verdict).

자료: data/seed/미확인_보장담보.jsonl (시트에 올리지 않는다). 한 줄이 타사 종형 하나와 표준담보 하나의 조합이다.
- 번호: "UNC001" 형식의 고유 번호
- 기관코드, 종형ID: 주간 마감 자료의 정밀비교 종형. 우체국 종형은 넣지 않는다(check 가 막는다)
- 표준담보ID, 표준담보: 보장하는지 확인하지 못한 담보(사전의 ID 와 이름)
- 사유구분: "보장 범위 미확인"(NO_TABLE. 분류표가 든 약관을 확보하지 못함) 또는 "매핑 미확정 급부"(UNMAPPED. 보장하는 급부의 매핑이 정해지지 않음).
  화면에 나오는 사유 글은 이 구분으로 정한다(insights.UNSURE_TEXT)
- 사유: 무엇을 확인하지 못했는지. 화면에는 나오지 않는다
- 근거: 확인한 문서와 쪽(없으면 null)
- 확인일

효력(타사 종형에만 적용한다)
- 우체국 종형이 그 담보를 가졌고, 타사 종형에 그 담보의 확정 급부가 없고, 담보 관계(relations.py)로도 함께 보장하는 담보의 목록(extra_cover.py)
  으로도 보장하지 않을 때만 비교 결과를 상대에 없음에서 검토 대기로 바꾼다. 우위와 열위는 생기지 않는다.
- 담보 비교 표의 셀은 바꾸지 않는다. 비교 결과와 사유 글로만 나타낸다.
- 적재하지 않은 급부(unloaded.py)가 같은 담보로 추정되면 그 사유만 적는다.
- 약관을 확보하거나 매핑이 정해져 다시 판단하면 그 줄을 지우거나 함께 보장하는 담보의 목록으로 옮긴다.
- 종형이나 담보가 자료에 없으면 그 줄은 효력이 없다. 목록이 비면 화면 자료는 이 목록이 없던 때와 바이트까지 같다.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Mapping

from . import extra_cover as XC
from .model import Data, HOME_ORG
from .relations import NONE, Relations

ROOT = Path(__file__).resolve().parents[3]
UNCONFIRMED_PATH = ROOT / "data" / "seed" / "미확인_보장담보.jsonl"
FIELDS = ("번호", "기관코드", "종형ID", "표준담보ID", "표준담보", "사유구분", "사유", "근거", "확인일")
NO_TABLE, UNMAPPED = "보장 범위 미확인", "매핑 미확정 급부"
KINDS = (NO_TABLE, UNMAPPED)
_ROWS, _INDEX = "_unconfirmed_rows", "_unconfirmed_index"


def read_rows(path: Path = UNCONFIRMED_PATH) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def attach(data: Data, rows: Iterable[dict[str, Any]]) -> Data:
    """이 자료에 쓸 목록을 파일 대신 정한다(테스트와 미리보기). 이미 만든 insights.Holding 에는 적용되지 않는다."""
    data.__dict__[_ROWS] = list(rows)
    data.__dict__.pop(_INDEX, None)
    return data


def rows_of(data: Data) -> list[dict[str, Any]]:
    if _ROWS not in data.__dict__:
        data.__dict__[_ROWS] = read_rows()
    return data.__dict__[_ROWS]


def of(data: Data, vid: str) -> dict[str, str]:
    """종형이 보장하는지 확인하지 못한 담보: {표준담보ID: 사유구분}. 종형이 그 담보를 가졌는지는 보지 않는다(unsure 가 본다)."""
    index = data.__dict__.get(_INDEX)
    if index is None:
        index = {}
        for row in rows_of(data):
            v, sid = row["종형ID"], row["표준담보ID"]
            if v in data.variants and data.variants[v].get("기관코드") != HOME_ORG and sid in data.std:
                index.setdefault(v, {})[sid] = row["사유구분"]
        data.__dict__[_INDEX] = index
    return index.get(vid, {})


def unsure(relations: Relations, has: Iterable[str], listed: Mapping[str, str], sid: str, extra: Mapping[str, XC.Extra]) -> str | None:
    """담보 sid 를 보장하는지 확인하지 못한 까닭(사유구분)이나 None. has 는 확정 급부의 담보, listed 는 of 의 결과, extra 는 extra_cover.of 의
    결과다. 확정 급부가 있거나 관련 담보로 보장하는 것이 확인되면 None 이다."""
    if sid not in listed or XC.cover(relations, sid, has, extra).kind != NONE:
        return None
    return listed[sid]


def check(rows: Iterable[dict[str, Any]], variants: Iterable[dict[str, Any]], dictionary: Iterable[dict[str, Any]]) -> list[str]:
    """목록이 형식과 자료(sys_상품종형, 표준담보 사전)에 맞는지. 어긋난 곳의 설명을 돌려주고, 맞으면 빈 목록이다."""
    rows = list(rows)
    by_vid = {v["종형ID"]: v for v in variants}
    names = {s["표준담보ID"]: s["표준담보명"] for s in dictionary}
    out = [f"{no}: 번호가 {n}번 나온다" for no, n in Counter(r.get("번호") for r in rows).items() if n > 1]
    out += [f"{key}: 조합이 {n}번 나온다" for key, n in Counter((r.get("종형ID"), r.get("표준담보ID")) for r in rows).items() if n > 1]
    for r in rows:
        no = r.get("번호")
        if tuple(r) != FIELDS:
            out.append(f"{no}: 열이 다르다 {sorted(set(r) ^ set(FIELDS)) or '(차례)'}")
            continue
        if r["기관코드"] == HOME_ORG:
            out.append(f"{no}: 우체국 종형은 넣지 않는다")
        variant = by_vid.get(r["종형ID"])
        if variant is None or variant.get("기관코드") != r["기관코드"]:
            out.append(f"{no}: 종형이 자료에 없거나 회사가 다르다 {r['종형ID']}")
        elif variant.get("비교역할구분") != "정밀비교":
            out.append(f"{no}: 정밀비교 종형이 아니다 {r['종형ID']}")
        if r["표준담보ID"] not in names or names[r["표준담보ID"]] != r["표준담보"]:
            out.append(f"{no}: 담보의 ID 와 이름이 사전과 다르다 {r['표준담보ID']}")
        if r["사유구분"] not in KINDS:
            out.append(f"{no}: 사유구분이 다르다 {r['사유구분']!r}")
        if not r["사유"] or not r["확인일"]:
            out.append(f"{no}: 사유나 확인일이 비었다")
    return out
