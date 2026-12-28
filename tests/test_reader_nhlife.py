"""NH농협생명 추출 단위의 면책 날수 근거, 갱신 여부, 읽을 종(nhlife.py, reader_rows.py)과 교차 검증, 적재 스크립트의 연결.

특약과 담보 이름, 문구, 금액은 지어낸 것이다. "계약일부터 그 날을 포함하여 N일이 지난 날의 다음날"처럼 규칙이 찾는 짧은 어구만 원문과 같다.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import load_reader_product as L  # noqa: E402
import split_pieces as S  # noqa: E402
from postlife.extract import blocks as B  # noqa: E402
from postlife.extract import nhlife as N  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402

NH = B.NHLIFE
FROM = "계약일부터 그 날을 포함하여"
BOTH = "가나진단특약(갱신형,비갱신형,무배당)_W"
WAIT_NOTE = (f"주) 1. 이 특약의 ‘가나보장개시일’은 {FROM} 77일이 지난 날의 다음 날로 봅니다. 다만, 되살린 계약의 ‘가나보장개시일’은 "
             "되살린 날부터 그 날을 포함하여 30일이 지난 날의 다음 날로 봅니다.\n"
             f"2. 이 특약에서 ‘다라병 보장개시일’이란 {FROM} 1년이 지난 날의 다음 날로 봅니다.")
CUT = "100만원 (다만, 가나 뒤 ‘1년이 지난 계약해당일 전일’ 이전이면 50% 적용)"
AMOUNT = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "금액", "기준가입금액만원": 100, "지급액만원": 100}
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]


def piece(reason="가나로 진단된 때", amount="100만원", notes=(), title=BOTH, segment="", index=1, name="가나자금", only=""):
    c = RR.CoverView(RR.number(index, 1), name, reason, amount, 1, only)
    return RR.PieceView(index, title, (), "선택특약", segment, 1, 1, (c,), ("(기준 : 특약가입금액 100만원)", *notes))


def checks(p, layout=NH, **values):
    [p] = N.with_starts([p], layout)
    problems, marks = RR.machine_checks(p.covers[0], {**AMOUNT, **values}, p)
    return problems + marks


# ---------------------------------------------------------------------------
# 면책 날수: 풀이 문단이 정한 이름과 날수
# ---------------------------------------------------------------------------

def test_starts_are_read_from_the_sentences_that_count_from_the_contract_date():
    assert N.defined_starts([WAIT_NOTE]) == (("가나보장개시일", 77), ("다라병 보장개시일", 365))
    first = f"‘마바보장개시일’은 최초계약의 경우 {FROM} 11일이 지난 날의 다음 날로 보고, 이어 가는 계약은 이어 간 날로 봅니다."
    assert N.defined_starts([first]) == (("마바보장개시일", 11),)
    for text in ("‘가나보장개시일’은 되살린 날부터 그 날을 포함하여 77일이 지난 날의 다음 날로 봅니다.",
                 "가나의 보장개시일은 계약일로 합니다.",
                 f"이 특약의 보장개시일은 {FROM} 77일이 지난 날의 다음 날로 봅니다.",
                 "가나 뒤 ‘1년이 지난 계약해당일 전일’ 이전이면 50% 적용",
                 "\n".join(f"‘가나보장개시일’은 {FROM} {n}일이 지난 날의 다음 날로 봅니다." for n in (77, 30))):
        assert N.defined_starts([text]) == (), text


def test_only_this_layout_attaches_the_starts():
    p = piece(notes=[WAIT_NOTE])
    assert N.with_starts([p], B.KYOBO) == N.with_starts([p], None) == N.with_starts([p], replace(NH, note_starts=False)) == [p]
    [got] = N.with_starts([p], NH)
    assert got.starts and RR.cover_fingerprint(got, got.covers[0]) == RR.cover_fingerprint(p, p.covers[0])


def test_the_waiting_days_must_be_those_of_the_named_start():
    p = piece("‘가나보장개시일’ 이후에 가나로 진단된 때", CUT, [WAIT_NOTE])
    good = {"감액": HALF, "면책일수": 77, "보장개시일": "가나보장개시일"}
    assert checks(p, **good) == []
    for bad in ({"면책일수": 365}, {"면책일수": 30}, {"면책일수": 365, "보장개시일": "다라병 보장개시일"},
                {"보장개시일": "보장개시일"}, {"보장개시일": "사아보장개시일"}, {"면책일수": 0, "보장개시일": ""}):
        assert checks(p, **{**good, **bad}), bad
    # 스위치를 끄면 감액 조건의 "1년이 지난"을 면책 날수로 받는다
    assert checks(p, replace(NH, note_starts=False), **{**good, "면책일수": 365}) == []


def test_the_days_of_another_target_are_not_taken_for_a_cover_that_does_not_name_the_start():
    """한 특약의 두 세부보장 가운데 하나만 면책이 있는 특약. 풀이 문단은 특약 전체에 붙어 있다."""
    p = piece("보장개시일 이후에 마바로 진단된 때", notes=[WAIT_NOTE])
    assert checks(p) == []
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") == ["낱말없음: 보장개시일"]
    # 더 긴 이름의 꼬리는 그 이름이 아니다
    longer = piece("‘유사가나보장개시일’ 이후에 진단된 때", notes=[WAIT_NOTE])
    assert "낱말없음: 보장개시일" in checks(longer, 면책일수=77, 보장개시일="가나보장개시일")


def test_a_start_with_a_blank_in_its_name_is_not_passed_as_no_waiting():
    p = piece("다라병 보장개시일 이후에 진단된 때", notes=[WAIT_NOTE])
    assert checks(p, 면책일수=365, 보장개시일="다라병 보장개시일") == []
    assert any("면책일수가 0 (365일)" in x for x in checks(p))


# ---------------------------------------------------------------------------
# 감액, 감액예외, 한도와 지급단위의 구절
# ---------------------------------------------------------------------------

def test_missed_cut_written_by_the_contract_anniversary_is_marked():
    p = piece(amount=CUT.replace("50% ", ""))
    assert any("감액이 비어 있음" in x for x in checks(p))
    assert checks(p, replace(NH, note_starts=False)) == []


NO_CUT = ("주) 1. 처음 맺은 계약에서 1년 이내에 가나자금을 받을 일이 생기면 절반만 줍니다. 다만, 이어 간 갱신계약의 경우에는 감액하지 않으며 모두 줍니다.\n"
          "2. 처음 맺은 계약에서 1년 이내에 다른 긴 이름의 다라마바자금을 받을 일이 생기면 절반만 줍니다. 다만, 이어 간 갱신계약의 경우에는 감액하지 않으며 모두 줍니다.")


def test_the_renewal_exception_is_asked_for_and_cut_out_alone():
    p = piece(amount=CUT, notes=[NO_CUT], name="다라마바자금")
    assert any("감액예외에 갱신계약이 없음" in x for x in checks(p, 감액=HALF))
    value = {"감액": HALF, "감액예외": [{"대상": "갱신계약", "자리": "주석"}]}
    assert checks(p, **value) == []
    [ready] = N.with_starts([p], NH)
    assert RR.exception_cell({**AMOUNT, **value}, p.covers[0], ready) == ("이어 간 갱신계약의 경우에는 감액하지 않으며 모두 줍니다", [])
    assert "가나자금" in RR.exception_cell({**AMOUNT, **value}, p.covers[0], p)[0]        # 붙이지 않으면 다른 급부의 문장이 온다


def test_limit_and_unit_phrases_keep_the_whole_words():
    p = piece("가나로 진단된 때 (다만, 최초 1회에 한하며, 가나인 경우에 한함) (입원 또는 통원 1회당 1회한)")
    [ready] = N.with_starts([p], NH)
    limit = {"앞말": "최초", "수": 1, "단위": "회"}
    assert RR.limit_phrase(limit, p.covers[0], ready) == "최초 1회에 한하며"
    assert RR.unit_basis({"지급단위": "1회당"}, p.covers[0], ready) == "입원 또는 통원 1회당"
    assert (RR.limit_phrase(limit, p.covers[0], p), RR.unit_basis({"지급단위": "1회당"}, p.covers[0], p)) == ("최초 1회에 한", "통원 1회당")


def test_the_caregiver_day_limit_is_cut_from_its_own_cell():
    p = piece("가나로 입원하여 간병인을 쓴 때 (1회 입원당 간병인 사용일수 77일 한도)", notes=["주) 3. 1회 입원당 사용일수는 77일을 최고한도로 합니다."])
    [ready] = N.with_starts([p], NH)
    limit = {"앞말": "1회입원당", "수": 77, "단위": "일"}
    assert RR.limit_phrase(limit, p.covers[0], ready) == "1회 입원당 간병인 사용일수 77일 한도"
    assert RR.limit_phrase(limit, p.covers[0], p) == "1회 입원당 사용일수는 77일"          # 다른 회사는 그대로다


def test_a_cut_for_causes_other_than_accidents_asks_for_its_target():
    p = piece(amount="100만원 (다만, 가나 뒤 1년 이전에 재해 이외의 원인으로 생기면 50% 적용)")
    assert any("감액대상이 비어 있음" in x for x in checks(p, 감액=HALF))
    assert checks(p, 감액=HALF, 감액대상="재해 이외의 원인") == []
    assert checks(piece(amount=CUT), 감액=HALF) == []
    assert checks(p, replace(NH, note_starts=False), 감액=HALF) == []


# ---------------------------------------------------------------------------
# 읽을 종과 갱신 여부
# ---------------------------------------------------------------------------

def test_numbers_of_simple_types_and_pay_counts_are_not_kind_numbers():
    assert RR.scope_kinds("355간편가나형Ⅱ", True) == RR.scope_kinds("12회 확정지급형", True) == frozenset()
    for on in (True, False):
        assert RR.scope_kinds("1,2,3종", on) == {1, 2, 3} and RR.scope_kinds("1/3종(가형)", on) == {1, 3} and RR.scope_kinds("1~3종", on) == {1, 2, 3}
        assert RR.scope_kinds("3년만기", on) == {3}
    assert RR.stage_of(piece(only="355간편가나형Ⅱ").covers[0], True) == "355간편가나형Ⅱ"


def test_other_companies_read_every_number_of_a_scope_as_before():
    """간편심사 유형과 지급 횟수의 숫자를 빼는 것은 NH농협생명 형식(by_segment)뿐이다. 다른 회사는 이 규칙이 생기기 전의 값 그대로다."""
    assert RR.scope_kinds("355간편가나형Ⅱ") == {355} and RR.scope_kinds("12회 확정지급형") == {12} and RR.scope_kinds("1,3회") == {1, 3}
    odd = [piece(only="355간편가나형Ⅱ", index=1), piece(only="2회 가나형", index=2), piece(only="가나형", index=3)]
    assert RR.stage_of(odd[0].covers[0]) == ""
    assert [p.index for p in RR.for_kind(odd, "2종")[0]] == [2, 3] and [p.index for p in RR.for_kind(odd, "2종", True)[0]] == [1, 2, 3]
    assert [p.index for p in RR.for_stages(odd, ["가나형"])[0]] == [1, 2, 3] and [p.index for p in RR.for_stages(odd, ["가나형"], True)[0]] == [3]
    # 배치 나누기와 교차 검증, 적재는 추출 단위 파일의 형식으로 켠다
    data = {"형식": RR.PIECES_FORMAT, "출처": {"문서": "가나_상품요약서"}, "주석": [], "조각": [
        {"특별약관": p.title, "구분": "선택특약", "형": "", "첫쪽": 1, "끝쪽": 1, "주계약": False, "세부보장": [
            {"보장명": "가나자금", "지급사유": "가나로 진단된 때", "지급금액": "100만원", "쪽": 1, "적용범위": p.covers[0].only}]} for p in odd]}

    def split(form, **options):
        data["출처"]["꼴"] = form
        return S.split(data, "N", **options)
    for form, by_kind, by_stage in (("nhlife", 3, 1), ("kyobo", 2, 3), ("", 2, 3)):
        assert sum(len(b["조각"]) for b in split(form, kind="2종")) == by_kind, form
        assert sum(len(b["조각"]) for b in split(form, stages=["가나형"])) == by_stage, form
        [bundle] = split(form)
        assert len(C.bundle_pieces({**bundle, "읽을종": "2종"}, B.LAYOUTS.get(form))) == by_kind, form


KINDS = [piece(segment="1종(갱신형)", index=1), piece(segment="2종(비갱신형)", index=2), piece(title="다라특약(무배당)_W", index=3),
         piece(title="마바특약(갱신형,무배당)_TW", index=4), piece(title="사아특약(갱신형,비갱신형,무배당)_W", index=5),
         piece(segment="2종(비갱신형)", index=6, only="355간편가나형Ⅱ")]


def test_reading_kind_picks_the_pieces_of_a_variant_whose_name_has_no_kind():
    def chosen(name, kind, layout=NH):
        return [p.index for p in L.variant_pieces(KINDS, name, layout, kind)[0]]
    assert chosen("1형(가나가입형) 표준형", "2종") == [2, 3, 4, 5, 6]
    assert chosen("1형(가나가입형) 표준형", "1종") == [1, 3, 4, 5]
    assert chosen("1형(가나가입형) 표준형", None) == [3, 4, 5]                 # 읽을종이 없으면 종형명으로만 잇는다
    assert chosen("1종(갱신형) 1형(가나형)", None) == [1, 3, 4, 5]
    assert chosen("1형(가나가입형) 표준형", "2종", replace(NH, kind=None)) == [3, 4, 5]
    dropped = L.variant_pieces(KINDS, "1형(가나가입형) 표준형", NH, "2종")
    assert dropped[1:] == (["R001-1"], [1])


@pytest.mark.parametrize("renewed", [True, False])
def test_the_kind_or_the_variant_decides_renewal_when_the_name_has_both_words(renewed):
    got = N.with_renewal(KINDS, NH, renewed)
    assert [p.renewal for p in got] == [True, False, None, None, renewed, False]
    assert [RR.renews(p.title, p) for p in got] == [True, False, False, True, renewed, False]
    assert N.with_renewal(KINDS, B.KYOBO, renewed) == KINDS


def test_rows_of_the_non_renewal_kind_are_not_renewal_riders():
    mine = N.with_renewal(L.variant_pieces(KINDS[:5], "1형(가나가입형) 표준형", NH, "2종")[0], NH, False)
    years = L.renewal_years(mine, 20, [])
    assert years == {"마바특약(갱신형,무배당)_TW": 20}
    readings = {p.covers[0].number: {**AMOUNT, "번호": p.covers[0].number} for p in mine}
    built = RR.build_rows("X", mine, readings, years)
    assert [(r["원시특약명"], r["갱신여부"], r["갱신주기년"]) for r in built.riders] == [
        (BOTH, False, None), ("다라특약(무배당)_W", False, None), ("마바특약(갱신형,무배당)_TW", True, 20),
        ("사아특약(갱신형,비갱신형,무배당)_W", False, None)]
    # 붙이지 않으면 이름만 보고 갱신형으로 적는다
    plain = L.variant_pieces(KINDS[:5], "1형(가나가입형) 표준형", NH, "2종")[0]
    assert BOTH in L.renewal_years(plain, 20, [])


# ---------------------------------------------------------------------------
# 교차 검증 도구
# ---------------------------------------------------------------------------

def test_compare_uses_the_starts_when_the_pieces_file_is_of_this_layout(tmp_path):
    data = {"형식": RR.PIECES_FORMAT, "출처": {"문서": "가나_상품요약서", "꼴": "nhlife"},
            "주석": [{"쪽": 1, "형": "2종(비갱신형)", "특약머리": BOTH, "글": x} for x in ("(기준 : 특약가입금액 100만원)", WAIT_NOTE)],
            "조각": [{"특별약관": BOTH, "구분": "선택특약", "형": "2종(비갱신형)", "첫쪽": 1, "끝쪽": 1, "주계약": False, "세부보장": [
                {"보장명": "가나자금", "지급사유": "‘가나보장개시일’ 이후에 진단된 때", "지급금액": CUT, "쪽": 1, "적용범위": ""}]}]}
    bundle = {"형식": RR.BUNDLE_FORMAT, "묶음": "N_B01", "읽을종": "2종", "조각": [{
        "조각번호": "R001", "쪽": [1, 1], "특약명": BOTH, "형": "2종(비갱신형)", "주석": [n["글"] for n in data["주석"]],
        "세부보장": [{"번호": "R001-1", "쪽": 1, "세부보장명": "가나자금", "지급사유": data["조각"][0]["세부보장"][0]["지급사유"], "지급금액": CUT}]}]}

    def verdict(days, form="nhlife"):
        data["출처"]["꼴"] = form
        value = {**AMOUNT, "감액": HALF, "면책일수": days, "보장개시일": "가나보장개시일"}
        files = {"조각.json": data, "묶음.json": bundle,
                 **{f"{n}.json": {"형식": RR.FORMAT, "묶음": "N_B01", "판독자": n, "값": [value]} for n in ("sonnet", "opus")}}
        for name, content in files.items():
            (tmp_path / name).write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
        C.main([str(tmp_path / "묶음.json"), "--a", str(tmp_path / "sonnet.json"), "--b", str(tmp_path / "opus.json"),
                "--pieces", str(tmp_path / "조각.json"), "--out", str(tmp_path / "값.jsonl")])
        return json.loads((tmp_path / "값.jsonl").read_text(encoding="utf-8"))["자동판정"]

    assert verdict(77) == RR.CONFIRMED
    assert verdict(365) == RR.NEEDS_JUDGE                    # 감액 조건의 1년
    assert verdict(365, "kyobo") == RR.CONFIRMED             # 다른 형식은 기존 검사 그대로다
