"""NH농협생명 추출 대상 설정(data/targets/nhlife.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife import ids
from postlife.disclosure import sources
from postlife.extract import blocks, nhlife
from postlife.extract import reader_conditions as RC
from postlife.extract import reader_rows as RR
from postlife.extract import variants as VV
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/nhlife.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
[PRODUCT] = TARGETS["상품"]
CODE = "N0001217"
PLAIN, SIMPLE, SIMPLE355 = (f"{name} 표준형" for name in ("1형(일반가입형)", "2형(간편가입형Ⅱ)", "3형(355간편가입형Ⅱ)"))
ROLES = {PLAIN: "정밀비교", SIMPLE: "정밀비교", SIMPLE355: "인수기준비교"}
BANNED = [x["특약명"] for x in PRODUCT["갱신형특약제외"]]
CIRCULATION = "종합병원특정순환계질환(3~5종)통합치료특약(갱신형,비갱신형,무배당)_W"
PLAIN_ONLY = ["고혈압(원발성)약물치료특약(갱신형,비갱신형,무배당)_W", *(f"당뇨병(당화혈색소{x}%이상)진단특약(갱신형,비갱신형,무배당)_W" for x in ("6.5", "7.5", "9.0")),
              "통풍진단특약(갱신형,비갱신형,무배당)_W", "재해골절특약Ⅱ(갱신형,비갱신형,무배당)_W"]


def fake_index():
    return [{"기관": "NHLIFE", "상품코드": CODE, "상품명": "건강플러스NH통합보험(무배당)_2609", "판매시작일": "2026-09-01", "판매종료일": None,
             "문서": kind, "해시": f"h{kind}", "저장이름": f"nhlife_{CODE}_{kind}", "쪽수": 1} for kind in ("상품요약서", "사업방법서")]


def view(index, title, segment="", scopes=("",)):
    covers = tuple(RR.CoverView(RR.number(index, j), f"가나자금{j}", "가나로 진단된 때", "100만원", 1, s) for j, s in enumerate(scopes, 1))
    return RR.PieceView(index, title, (), "선택특약", segment, 1, 1, covers, ("(기준 : 특약가입금액 100만원)",))


def pieces():
    """추출 단위의 지어낸 묶음: 종마다 갈린 특약, 종 구분이 없는 특약, 갱신형만 있는 특약, 형마다 표가 갈린 특약."""
    out = [view(1, "가나주요치료특약(연간1회)(무배당)_W")]
    for title in ("가나진단특약(갱신형,비갱신형,무배당)_W", *PLAIN_ONLY):
        chained = title in PLAIN_ONLY[:4]
        out.append(view(len(out) + 1, title, "1종(갱신형)", ("기본형",) if chained else ("",)))
        out.append(view(len(out) + 1, title, "2종(비갱신형)", ("체증형",) if chained else ("",)))
    out.append(view(len(out) + 1, "급여가나특약(갱신형,무배당)_TW"))
    out.append(view(len(out) + 1, BANNED[0]))
    for kind in ("1종(갱신형)", "2종(비갱신형)"):
        out.append(view(len(out) + 1, CIRCULATION, kind, ("일반가입형", "355간편가입형Ⅱ")))
    return out


def chosen(name, renewed=False):
    """적재 스크립트가 한 종형에 넣는 추출 단위(build와 같은 순서)."""
    layout = L.layout_of("nhlife")
    mine, _, _ = L.variant_pieces(pieces(), name, layout, L.kinds_of(TARGETS).get((CODE, name)))
    if (CODE, name) in L.stages_of(TARGETS):
        mine, _, _ = RR.for_stages(mine, L.stages_of(TARGETS)[(CODE, name)], True)
    if (CODE, name) in L.excluded_of(TARGETS):
        mine, _ = L.drop_riders(mine, L.excluded_of(TARGETS)[(CODE, name)])
    return nhlife.with_renewal(mine, layout, renewed)


def test_targets_build_three_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 3
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {("NHLIFE_HEALTH_PLUS", "NHLIFE_HEALTH_PLUS_2609")}
    assert {(v.row["적용시작일"], v.row["공시상품명"]) for v in found} == {("2026-09-01", "건강플러스NH통합보험(무배당)_2609")}
    assert all(v["공시상품명"] == "건강플러스NH통합보험(무배당)_2609" for v in PRODUCT["종형"])
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "NHLIFE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "NHLIFE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns_in_the_words_of_the_document():
    plain, *simple = PRODUCT["종형"]
    assert plain["간편고지약칭"] == "일반" and not any(k in plain for k in VV.OPTIONAL)
    for v, years in zip(simple, (2, 5)):
        assert v["심사유형"] == "간편심사" and v["간편고지약칭"] == f"3.{years}.5" and v["고지입원수술년수"] == years
        assert v["고지중대질병목록"].split(", ") == ["암", "간경화", "협심증", "심근경색", "뇌졸중"] and v["고지중대질병수"] == 5
        assert v["고지수술포함여부"] is True and v["고지소견범위"] == "서면과 진료기록부"


def test_product_is_the_non_renewal_standard_form():
    assert (PRODUCT["갱신유형"], PRODUCT["갱신주기년"], PRODUCT["환급유형"], PRODUCT["납입면제적용"]) == ("비갱신", None, "표준형", False)
    assert PRODUCT["갱신형특약주기년"] == 20 and BANNED == ["수술특약(갱신형,무배당)_TW"] and RR.is_renewal(BANNED[0])
    assert L.kinds_of(TARGETS) == {(CODE, PLAIN): "2종", (CODE, SIMPLE): "2종"}
    assert L.stages_of(TARGETS) == {(CODE, PLAIN): ["일반가입형", "체증형"]}
    assert sources.SOURCES["nhlife"].targets == "data/targets/nhlife.json" and L.layout_of("nhlife") is blocks.NHLIFE


def test_simple_variant_excludes_the_riders_sold_only_to_the_plain_one():
    entries = L.excluded_of(TARGETS)
    assert list(entries) == [(CODE, SIMPLE)]
    assert [x["특약명"] for x in entries[(CODE, SIMPLE)]] == [*PLAIN_ONLY, CIRCULATION] and all(x["근거"] for x in entries[(CODE, SIMPLE)])


@pytest.mark.parametrize("name, count", [(PLAIN, 11), (SIMPLE, 4)])
def test_variants_take_the_non_renewal_kind_and_their_own_form(name, count):
    mine = chosen(name)
    assert len(mine) == count and {p.segment for p in mine} == {"", "2종(비갱신형)"}
    titles = {p.title for p in mine}
    assert titles.isdisjoint(PLAIN_ONLY) is (name == SIMPLE) and (CIRCULATION in titles) is (name == PLAIN)
    assert "355간편가입형Ⅱ" not in {c.only for p in mine for c in p.covers}


def test_only_the_renewal_only_riders_get_a_renewal_period():
    mine = chosen(PLAIN)
    years = L.renewal_years(mine, PRODUCT["갱신형특약주기년"], BANNED)
    assert years == {"급여가나특약(갱신형,무배당)_TW": 20}
    value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.AMOUNT, "기준가입금액만원": 100, "지급액만원": 100}
    built = RR.build_rows("NHLIFE_X", mine, {c.number: {**value, "번호": c.number} for p in mine for c in p.covers}, years)
    assert {r["원시특약명"] for r in built.riders if r["갱신여부"]} == set(years) and list(built.skipped_riders) == BANNED
    assert all(r["갱신주기년"] is None for r in built.riders if not r["갱신여부"])
    assert check_rows("sys_특약", built.riders) == {} and built.skipped == {}


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 문서와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 27, 18, 0, tzinfo=KST)
WAITED, WAITED_WRONG = "사아진단특약(갱신형,비갱신형,무배당)_W", "자차진단특약(갱신형,비갱신형,무배당)_W"
BOTH = "가나진단특약(갱신형,비갱신형,무배당)_W"
FROM = "계약일부터 그 날을 포함하여"                # 규칙(nhlife._START)이 찾는 어구
START_NOTE = f"주) 1. 이 특약의 ‘가나보장개시일’은 {FROM} 77일이 지난 날의 다음 날로 봅니다."
CUT_AMOUNT = "100만원 (다만, 가나 뒤 ‘1년이 지난 계약해당일 전일’ 이전이면 50% 적용)"


def loaded_pieces():
    """pieces()에 면책이 있는 특약 둘(종마다 추출 단위가 따로)과 종 구분이 없고 이름에 두 갱신유형이 함께 든 특약을 더한 것."""
    out = pieces()
    for title in (WAITED, WAITED_WRONG):
        for kind in ("1종(갱신형)", "2종(비갱신형)"):
            p = view(len(out) + 1, title, kind)
            c = RR.CoverView(RR.number(p.index, 1), "가나자금1", "‘가나보장개시일’ 이후에 가나로 진단된 때", CUT_AMOUNT, 1, "")
            out.append(RR.PieceView(p.index, title, (), p.label, kind, 1, 1, (c,), (*p.notes, START_NOTE)))
    out.append(view(len(out) + 1, "카타진단특약(갱신형,비갱신형,무배당)_W"))
    return out


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    """지어낸 추출 단위와 값 파일을 적재 스크립트의 load에 넣은 결과(메모리 시트)."""
    docs = tmp_path / "docs"
    docs.mkdir()
    for e in fake_index():
        (docs / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (loaded_pieces(), {}))
    lines = []
    for p in loaded_pieces():
        for c in p.covers:
            value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.AMOUNT, "기준가입금액만원": 100, "지급액만원": 100}
            if p.title in (WAITED, WAITED_WRONG):
                # 둘째 특약은 감액 조건의 1년(365일)을 면책 날수로 잘못 적은 값이다
                value |= {"감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}], "보장개시일": "가나보장개시일",
                          "면책일수": 77 if p.title == WAITED else 365}
            stored = RR.stored_value(value)
            lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "형": p.segment,
                          "조각지문": RR.cover_fingerprint(p, c), "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
    path = tmp_path / "values.jsonl"
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")

    def run():
        store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
        report = L.load(store, TARGETS, fake_index(), docs, {CODE: path}, NOW, layout=L.layout_of("nhlife"))
        assert report.written and not report.errors and not report.clashes
        return report, store.read(["sys_상품종형", "sys_특약", "sys_급부"])
    return run


def test_loading_marks_the_riders_of_the_non_renewal_kind_as_not_renewed(loaded):
    """적재 스크립트가 nhlife.with_renewal을 부르는지 본다. 부르지 않으면 이름의 "갱신형"만 보고 2종 특약을 20년 갱신으로 적는다."""
    _, sheet = loaded()
    names = {r["종형ID"]: r["종형명"] for r in sheet["sys_상품종형"]}
    assert set(names.values()) == set(ROLES)
    for name in (PLAIN, SIMPLE):
        riders = {r["원시특약명"]: (r["갱신여부"], r["갱신주기년"]) for r in sheet["sys_특약"] if names[r["종형ID"]] == name}
        assert {n for n, (renewed, _) in riders.items() if renewed} == {"급여가나특약(갱신형,무배당)_TW"}, name
        assert riders["급여가나특약(갱신형,무배당)_TW"] == (True, 20)
        for rider in (BOTH, WAITED, "카타진단특약(갱신형,비갱신형,무배당)_W"):
            assert riders[rider] == (False, None), (name, rider)


def test_loading_leaves_out_the_benefits_of_the_355_form(loaded):
    """1형 종형의 순환계 통합치료 특약에는 일반가입형 표의 세부보장만 든다. 적재가 읽을단계를 이 형식의 스위치 없이 고르면 3형 표의 줄도 든다."""
    report, sheet = loaded()
    names = {r["특약ID"]: r["원시특약명"] for r in sheet["sys_특약"]}
    assert [r["원시급부명"] for r in sheet["sys_급부"] if names[r["특약ID"]] == CIRCULATION] == ["가나자금1"]
    assert len(report.groups[0].out_of_stage) == 1


def test_loading_checks_waiting_days_against_the_named_start(loaded):
    """적재 스크립트가 nhlife.with_starts를 부르는지 본다. 부르지 않으면 감액 조건의 1년을 면책 365일로 적은 값도 행이 된다."""
    report, sheet = loaded()
    rider = {r["특약ID"]: r["원시특약명"] for r in sheet["sys_특약"]}
    waits = {rider[r["특약ID"]]: r["면책기간일수"] for r in sheet["sys_급부"] if rider[r["특약ID"]] in (WAITED, WAITED_WRONG)}
    assert waits == {WAITED: 77}
    [group] = report.groups
    [wrong] = [p.covers[0].number for p in loaded_pieces() if p.title == WAITED_WRONG and p.segment == "2종(비갱신형)"]
    assert "면책일수 365" in group.reasons[wrong] and wrong not in group.written


@pytest.mark.parametrize("org, done", [("NHLIFE", True), ("GANA", False), ("KYOBO", False)])
def test_loading_conditions_accepts_the_split_end_age_only_for_this_company(tmp_path, monkeypatch, org, done):
    """가입조건 적재가 종형의 기관코드를 기계 검사에 넘기는지 본다. 지어낸 쪽 글자와 값이고, 같은 값이라도 다른 회사 종형이면 예전처럼 쓰지 않는다."""
    page = "주계약 3형\n55세 12년납 만15세~37세 20세~36세\n만기 17년납 만15세~33세 20세~33세"
    monkeypatch.setattr(LC, "read_pages", lambda docs, stem, wanted: {n: page for n in wanted if n == 3})
    targets = {**copy.deepcopy(TARGETS), "기관코드": org}
    vid = ids.variant_id(org, CODE, SIMPLE355)
    value = {"표": "가", "근거쪽": 3, "근거낱말": ["3형"], "한도없음": True, "한도": [], "모름": [],
             "줄": [{"쪽": 3, "성별": "구분없음", "보험기간": "55세만기", "납입기간": "12년납", "최저나이": 15, "최고나이": 37, "최고나이식": ""}]}
    values = tmp_path / "values.jsonl"
    values.write_text(json.dumps({"종형ID": vid, "쪽범위": [3, 3], "sonnet": value, "opus": value, "판정": RC.CONFIRMED, "판정값": None},
                                 ensure_ascii=False) + "\n", encoding="utf-8")
    index = [{**e, "기관": org} for e in fake_index()]
    [rec] = [r for r in LC.prepare(targets, index, tmp_path, values, layout=L.layout_of("nhlife")).ready if r.종형ID == vid]
    assert bool(rec.가입조건) is done
    assert done or "보험기간 '55세만기'이 3쪽에 없음" in rec.건너뜀
