"""표준담보의 정의, 금액 비교 여부, 대표규칙(data/seed/표준담보_정의.jsonl). 시트에 올리지 않는 시드 자료다.

2026-12-02 사전 확장(재해와 상해, 사망, 장해까지 전 담보) 6차 확정안의 new_dictionary_v6_additions.jsonl 에서 옮겼다(새 담보 329개와
대표선정을 적은 기존 담보 2개). 2026-12-02 대표 급부 순서 4차 보완에서 기존 담보 창상봉합술 치료비(재해우선)를, 2026-12-03 5차
보완에서 기존 담보 입원일당 다섯(중환자실, 간호·간병통합서비스, 간병인 사용, 1인실, 2~3인실. 질병우선)을 더했다. 2026-12-15 사전
보완(사용자 승인)에서 새 담보 17개의 정의와 기존 담보 중환자실 치료비의 정의를 더하고, 기존 담보 열두 개의 정의를 보완했다.
2026-12-22 사전 보완(사용자 승인)에서 새 담보 2개(질병, 상해 입원치료비(연간 정액))의 정의를 더했다. 2026-12-28 사전 보완(사용자 승인)에서
새 담보 29개의 정의를 더하고 기존 담보 16개의 정의를 보완했다. 2026-12-30 사전 보완(권고로 정함, 실무자 미확인)에서 새 담보 19개의 정의를
더하고 기존 담보 7개의 정의를 보완했고, 2대질병 진단비(뇌출혈, 급성심근경색증)의 정의를 더했다.
2026-12-31 에 심부전 주요치료비(급여)와 비뇨기 로봇수술비(방광, 신장, 전립선)의 정의를 더하고(권고로 정함, 실무자 미확인) 암 검사비와
생검, 내시경 검사비의 정의에 둘의 구분을 적었다. 사전(hum_표준담보사전)의 열을 늘리지 않으려고 따로 둔다
(docs/planning.md 표준담보 사전 절).
열: 표준담보ID, 표준담보명, 정의, 금액비교(참이면 금액으로 비교), 대표규칙(기본, 질병우선, 최저기준, 최고종, 재해우선), 대표선정(규칙의 글), 출처.
쓰는 곳: 화면 자료의 금액 비교 제외와 대표 급부 순서(site/rep.py), 매핑의 선택지 표(extract/mapping.py 의 choice_tables).
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
NOTES_PATH = ROOT / "data" / "seed" / "표준담보_정의.jsonl"
FIELDS = ("표준담보ID", "표준담보명", "정의", "금액비교", "대표규칙", "대표선정", "출처")


def read(path: Path = NOTES_PATH) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


@lru_cache(maxsize=1)
def notes() -> dict[str, dict[str, Any]]:
    """표준담보ID → 정의 시드의 줄. 파일이 없으면 빈 dict."""
    return {r["표준담보ID"]: r for r in read()}
