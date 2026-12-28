"""롯데손해보험 추출 대상 설정(data/targets/lotteins.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시실 순번만 설정의 값이다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract import variants as VV
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/lotteins.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
[PRODUCT] = TARGETS["상품"]
CODE, NAME = "1104", "(무) let:simple 3N5 간편맞춤 건강보험(세만기형)(2604)"
TAIL = "(세만기 비갱신형, 일반형, 납입면제 미적용형)"
PLAIN, SIMPLE = f"2종 일반심사형{TAIL}", f"18종 간편심사형Ⅱ(3.2.5){TAIL}"
GATES = {6: 5, 10: 4, 14: 3, 22: 1, 26: 0}
ROLES = {PLAIN: "정밀비교", SIMPLE: "정밀비교", **{f"{kind}종 간편심사형Ⅱ(3.{n}.5){TAIL}": "인수기준비교" for kind, n in GATES.items()}}
BANNED = [x["특약명"] for x in PRODUCT["갱신형특약제외"]]
LEFT_OUT = ["보험료납입면제대상(간편맞춤형Ⅱ)", "보험료납입지원(갑상선암·기타피부암·유사암진단)(간편맞춤형Ⅱ)",
            "다빈치로봇 암수술비(갑상선암 및 전립선암제외)(1회한)(간편맞춤형Ⅱ)(갱신형)", "다빈치로봇 갑상선암 및 전립선암수술비(1회한)(간편맞춤형Ⅱ)(갱신형)"]
FIXES = {x["요약서특약명"]: x["특약명"] for x in PRODUCT[L.RENAME_KEY]}


def fake_index():
    return [{"기관": "LOTTE", "상품코드": CODE, "상품명": NAME, "판매시작일": "2026-10-31", "판매종료일": None, "문서": kind,
             "해시": f"h{kind}", "저장이름": f"lotteins_{CODE}_{kind}", "쪽수": 1} for kind in ("상품요약서", "사업방법서")]


def view(index, title, *covers, names=()):
    """covers는 (이름, 지급사유, 심사유형)이다. 비우면 이름이 특약과 같고 심사유형이 없는 세부보장 하나다."""
    covers = covers or ((names[0] if names else title, "가나한 경우 보험가입금액 지급", ""),)
    return RR.PieceView(index, title, names, "특별약관", "", 1, 1, tuple(RR.CoverView(RR.number(index, j), n, r, "", 1, only)
                                                                    for j, (n, r, only) in enumerate(covers, 1)))


def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {("LOTTE_3N5_SIMPLE_HEALTH_SE", "LOTTE_3N5_SIMPLE_HEALTH_SE_2604")}
    assert {(v.row["적용시작일"], v.row["공시상품명"]) for v in found} == {("2026-10-31", NAME)}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "LOTTE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "LOTTE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_the_listing_number_comes_with_the_product_name():
    """공시상품코드 자리의 값은 공시실의 순번이라 개정 때 바뀔 수 있다. 상품명을 함께 적어 수집할 때 대조한다."""
    assert {(v["공시상품코드"], v["공시상품명"]) for v in PRODUCT["종형"]} == {(CODE, NAME)} and "순번" in TARGETS["설명"]
    assert sources.SOURCES["lotteins"].targets == "data/targets/lotteins.json" and L.layout_of("lotteins") is tables.LOTTEINS


def test_simple_variants_carry_their_disclosure_columns():
    plain, *simple = PRODUCT["종형"]
    assert plain["간편고지약칭"] == "일반" and not any(k in plain for k in VV.OPTIONAL)
    for v in simple:
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["심사유형"] == "간편심사" and f"({v['간편고지약칭']})" in v["종형명"] and v["고지입원수술년수"] == years
        assert v["고지수술포함여부"] is (True if years else None) and v["고지최근소견개월"] == 3
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 6


def test_product_is_the_non_renewal_standard_form():
    assert (PRODUCT["갱신유형"], PRODUCT["갱신주기년"], PRODUCT["환급유형"], PRODUCT["납입면제적용"]) == ("비갱신", None, "표준형", False)
    assert PRODUCT["기본계약이름"]["이름"] == "상해사망(간편맞춤형Ⅱ)" and "추출방식" not in PRODUCT and "표읽기" not in PRODUCT
    assert L.stages_of(TARGETS) == {(CODE, PLAIN): ["일반심사형"], (CODE, SIMPLE): ["간편심사형Ⅱ"]} and L.kinds_of(TARGETS) == {}


def test_excluded_riders_are_named_once_and_marked_as_renewal():
    assert PRODUCT["갱신형특약주기년"] == 20 and len({RR._squash(n) for n in BANNED}) == len(BANNED) == 13
    assert all(RR.is_renewal(n) and x["근거"] for n, x in zip(BANNED, PRODUCT["갱신형특약제외"]))
    assert {k: [x["특약명"] for x in v] for k, v in L.excluded_of(TARGETS).items()} == {(CODE, PLAIN): LEFT_OUT, (CODE, SIMPLE): LEFT_OUT}


def test_renamed_riders_have_one_kind_of_middle_dot_and_their_missing_words():
    assert len(FIXES) == 8 and all(x["근거"] for x in PRODUCT[L.RENAME_KEY]) and not any("\u2024" in new for new in FIXES.values())
    words = {old: new for old, new in FIXES.items() if "\u2024" not in old}
    assert all(new == old.replace("\u2024", "·") for old, new in FIXES.items() if "\u2024" in old)
    assert {new.replace("치료별", "").replace("간편맞춤형", "간편맞춤") for new in words.values()} == {old.replace("간편맞춤형", "간편맞춤") for old in words}
    assert not set(FIXES.values()) & {*LEFT_OUT, *BANNED}


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 문서와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 29, 18, 0, tzinfo=KST)
STAYS = "가나입원비(간편맞춤형Ⅱ)"
WAITED, WRONG = "다라진단비(간편맞춤형Ⅱ)", "마바진단비(간편맞춤형Ⅱ)"
FROM = "※ 보장은 계약일의 첫날로부터 그 날 포함해 90일이 지난 날 다음날에 시작"
DOTTED = next(old for old in FIXES if "상해입원비" in old)
PAIR = f"{DOTTED}(비갱신형/갱신형)"


def fake_pieces():
    out = [RR.PieceView(1, "상해사망(간편맞춤형Ⅱ)", (), "보통약관", "", 1, 1, view(1, "상해사망(간편맞춤형Ⅱ)").covers, main=True),
           view(2, STAYS, (STAYS, "[간편심사형Ⅱ]\n가나한 경우 보험가입금액 지급", "간편심사형Ⅱ"), (STAYS, "[일반심사형]\n확정된 가나인 경우 보험가입금액 지급", "일반심사형")),
           view(3, WAITED, (WAITED, f"다라인 때 보험가입금액 지급\n{FROM}", "")), view(4, WRONG, (WRONG, "마바인 때 보험가입금액 지급\n※ 90일이 지난 날의 다음날부터 청구", "")),
           view(5, PAIR, names=(DOTTED, f"{DOTTED}(갱신형)")), view(6, PAIR, names=(DOTTED, f"{DOTTED}(갱신형)")),
           view(7, "사아비용손해(갱신형)"), view(8, BANNED[0])]
    return out + [view(i, name) for i, name in enumerate([*LEFT_OUT, *(x for x in FIXES if x != DOTTED)], 9)]


def fake_docs(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    for e in fake_index():
        (docs / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    return docs


def fake_values(tmp_path):
    lines = []
    for p in fake_pieces():
        for c in p.covers:
            days = {"면책일수": 90, "보장개시일": "보장개시일"} if p.title in (WAITED, WRONG) else {}
            stored = RR.stored_value({**RR.DEFAULTS, "쪽": 1, "꼴": RR.RATIO, "지급률": 100, **days})
            lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c),
                          "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
    path = tmp_path / "values.jsonl"
    path.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return path


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    docs = fake_docs(tmp_path)
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (fake_pieces(), {}))
    monkeypatch.setattr(L.lotteins, "with_start_lists", lambda pdf, pages, names, layout: {1: f"{pdf.name} {len(list(names))}"})
    path = fake_values(tmp_path)
    store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
    report = L.load(store, TARGETS, fake_index(), docs, {CODE: path}, NOW, layout=L.layout_of("lotteins"))
    assert report.written and not report.errors and not report.clashes
    return report, store.read(["sys_상품종형", "sys_특약", "sys_급부"])


def test_loading_gives_each_variant_its_own_form_and_names(loaded):
    report, sheet = loaded
    names = {r["종형ID"]: r["종형명"] for r in sheet["sys_상품종형"]}
    assert set(names.values()) == set(ROLES)
    wanted = {"상해사망(간편맞춤형Ⅱ)", STAYS, WAITED, WRONG, "사아비용손해(갱신형)", *FIXES.values()}
    for name in (PLAIN, SIMPLE):
        riders = {r["원시특약명"]: r for r in sheet["sys_특약"] if names[r["종형ID"]] == name}
        assert set(riders) == wanted                        # 제외특약, 20년을 고를 수 없는 특약, 되풀이된 행, "(갱신형)" 짝 이름은 없다
        assert {n: r["갱신주기년"] for n, r in riders.items() if r["갱신여부"]} == {"사아비용손해(갱신형)": 20}
        assert [n for n, r in riders.items() if r["담보구분"] == "주계약"] == ["상해사망(간편맞춤형Ⅱ)"]
    [group] = report.groups
    assert set(group.stages) == {PLAIN, SIMPLE} and {"R002-1", "R002-2"} <= group.written
    rows = [r for r in sheet["sys_급부"] if r["특약ID"] in {x["특약ID"] for x in sheet["sys_특약"] if x["원시특약명"] == STAYS}]
    assert len(rows) == 2                                   # 종형마다 제 심사유형의 줄 하나만 든다


def test_loading_checks_waiting_days_in_the_words_of_this_company(loaded):
    """적재 스크립트가 lotteins.with_rules를 부르는지 본다. 부르지 않으면 이 회사 표기의 90일을 읽지 못해 바른 값이 빠진다."""
    report, sheet = loaded
    rider = {r["특약ID"]: r["원시특약명"] for r in sheet["sys_특약"]}
    assert {rider[r["특약ID"]]: r["면책기간일수"] for r in sheet["sys_급부"] if r["면책기간일수"]} == {WAITED: 90}
    assert "면책일수 90" in report.groups[0].reasons["R004-1"]


@pytest.mark.parametrize("from_file", [False, True])
def test_the_list_of_the_pdf_is_read_also_when_pieces_come_from_a_file(tmp_path, monkeypatch, from_file):
    """목록에만 면책 날수가 있는 특약은 추출 단위를 파일로 주어도(--pieces) 요약서 PDF의 목록과 대조한다. 읽지 않으면 바른 값이 기계 검사로 빠진다."""
    docs, path = fake_docs(tmp_path), fake_values(tmp_path)
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (fake_pieces(), {}))
    monkeypatch.setattr(L, "local_pieces", lambda folder, codes, summary: (fake_pieces(), {}))
    noted = tables.NotedPage.of("", (), [(RR._squash(WRONG), 90)], ())
    monkeypatch.setattr(L.lotteins, "with_start_lists", lambda pdf, pages, names, layout: {1: noted})
    folder = {"pieces_dir": tmp_path / "pieces"} if from_file else {}
    layout = L.layout_of("lotteins")
    assert {"R003-1", "R004-1"} <= L.build(TARGETS, fake_index(), docs, {CODE: path}, layout=layout, **folder).groups[0].written
    if from_file:                                                                   # PDF가 없으면 읽지 못했다고 적고 그 행을 뺀다
        (docs / f"lotteins_{CODE}_상품요약서.pdf").unlink()
        built = L.build(TARGETS, fake_index(), docs, {CODE: path}, layout=layout, **folder)
        assert "R004-1" not in built.groups[0].written and any("지급제한 절의 특약 목록을 읽지 않음" in n for n in built.notes)
