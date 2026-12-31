"""화면에 싣는 표준담보의 범위(config.SCREEN_GROUPS, config.SCREEN_TYPES)로 스냅샷을 거르는 일(src/postlife/site/scope.py)과
미리보기 스냅샷 도구(scripts/dev/make_preview_snapshot.py).

표준담보 사전이 시트와 스냅샷에 먼저 넓어져도(대분류 14개, 급부유형 10개) 화면 자료는 화면 범위 안의 담보만 포함하는지 본다.
범위 밖 담보가 있는 상황이 필요한 테스트는 config 기본값에 기대지 않고 대분류 다섯과 급부유형 다섯의 범위(FIVE)를 직접 넘긴다
(config 의 화면 범위를 사전 전체로 넓혀도 범위 밖 담보를 거르는 규칙을 계속 테스트하려고).
- 가상 표: 범위 밖 담보가 사전에서 빠지고, 그 담보에 매핑된 급부가 대상외로 바뀌어 검수 대기나 미매핑으로 세어지지 않는지.
  급부가 없는 담보(확정 매핑도 대기 추천도 없는 담보)가 사전에서 빠지는지.
- 지금 스냅샷(사전 87행): 거르기가 급부가 없는 담보만 빼고, 만든 화면 자료가 커밋된 파일과 바이트까지 같은지. 빠진 담보가
  화면 자료에 없고 --scope all 에서는 남는지. 치료 단계표의 열이 기본 범위의 급부유형이고, --scope all 에서 열 가지인지.
- 사전만 416행으로 바꾼 미리보기 스냅샷의 화면 자료(분석 화면 자료 일곱, 관계 그래프 자료, 초기 버전 화면)가 지금 스냅샷의
  화면 자료와 바이트까지 같은지(새 담보는 매핑이 없어 모두 급부가 없는 담보로 빠진다).
- 미리보기 스냅샷(시험 안에서 임시 폴더에 만든다): 사전만 416행(A), 사전과 매핑 제안(B)을 FIVE 로 거르면 D.groups 와 D.types 가 다섯씩이고
  범위 밖 담보ID 가 어느 자료 파일에도 없는지, B 로 분석 화면 빌드와 초기 버전 화면 빌드가 끝나는지, --scope all 이면 14개와
  10개가 나오는지.
playwright, Pillow 없이 돈다(Actions 조건). 느린 자료는 모듈 범위 fixture 로 한 번만 만든다.
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife import config
from postlife.schema import TABS
from postlife.site import compare, lineup, overview
from postlife.site import sales as S
from postlife.site import console4 as C4
from postlife.site import scope as SC
from postlife.site.build import build_site, read_payload
from postlife.site.model import Data, load
from postlife.snapshot import KST, read_snapshot, write_snapshot
from postlife.validate import ALLOWED

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
SRC = ROOT / "proto_src" / "console4"
SEED = ROOT / "data" / "seed" / "hum_표준담보사전.jsonl"
PROPOSAL = ROOT / "data" / "proposals" / "담보매핑_6차행선지.jsonl"
REAL = pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 스냅샷(data/snapshot)이 없다")
STD_TOKEN = re.compile(r"STD_[A-Z0-9_]+")


def module(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


G = module(ROOT / "proto_src" / "graph" / "build_data.py", "graph_build_data_for_scope")
P = module(ROOT / "scripts" / "dev" / "make_preview_snapshot.py", "make_preview_snapshot_for_scope")


def row(tab: str, **values):
    out = {c.name: None for c in TABS[tab].columns}
    assert not set(values) - set(out), set(values) - set(out)
    out.update(values)
    return out


# ---------- 가상 표 ----------
VID = "EPOST_P1_aaaaaa"
TID = f"{VID}_Trider"
IN, DEATH, TEST = "STD_CA_DX", "STD_DT_GENERAL", "STD_CA_TEST"     # FIVE 의 범위 안, 대분류 밖, 급부유형 밖
# 범위 밖 담보가 있는 상황을 만드는 화면 범위: 2026-12 기준 화면 범위(대분류 다섯, 급부유형 다섯). config 의 화면 범위를 넓혀도
# 거르기 테스트가 범위 밖 담보를 가지도록 config 를 읽지 않고 값을 직접 적는다
FIVE = SC.Scope(("암보장", "뇌혈관보장", "심장보장", "뇌심장보장", "공통보장"), ("진단", "수술", "치료", "입원", "통원"))


def tables() -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {name: [] for name in TABS}
    out["sys_상품종형"] = [row("sys_상품종형", 종형ID=VID, 개정판ID="EPOST_X_2610", 모상품ID="EPOST_X", 종형계보키="EPOST_X_K",
                             기관코드="EPOST", 공시상품코드="P1", 공시상품명="우체국 건강보험", 종형명="일반형",
                             비교역할구분="정밀비교", 심사유형="일반심사", 간편고지약칭="일반", 적용시작일="2026-10-01")]
    out["sys_특약"] = [row("sys_특약", 특약ID=TID, 종형ID=VID, 특약계보키="rider", 담보구분="주계약", 원시특약명="주계약",
                         최대가입금액만원=3000)]
    names = {"Bin": "암진단비", "Bdeath": "사망보험금", "Btest": "암검사비", "Bwait": "사망위로금", "Bout": "만기환급금"}
    out["sys_급부"] = [row("sys_급부", 급부ID=f"{TID}_{k}", 특약ID=TID, 원시급부명=v, 급부역할="주급부", 기준가입금액만원=1000,
                         기준지급금액만원=1000, 면책기간일수=0, 근거문서종류="요약서", 근거문서쪽수=3) for k, v in names.items()]
    out["hum_담보매핑"] = [
        row("hum_담보매핑", 급부ID=f"{TID}_Bin", 검토상태="자동확정", 확정표준담보ID=IN, 추천표준담보ID=IN, 매핑확률=0.97),
        row("hum_담보매핑", 급부ID=f"{TID}_Bdeath", 검토상태="승인", 확정표준담보ID=DEATH, 추천표준담보ID=DEATH,
            추천표준담보명="일반사망", 매핑확률=0.9),
        row("hum_담보매핑", 급부ID=f"{TID}_Btest", 검토상태="수정", 확정표준담보ID=TEST),
        row("hum_담보매핑", 급부ID=f"{TID}_Bwait", 검토상태="대기", 추천표준담보ID=DEATH, 추천표준담보명="일반사망", 매핑확률=0.5),
        row("hum_담보매핑", 급부ID=f"{TID}_Bout", 검토상태="대상외"),
    ]
    out["hum_표준담보사전"] = [
        row("hum_표준담보사전", 표준담보ID=IN, 표준담보명="일반암 진단비", 보장대분류="암보장", 급부유형="진단", 비교기준단위만원=1000,
            사용여부=True),
        row("hum_표준담보사전", 표준담보ID=DEATH, 표준담보명="일반사망", 보장대분류="사망보장", 급부유형="사망", 비교기준단위만원=1000,
            사용여부=True),
        row("hum_표준담보사전", 표준담보ID=TEST, 표준담보명="암 검사비", 보장대분류="암보장", 급부유형="검사", 비교기준단위만원=10,
            사용여부=True),
    ]
    return out


def test_settings_are_the_whole_dictionary():
    """화면 범위는 표준담보 사전 전체다: 대분류 14개(검증 허용값, 화면의 대분류 차례)와 급부유형 10개(검증 허용값, 화면의 급부유형
    차례). 차례를 따로 정하지 않는다."""
    assert set(config.SCREEN_GROUPS) == set(compare.GROUP_ORDER) == ALLOWED[("hum_표준담보사전", "보장대분류")]
    assert set(config.SCREEN_TYPES) == set(lineup.TYPES) == ALLOWED[("hum_표준담보사전", "급부유형")]
    assert len(config.SCREEN_GROUPS) == len(set(config.SCREEN_GROUPS)) == 14
    assert len(config.SCREEN_TYPES) == len(set(config.SCREEN_TYPES)) == 10
    # 범위 밖 담보를 거르는 테스트가 쓰는 FIVE 는 넓히기 전의 화면 범위이고, 지금 범위의 일부다
    assert set(FIVE.groups) < set(config.SCREEN_GROUPS) and set(FIVE.types) < set(config.SCREEN_TYPES)


def test_parse_and_default():
    d = SC.parse(None)
    assert d == SC.parse("screen") == SC.parse(" SCREEN ") and SC.is_default(d)
    assert set(d.groups) == set(config.SCREEN_GROUPS) and set(d.types) == set(config.SCREEN_TYPES)
    assert SC.parse("all") == SC.parse(" All ") == SC.ALL and not SC.is_default(SC.ALL)
    assert not SC.is_default(SC.Scope(("암보장",), config.SCREEN_TYPES))
    assert SC.is_default(SC.Scope(tuple(reversed(config.SCREEN_GROUPS)), config.SCREEN_TYPES))
    with pytest.raises(ValueError):
        SC.parse("wide")


def test_filter_drops_dictionary_rows_and_turns_their_mapping_into_excluded():
    src = tables()
    out = SC.filter_tables(src, FIVE)
    assert [r["표준담보ID"] for r in out["hum_표준담보사전"]] == [IN]
    m = {r["급부ID"].rsplit("_", 1)[1]: r for r in out["hum_담보매핑"]}
    assert m["Bin"] == src["hum_담보매핑"][0]                     # 범위 안은 그대로
    assert m["Bout"] == src["hum_담보매핑"][4]                    # 원래 대상외도 그대로
    for k in ("Bdeath", "Btest", "Bwait"):
        assert m[k]["검토상태"] == "대상외", k
        assert m[k]["확정표준담보ID"] is None and m[k]["추천표준담보ID"] is None and m[k]["추천표준담보명"] is None, k
    assert m["Bdeath"]["매핑확률"] == 0.9                          # 다른 열은 그대로
    assert SC.moved_benefits(src, FIVE) == {f"{TID}_{k}" for k in ("Bdeath", "Btest", "Bwait")}
    assert SC.out_of_scope(src, FIVE) == {DEATH, TEST}
    # 입력은 건드리지 않고, 다른 탭은 그대로
    assert src == tables()
    assert all(out[t] == src[t] for t in src if t not in ("hum_표준담보사전", "hum_담보매핑"))
    # all 이면 거르지 않는다. 넓힌 범위에서는 그 담보가 남는다
    assert SC.filter_tables(src, "all") == src
    wide = SC.Scope((*FIVE.groups, "사망보장"), (*FIVE.types, "사망"))
    assert [r["표준담보ID"] for r in SC.filter_tables(src, wide)["hum_표준담보사전"]] == [IN, DEATH]
    assert SC.moved_benefits(src, wide) == {f"{TID}_Btest"}


def test_moved_benefits_are_not_counted_as_waiting_or_unmapped():
    """범위 밖 담보에 매핑된 급부는 지금의 대상외 급부와 같다: 매핑 검수 대기(대기, 추천만 있는 대기)로도, 미매핑(매핑 없음,
    사전밖)으로도 세지 않는다."""
    src = tables()
    data, every = Data(SC.filter_tables(src, FIVE)), Data(SC.filter_tables(src, "all"))
    views = {bid.rsplit("_", 1)[1]: data.benefit_view(bid) for bid in data.benefits}
    for k in ("Bdeath", "Btest", "Bwait", "Bout"):
        assert views[k]["state"] == "대상외" and views[k]["std"] is None and views[k]["rec"] is None, k
    assert views["Bin"]["std"] == IN
    confirmed, waiting, loose = compare.collect(data, VID)
    assert set(confirmed) == {IN} and waiting == {} and loose == []
    counts = overview.build(data)["counts"]
    assert (counts["mapped"], counts["waiting"], counts["excluded"]) == (1, 0, 4)
    # 거르지 않으면(--scope all) 지금처럼 세어진다
    confirmed_all, waiting_all, _ = compare.collect(every, VID)
    assert set(confirmed_all) == {IN, DEATH, TEST} and set(waiting_all) == {DEATH}
    assert overview.build(every)["counts"]["waiting"] == 1
    # 관계 그래프의 미연결사유도 대상외다(사전밖, 매핑없음이 아니다)
    mapping = {r["급부ID"]: r for r in SC.filter_tables(src, FIVE)["hum_담보매핑"]}
    assert {G.unlinked_reason(mapping[f"{TID}_{k}"]) for k in ("Bdeath", "Btest", "Bwait")} == {"대상외"}


def test_load_filters_by_default_and_fixes_dictionary_count(tmp_path):
    snap = tmp_path / "snapshot"
    write_snapshot(tables(), snap, datetime(2026, 12, 2, 10, tzinfo=KST))
    data = load(snap, scope=FIVE)
    assert set(data.std) == {IN} and data.meta["row_counts"]["hum_표준담보사전"] == 1
    assert data.meta["row_counts"]["hum_담보매핑"] == 5 and data.meta["snapshot_at"] == "2026-12-02T10:00:00+09:00"
    # scope 를 주지 않으면 config 의 화면 범위로 거른다(표의 세 담보는 모두 급부가 있으므로 범위만으로 정해진다)
    default = load(snap)
    kept = {r["표준담보ID"] for r in tables()["hum_표준담보사전"] if SC.parse(None).has(r)}
    assert set(default.std) == kept and default.meta["row_counts"]["hum_표준담보사전"] == len(kept)
    every = load(snap, scope="all")
    assert set(every.std) == {IN, DEATH, TEST} and every.meta["row_counts"]["hum_표준담보사전"] == 3


BARE, WAIT_ONLY, OTHER = "STD_CM_BARE", "STD_CA_WAIT_ONLY", "STD_CA_OTHER_ORG"   # 범위 안이지만 확정 급부가 없는 담보


def tables_with_bare() -> dict[str, list[dict]]:
    """범위 안 담보 셋을 더한 표: 매핑이 하나도 없는 담보(BARE), 대기 추천만 있는 담보(WAIT_ONLY), 이 표의 급부가 아닌 급부(화면
    밖 회사의 급부 따위)만 매핑된 담보(OTHER)."""
    out = tables()
    out["hum_표준담보사전"] += [
        row("hum_표준담보사전", 표준담보ID=BARE, 표준담보명="통원일당", 보장대분류="공통보장", 급부유형="통원", 비교기준단위만원=1,
            사용여부=True),
        row("hum_표준담보사전", 표준담보ID=WAIT_ONLY, 표준담보명="암 수술비", 보장대분류="암보장", 급부유형="수술",
            비교기준단위만원=100, 사용여부=True),
        row("hum_표준담보사전", 표준담보ID=OTHER, 표준담보명="암 입원일당", 보장대분류="암보장", 급부유형="입원", 비교기준단위만원=1,
            사용여부=True),
    ]
    out["sys_급부"].append(row("sys_급부", 급부ID=f"{TID}_Bsurg", 특약ID=TID, 원시급부명="암수술비", 급부역할="주급부",
                              기준가입금액만원=1000, 기준지급금액만원=100, 면책기간일수=0, 근거문서종류="요약서", 근거문서쪽수=3))
    out["hum_담보매핑"] += [
        row("hum_담보매핑", 급부ID=f"{TID}_Bsurg", 검토상태="대기", 추천표준담보ID=WAIT_ONLY, 추천표준담보명="암 수술비", 매핑확률=0.6),
        row("hum_담보매핑", 급부ID="OTHERORG_X_Tr_B1", 검토상태="자동확정", 확정표준담보ID=OTHER, 추천표준담보ID=OTHER),
    ]
    return out


def test_dictionary_rows_without_benefits_are_dropped():
    """급부가 없는 담보: 표의 급부 가운데 확정으로 매핑됐거나 대기 추천으로 이어진 급부가 하나도 없는 범위 안 담보는 사전에서
    빠진다. 대기 추천만 있는 담보는 남는다. 매핑 행은 바꾸지 않는다. --scope all 은 거르지 않는다."""
    src = tables_with_bare()
    assert SC.without_benefits(src, FIVE) == {BARE, OTHER}
    out = SC.filter_tables(src, FIVE)
    assert [r["표준담보ID"] for r in out["hum_표준담보사전"]] == [IN, WAIT_ONLY]
    assert out["hum_담보매핑"][-2:] == src["hum_담보매핑"][-2:]
    assert src == tables_with_bare()
    assert SC.filter_tables(src, "all") == src and SC.without_benefits(src, "all") == set()
    # 매핑 탭이 없는 표 묶음(매핑을 알 수 없다)에는 이 규칙을 쓰지 않는다
    no_map = {k: v for k, v in src.items() if k != "hum_담보매핑"}
    assert SC.without_benefits(no_map, FIVE) == set()
    # 범위 밖 담보에 매핑된 급부를 대상외로 바꾼 뒤에도 남은 확정 급부가 있는 담보는 남는다
    data = Data(out)
    assert set(data.std) == {IN, WAIT_ONLY}


def test_load_drops_dictionary_rows_without_benefits(tmp_path):
    snap = tmp_path / "snapshot"
    write_snapshot(tables_with_bare(), snap, datetime(2026, 12, 2, 10, tzinfo=KST))
    data = load(snap, scope=FIVE)
    assert set(data.std) == {IN, WAIT_ONLY} and data.meta["row_counts"]["hum_표준담보사전"] == 2
    assert set(load(snap, scope="all").std) == {IN, DEATH, TEST, BARE, WAIT_ONLY, OTHER}


def test_screen_types_follow_the_scope():
    """치료 단계표의 열은 화면 범위의 급부유형이다(TYPE_ORDER 차례): FIVE 는 다섯, 기본 범위는 config 의 급부유형,
    --scope all 은 열 가지(lineup.TYPES 차례)."""
    assert SC.TYPE_ORDER == tuple(lineup.TYPES) and set(SC.TYPE_ORDER) == ALLOWED[("hum_표준담보사전", "급부유형")]
    assert SC.screen_types(FIVE) == ("진단", "수술", "치료", "입원", "통원") == S.JOURNEY_TYPES
    assert SC.screen_types() == tuple(t for t in SC.TYPE_ORDER if t in config.SCREEN_TYPES)
    assert set(SC.screen_types()) == set(config.SCREEN_TYPES)
    assert SC.screen_types("all") == tuple(lineup.TYPES) and len(SC.screen_types("all")) == 10
    assert SC.screen_types(SC.Scope(config.SCREEN_GROUPS, ("통원", "사망", "진단"))) == ("진단", "통원", "사망")


def test_journey_columns_follow_the_loaded_scope(tmp_path):
    snap = tmp_path / "snapshot"
    write_snapshot(tables(), snap, datetime(2026, 12, 2, 10, tzinfo=KST))
    narrow, wide = load(snap, scope=FIVE), load(snap, scope="all")
    assert narrow.screen_types == S.JOURNEY_TYPES and wide.screen_types == tuple(lineup.TYPES)
    grid = S.journey(narrow, VID, [])
    assert grid["열"] == list(S.JOURNEY_TYPES) and grid["종형"][0]["기타"] == 0
    grid = S.journey(wide, VID, [])
    assert grid["열"] == list(lineup.TYPES) and grid["종형"][0]["기타"] == 0
    assert grid["종형"][0]["합계"]["사망"] == 1 and grid["종형"][0]["합계"]["검사"] == 1   # 전에는 기타 2
    # Data 를 직접 만들면 범위를 모르므로 지금의 다섯 열이고, 다섯 밖은 기타로 센다
    direct = S.journey(Data(tables()), VID, [])
    assert direct["열"] == list(S.JOURNEY_TYPES) and direct["종형"][0]["기타"] == 2


@pytest.mark.parametrize("cmd", [
    ["scripts/build_site.py", "--scope", "all"],
    ["scripts/export_app_data.py", "--scope", "all"],
    ["proto_src/graph/build_data.py", "--scope", "all"],
])
def test_commands_refuse_to_write_other_scope_to_committed_files(cmd):
    targets = [ROOT / "site" / "v1" / "index.html", *SRC.glob("*.json"), ROOT / "proto_src" / "graph" / "graph.json"]
    before = {p: p.stat().st_mtime_ns for p in targets if p.exists()}
    run = subprocess.run([sys.executable, str(ROOT / cmd[0]), *cmd[1:]], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8", timeout=120)
    assert run.returncode == 1 and "화면 범위" in run.stdout and "쓰지 않는다" in run.stdout, run.stdout + run.stderr
    assert {p: p.stat().st_mtime_ns for p in targets if p.exists()} == before


def test_bad_scope_value_is_an_argument_error():
    run = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--scope", "wide", "--out", "/dev/null"],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=120)
    assert run.returncode == 2 and "--scope" in run.stderr


# ---------- 미리보기 스냅샷 도구 ----------
def test_preview_tool_applies_proposals_and_guards_its_output(tmp_path):
    src = tables()
    rows, n = P.apply_mapping(src, [{"급부ID": f"{TID}_Bout", "표준담보ID": DEATH},
                                    {"급부ID": f"{TID}_Bnone", "표준담보ID": IN}])
    assert n["반영"] == 1 and n["급부 없음(건너뜀)"] == 1
    got = {r["급부ID"]: r for r in rows}[f"{TID}_Bout"]
    # 기본은 실제 반영 도구(두 의견이 같은 급부)와 같은 꼴: 자동확정, 확정과 추천이 그 담보, 매핑확률은 비움
    assert P.DEFAULT_STATE == "자동확정"
    assert (got["검토상태"], got["확정표준담보ID"], got["추천표준담보ID"], got["추천표준담보명"], got["매핑확률"]) == \
        ("자동확정", DEATH, DEATH, "일반사망", None)
    rows, _ = P.apply_mapping(src, [{"급부ID": f"{TID}_Bout", "표준담보ID": DEATH}], state="승인")
    assert {r["급부ID"]: r for r in rows}[f"{TID}_Bout"]["검토상태"] == "승인"
    src["hum_담보매핑"] = src["hum_담보매핑"][:4]                   # Bout 의 매핑 행이 없을 때
    _, n = P.apply_mapping(src, [{"급부ID": f"{TID}_Bout", "표준담보ID": IN}], add_missing=False)
    assert n["매핑 행 없음(건너뜀)"] == 1 and n["반영"] == 0
    rows, n = P.apply_mapping(src, [{"급부ID": f"{TID}_Bout", "표준담보ID": IN}])     # 기본은 매핑 행을 새로 만든다
    new = {r["급부ID"]: r for r in rows}[f"{TID}_Bout"]
    assert n["새 매핑 행"] == 1 and set(new) == set(TABS["hum_담보매핑"].header)
    assert (new["검토상태"], new["확정표준담보ID"], new["원시급부명"], new["공시상품명"]) == ("자동확정", IN, "만기환급금", "우체국 건강보험")
    with pytest.raises(ValueError):
        P.apply_mapping(src, [{"급부ID": f"{TID}_Bin", "표준담보ID": "STD_NOT_THERE"}])
    assert P.dictionary_rows([{"비교기준단위만원": 1000.0, "x": 0.5}]) == [{"비교기준단위만원": 1000, "x": 0.5}]
    # 저장소 안이나 남의 폴더에는 쓰지 않는다
    assert P.out_refusal(ROOT / "out" / "preview") and P.out_refusal(ROOT / "data" / "snapshot")
    assert P.out_refusal(tmp_path / "new") is None
    (tmp_path / "other").mkdir()
    (tmp_path / "other" / "x.txt").write_text("x")
    assert P.out_refusal(tmp_path / "other")


def test_proposal_file_carries_only_ids():
    rows = P.read_jsonl(PROPOSAL)
    assert rows and all(set(r) == {"급부ID", "표준담보ID"} for r in rows)
    assert len({r["급부ID"] for r in rows}) == len(rows)
    seed = {r["표준담보ID"] for r in P.read_jsonl(SEED)}
    assert {r["표준담보ID"] for r in rows} <= seed


# ---------- 실제 스냅샷 ----------
def std_tokens(text: str) -> set[str]:
    return set(STD_TOKEN.findall(text))


def committed_time() -> str:
    return json.loads((SRC / "d.json").read_text(encoding="utf-8"))["asOf"]


@pytest.fixture(scope="module")
def now(tmp_path_factory):
    """지금 스냅샷으로 만든 화면 자료(분석 화면 자료 일곱, 관계 그래프 자료, 초기 버전 화면)."""
    data = load(SNAPSHOT)
    if data.meta.get("snapshot_at") != committed_time():
        pytest.skip("스냅샷이 커밋된 화면 자료보다 새것이다(주간 마감 자료가 들어온 뒤). 화면 자료를 다시 만든 뒤 본다")
    html = tmp_path_factory.mktemp("now") / "v1.html"
    build_site(SNAPSHOT, html)
    return {"texts": C4.export_texts(data, SRC), "graph": G.dumps(G.build(SNAPSHOT)[0]),
            "v1": html.read_text(encoding="utf-8")}


def screen_tables(snap: Path = SNAPSHOT) -> dict[str, list[dict]]:
    """화면에 올린 회사로 거른 스냅샷(load 가 범위를 거르기 직전의 표)."""
    from postlife.site import orgs as site_orgs
    return site_orgs.filter_tables(read_snapshot(snap))


@REAL
def test_scope_drops_only_out_of_scope_rows_and_rows_without_benefits_on_the_current_snapshot():
    """지금 스냅샷에서 거르기는 범위 밖 담보와 급부가 없는 담보만 사전에서 빼고, 범위 밖 담보를 가리키던 매핑 행만 대상외로 바꾼다.
    스냅샷의 사전이 87행이든 416행이든, 매핑을 새 담보로 옮기기 전이든 뒤든 성립한다(2026-12-03 사전을 시트에 올린 뒤 고침)."""
    tables = screen_tables()
    scope = SC.parse(None)
    gone, moved, bare = SC.out_of_scope(tables), SC.moved_benefits(tables), SC.without_benefits(tables)
    assert gone == {r["표준담보ID"] for r in tables["hum_표준담보사전"] if not scope.has(r)} and not bare & gone
    out = SC.filter_tables(tables)
    assert [r for r in tables["hum_표준담보사전"] if r["표준담보ID"] not in bare | gone] == out["hum_표준담보사전"]
    assert len(out["hum_담보매핑"]) == len(tables["hum_담보매핑"])
    assert {m["급부ID"] for m, n in zip(tables["hum_담보매핑"], out["hum_담보매핑"]) if m != n} == moved
    assert all(n["검토상태"] == SC.EXCLUDED for n in out["hum_담보매핑"] if n["급부ID"] in moved)
    assert all(out[t] == tables[t] for t in tables if t not in ("hum_표준담보사전", "hum_담보매핑"))
    # 빠진 담보(급부 없음)에는 확정 급부도 대기 추천 급부도 없고, 남은 담보에는 하나 이상 있다
    benefits = {b["급부ID"] for b in tables["sys_급부"]}
    linked = {m["확정표준담보ID"] if m["검토상태"] in SC.CONFIRMED else m["추천표준담보ID"]
              for m in tables["hum_담보매핑"] if m["급부ID"] in benefits and m["검토상태"] in (*SC.CONFIRMED, SC.WAITING)}
    assert not bare & linked and {r["표준담보ID"] for r in out["hum_표준담보사전"]} <= linked


@REAL
def test_dictionary_rows_without_benefits_are_not_in_the_screen_data(now):
    """급부가 없는 담보는 분석 화면 자료, 관계 그래프 자료, 초기 버전 화면 어디에도 없고, --scope all 이면 남는다."""
    bare = SC.without_benefits(screen_tables())
    assert bare
    v1 = json.dumps(read_payload(now["v1"]), ensure_ascii=False)
    texts = {**now["texts"], "graph.json": now["graph"], "v1": v1}
    leaked = {name: sorted(std_tokens(t) & bare) for name, t in texts.items() if std_tokens(t) & bare}
    assert not leaked, f"급부가 없는 담보ID 가 화면 자료에 있다: {leaked}"
    every = load(SNAPSHOT, scope="all")
    assert bare <= set(every.std)
    used = {s for s in bare if every.std[s].get("사용여부")}
    # 사용하는 담보가 모두 급부를 가지면 빈 집합이다(20개 기관 자료)
    assert used <= set(lineup.export(every)["stds"])
    assert used <= set(graph_ids(G.dumps(G.build(SNAPSHOT, None, "all")[0]), "STD_"))


@REAL
def test_journey_columns_on_the_current_snapshot(now):
    """치료 단계표의 열: 기본 범위는 config 의 급부유형(커밋된 sales.json 과 같다), --scope all 은 열 가지."""
    sales = json.loads(now["texts"]["sales.json"])
    for b in sales["기준별"].values():
        grid = b["치료여정"]
        assert grid["열"] == list(SC.screen_types()) and all(r["기타"] == 0 for r in grid["종형"])
    every = load(SNAPSHOT, scope="all")
    ctx = S._Ctx(every, None, None)
    base = ctx.bases[0]
    assert S.journey(every, base, ctx=ctx)["열"] == list(lineup.TYPES)


@REAL
def test_current_screen_data_is_byte_identical_to_committed_files(now):
    stale = [n for n in C4.FILES if now["texts"][n] != (SRC / n).read_text(encoding="utf-8")]
    assert not stale, f"기본 범위로 만든 {stale} 가 커밋된 파일과 다르다"
    assert now["graph"] == (ROOT / "proto_src" / "graph" / "graph.json").read_text(encoding="utf-8")
    assert now["v1"] == (ROOT / "site" / "v1" / "index.html").read_text(encoding="utf-8")


def make_preview(tmp_path_factory, name: str, mapping: Path | None) -> Path:
    snap = tmp_path_factory.mktemp(name) / "snapshot"
    info = P.make(SNAPSHOT, snap, SEED, mapping)
    # 시드 사전: 2026-12-02 사전 확장의 416행, 2026-12-15 사전 보완(17행 추가)부터 433행, 2026-12-22 사전 보완(2행 추가)부터
    # 435행, 2026-12-28 사전 보완(29행 추가)부터 464행, 2026-12-30 사전 보완(19행 추가, 시트 반영 전)부터 483행,
    # 같은 날 2대질병 진단비(1행 추가, 시트 반영 전)부터 484행,
    # 2026-12-31 의 심부전 주요치료비와 비뇨기 로봇수술비(2행 추가, 시트 반영 전)부터 486행
    assert info["사전 행"] == 486
    return snap


def built(snap: Path, scope=None) -> dict:
    data = load(snap, scope=scope)
    return {"data": data, "texts": C4.export_texts(data, SRC), "graph": G.dumps(G.build(snap, None, scope)[0])}


@pytest.fixture(scope="module")
def preview_a(tmp_path_factory):
    """사전만 시드(486행)로 바꾼 스냅샷과 기본 범위로 만든 화면 자료, 초기 버전 화면. "five" 는 FIVE 로 만든 화면 자료다
    (기본 범위가 FIVE 와 같으면 다시 만들지 않고 기본 범위 자료를 쓴다)."""
    snap = make_preview(tmp_path_factory, "previewA", None)
    out = {"snap": snap, **built(snap)}
    html = tmp_path_factory.mktemp("previewA_v1") / "v1.html"
    build_site(snap, html)
    out["v1"] = html.read_text(encoding="utf-8")
    out["five"] = {"snap": snap, **(built(snap) if SC.is_default(FIVE) else built(snap, FIVE))}
    return out


@pytest.fixture(scope="module")
def preview_b(tmp_path_factory):
    """사전과 매핑 제안(data/proposals/담보매핑_6차행선지.jsonl)을 반영한 스냅샷과 FIVE 로 만든 화면 자료, 그 자료로 합친
    분석 화면과 초기 버전 화면."""
    snap = make_preview(tmp_path_factory, "previewB", PROPOSAL)
    out = {"snap": snap, **built(snap, FIVE)}
    work = tmp_path_factory.mktemp("previewB_src")
    for f in SRC.iterdir():
        if f.is_file():
            shutil.copyfile(f, work / f.name)
    C4.write_texts(out["texts"], work)
    (work / "graph.json").write_text(out["graph"], encoding="utf-8")
    page = work / "console4.html"
    run = subprocess.run([sys.executable, str(SRC / "build.py"), str(page), "--src", str(work)], cwd=ROOT,
                         capture_output=True, text=True, encoding="utf-8", timeout=600)
    out["build"] = (run.returncode, run.stdout + run.stderr, page)
    html = work / "v1.html"
    build_site(snap, html, scope=FIVE)
    out["v1"] = html.read_text(encoding="utf-8")
    return out


def graph_ids(graph_text: str, prefix: str) -> list[str]:
    return [n[0] for n in json.loads(graph_text)["nodes"] if str(n[0]).startswith(prefix)]


def check_in_scope(made: dict, extra_texts: dict[str, str] | None = None) -> None:
    """FIVE 로 만든 화면 자료(made)에 FIVE 밖의 담보가 없는지."""
    gone = SC.out_of_scope(read_snapshot(made["snap"]), FIVE)
    assert len(gone) > 200                                       # 사전 416행 가운데 범위 밖 담보
    d = json.loads(made["texts"]["d.json"])
    assert d["groups"] == [g for g in compare.GROUP_ORDER if g in FIVE.groups] and len(d["groups"]) == 5
    assert d["types"] == [t for t in lineup.TYPES if t in FIVE.types] and len(d["types"]) == 5
    assert all(d["std"][s]["group"] in FIVE.groups and d["std"][s]["type"] in FIVE.types for s in d["stds"])
    assert made["data"].std and all(FIVE.has(r) for r in made["data"].std.values())
    texts = {**made["texts"], "graph.json": made["graph"], **(extra_texts or {})}
    leaked = {name: sorted(std_tokens(t) & gone)[:5] for name, t in texts.items() if std_tokens(t) & gone}
    assert not leaked, f"범위 밖 담보ID 가 화면 자료에 있다: {leaked}"
    assert sorted(x[4:] for x in graph_ids(made["graph"], "CAT:")) == sorted(FIVE.groups)
    assert not set(graph_ids(made["graph"], "STD_")) & gone


@REAL
def test_dictionary_only_preview_keeps_five_groups_and_types(preview_a):
    check_in_scope(preview_a["five"])


@REAL
def test_dictionary_only_preview_makes_the_same_screen_data(preview_a, now):
    """사전만 시드로 올려도(매핑은 그대로) 화면 자료는 지금과 바이트까지 같다: 새 담보는 매핑이 없어 급부가 없는 담보로 빠진다.
    2026-12-15 사전 보완의 17행과 2026-12-22 사전 보완의 2행(시트 반영 전)도 같다."""
    # (스냅샷의 사전이 이미 416행이면 미리보기 스냅샷은 지금 스냅샷과 같은 내용이다. 2026-12-03 사전을 시트에 올린 뒤)
    diff = [n for n in C4.FILES if preview_a["texts"][n] != now["texts"][n]]
    assert not diff, f"사전만 올린 스냅샷의 {diff} 가 지금 화면 자료와 다르다"
    assert preview_a["graph"] == now["graph"]
    assert preview_a["v1"] == now["v1"]


@REAL
def test_mapping_preview_keeps_five_groups_and_types_and_builds(preview_b):
    code, log, page = preview_b["build"]
    assert code == 0 and page.exists(), log
    v1 = read_payload(preview_b["v1"])
    check_in_scope(preview_b, {"v1": json.dumps(v1, ensure_ascii=False)})


@REAL
def test_moved_benefits_are_excluded_in_the_mapping_preview(preview_b):
    """범위 밖 담보에 매핑된 급부(매핑 제안으로 옮긴 급부)는 대상외로 다뤄져 검수 대기와 미매핑으로 세지 않는다."""
    raw = read_snapshot(preview_b["snap"])
    moved = SC.moved_benefits(raw, FIVE)
    assert len(moved) > 1000
    data = preview_b["data"]
    on_screen = moved & set(data.benefits)
    assert on_screen
    for bid in on_screen:
        view = data.benefit_view(bid)
        assert (view["state"], view["std"], view["rec"]) == ("대상외", None, None), bid
    # 매핑 검수 대기: 담보 비교의 대기 급부(compare.collect 의 둘째, 셋째 값)에 들지 않는다
    for vid in data.variant_order:
        _, waiting, loose = compare.collect(data, vid)
        assert not ({v["id"] for vs in waiting.values() for v in vs} | {v["id"] for v in loose}) & moved, vid
    assert overview.build(data)["counts"]["waiting"] == sum(1 for m in data.mapping.values() if m["검토상태"] == "대기")
    # 관계 그래프: 미연결사유가 대상외이고 해당 엣지가 없다
    g = json.loads(preview_b["graph"])
    assert g["summary"]["종형"], "요약이 비었다"
    reasons: dict[str, int] = {}
    for t in g["summary"]["종형"].values():
        for k, v in t.get("미연결사유", {}).items():
            reasons[k] = reasons.get(k, 0) + v
    assert "사전밖" not in reasons and reasons.get("대상외", 0) >= len(on_screen)


@REAL
def test_scope_all_shows_every_group_and_type(preview_a):
    """--scope all 이면 거르지 않는다: 사전의 대분류 14개, 급부유형 10개가 화면 자료에 나온다."""
    data = load(preview_a["snap"], scope="all")
    d = lineup.export(data)
    assert len(d["groups"]) == 14 and len(d["types"]) == 10
    graph = G.dumps(G.build(preview_a["snap"], None, "all")[0])
    assert len(graph_ids(graph, "CAT:")) == 14 and len(graph_ids(graph, "STD_")) > 400
