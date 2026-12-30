"""타사가 담보를 보장하는지 확인하지 못한 조합의 목록(site/unconfirmed.py, data/seed/미확인_보장담보.jsonl)과, 그 목록으로 "우체국 단독 보유"를
검수 대기로 바꾸는 계산. 두 대표 급부의 보장 범위 한정이 다를 때 검수 대기인 비교 건에서도 보장금액을 비교하지 않는 규칙도 여기서 확인한다."""
import json
from pathlib import Path

import pytest

from postlife.site import compare as C
from postlife.site import console4 as C4
from postlife.site import extra_cover as XC
from postlife.site import insights as I
from postlife.site import lineup as L
from postlife.site import same_benefit as SB
from postlife.site import unconfirmed as UC
from postlife.site import unloaded as U
from postlife.site.model import Cond, Data, load
from postlife.site.relations import NONE, load_relations
from test_site_extra_cover import NARROW, ONLY, OURS, WIDE, book, line, run, strong  # noqa: F401
from test_site_insights import BASE, HW, REL, SS
from test_site_unloaded import item, text

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
SEED = ROOT / "data" / "seed"
NO_TABLE_TEXT = "한화생명 간편가입325의 분류표가 든 약관을 확보하지 못해 이 담보를 보장하는지 확인하지 못했습니다"
UNMAPPED_TEXT = "한화생명 간편가입325에서 이 담보를 보장하는 급부의 표준담보 매핑이 정해지지 않아 비교하지 않았습니다"


def pair(no, vid, sid, kind=UC.NO_TABLE, **more):
    return {"번호": f"UNC{no:03d}", "기관코드": "HANWHALIFE", "종형ID": vid, "표준담보ID": sid, "표준담보": None, "사유구분": kind, "사유": "시험", "근거": None,
            "확인일": "2026-12-30", **more}


@pytest.fixture()
def go(book, monkeypatch):  # noqa: F811
    """목록 셋(미확인, 함께 보장, 적재하지 않음)을 붙여 계산한다. run 이 자료를 새로 만들므로 미확인 목록은 읽는 함수를 바꿔 넣는다."""
    def inner(pairs, extra=(), unloaded=()):
        monkeypatch.setattr(UC, "read_rows", lambda *a: list(pairs))
        return run(book, list(extra), unloaded)
    return inner


@pytest.mark.parametrize("kind, why", [(UC.NO_TABLE, NO_TABLE_TEXT), (UC.UNMAPPED, UNMAPPED_TEXT)])
def test_listed_pair_turns_only_ours_into_pending(go, kind, why):
    before, after = go([]), go([pair(1, HW, ONLY, kind)])
    assert before["pairs"][ONLY] == {HW: ["상대에 없음", []], SS: ["상대에 없음", []]} and strong(before, ONLY)
    # 그 종형의 비교 건만 검수 대기가 되고 사유를 적는다. 셀은 그대로다(새 키를 만들지 않는다)
    assert after["pairs"][ONLY] == {HW: ["검토 대기", [why]], SS: ["상대에 없음", []]} and after["cells"] == before["cells"]
    assert {s: v for s, v in after["pairs"].items() if s != ONLY} == {s: v for s, v in before["pairs"].items() if s != ONLY}
    # 단독 보유 강점(A1)은 뺀 포인트로 옮기고 그 종형만 적는다
    assert not strong(after, ONLY)
    (gone,) = [x for x in after["dropped"] if x["표준담보ID"] == ONLY]
    assert gone["비교종형ID"] == [HW] and gone["사유"] == "검수 대기: " + I.UNSURE_PEER[kind]
    assert after["cover"]["판정기관코드"][ONLY] == {"검토 대기": ["HANWHALIFE"]} and after["cover"]["보유기관코드"][ONLY] == []


def test_a_confirmed_benefit_or_related_coverage_turns_the_pair_off(go, book):  # noqa: F811
    rows = [pair(1, HW, ONLY), pair(2, HW, NARROW)]
    # 함께 보장하는 담보의 목록이나 담보 관계로 보장이 확인되면 효력이 없다
    assert go(rows, [line(1, HW, book.major, [ONLY])])["pairs"][ONLY][HW] == ["관계 담보로 덮음", []]
    assert go(rows)["pairs"][NARROW][HW] == ["검토 대기", [NO_TABLE_TEXT]]
    book.ben(HW, WIDE)
    assert go(rows)["pairs"][NARROW][HW] == go([])["pairs"][NARROW][HW] == ["관계 담보로 덮음", []]
    book.ben(HW, ONLY)
    assert go(rows)["pairs"][ONLY][HW] == go([])["pairs"][ONLY][HW] == ["같음", []]


def test_other_pending_reasons(go, book):  # noqa: F811
    """적재하지 않은 급부가 있으면 그 사유만 적고, 매핑 검수 대기 급부가 있으면 그 사유에 더해 적는다."""
    r = go([pair(1, HW, ONLY)], unloaded=[item(1, [HW], [ONLY])])
    assert r["pairs"][ONLY][HW] == ["검토 대기", [text(HW)]] and r["cells"][ONLY][HW] == {"m": 1}
    r = go([pair(1, HW, ONLY), pair(2, SS, ONLY, UC.UNMAPPED)], unloaded=[item(1, [HW], [ONLY])])
    (gone,) = [x for x in r["base"]["뺀시사점"] if x["표준담보ID"] == ONLY]
    assert gone["비교종형ID"] == [HW, SS] and gone["사유"] == [I.UNLOADED_PEER, I.UNSURE_PEER[UC.UNMAPPED]]
    book.ben(HW, ONLY, state="대기")
    assert go([pair(1, HW, ONLY)])["pairs"][ONLY][HW] == ["검토 대기", ["한화생명 간편가입325 매핑 검수 대기 1건", NO_TABLE_TEXT]]


def test_home_variants_unknown_coverages_and_coverages_we_lack_do_not_change(go):
    before = go([])
    after = go([pair(1, BASE, OURS), pair(2, HW, OURS), pair(3, HW, "STD_NOT_IN_DICTIONARY"), pair(4, "없는종형", ONLY)])
    assert UC.of(after["data"], BASE) == {} and UC.of(after["data"], HW) == {OURS: UC.NO_TABLE} and UC.of(after["data"], "없는종형") == {}
    assert after["cover"] == before["cover"] and after["kept"] == before["kept"] and after["dropped"] == before["dropped"]


def test_first_version_table_and_grade_lineup_use_the_list(book):  # noqa: F811
    """초기 버전 화면의 비교표와 주간 변동, d.json 은 우체국이 가진 담보만 빈자리(n) 대신 r(보유 여부 미확인)로 낸다. 확인된 관련 담보가 먼저다."""
    def code(rows, sid, extra=()):
        data = UC.attach(XC.attach(U.attach(Data(book.t), []), extra), rows)
        data.__dict__[U._RELATIONS] = REL
        out = C.build(data, [Cond()])
        cell = next(r for r in out["rows"] if r["id"] == sid)["cells"].get(HW)
        return cell and cell["st"][cell["by"][0]]["vs"][out["bases"].index(BASE)]
    rows = [pair(1, HW, ONLY), pair(2, HW, OURS)]
    assert code([], ONLY) is None and code(rows, ONLY) == "r" and code(rows, OURS) is None
    assert code(rows, ONLY, [line(1, HW, book.major, [ONLY])]) == "c"
    got = L._insights({"E": {"S": {"p": "o"}}, "A": {"S": {"p": "r"}}}, ["E", "A"], ["S"])
    assert got["uniq"] == [] and got["skip"]["uniq"] == 1


def test_amounts_are_not_compared_when_scopes_differ_even_if_pending(book):  # noqa: F811
    """두 대표 급부의 보장 범위 한정이 다르면, 추출 검수 대기 때문에 비교 결과가 검수 대기로 먼저 정해진 비교 건도 금액과 방향을 내지 않는다
    (삼성화재 항암약물치료비. 2026-12-30 권고로 정함, 실무자 미확인)."""
    book.ben(BASE, OURS)
    theirs = next(b["급부ID"] for b in book.t["sys_급부"] if b["급부ID"].startswith(SS))

    def result(name, waiting):
        for b in book.t["sys_급부"]:
            if b["급부ID"] == theirs:
                b["원시급부명"] = name
        data = Data(book.t, {"snapshot_at": "2026-11-20T10:00:00+09:00"})
        data.pending_benefit = {theirs: {"감액"}} if waiting else {}
        A = I.analyze(data, REL)
        sales = {"자료시각": A["자료시각"], "기준종형": [{"종형ID": BASE}], "기준별": {BASE: {"맞붙는종형": [HW, SS], "단정주의": []}}}
        cv = C4.build_cover(data, sales, REL, A)
        b = cv["b"][BASE]
        cells = [cv[pool][b[key][OURS]["칸"][2]] for pool, key in (("가입금액기준보장칸", "가입금액기준보장"), ("같은보장금액칸", "같은보장금액"))]
        return b["쌍판정"][OURS][1][0], b["가입금액기준보장"][OURS]["비교"][1], [SB.REASON_SCOPE in c["사유"] for c in cells], cells
    for name in ("시험보험금", "비급여 시험보험금"):
        limited = name.startswith("비급여")
        for waiting, want in ((False, "판정 보류" if limited else "같음"), (True, "검토 대기")):
            verdict, amount, scoped, cells = result(name, waiting)
            assert verdict == want and scoped == [limited] * 2, (name, waiting)
            if limited:
                assert amount["방향"] is None and amount["사유"] == SB.REASON_SCOPE and not any(c["계산"] for c in cells)


# ---------- 저장소의 목록과 실제 자료 ----------
def rows_in(folder, tab):
    return [json.loads(x) for x in (folder / f"{tab}.jsonl").read_text(encoding="utf-8").splitlines() if x]


real = pytest.mark.skipif(not (SNAPSHOT / "sys_급부.jsonl").exists(), reason="주간 마감 자료가 없음")


@real
def test_seed_list_follows_the_format():
    assert UC.UNCONFIRMED_PATH == SEED / "미확인_보장담보.jsonl" and UC.UNCONFIRMED_PATH.exists()
    assert UC.check(UC.read_rows(), rows_in(SNAPSHOT, "sys_상품종형"), rows_in(SEED, "hum_표준담보사전")) == []


def test_check_catches_broken_rows():
    variants = [{"종형ID": "V", "기관코드": "HANWHALIFE", "비교역할구분": "정밀비교"}, {"종형ID": "G", "기관코드": "HANWHALIFE", "비교역할구분": "인수기준비교"}]
    dictionary = [{"표준담보ID": "S1", "표준담보명": "하나"}]
    good = pair(1, "V", "S1", 표준담보="하나")
    assert UC.check([good], variants, dictionary) == []
    bad = [{"기관코드": "EPOST"}, {"종형ID": "G"}, {"종형ID": "없음"}, {"표준담보ID": "S2"}, {"표준담보": "둘"}, {"사유구분": "모름"}, {"사유": ""}, {"확인일": None}]
    assert all(UC.check([{**good, **x}], variants, dictionary) for x in bad)
    assert UC.check([{k: v for k, v in good.items() if k != "근거"}], variants, dictionary) and len(UC.check([good, good], variants, dictionary)) == 2


@real
def test_real_list_is_in_effect_and_never_overlaps_a_confirmed_cover():
    """실제 자료(모든 기관)에서 목록의 조합은 확정 급부나 관련 담보가 없는 조합이다. 확인이 끝나 다른 목록이나 매핑으로 옮긴 줄은 지운다."""
    data = load(SNAPSHOT, "all")
    rel = load_relations(within=data.std)
    rows = UC.read_rows()
    for row in rows:
        h, sid = I.Holding(data, row["종형ID"]), row["표준담보ID"]
        assert sid not in h.has and h.cover(rel, sid).kind == NONE and sid not in h.unloaded, row["번호"]
        assert I.unsure_kind(rel, h, sid) == row["사유구분"]
    assert rows
