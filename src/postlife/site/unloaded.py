"""적재하지 않은 급부의 목록과, 그 급부 때문에 보유 여부를 확인하지 못한 담보(2026-12-29 권고로 정함, 실무자 미확인).

받은 공시 문서만으로 값을 정하지 못한 급부, 갱신 주기를 확인하지 못했거나 기준 주기를 고를 수 없어 뺀 갱신형 특약, 추출하지 않은 특약,
기계 검사에 걸린 급부는 시트에 적재하지 않았다. 그 종형은 실제로는 그 담보를 가졌는데 주간 마감 자료에는 급부가 없어 화면 계산에서
미보유가 되고, 우체국만 가진 담보로 잘못 표시된다. 그래서 그 급부의 목록을 저장소에 두고, 타사 종형에 확정 급부가 없는 담보가 목록의
추정 표준담보와 같고 우체국 종형이 그 담보를 가졌으면 비교 결과를 미보유가 아니라 검수 대기로 낸다(insights.Holding.unloaded,
console4.pair_verdict).

자료: data/seed/미적재_급부.jsonl (시트에 올리지 않는다). 한 줄이 특약과 급부 하나이고, 같은 요약서를 함께 쓰는 종형은 한 줄에 모은다.
- 번호: "UNL0001" 꼴의 고유 번호
- 기관코드, 공시상품코드
- 종형ID: 그 급부가 있는 정밀비교 종형의 목록(sys_상품종형). 우체국 종형은 넣지 않는다
- 특약명, 급부명: 공시 문서의 이름. 급부명을 모르거나 이름 자리에 지급사유 문장이 있으면 null 이다
- 급부ID: {종형ID: 급부ID}. 적재되면 갖게 될 급부ID(ids.benefit_id)다. 만들 수 없는 종형은 넣지 않는다
- 사유구분: 검토 대기, 갱신 주기 미확인, 기준 갱신 주기를 고를 수 없음, 추출하지 않음, 검사 상한 등(REASONS). "상품요약서에 없음"은 약관에는 있는데
  상품요약서에 빠져 있어 추출 자료에 없던 급부다(2026-12-30 추가). 화면에는 나오지 않는다
- 출처: 값 파일의 이름과 번호, 기록 문서의 이름. 추정에서 뺀 담보가 있으면 담보 이름과 근거(상품요약서의 쪽, 또는 급부 이름)
- 추정표준담보ID, 추정표준담보: 두 모델이 따로 추정한 표준담보의 ID 와 이름(같은 차례). 두 의견이 같으면 그 담보, 다르면 두 의견의
  담보를 모두 적는다. 통합진단비나 통합치료비처럼 한 급부가 여러 담보를 보장하면 한 의견의 담보도 여럿이다. 둘 다 해당하는 담보가
  없다고 본 급부는 목록에 넣지 않는다. 한쪽 의견의 담보가 상품요약서의 지급사유와 다른 것이 확인되거나, 급부 이름의 급부 유형이나
  부위와 명백히 다르면(수술 급부에 진단 담보) 그 담보는 뺀다. 우체국 단독 보유 전수 대조(2026-12-29)에서 그 급부가 함께 보장하는 것을
  공시 문서로 확인한 담보도 적는다(2026-12-30 권고로 정함, 실무자 미확인)
- 추정구분: "일치"(두 의견의 담보가 모두 같음) 또는 "불일치"(하나라도 다름. 한 모델만 해당하는 담보가 있다고 본 줄도 든다)

효력
- 목록의 급부가 주간 마감 자료에 있으면 그 줄은 그 종형에 효력이 없다(loaded). 급부ID 를 아는 종형은 급부ID 로, 모르는 종형은 특약
  이름과 급부 이름으로 찾는다. 그래서 급부를 적재한 뒤 목록을 고치지 않아도 결과가 바르고, 목록의 정리는 나중에 해도 된다.
- 종형이 그 담보를 다른 급부로 이미 가졌으면(확정 급부가 있으면) 보유는 바꾸지 않는다. 다만 그 담보로 직접 추정된 줄 가운데 적재된 급부와
  같은 급부가 아닌 것(unfixed)이 있으면 대표 급부를 확정하지 못한 것으로 보고, 그 비교 건의 비교 결과를 검수 대기로 낸다(2026-12-29 권고로
  정함, 실무자 미확인). 비교해야 할 전용 특약이 적재되지 않았는데 범위가 좁은 다른 급부(비급여 전용, 여성유방암 전용)가 대표로 뽑혀 틀린
  우위나 열위가 나왔기 때문이다. 관련 담보로만 추정된 줄은 이 규칙에 쓰지 않는다. 같은 급부인지는 이름으로만 본다(same_benefit).
- 비교 결과는 우체국 종형이 그 담보를 가진 비교 건만 바꾼다. 목록이 없으면 우체국 단독 보유나 관련 담보로 보장이 됐을 건이다. 우체국도 그
  담보를 갖지 않은 건(양사 미보유)은 그대로다. 추정 담보는 한 급부에 여럿이라 그 건까지 바꾸면 담당자가 검수할 매핑 검수 대기가 가려진다.
- 매핑 검수 대기 급부 수에 더하지 않는다. 담보 비교 표의 타사 셀에는 목록의 행 수를 따로 적는다(cover.json 셀의 m).
- 추정 담보가 화면 자료의 사전에 없으면(화면 범위 밖이거나 어느 급부도 이어지지 않은 담보) 쓰지 않는다. 목록만 있는 담보로 비교 표에
  행을 더하지도 않는다.
- 우체국 종형에는 적용하지 않는다(check 가 막는다).
"""
from __future__ import annotations

import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Mapping

from .. import ids
from . import extra_cover as XC
from . import unconfirmed as UC
from .model import Data, HOME_ORG
from .relations import Relations, load_relations

ROOT = Path(__file__).resolve().parents[3]
UNLOADED_PATH = ROOT / "data" / "seed" / "미적재_급부.jsonl"
FIELDS = ("번호", "기관코드", "공시상품코드", "종형ID", "특약명", "급부명", "급부ID", "사유구분", "출처", "추정표준담보ID",
          "추정표준담보", "추정구분")
AGREED, SPLIT = "일치", "불일치"
NOT_IN_SUMMARY = "상품요약서에 없음"
REASONS = ("검토 대기", "갱신 주기 미확인", "기준 갱신 주기를 고를 수 없음", "추출하지 않음", "추출 누락", "추출 반려", "특약 이름 확인 필요",
           "가입 대상 미확인", "값 미확정", "정해진 금액 없음", "기계 검사", "검사 상한", NOT_IN_SUMMARY)
_ROWS, _INDEX, _RELATIONS = "_unloaded_rows", "_unloaded_index", "_unloaded_relations"


def read_rows(path: Path = UNLOADED_PATH) -> list[dict[str, Any]]:
    """목록 파일의 줄. 파일이 없거나 비었으면 빈 목록이고, 그때 화면 자료는 목록이 없던 때와 같다."""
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


def loaded(data: Data, row: dict[str, Any], vid: str) -> bool:
    """목록의 급부가 이 종형에 이미 적재돼 있는지. 급부ID 를 알면 그 ID 가 자료에 있는지만 본다(같은 특약에 이름이 같고 대상이 다른
    급부가 먼저 적재돼 있을 수 있다). 모르면 특약 이름이 같은 특약에 이름이 같거나 "급부명(대상)" 꼴인 급부가 있는지, 급부명도 모르면
    그 특약에 급부가 하나라도 있는지 본다."""
    bid = (row.get("급부ID") or {}).get(vid)
    if bid:
        return bid in data.benefits
    rider = ids.normalize(row["특약명"])
    tids = [t for t in data.riders_of.get(vid, []) if ids.normalize(data.riders[t]["원시특약명"]) == rider]
    names = [ids.normalize(data.benefits[b]["원시급부명"]) for t in tids for b in data.benefits_of.get(t, [])]
    if not row.get("급부명"):
        return bool(names)
    want = ids.normalize(row["급부명"])
    return any(n == want or n.startswith(want + "(") for n in names)


def of(data: Data, vid: str) -> dict[str, list[dict[str, Any]]]:
    """종형의 적재하지 않은 급부를 추정 표준담보별로 모은 것: {표준담보ID: [목록의 줄]}. 이미 적재된 줄, 우체국 종형의 줄, 자료의
    사전에 없는 담보는 뺀다. 종형이 그 담보를 다른 급부로 가졌는지는 보지 않는다(insights.Holding 이 본다). 자료마다 한 번만 모은다."""
    index = data.__dict__.get(_INDEX)
    if index is None:
        index = {}
        for row in rows_of(data):
            for v in row["종형ID"]:
                if v not in data.variants or data.variants[v].get("기관코드") == HOME_ORG or loaded(data, row, v):
                    continue
                for sid in dict.fromkeys(row.get("추정표준담보ID") or []):
                    if sid in data.std:
                        index.setdefault(v, {}).setdefault(sid, []).append(row)
        data.__dict__[_INDEX] = index
    return index.get(vid, {})


# ---------- 확정 급부가 있는 담보의 대표 급부 ----------
_BRACKETS = str.maketrans("[{〔【（]}〕】）", "(((((" + ")))))")
# 갱신, 만기, 계약 구분을 적은 낱말: 갱신형, 비갱신형, 20년갱신형, 갱신형_20년, 20년갱신, 20년만기, 90세만기, 세만기형, 최초계약, 갱신계약
_CONTRACT = r"(?:비?갱신형?(?:_?\d+년)?|\d+년(?:만기)?비?갱신형?|(?:\d+[년세]|세|연|종신)만기형?|(?:최초|갱신)계약)"
_IN_BRACKETS = re.compile(rf"(?<=[(,/]){_CONTRACT}(?=[),/])")            # 괄호 안에서 쉼표나 빗금으로 나뉜 한 항목 전체
_AT_HEAD = re.compile(r"^비?갱신형(?=.)")                                # 이름 앞에 붙은 갱신형(메리츠화재 "갱신형 암수술비")
_DIVIDEND = re.compile(r"^\(무\)|무배당")
_LEFTOVER = ((re.compile(r"[,/]+(?=\))"), ""), (re.compile(r"(?<=\()[,/]+"), ""), (re.compile(r",{2,}"), ","), (re.compile(r"\(\)"), ""))


@lru_cache(maxsize=None)
def name_key(name: str | None) -> str:
    """특약이나 급부 이름에서 갱신, 만기, 계약 구분(최초계약, 갱신계약, 무배당)을 나타내는 낱말과 공백, 괄호 모양의 차이를 없앤 것. 갱신과 만기의
    낱말은 괄호 안의 한 항목 전체이거나 이름 맨 앞에 있을 때만 뗀다. 보장 범위를 나타내는 글(암의 종류, 병원급, 비급여, 한도, 횟수, 감액 미적용)과
    상품이 붙인 구분 글자(S, A(L1), Ⅱ)는 그대로 둔다."""
    s = "".join(str(name or "").split()).translate(_BRACKETS)
    s = _AT_HEAD.sub("", _DIVIDEND.sub("", s))
    before = None
    while s != before:
        before, s = s, _IN_BRACKETS.sub("", s)
        for pattern, to in _LEFTOVER:
            s = pattern.sub(to, s)
    return s


def same_benefit(row: dict[str, Any], rider: str | None, benefit: str | None) -> bool:
    """목록의 줄이 적재된 급부(특약 이름 rider, 급부 이름 benefit)와 갱신이나 만기만 다른 같은 급부인지. 급부 이름이 같아야 하고(name_key),
    특약 이름도 같아야 한다. 급부 이름이 같아도 보장 범위는 특약 이름에만 적힌 상품이 있어서다(현대해상 하이클래스암특정치료비의 상급종합병원 특약,
    교보생명 소액암(전립선암제외)진단특약, 동양생명 1일이상3일한도 특약). 한쪽의 특약 이름이 급부 이름과 같으면 그 급부 이름이 특약 단위의
    이름이므로(메리츠화재, KB손해보험. 다른 쪽 특약 이름은 여러 급부를 묶은 이름이다) 특약 이름은 보지 않는다. 목록에 급부 이름이 없으면 특약
    이름만 본다. 확실하지 않으면 다른 급부로 본다."""
    mine, theirs = name_key(row["특약명"]), name_key(rider)
    if not row.get("급부명"):
        return mine == theirs
    want = name_key(row["급부명"])
    return want == name_key(benefit) and (mine == theirs or want in (mine, theirs))


def unfixed(data: Data, vid: str, sid: str, views: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """종형이 담보 sid 의 확정 급부(views)를 가졌는데 대표 급부를 확정하지 못하게 하는 목록의 줄: sid 로 직접 추정되고(of) 적재된 급부와 같은
    급부(same_benefit)가 아닌 것. 확정 급부가 없으면 빈 목록이다(보유 여부를 확인하지 못한 것이라 unsure 가 본다)."""
    rows, views = of(data, vid).get(sid), list(views)
    if not rows or not views:
        return []
    names = [(data.riders[v["tid"]]["원시특약명"], v["name"]) for v in views]
    return [r for r in rows if not any(same_benefit(r, *n) for n in names)]


def unfixed_stds(data: Data, vid: str, confirmed: dict[str, list[dict[str, Any]]]) -> set[str]:
    """종형이 확정 급부를 가졌지만 적재하지 않은 급부 때문에 대표 급부를 확정하지 못하는 담보 모두(unfixed). confirmed 는 compare.collect 의
    첫째 값이다. 초기 버전 화면과 d.json 의 계산(compare, weekly, lineup)이 쓴다. 담보 비교 표(insights.Holding.unfixed)와 같은 규칙이다."""
    return {sid for sid in of(data, vid) if unfixed(data, vid, sid, confirmed.get(sid, []))}


def unsure(relations: Relations, has: Iterable[str], waiting: Iterable[str], listed: Iterable[str], sid: str,
           extra: Mapping[str, XC.Extra] | None = None) -> bool:
    """종형이 담보 sid 를 가졌는지 적재하지 않은 급부 때문에 확인하지 못하는지. has 는 확정 급부의 담보, waiting 은 매핑 검수 대기 급부의
    추천 담보, listed 는 적재하지 않은 급부의 추정 담보(of)다. 확정 급부가 있으면 거짓이다. 추정 담보가 sid 이거나, 추정 담보까지 가졌다고
    쳤을 때 sid 를 덮는 관계 담보(넓은 담보, 부분 담보)가 달라지면 참이다. 매핑 검수 대기 급부는 이미 가졌다고 치고 본다. 그 급부 때문에
    달라지는 것은 매핑 검수 대기의 사유로 따로 다룬다. extra 는 종형의 급부가 함께 보장하는 담보(extra_cover.of)이고, 관계 담보로 보장하는 것과
    같게 본다."""
    has, listed = set(has), set(listed)
    if sid in has or not listed - has:
        return False
    if sid in listed:
        return True
    held = has | set(waiting)
    before, after = XC.cover(relations, sid, held, extra or {}), XC.cover(relations, sid, held | listed, extra or {})
    return (before.kind, before.partial) != (after.kind, after.partial)


def unsure_stds(data: Data, vid: str, has: Iterable[str], waiting: Iterable[str]) -> set[str]:
    """종형이 가졌는지 확인하지 못하는 담보 모두: 적재하지 않은 급부 때문이거나(unsure), 보장하는지 확인하지 못한 조합의 목록(unconfirmed.py)에
    있는 담보. 초기 버전 화면과 d.json 의 계산(compare, weekly, lineup)이 쓴다. 담보 비교 표(insights.unsure_kind)와 같은 규칙이다."""
    listed, unknown = of(data, vid), UC.of(data, vid)
    if not listed and not unknown:
        return set()
    has = set(has)
    if _RELATIONS not in data.__dict__:
        data.__dict__[_RELATIONS] = load_relations(within=data.std)
    extra = XC.of(data, vid)
    relations = data.__dict__[_RELATIONS]
    return {sid for sid in data.std if unsure(relations, has, waiting, listed, sid, extra) or UC.unsure(relations, has, unknown, sid, extra)}


def check(rows: Iterable[dict[str, Any]], variants: Iterable[dict[str, Any]], dictionary: Iterable[dict[str, Any]]) -> list[str]:
    """목록이 형식과 자료(sys_상품종형, 표준담보 사전)에 맞는지. 어긋난 곳의 설명을 돌려주고, 맞으면 빈 목록이다."""
    rows = list(rows)
    by_id = {v["종형ID"]: v for v in variants}
    names = {s["표준담보ID"]: s["표준담보명"] for s in dictionary}
    out = [f"{no}: 번호가 {n}번 나온다" for no, n in Counter(r.get("번호") for r in rows).items() if n > 1]
    for r in rows:
        no = r.get("번호")
        if tuple(r) != FIELDS:
            out.append(f"{no}: 열이 다르다 {sorted(set(r) ^ set(FIELDS)) or '(차례)'}")
            continue
        if r["기관코드"] == HOME_ORG:
            out.append(f"{no}: 우체국 종형은 넣지 않는다")
        if not r["종형ID"]:
            out.append(f"{no}: 종형ID 가 비었다")
        for v in r["종형ID"]:
            row = by_id.get(v)
            if row is None:
                out.append(f"{no}: 종형이 자료에 없다 {v}")
            elif (row.get("기관코드"), row.get("공시상품코드")) != (r["기관코드"], r["공시상품코드"]):
                out.append(f"{no}: 종형의 회사나 상품이 다르다 {v}")
            elif row.get("비교역할구분") != "정밀비교":
                out.append(f"{no}: 정밀비교 종형이 아니다 {v}")
        for v, bid in (r["급부ID"] or {}).items():
            if v not in r["종형ID"] or not str(bid).startswith(f"{v}_T"):
                out.append(f"{no}: 급부ID 가 종형과 맞지 않는다 {v} {bid}")
        if not r["특약명"]:
            out.append(f"{no}: 특약명이 비었다")
        sids = r["추정표준담보ID"] or []
        if len(sids) != len(set(sids)) or [names.get(s) for s in sids] != (r["추정표준담보"] or []):
            out.append(f"{no}: 추정 담보의 ID 와 이름이 사전과 다르다 {sids} {r['추정표준담보']}")
        if not sids:
            out.append(f"{no}: 추정 담보가 없다")
        if r["추정구분"] not in (AGREED, SPLIT):
            out.append(f"{no}: 추정구분이 다르다 {r['추정구분']!r}")
        if r["사유구분"] not in REASONS:
            out.append(f"{no}: 사유구분이 다르다 {r['사유구분']!r}")
    return out
