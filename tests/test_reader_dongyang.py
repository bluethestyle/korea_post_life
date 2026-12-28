"""동양생명 추출 단위의 면책 날수와 감액의 근거, 급부가 같은 특약 빼기(dongyang.py, reader_rows.py)와 교차 검증, 배치 나누기의 연결,
주계약 가입조건의 이 회사 표기(reader_conditions.py).

특약과 담보 이름, 금액은 지어낸 것이다. "계약일(다만, 부활…)부터 그 날을 포함하여 N일이 지난 날의 다음 날"처럼 규칙이 찾는 짧은 어구만 원문과 같다.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import split_pieces as S  # noqa: E402
from postlife.extract import blocks as B  # noqa: E402
from postlife.extract import dongyang as D  # noqa: E402
from postlife.extract import reader_conditions as RC  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

DY = B.DONGYANG
REVIVED = "(다만, 부활(효력회복)한 경우 부활(효력회복)일)"
DAYS = "부터 그 날을 포함하여 {}이 지난 날의 다음 날로 합니다."
AMOUNT = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "금액", "기준가입금액만원": 100, "지급액만원": 100}
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]


def piece(reason="가나로 진단된 때", amount="100만원", notes=(), title="무배당가나특약A(L1)", index=1, name="가나비", only=""):
    c = RR.CoverView(RR.number(index, 1), name, reason, amount, 1, only)
    return RR.PieceView(index, title, (), "선택특약", "", 1, 1, (c,), ("[기준: 특약 보험가입금액 100만원]", *notes))


def checks(p, layout=DY, **values):
    [p] = D.attach([p], layout)
    problems, marks = RR.machine_checks(p.covers[0], {**AMOUNT, **values}, p)
    return problems + marks


# ---------------------------------------------------------------------------
# 면책 날수
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, found", [
    (f"1. 가나보장개시일은 계약일{REVIVED}" + DAYS.format("77일"), ("가나보장개시일", 77)),
    (f"1. 가나병 보장개시일은 보험계약일{REVIVED}" + DAYS.format("77일"), ("가나병 보장개시일", 77)),
    ("1. 가나보장개시일은 “보험계약일 또는 부활(효력회복)일”" + DAYS.format("77일"), ("가나보장개시일", 77)),
    ("1. 3대가나보장개시일은 최초계약의 경우 보험계약일부터 그 날을 포함하여 1년이 지난 날의 다음 날로 하며, 갱신계약의 경우는 갱신일로 합니다.", ("3대가나보장개시일", 365)),
    ("2. 가나(다라)에 대한 회사의 보장개시일은 최초계약의 경우 계약일부터 그 날을 포함하여 11일이 지난 날의 다음 날로 하며, 갱신일로 합니다. "
     "다만, 부활(효력회복)일부터 그 날을 포함하여 22일이 지난 날의 다음 날을 가나(다라) 보장개시일로 합니다.", ("가나(다라) 보장개시일", 11))])
def test_named_starts_are_read_in_the_sentences_of_this_company(text, found):
    assert D.defined_starts([text]) == (found,)


@pytest.mark.parametrize("text", [
    "1. 이 특약의 보장개시일은 계약일" + DAYS.format("77일"), "1. “가나”에 대한 보장개시일은 계약일" + DAYS.format("77일"),
    "1. 가나보장개시일은 부활(효력회복)일" + DAYS.format("77일"), "1. 가나보장개시일은 계약일로 합니다.",
    "7. 가나수술을 받고 365일이 경과한 후 받은 새로운 수술은 다른 질병으로 봅니다.",
    "4. 최초계약의 계약일로부터 1년미만의 감액은 갱신계약의 경우에는 적용하지 않습니다.",
    "1. 가나보장개시일은 계약일" + DAYS.format("77일") + "\n2. 가나보장개시일은 계약일" + DAYS.format("30일")])
def test_other_sentences_do_not_define_a_start(text):
    assert D.defined_starts([text]) == ()


WAIT = f"1. 가나보장개시일은 계약일{REVIVED}" + DAYS.format("77일")
CUT_CELL = "100만원 (다만, 계약일로부터 1년 미만에 지급사유 발생 시 50% 지급)"


def test_waiting_days_must_be_those_of_the_named_start():
    p = piece("피보험자가 가나보장개시일 이후에 가나로 진단된 때", CUT_CELL, [WAIT, "2. 가나를 받고 365일이 경과한 후에는 다른 병으로 봅니다."])
    good = {"감액": HALF, "면책일수": 77, "보장개시일": "가나보장개시일"}
    assert checks(p, **good) == []
    for bad in ({"면책일수": 365}, {"면책일수": 0, "보장개시일": ""}, {"보장개시일": "보장개시일"}, {"보장개시일": "다라보장개시일"}):
        assert checks(p, **{**good, **bad}), bad
    # 스위치를 끄면(다른 회사 형식) 붙이는 것이 없고, 풀이 문단의 아무 날수나 받는 기존 검사를 쓴다
    assert D.attach([p], replace(DY, note_waits=False)) == D.attach([p], B.NHLIFE) == D.attach([p], None) == [p]
    assert checks(p, B.NHLIFE, **{**good, "면책일수": 365}) == []
    [got] = D.attach([p], DY)
    assert RR.cover_fingerprint(got, got.covers[0]) == RR.cover_fingerprint(p, p.covers[0])


def test_days_of_another_cover_of_the_same_rider_are_not_taken():
    p = piece("피보험자가 이 특약의 보험기간 중 다라로 진단된 때", notes=[WAIT])
    assert checks(p) == []
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") == ["낱말없음: 보장개시일"]


def test_an_unnamed_start_has_no_waiting_days():
    p = piece("피보험자가 이 특약의 보장개시일 이후 가나 상태가 되었을 때", notes=["1. 가나합니다."])
    assert checks(p) == []
    assert checks(p, 면책일수=90, 보장개시일="보장개시일") != []


def test_a_row_mixing_targets_with_and_without_waiting_asks_for_the_notice():
    mixed = piece("피보험자가 이 특약의 보험기간 중 기타피부암 또는 다라암으로 진단확정 되거나 가나보장개시일 이후에 가나로 진단된 때", notes=[WAIT])
    wait = {"면책일수": 77, "보장개시일": "가나보장개시일"}
    assert any("면책예외가 없음" in x for x in checks(mixed, **wait))
    assert checks(mixed, **wait, 주의=["면책예외"]) == []
    # 모든 대상이 보장개시일 이후인 줄에는 묻지 않는다
    assert checks(piece("피보험자가 가나보장개시일 이후에 가나, 기타피부암 또는 다라암으로 진단된 때", notes=[WAIT]), **wait) == []


# ---------------------------------------------------------------------------
# 치료항목 표: 풀이 문단이 치료 구분을 늘어놓아 정한 날수
# ---------------------------------------------------------------------------

LISTED = (f"5. “가나 통합치료(주요치료)” 및 “비급여(전액) 가나 통합치료(특정치료)”에 대한 보장개시일은 계약일{REVIVED}" + DAYS.format("77일")
          + f" 이를 “가나 통합치료 보장개시일”이라 합니다. 다만, “다라암” 및 “마바암”의 경우 “가나 통합치료 보장개시일”은 계약일{REVIVED}로 합니다.\n"
          "8. “로봇가나Ⅰ”이라 함은 약관 제2조(“가나”, “다라암”, “로봇가나Ⅰ”의 정의 및 진단확정) 제1항에서 정한 “가나” 중 제2항에서 정한 “다라암”을 포함한 질병을 말합니다.\n"
          "9. “로봇가나Ⅱ”이라 함은 약관 제2조(“가나”, “다라암”, “로봇가나Ⅱ”의 정의 및 진단확정) 제1항에서 정한 “가나”를 말합니다.")
ITEM = {"면책일수": 77, "보장개시일": "가나 통합치료 보장개시일"}


def item(kind="가나 통합치료 (주요치료)", targets="가나", notes=LISTED):
    return piece(f"구분: {kind}\n치료항목별 지급방식: 수술1회당\n치료항목별 대상질병: {targets}", notes=[notes], only="최저 기준(특약 보험가입금액 100만원)")


def test_item_rows_take_the_days_of_their_kind_of_treatment():
    each = {"지급단위": "1회당"}
    assert checks(item(), **each, **ITEM) == []
    assert checks(item("비급여(전액) 가나 통합치료 (특정치료)"), **each, **ITEM) == []
    assert any("면책일수가 0 (77일)" in x for x in checks(item(), **each))
    for wrong in (item("가나 통합치료 (검사)"), item(targets="다라암, 마바암"), item(notes="5. 가나합니다."),
                  item(notes=LISTED.replace("계약일" + REVIVED + "로 합니다", "따로 정합니다"))):
        assert checks(wrong, **each) == []                          # 나열에 없는 구분, 계약일부터인 대상만 있는 줄, 읽지 못하는 단서
        assert checks(wrong, **each, **ITEM) != []
    assert checks(item(), **each, **{**ITEM, "보장개시일": "가나보장개시일"}) != []


@pytest.mark.parametrize("targets, mixed", [("가나", False), ("가나, 다라암", True), ("로봇가나Ⅰ", True), ("로봇가나Ⅱ", False)])
def test_item_rows_with_a_target_covered_from_the_contract_date_ask_for_the_notice(targets, mixed):
    found = checks(item(targets=targets), 지급단위="1회당", **ITEM)
    assert any("면책예외가 없음" in x for x in found) is mixed
    assert checks(item(targets=targets), 지급단위="1회당", **ITEM, 주의=["면책예외"]) == []


def test_the_base_amount_of_an_item_row_is_that_of_its_own_table():
    p = item(notes=LISTED + "\n[기준: 특약 보험가입금액 900만원]")
    ok = {"지급단위": "1회당", **ITEM}
    assert checks(p, **ok) == []
    assert checks(p, **ok, 기준가입금액만원=900) == ["숫자없음: 기준가입금액만원 900"]
    assert not any("기준가입금액" in x for x in checks(p, None, **ok, 기준가입금액만원=900))


# ---------------------------------------------------------------------------
# 풀이 문단에만 있는 감액, 감액대상
# ---------------------------------------------------------------------------

NOTE_CUT = ("2. 간편심사형 가입시 이 특약의 계약일부터 1년이내에 가나에 해당하는 보험금 지급사유가 발생한 경우 약정한 보험금의 50%를 지급합니다.\n"
            "3. 간편심사형 가입시 이 특약의 계약일부터 1년이내에는 가나 한도를 특약 보험가입금액의 30%로 합니다.")


def test_a_cut_written_only_in_the_notes_is_taken_and_asked_for():
    p = piece(notes=[NOTE_CUT])
    assert D.note_cuts([NOTE_CUT]) == ((1, "년", 50.0),)
    assert checks(p, 감액=HALF) == []
    assert any("풀이 문단이 이 특약의 감액을 정하는데" in x for x in checks(p))
    for bad in ({"값": 30}, {"기간": 2}, {"단위": "개월"}):
        assert checks(p, 감액=[{**HALF[0], **bad}]), bad
    assert checks(p, None, 감액=HALF)                                # 다른 회사는 칸에 없는 감액을 받지 않는다
    # 간병인 사용금액 조건이나 갱신계약 문장의 50%는 감액이 아니다
    for other in ("5. 간병인 사용금액이 1일당 7만원 미만인 경우 보험가입금액의 50%를 지급합니다.", "4. 계약일로부터 1년미만의 감액은 갱신계약의 경우에는 적용하지 않습니다."):
        q = piece(notes=[other])
        assert checks(q) == [] and checks(q, 감액=HALF)


def test_a_cut_for_causes_other_than_accidents_asks_for_its_target():
    for cause in ("재해 이외의 원인", "재해 이외의 동일한 원인"):
        p = piece(amount=f"100만원 (다만, 계약일로부터 1년 미만에 {cause}으로 지급사유 발생시 50% 지급)")
        assert any("감액대상이 비어 있음" in x for x in checks(p, 감액=HALF))
        assert checks(p, 감액=HALF, 감액대상=cause) == []
        assert checks(p, B.NHLIFE, 감액=HALF) == []
    assert checks(piece(amount=CUT_CELL), 감액=HALF) == []


# ---------------------------------------------------------------------------
# 급부가 같은 특약
# ---------------------------------------------------------------------------

ENTRY = {"표시": "(L2)", "짝": "(L1)", "근거": "가나"}


def twins(**second):
    out = [piece(), piece(**{"title": "무배당가나특약A(L2)", "index": 2, **second}), piece(title="무배당다라특약(갱신형)", index=3)]
    return out


def test_the_marked_twin_is_dropped_only_when_its_covers_are_the_same():
    kept, gone = D.drop_twins(twins(reason="가나로  진단된 때"), ENTRY)
    assert [p.index for p in kept] == [1, 3] and gone == ["R002-1"]
    for bad in (twins(amount="50만원"), twins(title="무배당마바특약A(L2)"), twins(only="1형"), [twins()[0]]):
        with pytest.raises(ValueError):
            D.drop_twins(bad, ENTRY)
    # 표시는 이름 가운데 있어도 된다
    pair = [piece(title="무배당가나특약A(L1)(회당)"), piece(title="무배당가나특약A(L2)(회당)", index=2)]
    assert [p.index for p in D.drop_twins(pair, ENTRY)[0]] == [1]


def pieces_file():
    def one(name, amount="100만원"):
        return {"특별약관": name, "특약명들": [name], "구분": "선택특약", "형": "", "첫쪽": 1, "끝쪽": 1,
                "세부보장": [{"보장명": "가나비", "지급사유": "가나보장개시일 이후에 가나로 진단된 때", "지급금액": amount, "쪽": 1}]}
    names = ("무배당가나특약A(L1)", "무배당가나특약A(L2)")
    notes = [{"쪽": 1, "형": "", "특약머리": n, "글": g} for n in names for g in ("[기준: 특약 보험가입금액 100만원]", WAIT + "\n2. 가나를 받고 365일이 경과한 후에는 다른 병으로 봅니다.")]
    return {"형식": RR.PIECES_FORMAT, "출처": {"문서": "가나_상품요약서", "꼴": "dongyang"}, "조각": [one(n) for n in names], "주석": notes}


def test_bundles_leave_out_the_twin_and_the_comparison_uses_the_checks_of_this_layout(tmp_path):
    data = pieces_file()
    dropped = S.Dropped()
    [bundle] = S.split(data, "가나", dropped=dropped, twin=("(L2)", "(L1)"))
    assert [p["특약명"] for p in bundle["조각"]] == ["무배당가나특약A(L1)"] and dropped.pieces == ["R002"] and dropped.covers == ["R002-1"]
    assert len(S.split(data, "가나")[0]["조각"]) == 2
    path = tmp_path / "가나.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    S.main([str(path), "--out", str(tmp_path / "out"), "--name", "가나", "--twin", "(L2)", "(L1)"])
    assert json.loads((tmp_path / "out/가나_index.json").read_text(encoding="utf-8"))[-1]["뺀 표시"] == "(L2)"

    def verdict(days):
        value = {**AMOUNT, "면책일수": days, "보장개시일": "가나보장개시일"}
        answer = {"형식": RR.FORMAT, "묶음": bundle["묶음"], "값": [value]}
        result = C.compare_bundle(bundle, {"가": answer, "나": answer}, ("가", "나"), layout=C.life_layout_of(data))
        return [x["자동판정"] for x in result["줄"]]
    assert (verdict(77), verdict(365)) == ([RR.CONFIRMED], [RR.NEEDS_JUDGE])       # 형식의 검사를 켜지 않으면 풀이의 365일도 받는다


# ---------------------------------------------------------------------------
# 지급단위 구절, 담을 수 없는 상한
# ---------------------------------------------------------------------------

STAY = "가나를 한 때 (1회의 입원당 1회의 수술 또는 「1회의 통원(가나)당 1회의 수술」에 한함, 가나코드당 연간7회에 한함)"


def test_one_surgery_per_stay_or_visit_is_cut_as_a_whole_phrase():
    p = piece(STAY)
    v = {**AMOUNT, "지급단위": "1회당", "한도": [{"앞말": "연간", "수": 7, "단위": "회"}]}
    [got] = D.attach([p], DY)
    whole = "1회의 입원당 1회의 수술 또는 「1회의 통원(가나)당 1회의 수술」에 한함"
    assert RR.unit_basis(v, got.covers[0], got) == whole
    assert RR.reading_of(v, got.covers[0], got, "가나비").limit == f"{whole} / 연간7회에 한함"
    assert checks(p, 지급단위="1회당", 한도=v["한도"]) == []
    assert RR.unit_basis(v, p.covers[0], p) == "입원당 1회"                       # 다른 회사의 추출 단위는 예전과 같다
    other = D.attach([piece("가나를 한 때 (수술 1회당)")], DY)[0]
    assert RR.unit_basis(v, other.covers[0], other) == "수술 1회당"
    assert RR.unit_basis({**v, "지급단위": ""}, got.covers[0], got) == ""


@pytest.mark.parametrize("cap", ["최초 가나 진단확정일부터 최대 7년간, 연간 1회에 한함", "연간 1회에 한함 (최대 7회 지급)"])
def test_a_cap_on_years_or_total_times_asks_for_the_notice(cap):
    p = piece(f"가나로 진단된 때 (다만, {cap})")
    yearly = [{"앞말": "연간", "수": 1, "단위": "회"}]
    assert checks(p, 한도=yearly) == ["빠진 값: 지급기간이나 총 횟수의 상한이 있는데 주의에 그밖이 없음"]
    assert checks(p, 한도=yearly, 주의=["그밖"]) == []
    assert checks(p, None, 한도=yearly) == []
    # 할증 횟수와 풀이 문단의 연간 한도는 상한으로 보지 않는다
    assert checks(piece("가나로 진단된 때 (연간 1회한)", notes=["4. 가나는 연간 최대 7회 지급합니다."]), 한도=yearly) == []


# ---------------------------------------------------------------------------
# 주계약 가입조건: 이 회사 사업방법서의 표기
# ---------------------------------------------------------------------------

METHOD = """2. 보험기간, 보험료 납입기간, 가입나이
가나형 보험기간 보험료 납입기간 가입나이
33년만기 만11세~66세
가나형 77세만기 11∙22∙33년납 만11세~Min(60, 75-년납)세
주계약
※ 가입불가 조건
구 분 보험기간 납입기간 남자 여자
11년납
가나형 33년만기 만11세~18세 만11세~18세
"""


def age_checks(org="TONGYANG", text=METHOD, **line):
    row = {"쪽": 3, "성별": "구분없음", "보험기간": "77세만기", "납입기간": "22년납", "최저나이": 11, "최고나이": 53, "최고나이식": "MIN(75-납입기간,60)", **line}
    table = {"표": "가나", "근거쪽": 3, "근거낱말": ["가나형"], "줄": [row], "한도없음": True, "한도": [], "모름": []}
    return sum(RC.machine_checks(table, {"사업방법서": {3: text}}, [3, 3], org), [])


def test_the_age_formula_with_the_cap_first_is_read_only_for_this_company():
    assert age_checks() == []
    assert RC.DOTTED_ORG == json.loads((ROOT / "data/targets/dongyang.json").read_text(encoding="utf-8"))["기관코드"]
    for org in (None, "NHLIFE", "DB"):
        assert len(age_checks(org)) == 3                    # 식의 앞 숫자, 식의 상한, 가운뎃점으로 이은 납입기간
    assert any("식" in x for x in age_checks(최고나이=53, 최고나이식="MIN(75-납입기간,66)"))
    assert any("식" in x for x in age_checks(최고나이=51, 최고나이식="MIN(73-납입기간,60)"))
    assert any("53세가 식으로 계산한" in x for x in age_checks(납입기간="11년납"))
    assert age_checks(납입기간="11년납", 최고나이=60) == []
    assert any("납입기간 '44년납'" in x for x in age_checks(납입기간="44년납", 최고나이=31))
    assert any("식" in x for x in age_checks(text=METHOD.replace("Min(60, 75-년납)", "60세, 75-보험기간")))


def test_barred_ages_below_the_table_raise_the_lowest_age():
    plain = {"보험기간": "33년만기", "납입기간": "11년납", "최고나이": 66, "최고나이식": ""}
    assert age_checks(**plain, 최저나이=19) == []
    assert any("가입불가 조건" in x for x in age_checks(**plain, 최저나이=11))
    assert any("최저나이 20세가" in x for x in age_checks(**plain, 최저나이=20))
    assert any("최저나이 19세가" in x for x in age_checks("NHLIFE", **plain, 최저나이=19))
    # 가입불가 조건 표에 없는 기간의 행에는 걸지 않는다
    assert age_checks(**{**plain, "납입기간": "22년납"}, 최저나이=11) == []
    assert any("최저나이 19세가" in x for x in age_checks(최저나이=19))
