"""한 급부가 함께 보장하는 담보의 목록(site/extra_cover.py, data/seed/급부_함께보장담보.jsonl)과, 그 목록으로 "우체국 단독 보유"를 관련 담보로
보장하는 것으로 바꾸는 계산."""
import json
from pathlib import Path

import pytest

from postlife.site import compare as C
from postlife.site import console4 as C4
from postlife.site import extra_cover as XC
from postlife.site import insights as I
from postlife.site import lineup as L
from postlife.site import sales as SA
from postlife.site import unloaded as U
from postlife.site import weekly as W
from postlife.site.model import Cond, Data, load
from postlife.site.relations import BROADER, NONE, SAME, load_relations
from test_site_insights import BASE, HW, REL, SS, Book, std
from test_site_unloaded import item, text

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
SEED = ROOT / "data" / "seed"
ONLY, WIDE, NARROW, OURS = "STD_HT_ONLY", "STD_BR_WIDE", "STD_BR_NARROW", "STD_CA_ONE"


def line(no, vid, bid, sids, shown="STD_CM_MAJOR", **more):
    return {"번호": f"CVR{no:03d}", "기관코드": "HANWHALIFE", "종형ID": vid, "급부ID": bid, "원시급부명": "시험", "표시담보ID": shown, "표시담보": None,
            "함께보장담보ID": list(sids), "함께보장담보": [None] * len(sids), "근거": "시험 상품요약서 1쪽", "확인일": "2026-12-29", **more}


@pytest.fixture()
def book():
    b = Book()
    names = {ONLY: "우리만", "STD_CM_MAJOR": "주요 수술", OURS: "삼성만", WIDE: "넓은 뇌", NARROW: "좁은 뇌"}
    major = {"CA": "암보장", "CM": "공통보장", "BR": "뇌혈관보장", "HT": "심장보장"}
    b.t["hum_표준담보사전"] = [std(s, major[s.split("_")[1]], n) for s, n in names.items()]
    b.ben(BASE, ONLY); b.ben(BASE, NARROW); b.ben(SS, OURS)
    b.major = b.ben(HW, "STD_CM_MAJOR")
    return b


def run(book, rows, unloaded=()):
    data = XC.attach(U.attach(Data(book.t, {"snapshot_at": "2026-11-20T10:00:00+09:00"}), unloaded), rows)
    A = I.analyze(data, REL)
    base = A["기준"][0]
    kept, dropped = SA.insight_points(SA._Ctx(data, A, REL), base)
    sales = {"자료시각": A["자료시각"], "기준종형": [{"종형ID": BASE}], "기준별": {BASE: {"맞붙는종형": [HW, SS], "단정주의": []}}}
    cover = C4.build_cover(data, sales, REL, A)["b"][BASE]
    return {"data": data, "base": base, "pairs": {s: dict(zip([HW, SS], v)) for s, v in cover["쌍판정"].items()},
            "cells": {r[0]: dict(zip(cover["cols"], r[1])) for r in cover["rows"]}, "cover": cover, "kept": kept, "dropped": dropped}


def strong(r, sid):
    return [x for x in r["kept"] if x["세부"] == "A1" and x["표준담보ID"] == sid]


def test_listed_benefit_turns_only_ours_into_related_coverage(book):
    before, after = run(book, []), run(book, [line(1, HW, book.major, [ONLY])])
    assert before["pairs"][ONLY] == {HW: ["상대에 없음", []], SS: ["상대에 없음", []]} and strong(before, ONLY)
    # 그 종형의 비교 건만 관련 담보로 보장하는 것이 되고, 셀의 c 에는 그 급부를 매핑한 담보를 적는다. 우위와 열위는 만들지 않는다
    assert after["pairs"][ONLY] == {HW: ["관계 담보로 덮음", []], SS: ["상대에 없음", []]}
    assert after["cells"][ONLY][HW] == {"c": ["넓은 담보", ["STD_CM_MAJOR"], False]} and after["cells"][ONLY][SS] == 0
    # 단독 보유 강점(A1)은 비교한 타사 어디에도 없을 때만 내므로 없어진다. 검수 대기로 뺀 포인트도 아니다
    assert not strong(after, ONLY) and not [x for x in after["dropped"] if x["표준담보ID"] == ONLY]
    (ins,) = [x for x in after["base"]["시사점"] if x["표준담보ID"] == ONLY]
    assert (ins["유형"], ins["방향"], ins["근거"]["비교"]) == (I.SCOPE, I.ONLY_SIDE, {HW: [book.major]})
    same = lambda r: ({s: v for s, v in r["pairs"].items() if s != ONLY}, {s: v for s, v in r["cells"].items() if s != ONLY})  # noqa: E731
    assert same(before) == same(after)
    assert after["cover"]["판정기관코드"][ONLY] == {"관계 담보로 덮음": ["HANWHALIFE"]} and after["cover"]["보유기관코드"][ONLY] == []


def test_a_benefit_waiting_for_mapping_can_be_listed(book):
    """매핑 검수 대기 급부는 확정된 담보가 없어 목록의 표시담보를 적는다. 대상외로 확정한 급부와 자료에 없는 급부는 효력이 없다."""
    waiting, out = book.ben(HW, "STD_CM_MAJOR", state="대기"), book.ben(HW, "STD_CM_MAJOR", state="대상외")
    r = run(book, [line(1, HW, waiting, [ONLY], shown=WIDE)])
    assert r["cells"][ONLY][HW] == {"c": ["넓은 담보", [WIDE], False]} and r["pairs"][ONLY][HW] == ["관계 담보로 덮음", []]
    for bid in (out, "없는급부"):
        assert run(book, [line(1, HW, bid, [ONLY], shown=WIDE)])["pairs"][ONLY][HW] == ["상대에 없음", []]


def test_own_benefit_and_pending_reasons_come_first(book):
    """그 담보의 확정 급부가 있으면 조건을 비교하고, 매핑 검수 대기 급부나 그 담보로 추정되는 적재하지 않은 급부가 있으면 전과 같이 검수 대기다."""
    rows = [line(1, HW, book.major, [ONLY])]
    r = run(book, rows, [item(1, [HW], [ONLY])])
    assert r["pairs"][ONLY][HW] == ["검토 대기", [text(HW)]] and r["cells"][ONLY][HW] == {"c": ["넓은 담보", ["STD_CM_MAJOR"], False], "m": 1}
    book.ben(HW, ONLY, state="대기")
    r = run(book, rows)
    assert r["pairs"][ONLY][HW] == ["검토 대기", ["한화생명 간편가입325 매핑 검수 대기 1건"]] and r["cells"][ONLY][HW]["c"][1] == ["STD_CM_MAJOR"]
    book.ben(HW, ONLY)
    r = run(book, rows)
    assert r["pairs"][ONLY][HW][0] == "검토 대기" and "c" not in r["cells"][ONLY][HW]
    book.t["hum_담보매핑"] = [m for m in book.t["hum_담보매핑"] if m["검토상태"] != "대기"]
    assert run(book, rows)["pairs"][ONLY] == {HW: ["같음", []], SS: ["상대에 없음", []]}


def test_a_wider_listed_guess_does_not_unsettle_a_confirmed_cover(book):
    """목록으로 보장이 확인된 담보는, 적재하지 않은 급부가 그 담보를 덮는 넓은 담보로 추정돼도 보장하는 모양이 달라지지 않아 검수 대기가 아니다."""
    wide = [item(1, [HW], [WIDE])]
    assert run(book, [], wide)["pairs"][NARROW][HW][0] == "검토 대기"
    assert run(book, [line(1, HW, book.major, [NARROW])], wide)["pairs"][NARROW][HW] == ["관계 담보로 덮음", []]


def test_relation_is_used_before_the_list(book):
    book.ben(HW, WIDE)
    before, after = run(book, []), run(book, [line(1, HW, book.major, [NARROW])])
    assert before["pairs"] == after["pairs"] and before["cells"] == after["cells"]
    assert after["cells"][NARROW][HW]["c"][1] == [WIDE]
    extra = {NARROW: XC.Extra(("STD_CM_MAJOR",), ("B",))}
    assert [XC.cover(REL, NARROW, held, extra).kind for held in ((), (WIDE,), (NARROW,))] == [BROADER, BROADER, SAME]
    assert XC.cover(REL, NARROW, (), {}).kind == NONE and XC.cover(REL, NARROW, (WIDE,), extra) == REL.cover(NARROW, (WIDE,))


def test_home_variants_and_coverages_we_lack_do_not_change(book):
    """우체국 종형의 줄은 쓰지 않는다. 우체국이 갖지 않은 담보는 비교 결과와 가진 회사 수가 그대로이고, 셀에는 관련 담보와 같은 표기만 더한다."""
    mine = book.ben(BASE, "STD_CM_MAJOR")
    before = run(book, [])
    after = run(book, [line(1, BASE, mine, [OURS]), line(2, HW, book.major, [OURS])])
    assert XC.of(after["data"], BASE) == {} and set(XC.of(after["data"], HW)) == {OURS}
    assert after["pairs"] == before["pairs"] and after["base"]["유형별"] == before["base"]["유형별"] and after["base"]["뺀수"] == before["base"]["뺀수"]
    assert after["cells"][OURS][HW] == {"c": ["넓은 담보", ["STD_CM_MAJOR"], False]} and after["cells"][OURS][BASE] == before["cells"][OURS][BASE] == 0
    h = I.Holding(after["data"], HW)
    assert OURS not in h.has | h.possible | h.maybe


def test_unknown_coverages_are_ignored(book):
    data = XC.attach(Data(book.t), [line(1, HW, book.major, ["STD_NOT_IN_DICTIONARY", ONLY]), line(2, "없는종형", book.major, [ONLY])])
    assert XC.of(data, HW) == {ONLY: XC.Extra(("STD_CM_MAJOR",), (book.major,))} and XC.of(data, "없는종형") == {}


def test_first_version_table_and_grade_lineup_use_the_list(book):
    """초기 버전 화면의 비교표와 주간 변동, d.json 은 우체국이 가진 담보만 빈자리(n) 대신 c 로 낸다."""
    def code(rows, sid):
        out = C.build(XC.attach(U.attach(Data(book.t), []), rows), [Cond()])
        cell = next(r for r in out["rows"] if r["id"] == sid)["cells"].get(HW)
        return cell and cell["st"][cell["by"][0]]["vs"][out["bases"].index(BASE)]
    rows = [line(1, HW, book.major, [ONLY, OURS])]
    assert code([], ONLY) is None and code(rows, ONLY) == "c" and code(rows, OURS) is None
    none, ok = {"kind": "none", "waiting": False, "covered": True}, {"kind": "ok", "pend": False, "val": 1.0, "wait": 0, "red": [], "limit": None}
    assert C.verdict(none, ok) == "c" and C.verdict({**none, "waiting": True}, ok) == "q" and C.verdict({**none, "unloaded": True}, ok) == "r"
    assert C.verdict(none, {"kind": "none", "waiting": False}) == "" and "c" not in W.REVIEW_CODES
    o = {"p": "o", "pend": False, "wait": 0, "red": []}
    assert L.terms({"p": "c"}, o) == "c" and L.terms({"p": "r"}, o) == "r" and L.terms({"p": "w"}, o) == "q" and L.terms({"p": "n"}, o) == "n"
    # 함께 보장하는 경쟁사가 하나라도 있으면 우체국 단독 보유(uniq)로 적지 않는다. 검수 대기로 뺀 수(skip)에도 세지 않는다
    got = {p: L._insights({"E": {"S": o}, "A": {"S": {"p": "n"}}, "B": {"S": {"p": p}}}, ["E", "A", "B"], ["S"]) for p in "ncr"}
    assert [(got[p]["uniq"], got[p]["skip"]["uniq"]) for p in "ncr"] == [(["S"], 0), ([], 0), ([], 1)]
    js = (ROOT / "src" / "postlife" / "site" / "assets" / "app.js").read_text(encoding="utf-8")
    assert "c: ['plain', '', '다른 담보의 급부가 함께 보장']" in js and js.count("code === 'c'") == 1 and "h: 0, c: 0" in js


# ---------- 저장소의 목록과 실제 자료 ----------
def rows_in(folder, tab):
    return [json.loads(x) for x in (folder / f"{tab}.jsonl").read_text(encoding="utf-8").splitlines() if x]


real = pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="주간 마감 자료가 없음")


@real
def test_seed_list_follows_the_format():
    assert XC.EXTRA_PATH == SEED / "급부_함께보장담보.jsonl" and XC.EXTRA_PATH.exists()
    tables = [rows_in(SNAPSHOT, t) for t in ("sys_상품종형", "sys_특약", "sys_급부", "hum_담보매핑")]
    assert XC.check(XC.read_rows(), *tables, rows_in(SEED, "hum_표준담보사전")) == []


def test_check_catches_broken_rows():
    variants = [{"종형ID": "V", "기관코드": "HANWHALIFE", "비교역할구분": "정밀비교"}, {"종형ID": "G", "기관코드": "HANWHALIFE", "비교역할구분": "인수기준비교"}]
    riders = [{"특약ID": "T", "종형ID": "V"}]
    benefits, mapping = [{"급부ID": "B", "특약ID": "T", "원시급부명": "시험"}], [{"급부ID": "B", "확정표준담보ID": "S1"}]
    dictionary = [{"표준담보ID": "S1", "표준담보명": "하나"}, {"표준담보ID": "S2", "표준담보명": "둘"}]
    good = line(1, "V", "B", ["S2"], shown="S1", 표시담보="하나", 함께보장담보=["둘"])
    check = lambda rows, maps=mapping: XC.check(rows, variants, riders, benefits, maps, dictionary)  # noqa: E731
    assert check([good]) == [] and check([{**good, "표시담보ID": "S2", "표시담보": "둘", "함께보장담보ID": ["S1"], "함께보장담보": ["하나"]}], []) == []
    bad = [{"기관코드": "EPOST"}, {"종형ID": "G"}, {"종형ID": "없음"}, {"급부ID": "없음"}, {"원시급부명": "다름"}, {"표시담보ID": "S2", "표시담보": "둘"},
           {"함께보장담보ID": [], "함께보장담보": []}, {"함께보장담보ID": ["S1"], "함께보장담보": ["하나"]}, {"함께보장담보": ["하나"]}, {"근거": ""}, {"확인일": None}]
    assert all(check([{**good, **x}]) for x in bad) and check([{k: v for k, v in good.items() if k != "근거"}])
    assert len(check([good, good])) == 2


@real
def test_real_list_never_leaves_a_listed_coverage_as_only_ours():
    """실제 자료(모든 기관)에서 목록의 담보는 그 종형과의 비교에서 단독 보유로 나오지 않고, 목록만으로 우위나 열위가 생기지 않는다."""
    data = load(SNAPSHOT, "all")
    rel = load_relations(within=data.std)
    listed = 0
    for row in XC.read_rows():
        h = I.Holding(data, row["종형ID"])
        for sid in set(row["함께보장담보ID"]) & set(data.std):
            assert h.cover(rel, sid).held
            listed += sid not in h.has
            if sid not in h.has and rel.cover(sid, h.has).kind == NONE:
                assert h.cover(rel, sid).via and set(h.cover(rel, sid).via) <= set(data.std) and row["급부ID"] in h.cover_ids(rel, sid)
    assert listed
