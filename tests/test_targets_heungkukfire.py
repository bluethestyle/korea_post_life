"""흥국화재 추출 대상 설정(data/targets/heungkukfire.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위, 쪽 글자는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import json
import sys
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import heungkukfire as H
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract import variants as VV
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import compare_readers as CR  # noqa: E402
import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/heungkukfire.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
HEALTH, SIMPLE = TARGETS["상품"]
HEAD = "통합간편가입형 1종(비갱신형) 4형(해약환급금지급형) 납입면제 미적용 "
PLAIN, MAIN = "1종(비갱신형) 1형(해약환급금지급형) 일반고지형", HEAD + "325간편가입형"
ROLES = {PLAIN: "정밀비교", MAIN: "정밀비교", **{HEAD + f"3{n}5간편가입형": "인수기준비교" for n in (0, 1, 3, 4, 5)}}


def fake_index():
    names = {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]}
    return [{"기관": "HEUNGKUKFIRE", "상품코드": c, "상품명": n, "판매시작일": "2026-11-01", "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"heungkukfire_{c}_{kind}", "쪽수": 1}
            for c, n in names.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, segment="", names=(), reason="가나로 진단된 경우"):
    cover = RR.CoverView(RR.number(index, 1), title, reason, "가입금액", 1)
    return RR.PieceView(index, title, names, "질병", segment, 1, 1, (cover,), main=index == 1)


def named_pieces():
    """설정에 적힌 요약서의 특약 이름들로 만든 3N5 추출 단위. 같은 이름을 두 번 적은 특약("몇째")은 두 번 넣는다."""
    [v] = [v for v in SIMPLE["종형"] if v.get("제외특약")]
    titles = ["일반상해사망", *(e["요약서특약명"] for e in SIMPLE["특약명바로잡기"])]
    for e in v["제외특약"]:
        titles += [e["특약명"]] * (2 if e.get("몇째") else 1)
    return [view(k, t, "통합간편가입형") for k, t in enumerate(titles, 1)]


def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["모상품ID"], v.row["개정판ID"], v.row["공시상품코드"]) for v in found} == {
        ("HEUNGKUKFIRE_THEGEONGANGHAN_4565", "HEUNGKUKFIRE_THEGEONGANGHAN_4565_2611", "HK4565"),
        ("HEUNGKUKFIRE_DEUNDEUNHAN_3N5_SIMPLE", "HEUNGKUKFIRE_DEUNDEUNHAN_3N5_SIMPLE_2611", "HK3N5")}
    assert {v.row["적용시작일"] for v in found} == {"2026-11-01"}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "HEUNGKUKFIRE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "HEUNGKUKFIRE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_simple_variants_carry_their_disclosure_columns():
    assert [(v["간편고지약칭"], v["심사유형"]) for v in HEALTH["종형"]] == [("일반", "일반심사")]
    assert (HEALTH["납입면제적용"], SIMPLE["납입면제적용"]) == (True, False)
    for v in SIMPLE["종형"]:
        assert v["심사유형"] == "간편심사" and v["종형명"] == f"{HEAD}{v['간편고지약칭'].replace('.', '')}간편가입형"
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["고지입원수술년수"] == years and v["고지수술포함여부"] is (True if years else None)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 6


def test_excluded_renewal_riders_are_named_after_the_fixes():
    assert [p["갱신형특약주기년"] for p in TARGETS["상품"]] == [20, 20]
    for p, count in ((HEALTH, 23), (SIMPLE, 16)):
        names = [x["특약명"] for x in p["갱신형특약제외"]]
        assert len({RR._squash(n) for n in names}) == len(names) == count
        assert all(RR.is_renewal(n) and not RR.broken_brackets(n) and x["근거"] for n, x in zip(names, p["갱신형특약제외"]))
        assert not any("20년" in n for n in names)
        fixed = {RR._squash(e["특약명"]) for e in p["특약명바로잡기"]}
        before = {RR._squash(e["요약서특약명"]) for e in p["특약명바로잡기"]}
        assert not before & {RR._squash(n) for n in names} and all(e["근거"] for e in p["특약명바로잡기"])
        # 바로잡은 이름 가운데 20년 갱신이 아닌 갱신형은 모두 제외 목록에 있다
        assert {n for n in fixed if RR.is_renewal(n) and "20년" not in n} <= {RR._squash(n) for n in names}


def test_each_renewal_rider_takes_the_period_in_its_name():
    banned = [x["특약명"] for x in HEALTH["갱신형특약제외"]]
    pieces = [view(1, "가나진단비"), view(2, "가나진단비(갱신형_20년)"), view(3, banned[0]), view(4, "다라수술비(갱신형_10년)")]
    years = L.renewal_years(pieces, HEALTH["갱신형특약주기년"], banned)
    assert years == {"가나진단비(갱신형_20년)": 20, "다라수술비(갱신형_10년)": 10}
    readings = {p.covers[0].number: {**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100, "쪽": 1, "번호": p.covers[0].number} for p in pieces}
    built = RR.build_rows("HEUNGKUKFIRE_X", pieces, readings, years)
    assert [(r["원시특약명"], r["갱신여부"], r["갱신주기년"]) for r in built.riders] == [
        ("가나진단비", False, None), ("가나진단비(갱신형_20년)", True, 20), ("다라수술비(갱신형_10년)", True, 10)]
    assert list(built.skipped_riders) == [banned[0]] and check_rows("sys_특약", built.riders) == {}


def test_simple_variants_take_only_the_simple_part_of_the_summary():
    layout = L.layout_of("heungkukfire")
    assert layout is tables.HEUNGKUKFIRE and sources.SOURCES["heungkukfire"].targets == "data/targets/heungkukfire.json"
    pieces = [view(1, "가나진단비", "통합간편가입형"), view(2, "가나진단비", "일반심사형")]
    for v in SIMPLE["종형"]:
        assert [p.index for p in L.variant_pieces(pieces, v["종형명"], layout, None)[0]] == [1], v["종형명"]
    plain = [view(1, "가나진단비"), view(2, "다라진단비")]                 # 4565 요약서에는 형 구간이 없다
    assert L.variant_pieces(plain, PLAIN, layout, None)[0] == plain


def test_a_rider_written_twice_is_loaded_once_and_the_fixed_names_are_whole():
    [v] = [v for v in SIMPLE["종형"] if v.get("제외특약")]
    assert v["종형명"] == MAIN and len(HEALTH["종형"][0]["제외특약"]) == 10 and len(v["제외특약"]) == 12
    pieces = named_pieces()
    kept, dropped = L.drop_riders(pieces, v["제외특약"])
    twice = [e["특약명"] for e in v["제외특약"] if e.get("몇째")]
    assert len(twice) == 3 and all(sum(p.title == t for p in kept) == 1 for t in twice) and len(dropped) == 12
    renamed = L.rename_riders(kept, L.renames_for(SIMPLE, v["제외특약"]))
    assert not any(RR.broken_brackets(p.title) or p.covers[0].name != p.title for p in renamed)
    assert "비급여 암주요치료비(전액본인부담포함,연간1회한)" in {p.title for p in renamed}


@pytest.mark.parametrize("product", TARGETS["상품"], ids=lambda p: p["모상품ID"])
def test_products_name_their_main_contract(product):
    name = product["기본계약이름"]["이름"]
    assert product["갱신유형"] == "비갱신" and product["갱신주기년"] is None and not RR.broken_brackets(name)
    assert LC.names_match("일반상해사망" if product is SIMPLE else name, name)
    assert "추출방식" not in product and "표읽기" not in product and "면책안내" not in product


def test_name_pairs_are_only_here():
    assert (len(HEALTH[H.PAIR_KEY]), len(SIMPLE[H.PAIR_KEY])) == (1, 6)
    assert all(set(x) == {"요약서특약명", "문단특약명", "근거"} for p in TARGETS["상품"] for x in p[H.PAIR_KEY])
    for path in PATH.parent.glob("*.json"):
        if path != PATH:
            assert f'"{H.PAIR_KEY}"' not in path.read_text(encoding="utf-8"), path.name


# ---------------------------------------------------------------------------
# 교차 검증과 적재가 같은 날수로 검사한다
# ---------------------------------------------------------------------------

def paragraph():
    listed = ", ".join(dict.fromkeys([x["문단특약명"] for x in SIMPLE[H.PAIR_KEY]] + ["가나진단비"]))
    return {1: "가상", 2: f"◇ 특정보장의 책임개시일 가상\nㆍ{listed} 보장은 보험기간의 첫날부터 그 날을 포함하여 40일이 지난날의 다음날부터 가상합니다."}


def documents(tmp_path):
    index = fake_index()
    (tmp_path / "index.json").write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    for e in index:
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    return index


def paired_piece(pieces):
    name = SIMPLE[H.PAIR_KEY][1]["요약서특약명"]
    return [*pieces, *(view(len(pieces) + k, x, "통합간편가입형", reason="보장개시일 이후 가나로 진단된 경우")
                       for k, x in enumerate(dict.fromkeys(x["요약서특약명"] for x in SIMPLE[H.PAIR_KEY]), 1)
                       if x not in {p.title for p in pieces})], name


def test_loading_checks_the_days_of_the_paragraph(tmp_path, monkeypatch):
    index = documents(tmp_path)
    pieces, name = paired_piece(named_pieces())
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces, paragraph()))
    wait = {"면책일수": 40, "보장개시일": "보장개시일"}
    lines = []
    for p in pieces:
        value = RR.stored_value({**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100, "쪽": 1, **(wait if "이후" in p.covers[0].reason else {})})
        lines.append({"번호": p.covers[0].number, "쪽": 1, "조각지문": RR.cover_fingerprint(p, p.covers[0]), "sonnet": value, "opus": value,
                      "판정": "확정"})
    path = tmp_path / "values.jsonl"
    path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8")
    report = L.build(TARGETS, index, tmp_path, {"HK3N5": path}, only=["HK3N5"], layout=tables.HEUNGKUKFIRE)
    riders = {r["특약ID"]: r["원시특약명"] for r in report.rows["sys_특약"]}
    days = {riders[b["특약ID"]]: b["면책기간일수"] for b in report.rows["sys_급부"]}
    assert days[name] == 40 and report.clashes == {}
    assert {r["갱신주기년"] for r in report.rows["sys_특약"] if r["갱신여부"]} == {20}


def test_cross_check_reads_the_pairs_from_the_same_setting(tmp_path):
    documents(tmp_path)
    pieces, name = paired_piece(named_pieces())
    data = {"형식": RR.PIECES_FORMAT, "출처": {"문서": "heungkukfire_HK3N5_상품요약서", "꼴": "heungkukfire"},
            "조각": [{"특별약관": p.title, "첫쪽": 1, "끝쪽": 1, "세부보장": []} for p in pieces]}
    mine = [p for p in pieces if p.title == name]
    for targets, docs, days in ((TARGETS, tmp_path, {40}), (None, None, set())):
        [p] = CR.with_layout(mine, CR.layout_of(data), CR.page_texts_of(data, paragraph(), targets, docs))
        assert p.house.candidates(p.covers[0])[0] == days
