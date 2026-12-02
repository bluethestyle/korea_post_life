"""화면 자료의 같은 보장금액 기준 월 보험료(cover.json 의 같은보장금액보험료) 규약 검사. 규약은 proto_src/console4/API.md
"같은 보장금액 기준 월 보험료". 2026-12-02 실무자 의견("보험료 비교는 빼고 보장금액으로 비교")으로 화면 자료에는 기본으로 싣지 않는다
(config.SCREEN_PREMIUM 이 거짓). 기본 내보내기와 커밋된 cover.json 에 열쇠가 없는지 보고, 켰을 때(premium=True)의 계산은 그대로 본다:
지금 스냅샷에는 보험료 행이 없어 모든 칸이 "보험료 자료 없음"이어야 하고, 커밋된 행 패키지의 행을 스냅샷에 더한 가상 자료로는 환산과
조건, 합계가 규칙대로인지 본다. 보험료 행을 더해도 cover.json 의 다른 열쇠는 바뀌지 않아야 한다."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from postlife import config
from postlife.extract import premium_rows as PR
from postlife.site import console4 as C4
from postlife.site import premium as PM
from postlife.site.model import Data, load

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
SRC = ROOT / "proto_src" / "console4"
KEY = "같은보장금액보험료"
VERDICT_WORDS = ("우위", "열위", "나음", "못함")

pytestmark = pytest.mark.skipif(not (SNAPSHOT / "meta.json").exists(), reason="실제 스냅샷(data/snapshot)이 없다")

VALUE = {"보험기간": str, "납입기간": str, "갱신": bool, "기준가입": (int, float), "기준보험료": int, "월보험료": int}
TOGETHER = ("특약명", "가입", "월보험료", "보험기간", "납입기간", "갱신", "사유")


def cover_of(data: Data, premium: bool = True) -> dict:
    """premium=True 는 보험료를 켠 내보내기(계산 검사용), False 는 화면 기본과 같은 내보내기."""
    texts = C4.export_texts(data, SRC, premium=premium)
    first = texts["tab4.js"].split("\n", 1)[0]
    assert first == C4.LINE_HEAD + texts["cover.json"] + ";"
    return json.loads(texts["cover.json"])


def with_packages(orgs=None) -> Data:
    data = load(SNAPSHOT, orgs)
    rows = [r for org in PR.ORGS for r in PR.rows_of(PR.read(PR.default_path(ROOT, org), org, ROOT)) if r["특약ID"] in data.riders]
    return Data({**data.tables, PR.TAB: rows}, data.meta)


@pytest.fixture(scope="module")
def real():
    return cover_of(load(SNAPSHOT))


@pytest.fixture(scope="module")
def virtual():
    data = with_packages()
    return data, cover_of(data)


@pytest.fixture(scope="module")
def virtual_all():
    data = with_packages("all")
    return data, cover_of(data)


def contract_errors(cv: dict, data: Data | None = None) -> list[str]:
    """같은보장금액보험료의 형식과 규칙. data 를 주면 값이 그 자료의 보험료 행과 맞는지도 본다."""
    errs = []
    P = cv.get(KEY)
    if not isinstance(P, dict) or set(P) != {"칸", "문장", "글"}:
        return [f"{KEY} 가 {{칸, 문장, 글}} 가 아니다"]
    g = P["글"]
    conds = [(c["나이"], c["성별"]) for c in g["조건"]]
    if not (isinstance(g["설명"], str) and g["식"] == PM.FORMULA and g["기준조건"] == cv["같은보장금액글"]["기준조건"]):
        errs.append("글의 설명, 식, 기준조건이 규약과 다르다")
    if conds[0] != (g["기준조건"]["나이"], g["기준조건"]["성별"]) or len(set(conds)) != 6:
        errs.append("조건의 첫 항목이 기본 조건이 아니거나 조건이 여섯이 아니다")
    if len(P["칸"]) != len(cv["같은보장금액칸"]):
        errs.append("칸의 길이가 같은보장금액칸과 다르다")
    if set(P["문장"]) != set(cv["b"]) or any(set(P["문장"][v]) != set(cv["b"][v]["같은보장금액"]) for v in cv["b"]):
        errs.append("문장의 기준 종형과 담보가 같은보장금액과 다르다")
    rows = None
    if data is not None:
        rows = {}
        for r in data.tables.get(PR.TAB, []):
            rows.setdefault((r["특약ID"], r["가입나이"], r["성별"]), []).append(r)
    for k, (c, same) in enumerate(zip(P["칸"], cv["같은보장금액칸"])):
        if set(c) != {"계산", "사유", "특약명", "가입", "따라옴", "조건", "알림"}:
            errs.append(f"칸 {k}: 열쇠가 다르다")
            continue
        if not c["계산"]:
            if not c["사유"] or c["조건"] or c["알림"]:
                errs.append(f"칸 {k}: 계산하지 않은 칸에 사유가 없거나 조건이 있다")
            continue
        if not same["계산"] or c["가입"] != same["가입"] or c["특약명"] != same["특약명"] or c["따라옴"] != len(same["따라옴"]):
            errs.append(f"칸 {k}: 같은 보장금액 칸과 가입금액, 특약, 따라오는 급부 수가 다르다")
        if PM.NOTE_PROPORTIONAL not in c["알림"] or [(x["나이"], x["성별"]) for x in c["조건"]] != conds:
            errs.append(f"칸 {k}: 정비례 알림이 없거나 조건 차례가 글과 다르다")
        for x in c["조건"]:
            if not x["계산"]:
                if x["값"] or x["사유"] != [PM.REASON_NO_COND]:
                    errs.append(f"칸 {k}: 계산하지 않은 조건에 값이 있다")
                continue
            for v in x["값"]:
                if any(not isinstance(v[f], t) for f, t in VALUE.items()):
                    errs.append(f"칸 {k}: 값의 형이 다르다")
                elif v["월보험료"] != PM.half_up(c["가입"] * v["기준보험료"] / v["기준가입"]):
                    errs.append(f"칸 {k}: 월 보험료가 가입금액 x 월납보험료 ÷ 기준 가입금액이 아니다")
            if len(x["함께"]) != len(same["함께"]) or any(set(t) != set(TOGETHER) for t in x["함께"]):
                errs.append(f"칸 {k}: 함께 가입하는 특약이 같은 보장금액 칸과 다르다")
            parts = [t["월보험료"] for t in x["함께"]]
            if None in parts:
                if x["합계"] is not None or x["합계사유"] not in (PM.TOTAL_NO_DATA, PM.TOTAL_NO_AMOUNT):
                    errs.append(f"칸 {k}: 함께 가입 특약의 보험료가 비었는데 합계가 있다")
            elif x["합계"] != x["값"][0]["월보험료"] + sum(parts):
                errs.append(f"칸 {k}: 합계가 첫 값과 함께 가입 특약의 합이 아니다")
            if rows is not None:
                tid = next((t for t, r in data.riders.items() if r["원시특약명"] == c["특약명"]
                            and (t, x["나이"], x["성별"]) in rows), None)
                if tid is None:
                    errs.append(f"칸 {k}: 그 나이와 성별의 보험료 행이 자료에 없다")
    # 글의 설명은 "비교 결과(우위, 열위)는 산출하지 않습니다"라고 적으므로 칸과 문장만 본다
    if any(w in json.dumps([P["칸"], P["문장"]], ensure_ascii=False) for w in VERDICT_WORDS):
        errs.append("같은보장금액보험료의 칸이나 문장에 비교 결과 글자가 있다")
    return errs


def test_current_snapshot_cells_follow_the_contract_and_say_so_when_there_is_no_premium(real):
    """보험료를 켠 화면 자료는 주간 마감 자료에 보험료 행이 있든 없든 계약을 지킨다. 행이 하나도 없으면 모든 항목이
    "보험료 자료 없음"이다(2026-12-02 적재 뒤로는 행이 있다)."""
    assert contract_errors(real) == []
    if not load(SNAPSHOT).tables.get("sys_보험료예시"):
        assert {json.dumps(c, ensure_ascii=False) for c in real[KEY]["칸"]} == {json.dumps(
            {"계산": False, "사유": [PM.REASON_NO_DATA], "특약명": None, "가입": None, "따라옴": 0, "조건": [], "알림": []},
            ensure_ascii=False)}


def test_premium_is_off_by_default_and_only_drops_the_key(real):
    """화면 기본(config.SCREEN_PREMIUM)은 끈 상태이고, 기본 내보내기와 커밋된 cover.json 에는 열쇠가 없다. 끈 것과 켠 것은 이 열쇠
    말고는 같다(보험료를 빼도 다른 열쇠는 바뀌지 않는다)."""
    assert config.SCREEN_PREMIUM is False
    default = cover_of(load(SNAPSHOT), premium=None)
    assert KEY not in default
    assert {k: v for k, v in real.items() if k != KEY} == default
    committed = json.loads((SRC / "cover.json").read_text(encoding="utf-8"))
    assert KEY not in committed, "커밋된 화면 자료에 보험료 열쇠가 있다(2026-12-02 실무자 의견으로 화면에서 뺐다)"


def test_premium_rows_change_only_the_new_key(real, virtual):
    data, cv = virtual
    assert contract_errors(cv, data) == []
    assert {k: v for k, v in cv.items() if k != KEY} == {k: v for k, v in real.items() if k != KEY}
    done = [c for c in cv[KEY]["칸"] if c["계산"]]
    assert done, "가상 자료에서 보험료까지 계산한 칸이 없다"
    # 기본 조건에서 계산한 칸의 문장은 금액과 기간을 함께 적는다
    texts = [t for per in cv[KEY]["문장"].values() for t in per.values() if "월 보험료는" in t]
    assert texts and all("만기" in t or "종신" in t for t in texts)


def test_all_companies(virtual_all):
    data, cv = virtual_all
    assert contract_errors(cv, data) == []
    owners = {}
    for vid, b in cv["b"].items():
        for sid, x in b["같은보장금액"].items():
            for col, k in zip(b["cols"], x["칸"]):
                if k is not None:
                    owners[k] = data.variants[col]["기관코드"]
    orgs = {owners[k] for k, c in enumerate(cv[KEY]["칸"]) if c["계산"]}
    assert {"EPOST", "KYOBO", "HYUNDAI"} <= orgs, orgs


def test_contract_checker_catches_mismatch(virtual):
    data, cv = virtual
    broken = json.loads(json.dumps(cv))
    k = next(i for i, c in enumerate(broken[KEY]["칸"]) if c["계산"])
    broken[KEY]["칸"][k]["조건"][0]["값"][0]["월보험료"] += 1
    broken[KEY]["칸"].append(broken[KEY]["칸"][0])
    errs = contract_errors(broken, data)
    assert any("월 보험료가" in e for e in errs) and any("칸의 길이" in e for e in errs)
