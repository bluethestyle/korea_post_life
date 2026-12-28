"""미래에셋생명 추출 대상 설정(data/targets/miraeasset.json)을 종형 만들기와 두 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과, 쪽 글자, 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife import ids
from postlife.disclosure import sources
from postlife.extract import blocks, tables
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

PATH = ROOT / "data/targets/miraeasset.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
PLAIN, SIMPLE = TARGETS["상품"]
NAMES = {"A3781": "M-케어 건강보험 무배당", **{f"A{n}": "M-케어 건강보험(간편고지) 무배당" for n in range(3794, 3800)}}
STARTS = {"A3781": "2026-07-11"}
RENAMED = {x["요약서특약명"]: x["특약명"] for x in PLAIN["특약명바로잡기"]}


def fake_index():
    """코드마다 저장이름이 다르고 간편고지 여섯 코드가 같은 문서(해시)를 쓴다."""
    return [{"기관": "MIRAEASSET", "상품코드": code, "상품명": name, "판매시작일": STARTS.get(code, "2026-07-01"), "판매종료일": None, "문서": kind,
             "해시": f"h{kind}{'일반' if code == 'A3781' else '간편'}", "저장이름": f"miraeasset_{code}_{kind}", "쪽수": 1}
            for code, name in NAMES.items() for kind in ("상품요약서", "사업방법서")]


def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == []
    roles = {(v.row["공시상품코드"], v.row["종형명"]): v.row["비교역할구분"] for v in found}
    assert {k: r for k, r in roles.items() if r == "정밀비교"} == {("A3781", "[기본형] [특약유형S]"): "정밀비교", ("A3796", "간편고지형(2) [기본형] [특약유형S]"): "정밀비교"}
    assert sorted(c for (c, _), r in roles.items() if r == "인수기준비교") == ["A3794", "A3795", "A3797", "A3798", "A3799"]
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["공시상품코드"], v.row["공시상품명"], v.row["적용시작일"]) for v in found} == {(c, n, STARTS.get(c, "2026-07-01")) for c, n in NAMES.items()}
    assert {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]} == NAMES
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "MIRAEASSET"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "MIRAEASSET"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_products_are_the_non_renewal_standard_form():
    for product in (PLAIN, SIMPLE):
        assert (product["갱신유형"], product["환급유형"], product["납입면제적용"], product["개정연월"]) == ("비갱신", "표준형", False, "2607")
        assert product["갱신형특약제외"] == [] and all("제외특약" not in v and "읽을종" not in v for v in product["종형"])
    # 일반 상품의 갱신형 특약은 독립특약이라 주기를 두 문서에서 확인하지 못했다. 간편 상품은 갱신계약이 모두 5년만기다
    assert PLAIN["갱신형특약주기년"] is None and SIMPLE["갱신형특약주기년"] == 5
    assert L.stages_of(TARGETS) == {("A3781", "[기본형] [특약유형S]"): ["보장형 계약"], ("A3796", "간편고지형(2) [기본형] [특약유형S]"): ["보장형 계약"]}
    assert sources.SOURCES["miraeasset"].targets == "data/targets/miraeasset.json" and L.layout_of("miraeasset") is blocks.MIRAEASSET


def test_simple_variants_carry_their_disclosure_columns():
    assert not any(k in PLAIN["종형"][0] for k in VV.OPTIONAL) and PLAIN["종형"][0]["심사유형"] == "일반심사"
    for years, v in enumerate(SIMPLE["종형"]):
        assert v["공시상품코드"] == f"A{3794 + years}" and v["종형명"].startswith(f"간편고지형({years}) ")
        assert (v["심사유형"], v["간편고지약칭"], v["고지입원수술년수"]) == ("간편심사", f"3.{years}.5", years)
        assert v["고지수술포함여부"] is (True if years else None)
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 7 and v["고지소견범위"] == "서면과 진료기록부"


def test_corrected_names_follow_the_product_list():
    """급부 절 제목의 오자 셋만 바로잡는다. 갱신형 표시는 그대로여서 갱신 여부가 바뀌지 않고, 바꾼 이름의 특약ID는 원래 이름과 다르다."""
    assert len(RENAMED) == 3 and all(x["근거"] for x in PLAIN["특약명바로잡기"]) and "특약명바로잡기" not in SIMPLE
    for old, new in RENAMED.items():
        assert RR.is_renewal(old) == RR.is_renewal(new) == old.endswith("(갱신형) 무배당")
        assert ids.normalize(old) != ids.normalize(new)
    pieces = [RR.PieceView(i, n, (), "선택특약", "", 1, 1, (RR.CoverView(RR.number(i, 1), "가나보험금", "가나", "나", 1),)) for i, n in enumerate(RENAMED, 1)]
    assert [p.title for p in L.rename_riders(pieces, PLAIN["특약명바로잡기"])] == list(RENAMED.values())
    with pytest.raises(ValueError):                     # 추출 단위에 없는 이름이면 멈춘다
        L.rename_riders(pieces[1:], PLAIN["특약명바로잡기"])


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 추출 단위 폴더와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=KST)
LAYOUT = blocks.MIRAEASSET
HEAD = "지급사유 | 지급금액"
FROM = "계약일 또는 부활(효력회복)일부터 그 날을 포함하여"
CUT = ["지급사유 | 지급금액 | |", " | 최초계약 | | 갱신계약", " | 최초 계약일로부터 1년 미만 | 최초 계약일로부터 1년 이후 |",
       "피보험자가 가나보장개시일 이후에 가나로 진단된 경우 | 가입금액의 50% | 가입금액의 100% | 가입금액의 100%", f"(주) 1. '가나보장개시일'은 {FROM} 77일이 지난 날의 다음 날로 봅니다."]
MAIN = ["□ 주계약", "◈ 사망보험금", HEAD, "피보험자가 사망한 경우 | 보험가입금액의 100%", "(주) 1. 풀이입니다."]
STAGED = ["□ 가나진단특약 80 플러스", "[보장형 계약]", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 100%", "(주) 1. 풀이입니다.",
          "[연장형 계약]", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 10%"]


def page_of(renewal):
    lines = [LAYOUT.section_title, *MAIN, *STAGED, f"□ {renewal}", "◈ 가나보험금", *CUT]
    if "간편" not in renewal:
        for name in RENAMED:
            lines += [f"□ {name}", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 100%"]
    return "\n".join([*lines, "③ 일반적인 보험금 지급제한 사유"])


RENEWALS = {"A3781": "가나진단특약(갱신형) 무배당", "A3796": "가나진단특약(간편고지) [갱신형]"}


@pytest.fixture
def folder(tmp_path):
    """추출 단위 폴더와 값 파일. 두 코드의 갱신형 특약에는 면책과 감액이 있다."""
    values = {}
    for code, renewal in RENEWALS.items():
        pages = {1: page_of(renewal)}
        result, source = blocks.read_pdf("없는 파일.pdf", LAYOUT, pages=pages)
        hashed = next(e["해시"] for e in fake_index() if e["상품코드"] == code and e["문서"] == "상품요약서")
        data = tables.riders_to_json(result.riders, {"문서": "다른 이름", **source, "해시": hashed}, result.notes)
        (tmp_path / f"{code}_pieces.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        (tmp_path / f"{code}_pagetext.json").write_text(json.dumps({str(k): v for k, v in pages.items()}, ensure_ascii=False), encoding="utf-8")
        lines = []
        for p in RR.load_pieces(data):
            for c in p.covers:
                value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.RATIO, "지급률": 10 if c.only == "연장형 계약" else 100}
                if p.title == renewal:
                    value |= {"감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}], "면책일수": 77, "보장개시일": "가나보장개시일"}
                stored = RR.stored_value(value)
                lines.append({"번호": c.number, "쪽": 1, "조각지문": RR.cover_fingerprint(p, c), "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
        values[code] = tmp_path / f"{code}.jsonl"
        values[code].write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return tmp_path, values


def test_loading_from_the_pieces_folder(folder):
    path, values = folder
    store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
    report = L.load(store, TARGETS, fake_index(), path, values, NOW, layout=LAYOUT, pieces_dir=path)
    assert report.written and not report.errors and not report.clashes
    sheet = store.read(["sys_상품종형", "sys_특약", "sys_급부"])
    code = {r["종형ID"]: r["공시상품코드"] for r in sheet["sys_상품종형"]}
    assert sorted(code.values()) == sorted(NAMES)
    riders = {(code[r["종형ID"]], r["원시특약명"]): r for r in sheet["sys_특약"]}
    fixed = [new for new in RENAMED.values() if not RR.is_renewal(new)]
    # 일반 상품의 갱신형 특약은 주기가 없어 만들지 않는다. 간편 상품의 갱신형 특약은 5년이다
    assert set(riders) == {("A3781", n) for n in ("주계약", "가나진단특약 80플러스", *fixed)} | {("A3796", n) for n in ("주계약", "가나진단특약 80플러스", RENEWALS["A3796"])}
    assert [(r["갱신여부"], r["갱신주기년"]) for (_, n), r in riders.items() if n == RENEWALS["A3796"]] == [(True, 5)]
    paid = {riders_name: [b for b in sheet["sys_급부"] if b["특약ID"] == r["특약ID"]] for riders_name, r in riders.items()}
    assert all(len(b) == 1 for b in paid.values())                     # 연장형 계약의 급부는 넣지 않는다
    [cut] = paid[("A3796", RENEWALS["A3796"])]
    assert (cut["면책기간일수"], cut["감액개월1"], cut["감액지급률1"], cut["감액예외"]) == (77, 12, 0.5, None)
    groups = {g.code: g for g in report.groups}
    assert {why for n, why in groups["A3781"].reasons.items() if n not in groups["A3781"].written} == {L.NO_YEARS} and not groups["A3796"].reasons


def test_loading_conditions_from_the_method_text(folder):
    """사업방법서 가입나이 표의 글자를 추출 단위 폴더에서 읽고, 여섯 코드가 같은 문서의 글자 하나를 쓴다."""
    path, _ = folder
    page = "1) 주계약\n[기본형]\n간편고지형 | 80세만기 | 20년납 | 만 17세 ~ Min(65, 80-납입기간)세"
    (path / f"A3796{LC.METHOD_SUFFIX}").write_text(json.dumps({"7": page}, ensure_ascii=False), encoding="utf-8")
    for e in fake_index():
        (path / f"{e['저장이름']}.txt").write_text("===== 7쪽 =====\n\n", encoding="utf-8")
    line = {"쪽": 7, "성별": "구분없음", "보험기간": "80세만기", "납입기간": "20년납", "최저나이": 17, "최고나이": 60, "최고나이식": "MIN(80-납입기간,65)"}
    value = {"표": "주계약", "근거쪽": 7, "근거낱말": ["주계약", "[기본형]"], "한도없음": True, "한도": [], "모름": [], "줄": [line]}
    entries = [(v["공시상품코드"], v["종형명"]) for v in SIMPLE["종형"]]
    values = path / "conditions.jsonl"
    values.write_text("".join(json.dumps({"종형ID": ids.variant_id("MIRAEASSET", c, n), "쪽범위": [7, 7], "sonnet": value, "opus": value,
                                          "판정": RC.CONFIRMED, "판정값": None}, ensure_ascii=False) + "\n" for c, n in entries), encoding="utf-8")
    ready = {r.종형행["공시상품코드"]: r for r in LC.prepare(TARGETS, fake_index(), path, values, layout=LAYOUT, pieces_dir=path).ready}
    assert {c: len(r.가입조건) for c, r in ready.items()} == {**{c: 1 for c, _ in entries}, "A3781": 0}
    [main] = ready["A3796"].candidates()
    assert (main["원시특약명"], main["담보구분"]) == ("주계약", "주계약")
    (path / f"A3796{LC.METHOD_SUFFIX}").unlink()
    assert not any(r.가입조건 for r in LC.prepare(TARGETS, fake_index(), path, values, layout=LAYOUT, pieces_dir=path).ready)
