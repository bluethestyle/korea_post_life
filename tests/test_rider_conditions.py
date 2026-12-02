"""타사 특약 가입조건과 결합 제약의 이중 추출 적재(src/postlife/extract/rider_conditions.py, reader_rider_conditions.py,
scripts/compare_rider_conditions.py, scripts/load_rider_conditions.py, 추출 워크플로의 특약가입조건 부분).

특약 이름, 값 파일 줄, 시트는 모두 지어낸 것이다. 끝의 몇 시험만 커밋된 값 파일, 행 패키지, data/snapshot을 읽는다.
"""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scripts"))

import compare_rider_conditions as CR  # noqa: E402
import load_rider_conditions as LR  # noqa: E402
from load_table_product import snapshot_store  # noqa: E402
from postlife import ids  # noqa: E402
from postlife.extract import reader_rider_conditions as RR  # noqa: E402
from postlife.extract import rider_conditions as RC  # noqa: E402
from postlife.extract import row_package as P  # noqa: E402
from postlife.schema import TABS  # noqa: E402
from postlife.sheets_io import MemoryBackend, SheetStore  # noqa: E402
from postlife.snapshot import KST  # noqa: E402
from postlife.validate import check_rows  # noqa: E402

NOW = datetime(2026, 12, 2, 18, 0, tzinfo=KST)
V1, V2, OTHER = "TESTFIRE_ZP1_aaaaaa", "TESTFIRE_ZP1_bbbbbb", "TESTFIRE_ZP2_cccccc"
DOC = "0123456789abcdef"
MAIN = "[갱신형][간편]가나 사망"
NAMES = {
    "암": "[갱신형][간편]암 진단비(유사암 제외)(1년50%)",
    "통합암": "[갱신형][간편]통합암 진단비(유사암 제외)(1년50%)",
    "유사암": "[갱신형][간편]유사암 진단비(1년50%)",
    "수술": "[갱신형][간편]암 수술비(1년50%)",
    "입원": "[갱신형][간편]암 입원일당(1일이상)(1년50%)",
    "여성": "[갱신형][간편]여성 유방절제 수술비(1년50%)",
    "면제": "[갱신형][간편]보험료 납입면제대상",
    "폐렴": "[갱신형][간편]중증도이상 폐렴 진단비(1년50%)",
}
ALIAS = {"[갱신형][간편]중등도이상 폐렴 진단비(1년50%)": NAMES["폐렴"]}


def rider(v, name, kind="선택특약"):
    return {"특약ID": ids.rider_id(v, name), "종형ID": v, "특약계보키": ids.rider_lineage_key(name), "담보구분": kind,
            "원시특약명": name, "갱신여부": True, "갱신주기년": 20, "최소가입금액만원": None, "최대가입금액만원": None,
            "합산한도기준키": None, "가입단위만원": None}


def tid(v, key):
    return ids.rider_id(v, NAMES[key] if key in NAMES else key)


def riders(v):
    return [rider(v, MAIN, "주계약")] + [rider(v, n) for n in NAMES.values()]


def variant(v, doc=DOC):
    return {"종형ID": v, "기관코드": "TESTFIRE", "공시상품코드": v.split("_")[1], "공시상품명": "시험 상품", "종형명": f"7종 {v[-6:]}",
            "사업방법서해시": doc}


def head(kind, number_or_key, task="T_A01"):
    base = {"일감": task, "공시상품코드": "ZP1", "사업방법서해시": DOC, "종구분": "7종", "종형ID": [V1, V2]}
    return {**base, ("특약계보키" if kind == RC.AGE else "번호"): number_or_key}


def age_line(key, lines, verdict="확정", fixed=None, excluded=False, name=None):
    value = {"묶음": "G1", "근거쪽": 2, "주석표시": "", "종제외": excluded, "한도": [],
             "줄": [{"성별": s, "보험기간": t, "납입기간": "전기납", "최저나이": lo, "최고나이": hi} for s, t, lo, hi in lines]}
    nm = name or NAMES[key]
    return {**head(RC.AGE, ids.rider_lineage_key(nm)), "원시특약명": nm, "계약구분": "선택계약",
            "sonnet": value, "opus": value, "판정": verdict, "판정값": fixed}


def item(number, kind, base=(), target=(), bjoin="", tjoin="", num=None, unit="", same_term=False, kinds="", sex="",
         verdict="확정", fixed=None, page=114):
    value = {"쪽": page, "유형": kind, "기준": [NAMES.get(x, x) for x in base], "기준결합": bjoin,
             "대상": [NAMES.get(x, x) for x in target], "대상결합": tjoin, "수치": num, "수치표기": "" if num is None else "20%",
             "단위": unit, "기간동일": same_term, "종구분": kinds, "성별": sex, "근거낱말": ["한하여"]}
    return {**head(RC.CONSTRAINT, number, "T_C01"), "sonnet": value, "opus": value, "판정": verdict, "판정값": fixed}


def linker_of():
    return RC.linkers(riders(V1) + riders(V2) + riders(OTHER), ALIAS)


# ---------------------------------------------------------------- 행 만들기

def test_age_lines_become_rider_condition_rows_for_every_variant():
    lines = [age_line("암", [("구분없음", "20년", 15, 80), ("구분없음", "10년", 20, 90)]),
             age_line("면제", [("구분없음", "20년", 15, 80)], excluded=True),
             age_line("x", [("구분없음", "20년", 15, 80)], name=MAIN),                       # 주계약 줄은 만들지 않는다
             age_line("x", [("구분없음", "20년", 15, 70)], name="[갱신형][간편]중등도이상 폐렴 진단비(1년50%)"),   # 별칭
             age_line("수술", [("구분없음", "20년", 15, 80)], verdict="")]                     # 판정이 끝나지 않음
    out = RC.build(lines, [], linker_of())
    rows = out.rows[RC.CONDITION_TAB]
    assert len(rows) == 2 * (2 + 1)
    assert check_rows("sys_가입조건", rows) == {}
    r = next(x for x in rows if x["종형ID"] == V2 and x["보험기간구분"] == "10년")
    assert r["조건행ID"] == ids.condition_id(V2, "10년", "전기납", tid(V2, "암"), "", "20-90") and r["특약ID"] == tid(V2, "암")
    assert {x["특약ID"] for x in rows if x["종형ID"] == V1} == {tid(V1, "암"), tid(V1, "폐렴")}
    kinds = {h["보류유형"] for h in out.held}
    assert {"종한정", "판정"} <= kinds


def test_sex_limit_item_puts_the_sex_on_the_rider_rows():
    lines = [age_line("여성", [("구분없음", "20년", 15, 80)])]
    out = RC.build(lines, [item("(27)", "성별한정", target=["여성"], tjoin="하나", sex="여자")], linker_of())
    assert {r["성별"] for r in out.rows[RC.CONDITION_TAB]} == {"F"}
    assert out.rows[RC.CONDITION_TAB][0]["조건행ID"] == ids.condition_id(V1, "20년", "전기납", tid(V1, "여성"), "F", "15-80")
    assert out.rows[RC.CONSTRAINT_TAB] == []


def test_constraint_items_follow_the_new_schema():
    items = [
        item("(23)-1", "선행가입", base=["암", "통합암"], target=["입원"], bjoin="하나이상", tjoin="하나"),
        item("(25)-1", "동시가입", base=["유사암"], target=["암", "통합암"], bjoin="하나", tjoin="하나이상", same_term=True),
        item("(26)", "합산비율한도", base=["암", "통합암"], target=["유사암"], bjoin="합계", tjoin="합계", num=0.2, unit="비율",
             verdict="수정", fixed=None),
        item("(33)", "배타선택", target=["수술", "입원"], tjoin="모두"),
        item("주2)", "종한정", target=["면제"], tjoin="하나", kinds="1종", page=33),
        item("5. 가.", "동시가입", base=["주계약"], target=["수술"], bjoin="하나", tjoin="모두", kinds="1,3,4,6종", page=69),
        item("(30)-1", "기타", base=["암"], target=["수술"], bjoin="하나", tjoin="하나"),
        item("(28)", "성별한정", verdict="수정", fixed={"제외": "세부보장 단위"}),
    ]
    items[2]["판정값"] = {**items[2]["opus"], "근거표시": "통합암은 최소 세부금액"}
    out = RC.build([], items, linker_of())
    rows = [r for r in out.rows[RC.CONSTRAINT_TAB] if r["종형ID"] == V1]
    assert check_rows("sys_결합제약", out.rows[RC.CONSTRAINT_TAB]) == {}
    by = {}
    for r in rows:
        by.setdefault(r["제약유형"], []).append(r)
    # 선행가입: 기준 둘이 같은 묶음키
    assert {(r["기준특약ID"], r["제약묶음키"]) for r in by["선행가입"]} == {(tid(V1, "암"), "T_C01(23)-1"), (tid(V1, "통합암"), "T_C01(23)-1")}
    # 동시가입: 유사암 → 암/통합암은 묶음키(>), 암/통합암 → 유사암은 묶음키 없음
    duty = {(r["기준특약ID"], r["대상특약ID"]): r["제약묶음키"] for r in by["의무부가"]}
    assert duty[(tid(V1, "유사암"), tid(V1, "암"))] == "T_C01(25)-1>" and duty[(tid(V1, "암"), tid(V1, "유사암"))] is None
    # 합산연동: 기준 둘 x 대상 하나, 비율 0.2, 근거표시가 근거문구 뒤에 붙는다
    assert len(by["합산연동"]) == 2 and all(r["제약수치"] == 0.2 and r["제약단위"] == "비율" for r in by["합산연동"])
    assert by["합산연동"][0]["근거문구"] == "사업방법서 114쪽 (26): 통합암은 최소 세부금액"
    assert len(by["배타선택"]) == 2
    # 종한정(1종): 7종 종형에서는 가입불가, 기준은 주계약
    assert [(r["기준특약ID"], r["대상특약ID"]) for r in by["가입불가"]] == [(tid(V1, MAIN), tid(V1, "면제"))]
    assert all(RC.is_marked(r) for r in rows)
    held = {(h["열쇠"], h["보류유형"]) for h in out.held if h["종형ID"] == V1}
    assert {("(25)-1", "기간동일"), ("5. 가.", "다른종에만적용"), ("(30)-1", "기타"), ("(28)", "판정제외")} <= held


def test_amount_items_fill_the_rider_amount_columns():
    items = [item("가.-1", "최저금액", target=["수술"], tjoin="하나", num=100, unit="만원"),
             item("가.-2", "최고금액", target=["수술"], tjoin="하나", num=5000, unit="만원"),
             item("가.-3", "가입단위", target=["수술"], tjoin="하나", num=100, unit="만원"),
             item("나.-1", "금액고정", target=["입원"], tjoin="하나", num=200, unit="만원"),
             item("나.-2", "금액고정", target=["입원"], tjoin="하나", num=300, unit="만원")]
    out = RC.build([], items, linker_of())
    fill = {r["특약ID"]: r for r in out.rows[RC.AMOUNT_KEY]}
    s = fill[tid(V1, "수술")]
    assert (s["최소가입금액만원"], s["최대가입금액만원"], s["가입단위만원"]) == (100.0, 5000.0, 100.0)
    assert tid(V1, "입원") not in fill                              # 같은 칸에 다른 값(200, 300)이 와서 빼고 보류
    assert any(h["보류유형"] == "금액겹침" and h["열쇠"] == tid(V1, "입원") for h in out.held)


def test_same_constraint_id_needed_by_two_groups_is_held_not_written():
    items = [item("(23)-1", "선행가입", base=["암", "통합암"], target=["입원"], bjoin="하나이상", tjoin="하나"),
             item("(24)-1", "선행가입", base=["암", "유사암"], target=["입원"], bjoin="하나이상", tjoin="하나"),
             item("(33)", "배타선택", target=["수술", "입원"], tjoin="모두"),
             item("(34)", "배타선택", target=["입원", "수술"], tjoin="모두")]          # 내용까지 같은 행은 하나만
    out = RC.build([], items, linker_of())
    rows = [r for r in out.rows[RC.CONSTRAINT_TAB] if r["종형ID"] == V1]
    clash = ids.constraint_id(V1, tid(V1, "암"), tid(V1, "입원"), "선행가입")
    assert clash not in {r["제약ID"] for r in rows}
    assert {r["기준특약ID"] for r in rows if r["제약유형"] == "선행가입"} == {tid(V1, "통합암"), tid(V1, "유사암")}
    assert any(h["보류유형"] == "ID겹침" and h["열쇠"] == clash for h in out.held)
    assert len([r for r in rows if r["제약유형"] == "배타선택"]) == 2
    assert check_rows("sys_결합제약", out.rows[RC.CONSTRAINT_TAB]) == {}


def test_plain_problems_catch_sentences_and_reasons():
    line = age_line("암", [("구분없음", "20년", 15, 80)])
    assert RC.plain_problems(line) == []
    assert RC.plain_problems({**line, "판정사유": "짧은 사유"})
    bad = item("(1)", "기타", base=["암"], target=["수술"])
    bad["opus"]["근거낱말"] = ["이 문장은 스무 글자를 넘는 원문 문장을 그대로 옮긴 것입니다"]
    assert RC.plain_problems(bad)
    assert RC.plain_problems({**line, "종형ID": ["가나 다라"]})


# ---------------------------------------------------------------- 판독 검사와 대조

TASK = {"형식": RC.TASK_FORMAT, "일감": "T_A01", "종류": RC.AGE, "쪽범위": [2, 2], "이어읽기끝쪽": 2, "종구분": "7종",
        "사업방법서": {"해시": DOC}, "종형": [{"종형ID": V1, "공시상품코드": "ZP1"}, {"종형ID": V2, "공시상품코드": "ZP1"}],
        "특약": [{"특약계보키": ids.rider_lineage_key(NAMES["암"]), "원시특약명": NAMES["암"]}]}
PAGES = {2: "선택계약 ·[갱신형][간편]암 진단비(유사암 제외)(1년50%) 20년 전기납 만15세~80세 월납 10년 전기납 20세~90세"}


def reading(lines, name=NAMES["암"]):
    return {"형식": RC.READING_FORMAT, "일감": "T_A01", "종류": RC.AGE,
            "묶음": [{"묶음": "G1", "근거쪽": 2, "계약구분": "선택계약", "특약": [name], "주석표시": {},
                     "줄": [{"쪽": 2, "종구분": "", "성별": "구분없음", "보험기간": t, "납입기간": "전기납", "최저나이": lo,
                             "최고나이": hi} for t, lo, hi in lines], "한도": [], "모름": []}], "빠진특약": [], "모름": []}


def test_two_matching_readings_are_confirmed_and_exported_without_source_text():
    lk = linker_of()(V1)
    a = reading([("20년", 15, 80), ("10년", 20, 90)])
    lines, report = RR.compare(TASK, {"sonnet": a, "opus": a}, PAGES, lk)
    assert [x["자동판정"] for x in lines] == [RC.CONFIRMED] and report["자동판정"] == {RC.CONFIRMED: 1}
    out = RR.value_line(TASK, lines[0], RC.READERS)
    assert out["종형ID"] == [V1, V2] and out["판정"] == RC.CONFIRMED and RR.export_problems([out], PAGES) == []
    assert "기계검사" not in out and "다른줄" not in out
    built = RC.build([out], [], linker_of())
    assert len(built.rows[RC.CONDITION_TAB]) == 4


def test_different_or_unbacked_readings_need_judging_and_judgments_apply():
    lk = linker_of()(V1)
    a, b = reading([("20년", 15, 80)]), reading([("20년", 15, 85)])
    lines, _ = RR.compare(TASK, {"sonnet": a, "opus": b}, PAGES, lk)
    assert lines[0]["자동판정"] == RC.NEEDS_JUDGE and lines[0]["일치"]["줄"] == RR.DIFF
    assert "'85세'가 2쪽 글자에 없음" in "".join(RR.check(TASK, b, PAGES, lk)["기계검사문제"])
    RR.apply_judgments(lines, {lines[0]["특약계보키"]: {"판정": "sonnet", "판정사유": "2쪽 표"}})
    out = RR.value_line(TASK, lines[0], RC.READERS)
    assert out["판정"] == "sonnet" and "판정사유" not in out
    assert RC.final_value(out)["줄"][0]["최고나이"] == 80


def test_make_tasks_splits_pages_and_lists_the_riders_found(tmp_path):
    plan = {"일감접두어": "T", "기관코드": "TESTFIRE", "종구분": "7종", "종형": [V1, V2],
            "사업방법서": {"글자": "x.json", "해시": DOC},
            "가입나이": {"쪽묶음": [[2, 2], [3, 3]], "표끝쪽": 3, "읽을구간": "4. 가입나이"},
            "결합제약": [{"쪽범위": [4, 4], "읽을항목": ["(23)"], "안내": "23항"}]}
    pages = {2: PAGES[2], 3: "·[갱신형][간편]암 수술비(1년50%) 20년 전기납 15세~80세", 4: "(23) [갱신형][간편]암 입원일당(1일이상)(1년50%)"}
    tasks = CR.make_tasks(plan, riders(V1) + riders(V2), [variant(V1), variant(V2)], pages, None)
    assert [t["일감"] for t in tasks] == ["T_A01", "T_A02", "T_C01"]
    assert [x["원시특약명"] for x in tasks[0]["특약"]] == [NAMES["암"]] and [x["원시특약명"] for x in tasks[1]["특약"]] == [NAMES["수술"]]
    assert [x["원시특약명"] for x in tasks[2]["특약"]] == [NAMES["입원"]] and tasks[2]["종류"] == RC.CONSTRAINT
    with pytest.raises(SystemExit):
        CR.make_tasks(plan, riders(V1) + riders(V2)[:3], [variant(V1), variant(V2)], pages, None)


# ---------------------------------------------------------------- 패키지와 시트 쓰기

class Repo:
    def __init__(self, root: Path, cond_lines, cons_lines):
        self.root = root
        folder = root / "data" / "crosscheck"
        folder.mkdir(parents=True)
        self.cond = folder / "testfire_zp1_rider_conditions_2reader.jsonl"
        self.cons = folder / "testfire_zp1_rider_constraints_2reader.jsonl"
        self.alias = folder / "testfire_zp1_rider_name_aliases.json"
        self.cond.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in cond_lines), encoding="utf-8")
        self.cons.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in cons_lines), encoding="utf-8")
        self.alias.write_text(json.dumps({"별칭": ALIAS}, ensure_ascii=False), encoding="utf-8")
        self.package = root / "data" / "backfill_rows" / "testfire_rider_conditions.json"

    def make(self, variants_rows=None):
        files = LR.value_files("testfire", self.root)
        package = LR.make_package("testfire", *files, riders(V1) + riders(V2) + riders(OTHER),
                                  variants_rows or [variant(V1), variant(V2), variant(OTHER)], self.root)
        P.write(self.package, package)
        return LR.read_package(self.package, "testfire", self.root)


COND_LINES = [age_line("암", [("구분없음", "20년", 15, 80)]), age_line("수술", [("구분없음", "10년", 20, 90)])]
CONS_LINES = [item("(23)-1", "선행가입", base=["암", "통합암"], target=["입원"], bjoin="하나이상", tjoin="하나"),
              item("(33)", "배타선택", target=["수술", "입원"], tjoin="모두")]


def sheet(extra_conditions=(), extra_constraints=(), doc=DOC):
    store = SheetStore(MemoryBackend())
    for name in TABS:
        store.write_tab(name, [])
    store.write_tab("sys_상품종형", [variant(V1, doc), variant(V2), variant(OTHER)])
    store.write_tab("sys_특약", riders(V1) + riders(V2) + riders(OTHER))
    mains = [{"조건행ID": ids.condition_id(v, "20년", "전기납", "", "", "15-80"), "종형ID": v, "특약ID": None, "보험기간구분": "20년",
              "납입기간구분": "전기납", "성별": None, "최저가입나이": 15, "최고가입나이": 80, "구간최대가입금액만원": None}
             for v in (V1, V2, OTHER)]
    other_rider = {"조건행ID": ids.condition_id(OTHER, "20년", "전기납", tid(OTHER, "암"), "", "15-80"), "종형ID": OTHER,
                   "특약ID": tid(OTHER, "암"), "보험기간구분": "20년", "납입기간구분": "전기납", "성별": None,
                   "최저가입나이": 15, "최고가입나이": 80, "구간최대가입금액만원": None}
    store.write_tab("sys_가입조건", mains + [other_rider] + list(extra_conditions))
    other_rule = {"제약ID": ids.constraint_id(OTHER, tid(OTHER, MAIN), tid(OTHER, "암"), "최대연동"), "종형ID": OTHER,
                  "기준특약ID": tid(OTHER, MAIN), "대상특약ID": tid(OTHER, "암"), "제약유형": "최대연동", "제약수치": 1,
                  "제약단위": "비율", "근거문구": "주계약 보험가입금액 이내", "제약묶음키": None}
    store.write_tab("sys_결합제약", [other_rule] + list(extra_constraints))
    return store


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path / "repo", COND_LINES, CONS_LINES)


def test_package_round_trip_and_tamper_checks(repo):
    package = repo.make()
    assert package["행수"] == {"sys_가입조건": 2 * 2, "sys_결합제약": 2 * (2 + 2), "sys_특약_금액": 0}
    assert package["대상설정"] is None and len(package["값파일"]) == 3
    assert [v["종형ID"] for v in package["종형목록"]] == [V1, V2]
    # 패키지를 만든 뒤 값 파일이 바뀌면 멈춘다
    repo.cond.write_text(repo.cond.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    with pytest.raises(P.PackageError, match="sha256"):
        LR.read_package(repo.package, "testfire", repo.root)


def test_hand_edited_row_in_the_package_stops(repo):
    repo.make()
    data = json.loads(repo.package.read_text(encoding="utf-8"))
    data["행"]["sys_가입조건"][0]["최고가입나이"] = 99
    repo.package.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(P.PackageError, match="다시 나오지 않음"):
        LR.read_package(repo.package, "testfire", repo.root)


def test_values_with_sentences_or_a_revised_document_make_no_package(tmp_path):
    bad = item("(1)", "기타", base=["암"], target=["수술"])
    bad["opus"]["근거낱말"] = ["스물한 글자가 넘는 원문 문장을 옮겨 적은 근거 낱말입니다"]
    with pytest.raises(P.PackageError, match="원문 구절"):
        Repo(tmp_path / "a", COND_LINES, [bad]).make()
    with pytest.raises(P.PackageError, match="사업방법서해시"):
        Repo(tmp_path / "b", COND_LINES, CONS_LINES).make([variant(V1, "ffffffffffffffff"), variant(V2), variant(OTHER)])


def test_finish_writes_only_rider_rows_and_constraints_of_the_package_variants(repo):
    package = repo.make()
    store = sheet()
    before = store.read()
    report = LR.finish(store, package, NOW)
    assert report.written and report.errors == {}
    after = store.read()
    for tab in TABS:
        if tab not in ("sys_가입조건", "sys_결합제약", "sys_작업로그"):
            assert after[tab] == before[tab], tab
    kept = [r for r in before["sys_가입조건"]]
    assert all(r in after["sys_가입조건"] for r in kept)                          # 주계약 행과 다른 종형의 행은 그대로
    new = [r for r in after["sys_가입조건"] if r not in kept]
    assert sorted(r["조건행ID"] for r in new) == sorted(r["조건행ID"] for r in package["행"]["sys_가입조건"])
    assert all(r["종형ID"] in (V1, V2) and r["특약ID"] for r in new)
    assert before["sys_결합제약"][0] in after["sys_결합제약"] and len(after["sys_결합제약"]) == 1 + 8
    logs = after["sys_작업로그"]
    assert len(logs) == 4 and {r["대상행ID"] for r in logs} == {V1, V2} and all(r["호출모델"] == LR.MODEL for r in logs)
    # 다시 돌려도 같다(작업 기록만 더해진다)
    again = LR.finish(store, package, NOW)
    assert again.written and again.dropped == {"sys_가입조건": 0, "sys_결합제약": 0}
    assert store.read()["sys_가입조건"] == after["sys_가입조건"] and store.read()["sys_결합제약"] == after["sys_결합제약"]


def test_dry_run_writes_nothing(repo):
    package = repo.make()
    store = sheet()
    before = store.read()
    report = LR.finish(store, package, NOW, dry_run=True)
    assert not report.written and report.errors == {} and store.read() == before


def test_foreign_constraint_rows_of_the_variant_stop_the_write(repo):
    package = repo.make()
    foreign = {"제약ID": ids.constraint_id(V1, tid(V1, MAIN), tid(V1, "암"), "최대연동"), "종형ID": V1, "기준특약ID": tid(V1, MAIN),
               "대상특약ID": tid(V1, "암"), "제약유형": "최대연동", "제약수치": 1, "제약단위": "비율", "근거문구": "주계약 이내",
               "제약묶음키": None}
    store = sheet(extra_constraints=[foreign])
    before = store.read()
    report = LR.finish(store, package, NOW)
    assert not report.written and "덮어쓰지 않음" in report.errors and store.read() == before
    forced = LR.finish(store, package, NOW, replace=True)
    assert forced.written and foreign not in store.read()["sys_결합제약"]


def test_rows_of_an_earlier_package_are_replaced_but_unknown_rider_rows_stop(repo):
    package = repo.make()
    old_rider = {"조건행ID": ids.condition_id(V1, "5년", "전기납", tid(V1, "암"), "", "15-85"), "종형ID": V1, "특약ID": tid(V1, "암"),
                 "보험기간구분": "5년", "납입기간구분": "전기납", "성별": None, "최저가입나이": 15, "최고가입나이": 85,
                 "구간최대가입금액만원": None}
    old_rule = {"제약ID": ids.constraint_id(V1, tid(V1, "수술"), tid(V1, "입원"), "선행가입"), "종형ID": V1,
                "기준특약ID": tid(V1, "수술"), "대상특약ID": tid(V1, "입원"), "제약유형": "선행가입", "제약수치": None,
                "제약단위": None, "근거문구": "사업방법서 113쪽 (22)-1", "제약묶음키": None}
    # 이 경로의 표시가 없으면 패키지에 없는 특약 가입조건 행을 바꾸지 않는다
    store = sheet(extra_conditions=[old_rider])
    report = LR.finish(store, package, NOW)
    assert not report.written and report.foreign == {"sys_가입조건": [old_rider["조건행ID"]]}
    # 앞선 패키지로 쓴 종형(표시가 있는 결합 제약 행이 있음)이면 바꾼다
    store = sheet(extra_conditions=[old_rider], extra_constraints=[old_rule])
    report = LR.finish(store, package, NOW)
    assert report.written and report.dropped == {"sys_가입조건": 1, "sys_결합제약": 1}
    rows = store.read()
    assert old_rider not in rows["sys_가입조건"] and old_rule not in rows["sys_결합제약"]


def test_revised_document_or_missing_rider_on_the_sheet_stops(repo):
    package = repo.make()
    store = sheet(doc="ffffffffffffffff")
    report = LR.finish(store, package, NOW)
    assert not report.written and "시트와 맞지 않음" in report.errors
    store = sheet()
    store.write_tab("sys_특약", [r for r in store.read(["sys_특약"])["sys_특약"] if r["특약ID"] != tid(V2, "수술")])
    report = LR.finish(store, package, NOW)
    assert not report.written and any(tid(V2, "수술") in p for p in report.errors["시트와 맞지 않음"])


def test_amount_fill_changes_only_the_amount_columns(tmp_path):
    cons = [item("가.-1", "최저금액", target=["수술"], tjoin="하나", num=100, unit="만원"),
            item("가.-2", "가입단위", target=["수술"], tjoin="하나", num=100, unit="만원")]
    repo = Repo(tmp_path / "repo", COND_LINES, cons)
    package = repo.make()
    assert package["행수"]["sys_특약_금액"] == 2
    store = sheet()
    before = {r["특약ID"]: r for r in store.read(["sys_특약"])["sys_특약"]}
    report = LR.finish(store, package, NOW)
    assert report.written
    after = {r["특약ID"]: r for r in store.read(["sys_특약"])["sys_특약"]}
    assert set(after) == set(before)
    for k, r in after.items():
        if k in (tid(V1, "수술"), tid(V2, "수술")):
            assert (r["최소가입금액만원"], r["가입단위만원"], r["최대가입금액만원"]) == (100, 100, None)
            assert {c: v for c, v in r.items() if c not in RC.AMOUNT_COLUMNS} == \
                   {c: v for c, v in before[k].items() if c not in RC.AMOUNT_COLUMNS}
        else:
            assert r == before[k]
    # 시트에 다른 값이 있으면 쓰지 않는다
    rows = store.read(["sys_특약"])["sys_특약"]
    for r in rows:
        if r["특약ID"] == tid(V1, "수술"):
            r["최소가입금액만원"] = 300
    store.write_tab("sys_특약", rows)
    assert not LR.finish(store, package, NOW).written


# ---------------------------------------------------------------- 워크플로

def _run_branch(org, parts="", only="", rows_in="false", dry_run="false"):
    yaml = pytest.importorskip("yaml")
    data = yaml.safe_load((ROOT / ".github/workflows/extract.yml").read_text(encoding="utf-8"))
    script = next(s["run"] for s in data["jobs"]["extract"]["steps"] if s.get("name") == "추출·검증·기록")
    env = {"INPUT_ORG": org, "INPUT_PARTS": parts, "INPUT_ONLY": only, "INPUT_ROWS_IN": rows_in, "INPUT_DRY_RUN": dry_run,
           "PATH": "/usr/bin:/bin"}
    stub = 'python() { echo "python $*"; }\n'
    got = subprocess.run(["bash", "-c", stub + script], env=env, capture_output=True, text=True)
    return got.returncode, [x for x in got.stdout.splitlines() if x.startswith("python ")]


def test_samsungfire_rider_part_runs_only_the_package_loader():
    code, calls = _run_branch("samsungfire", "특약가입조건")
    assert code == 0 and calls == ["python scripts/load_rider_conditions.py --org samsungfire --rows-in "
                                   "data/backfill_rows/samsungfire_rider_conditions.json --result result/rider_conditions.json "
                                   "--rows result/rider_condition_rows.json"]
    code, calls = _run_branch("samsungfire", "특약가입조건", dry_run="true")
    assert code == 0 and calls[0].endswith("--dry-run")
    code, calls = _run_branch("samsungfire", "특약가입조건", only="ZPB357050")
    assert code == 1 and calls == []


def test_existing_samsungfire_and_reader_combinations_run_as_before():
    code, calls = _run_branch("samsungfire")
    assert code == 0 and [c.split()[1] for c in calls] == ["scripts/load_table_product.py"]
    code, calls = _run_branch("samsungfire", "급부,가입조건")
    assert code == 0 and [c.split()[1] for c in calls] == ["scripts/load_table_product.py", "scripts/extract_product.py"]
    assert calls[1].endswith("--parts 주계약가입조건 --result result/conditions.json")
    code, calls = _run_branch("samsungfire", "관문")
    assert code == 1 and calls == []
    code, calls = _run_branch("meritz", rows_in="true")
    assert code == 0 and [c.split()[1] for c in calls] == ["scripts/load_reader_product.py", "scripts/load_reader_conditions.py"]
    code, calls = _run_branch("epost", "급부")
    assert code == 0 and calls == ['python scripts/extract_product.py --docs out --targets data/targets/epost.json '
                                   '--result result/extract.json --parts 급부']


def test_docs_step_is_skipped_only_when_the_rider_part_runs_alone():
    yaml = pytest.importorskip("yaml")
    data = yaml.safe_load((ROOT / ".github/workflows/extract.yml").read_text(encoding="utf-8"))
    step = next(s for s in data["jobs"]["extract"]["steps"] if s.get("name") == "공시 문서 받기")
    assert step["if"] == "${{ inputs.rows_in != true && inputs.parts != '특약가입조건' }}"


# ---------------------------------------------------------------- 커밋된 자료

VALUES = sorted((ROOT / "data" / "crosscheck").glob("*_rider_*_2reader.jsonl"))
PACKAGE = ROOT / "data" / "backfill_rows" / "samsungfire_rider_conditions.json"


@pytest.mark.parametrize("path", VALUES, ids=lambda p: p.name)
def test_committed_value_files_hold_no_source_sentences(path):
    lines = RC.read_lines(path)
    assert lines and [q for x in lines for q in RC.plain_problems(x)] == []
    assert all(x.get("판정") in (RC.CONFIRMED, RC.FIX, *RC.READERS) for x in lines)


@pytest.mark.skipif(not PACKAGE.exists(), reason="삼성화재 특약 가입조건 패키지가 없다")
def test_committed_package_matches_the_value_files_and_the_snapshot():
    package = LR.read_package(PACKAGE, "samsungfire")
    snap = ROOT / "data" / "snapshot"
    riders_rows = RC.read_lines(snap / "sys_특약.jsonl")
    variants_rows = RC.read_lines(snap / "sys_상품종형.jsonl")
    again = LR.make_package("samsungfire", *LR.value_files("samsungfire"), riders_rows, variants_rows)
    assert again["행"] == package["행"] and again["행수"] == package["행수"] and again["보류"] == package["보류"]
    assert package["행수"]["sys_가입조건"] == 5 * 904 and package["행수"]["sys_결합제약"] == 5 * 122


@pytest.mark.skipif(not PACKAGE.exists(), reason="삼성화재 특약 가입조건 패키지가 없다")
def test_writing_the_package_into_the_snapshot_adds_rows_and_keeps_every_existing_row():
    store = snapshot_store(ROOT / "data" / "snapshot")
    before = store.read()
    package = LR.read_package(PACKAGE, "samsungfire")
    report = LR.finish(store, package, NOW)
    assert report.written and report.errors == {} and report.foreign == {}
    after = store.read()
    targets = {v["종형ID"] for v in package["종형목록"]}
    for tab in TABS:
        key = TABS[tab].key
        old = {r[key]: r for r in before[tab]}
        new = {r[key]: r for r in after[tab]}
        assert all(new.get(k) == r for k, r in old.items()), tab                   # 기존 행은 모두 그대로
        added = [new[k] for k in set(new) - set(old)]
        # 주간 마감 자료에 이 패키지가 이미 적재돼 있으면(2026-12-02 적재) 다시 써도 행이 늘지 않는다
        want = {r[key] for r in package["행"][tab]} - set(old) if tab in ("sys_가입조건", "sys_결합제약") else set()
        if tab == "sys_가입조건":
            assert {r[key] for r in added} == want and all(r["종형ID"] in targets and r["특약ID"] for r in added)
            assert {r[key] for r in package["행"][tab]} <= set(new)
        elif tab == "sys_결합제약":
            assert {r[key] for r in added} == want and all(r["종형ID"] in targets for r in added)
            assert {r[key] for r in package["행"][tab]} <= set(new)
        elif tab == "sys_작업로그":
            assert len(added) == 2 * len(targets)
        else:
            assert not added, tab
