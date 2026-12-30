"""한 급부가 함께 보장하는 담보의 목록(2026-12-29 권고로 정함, 실무자 미확인).

급부 하나에는 표준담보를 하나만 매핑한다. 통합뇌질병 진단비나 5대기관 질병 수술비처럼 한 급부가 여러 담보를 보장하면, 매핑하지 않은 담보는
그 회사에 없는 것으로 계산돼 우체국 단독 보유로 잘못 표시된다. 담보 사이의 관계(relations.py)로는 풀 수 없다. 같은 담보로 매핑된 급부라도
구성이 회사마다 달라(주요 질병 수술비에는 요실금만 보장하는 급부도 있다) 담보 전체에 적용하면 사실과 달라지기 때문이다. 그래서 공시 문서로
구성을 확인한 급부만 이 목록에 적는다.

자료: data/seed/급부_함께보장담보.jsonl (시트에 올리지 않는다). 한 줄이 적재한 급부 하나다.
- 번호: "CVR001" 형식의 고유 번호
- 기관코드, 종형ID, 급부ID, 원시급부명: 주간 마감 자료의 값 그대로. 우체국 급부는 넣지 않는다(check 가 막는다)
- 표시담보ID, 표시담보: 화면에 "관련 담보"로 적을 담보. 매핑이 확정된 급부는 그 확정 표준담보와 같아야 하고, 매핑 검수 대기 급부는 권고한
  담보다(그 급부의 매핑을 확정하지는 않는다)
- 함께보장담보ID, 함께보장담보: 그 급부가 함께 보장하는 것을 확인한 표준담보(ID 와 이름, 같은 차례). 표시담보는 적지 않는다. 구성 전부가 아니라
  우체국 단독 보유로 잘못 나온 담보만 적었다(5대기관 질병 수술비에는 뇌혈관질환도 들어 있다)
- 근거: 확인한 문서(상품요약서, 약관)와 쪽
- 확인일: 마지막으로 확인하거나 담보를 더한 날

2026-12-29 에 우체국 단독 보유로 계산된 (타사 종형, 표준담보) 조합 1,054건을 회사 19곳의 공시 문서와 모두 대조해 행을 더했다(2026-12-30 권고로
정함, 실무자 미확인). 보장으로 본 기준은 proto_src/console4/API.md 의 "함께 보장하는 담보"에 있다. 급부 여럿을 합쳐 담보의 범위를 채우는 종형은
급부마다 한 줄씩 적는다. 회사 19곳 가운데 여섯 곳(한화생명, 삼성화재, 삼성생명, 교보생명, NH농협생명, 메트라이프생명)은 2026-12-30 에 약관의 분류표로 다시
대조했다. 담보의 범위를 일부만 보장하는 급부(고관절과 슬관절만 정한 인공관절 수술 등)와 모든 질병이나 상해를 대상으로 하는 일반 급부는 적지 않는다.

효력(타사 종형에만 적용한다)
- 종형이 그 담보의 확정 급부를 갖지 않고 관계(relations.py)로도 보장하지 않을 때만, 넓은 담보로 보장하는 것과 같게 본다(cover). 담보 비교 표의
  셀은 c 에 표시담보를 적고 비교 결과는 "관계 담보로 덮음"이 된다. 조건을 비교하지 않으므로 우위와 열위는 생기지 않는다.
- 그 담보의 매핑 검수 대기 급부가 있거나 그 담보로 추정되는 적재하지 않은 급부(unloaded.py)가 있으면 전과 같이 검수 대기가 먼저다.
- 우체국이 갖지 않은 담보의 비교 결과와, 담보를 가진 회사 수(빈자리)에는 쓰지 않는다. 관계로 보장하는 회사를 세지 않는 것과 같다.
- 목록의 담보가 포함하는 더 좁은 담보로는 이어 가지 않는다(지금 자료에는 그런 단독 보유가 없다).
- 급부가 자료에 없거나, 매핑이 대상외로 확정됐거나, 담보가 자료의 사전에 없으면 그 줄은 효력이 없다. 목록이 비면 화면 자료는 이 목록이 없던
  때와 바이트까지 같다.
"""
from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping

from .model import Data, HOME_ORG, WAITING_STATE
from .relations import BROADER, NONE, Cover, Relations

ROOT = Path(__file__).resolve().parents[3]
EXTRA_PATH = ROOT / "data" / "seed" / "급부_함께보장담보.jsonl"
FIELDS = ("번호", "기관코드", "종형ID", "급부ID", "원시급부명", "표시담보ID", "표시담보", "함께보장담보ID", "함께보장담보", "근거", "확인일")
_ROWS, _INDEX = "_extra_cover_rows", "_extra_cover_index"


@dataclass(frozen=True)
class Extra:
    """종형이 담보 하나를 함께 보장하는 모양. via 는 화면에 적을 담보ID, benefits 는 함께 보장하는 급부ID."""
    via: tuple[str, ...]
    benefits: tuple[str, ...]


def read_rows(path: Path = EXTRA_PATH) -> list[dict[str, Any]]:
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


def of(data: Data, vid: str) -> dict[str, Extra]:
    """종형의 급부가 함께 보장하는 담보: {표준담보ID: Extra}. 종형이 그 담보를 다른 급부로 가졌는지는 보지 않는다(cover 가 본다)."""
    index = data.__dict__.get(_INDEX)
    if index is None:
        found: dict[str, dict[str, tuple[list, list]]] = {}
        for row in rows_of(data):
            v, bid = row["종형ID"], row["급부ID"]
            if v not in data.variants or data.variants[v].get("기관코드") == HOME_ORG or bid not in data.benefits:
                continue
            view = data.benefit_view(bid)
            shown = view["std"] or (row["표시담보ID"] if view["state"] == WAITING_STATE else None)
            if shown not in data.std:
                continue
            for sid in row["함께보장담보ID"]:
                if sid in data.std and sid != shown:
                    via, bids = found.setdefault(v, {}).setdefault(sid, ([], []))
                    via.append(shown)
                    bids.append(bid)
        index = {v: {s: Extra(tuple(sorted(set(via))), tuple(bids)) for s, (via, bids) in per.items()} for v, per in found.items()}
        data.__dict__[_INDEX] = index
    return index.get(vid, {})


def cover(relations: Relations, sid: str, held: Iterable[str], extra: Mapping[str, Extra]) -> Cover:
    """담보 sid 를 보장하는 모양: 관계로 정한 것(Relations.cover)이 없음일 때만 목록을 본다. extra 가 비면 Relations.cover 와 같다."""
    found = relations.cover(sid, held)
    if found.kind == NONE and sid in extra:
        return Cover(BROADER, extra[sid].via)
    return found


def check(rows: Iterable[dict[str, Any]], variants: Iterable[dict[str, Any]], riders: Iterable[dict[str, Any]],
          benefits: Iterable[dict[str, Any]], mapping: Iterable[dict[str, Any]], dictionary: Iterable[dict[str, Any]]) -> list[str]:
    """목록이 형식과 주간 마감 자료(종형, 특약, 급부, 매핑), 표준담보 사전에 맞는지. 어긋난 곳의 설명을 돌려주고, 맞으면 빈 목록이다."""
    rows = list(rows)
    by_vid = {v["종형ID"]: v for v in variants}
    owner = {r["특약ID"]: r["종형ID"] for r in riders}
    by_bid = {b["급부ID"]: b for b in benefits}
    maps = {m["급부ID"]: m for m in mapping}
    names = {s["표준담보ID"]: s["표준담보명"] for s in dictionary}
    out = [f"{no}: 번호가 {n}번 나온다" for no, n in Counter(r.get("번호") for r in rows).items() if n > 1]
    out += [f"{bid}: 급부가 {n}번 나온다" for bid, n in Counter(r.get("급부ID") for r in rows).items() if n > 1]
    for r in rows:
        no = r.get("번호")
        if tuple(r) != FIELDS:
            out.append(f"{no}: 열이 다르다 {sorted(set(r) ^ set(FIELDS)) or '(차례)'}")
            continue
        if r["기관코드"] == HOME_ORG:
            out.append(f"{no}: 우체국 급부는 넣지 않는다")
        variant, benefit = by_vid.get(r["종형ID"]), by_bid.get(r["급부ID"])
        if variant is None or variant.get("기관코드") != r["기관코드"]:
            out.append(f"{no}: 종형이 자료에 없거나 회사가 다르다 {r['종형ID']}")
        elif variant.get("비교역할구분") != "정밀비교":
            out.append(f"{no}: 정밀비교 종형이 아니다 {r['종형ID']}")
        if benefit is None or owner.get(benefit["특약ID"]) != r["종형ID"]:
            out.append(f"{no}: 급부가 그 종형에 없다 {r['급부ID']}")
        elif benefit["원시급부명"] != r["원시급부명"]:
            out.append(f"{no}: 급부 이름이 자료와 다르다 {r['원시급부명']!r}")
        fixed = (maps.get(r["급부ID"]) or {}).get("확정표준담보ID")
        if fixed and fixed != r["표시담보ID"]:
            out.append(f"{no}: 표시담보가 확정 표준담보와 다르다 {r['표시담보ID']} {fixed}")
        sids = r["함께보장담보ID"]
        if not sids or len(sids) != len(set(sids)) or r["표시담보ID"] in sids:
            out.append(f"{no}: 함께 보장하는 담보가 없거나 겹친다 {sids}")
        if [names.get(s) for s in (r["표시담보ID"], *sids)] != [r["표시담보"], *r["함께보장담보"]]:
            out.append(f"{no}: 담보의 ID 와 이름이 사전과 다르다")
        if not r["근거"] or not r["확인일"]:
            out.append(f"{no}: 근거나 확인일이 비었다")
    return out
