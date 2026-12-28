"""신한라이프 추출 대상 설정(data/targets/shinhanlife.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import json
import re
import sys
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import blocks
from postlife.extract import reader_rows as RR
from postlife.extract import variants as VV
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/shinhanlife.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
[PRODUCT] = TARGETS["상품"]
PLAIN = "일반심사형(해약환급금 미지급형)"
SIMPLE = {n: f"간편심사형 간편심사({n})형(해약환급금 미지급형)" for n in (315, 335, 355)}
ROLES = {PLAIN: "정밀비교", SIMPLE[355]: "정밀비교", SIMPLE[315]: "인수기준비교", SIMPLE[335]: "인수기준비교"}
LAYOUT = L.layout_of("shinhanlife")
D = re.compile(r"D(?=\(|$)")


def fake_index():
    names = {v["공시상품코드"]: v["공시상품명"] for v in PRODUCT["종형"]}
    return [{"기관": "SHINHANLIFE", "상품코드": c, "상품명": n, "판매시작일": "2026-08-04", "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"shinhanlife_{c}_{kind}", "쪽수": 1}
            for c, n in names.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, segment="", only=""):
    cover = RR.CoverView(RR.number(index, 1), "가나급여금", "가나로 진단된 때", "특약보험가입금액의 100%", 1, only)
    return RR.PieceView(index, title, (), "선택특약", segment, 1, 1, (cover,))


def test_targets_build_four_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 4
    assert {(v.row["모상품ID"], v.row["개정판ID"], v.row["적용시작일"]) for v in found} == {
        ("SHINHANLIFE_ONE_HEALTH", "SHINHANLIFE_ONE_HEALTH_2608", "2026-08-04")}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "SHINHANLIFE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "SHINHANLIFE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    for v in PRODUCT["종형"]:
        if v["종형명"] == PLAIN:
            assert (v["심사유형"], v["간편고지약칭"]) == ("일반심사", "일반") and "고지입원수술년수" not in v
            continue
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["심사유형"] == "간편심사" and v["종형명"] == SIMPLE[int(v["간편고지약칭"].replace(".", ""))]
        assert (v["고지최근소견개월"], v["고지입원수술년수"], v["고지중대질병년수"], v["고지수술포함여부"]) == (3, years, 5, True)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 7


def without_simple_mark(name):
    return not RR._squash(name).startswith("(간편)")


def test_each_precise_variant_drops_the_riders_without_the_reserve_mark():
    """두 정밀비교 종형에서 D가 없는 지급형 96개를 뺀다. 그 목록에는 갱신형과 D 특약이 없고, 인수기준비교 종형에는 적지 않는다."""
    out = {key[1]: [x["특약명"] for x in entries] for key, entries in L.excluded_of(TARGETS).items()}
    assert set(out) == {PLAIN, SIMPLE[355]} and out[PLAIN] == out[SIMPLE[355]][:96]
    names = out[PLAIN]
    assert len({RR._squash(n) for n in names}) == len(names) == 96
    assert not any(D.search(n) or RR.is_renewal(n) for n in names) and all("해약환급금 미지급형" in n for n in names)
    entries = [x for v in PRODUCT["종형"] for x in v.get("제외특약", ())[:96]]
    assert len(entries) == 192
    for x in entries:                                          # 근거에 적은 D 특약은 D 하나만 다르다
        pair = re.search(r"미지급형 '(.+)'\(\d+쪽\)을 씀", x["근거"]).group(1)
        assert D.sub("", pair, count=1) == x["특약명"] and D.search(pair), x


def test_the_simple_variant_also_drops_the_riders_without_the_simple_mark():
    """이름에 "(간편)"이 없는 특약 18개는 간편심사형에 가입할 수 있다는 근거가 문서에 없어 355형에서만 더 뺀다(권고로 정함, 실무자 미확인)."""
    out = {key[1]: entries for key, entries in L.excluded_of(TARGETS).items()}
    more = out[SIMPLE[355]][96:]
    names = [x["특약명"] for x in more]
    assert len({RR._squash(n) for n in names}) == len(names) == 18 and all(without_simple_mark(n) for n in names)
    assert all(D.search(n) or RR.is_renewal(n) for n in names) and sum(map(RR.is_renewal, names)) == 9      # 비갱신은 D 특약만 남아 있었다
    assert all("실무자 미확인" in x["근거"] and re.search(r"요약서 \d+쪽", x["근거"]) for x in more)
    plain = {RR._squash(x["특약명"]) for x in out[PLAIN]}
    assert not plain & {RR._squash(n) for n in names}                       # 일반심사형에는 그대로 둔다
    # 지급형으로 뺀 특약의 D 짝에도 (간편)이 없으면 355형에서는 짝까지 빠진다
    pairs = {RR._squash(re.search(r"미지급형 '(.+)'\(\d+쪽\)을 씀", x["근거"]).group(1)) for x in out[PLAIN] if without_simple_mark(x["특약명"])}
    assert len(pairs) == 9 and pairs == {RR._squash(n) for n in names if D.search(n)}
    pieces = [view(i, n) for i, n in enumerate([*names, "(간편)가나특약(무배당, 갱신형)"], 1)]
    kept, dropped = L.drop_riders(pieces, more)
    assert [p.title for p in kept] == ["(간편)가나특약(무배당, 갱신형)"] and len(dropped) == 18


def test_a_rider_and_its_pair_do_not_both_reach_a_variant():
    name = next(v for v in PRODUCT["종형"] if v["종형명"] == PLAIN)["제외특약"][0]["특약명"]
    pair = name.replace("특약(", "특약D(", 1)
    kept, dropped = L.drop_riders([view(1, pair), view(2, name)], [{"특약명": name}])
    assert [p.title for p in kept] == [pair] and dropped == ["R002-1"]
    with pytest.raises(ValueError):
        L.drop_riders([view(1, pair)], [{"특약명": name}])        # 이름이 추출 단위에 없으면 멈춘다


def test_each_variant_takes_its_own_screening_part_and_the_first_stage():
    assert LAYOUT is blocks.SHINHANLIFE and sources.SOURCES["shinhanlife"].targets == "data/targets/shinhanlife.json"
    pieces = [view(1, "가나특약", "간편심사형"), view(2, "가나특약", "일반심사형"), view(3, "다라특약")]
    for name in ROLES:
        got = [p.index for p in L.variant_pieces(pieces, name, LAYOUT, None)[0]]
        assert got == ([2, 3] if name == PLAIN else [1, 3]), name
    stages = L.stages_of(TARGETS)
    assert {key[1]: x for key, x in stages.items()} == {PLAIN: ["보장형 계약"], SIMPLE[355]: ["보장형 계약"]}
    staged = [view(1, "가나특약80PlusD", only="보장형 계약"), view(2, "가나특약80PlusD", only="연장형 계약"), view(3, "다라특약")]
    assert [p.index for p in RR.for_stages(staged, ["보장형 계약"])[0]] == [1, 3]


def test_renewal_riders_get_twenty_years():
    assert (PRODUCT["갱신유형"], PRODUCT["갱신주기년"], PRODUCT["갱신형특약주기년"], PRODUCT["갱신형특약제외"]) == ("비갱신", None, 20, [])
    pieces = [view(1, "(간편)가나특약(무배당, 갱신형)"), view(2, "(간편)가나특약D(무배당, 해약환급금 미지급형)")]
    assert L.renewal_years(pieces, 20, []) == {"(간편)가나특약(무배당, 갱신형)": 20}


def test_the_misprinted_rider_name_is_mended_before_the_ids_are_made():
    [fix] = PRODUCT["특약명바로잡기"]
    assert fix["요약서특약명"].replace("채매", "치매") == fix["특약명"] != fix["요약서특약명"]
    [mended] = L.rename_riders([view(1, fix["요약서특약명"])], [fix])
    assert mended.names == (fix["특약명"],) and mended.covers[0].name == "가나급여금"
    # 이 특약은 이름에 "(간편)"이 없어 355형에서 빠진다. 그 종형에는 바로잡을 이름이 없고 일반심사형에만 쓴다
    out = {key[1]: entries for key, entries in L.excluded_of(TARGETS).items()}
    assert L.renames_for(PRODUCT, out[PLAIN]) == [fix] and L.renames_for(PRODUCT, out[SIMPLE[355]]) == []
