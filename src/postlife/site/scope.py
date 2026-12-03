"""화면에 싣는 표준담보의 범위(보장대분류와 급부유형)로 스냅샷을 거른다.

표준담보 사전은 2026-12-02 확장으로 대분류 14개, 급부유형 10개가 되지만, 화면 코드(proto_src/console4 의 탭 코드, 관계 그래프)는
아직 대분류 다섯(암보장, 뇌혈관보장, 심장보장, 뇌심장보장, 공통보장)과 급부유형 다섯(진단, 수술, 치료, 입원, 통원)을 전제로 한다.
화면이 새 대분류와 급부유형을 받을 준비가 될 때까지 화면 자료에는 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 모두 드는
표준담보만 싣는다. 회사 거르기(site/orgs.py)와 같은 자리, 곧 스냅샷을 읽은 직후에 거른다(site/model.py 의 load,
proto_src/graph/build_data.py 의 build). 그래서 분석 화면 자료(scripts/export_app_data.py), 관계 그래프 자료, 초기 버전 화면
(scripts/build_site.py)이 모두 같은 범위를 쓴다.

거르는 것
- hum_표준담보사전: 대분류나 급부유형이 범위 밖인 행을 뺀다. 사전이 바뀌면 그 담보의 관계(data/seed/표준담보_관계.jsonl)도
  빠진다(화면 자료는 관계를 자료의 사전 안에서만 읽는다: relations.load_relations(within=data.std), 관계 그래프의 pending).
- hum_담보매핑: 범위 밖 담보를 가리키는 행(확정 상태면 확정표준담보ID, 대기면 추천표준담보ID)을 "대상외" 행으로 바꾼다
  (검토상태 대상외, 확정과 추천의 ID와 이름은 비움). 화면은 그 급부를 지금의 대상외 급부와 똑같이 "비교 대상이 아닌 급부"로
  다룬다. 검수 대기(매핑 대기)로 세지 않고, 미매핑(매핑 없음, 사전밖)으로 세지 않으며, 관계 그래프에서는 미연결사유가 대상외다.
  행을 빼지 않고 바꾸는 이유: 매핑 행이 없으면 "매핑 없음"으로 세어지기 때문이다.
- 급부가 없는 담보: 위 거르기 뒤에 남은 사전 행 가운데, 화면에 올린 회사의 급부(sys_급부) 어느 것도 그 담보에 확정(자동확정,
  승인, 수정의 확정표준담보ID)으로 매핑되지 않았고 대기 추천(대기의 추천표준담보ID)으로도 이어지지 않은 담보를 사전에서 뺀다
  (2026-12-02 결정). 사전을 시트에서 먼저 넓혀도(416행) 매핑이 아직 없는 새 담보가 관계 그래프에 급부 없는 노드로, 분석 화면에
  빈 선택지로 나오지 않게 해서, 사전을 올리는 것만으로는 화면 자료가 달라지지 않게 한다. 그 담보가 낀 담보 관계도 위와 같은
  까닭으로 빠진다. 이 규칙으로 빠지는 담보를 가리키는 매핑 행은 정의상 확정이나 대기가 아니므로 매핑 행은 바꾸지 않는다.
  매핑 탭이 표 묶음에 없으면(매핑을 알 수 없으면) 이 규칙은 쓰지 않는다.
거르지 않는 것: 다른 모든 탭. 급부(sys_급부)와 그 값의 검수 기록(sys_작업로그)은 그대로라서, 값 검수가 걸린 급부는 지금의
대상외 급부와 같은 방식으로 다뤄진다(급부 자체의 값 검수 표시는 남는다).

scope 값: None 이면 config 의 화면 범위, "all" 이면 거르지 않음(급부가 없는 담보도 남긴다). 커밋되는 화면 자료는 기본 범위로만 만든다(is_default).
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Any

from .. import config

ALL = "all"
SCREEN = "screen"
DICT_TAB = "hum_표준담보사전"
MAP_TAB = "hum_담보매핑"
# site/model.py 의 CONFIRMED_STATES, WAITING_STATE, EXCLUDED_STATE 와 같은 값이다(model 이 이 모듈을 읽으므로 여기 따로 두고
# model.py 에서 같은지 확인한다)
CONFIRMED = ("자동확정", "승인", "수정")
WAITING = "대기"
EXCLUDED = "대상외"
CLEARED = ("확정표준담보ID", "추천표준담보ID", "추천표준담보명")
BENEFIT_TAB = "sys_급부"
# 급부유형의 화면 차례(site/lineup.py 의 TYPES 와 같은 값이다. lineup 이 model 을 거쳐 이 모듈을 읽으므로 여기 따로 두고 시험에서
# 같은지 확인한다). 검증 허용값(validate.py)의 급부유형 열 가지를 모두 담는다
TYPE_ORDER = ("진단", "수술", "치료", "입원", "통원", "검사", "장해", "사망", "생활자금", "비용")


@dataclass(frozen=True)
class Scope:
    groups: tuple[str, ...]
    types: tuple[str, ...]

    def has(self, row: dict[str, Any]) -> bool:
        """사전 행이 범위 안인지."""
        return row.get("보장대분류") in self.groups and row.get("급부유형") in self.types


def parse(value: Any = None) -> Scope | str:
    """--scope 값이나 load 의 scope 인자를 Scope 나 ALL 로. None 과 "screen" 은 config 의 화면 범위다."""
    if isinstance(value, Scope) or value == ALL:
        return value
    if value is None or (isinstance(value, str) and value.strip().lower() == SCREEN):
        return Scope(tuple(config.SCREEN_GROUPS), tuple(config.SCREEN_TYPES))
    if isinstance(value, str) and value.strip().lower() == ALL:
        return ALL
    raise ValueError(f"화면 범위는 {SCREEN}(기본) 이나 {ALL} 이다: {value!r}")


def is_default(scope: Scope | str) -> bool:
    """config 의 화면 범위와 같은지(순서는 보지 않는다). 커밋되는 화면 자료는 기본 범위로만 만든다."""
    return scope != ALL and set(scope.groups) == set(config.SCREEN_GROUPS) and set(scope.types) == set(config.SCREEN_TYPES)


def describe(scope: Scope | str) -> str:
    if scope == ALL:
        return "사전의 모든 표준담보"
    return f"대분류 {', '.join(scope.groups)} / 급부유형 {', '.join(scope.types)}"


def screen_types(scope: Any = None) -> tuple[str, ...]:
    """화면 범위의 급부유형을 화면 차례(TYPE_ORDER)로. ALL 이면 TYPE_ORDER 전부(차례에 없는 값은 범위에 있으면 뒤에 붙인다).
    치료 단계표의 열(site/sales.py 의 journey)이 이 값을 쓴다."""
    scope = parse(scope)
    if scope == ALL:
        return TYPE_ORDER
    return tuple(t for t in TYPE_ORDER if t in scope.types) + tuple(t for t in scope.types if t not in TYPE_ORDER)


def add_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--scope", default=None, choices=(SCREEN, ALL),
                        help="화면에 싣는 표준담보의 범위. screen(기본)은 config.SCREEN_GROUPS 와 config.SCREEN_TYPES 에 드는 담보만, "
                             "all 은 사전의 모든 담보(넓힌 화면을 미리 만들어 볼 때. 커밋되는 자리에는 쓰지 않는다)")


def out_of_scope(tables: dict[str, list[dict[str, Any]]], scope: Any = None) -> set[str]:
    """사전에서 범위 밖인 표준담보ID."""
    scope = parse(scope)
    if scope == ALL:
        return set()
    return {r["표준담보ID"] for r in tables.get(DICT_TAB, []) if not scope.has(r)}


def _target(m: dict[str, Any]) -> Any:
    """매핑 행이 화면에서 가리키는 담보: 확정 상태면 확정표준담보ID, 대기면 추천표준담보ID."""
    state = m.get("검토상태")
    if state in CONFIRMED:
        return m.get("확정표준담보ID")
    if state == WAITING:
        return m.get("추천표준담보ID")
    return None


def moved_benefits(tables: dict[str, list[dict[str, Any]]], scope: Any = None) -> set[str]:
    """범위 밖 담보에 매핑돼 화면에서 대상외로 다루는 급부ID."""
    out = out_of_scope(tables, scope)
    return {m["급부ID"] for m in tables.get(MAP_TAB, []) if out and _target(m) in out}


def without_benefits(tables: dict[str, list[dict[str, Any]]], scope: Any = None) -> set[str]:
    """범위 안 담보 가운데 급부가 없는 담보ID: 표 묶음의 급부(sys_급부. 화면에 올린 회사로 거른 뒤의 표를 준다) 어느 것도
    확정으로 매핑되거나 대기 추천으로 이어지지 않은 담보. ALL 이거나 매핑 탭이 없으면 빈 집합이다."""
    scope = parse(scope)
    if scope == ALL or MAP_TAB not in tables:
        return set()
    gone = out_of_scope(tables, scope)
    benefits = {b["급부ID"] for b in tables[BENEFIT_TAB]} if BENEFIT_TAB in tables else None
    linked = {_target(m) for m in tables[MAP_TAB] if benefits is None or m.get("급부ID") in benefits}
    return {r["표준담보ID"] for r in tables.get(DICT_TAB, [])
            if r["표준담보ID"] not in gone and r["표준담보ID"] not in linked}


def filter_tables(tables: dict[str, list[dict[str, Any]]], scope: Any = None) -> dict[str, list[dict[str, Any]]]:
    """범위 밖 담보를 사전에서 빼고 그 담보에 매핑된 행을 대상외로 바꾼 뒤, 급부가 없는 담보(without_benefits)도 사전에서 뺀 새
    표 묶음. 행 순서는 그대로 둔다. 입력은 건드리지 않는다. 뺄 담보가 없으면(ALL 포함) 표 묶음을 그대로(얕은 복사) 돌려준다."""
    out = {name: list(rows) for name, rows in tables.items()}
    gone = out_of_scope(tables, scope)
    bare = without_benefits(tables, scope)
    if not gone and not bare:
        return out
    out[DICT_TAB] = [r for r in out[DICT_TAB] if r["표준담보ID"] not in gone | bare]
    if gone and MAP_TAB in out:
        out[MAP_TAB] = [{**m, "검토상태": EXCLUDED, **{c: None for c in CLEARED if c in m}} if _target(m) in gone else m
                        for m in out[MAP_TAB]]
    return out


def filter_meta(meta: dict[str, Any], tables: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """meta.json 의 row_counts 가운데 사전 행 수를 거른 사전의 행 수로 고친 사본(초기 버전 화면 1이 행 수를 싣는다)."""
    counts = meta.get("row_counts")
    if not isinstance(counts, dict) or DICT_TAB not in counts or DICT_TAB not in tables:
        return dict(meta)
    return {**meta, "row_counts": {**counts, DICT_TAB: len(tables[DICT_TAB])}}
