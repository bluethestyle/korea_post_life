"""흥국생명 추출 대상 설정(data/targets/heungkuklife.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 적용범위 이름, 공시상품코드만 설정의 값이다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import blocks
from postlife.extract import reader_rows as RR
from postlife.extract import variants as VV
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/heungkuklife.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
PLAIN, SIMPLE = TARGETS["상품"]
TAIL = "간편심사형 해약환급금 미지급형V2 납입면제미적용형"
ROLES = {"비갱신형 표준형 기본형": "정밀비교", **{f"3{n}5{TAIL}": "정밀비교" if n == 2 else "인수기준비교" for n in range(1, 6)}}
PRECISE = {"P0001901": PLAIN["종형"][0], "P0010601": next(v for v in SIMPLE["종형"] if v["비교역할구분"] == "정밀비교")}
START = {"P0001901": "2026-11-02", "P0010601": "2026-10-07"}


def fake_index():
    names = {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]}
    return [{"기관": "HEUNGKUKLIFE", "상품코드": c, "상품명": n, "판매시작일": START[c], "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"heungkuklife_{c}_{kind}", "쪽수": 1}
            for c, n in names.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, *covers, segment="", notes=("[기준 : 특약가입금액 300만원]",), main=None):
    """covers는 (적용범위, 지급사유, 지급금액)."""
    made = tuple(RR.CoverView(RR.number(index, i), f"가나급여금{i}", reason, amount, 1, only)
                 for i, (only, reason, amount) in enumerate(covers or [("", "가나로 진단된 경우", "100만원")], 1))
    return RR.PieceView(index, title, (), "기본계약" if main else "선택특약", segment, 1, 1, made, notes, main=main)


def test_targets_build_six_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 6
    assert {(v.row["개정판ID"], v.row["적용시작일"]) for v in found} == {
        ("HEUNGKUKLIFE_DASARANG_TOTAL_2611", "2026-11-02"), ("HEUNGKUKLIFE_DASARANG_3N5_SIMPLE_HEALTH_2610", "2026-10-07")}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "HEUNGKUKLIFE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "HEUNGKUKLIFE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    [plain] = PLAIN["종형"]
    assert (plain["심사유형"], plain["간편고지약칭"]) == ("일반심사", "일반") and not any(k in plain for k in VV.OPTIONAL)
    for v in SIMPLE["종형"]:
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["심사유형"] == "간편심사" and v["종형명"] == f"3{years}5{TAIL}" and v["간편고지약칭"] == f"3.{years}.5"
        assert (v["고지최근소견개월"], v["고지입원수술년수"], v["고지중대질병년수"], v["고지수술포함여부"]) == (3, years, 5, True)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 6


def test_products_renew_every_twenty_years_and_exclude_no_rider():
    assert [(p["갱신유형"], p["갱신주기년"], p["갱신형특약주기년"], p["갱신형특약제외"]) for p in TARGETS["상품"]] == [("비갱신", None, 20, [])] * 2
    assert [p["환급유형"] for p in TARGETS["상품"]] == ["표준형", "해약환급금 미지급형(납입기간중 0%, 납입기간후 50%)"]
    assert L.excluded_of(TARGETS) == {} == L.kinds_of(TARGETS) and L.layout_of("heungkuklife") is blocks.HEUNGKUKLIFE
    assert sources.SOURCES["heungkuklife"].targets == "data/targets/heungkuklife.json" and not L.needs_pieces("heungkuklife")
    for p, count in ((PLAIN, 6), (SIMPLE, 3)):
        fixes = p[L.RENAME_KEY]
        assert len({RR._squash(x["요약서특약명"]) for x in fixes}) == len({RR._squash(x["특약명"]) for x in fixes}) == len(fixes) == count
        assert all(x["근거"] and x["특약명"].startswith("(무)") and x["요약서특약명"] != x["특약명"] for x in fixes)


def test_scopes_to_read_leave_out_the_renewed_contract_and_the_dearer_types():
    """읽을단계의 이름은 모두 뒤 단계가 이름으로 읽는 꼴이고(숫자를 종 번호로 읽지 않음), 금액만 다른 가입 유형은 가장 낮은 것 하나다."""
    for v in PRECISE.values():
        stages = v["읽을단계"]
        assert len(set(map(RR._squash, stages))) == len(stages) and "최초계약" in stages
        assert not any(x in s for s in stages for x in ("갱신계약", "고급형", "기준형", "4천만원"))
        assert all(RR.stage_of(RR.CoverView("R001-1", "가", "나", "다", 1, s)) == s for s in stages)
    rows = [("최초계약", "가", "1만원"), ("갱신계약", "가", "1만원"), ("유형(실속형, 2종)", "가", "1만원"), ("유형(고급형, 2종)", "가", "1만원"), ("", "가", "1만원")]
    kept, dropped, _ = RR.for_stages([view(1, "(무)가나특약", *rows)], PRECISE["P0001901"]["읽을단계"])
    assert [c.only for c in kept[0].covers] == ["최초계약", "유형(실속형, 2종)", ""] and dropped == ["R001-2", "R001-4"]
    assert all("읽을단계" not in v for v in SIMPLE["종형"] if v["비교역할구분"] != "정밀비교")


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 문서와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

WAIT = "이 특약의 가나보장개시일은 계약일부터 그 날을 포함하여 40일이 되는 날의 다음날입니다."
AFTER = "가나보장개시일 이후에 가나로 진단된 경우"
GOOD, WRONG_DAYS, WRONG_BASE = "(무)다라특약(갱신형)", "(무)마바특약", "(무)사아특약"


def pieces(code):
    if code == "P0010601":
        return [view(1, "주계약", main=True)] + [view(2 + i, x["요약서특약명"]) for i, x in enumerate(SIMPLE[L.RENAME_KEY])]
    notes = ("[최초계약]", "[기준 : 특약가입금액 300만원]", "[갱신계약]", "[기준 : 특약가입금액 900만원]", WAIT)
    stages = [("최초계약", AFTER, "100만원"), ("갱신계약", AFTER, "100만원")]
    out = [view(1, "주계약", segment="갱신형", main=True), view(2, "(무)갱신구간특약", segment="갱신형"), view(3, "주계약", segment="비갱신형", main=True)]
    out += [view(4 + i, n, *stages, segment="비갱신형", notes=notes) for i, n in enumerate((GOOD, WRONG_DAYS, WRONG_BASE))]
    return out + [view(7 + i, x["요약서특약명"], segment="비갱신형") for i, x in enumerate(PLAIN[L.RENAME_KEY])]


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    """지어낸 추출 단위와 값 파일을 적재 스크립트의 load에 넣은 결과(메모리 시트)."""
    for e in fake_index():
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces(pdf.stem.split("_")[1]), {}))
    values = {}
    for code in PRECISE:
        lines = []
        for p in pieces(code):
            for c in p.covers:
                value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.AMOUNT, "지급액만원": 100, "기준가입금액만원": 900 if p.title == WRONG_BASE else 300}
                if c.only:
                    value |= {"보장개시일": "가나보장개시일", "면책일수": 365 if p.title == WRONG_DAYS else 40}
                stored = RR.stored_value(value)
                lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c),
                              "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
        values[code] = tmp_path / f"{code}.jsonl"
        values[code].write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
    report = L.load(store, TARGETS, fake_index(), tmp_path, values, datetime(2026, 12, 28, 9, 0, tzinfo=KST), layout=L.layout_of("heungkuklife"))
    assert report.written and not report.errors and not report.clashes
    sheet = store.read(["sys_상품종형", "sys_특약", "sys_급부"])
    names = {r["종형ID"]: r["종형명"] for r in sheet["sys_상품종형"]}
    return report, {n: [r for r in sheet["sys_특약"] if names[r["종형ID"]] == n] for n in names.values()}, sheet["sys_급부"]


def test_only_the_plain_section_reaches_the_variant_with_the_corrected_names(loaded):
    _, riders, _ = loaded
    plain = {r["원시특약명"]: (r["담보구분"], r["갱신여부"], r["갱신주기년"]) for r in riders["비갱신형 표준형 기본형"]}
    fixed = {x["특약명"]: ("선택특약", RR.is_renewal(x["특약명"]), 20 if RR.is_renewal(x["특약명"]) else None) for x in PLAIN[L.RENAME_KEY]}
    assert plain == {"주계약": ("주계약", False, None), GOOD: ("선택특약", True, 20), WRONG_DAYS: ("선택특약", False, None),
                     WRONG_BASE: ("선택특약", False, None), **fixed}
    assert plain["(무)재해통합치료특약"][1] is False                          # 제목에 잘못 붙은 갱신형 표시를 뗀 특약
    assert {r["원시특약명"] for r in riders[f"325{TAIL}"]} == {"주계약", *(x["특약명"] for x in SIMPLE[L.RENAME_KEY])}
    assert all(riders[f"3{n}5{TAIL}"] == [] for n in (1, 3, 4, 5))


def test_loading_checks_the_waiting_days_and_the_base_line_of_the_first_contract(loaded):
    """적재 스크립트가 heungkuklife.with_rules를 부르는지 본다. 부르지 않으면 갱신계약 표의 기준 가입금액으로 적은 값이 행이 된다."""
    report, riders, benefits = loaded
    ids = {r["원시특약명"]: r["특약ID"] for r in riders["비갱신형 표준형 기본형"]}
    rows = {}
    for b in benefits:
        rows.setdefault(b["특약ID"], []).append(b)
    [good] = rows[ids[GOOD]]                                                  # 갱신계약 표는 행이 되지 않는다
    assert (good["면책기간일수"], good["기준가입금액만원"], good["기준지급금액만원"]) == (40, 300, 100)
    assert ids[WRONG_DAYS] not in rows and ids[WRONG_BASE] not in rows
    [group] = [g for g in report.groups if g.code == "P0001901"]
    held = [why for why in group.reasons.values() if why.startswith("기계 검사")]
    assert len(held) == 2 and any("면책일수 365" in x for x in held) and any("기준가입금액만원 900" in x for x in held)
    assert len(group.out_of_stage) == 3
