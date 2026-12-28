"""NH농협손해보험 추출 대상 설정(data/targets/nhfire.json)을 종형 만들기와 급부 적재, 가입조건 적재 스크립트가 그대로 받는지 본다.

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
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/nhfire.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
HEALTH, SIMPLE = TARGETS["상품"]
PLAIN = "6종(표준형, 납입면제미부가형)"


def simple(kind, form):
    return f"{kind}종(해약환급금미지급형Ⅱ(납입중0%,납입후50%)({form}간편심사형))"


ROLES = {PLAIN: ("D31185A", "정밀비교"), simple(5, 325): ("D313754", "정밀비교"), simple(1, 355): ("D313714", "인수기준비교"),
         simple(3, 335): ("D313734", "인수기준비교"), simple(7, 310): ("D313774", "인수기준비교")}


def fake_index():
    codes = [(v["공시상품코드"], p["모상품ID"]) for p in TARGETS["상품"] for v in p["종형"]]
    return [{"기관": "NHFIRE", "상품코드": c, "상품명": f"{p} {c}", "판매시작일": "2026-07-01", "판매종료일": None, "문서": kind,
             "해시": f"h{p}{kind}", "저장이름": f"nhfire_{c}_{kind}", "쪽수": 1} for c, p in codes for kind in ("상품요약서", "사업방법서")]


def view(index, title, form="", segment="", only="", main=False):
    c = RR.CoverView(RR.number(index, 1), title, "가나로 진단된 경우", "가입금액", 1, form)
    return RR.PieceView(index, title, (), "기본계약" if main else "가나 관련 특별약관", segment, 1, 1, (c,), (), only, main)


def chosen(product, pieces):
    """적재(load_reader_product.build)와 같은 순서로 정밀비교 종형의 추출 단위를 고른 이름들."""
    v = next(v for v in product["종형"] if v["비교역할구분"] == "정밀비교")
    mine = L.variant_pieces(pieces, v["종형명"], tables.NHFIRE, v.get("읽을종"))[0]
    mine = RR.for_stages(mine, v["읽을단계"])[0]
    return [p.title for p in L.drop_riders(mine, v.get(L.EXCLUDE_KEY) or [])[0]]


def test_targets_build_five_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: (v.row["공시상품코드"], v.row["비교역할구분"]) for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 5
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {
        ("NHFIRE_GASEONGBI_GOOD_HEALTH_SE", "NHFIRE_GASEONGBI_GOOD_HEALTH_SE_2604"),
        ("NHFIRE_HANARO_SIMPLE_HEALTH_SE", "NHFIRE_HANARO_SIMPLE_HEALTH_SE_2601")}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "NHFIRE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "NHFIRE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    assert [v["간편고지약칭"] for v in HEALTH["종형"]] == ["일반"]
    asked = {v["간편고지약칭"]: (v["고지최근소견개월"], v["고지입원수술년수"], v["고지중대질병년수"], v["고지중대질병수"]) for v in SIMPLE["종형"]}
    # 310 유형에는 중대질병을 묻는 질문이 없다. 질문이 없다는 뜻으로 년수와 수를 0으로 적는다
    assert asked == {"3.5.5": (3, 5, 5, 6), "3.3.5": (3, 3, 5, 6), "3.2.5": (3, 2, 5, 1), "3.1.0": (3, 1, 0, 0)}
    for v in SIMPLE["종형"]:
        assert v["심사유형"] == "간편심사" and v["고지수술포함여부"] is True
        assert len((v["고지중대질병목록"] or "").split(", ")) == max(v["고지중대질병수"], 1)


def test_the_general_product_takes_only_the_riders_of_its_own_kind():
    pieces = [view(1, "갱신형 가나진단비", "갱신형"), view(2, "가나진단비", "세만기형"), view(3, "갱신형 다라치료비"), view(4, "보험료납입면제대상", "세만기형"),
              view(5, "갱신형 보험료납입면제대상", "갱신형"), view(6, "보험료납입지원(유사암진단)", only="1종, 3종만 판매"),
              view(7, "마바진단비(체증형)", only="3종, 4종, 5종, 6종만 판매"), view(8, "보험료보장(암)")]
    assert chosen(HEALTH, pieces) == ["가나진단비", "갱신형 다라치료비", "마바진단비(체증형)", "보험료보장(암)"]
    with pytest.raises(ValueError, match="추출 단위에 없음"):
        chosen(HEALTH, pieces[:3])                          # 제외특약의 이름은 요약서에 꼭 있어야 한다


def test_the_simple_product_takes_only_its_own_segment_and_form():
    pieces = [view(1, "가나진단비(325간편가입)", "비갱신형", "325간편심사형"), view(2, "갱신형 가나진단비(325간편가입)", "갱신형", "325간편심사형"),
              view(3, "전이암진단비(325간편가입)", "세만기형", "325간편심사형"), view(4, "갱신형 다라치료비(325간편가입)", "", "325간편심사형"),
              view(5, "가나진단비(355간편가입)", "비갱신형", "355간편심사형"), view(6, "보험료납입면제대상(325간편가입)", "비갱신형", "325간편심사형")]
    assert chosen(SIMPLE, pieces) == ["가나진단비(325간편가입)", "전이암진단비(325간편가입)", "갱신형 다라치료비(325간편가입)", "보험료납입면제대상(325간편가입)"]
    for v in SIMPLE["종형"]:                                # 종형마다 자기 구간의 추출 단위와 이어진다
        parts = [view(k, "가나", "비갱신형", f"{form}간편심사형") for k, form in enumerate((355, 335, 325, 310), 1)]
        [mine] = L.variant_pieces(parts, v["종형명"], tables.NHFIRE, None)[0]
        assert mine.segment[:3] == v["간편고지약칭"].replace(".", "")


def test_renewal_riders_are_ten_year_and_none_is_excluded():
    assert [(p["갱신형특약주기년"], p["갱신형특약제외"]) for p in TARGETS["상품"]] == [(10, []), (10, [])]
    years = L.renewal_years([view(1, "가나진단비"), view(2, "갱신형 다라치료비")], 10, [])
    assert years == {"갱신형 다라치료비": 10}


def test_condition_loading_finds_the_main_contract_of_the_chosen_form(tmp_path, monkeypatch):
    """주계약도 갱신형과 세만기형 추출 단위가 따로 있다. 가입조건 적재는 읽을단계의 형태만 주계약 행으로 본다."""
    names = LC.main_names(HEALTH["기본계약이름"]["이름"])
    pieces = [view(k, t, f, main=True) for k, (t, f) in enumerate(
        [(p + n, f) for n in names for p, f in (("갱신형 ", "갱신형"), ("", "세만기형"))] + [("보험료납입면제대상", "세만기형")], 1)]
    pieces[-1] = view(5, "보험료납입면제대상", "세만기형")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces, {1: "가나"}))
    for e in fake_index():
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    found, _ = VV.build(TARGETS, fake_index())
    v = next(v for v in found if v.row["종형명"] == PLAIN)
    mains = LC.Summaries(tmp_path, TARGETS, tables.NHFIRE).mains(v)
    assert [(r["원시특약명"], r["갱신여부"]) for r in mains] == [(n, False) for n in names]
    assert LC.shared_table_main(mains, HEALTH["기본계약이름"]["이름"])["원시특약명"] == names[0]


@pytest.mark.parametrize("product", TARGETS["상품"], ids=lambda p: p["모상품ID"])
def test_products_name_their_main_contract(product):
    assert product["기본계약이름"]["이름"] and product["갱신유형"] == "비갱신" and product["갱신주기년"] is None
    assert "추출방식" not in product and "표읽기" not in product and "면책안내" not in product


def test_wait_table_pairs_are_only_for_the_general_product():
    assert L.layout_of("nhfire") is tables.NHFIRE and sources.SOURCES["nhfire"].targets == "data/targets/nhfire.json"
    pairs = tables.wait_pairs(HEALTH)
    assert len(pairs) == 2 and all(a.replace("(유사암제외)", "") == b for a, b in pairs.items()) and tables.wait_pairs(SIMPLE) == {}
    for path in PATH.parent.glob("*.json"):
        if path != PATH:
            assert f'"{tables.WAIT_PAIR_KEY}"' not in path.read_text(encoding="utf-8"), path.name
