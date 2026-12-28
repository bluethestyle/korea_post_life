"""메트라이프생명 추출 대상 설정(data/targets/metlife.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 공시상품코드만 설정의 값이다.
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

PATH = ROOT / "data/targets/metlife.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
PLAIN, SIMPLE = TARGETS["상품"]
BANNED = {code: [x["특약명"] for x in p["갱신형특약제외"]] for code, p in (("733", PLAIN), ("857", SIMPLE))}
[RENAME] = SIMPLE["특약명바로잡기"]
NAMES = {"733": "무배당 360 종합보장보험(무해약환급금형)", "857": "무배당 간편가입 360 종합보장보험(갱신형)"}


def fake_index():
    return [{"기관": "METLIFE", "상품코드": c, "상품명": n, "판매시작일": "2026-07-01", "판매종료일": None, "문서": kind,
             "해시": f"h{c}{kind}", "저장이름": f"metlife_{c}_{kind}", "쪽수": 1} for c, n in NAMES.items() for kind in ("상품요약서", "사업방법서")]


def view(index, title, reason="가나로 진단된 때", amount="100 만원", notes=(), main=False):
    cover = RR.CoverView(RR.number(index, 1), "가나보험금", reason, amount, 1)
    return RR.PieceView(index, title, (), "기본계약" if main else "선택특약", "", 1, 1, (cover,), ("기준 : 보험가입금액 100 만원", *notes), main=main)


def test_targets_build_two_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == {"무해약환급금형": "정밀비교", "단일": "정밀비교"}
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {
        ("METLIFE_360_HEALTH", "METLIFE_360_HEALTH_2607"), ("METLIFE_SIMPLE_360_HEALTH", "METLIFE_SIMPLE_360_HEALTH_2607")}
    assert {v.row["적용시작일"] for v in found} == {"2026-07-01"}
    assert {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]} == NAMES
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    path = ROOT / "data/snapshot/sys_상품종형.jsonl"
    snap = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "METLIFE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert len(ours) == 2 and not ours & {r[column] for r in snap if r["기관코드"] != "METLIFE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_only_the_simple_variant_carries_the_disclosure_columns():
    [plain], [simple] = PLAIN["종형"], SIMPLE["종형"]
    assert (plain["심사유형"], plain["간편고지약칭"]) == ("일반심사", "일반") and not any(k in plain for k in VV.OPTIONAL)
    assert (simple["심사유형"], simple["간편고지약칭"]) == ("간편심사", "3.2.5")
    assert (simple["고지최근소견개월"], simple["고지입원수술년수"], simple["고지중대질병년수"]) == (3, 2, 5)
    assert simple["고지중대질병목록"].split(", ") == ["암"] and simple["고지중대질병수"] == 1 and simple["고지수술포함여부"] is True


def test_products_say_how_they_renew_and_name_every_excluded_rider_once():
    assert [(p["갱신유형"], p["갱신주기년"], p["갱신형특약주기년"]) for p in TARGETS["상품"]] == [("비갱신", None, 10), ("갱신", 20, 20)]
    for p, code, count in ((PLAIN, "733", 3), (SIMPLE, "857", 21)):
        names = BANNED[code]
        assert len({RR._squash(n) for n in names}) == len(names) == count
        assert all(RR.is_renewal(n) and n.startswith("무배당 ") and x["근거"] for n, x in zip(names, p["갱신형특약제외"]))
        assert "추출방식" not in p and "표읽기" not in p
    assert all("간편" in n for n in BANNED["857"]) and RENAME["특약명"] not in BANNED["857"] and L.excluded_of(TARGETS) == {} == L.kinds_of(TARGETS)
    assert RENAME["특약명"].replace("간편", "") == RENAME["요약서특약명"] and RENAME["근거"]
    assert sources.SOURCES["metlife"].targets == "data/targets/metlife.json" and L.layout_of("metlife") is blocks.METLIFE


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 문서와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 28, 9, 0, tzinfo=KST)
SPLIT = ("3. “가나암” (다만, “다라”는 뺌) 에 대한 보장개시일은 이 특약의 보험계약일부터 그날을 포함하여 77 일이 지난 날의 다음날로 하며, "
         "“다라”는 보장개시일은 계약일로 하고 있습니다.")
CUT = "제 1 보험기간 (가나 전): 100 만원 (다만, 1 년 미만 가나시 50 만원)\n제 2 보험기간 (가나 뒤): 200 만원"
WAITED, WRONG_DAYS, WRONG_PERIOD = "무배당 더블가나특약", "무배당 더블다라특약", "무배당 더블마바특약"


def pieces(code):
    rider = "무배당 가나특약(갱신형)" if code == "733" else RENAME["요약서특약명"]
    out = [view(1, "주계약", main=True), view(2, "무배당 사아특약" if code == "733" else "무배당 간편사아특약(갱신형)"), view(3, rider)]
    out += [view(4 + i, n) for i, n in enumerate(BANNED[code])]
    for title in (WAITED, WRONG_DAYS, WRONG_PERIOD) if code == "733" else ():
        out.append(view(len(out) + 1, title, "보장개시일 이후에“가나암”으로 진단된 때", CUT, (SPLIT,)))
    return out


@pytest.fixture
def loaded(tmp_path, monkeypatch):
    """지어낸 추출 단위와 값 파일을 적재 스크립트의 load에 넣은 결과(메모리 시트)."""
    for e in fake_index():
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces(pdf.stem.split("_")[1]), {}))
    values = {}
    for code in NAMES:
        lines = []
        for p in pieces(code):
            [c] = p.covers
            value = {**RR.DEFAULTS, "쪽": 1, "꼴": RR.AMOUNT, "기준가입금액만원": 100, "지급액만원": 100}
            if p.title in (WAITED, WRONG_DAYS, WRONG_PERIOD):
                # 둘째 특약은 감액의 1년(365일)을 면책 날수로, 셋째 특약은 전환나이 뒤 금액을 지급액으로 잘못 적은 값이다
                value |= {"감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "만원"}], "보장개시일": "보장개시일",
                          "면책일수": 365 if p.title == WRONG_DAYS else 77, "지급액만원": 200 if p.title == WRONG_PERIOD else 100}
            stored = RR.stored_value(value)
            lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c),
                          "sonnet": stored, "opus": stored, "판정": RR.CONFIRMED, "판정값": None})
        values[code] = tmp_path / f"{code}.jsonl"
        values[code].write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
    report = L.load(store, TARGETS, fake_index(), tmp_path, values, NOW, layout=L.layout_of("metlife"))
    assert report.written and not report.errors and not report.clashes
    sheet = store.read(["sys_상품종형", "sys_특약", "sys_급부"])
    names = {r["종형ID"]: r["종형명"] for r in sheet["sys_상품종형"]}
    return report, {n: [r for r in sheet["sys_특약"] if names[r["종형ID"]] == n] for n in names.values()}, sheet["sys_급부"]


def test_loading_sets_the_period_of_each_product_and_leaves_out_the_other_periods(loaded):
    _, riders, _ = loaded
    assert {r["원시특약명"]: (r["갱신여부"], r["갱신주기년"]) for r in riders["무해약환급금형"]} == {
        "주계약": (False, None), "무배당 사아특약": (False, None), "무배당 가나특약(갱신형)": (True, 10),
        WAITED: (False, None), WRONG_DAYS: (False, None), WRONG_PERIOD: (False, None)}
    assert {r["원시특약명"]: (r["갱신여부"], r["갱신주기년"]) for r in riders["단일"]} == {
        "주계약": (True, 20), "무배당 간편사아특약(갱신형)": (True, 20), RENAME["특약명"]: (True, 20)}


def test_loading_checks_the_waiting_days_and_takes_the_amount_before_the_conversion_age(loaded):
    """적재 스크립트가 metlife.with_rules를 부르는지 본다. 부르지 않으면 감액의 1년을 면책으로 적은 값과 전환나이 뒤 금액이 행이 된다."""
    report, riders, benefits = loaded
    ids = {r["원시특약명"]: r["특약ID"] for r in riders["무해약환급금형"]}
    rows = {b["특약ID"]: b for b in benefits}
    good = rows[ids[WAITED]]
    assert (good["면책기간일수"], good["기준지급금액만원"], good["감액개월1"], good["감액지급률1"]) == (77, 100, 12, 0.5)
    assert ids[WRONG_DAYS] not in rows and ids[WRONG_PERIOD] not in rows
    [group] = [g for g in report.groups if g.code == "733"]
    held = [why for why in group.reasons.values() if why.startswith("기계 검사")]
    assert len(held) == 2 and any("면책일수 365" in x for x in held) and any("지급액만원 200" in x for x in held)
