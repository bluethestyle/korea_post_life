"""DB손해보험 추출 대상 설정(data/targets/dbins.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위의 글은 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import json
import re
import sys
from pathlib import Path

import pytest

from postlife.disclosure import dbins, sources
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract import variants as VV
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/dbins.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
PLAIN, SIMPLE = TARGETS["상품"]
FIRST = "2종(세만기-실속형(납면미적용형), 해약환급금 지급형)"


def kind(n):
    return f"3{n}종(간편고지가입자형(3.{n}.5)_해약환급금 지급형(세만기형,실속형))"


ROLES = {FIRST: "정밀비교", kind(2): "정밀비교", **{kind(n): "인수기준비교" for n in (0, 1, 3, 4, 5)}}
PAIR = "(비갱신형/갱신형)"


def fake_index():
    names = {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]}
    return [{"기관": "DB", "상품코드": c, "상품명": n, "판매시작일": "2026-07-01", "판매종료일": None, "문서": doc,
             "해시": f"h{c}{doc}", "저장이름": f"dbins_{c}_{doc}", "쪽수": 1}
            for c, n in names.items() for doc in ("상품요약서", "사업방법서")]


def precise(product):
    return next(v for v in product["종형"] if v["비교역할구분"] == "정밀비교")


def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {
        ("DB_CHAMJOEUN_HAENGBOK_DOUBLE_PLUS", "DB_CHAMJOEUN_HAENGBOK_DOUBLE_PLUS_2607"),
        ("DB_NAEGE_MATCHUN_SIMPLE_HEALTH", "DB_NAEGE_MATCHUN_SIMPLE_HEALTH_2611")}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "DB"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "DB"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_codes_and_names_follow_the_disclosure_list():
    """공시실을 상품명의 가장 긴 낱말로 검색한다. 목록의 띄어쓰기와 다르면 0건이 되므로 목록의 표기를 그대로 적는다."""
    names = {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]}
    assert names == {"30633": "무배당 프로미라이프 참좋은행복더블플러스종합보험2607", "31267": "무배당 프로미라이프 나에게 맞춘 간편건강보험2611"}
    assert {c: dbins.keyword_of(n) for c, n in names.items()} == {"30633": "참좋은행복더블플러스종합보험2607", "31267": "간편건강보험2611"}
    assert sources.SOURCES["dbins"].targets == "data/targets/dbins.json" and L.layout_of("dbins") is tables.DBINS


def test_simple_variants_carry_their_disclosure_columns():
    assert [v["간편고지약칭"] for v in PLAIN["종형"]] == ["일반"]
    assert [v["간편고지약칭"] for v in SIMPLE["종형"]] == [f"3.{n}.5" for n in range(6)]
    for v in SIMPLE["종형"]:
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["심사유형"] == "간편심사" and v["종형명"] == kind(years)
        assert v["고지입원수술년수"] == years and v["고지수술포함여부"] is (True if years else None)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 6


def test_excluded_riders_are_named_once_with_their_grounds():
    counts = {FIRST: 9, kind(2): 25}
    out = {key[1]: entries for key, entries in L.excluded_of(TARGETS).items()}
    assert {k: len({RR._squash(x["특약명"]) for x in v}) for k, v in out.items()} == counts == {k: len(v) for k, v in out.items()}
    assert all("요약서" in x["근거"] and re.search(r"요약서 \d+쪽 급부 표$", x["근거"]) for v in out.values() for x in v)
    simple = [x["특약명"] for x in out[kind(2)]]
    assert sum("3.5.5간편고지" in n or "(간편고지)" in n for n in simple) == 15          # 요양과 치매 독립특약
    # 요약서 표의 이름 그대로다(표적치매약물만 갱신형으로만 적혀 있다)
    assert [n for n in simple if not n.endswith(PAIR)] == ["표적치매약물허가치료비(최경증치매,경증알츠하이머치매)(세부보장별)(최초1회한)(간편고지)(갱신형)"]


def test_renamed_riders_carry_the_renewal_mark_of_the_method_document():
    renames = [x for x in PLAIN["특약명바로잡기"]]
    assert len(renames) == 17 and all(RR.is_renewal(x["특약명"]) and not RR.is_renewal(x["요약서특약명"]) and x["근거"] for x in renames)
    cast, pet = SIMPLE["특약명바로잡기"]
    assert RR.is_renewal(cast["요약서특약명"]) and not RR.is_renewal(cast["특약명"])       # 32종은 비갱신형으로 가입한다
    assert pet["특약명"] == tables.split_renewal(pet["요약서특약명"])[0].replace("맞춘간편고지", "맞춤간편고지")
    assert [p["갱신형특약주기년"] for p in TARGETS["상품"]] == [10, 10]
    assert [[x["특약명"] for x in p["갱신형특약제외"]] for p in TARGETS["상품"]] == [["가족일상생활배상책임Ⅴ(실손)(갱신형)"]] * 2
    assert PLAIN["갱신형특약제외"][0]["특약명"] in {x["특약명"] for x in renames}         # 바로잡은 이름으로 적는다


@pytest.mark.parametrize("product", TARGETS["상품"], ids=lambda p: p["모상품ID"])
def test_products_name_their_main_contract(product):
    assert product["기본계약이름"]["이름"] and product["갱신유형"] == "비갱신" and product["갱신주기년"] is None
    assert product["납입면제적용"] is False and "추출방식" not in product and "표읽기" not in product


def _load(tmp_path, code, titles, main=0, text="▶ 가나한 경우\n● 가입금액 지급", **values):
    """지어낸 추출 단위와 판정 값으로 적재 스크립트의 행 만들기(build)를 실행한다."""
    riders = []
    for i, t in enumerate(titles):
        pair = tables.split_renewal(t)
        riders.append(tables.Rider(t, (tables.Cover(pair[0] if pair else t, text, "", 1),), 1, 1, "보통약관" if i < main else "특별약관", "", "",
                                   i < main, pair))
    index = fake_index()
    data = tables.riders_to_json(riders, {"문서": f"dbins_{code}_상품요약서", "꼴": "dbins"})
    (tmp_path / f"{code}{L.PIECES_SUFFIX}").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    (tmp_path / f"{code}{L.PAGES_SUFFIX}").write_text('{"1": "표"}', encoding="utf-8")
    value = RR.stored_value({**RR.DEFAULTS, "꼴": RR.RATIO, "지급률": 100, "쪽": 1, **values})
    lines = [{"번호": c.number, "쪽": 1, "조각지문": RR.cover_fingerprint(p, c), "sonnet": value, "opus": value, "일치": {}, "판정": "확정"}
             for p in RR.load_pieces(data) for c in p.covers]
    values = tmp_path / f"{code}.jsonl"
    values.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines), encoding="utf-8")
    return L.build(TARGETS, index, tmp_path, {code: values}, only=[code], layout=tables.DBINS, pieces_dir=tmp_path)


def test_the_loader_writes_only_the_names_the_whole_life_variant_takes(tmp_path):
    banned = [x["특약명"] for x in precise(SIMPLE)["제외특약"]]
    renamed = [x["요약서특약명"] for x in SIMPLE["특약명바로잡기"]]
    flu = "가나독감치료비(갱신형)"
    report = _load(tmp_path, "31267", [*banned, *renamed, "가나진단비(맞춤간편고지)" + PAIR, flu, SIMPLE["갱신형특약제외"][0]["특약명"]])
    rows = {r["원시특약명"]: (r["갱신여부"], r["갱신주기년"]) for r in report.rows["sys_특약"]}
    assert rows == {"깁스치료비(상해및질병)(맞춤간편고지)": (False, None), SIMPLE["특약명바로잡기"][1]["특약명"]: (False, None),
                    "가나진단비(맞춤간편고지)": (False, None), flu: (True, 10)}
    assert {b["원시급부명"] for b in report.rows["sys_급부"]} == set(rows)
    assert check_rows("sys_특약", report.rows["sys_특약"]) == {} == check_rows("sys_급부", report.rows["sys_급부"])


def test_the_loader_checks_the_values_by_the_rules_of_this_layout(tmp_path):
    """이름의 지급 조건 괄호, 지급 표기, 면책 날수를 이 표 형식의 기준으로 본다(reader_rows.for_layout)."""
    banned = [x["특약명"] for x in precise(PLAIN)["제외특약"]] + [x["요약서특약명"] for x in PLAIN["특약명바로잡기"]]
    text = "▶ 가나로 통원한 경우\n● 가입금액지급(통원당 1일 1회한)"
    names = lambda report: [b["원시급부명"] for b in report.rows["sys_급부"] if b["원시급부명"].startswith("다라")]
    assert names(_load(tmp_path, "30633", [*banned, "다라비(동일사고당1회지급)"], text=text, 지급단위="1회당")) == ["다라비(동일사고당1회지급)"]
    wrong = "▶ 보장개시일 이후에 가나로 진단된 경우\n● 가입금액 지급(90일미만은 5%)"
    assert names(_load(tmp_path, "30633", [*banned, "다라비"], text=wrong, 면책일수=90, 보장개시일="보장개시일")) == []


def test_the_conditions_loader_finds_the_same_main_contract(tmp_path):
    """가입조건 적재도 급부 적재와 같은 이름 하나로 주계약 행을 만들고, 그 이름이 대상 설정의 기본계약 이름과 맞는다."""
    name = SIMPLE["기본계약이름"]["이름"]
    banned = [x["특약명"] for x in precise(SIMPLE)["제외특약"]] + [x["요약서특약명"] for x in SIMPLE["특약명바로잡기"]]
    report = _load(tmp_path, "31267", [name + PAIR, *banned], main=1)
    [row] = [r for r in report.rows["sys_특약"] if r["담보구분"] == "주계약"]
    found = next(v for v in VV.build(TARGETS, fake_index())[0] if v.row["종형명"] == kind(2))
    [main] = LC.Summaries(tmp_path, TARGETS, tables.DBINS, tmp_path, fake_index()).mains(found)
    assert (main["특약ID"], main["원시특약명"], main["갱신여부"]) == (row["특약ID"], name, False) and LC.names_match(name, name)


def test_the_loader_marks_the_renewal_only_riders_of_the_plain_product(tmp_path):
    banned = [x["특약명"] for x in precise(PLAIN)["제외특약"]]
    renamed = [x["요약서특약명"] for x in PLAIN["특약명바로잡기"]]
    report = _load(tmp_path, "30633", [*banned, *renamed, "가나진단비"])
    rows = {r["원시특약명"]: (r["갱신여부"], r["갱신주기년"]) for r in report.rows["sys_특약"]}
    expected = {x["특약명"]: (True, 10) for x in PLAIN["특약명바로잡기"]} | {"가나진단비": (False, None)}
    del expected[PLAIN["갱신형특약제외"][0]["특약명"]]
    assert rows == expected
