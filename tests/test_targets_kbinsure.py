"""KB손해보험 추출 대상 설정(data/targets/kbinsure.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import json
import sys
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract import variants as VV
from postlife.extract import wait_guide
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/kbinsure.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
HEALTH, SIMPLE = TARGETS["상품"]
HEAD = "3종(간편심사형) 1형(해약환급금지급형) 납입면제 미적용형 "
ROLES = {"3종(2대 납입면제 기본형)": "정밀비교", HEAD + "3.2.5형": "정밀비교",
         **{HEAD + f"3.{n}.5형": "인수기준비교" for n in (0, 1, 3, 4, 5)}}


def fake_index():
    names = {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]}
    return [{"기관": "KB", "상품코드": c, "상품명": n, "판매시작일": "2026-10-01", "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"kbinsure_{c}_{kind}", "쪽수": 1}
            for c, n in names.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, segment=""):
    cover = RR.CoverView(RR.number(index, 1), title, "가나로 진단된 경우", "가입금액", 1)
    return RR.PieceView(index, title, (), "가나 관련 특별약관", segment, 1, 1, (cover,))


def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {
        ("KB_YES365_HEALTH_SE", "KB_YES365_HEALTH_SE_2609"),
        ("KB_3N5_SIMPLE_HEALTH_PLUS_SE", "KB_3N5_SIMPLE_HEALTH_PLUS_SE_2609")}
    assert {v.row["적용시작일"] for v in found} == {"2026-10-01"}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "KB"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "KB"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    assert [v["간편고지약칭"] for v in HEALTH["종형"]] == ["일반"]
    for v in SIMPLE["종형"]:
        assert v["심사유형"] == "간편심사" and v["종형명"] == f"{HEAD}{v['간편고지약칭']}형"
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["고지입원수술년수"] == years and v["고지수술포함여부"] is (True if years else None)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 6


def test_excluded_riders_are_named_once_and_marked_as_renewal():
    assert [p["갱신형특약주기년"] for p in TARGETS["상품"]] == [20, 20]
    for p, count in ((HEALTH, 16), (SIMPLE, 14)):
        names = [x["특약명"] for x in p["갱신형특약제외"]]
        assert len({RR._squash(n) for n in names}) == len(names) == count
        assert all(RR.is_renewal(n) and x["근거"] for n, x in zip(names, p["갱신형특약제외"]))
    out = {key[1]: [x["특약명"] for x in entries] for key, entries in L.excluded_of(TARGETS).items()}
    assert out == {
        "3종(2대 납입면제 기본형)": ["보험료납입면제대상보장(5대환급)", "보험료납입면제대상보장(8대기본)", "보험료납입지원(유사암진단)"],
        HEAD + "3.2.5형": ["보험료납입면제대상보장(5대기본)(간편가입)", "보험료납입면제대상보장(6대기본)(간편가입)",
                         "보험료납입지원(유사암진단)(간편가입)"]}


def test_renewal_years_reach_the_renewal_riders_but_not_the_excluded_ones():
    banned = [x["특약명"] for x in HEALTH["갱신형특약제외"]]
    pieces = [view(1, "가나진단비"), view(2, "가나진단비【갱신계약】"), view(3, banned[0])]
    years = L.renewal_years(pieces, HEALTH["갱신형특약주기년"], banned)
    assert years == {"가나진단비【갱신계약】": 20}
    ratio = {**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100, "쪽": 1}
    readings = {c.number: {**ratio, "번호": c.number} for p in pieces for c in p.covers}
    built = RR.build_rows("KB_X", pieces, readings, years)
    assert [(r["원시특약명"], r["갱신여부"], r["갱신주기년"]) for r in built.riders] == [
        ("가나진단비", False, None), ("가나진단비【갱신계약】", True, 20)]
    assert list(built.skipped_riders) == [banned[0]] and check_rows("sys_특약", built.riders) == {}


def test_simple_variants_take_only_the_simple_part_of_the_summary():
    layout = L.layout_of("kbinsure")
    assert layout is tables.KBINSURE and sources.SOURCES["kbinsure"].targets == "data/targets/kbinsure.json"
    pieces = [view(1, "가나진단비(간편가입)", "간편심사형"), view(2, "가나진단비", "일반심사형")]
    for v in SIMPLE["종형"]:
        assert [p.index for p in L.variant_pieces(pieces, v["종형명"], layout, None)[0]] == [1], v["종형명"]
    plain = [view(1, "가나진단비"), view(2, "다라진단비")]                 # Yes!365 요약서에는 형 구간이 없다
    assert L.variant_pieces(plain, HEALTH["종형"][0]["종형명"], layout, None)[0] == plain


@pytest.mark.parametrize("product", TARGETS["상품"], ids=lambda p: p["모상품ID"])
def test_products_name_their_main_contract(product):
    assert product["기본계약이름"]["이름"] and product["갱신유형"] == "비갱신" and product["갱신주기년"] is None
    assert "추출방식" not in product and "표읽기" not in product        # 상품 전체가 이중 추출이고 표 읽기 보완은 형식에 들어 있다


def test_only_the_simple_product_reads_waiting_days_from_the_method_document():
    """면책안내는 3.N.5 상품에만 있고, 특약명짝은 어순만 다른 이름이며, 다른 회사의 대상 설정에는 없다."""
    setting = SIMPLE[wait_guide.KEY]
    assert (setting["문서"], setting["쪽"]) == ("사업방법서", [53, 54]) and setting["근거"] and wait_guide.KEY not in HEALTH
    assert all(wait_guide._letters(x["요약서특약명"]) == wait_guide._letters(x["안내특약명"]) and x["근거"] for x in setting["특약명짝"])
    for path in PATH.parent.glob("*.json"):
        if path != PATH:
            assert f'"{wait_guide.KEY}"' not in path.read_text(encoding="utf-8"), path.name
