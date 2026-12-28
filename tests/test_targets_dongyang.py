"""동양생명 추출 대상 설정(data/targets/dongyang.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 공시상품코드 자리의 값, 적용범위 이름만 설정의 값이다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import blocks, dongyang
from postlife.extract import reader_rows as RR
from postlife.extract import variants as VV
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/dongyang.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
PLAIN, SIMPLE = TARGETS["상품"]
CODES = {"DYBOJANG": "무배당우리WON하는보장보험", "DYSIMPLEBOJANG": "무배당우리WON하는간편보장보험"}
PRECISE = {"DYBOJANG": "표준형", "DYSIMPLEBOJANG": "간편심사형(2) 표준형"}
LOW5, LOW2 = "최저 기준(특약 보험가입금액 5,000만원)", "최저 기준(특약 보험가입금액 2,000만원)"
NOW = datetime(2026, 12, 28, 9, 0, tzinfo=KST)
WAIT = "1. 가나보장개시일은 계약일(다만, 부활(효력회복)한 경우 부활(효력회복)일)부터 그 날을 포함하여 77일이 지난 날의 다음 날로 합니다."


def fake_index():
    return [{"기관": "TONGYANG", "상품코드": c, "상품명": n, "판매시작일": "2026-10-01", "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"dongyang_{c}_{kind}", "쪽수": 1} for c, n in CODES.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, scopes=("",), reason="가나로 진단된 때", notes=()):
    covers = tuple(RR.CoverView(RR.number(index, j), f"가나비{j}", reason, "100만원", 1, s) for j, s in enumerate(scopes, 1))
    return RR.PieceView(index, title, (title,), "선택특약", "", 1, 1, covers, ("[기준: 특약 보험가입금액 100만원]", *notes))


def pieces():
    base = "기준(특약 보험가입금액 {})"
    named = "가나보장개시일 이후에 가나로 진단된 때"
    return [view(1, "무배당가나특약A(L1)", reason=named, notes=[WAIT]), view(2, "무배당가나특약A(L2)", reason=named, notes=[WAIT]),
            view(3, "무배당다라특약(갱신형)"),
            view(4, "무배당통합마바특약A(L1)", (LOW5, base.format("8,000만원"))), view(5, "무배당통합마바특약A(L2)", (LOW5, base.format("8,000만원"))),
            view(6, "무배당통합사아특약A(L1)", (LOW2, base.format("5,000만원"))), view(7, "무배당통합사아특약A(L2)", (LOW2, base.format("5,000만원"))),
            view(8, "무배당자차간병특약", ("간병인사용", "간호간병통합서비스")), view(9, "무배당통합카타특약", ("남성형/여성형", "남성형", "여성형"))]


def test_targets_build_eight_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == []
    assert {v.row["종형명"]: v.row["비교역할구분"] for v in found} == {
        "표준형": "정밀비교", **{f"간편심사형({n}) 표준형": "정밀비교" if n == 2 else "인수기준비교" for n in range(7)}}
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 8
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {
        ("TONGYANG_WOORIWON_COVERAGE", "TONGYANG_WOORIWON_COVERAGE_2610"), ("TONGYANG_WOORIWON_SIMPLE_COVERAGE", "TONGYANG_WOORIWON_SIMPLE_COVERAGE_2610")}
    assert {(v.row["공시상품코드"], v.row["공시상품명"]) for v in found} == set(CODES.items())
    assert {v.row["적용시작일"] for v in found} == {"2026-10-01"}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "TONGYANG"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "TONGYANG"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    [plain] = PLAIN["종형"]
    assert plain["간편고지약칭"] == "일반" and not any(k in plain for k in VV.OPTIONAL)
    for years, v in enumerate(SIMPLE["종형"]):
        assert v["심사유형"] == "간편심사" and v["종형명"] == f"간편심사형({years}) 표준형" and v["간편고지약칭"] == f"3.{years}.5"
        assert v["고지입원수술년수"] == years and v.get("고지수술포함여부") is (True if years else None)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 7


@pytest.mark.parametrize("product", TARGETS["상품"], ids=lambda p: p["모상품ID"])
def test_products_are_the_standard_non_renewal_form_without_a_renewal_period(product):
    """갱신 주기는 받은 문서에서 확인하지 못했다. 근거 없이 적으면 갱신형 특약이 그 주기로 적재된다."""
    assert (product["갱신유형"], product["갱신주기년"], product["환급유형"], product["납입면제적용"]) == ("비갱신", None, "표준형", False)
    assert product["갱신형특약주기년"] is None and product["갱신형특약제외"] == [] and "미확인" in product["근거"]
    assert product["기본계약이름"]["이름"] in CODES.values() and "추출방식" not in product
    twin = product[dongyang.TWIN_KEY]
    assert (twin["표시"], twin["짝"]) == ("(L2)", "(L1)") and twin["근거"]
    assert sources.SOURCES["dongyang"].targets == "data/targets/dongyang.json" and L.layout_of("dongyang") is blocks.DONGYANG


def test_only_this_company_drops_twins():
    for path in PATH.parent.glob("*.json"):
        if path != PATH:
            assert dongyang.TWIN_KEY not in path.read_text(encoding="utf-8"), path.name


def test_each_precise_variant_reads_the_lowest_base_and_every_form():
    stages = L.stages_of(TARGETS)
    assert set(stages) == set(PRECISE.items())
    for key, names in stages.items():
        assert names[:2] == [LOW5, LOW2] and len(set(names)) == len(names)
        assert not any(RR.scope_kinds(n) for n in names)                 # 숫자가 종 번호로 읽히면 단계로 고를 수 없다
        assert ("기납입보험료형(암)" in names) is (key[0] == "DYBOJANG")    # 보험료환급특약은 보장보험에만 있다


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    docs = tmp_path / "docs"
    docs.mkdir()
    for e in fake_index():
        (docs / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces(), {}))

    def run(days=77):
        lines = []
        for p in pieces():
            for c in p.covers:
                base = {LOW5: 5000, LOW2: 2000}.get(c.only, 100)
                value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.AMOUNT, "기준가입금액만원": base, "지급액만원": 100}
                if "보장개시일" in c.reason:
                    value |= {"면책일수": days, "보장개시일": "가나보장개시일"}
                stored = RR.stored_value(value)
                lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c),
                              "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
        path = tmp_path / "values.jsonl"
        path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
        store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
        report = L.load(store, TARGETS, fake_index(), docs, {c: path for c in CODES}, NOW, layout=L.layout_of("dongyang"))
        assert report.written and not report.errors and not report.clashes
        return report, store.read(["sys_상품종형", "sys_특약", "sys_급부"])
    return run


def test_loading_takes_one_twin_one_base_and_no_renewal_rider(loaded):
    report, sheet = loaded()
    names = {r["종형ID"]: (r["공시상품코드"], r["종형명"]) for r in sheet["sys_상품종형"]}
    assert len(names) == 8 and {names[r["종형ID"]] for r in sheet["sys_특약"]} == set(PRECISE.items())
    riders = {r["특약ID"]: (names[r["종형ID"]][0], r["원시특약명"]) for r in sheet["sys_특약"]}
    assert not any(r["갱신여부"] for r in sheet["sys_특약"])
    for code in CODES:
        got = {}
        for b in sheet["sys_급부"]:
            if riders[b["특약ID"]][0] == code:
                got.setdefault(riders[b["특약ID"]][1], []).append((b["원시급부명"], b["기준가입금액만원"], b["면책기간일수"]))
        assert {k: sorted(x) for k, x in got.items()} == {"무배당가나특약A(L1)": [("가나비1", 100, 77)], "무배당통합마바특약A(L1)": [("가나비1", 5000, 0)],
                       "무배당통합사아특약A(L1)": [("가나비1", 2000, 0)],
                       "무배당자차간병특약": [("가나비1", 100, 0), ("가나비2", 100, 0)],
                       "무배당통합카타특약": [("가나비1", 100, 0), ("가나비2", 100, 0), ("가나비3", 100, 0)]}
    for group in report.groups:
        assert set(group.out_of_variant) == {"R002-1", "R005-1", "R005-2", "R007-1", "R007-2"} and set(group.out_of_stage) == {"R004-2", "R006-2"}
        assert group.reasons == {"R003-1": L.NO_YEARS}


def test_loading_checks_waiting_days_against_the_named_start(loaded):
    """적재 스크립트가 dongyang.attach를 부르는지 본다. 부르지 않으면 이 형식의 날수 대조가 빠진다."""
    report, sheet = loaded(30)
    riders = {r["특약ID"]: r["원시특약명"] for r in sheet["sys_특약"]}
    assert "무배당가나특약A(L1)" not in {riders[b["특약ID"]] for b in sheet["sys_급부"]}
    assert all("풀이 문단의 그 보장개시일은 77일" in g.reasons["R001-1"] for g in report.groups)
