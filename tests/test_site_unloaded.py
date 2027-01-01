"""적재하지 않은 급부의 목록(site/unloaded.py, data/seed/미적재_급부.jsonl)과, 그 목록으로 "우체국 단독 보유"를 검수 대기로 바꾸는 계산."""
import json
from pathlib import Path

import pytest

from postlife import ids
from postlife.site import amount_basis as AB
from postlife.site import compare as C
from postlife.site import console4 as C4
from postlife.site import insights as I
from postlife.site import lineup as L
from postlife.site import sales as SA
from postlife.site import same_benefit as SB
from postlife.site import unloaded as U
from postlife.site import weekly as W
from postlife.site.model import Cond, Data, load
from test_site_insights import BASE, HW, REL, SS, Book, std

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
SEED = ROOT / "data" / "seed"
RIDER = "시험갱신특약(갱신형)"


def item(no, vids, sids, rider=RIDER, benefit="시험보험금", bids=None, **more):
    return {"번호": f"UNL{no:04d}", "기관코드": "HANWHALIFE", "공시상품코드": None, "종형ID": list(vids), "특약명": rider, "급부명": benefit,
            "급부ID": bids or {}, "사유구분": "검토 대기", "출처": "시험", "추정표준담보ID": list(sids), "추정표준담보": [None] * len(sids),
            "추정구분": "일치" if len(sids) == 1 else "불일치", **more}


@pytest.fixture()
def book():
    b = Book()
    names = {"STD_HT_ONLY": "우리만", "STD_HT_TWO": "우리와 삼성", "STD_CA_NONE": "아무도 없음", "STD_CA_ONE": "삼성만", "STD_BR_WIDE": "넓은 뇌",
             "STD_BR_NARROW": "좁은 뇌", "STD_CM_WAIT": "매핑 대기"}
    major = {"CA": "암보장", "CM": "공통보장", "BR": "뇌혈관보장", "HT": "심장보장"}
    b.t["hum_표준담보사전"] = [std(s, major[s.split("_")[1]], n) for s, n in names.items()]
    b.ben(BASE, "STD_HT_ONLY")
    b.ben(BASE, "STD_HT_TWO"); b.ben(SS, "STD_HT_TWO")
    b.ben(SS, "STD_CA_ONE")
    b.ben(BASE, "STD_BR_NARROW")
    b.ben(BASE, "STD_CM_WAIT"); b.ben(HW, "STD_CM_WAIT", state="대기")
    return b


def run(book, rows):
    """목록을 붙여 시사점과 담보 비교 자료의 쌍판정, 칸, 영업 인사이트 포인트를 낸다."""
    data = U.attach(Data(book.t, {"snapshot_at": "2026-11-20T10:00:00+09:00"}), rows)
    A = I.analyze(data, REL)
    ctx = SA._Ctx(data, A, REL)
    base = A["기준"][0]
    kept, dropped = SA.insight_points(ctx, base)
    sales = {"자료시각": A["자료시각"], "기준종형": [{"종형ID": BASE}], "기준별": {BASE: {"맞붙는종형": [HW, SS], "단정주의": []}}}
    cover = C4.build_cover(data, sales, REL, A)["b"][BASE]
    return {"data": data, "base": base, "pairs": {s: dict(zip([HW, SS], v)) for s, v in cover["쌍판정"].items()},
            "cells": {r[0]: dict(zip(cover["cols"], r[1])) for r in cover["rows"]}, "cover": cover, "kept": kept, "dropped": dropped}


def text(vid):
    return {HW: "한화생명", SS: "삼성화재"}[vid] + " 간편가입325에 급부를 적재하지 않은 특약이 있어 보유 여부를 확인하지 못했습니다"


def strong(r, sid):
    return [x for x in r["kept"] if x["세부"] == "A1" and x["표준담보ID"] == sid]


def test_listed_benefit_turns_only_ours_into_pending(book):
    before = run(book, [])
    assert before["pairs"]["STD_HT_ONLY"] == {HW: ["상대에 없음", []], SS: ["상대에 없음", []]} and strong(before, "STD_HT_ONLY")
    after = run(book, [item(1, [HW], ["STD_HT_ONLY"])])
    # 그 종형의 비교 건만 검수 대기가 되고, 보유하지 않은 것이 확인된 삼성화재의 비교 건은 그대로다
    assert after["pairs"]["STD_HT_ONLY"] == {HW: ["검토 대기", [text(HW)]], SS: ["상대에 없음", []]}
    # 셀에는 목록의 행 수를 m 으로 적는다. 매핑 검수 대기가 아니므로 w 는 없다
    assert after["cells"]["STD_HT_ONLY"][HW] == {"m": 1} and after["cells"]["STD_HT_ONLY"][SS] == 0
    # 단독 보유 강점(A1)의 문장은 두 회사를 모두 적으므로 내지 않고, 뺀 포인트에 사유를 적는다
    assert not strong(after, "STD_HT_ONLY")
    gone = [x for x in after["dropped"] if x["표준담보ID"] == "STD_HT_ONLY"]
    assert [(x["세부"], x["비교종형ID"], x["사유"]) for x in gone] == [("A1", [HW], SA.PENDING_REASON_HEAD + I.UNLOADED_PEER)]
    assert not SA.forbidden_in(I.UNLOADED_TEXT + I.UNLOADED_PEER + I.UNLOADED_COUNT)
    # 다른 담보의 결과는 그대로다
    same = lambda r: {s: v for s, v in r["pairs"].items() if s != "STD_HT_ONLY"}  # noqa: E731
    assert same(before) == same(after) and before["cover"]["판정요약"] != after["cover"]["판정요약"]
    assert after["cover"]["판정기관코드"]["STD_HT_ONLY"] == {"검토 대기": ["HANWHALIFE"]}


def test_pair_is_pending_even_when_another_company_holds_it(book):
    r = run(book, [item(1, [HW], ["STD_HT_TWO"])])
    assert r["pairs"]["STD_HT_TWO"][HW] == ["검토 대기", [text(HW)]] and r["pairs"]["STD_HT_TWO"][SS][0] == "같음"


def rep_text(vid):
    return {HW: "한화생명", SS: "삼성화재"}[vid] + " 간편가입325에 이 담보로 추정되는 급부를 적재하지 않은 특약이 있어 대표 급부를 확정하지 못했습니다"


def test_held_coverage_with_another_listed_benefit_is_pending(book):
    """타사가 그 담보를 다른 급부로 가졌어도, 그 담보로 추정되는 적재하지 않은 급부가 있으면 대표 급부를 확정하지 못한 것이라 검수 대기다.
    보유는 바뀌지 않고, 우체국이 갖지 않은 담보(STD_CA_ONE)의 비교 결과와 셀도 그대로다."""
    before, after = run(book, []), run(book, [item(1, [SS], ["STD_HT_TWO", "STD_CA_ONE"])])
    assert before["pairs"]["STD_HT_TWO"][SS] == ["같음", []]
    assert after["pairs"]["STD_HT_TWO"] == {HW: before["pairs"]["STD_HT_TWO"][HW], SS: ["검토 대기", [rep_text(SS)]]}
    same = lambda r: {s: v for s, v in r["pairs"].items() if s != "STD_HT_TWO"}  # noqa: E731
    assert same(before) == same(after) and before["cells"] == after["cells"]                    # 확정 급부가 있는 셀에는 m 을 넣지 않는다
    assert after["cover"]["보유기관코드"] == before["cover"]["보유기관코드"]
    assert after["cover"]["판정기관코드"]["STD_HT_TWO"] == {"검토 대기": ["SAMSUNGFIRE"]}
    assert before["base"]["비교쌍"] == after["base"]["비교쌍"] and after["base"]["뺀비교쌍"] == before["base"]["뺀비교쌍"] + 1
    assert not SA.forbidden_in(I.UNFIXED_TEXT + I.PENDING_REP)


@pytest.mark.parametrize("ours, theirs, verdict", [
    ({"wait": 0}, {"wait": 90}, "나음"), ({"wait": 90}, {"wait": 0}, "못함"), ({"wait": 0}, {"wait": 0}, "같음"),
    ({"wait": 0, "red": (12, 0.5)}, {"wait": 90}, "엇갈림"), ({"red": (12, 0.5), "exc": "재해는 감액하지 않음"}, {}, "판정 보류"),
    ({"limit": "수술 1회당"}, {"limit": "연간 1회한"}, "지급 형태 다름")])
def test_every_verdict_of_a_held_pair_turns_into_pending(book, ours, theirs, verdict):
    """우위, 열위, 같음, 엇갈림, 판정 보류, 단순 비교 불가 모두에 적용하고, 우위와 열위 문장도 그 종형과는 내지 않는다."""
    book.t["hum_표준담보사전"].append(std("STD_HT_PAIR", "심장보장", "둘 다"))
    book.ben(BASE, "STD_HT_PAIR", **ours); book.ben(HW, "STD_HT_PAIR", **theirs)
    before, after = run(book, []), run(book, [item(1, [HW], ["STD_HT_PAIR"])])
    assert before["pairs"]["STD_HT_PAIR"][HW][0] == verdict
    assert after["pairs"]["STD_HT_PAIR"] == {HW: ["검토 대기", [rep_text(HW)]], SS: ["상대에 없음", []]}
    ranked = lambda r: [x["세부"] for x in r["kept"] if x["표준담보ID"] == "STD_HT_PAIR"]  # noqa: E731
    assert ranked(before) == {"나음": ["A2"], "못함": ["Q3"]}.get(verdict, []) and ranked(after) == []


def test_pending_reasons_are_kept_together_and_counted(book):
    """매핑 검수 대기 급부가 함께 있으면 두 사유를 모두 적는다. 보류 요약은 세 번째 사유를 그런 건이 있을 때만 센다."""
    book.ben(HW, "STD_HT_TWO"); book.ben(HW, "STD_HT_TWO", state="대기")
    rows = [item(1, [HW, SS], ["STD_HT_TWO"])]
    r = run(book, rows)
    assert r["pairs"]["STD_HT_TWO"][HW] == ["검토 대기", ["한화생명 간편가입325 매핑 검수 대기 1건", rep_text(HW)]]
    def summary(rows):
        data = U.attach(Data(book.t, {"snapshot_at": "2026-11-20T10:00:00+09:00"}), rows)
        return SA.pending_summary(data, BASE, I.analyze(data, REL), REL)
    before, after = summary([]), summary(rows)
    assert set(before["사유별"]) == set(SA.PENDING_KINDS) and after["사유별"] == {**before["사유별"], I.PENDING_REP: 2}
    assert {o: x["사유별"][I.PENDING_REP] for o, x in after["기관별"].items()} == {"HANWHALIFE": 1, "SAMSUNGFIRE": 1}


def test_same_benefit_with_another_renewal_keeps_the_verdict(book):
    """적재된 급부와 갱신만 다른 같은 급부이면 비교 결과를 바꾸지 않는다. 보장 범위를 나타내는 글이 다르면 다른 급부다."""
    book.t["hum_표준담보사전"].append(std("STD_HT_PAIR", "심장보장", "둘 다"))
    bids = {book.ben(BASE, "STD_HT_PAIR"), book.ben(HW, "STD_HT_PAIR")}
    for b in book.t["sys_급부"]:           # 양사 모두 종합병원 한정이다. 한쪽만 한정이면 보장 범위 한정 규칙(insights S1)으로 판정 보류가 된다
        if b["급부ID"] in bids:
            b["원시급부명"] = "암수술비(종합병원)"
    one = lambda rider, benefit: run(book, [item(1, [HW], ["STD_HT_PAIR"], rider=rider, benefit=benefit)])["pairs"]["STD_HT_PAIR"][HW]  # noqa: E731
    assert one("시험특약(갱신형)", "암수술비 (종합병원)(갱신형)") == ["같음", []]
    assert one("시험특약(갱신형)", "암수술비(상급종합병원)(갱신형)") == ["검토 대기", [rep_text(HW)]]
    assert one("시험특약(상급종합병원)(갱신형)", "암수술비(종합병원)") == ["검토 대기", [rep_text(HW)]]


def test_only_rows_guessed_as_the_same_coverage_count(book):
    """관련 담보로만 추정된 줄은 확정 급부가 있는 담보의 비교 결과를 바꾸지 않는다."""
    book.ben(HW, "STD_BR_NARROW")
    before, after = run(book, []), run(book, [item(1, [HW], ["STD_BR_WIDE"])])
    assert before["pairs"]["STD_BR_NARROW"][HW] == after["pairs"]["STD_BR_NARROW"][HW] == ["같음", []]


@pytest.mark.parametrize("a, b", [
    ("뇌혈관질환진단특약(갱신형) 무배당", "뇌혈관질환진단특약"), ("갱신형 암수술비(통합간편가입)", "암수술비 (통합간편가입)"),
    ("표적항암약물허가치료비(최초1회한)Ⅱ【갱신계약】", "표적항암약물허가치료비(최초1회한)Ⅱ"), ("진단비(갱신형_20년)", "진단비[갱신형_10년]"),
    ("소액암진단특약(간편N/갱신형)", "소액암진단특약(간편N)"), ("암수술비(1회한)(간편,갱신형)", "암수술비(1회한)(간편)"),
    ("(무)암진단특약(20년만기)", "암진단특약(세만기형)"), ("암주요치료비(비갱신형/갱신형)", "암주요치료비"), ("진단비(5년갱신형)", "진단비(최초계약)")])
def test_name_key_drops_only_renewal_and_contract_words(a, b):
    assert U.name_key(a) == U.name_key(b) != ""


@pytest.mark.parametrize("a, b", [
    ("암수술비(종합병원)", "암수술비(상급종합병원)"), ("비급여 암수술비", "암수술비"), ("암수술비(연간1회한)", "암수술비"),
    ("암진단비(유사암제외)", "암진단비(소액암 및 유사암제외)"), ("간경변증진단특약(갱신형)", "간경변증진단특약S"), ("진단비Ⅱ", "진단비"),
    ("입원특약(1일이상3일한도)", "입원특약"), ("갱신계약보장특약", "보장특약"), ("치료비(감액및면책기간미적용)", "치료비"),
    ("치료비(보장형계약·암)", "치료비(연장형계약·암)")])
def test_name_key_keeps_the_scope_of_coverage(a, b):
    assert U.name_key(a) != U.name_key(b)


def test_same_benefit_looks_at_the_rider_name_too():
    row = lambda rider, benefit: {"특약명": rider, "급부명": benefit}  # noqa: E731
    # 급부 이름이 같아도 병원급이 특약 이름에만 적혀 있으면 다른 급부다
    assert not U.same_benefit(row("암특정치료비(상급종합병원)(갱신형)", "1형(항암양성자방사선치료)"), "암특정치료비", "1형(항암양성자방사선치료)")
    # 급부 이름이 어느 한쪽의 특약 이름이면(특약 단위의 이름) 묶음 특약의 이름은 보지 않는다
    assert U.same_benefit(row("무배당 갱신형 특정치료비보장 특별약관", "갱신형 항암치료비"), "항암치료비", "항암치료비")
    assert U.same_benefit(row("검사지원비【갱신계약】", "검사지원비【갱신계약】"), "종합치료비Ⅰ【갱신계약】", "검사지원비")
    # 급부 이름을 모르면 특약 이름만 본다
    assert U.same_benefit(row("암진단특약(갱신형)", None), "암진단특약", "암진단보험금") and not U.same_benefit(row("암진단특약", None), "암수술특약", "암진단특약")


def test_amounts_are_not_compared_without_a_fixed_representative(book):
    """대표 급부를 확정하지 못한 담보는 보장금액 비교 두 가지 모두에서 그 타사의 금액과 방향을 내지 않고 사유를 적는다(2026-12-29 권고로 정함,
    실무자 미확인). 다른 타사와의 비교는 그대로다. 매핑 검수 대기 급부가 함께 있으면 그 글은 알림에 남는다."""
    sid, why = "STD_HT_TWO", "적재하지 않은 급부가 있어 대표 급부 미확정"
    book.ben(HW, sid)
    before, after = run(book, []), run(book, [item(1, [SS], [sid])])
    x, y = (r["cover"]["가입금액기준보장"][sid] for r in (before, after))
    cols = after["cover"]["cols"]
    hw, ss = cols.index(HW), cols.index(SS)
    assert x["비교"][ss - 1]["방향"] == AB.DIR_SAME and x["비교"][ss - 1]["배수"] == 1.0
    assert y["비교"][ss - 1] == {"배수": None, "방향": None, "사유": why, "구조다름": False, "알림": []}
    assert y["비교"][hw - 1] == x["비교"][hw - 1]
    assert "삼성화재 1," in x["문장"] and "삼성화재 1," not in y["문장"]
    assert y["문장"].endswith(f"삼성화재는 {why}이라 계산하지 않았습니다.")
    data = U.attach(Data(book.t), [item(1, [SS], [sid])])
    for calc, amounts in ((AB, ("지급액", "기준지급", "1일당", "가능지급액")), (SB, ("필요", "가입", "지급액"))):
        cell = calc.compute(data, I.Holding(data, SS), sid, Cond())
        assert not cell["계산"] and cell["사유"] == [why] and all(cell[k] is None for k in amounts)
        assert calc.compute(data, I.Holding(data, HW), sid, Cond())["계산"]
    assert not any(w in y["문장"] for w in SA.FORBIDDEN)
    book.ben(SS, sid, state="대기")
    data = U.attach(Data(book.t), [item(1, [SS], [sid])])
    cell = AB.compute(data, I.Holding(data, SS), sid, Cond())
    assert cell["사유"] == [why] and cell["알림"] == [f"{I.PENDING_MAPPING} 1건"]


def test_both_missing_and_gap_count(book):
    """우체국도 갖지 않은 담보: 그 종형과의 비교 건은 양사 미보유 그대로이고 셀에만 목록의 행 수를 적는다. 삼성화재만 가졌고 한화생명이 목록에 있으면 둘 이상이
    가졌는지 알 수 없어 빈자리를 뺀 것으로 센다. 비교하는 종형 어디에도 급부가 없는 담보(STD_CA_NONE)는 표에 더하지 않는다."""
    before = run(book, [])
    assert before["pairs"]["STD_CA_ONE"] == {HW: None, SS: ["우체국에 없음", []]} and not before["base"]["뺀수"][I.GAP]
    r = run(book, [item(1, [HW], ["STD_CA_ONE"]), item(2, [HW], ["STD_CA_NONE"], benefit="다른보험금")])
    assert r["pairs"] == before["pairs"] and r["cells"]["STD_CA_ONE"][HW] == {"m": 1}
    assert r["cover"]["판정요약"] == before["cover"]["판정요약"] and r["cover"]["판정기관코드"] == before["cover"]["판정기관코드"]
    assert [x["사유"] for x in r["base"]["뺀시사점"] if x["표준담보ID"] == "STD_CA_ONE"] == [[I.UNLOADED_COUNT]]
    assert "STD_CA_NONE" not in r["pairs"] and set(r["pairs"]) == set(before["pairs"])


def test_wider_coverage_in_the_list_also_holds_the_narrow_one(book):
    """목록의 급부가 그 담보를 포함하는 넓은 담보로 추정되면 좁은 담보도 갖지 않았다고 단정하지 않는다."""
    r = run(book, [item(1, [HW], ["STD_BR_WIDE"])])
    assert r["pairs"]["STD_BR_NARROW"] == {HW: ["검토 대기", [text(HW)]], SS: ["상대에 없음", []]}
    assert not strong(r, "STD_BR_NARROW") and "STD_BR_WIDE" not in r["pairs"]
    assert r["cells"]["STD_BR_NARROW"][HW] == 0            # 그 담보로 추정된 행은 없으므로 셀에는 적지 않는다


def test_mapping_waiting_and_unloaded_reasons_are_told_apart(book):
    r = run(book, [item(1, [HW], ["STD_CM_WAIT"])])
    assert r["pairs"]["STD_CM_WAIT"][HW] == ["검토 대기", ["한화생명 간편가입325 매핑 검수 대기 1건", text(HW)]]
    assert (r["cells"]["STD_CM_WAIT"][HW]["w"], r["cells"]["STD_CM_WAIT"][HW]["m"]) == (1, 1)      # w 에 더하지 않는다


def test_cell_counts_the_rows_and_keeps_the_related_coverage(book):
    """한 담보에 목록의 행이 둘이면 m 은 2다. 관련 담보로 보장하는 셀은 c 를 그대로 두고 m 을 더한다."""
    book.ben(HW, "STD_BR_WIDE")
    before = run(book, [])
    assert before["pairs"]["STD_BR_NARROW"][HW] == ["관계 담보로 덮음", []]
    r = run(book, [item(1, [HW], ["STD_BR_NARROW"]), item(2, [HW], ["STD_BR_NARROW"], benefit="다른보험금")])
    assert r["cells"]["STD_BR_NARROW"][HW] == {**before["cells"]["STD_BR_NARROW"][HW], "m": 2}
    assert r["pairs"]["STD_BR_NARROW"][HW] == ["검토 대기", [text(HW)]]


def test_both_candidates_of_a_split_opinion_are_pending(book):
    r = run(book, [item(1, [HW, SS], ["STD_HT_ONLY", "STD_BR_NARROW"])])
    for sid in ("STD_HT_ONLY", "STD_BR_NARROW"):
        assert r["pairs"][sid] == {HW: ["검토 대기", [text(HW)]], SS: ["검토 대기", [text(SS)]]}


def loaded_rider(book, rider=RIDER, benefit="시험보험금", state="대상외", sid=None):
    """목록의 급부를 적재한다. 매핑은 대상외라 보유 담보는 늘지 않는다."""
    tid = ids.rider_id(HW, rider)
    book.t["sys_특약"].append({**book.t["sys_특약"][0], "특약ID": tid, "종형ID": HW, "원시특약명": rider})
    bid = ids.benefit_id(tid, benefit)
    book.t["sys_급부"].append({**book.t["sys_급부"][0], "급부ID": bid, "특약ID": tid, "원시급부명": benefit})
    book.t["hum_담보매핑"].append({**book.t["hum_담보매핑"][0], "급부ID": bid, "검토상태": state, "추천표준담보ID": sid, "확정표준담보ID": sid})
    return bid


@pytest.mark.parametrize("known", [True, False])
@pytest.mark.parametrize("benefit", ["시험보험금", None])
def test_loaded_benefit_turns_the_row_off(book, known, benefit):
    bid = ids.benefit_id(ids.rider_id(HW, RIDER), "시험보험금")
    rows = [item(1, [HW], ["STD_HT_ONLY"], benefit=benefit, bids={HW: bid} if known else None)]
    assert run(book, rows)["pairs"]["STD_HT_ONLY"][HW][0] == "검토 대기"
    assert loaded_rider(book) == bid
    r = run(book, rows)
    assert r["pairs"]["STD_HT_ONLY"] == {HW: ["상대에 없음", []], SS: ["상대에 없음", []]} and strong(r, "STD_HT_ONLY")


def test_loaded_is_judged_by_id_first_then_by_names(book):
    loaded_rider(book, benefit="시험보험금(암)")
    data = Data(book.t)
    tid = ids.rider_id(HW, RIDER)
    # 급부ID 를 알면 이름이 비슷한 다른 급부가 적재돼 있어도 적재된 것으로 보지 않는다
    assert not U.loaded(data, item(1, [HW], [], bids={HW: ids.benefit_id(tid, "시험보험금(유사암)")}), HW)
    # 모르면 "급부명(대상)" 꼴까지 같은 급부로 본다. 다른 이름과 다른 종형은 아니다
    assert U.loaded(data, item(1, [HW], []), HW) and U.loaded(data, item(1, [HW], [], rider="시험 갱신특약(갱신형)"), HW)
    assert not U.loaded(data, item(1, [HW], [], benefit="시험"), HW) and not U.loaded(data, item(1, [SS], []), SS)


def test_home_variants_and_unknown_coverages_are_ignored(book):
    data = U.attach(Data(book.t), [item(1, [BASE, HW, "없는종형"], ["STD_CA_ONE", "STD_NOT_IN_DICTIONARY"])])
    assert U.of(data, BASE) == {} and set(U.of(data, HW)) == {"STD_CA_ONE"} and U.of(data, "없는종형") == {}
    h = I.Holding(data, HW)
    assert "STD_CA_ONE" not in h.has | h.possible and "STD_CA_ONE" in h.maybe


def test_first_version_table_and_grade_lineup_use_the_list(book):
    """초기 버전 화면의 비교표(compare.build)는 우체국이 가진 담보만 빈자리(n) 대신 r 로 낸다. 매핑 검토 대기(q)로 적지 않는다. 우체국도 갖지
    않은 담보는 칸을 더하지 않는다. 담보를 덮는 넓은 담보로 추정된 급부도 담보 비교 표와 같게 본다."""
    def code(rows, sid):
        out = C.build(U.attach(Data(book.t), rows), [Cond()])
        row = next(r for r in out["rows"] if r["id"] == sid)
        cell = row["cells"].get(HW)
        return cell and (cell["wait"], cell["st"][cell["by"][0]]["vs"][out["bases"].index(BASE)])
    assert code([], "STD_HT_ONLY") is None and code([item(1, [HW], ["STD_HT_ONLY"])], "STD_HT_ONLY") == ([], "r")
    assert code([item(1, [HW], ["STD_CA_ONE"])], "STD_CA_ONE") is None
    # 이 자료의 담보 관계(REL)를 쓰게 한다(저장소의 관계 자료에는 이 담보가 없다)
    data = U.attach(Data(book.t), [item(1, [HW], ["STD_BR_WIDE"])])
    data.__dict__[U._RELATIONS] = REL
    out = C.build(data, [Cond()])
    row = next(r for r in out["rows"] if r["id"] == "STD_BR_NARROW")
    assert row["cells"][HW]["st"][0]["vs"][out["bases"].index(BASE)] == "r"
    none = {"kind": "none", "waiting": False, "unloaded": True}
    ok = {"kind": "ok", "pend": False, "val": 1.0, "wait": 0, "red": [], "limit": None}
    assert C.verdict(none, ok) == "r" and C.verdict({**none, "waiting": True}, ok) == "q"
    assert C.verdict(none, {"kind": "unavail"}) == "r" and C.verdict(none, {"kind": "none", "waiting": False}) == ""


def test_first_version_table_marks_an_unfixed_representative(book):
    """초기 버전 화면의 비교표와 주간 변동은 대표 급부를 확정하지 못한 칸을 h 로 낸다. 우체국이 갖지 않은 담보는 o 그대로다."""
    def code(rows, sid):
        out = C.build(U.attach(Data(book.t), rows), [Cond()])
        cell = next(r for r in out["rows"] if r["id"] == sid)["cells"][SS]
        return cell["st"][cell["by"][0]]["vs"][out["bases"].index(BASE)]
    rows = [item(1, [SS], ["STD_HT_TWO", "STD_CA_ONE"])]
    assert code([], "STD_HT_TWO")[0] == "s" and code(rows, "STD_HT_TWO") == "h" and code(rows, "STD_CA_ONE") == code([], "STD_CA_ONE") == "o"
    ok = {"kind": "ok", "pend": True, "val": None, "wait": 0, "red": [], "limit": None}
    assert C.verdict({**ok, "unfixed": True}, ok) == "h" and C.verdict({**ok, "unfixed": True}, {"kind": "unavail"}) == "v"
    assert C.verdict(ok, {**ok, "unfixed": True}) == "p"
    assert L.terms({"p": "o", "pend": False, "wait": 0, "red": [], "unfixed": True}, {"p": "o", "pend": False, "wait": 0, "red": []}) == "h"


def test_first_version_screen_has_words_for_the_code():
    """초기 버전 화면은 r 을 매핑 검토 대기와 다른 글로 적는다. r 에는 미확인 조합(unconfirmed.py)도 들어 그 까닭을 함께 적는다."""
    js = (ROOT / "src" / "postlife" / "site" / "assets" / "app.js").read_text(encoding="utf-8")
    assert "r: ['p', '!', '적재하지 않은 급부나 약관 미확보 등으로 보유 여부 미확인']" in js and "has('pqrhcxuv')" in js
    assert "h: ['p', '!', '적재하지 않은 급부가 있어 대표 급부 미확정']" in js and js.count("code === 'h'") == 1
    assert {"r", "h"} <= W.REVIEW_CODES


# ---------- 저장소의 목록과 실제 자료 ----------
def snapshot_rows(tab):
    return [json.loads(x) for x in (SNAPSHOT / f"{tab}.jsonl").read_text(encoding="utf-8").splitlines() if x]


def test_seed_list_follows_the_format():
    assert U.UNLOADED_PATH == SEED / "미적재_급부.jsonl" and U.UNLOADED_PATH.exists()
    dictionary = [json.loads(x) for x in (SEED / "hum_표준담보사전.jsonl").read_text(encoding="utf-8").splitlines() if x]
    assert U.check(U.read_rows(), snapshot_rows("sys_상품종형"), dictionary) == []


def test_check_catches_broken_rows():
    variants = [{"종형ID": "A_1_x", "기관코드": "A", "공시상품코드": "1", "비교역할구분": "정밀비교"},
                {"종형ID": "A_1_y", "기관코드": "A", "공시상품코드": "1", "비교역할구분": "인수기준비교"}]
    dictionary = [{"표준담보ID": "S1", "표준담보명": "하나"}, {"표준담보ID": "S2", "표준담보명": "둘"}]
    good = {**item(1, ["A_1_x"], ["S1"]), "기관코드": "A", "공시상품코드": "1", "추정표준담보": ["하나"], "급부ID": {"A_1_x": "A_1_x_T1_B1"}}
    assert U.check([good], variants, dictionary) == []
    # 한 급부가 여러 담보를 보장하면 두 의견이 같아도 추정 담보가 여럿이다
    assert U.check([{**good, "추정표준담보ID": ["S1", "S2"], "추정표준담보": ["하나", "둘"]}], variants, dictionary) == []
    bad = [{**good, "종형ID": ["A_1_y"], "급부ID": {}}, {**good, "종형ID": ["A_2_z"], "급부ID": {}}, {**good, "기관코드": "EPOST"},
           {**good, "급부ID": {"A_1_x": "B_T1"}}, {**good, "추정표준담보": ["둘"]}, {**good, "추정표준담보ID": [], "추정표준담보": []},
           {**good, "추정표준담보ID": ["S1", "S1"], "추정표준담보": ["하나", "하나"]}, {**good, "추정구분": "모름"}, {**good, "사유구분": "모름"}, {k: v for k, v in good.items() if k != "출처"}]
    assert all(U.check([x], variants, dictionary) for x in bad)
    assert "번호가 2번" in U.check([good, good], variants, dictionary)[0]


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="주간 마감 자료가 없음")
def test_real_snapshot_listed_variant_is_never_shown_as_only_ours():
    """실제 자료(모든 기관)에서 메트라이프생명 간편가입 종형에 목록을 붙이면 쌍판정, 칸, 강점 포인트가 함께 바뀐다. 목록이 비면 그대로다.
    담보는 그 종형에 아직 적재하지 않은 요양병원 암입원 급부의 것이다(뇌혈관질환 진단 급부는 2026-12-30 에 적재됐다)."""
    vid, plain = "METLIFE_857_00c863", U.attach(load(SNAPSHOT, "all"), [])
    if vid not in plain.variants:
        pytest.skip("메트라이프생명이 없는 자료")
    sid = next(s for s, r in plain.std.items() if r["표준담보명"] == "암 요양병원 입원일당")
    row = {**item(1, [vid], [sid], rider="무배당 간편요양병원암입원특약(시험)"), "기관코드": "METLIFE"}
    if sid in I.Holding(plain, vid).has:
        pytest.skip("그 급부를 적재한 자료")
    base = next(b for b in I.base_variants(plain)[1] if vid in C.peers(plain, b, I.base_variants(plain)[0])
                and sid in I.Holding(plain, b).has)
    got = {}
    for name, rows in (("전", []), ("후", [row])):
        data = U.attach(plain, rows)
        A = I.analyze(data, base_ids=[base])
        peers = [p["종형ID"] for p in A["기준"][0]["맞붙는종형"]]
        S = {"자료시각": A["자료시각"], "기준종형": [{"종형ID": base}], "기준별": {base: {"맞붙는종형": peers, "단정주의": []}}}
        cover = C4.build_cover(data, S, I.load_relations(within=data.std), A)["b"][base]
        got[name] = cover["쌍판정"], cover["판정상대수"][sid]
        got[name + "칸"] = next(r[1][1 + peers.index(vid)] for r in cover["rows"] if r[0] == sid)
    k = peers.index(vid)
    assert got["전"][0][sid][k] == ["상대에 없음", []] and got["전칸"] == 0
    assert got["후"][0][sid][k] == ["검토 대기", [I.unloaded_text(plain, vid)]] and got["후칸"] == {"m": 1}
    assert got["후"][1].get("검토 대기", 0) == got["전"][1].get("검토 대기", 0) + 1
    changed = {(s, i) for s, v in got["전"][0].items() for i, x in enumerate(v) if x != got["후"][0][s][i]}
    assert (sid, k) in changed and {i for _, i in changed} == {k}


# 전용 특약을 적재하지 않아 범위가 좁은 급부가 대표로 뽑힌 담보(2026-12-29 원문 대조에서 확인된 네 가지): (종형, 담보, 전용 특약의 목록 번호)
CONFIRMED = [("TONGYANG_DYBOJANG_ff3338", "STD_CA_SURG_ROBOT", {"UNL0037", "UNL0038"}),
             ("TONGYANG_DYBOJANG_ff3338", "STD_CA_TX_HORMONE", {"UNL0064"}),
             ("MIRAEASSET_A3781_51f896", "STD_CA_SURG_ROBOT", {"UNL0899", "UNL0900"}),
             ("HANWHAFIRE_HWTHE3N5SE_c7a4cc", "STD_CA_SURG_ROBOT", {"UNL0146", "UNL0147"})]


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="주간 마감 자료가 없음")
def test_real_list_holds_the_confirmed_wrong_verdicts():
    """원문 대조에서 틀린 열위로 확인된 담보는 목록의 전용 특약 때문에 검수 대기 사유가 있다. 그 특약을 적재하면 목록의 줄이 효력을 잃어 풀린다."""
    data = load(SNAPSHOT, "all")
    for vid, sid, want in CONFIRMED:
        if vid not in data.variants:
            pytest.skip("그 종형이 없는 자료")
        rows = [r for r in U.rows_of(data) if r["번호"] in want]
        if any(U.loaded(data, r, vid) for r in rows):
            continue
        h = I.Holding(data, vid)
        assert want <= {r["번호"] for r in h.unfixed[sid]} and I.unfixed_text(data, vid) in h.blockers(sid)
        # 범위가 좁은 급부의 금액으로 보장금액을 비교하지도 않는다(동양생명 100만 원, 미래에셋생명 150만 원으로 당사가 많음이 나왔던 담보)
        for calc in (AB, SB):
            cell = calc.compute(data, h, sid, Cond())
            assert not cell["계산"] and cell["사유"] == [SB.REASON_UNFIXED] and cell["지급액"] is None


def test_real_list_holds_benefits_missing_from_the_summary():
    """약관에만 있고 상품요약서에 빠진 급부(미래에셋생명 암통합케어특약의 암 재활치료비)는 급부ID 없이 넣고 사유구분을 따로
    적는다. 적재하기 전에는 그 담보의 적재하지 않은 급부로 효력이 있다. 그 급부 2행은 2026-12-31 에 적재해 목록에서 뺐으므로 지금은 이
    사유구분의 줄이 없다."""
    rows = [r for r in U.read_rows() if r["사유구분"] == U.NOT_IN_SUMMARY]
    assert {(r["기관코드"], tuple(r["추정표준담보ID"]), not r["급부ID"]) for r in rows} == set()
    if not (SNAPSHOT / "sys_급부.jsonl").exists():
        pytest.skip("주간 마감 자료가 없음")
    data = load(SNAPSHOT, "all")
    for r in rows:
        (vid,) = r["종형ID"]
        if not U.loaded(data, r, vid) and "STD_CA_TX_REHAB" not in I.Holding(data, vid).has:
            assert r in I.Holding(data, vid).unloaded["STD_CA_TX_REHAB"]


@pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="주간 마감 자료가 없음")
def test_lineup_uses_the_list():
    """간편 세 등급 자료(d.json)는 우체국이 가진 담보만 없음(n)이 아니라 r 로 적는다. 매핑 검수 대기(w)와 구분한다."""
    plain = U.attach(load(SNAPSHOT), [])
    plain.tables["sys_가입조건"] = []          # 나이 구간을 하나로 줄여 계산 시간을 줄인다
    D = L.export(plain)
    key = next(iter(D["conds"]))
    pres = D["payloads"][D["conds"][key]]["pres"]
    home = next(v for v in pres if v.startswith("EPOST"))
    # 가입조건을 비워 급부가 있는 담보는 모두 u(이 나이에 가입할 수 없음)다. 급부가 없는 담보는 n 이다
    spots = lambda v, mine: [i for i, x in enumerate(pres[v]) if x == "n" and pres[home][i] in mine]  # noqa: E731
    vid = next(v for v in pres if v != home and spots(v, "ou") and spots(v, "n"))
    ours, neither = spots(vid, "ou")[0], spots(vid, "n")[0]
    row = {**item(1, [vid], [D["stds"][ours], D["stds"][neither]]), "기관코드": plain.variants[vid]["기관코드"]}
    after = L.export(U.attach(plain, [row]))
    got = after["payloads"][after["conds"][key]]["pres"]
    assert (got[vid][ours], got[vid][neither]) == ("r", "n")
    assert L.terms({"p": "r"}, {"p": "o"}) == "r" and L.terms({"p": "w"}, {"p": "o"}) == "q"
