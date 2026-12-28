"""한화손해보험 추출 대상 설정(data/targets/hanwhafire.json)을 종형 만들기와 급부 적재 스크립트가 그대로 받는지 본다.

네트워크와 공시 문서 없이 돈다. 공시 수집 결과와 추출 단위는 지어낸 것이고, 상품명과 특약 이름, 식별값만 설정의 값이다.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

from postlife.disclosure import sources
from postlife.extract import hanwhafire as HF
from postlife.extract import reader_conditions as RC
from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract import variants as VV
from postlife.schema import TABS
from postlife.sheets_io import MemoryBackend, SheetStore
from postlife.snapshot import KST
from postlife.validate import check_rows

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402

PATH = ROOT / "data/targets/hanwhafire.json"
TARGETS = json.loads(PATH.read_text(encoding="utf-8"))
HAN, SE = TARGETS["상품"]
STARTS = {"HWTHEHAN": ("한화 더건강한 한아름종합보험 무배당2604", "2026-11-02"),
          "HWTHE3N5SE": ("한화 3N5 더간편건강보험(세만기형) 무배당2604(간편고지형)", "2026-06-22")}
PLAIN = "2종(납입면제지원 선택형,기본형) 1형(일반고지형)"
KIND = "2종(납입후50%해약환급금지급형, 납입면제 미운영형, 3N5간편고지형Ⅲ)"
FORMS = {1: "355", 2: "345", 3: "335", 4: "325", 5: "315", 6: "305"}
SIMPLE = f"{KIND} 4형(325간편고지형)"
ROLES = {PLAIN: "정밀비교", **{f"{KIND} {n}형({form}간편고지형)": "정밀비교" if form == "325" else "인수기준비교" for n, form in FORMS.items()}}
LEFT_OUT = {PLAIN: ["보험료납입면제대상보장(8대사유)", "보장보험료50%납입지원Ⅱ(4대유사암)"],
            SIMPLE: ["보험료납입면제대상보장(5대사유)(간편)", "보험료납입면제대상보장(4대사유)(간편)", "보장보험료50%납입지원Ⅱ(4대유사암)(간편)"]}


def fake_index():
    return [{"기관": "HANWHAFIRE", "상품코드": code, "상품명": name, "판매시작일": start, "판매종료일": None, "문서": kind, "해시": f"h{code}{kind}",
             "저장이름": f"hanwhafire_{code}_{kind}", "쪽수": 1} for code, (name, start) in STARTS.items() for kind in ("상품요약서", "사업방법서")]


def banned(product):
    return [x["특약명"] for x in product["갱신형특약제외"]]


def fixes(product):
    return {x["요약서특약명"]: x["특약명"] for x in product[L.RENAME_KEY]}


def view(index, title, *covers, names=(), main=None):
    """covers는 (이름, 지급사유, 고지형)이다. 비우면 이름이 특약과 같고 고지형이 없는 세부보장 하나다."""
    covers = covers or ((names[0] if names else title, "가나한 경우", ""),)
    return RR.PieceView(index, title, names, "보통약관" if main else "특별약관", "", 1, 1,
                        tuple(RR.CoverView(RR.number(index, j), n, r, "보험가입금액", 1, only) for j, (n, r, only) in enumerate(covers, 1)), main=main)


# ---------------------------------------------------------------------------
# 종형
# ---------------------------------------------------------------------------

def test_targets_build_seven_variants_apart_from_the_other_companies():
    found, problems = VV.build(TARGETS, fake_index())
    assert problems == [] and {v.row["종형명"]: v.row["비교역할구분"] for v in found} == ROLES
    assert len({v.id for v in found}) == len({v.row["종형계보키"] for v in found}) == 7
    assert {(v.row["모상품ID"], v.row["개정판ID"]) for v in found} == {(p["모상품ID"], f"{p['모상품ID']}_2604") for p in (HAN, SE)}
    assert {(v.row["공시상품코드"], v.row["공시상품명"], v.row["적용시작일"]) for v in found} == {(c, *x) for c, x in STARTS.items()}
    assert check_rows("sys_상품종형", [v.row for v in found]) == {}
    snap = [json.loads(x) for x in (ROOT / "data/snapshot/sys_상품종형.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    mine = [r for r in snap if r["기관코드"] == "HANWHAFIRE"]
    for column in ("종형ID", "종형계보키", "개정판ID"):
        ours = {v.row[column] for v in found}
        assert not ours & {r[column] for r in snap if r["기관코드"] != "HANWHAFIRE"}, column
        assert not mine or ours == {r[column] for r in mine}, column       # 시트에 적재한 뒤에는 ID가 바뀌면 안 된다


def test_the_code_is_not_a_product_code_and_there_is_no_connector():
    """공시실 목록에 상품코드가 없어 서류 파일 이름으로 만든 식별값이다. 접속 모듈이 없으므로 수집 연결에도 없다."""
    assert {v["공시상품코드"]: v["공시상품명"] for p in TARGETS["상품"] for v in p["종형"]} == {c: n for c, (n, _) in STARTS.items()}
    assert "회사의 코드가 아니라" in TARGETS["설명"] and "hanwhafire" not in sources.SOURCES and L.layout_of("hanwhafire") is tables.HANWHAFIRE
    assert not L.needs_pieces("hanwhafire")


def test_disclosure_columns_follow_the_form_number():
    assert HAN["종형"][0]["간편고지약칭"] == "일반" and not any(k in HAN["종형"][0] for k in VV.OPTIONAL)
    for v in SE["종형"]:
        years = int(v["간편고지약칭"].split(".")[1])
        assert v["심사유형"] == "간편심사" and f"({v['간편고지약칭'].replace('.', '')}간편고지형)" in v["종형명"] and v["고지입원수술년수"] == years
        assert v["고지수술포함여부"] is (True if years else None) and v["고지최근소견개월"] == 3 and v["고지중대질병년수"] == 5
        assert len(v["고지중대질병목록"].split(", ")) == v["고지중대질병수"] == 7


def test_products_are_non_renewal_without_waiver():
    assert [(p["갱신유형"], p["갱신주기년"], p["납입면제적용"], p["갱신형특약주기년"]) for p in (HAN, SE)] == [("비갱신", None, False, 20)] * 2
    assert HAN["환급유형"] == "표준형" and SE["환급유형"].startswith("해약환급금 미지급형")
    assert [p["기본계약이름"]["이름"] for p in (HAN, SE)] == ["상해사망", "상해80%이상후유장해(간편)"]
    assert L.stages_of(TARGETS) == {("HWTHE3N5SE", SIMPLE): [HF.SIMPLE]} and L.kinds_of(TARGETS) == {}


def test_left_out_and_renamed_riders():
    assert {name: [x["특약명"] for x in v] for (_, name), v in L.excluded_of(TARGETS).items()} == LEFT_OUT
    for product, count in ((HAN, 6), (SE, 8)):
        names = banned(product)
        assert len({RR._squash(n) for n in names}) == len(names) == count and all(RR.is_renewal(n) for n in names)
        assert all(x["근거"] for key in ("갱신형특약제외", L.RENAME_KEY) for x in product[key])
        assert len(fixes(product)) == 2 and not {*fixes(product), *fixes(product).values()} & set(names)
        assert not any(RR.broken_brackets(n) for n in fixes(product).values())
    # 납입면제지원 특약 셋은 2종이 고를 수 있어 빼지 않는다
    assert not any("납입면제지원(" in x["특약명"] for v in HAN["종형"] for x in v[L.EXCLUDE_KEY])


# ---------------------------------------------------------------------------
# 적재 스크립트의 연결: 문서와 값 파일에서 시트 행까지
# ---------------------------------------------------------------------------

NOW = datetime(2026, 12, 29, 18, 0, tzinfo=KST)
AFTER = "보장개시일 이후에 “가나”로 확정된 경우"
CELL, TABLE, NOWHERE = "가나진단비", "다라진단비", "마바진단비"


def fake_pieces(product):
    simple = " (간편)".strip() if product is SE else ""
    tag = lambda name, more="": f"{name}({'간편' + more})" if simple else name + (f"({more.lstrip(',')})" if more else "")      # noqa: E731
    form = HF.SIMPLE if simple else ""
    main = product["기본계약이름"]["이름"]
    shared = (tag("사아수술비"), tag("사아수술비", ",갱신형"))
    out = [view(1, main, (main, "가나한 경우", form), main=True),
           view(2, tag(CELL), (tag(CELL), f"{AFTER}\n※ 보장개시일은 계약일부터 90일이 지난 날의 다음날", form)),
           view(3, tag(TABLE), (tag(TABLE), AFTER, form)), view(4, tag(NOWHERE), (tag(NOWHERE), AFTER, form)),
           view(5, f"{shared[0]}(갱신형포함)", (shared[0], "가나한 경우", form), names=shared), view(6, tag("자차비용", ",갱신형"), (tag("자차비용", ",갱신형"), "가나한 경우", form)),
           view(7, "운전자비용(연만기)")]
    others = [*LEFT_OUT[SIMPLE if simple else PLAIN], *banned(product), *fixes(product)]
    out += [view(i, name, (name, "가나한 경우", form)) for i, name in enumerate(others, 8)]
    if simple:
        out.append(view(len(out) + 1, CELL, (CELL, "가나한 경우", HF.PLAIN)))
    return out


def load(tmp_path, monkeypatch, **kwargs):
    docs = tmp_path / "docs"
    docs.mkdir()
    values = {}
    for e in fake_index():
        (docs / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    for product, code in ((HAN, "HWTHEHAN"), (SE, "HWTHE3N5SE")):
        lines = []
        for p in fake_pieces(product):
            for c in p.covers:
                days = {"면책일수": 90, "보장개시일": "보장개시일"} if "보장개시일" in c.reason else {}
                stored = RR.stored_value({**RR.DEFAULTS, "쪽": 1, "꼴": RR.RATIO, "지급률": 100, **days})
                lines.append({"번호": c.number, "쪽": 1, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c), "sonnet": stored, "opus": stored,
                              "판정": RR.CONFIRMED, "판정값": None})
        values[code] = tmp_path / f"{code}.jsonl"
        values[code].write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    which = lambda text: SE if "3N5SE" in str(text) else HAN                                # noqa: E731
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (fake_pieces(which(pdf)), {1: "글"}))
    monkeypatch.setattr(L, "local_pieces", lambda folder, codes, summary: (fake_pieces(which(codes)), {1: "글"}))
    head = ["보 장 명", None, "보장개시일"]
    monkeypatch.setattr(HF, "_guide_tables", lambda pdf, pages: [(1, [head, [f"{TABLE}(간편)" if which(pdf) is SE else TABLE, None, "90일"]])])
    store = SheetStore(MemoryBackend({name: [t.header] for name, t in TABS.items()}))
    report = L.load(store, TARGETS, fake_index(), docs, values, NOW, layout=L.layout_of("hanwhafire"), **kwargs)
    assert report.written and not report.errors and not report.clashes
    return report, store.read(["sys_상품종형", "sys_특약", "sys_급부"])


def test_loading_gives_each_variant_its_own_riders(tmp_path, monkeypatch):
    _, sheet = load(tmp_path, monkeypatch)
    names = {r["종형ID"]: r["종형명"] for r in sheet["sys_상품종형"]}
    assert set(names.values()) == set(ROLES)
    for product, name, tag in ((HAN, PLAIN, ""), (SE, SIMPLE, "(간편)")):
        riders = {r["원시특약명"]: r for r in sheet["sys_특약"] if names[r["종형ID"]] == name}
        renewed = "자차비용(간편,갱신형)" if tag else "자차비용(갱신형)"
        # 제외특약, 20년을 고를 수 없는 특약, 갱신형 짝 이름, 일반고지형 특약은 없고 이름은 바로잡은 것이다
        assert set(riders) == {product["기본계약이름"]["이름"], *(n + tag for n in (CELL, TABLE, NOWHERE, "사아수술비")), renewed, "운전자비용(연만기)", *fixes(product).values()}
        assert {n: r["갱신주기년"] for n, r in riders.items() if r["갱신여부"]} == {renewed: 20}
        assert [n for n, r in riders.items() if r["담보구분"] == "주계약"] == [product["기본계약이름"]["이름"]]


@pytest.mark.parametrize("from_file", [False, True])
def test_waiting_days_are_checked_against_the_cell_and_the_other_table(tmp_path, monkeypatch, from_file):
    """표 밖의 표에만 날수가 있는 특약은 추출 단위를 파일로 주어도(--pieces) PDF의 표와 대조한다. 어디에도 없으면 90으로 적은 값을 쓰지 않는다."""
    report, sheet = load(tmp_path, monkeypatch, **({"pieces_dir": tmp_path / "pieces"} if from_file else {}))
    rider = {r["특약ID"]: r["원시특약명"] for r in sheet["sys_특약"]}
    assert {rider[r["특약ID"]]: r["면책기간일수"] for r in sheet["sys_급부"] if r["면책기간일수"]} == {n + t: 90 for n in (CELL, TABLE) for t in ("", "(간편)")}
    assert all("날수가 없음" in g.reasons["R004-1"] for g in report.groups)


def test_a_missing_document_is_reported(tmp_path, monkeypatch):
    load(tmp_path, monkeypatch)
    docs = tmp_path / "docs"
    for path in docs.glob("*상품요약서.pdf"):
        path.unlink()
    values = {c: tmp_path / f"{c}.jsonl" for c in STARTS}
    built = L.build(TARGETS, fake_index(), docs, values, layout=L.layout_of("hanwhafire"), pieces_dir=tmp_path / "pieces")
    assert sum("면책과 감액 표를 읽지 않음" in n for n in built.notes) == 2 and all("R003-1" not in g.written and "R002-1" in g.written for g in built.groups)


def test_condition_loading_finds_the_main_contract_of_the_simple_form(tmp_path, monkeypatch):
    """요약서의 보통약관 칸 하나에 두 고지형의 이름이 있다. 간편고지형 종형의 주계약은 "(간편)" 이름 하나다."""
    name = SE["기본계약이름"]["이름"]
    pieces = [view(1, name, (name, "가나한 경우", HF.SIMPLE), main=True), view(2, name.replace("(간편)", ""), (name.replace("(간편)", ""), "가나한 경우", HF.PLAIN), main=True)]
    pieces += [view(i, n, (n, "가나한 경우", HF.SIMPLE)) for i, n in enumerate([*LEFT_OUT[SIMPLE], *fixes(SE)], 3)]
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (pieces, {1: "글"}))
    for e in fake_index():
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    found, _ = VV.build(TARGETS, fake_index())
    v = next(v for v in found if v.row["종형명"] == SIMPLE)
    assert [r["원시특약명"] for r in LC.Summaries(tmp_path, TARGETS, tables.HANWHAFIRE).mains(v)] == [name]


# 지어낸 값이다. 표의 짜임만 본떴다
METHOD = {"HAN": "4. 보험기간\n1) 보통약관(공통)\n구 분 보험기간 납입기간 가입나이\n7년납 만21세 ~ 63세\n가나사망 95세만기 12년납 만21세 ~ 58세",
          "SE": "보 장 종 보험기간 납입기간 가입나이\n보통약관(가나장해(간편)) 7년납 21세~63세\n다라입원비(간편) 95세 12년납 21세~58세\n3종\n85세\n7년납 21세~61세"}


def said(text, end="95세만기", pay="12년납", hi=58, org="HANWHAFIRE"):
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["납입기간"], "한도없음": True, "한도": [], "모름": [],
             "줄": [{"쪽": 2, "성별": "구분없음", "보험기간": end, "납입기간": pay, "최저나이": 21, "최고나이": hi, "최고나이식": ""}]}
    problems, marks = RC.machine_checks(table, {"사업방법서": {2: text}}, [2, 2], org=org)
    return " / ".join(problems + marks)


def test_condition_checks_read_the_terms_table_of_this_company():
    """주계약을 "보통약관"이라고 적고 3N5는 보험기간을 "95세"로만 적는다. 납입기간과 가입나이가 같은 줄에 이어지는 행만 만기로 읽는다."""
    assert RC.PLAIN_END_ORG == TARGETS["기관코드"]
    assert [said(t) for t in METHOD.values()] == ["", ""]
    assert "'85세만기'이 2쪽에 없음" in said(METHOD["SE"], "85세만기", "7년납", 61)       # 다음 줄로 끊긴 나이는 만기인지 알 수 없다
    assert "'63세만기'이 2쪽에 없음" in said(METHOD["SE"], "63세만기", "7년납", 58)       # 가입나이의 위 끝
    assert "'63세만기'이 2쪽에 없음" in said("보통약관(가나) 7년납 21세\n~ 63세 12년납 21세~58세", "63세만기", "7년납", 58)
    assert "글자가 없음" in said("이 특별약관은 보통약관(공통)에 따름\n95세만기 12년납 만21세 ~ 58세")
    for org in ("DB", "LOTTE", None):
        assert "글자가 없음" in said(METHOD["HAN"], org=org) and "'95세만기'이 2쪽에 없음" in said(METHOD["SE"], org=org), org
