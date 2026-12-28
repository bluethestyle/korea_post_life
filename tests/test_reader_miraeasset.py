"""미래에셋생명 추출 단위의 면책 날수 근거와 재해 예외(miraeasset.attach), 기계 검사(reader_rows), 가입조건 검사, 적재 스크립트의 연결.

특약과 담보 이름, 문구, 금액은 지어낸 것이다. "계약일 또는 부활(효력회복)일부터 그 날을 포함하여 N일이 지난 날의 다음 날"처럼 규칙이 찾는 짧은
어구만 원문과 같다.
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import load_reader_conditions as LC  # noqa: E402
import load_reader_product as L  # noqa: E402
from postlife.extract import blocks as B  # noqa: E402
from postlife.extract import miraeasset as M  # noqa: E402
from postlife.extract import nhlife  # noqa: E402
from postlife.extract import reader_conditions as RC  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402

LAYOUT = B.MIRAEASSET
FROM = "계약일 또는 부활(효력회복)일부터 그 날을 포함하여"
LONG = "가암(나피부암 및 다선암 제외)에 대한 보장개시일"
NOTE = (f"(주) 1. 첫 풀이입니다.\n2. '가나보장개시일'은 {FROM} 77일이 지난 날의 다음 날로 봅니다. 다만, 이어 간 계약은 이어 간 날로 봅니다.\n"
        f"3. {LONG}은 이 특약의 {FROM} 55일이 지난 날의 다음 날로 봅니다.\n4. 다라보장개시일은 {FROM} 1년이 지난 날의 다음 날로 봅니다.\n"
        "5. 바꾼 계약의 가나보장개시일은 바꾼 날로 봅니다.")
CUT = "계약일로부터 1년 미만: 이 특약 보험가입금액의 50%\n계약일로부터 1년 이후: 이 특약 보험가입금액의 100%"
HALF = [{"기간": 1, "단위": "년", "값": 50, "값기준": "가입금액"}]
RATIO = {**RR.DEFAULTS, "번호": "R001-1", "쪽": 1, "꼴": "가입금액비율", "지급률": 100}


def piece(reason="피보험자가 가나로 진단된 경우", amount="이 특약 보험가입금액의 100%", notes=(), names=("가나보험금",), title="가나특약"):
    covers = tuple(RR.CoverView(RR.number(1, j), n, reason, amount, 1) for j, n in enumerate(names, 1))
    return RR.PieceView(1, title, (), "선택특약", "", 1, 1, covers, tuple(notes))


def checks(p, layout=LAYOUT, cover=0, **values):
    [p] = nhlife.with_starts([p], layout)
    problems, marks = RR.machine_checks(p.covers[cover], {**RATIO, **values}, p)
    return problems + marks


OFF = replace(LAYOUT, accident_notes=False)


# ---------------------------------------------------------------------------
# 면책 날수
# ---------------------------------------------------------------------------

def test_starts_are_read_from_this_companys_sentence():
    assert dict(M.defined_starts([NOTE])) == {"가나보장개시일": 77, LONG: 55, "다라보장개시일": 365}
    assert M.defined_starts([f"'가나 보장개시일'은 {FROM} 77일이 지난 날의 다음 날로 봅니다."]) == (("가나 보장개시일", 77),)
    for text in ("이어 간 계약의 가나보장개시일은 이어 간 날로 봅니다.", f"이 특약의 보장개시일은 {FROM} 77일이 지난 날의 다음 날로 봅니다.",
                 f"가나의 보장개시일은 {FROM} 77일이 지난 날의 다음 날로 봅니다.", "'1년 미만'은 계약일부터 센 기간입니다.",
                 "\n".join(f"'가나보장개시일'은 {FROM} {n}일이 지난 날의 다음 날로 봅니다." for n in (77, 30))):
        assert M.defined_starts([text]) == (), text


def test_only_this_layout_attaches_them():
    p = piece(notes=[NOTE])
    for layout in (B.KYOBO, B.SAMSUNGLIFE, None, OFF):
        assert nhlife.with_starts([p], layout) == [p]
    [other] = nhlife.with_starts([p], B.NHLIFE)
    assert not other.accident_full and other.starts == ()                  # 이 회사의 문장은 NH농협생명 규칙이 읽지 않는다
    [got] = nhlife.with_starts([p], LAYOUT)
    assert got.accident_full and len(got.starts) == 3
    assert RR.cover_fingerprint(got, got.covers[0]) == RR.cover_fingerprint(p, p.covers[0])
    assert C.with_layout([p], C.life_layout_of({"출처": {"꼴": "miraeasset"}})) == [got]        # 교차 검증도 같은 기준이다


def test_the_waiting_days_must_be_those_of_the_named_start():
    p = piece("보험기간 중 가나보장개시일 이후에 가나로 진단된 경우", CUT, [NOTE])
    good = {"감액": HALF, "면책일수": 77, "보장개시일": "가나보장개시일"}
    assert checks(p, **good) == []
    for bad in ({"면책일수": 365}, {"면책일수": 55}, {"면책일수": 0, "보장개시일": ""}, {"면책일수": 365, "보장개시일": "다라보장개시일"}, {"보장개시일": "보장개시일"}):
        assert checks(p, **{**good, **bad}), bad
    long = piece(f"피보험자가 {LONG} 이후에 가암으로 진단된 경우", notes=[NOTE])
    assert checks(long, 면책일수=55, 보장개시일=LONG) == [] and checks(long)


def test_days_of_another_rider_are_not_taken():
    """그 특약의 풀이에 날수가 없으면, 다른 특약이 같은 이름에 정한 날수를 적어도 받지 않고 0으로 적어도 표시한다(두 모델이 모름으로 적을 줄)."""
    p = piece("보험기간 중 가나보장개시일 이후에 가나로 진단된 경우", CUT, ["(주) 1. 첫 풀이입니다."])
    assert any("날수를 정하지 않음" in x for x in checks(p, 감액=HALF, 면책일수=77, 보장개시일="가나보장개시일"))
    assert any("면책일수가 0" in x for x in checks(p, 감액=HALF))
    assert checks(p, 감액=HALF, 보장개시일="가나보장개시일", 모름=[{"칸": "면책일수", "이유": "풀이에 날수가 없음"}]) == []


@pytest.mark.parametrize("name", ["가나보장개시일", "가나 보장개시일", "'가나 보장개시일'", LONG, f"'{LONG}'", "가나\n보장개시일", "가나(다라 제외) 보장개시일", "가나중 보장개시일"])
def test_zero_is_marked_when_the_note_has_no_days_even_if_the_name_is_spaced(name):
    """이름을 띄어 쓴 보장개시일도 이름이 있는 것이다. 풀이에 날수가 없는데 0으로 적으면 판정으로 보내고, 모름으로 적으면 그대로 둔다."""
    p = piece(f"보험기간 중 {name} 이후에 가나로 진단된 경우", notes=["(주) 1. 첫 풀이입니다."])
    assert checks(p) == ["지급사유 본문이 보장개시일을 가리키는데 면책일수가 0"]
    assert checks(p, 보장개시일=name.strip("'").replace("\n", " "), 모름=[{"칸": "면책일수", "이유": "풀이에 날수가 없음"}]) == []


@pytest.mark.parametrize("words", ["보험기간 중 보장개시일 이후에", "보험기간중 보장개시일 이후에", "보험기간 중 '보장개시일' 이후에", "이 특약의 보장개시일 이후에", "주계약의 보장개시일 이후에",
                                   "계약일 또는 보장개시일 이후에", "보험기간 중"])
def test_a_start_without_a_name_is_not_marked(words):
    assert checks(piece(f"피보험자가 {words} 가나로 진단된 경우")) == []


@pytest.mark.parametrize("particle", ["은", "는"])
def test_a_sentence_that_defines_the_start_is_not_a_reference(particle):
    """"가나 보장개시일은 …"은 뜻을 정하는 말이라 보장개시일을 가리키는 것으로 세지 않는다(_SPACED_START). 조사가 다르면 센다."""
    said = "피보험자가 가나 보장개시일{} 바꾼 날인 계약에서 가나로 진단된 경우"
    assert checks(piece(said.format(particle))) == []
    assert checks(piece(said.format("이"))) == ["지급사유 본문이 보장개시일을 가리키는데 면책일수가 0"]


def test_the_spaced_name_is_read_only_for_this_company():
    p = piece("보험기간 중 가나 보장개시일 이후에 가나로 진단된 경우")
    for layout in (B.NHLIFE, B.KYOBO, B.SAMSUNGLIFE, OFF, None):
        assert checks(p, layout) == [], layout


def test_the_row_without_waiting_is_not_marked_by_the_spaced_name_of_the_other_target():
    both = "보험기간 중 가나 보장개시일 이후에 '가암'으로 진단된 경우이거나, 이 특약의 보험기간 중 '나암'으로 진단된 경우"
    assert checks(piece(f"{both}\n· 가암")) and checks(piece(f"{both}\n· 나암")) == []


def test_each_row_of_a_shared_reason_has_the_waiting_of_its_own_target():
    """지급사유 하나에 면책이 있는 대상과 없는 대상을 함께 적고 구분 칸으로 행을 나눈 표. 행마다 제 대상 쪽의 보장개시일만 본다."""
    both = "보험기간 중 가나보장개시일 이후에 '가암'으로 진단된 경우이거나, 이 특약의 보험기간 중 '나암(다암 제외)' 또는 '라암'으로 진단된 경우"
    waits = {"면책일수": 77, "보장개시일": "가나보장개시일"}
    first, second = piece(f"{both}\n· 가암", notes=[NOTE]), piece(f"{both}\n· 나암(다암 제외), 라암", notes=[NOTE])
    assert checks(first, **waits) == [] and any("면책일수가 0" in x for x in checks(first))
    assert checks(second) == [] and checks(second, **waits) == ["낱말없음: 보장개시일"]
    # 구분이 없거나 대상이 양쪽에 다 나오면 지급사유 전체를 본다
    for reason in (both, f"{both.replace('라암', '가암')}\n· 가암", f"{both}\n· 마암"):
        assert RR.own_subject(piece(reason).covers[0]).reason == reason
    # 다른 회사는 이름이 있는 보장개시일을 가리키는 지급사유 전체를 그대로 본다
    [other] = nhlife.with_starts([second], B.NHLIFE)
    assert any("면책일수가 0" in x for x in RR.machine_checks(other.covers[0], RATIO, other)[1])


def test_an_unnamed_start_has_no_waiting():
    p = piece("보험기간 중 보장개시일 이후에 마바로 진단된 경우", notes=[NOTE])
    assert checks(p) == []
    assert checks(p, 면책일수=77, 보장개시일="가나보장개시일") == ["낱말없음: 보장개시일"]


# ---------------------------------------------------------------------------
# 재해 예외, 감액대상, 한도, 대상
# ---------------------------------------------------------------------------

FULL = "(주) 1. 첫 풀이입니다.\n2. '1년 미만'은 계약일부터 센 기간을 말하며, 재해로 가나한 때에는 보험가입금액의 100%로 봅니다.\n3. 끝 풀이입니다."
ACCIDENT = [{"대상": "재해", "자리": "주석"}]


def test_the_accident_exception_is_cut_out_of_the_note_and_asked_for():
    p = piece(amount=CUT, notes=[FULL])
    value = {"감액": HALF, "감액예외": ACCIDENT}
    assert checks(p, **value) == []
    [ready] = nhlife.with_starts([p], LAYOUT)
    assert RR.exception_cell({**RATIO, **value}, p.covers[0], ready) == ("재해로 가나한 때에는 보험가입금액의 100%로 봅니다", [])
    assert any("감액예외에 재해가 없음" in x for x in checks(p, 감액=HALF))
    assert checks(p, OFF, **value) and checks(p, OFF, 감액=HALF) == []             # 다른 회사의 형식에서는 인정하지도 표시하지도 않는다


@pytest.mark.parametrize("note", ["(주) 1. 재해 이외의 원인으로 가나한 때에는 보험가입금액의 100%로 봅니다.", "(주) 1. 재해로 사망한 경우에는 적립액을 지급합니다.",
                                  "(주) 1. 첫 풀이입니다."])
def test_other_sentences_are_not_an_accident_exception(note):
    p = piece(amount=CUT, notes=[note])
    assert any("구절없음: 감액예외 재해" in x for x in checks(p, 감액=HALF, 감액예외=ACCIDENT))
    assert checks(p, 감액=HALF) == []


def test_an_exception_that_names_its_covers_is_asked_only_of_them():
    note = "(주) 1. 다만, 1년이 안 되어 '재해'로 가나한 때에는 가나보험금(1종)을 보험가입금액의 100%로 봅니다."
    p = piece(amount=CUT, notes=[note], names=("가나보험금(1종)", "가나보험금(2종)"))
    assert any("감액예외에 재해가 없음" in x for x in checks(p, 감액=HALF))
    assert checks(p, cover=1, 감액=HALF) == []


@pytest.mark.parametrize("amount, target", [
    ("보험가입금액의100% (다만, '가암' 및 '나암'의경우 계약일로부터 1년미만 가나시 50%)", "'가암' 및 '나암'"),
    ("보험가입금액의 100% (다만, 처음 1년 미만에 '재해' 이외의 원인으로 가나시 50%)", "'재해' 이외의 원인")])
def test_a_cut_for_some_cases_asks_for_its_target(amount, target):
    p = piece(amount=amount)
    assert any("감액대상이 비어 있음" in x for x in checks(p, 감액=HALF))
    assert checks(p, 감액=HALF, 감액대상=target) == []
    assert checks(p, OFF, 감액=HALF) == []


def test_limits_written_with_the_object_particle():
    p = piece("피보험자가 가나한 경우(동일한 다라병당 1회를 한도로 함)")
    one = [{"앞말": "없음", "수": 1, "단위": "회"}]
    assert checks(p, 한도=one) == [] and checks(p, OFF, 한도=one)
    assert any("한도가 비어 있음" in x for x in checks(p))
    [ready] = nhlife.with_starts([p], LAYOUT)
    assert RR.limit_phrase(one[0], p.covers[0], ready) == "동일한 다라병당 1회를 한도로 함"
    yearly = piece("피보험자가 가나한 경우(연간 1회를 한도로 지급)")
    assert any("구절없음: 한도" in x for x in checks(yearly, 한도=one))               # 앞말을 빠뜨린 한도는 받지 않는다
    [ready] = nhlife.with_starts([piece("치료를 받은 경우 (다만, 최초 1회에 한해서 지급)")], LAYOUT)
    assert RR.limit_phrase({"앞말": "최초", "수": 1, "단위": "회"}, ready.covers[0], ready) == "최초 1회에 한해서"


def test_a_short_target_is_not_found_inside_a_longer_name():
    """대상 "암" 뒤에 제외 단서가 붙었는지 볼 때 "나선암(중증나선암 제외)"의 꼬리를 세지 않는다. 제 낱말 뒤의 단서는 그대로 표시한다."""
    p = piece("피보험자가 '암' 또는 '나선암(중증나선암 제외)'으로 진단된 경우\n· 암", names=("가나보험금", "가나보험금"))
    assert checks(p, 대상="암") == [] and checks(p, OFF, 대상="암")
    assert any("제외" in x for x in checks(p, 대상="나선암"))


def test_the_base_amount_is_the_yearly_cap_in_the_name():
    """기준 가입금액 줄이 없는 금액 표는 이름의 연간 한도가 기준이다. 지급액과 같은 수를 기준으로 적으면 숫자 대조로는 잡히지 않는다."""
    p = piece(amount="1,000만원", names=("가나치료비보험금(연간 3천만원 한도)",))
    paid = {"꼴": "금액", "지급률": None, "지급액만원": 1000}
    assert checks(p, 기준가입금액만원=3000, **paid) == []
    assert any("연간 한도 3천만원" in x for x in checks(p, 기준가입금액만원=1000, **paid))
    assert checks(p, OFF, 기준가입금액만원=1000, **paid) == []
    plain = piece(amount="1,000만원", names=("가나치료비보험금",))          # 이름에 한도가 없으면 보지 않는다
    assert checks(plain, 기준가입금액만원=1000, **paid) == []


# ---------------------------------------------------------------------------
# 가입조건 검사와 적재 스크립트
# ---------------------------------------------------------------------------

def table(formula, high):
    line = {"쪽": 2, "성별": "구분없음", "보험기간": "80세만기", "납입기간": "20년납", "최저나이": 17, "최고나이": high, "최고나이식": formula}
    return {"표": "기본계약", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line], "한도": []}


@pytest.mark.parametrize("text", ["만 17세 ~ Min(65, (80 - 납입기간))세", "만 17세 ~ Min(65, 80-납입기간)세"])
def test_an_age_formula_with_its_cap_first(text):
    pages = {"사업방법서": {2: f"1) 주계약\n80세만기 | 20년납 | {text}"}}
    assert RC.machine_checks(table("MIN(80-납입기간,65)", 60), pages, org="MIRAEASSET") == ([], [])
    assert RC.machine_checks(table("MIN(80-납입기간,65)", 60), pages, org="NHLIFE")[0]
    assert RC.machine_checks(table("MIN(79-납입기간,65)", 59), pages, org="MIRAEASSET")[0]          # 쪽에 없는 식
    assert RC.machine_checks(table("MIN(80-납입기간,55)", 55), pages, org="MIRAEASSET")[0]          # 상한이 다르다


def test_loaders_ask_for_the_local_pieces():
    for module in (L, LC):
        with pytest.raises(SystemExit):
            module.parse(["--docs", "out", "--org", "miraeasset"])
        assert module.parse(["--docs", "out", "--org", "miraeasset", "--pieces", "p"]).pieces == Path("p")
        assert module.parse(["--docs", "out", "--org", "nhlife"]).pieces is None


def test_method_text_is_read_from_the_pieces_folder(tmp_path):
    """사업방법서 본문도 그림이라 가입나이 표의 쪽 글자를 추출 단위 폴더에서 읽는다. 이 회사 형식에서만이고, 같은 문서(해시)를 쓰는 코드의 파일을 찾는다."""
    (tmp_path / f"A2{LC.METHOD_SUFFIX}").write_text(json.dumps({"7": "주계약"}), encoding="utf-8")
    index = [{"상품코드": c, "해시": "h", "문서": "사업방법서"} for c in ("A1", "A2")]

    class V:
        method = {"해시": "h", "저장이름": "m"}

    assert LC.Summaries(tmp_path, {"상품": []}, LAYOUT, tmp_path, index).method_pages(V) == {7: "주계약"}
    assert LC.Summaries(tmp_path, {"상품": []}, B.NHLIFE, tmp_path, index).method_pages(V) == {}
    assert LC.Summaries(tmp_path, {"상품": []}, LAYOUT, None, index).method_pages(V) == {}
    V.method = {"해시": "다른 문서"}
    assert LC.Summaries(tmp_path, {"상품": []}, LAYOUT, tmp_path, index).method_pages(V) == {}
