"""초기 적재 주계약 가입조건 두 판독의 꼴 검사, 견줌, 기계 검사, 행 만들기. 쪽 글자와 표는 지어낸 것이다."""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_condition_readers as script  # noqa: E402
from postlife import ids  # noqa: E402
from postlife.extract import reader_conditions as RC  # noqa: E402
from postlife.validate import check_rows  # noqa: E402

ORG = "GANA"
NAMES = ["2형 1종 가가간편형", "2형 1종 나나간편형"]
VIDS = [ids.variant_id(ORG, "X1", n) for n in NAMES]

# 지어낸 쪽 글자. 5쪽은 1형 표, 6쪽은 2형 표(식으로 적은 최고나이), 9쪽은 가입한도
PAGES = {
    "사업방법서": {
        5: "[가나건강보험-1형(지급형)]\n순번 보장 보험기간 납입기간 가입나이\n·기본계약(가나보장)\n"
           "80세만기 20년납 0세∼70세\n30년납 0세∼60세",
        6: "[가나건강보험-2형(미지급형)]\n순번 보장 보험기간 납입기간 가입나이\n·기본계약(가나보장)\n"
           "20년납 20세~(76-납\n80세만기\n30년납 입기간)세\n"
           "90세만기 20년납 20세~(86-납\n30년납 입기간)세",
        9: "가. 기본계약 가입한도\n15세~60세 1,000만원\n61세 이상 500만원",
    },
}


def task() -> dict:
    return {
        "형식": RC.TASK_FORMAT, "일감": "X1_간편", "기관코드": ORG, "쪽범위": [3, 10],
        "사업방법서": {}, "상품요약서": {},
        "종형": [{"종형ID": vid, "공시상품코드": "X1", "종형명": name} for vid, name in zip(VIDS, NAMES)],
    }


def line(term: str, pay: str, lo: int, hi: int, formula: str = "", page: int = 6, sex: str = "구분없음") -> dict:
    return {"쪽": page, "성별": sex, "보험기간": term, "납입기간": pay, "최저나이": lo, "최고나이": hi, "최고나이식": formula}


def reading(who: str = "sonnet", **table_changes) -> dict:
    table = {
        "표": "가", "근거쪽": 6, "근거낱말": ["2형", "미지급형"],
        "줄": [line("80세만기", "20년납", 20, 56, "76-납입기간"), line("80세만기", "30년납", 20, 46, "76-납입기간"),
               line("90세만기", "20년납", 20, 66, "86-납입기간"), line("90세만기", "30년납", 20, 56, "86-납입기간")],
        "한도없음": True, "한도": [], "모름": [],
    }
    table.update(table_changes)
    return {"형식": RC.FORMAT, "일감": "X1_간편", "판독자": who, "표": [table],
            "종형": [{"종형ID": vid, "표": "가", "모름": []} for vid in VIDS]}


def test_variant_entries_make_ids_like_variants_build():
    targets = {"기관코드": ORG, "상품": [{"비교역할구분": "정밀비교", "환급유형": "표준형", "종형": [
        {"공시상품코드": "X1", "종형명": NAMES[0], "심사유형": "간편심사", "간편고지약칭": "3.1.5"},
        {"공시상품코드": "Y2", "종형명": "일반형", "심사유형": "일반심사", "간편고지약칭": "일반", "비교역할구분": "관문전용"}]}]}
    got = RC.variant_entries(targets, ["Y2", "X1"])
    assert [e["종형ID"] for e in got] == [ids.variant_id(ORG, "Y2", "일반형"), VIDS[0]]
    assert got[0]["비교역할구분"] == "관문전용" and got[1]["비교역할구분"] == "정밀비교"


def test_task_with_a_wrong_variant_id_is_rejected():
    t = task()
    assert RC.check_task(t) == []
    t["종형"][0]["종형ID"] = "GANA_X1_000000"
    assert any("종형ID" in p for p in RC.check_task(t))


def test_clean_reading_passes_the_format_check():
    assert RC.check_file(task(), reading()) == []


def test_format_check_catches_bad_values_missing_variants_and_long_words():
    bad = reading(근거낱말=["가" * 21])
    bad["표"][0]["줄"].append(line("80세만기", "20년납", 15, 59))          # 같은 열쇠의 줄이 두 번
    bad["표"][0]["줄"].append(line("80세 만기", "20년", 15, 59))           # 납입기간 꼴이 아님
    bad["표"][0]["줄"].append({**line("90세만기", "10년납", 15, 79), "성별": "남"})
    problems = "\n".join(RC.check_file(task(), bad))
    assert "근거낱말" in problems and "두 번" in problems and "납입기간이" in problems and "성별이" in problems
    one = reading()
    one["종형"].pop()
    assert any("판독이 없는 종형 1개" in p for p in RC.check_file(task(), one))
    both = reading(한도=[{"쪽": 9, "문서": "사업방법서", "최저나이": 15, "최고나이": 60, "최고금액만원": 1000}])
    assert any("한도없음이 참인데" in p for p in RC.check_file(task(), both))
    blank = reading(한도없음=False)
    assert any("한도없음이 거짓인데" in p for p in RC.check_file(task(), blank))


def test_variant_without_a_table_needs_a_reason():
    r = reading()
    r["종형"][1] = {"종형ID": VIDS[1], "표": ""}
    assert any("모름에 이유가 없음" in p for p in RC.check_file(task(), r))
    r["종형"][1]["모름"] = [{"칸": "표", "이유": "이 간편형의 표를 찾지 못함"}]
    assert RC.check_file(task(), r) == []


def test_same_readings_with_clean_checks_are_confirmed():
    result = RC.compare_task(task(), {"sonnet": reading(), "opus": reading("opus")}, ["sonnet", "opus"], PAGES)
    assert [x["자동판정"] for x in result["줄"]] == [RC.CONFIRMED, RC.CONFIRMED]
    first = result["줄"][0]
    assert first["일치"] == {"줄": RC.SAME, "한도": RC.SAME, "근거쪽": RC.SAME}
    assert first["기계검사"]["sonnet"] == {"문제": [], "표시": []}


def test_a_different_age_or_missing_line_needs_judgement():
    other = reading("opus")
    other["표"][0]["줄"][0]["최고나이"] = 66
    other["표"][0]["줄"][0]["최고나이식"] = "86-납입기간"
    other["표"][0]["줄"].pop()
    result = RC.compare_task(task(), {"sonnet": reading(), "opus": other}, ["sonnet", "opus"], PAGES)
    x = result["줄"][0]
    assert x["자동판정"] == RC.NEEDS_JUDGE and x["일치"]["줄"] == RC.DIFF
    assert "구분없음/80세만기/20년납: 20~56세와 20~66세" in x["다른줄"]
    assert "구분없음/90세만기/30년납: 한쪽에만 있음" in x["다른줄"]
    # 둘째 판독의 식은 숫자가 맞게 계산됐지만 86은 80세만기 줄의 식이 아니다. 식의 숫자는 그 쪽에 있으므로 다름으로만 잡힌다
    assert "판정필요" in script.summary([result])


def test_machine_checks_catch_numbers_not_on_the_page_and_wrong_formula():
    t = reading()["표"][0]
    t["줄"][0]["최고나이"] = 55                                   # 76 - 20 = 56이 아님
    t["줄"][1]["최고나이식"] = ""                                 # 식 없이 적은 46세는 6쪽에 없다
    t["줄"][2]["최저나이"] = 16
    t["근거낱말"] = ["3형"]
    problems, marks = RC.machine_checks(t, PAGES, [3, 10])
    text = "\n".join(problems)
    assert "식으로 계산한 56세와 다름" in text
    assert "최고나이 46세가 6쪽에 없음" in text
    assert "최저나이 16세가 6쪽에 없음" in text
    assert "근거낱말 '3형'" in text
    assert marks == []


def test_lower_age_written_as_a_range_is_found_on_the_page():
    # 우체국 사업방법서는 가입나이를 "만15~70세"처럼 범위로 적는다. 앞 숫자에는 "세"가 붙지 않는다
    assert RC._age_in(15, "가입나이 만15~70세 전기납")
    assert RC._age_in(70, "가입나이 만15~70세 전기납")
    assert RC._age_in(51, "51∼60세 10, 15, 20년납") and RC._age_in(19, "만19 ~ 60세")
    assert not RC._age_in(5, "만15~70세")                      # 15의 끝자리 5는 아니다
    assert not RC._age_in(15, "15년납, 20~70세")               # 납입기간의 15는 나이가 아니다
    assert not RC._age_in(15, "2015~2070세")


def test_upper_age_from_a_restriction_sentence_is_found_on_the_page():
    # "50세이상 가입자의 경우 80세만기 5년납에 한하여 가입가능"이면 그 밖의 줄의 최고나이는 49세다. 49세라는 글자는 쪽에 없다
    text = "가입나이 만15~60세 주) 50세이상 가입자의 경우 80세만기 5년납에 한하여 가입가능"
    assert not RC._age_in(49, text) and RC._age_cap_in(49, text)
    assert not RC._age_cap_in(48, text) and not RC._age_cap_in(50, text)
    assert not RC._age_cap_in(49, "150세이상") and not RC._age_cap_in(49, "50세 미만")


def test_machine_checks_mark_pages_and_impossible_ages():
    t = reading()["표"][0]
    t["줄"] = [line("80세만기", "20년납", 0, 70, page=5), line("80세만기", "30년납", 61, 60, page=5)]
    problems, marks = RC.machine_checks(t, PAGES, [6, 10])
    assert any("최저나이 61세가 최고나이 60세보다 큼" in p for p in problems)
    assert any("쪽 범위 밖" in m for m in marks) and any("근거쪽 6쪽보다 앞" in m for m in marks)
    t["줄"] = [line("80세만기", "20년납", 0, 80, page=6)]
    assert any("만기 나이 이상" in p for p in RC.machine_checks(t, PAGES)[0])


def test_title_words_that_point_to_another_type_are_marked():
    """두 판독이 같은 잘못된 형의 표를 골라도 근거낱말의 형 번호가 종형명과 다르면 확정하지 않는다."""
    wrong = {"근거쪽": 5, "근거낱말": ["1형", "지급형"],
             "줄": [line("80세만기", "20년납", 0, 70, page=5), line("80세만기", "30년납", 0, 60, page=5)]}
    a, b = reading(**wrong), reading("opus", **wrong)
    assert RC.machine_checks(a["표"][0], PAGES) == ([], [])
    result = RC.compare_task(task(), {"sonnet": a, "opus": b}, ["sonnet", "opus"], PAGES)
    x = result["줄"][0]
    assert x["일치"]["줄"] == RC.SAME and x["자동판정"] == RC.NEEDS_JUDGE
    assert "근거: 근거낱말 '1형'의 형이나 종 번호가 종형명에 없음" in x["기계검사"]["sonnet"]["표시"]
    assert RC.title_marks({"근거낱말": ["다라형"]}, NAMES[0]) == ["근거: 근거낱말이 종형명에 하나도 없음"]
    assert RC.title_marks({"근거낱말": ["2형", "미지급형"]}, NAMES[0]) == []


def test_missing_page_text_blocks_confirmation():
    result = RC.compare_task(task(), {"sonnet": reading(), "opus": reading("opus")}, ["sonnet", "opus"], None)
    assert all(x["자동판정"] == RC.NEEDS_JUDGE for x in result["줄"])
    assert any("글자가 없어" in p for p in result["줄"][0]["기계검사"]["sonnet"]["문제"])


def test_limits_are_checked_against_the_page_and_compared():
    limits = [{"쪽": 9, "문서": "사업방법서", "최저나이": 15, "최고나이": 60, "최저금액만원": None, "최고금액만원": 1000},
              {"쪽": 9, "문서": "사업방법서", "최저나이": 61, "최고나이": None, "최고금액만원": 500}]
    a = reading(한도없음=False, 한도=limits)
    assert RC.machine_checks(a["표"][0], PAGES) == ([], [])
    wrong = copy.deepcopy(limits)
    wrong[1]["최고금액만원"] = 700
    wrong[1]["최저나이"] = 60                                        # 앞 구간과 겹친다
    problems = RC.machine_checks(reading(한도없음=False, 한도=wrong)["표"][0], PAGES)[0]
    assert any("700" in p for p in problems) and any("겹침" in p for p in problems)
    result = RC.compare_task(task(), {"sonnet": a, "opus": reading("opus")}, ["sonnet", "opus"], PAGES)
    assert result["줄"][0]["일치"]["한도"] == RC.DIFF


def test_amount_without_won_and_formula_with_premium_word_are_found_on_the_page():
    # 지어낸 쪽 글자. 생명보험사 문서는 금액을 "4,900만"처럼 "원"을 빼고 적거나, 식의 기간 앞에 "보험료"를 붙여 적는다
    pages = {"사업방법서": {2: "[가나보험 나이표]\n10년납\n90세만기 20년납\n"
                               "주계약(가나보험) 만20세~(85-보험료 납입기간)세"},
             "상품요약서": {4: "[가나보험 금액]\n하한 300만원, 상한 2억원\n선택계약을 더하면 4,900만 까지\n"
                               "가나보험은 5천만원 미만"}}
    table = {"표": "공통", "근거쪽": 2, "근거낱말": ["주계약"],
             "줄": [line("90세만기", "10년납", 20, 75, "85-납입기간", page=2),
                    line("90세만기", "20년납", 20, 65, "85-납입기간", page=2)],
             "한도없음": False,
             "한도": [{"쪽": 4, "문서": "상품요약서", "최저나이": 0, "최고나이": None, "보험기간": "", "납입기간": "",
                     "최저금액만원": 300, "최고금액만원": 4900}], "모름": []}
    assert RC.machine_checks(table, pages, [2, 5]) == ([], [])
    # 글자에 없는 금액과 식의 숫자는 그대로 문제로 잡힌다. "미만"의 "만"을 금액으로 읽지 않는다
    wrong = copy.deepcopy(table)
    wrong["한도"][0]["최고금액만원"] = 4800
    wrong["줄"][0]["최고나이식"] = "95-납입기간"
    wrong["줄"][0]["최고나이"] = 85
    problems = RC.machine_checks(wrong, pages, [2, 5])[0]
    assert any("4800" in p for p in problems) and any("'95-납…'" in p for p in problems)
    assert not RC._money_in(5, pages["상품요약서"][4])


def test_min_formula_end_age_formula_and_slash_joined_periods_are_checked():
    # 지어낸 쪽 글자. 손해보험사 문서는 최고나이를 "MIN(85-납입기간,70)"이나 "(보험기간-납입기간)"으로 적고,
    # 보험기간과 납입기간을 "90세/95세/100세만기", "10/15/20/25/30년납"처럼 한 칸에 이어 적는다(쪽 글자에서는 다른 칸과 섞인다)
    pages = {"사업방법서": {
        2: "가) 기본계약\n구 분 보험기간 납입기간 가입나이\n80세만기 10년납 만15세 ~ (80-납입기간)세\n"
           "15년납 만15세 ~\n가나사망 90세만기\n20년납 MIN(85-납입기간,70)세",
        3: "구 분 보험기간 보험료 납입기간 가입나이\n만15세~\n90세/95세/ 10/15/20/\n"
           "기본계약 가나사망(간편) 20/25/30년납 (보험기간-납입\n100세만기 25/30년납\n기간)세"}}
    capped = {"표": "가", "근거쪽": 2, "근거낱말": ["기본계약"],
              "줄": [line("90세만기", "10년납", 15, 70, "MIN(85-납입기간,70)", page=2),
                     line("90세만기", "20년납", 15, 65, "min(85-납입기간, 70)", page=2)],
              "한도없음": True, "한도": [], "모름": []}
    assert RC.check_table(capped) == []
    assert RC.machine_checks(capped, pages, [2, 3]) == ([], [])
    ended = {"표": "나", "근거쪽": 3, "근거낱말": ["간편"],
             "줄": [line("95세만기", "15년납", 15, 80, "보험기간-납입기간", page=3),
                    line("100세만기", "30년납", 15, 70, "보험기간-납입기간", page=3)],
             "한도없음": True, "한도": [], "모름": []}
    assert RC.check_table(ended) == []
    assert RC.machine_checks(ended, pages, [2, 3]) == ([], [])
    # 상한을 빼고 계산한 값, 쪽에 없는 상한, 빗금 목록에 없는 기간, 만기 나이가 없는 보험기간은 문제로 잡힌다
    wrong = copy.deepcopy(capped)
    wrong["줄"][0]["최고나이"] = 75
    wrong["줄"][1]["최고나이식"] = "MIN(85-납입기간,60)"
    wrong["줄"][1]["최고나이"] = 60
    problems = RC.machine_checks(wrong, pages, [2, 3])[0]
    assert any("75세가 식으로 계산한 70세와 다름" in p for p in problems)
    assert any("상한 60이 2쪽에 없음" in p for p in problems)
    other = copy.deepcopy(ended)
    other["줄"][0]["보험기간"] = "85세만기"
    other["줄"][1]["납입기간"] = "12년납"
    other["줄"][1]["보험기간"] = "20년만기"
    problems = RC.machine_checks(other, pages, [2, 3])[0]
    assert any("보험기간 '85세만기'이 3쪽에 없음" in p for p in problems)
    assert any("납입기간 '12년납'이 3쪽에 없음" in p for p in problems)
    assert any("식이 빼는 납입기간의 햇수를 읽을 수 없음" in p for p in problems)
    assert RC.check_line(line("90세만기", "10년납", 15, 70, "MAX(85-납입기간,70)")) != []


def test_comma_joined_periods_are_read_as_a_list():
    # 지어낸 쪽 글자. 우체국 사업방법서는 만기 나이 여럿을 "90,100세만기"처럼 쉼표로 이어 한 칸에 적는다. 쉼표를 그냥 떼면
    # "90100세만기"가 되어 "90세만기"를 찾지 못한다. 금액의 쉼표("1,000만원")는 그대로 뗀다
    pages = {"사업방법서": {2: "구 분 보험기간 납입기간 가입나이\n주계약 가나건강 90,100세만기 10, 15, 20년납 만15세 ~ 60세"}}
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"],
             "줄": [line("90세만기", "10년납", 15, 60, page=2), line("100세만기", "20년납", 15, 60, page=2)],
             "한도없음": True, "한도": [], "모름": []}
    assert RC.check_table(table) == []
    assert RC.machine_checks(table, pages, [2, 2]) == ([], [])
    other = copy.deepcopy(table)
    other["줄"][0]["보험기간"] = "95세만기"
    other["줄"][1]["납입기간"] = "25년납"
    problems = RC.machine_checks(other, pages, [2, 2])[0]
    assert any("보험기간 '95세만기'이 2쪽에 없음" in p for p in problems)
    assert any("납입기간 '25년납'이 2쪽에 없음" in p for p in problems)
    assert RC._flat("90,100세만기 1,000만원") == "90/100세만기1000만원"
    assert RC._money_in(1000, "보험가입금액 1,000만원 90,100세만기")
    assert not RC._period_in("90세만기", RC._flat("가입금액 90,100만원 100세만기"))
    # 가운뎃점으로 앞 숫자와 이어진 숫자, 줄이 바뀐 뒤의 숫자는 기간 나열이 아니다(지어낸 쪽 글자)
    dotted = {"사업방법서": {2: "구 분 보험기간 납입기간 가입나이\n주계약 간편고지유형355·5, 30년만기 10년납 만15세 ~ 60세"}}
    five = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line("5년만기", "10년납", 15, 60, page=2)],
            "한도없음": True, "한도": [], "모름": []}
    assert any("보험기간 '5년만기'이 2쪽에 없음" in p for p in RC.machine_checks(five, dotted, [2, 2])[0])
    assert "/" not in RC._flat("보장 1~9,\n90세만기") and "/" not in RC._flat("1~9, 90세만기")


def _limit(lo, hi, high):
    return {"쪽": 3, "문서": "사업방법서", "최저나이": lo, "최고나이": hi, "보험기간": "", "납입기간": "", "최저금액만원": 500,
            "최고금액만원": high}


def _limit_problems(text, *limits):
    pages = {"사업방법서": {2: "주계약 가나건강 80세만기 10년납 만15세 ~ 65세", 3: text}}
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line("80세만기", "10년납", 15, 65, page=2)],
             "한도없음": False, "한도": list(limits), "모름": []}
    return RC.machine_checks(table, pages, [2, 3])[0]


def test_limit_upper_age_from_a_restriction_sentence_is_found_on_the_page():
    # 지어낸 쪽 글자. 한도가 "61세 이상" 단서로만 나뉘면 앞 구간의 상한 60은 "60세"라는 글자로 없다
    text = "주계약 한도 500만원 ~ 2,000만원 단, 61세 이상 가입자는 500만원~1,000만원"
    assert _limit_problems(text, _limit(0, 60, 2000), _limit(61, None, 1000)) == []


def test_limit_ages_other_than_the_upper_age_need_their_own_text():
    text = "주계약 한도 500만원 ~ 2,000만원 단, 61세 이상 가입자는 500만원~1,000만원"
    # 하한 나이는 한 살 위의 "이상" 글자로 인정하지 않는다
    assert _limit_problems(text, _limit(60, None, 1000)) == ["한도: 한도 1 나이 60세가 사업방법서 3쪽에 없음"]
    # 상한이라도 한 살 위가 아니면 문제다
    for age in (59, 62):
        assert _limit_problems(text, _limit(0, age, 2000)) == [f"한도: 한도 1 나이 {age}세가 사업방법서 3쪽에 없음"]
    # "61세"만 있고 "이상"이 없으면 상한의 근거가 아니다
    assert _limit_problems(text.replace("이상", "미만"), _limit(0, 60, 2000)) == ["한도: 한도 1 나이 60세가 사업방법서 3쪽에 없음"]


def test_comma_joined_years_without_a_unit_word_are_read_as_a_list():
    # 지어낸 쪽 글자. 보험기간 열이 "5, 15, 25년"처럼 단위 "년"으로만 끝난다
    pages = {"사업방법서": {2: "구분 가입나이 보험기간 납입기간\n주계약 18~55세 5, 15, 25년 전기납 월납\n한도 1,000만원"}}
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"],
             "줄": [line(f"{n}년", "전기납", 18, 55, page=2) for n in (5, 15, 25)], "한도없음": True, "한도": [], "모름": []}
    assert RC.check_table(table) == []
    assert RC.machine_checks(table, pages, [2, 2]) == ([], [])
    other = copy.deepcopy(table)
    other["줄"][0]["보험기간"] = "10년"
    assert RC.machine_checks(other, pages, [2, 2])[0] == ["기간: 구분없음/10년/전기납 보험기간 '10년'이 2쪽에 없음"]
    assert RC._flat("10, 20년\n주계약") == "10/20년주계약" and RC._flat("(10, 20년)") == "(10/20년)"


def test_other_number_lists_are_not_read_as_years():
    for text in ("최근 1, 3, 5년 이내", "최근 1, 3, 5년\n이내", "5, 10년간", "5, 10년 갱신형", "5, 10년마다", "3, 5년 경과",
                 "1, 2년도", "1,000만원", "2, 3종", "1, 2회 10년", "1~5, 10년 전기납", "5,\n10년 전기납"):
        assert "/" not in RC._flat(text), text


def test_years_alone_do_not_match_years_followed_by_another_word():
    for text in ("가나특약(10년갱신형)", "10년납", "10/15/20년납", "10년만기", "10년 이내", "10년간", "10년 이상", "10년마다",
                 "10년/20년 갱신형", "110년 전기납", "10/20/30세만기 5년 전기납"):
        assert not RC._period_in("10년", RC._flat(text)), text
    # 닫는 괄호 뒤에 다른 말이 이어지는 나열은 보험기간이 아니다
    for text in ("(최근 1, 3, 5년) 이내", "(최근 1, 3, 5년)\n이내", "(최근 3/5년) 이내", "[1, 3년] 경과"):
        for years in ("1년", "3년"):
            assert not RC._period_in(years, RC._flat(text)), (years, text)
    for text in ("(10, 20, 30년) 전기납", "10, 20, 30년(갱신계약 포함) 전기납"):
        assert RC._period_in("10년", RC._flat(text)) and RC._period_in("20년", RC._flat(text)), text
    for text in ("10년 전기납", "10년 만15세~60세", "10년 0~70세", "10년 일시납", "10/20년 전기납", "10년/20년 전기납", "10년",
                 "가나특약(10년갱신형) 최초계약 10년 간편가입", "최초계약 10년\n갱신계약 5년"):
        assert RC._period_in("10년", RC._flat(text)), text


def test_unknown_in_one_reading_needs_judgement_and_reasons_are_not_stored():
    other = reading("opus", 모름=[{"칸": "한도", "이유": "가입한도 절을 찾지 못함"}])
    result = RC.compare_task(task(), {"sonnet": reading(), "opus": other}, ["sonnet", "opus"], PAGES)
    x = result["줄"][0]
    assert x["일치"]["한도"] == RC.ONE_UNKNOWN and x["자동판정"] == RC.NEEDS_JUDGE
    assert x["opus"]["모름"] == ["한도"]
    assert "찾지 못함" not in json.dumps(x, ensure_ascii=False)


def test_rows_use_the_condition_id_rule_and_split_at_limit_ages():
    limits = [{"쪽": 9, "문서": "사업방법서", "최저나이": 15, "최고나이": 60, "최저금액만원": None, "최고금액만원": 1000},
              {"쪽": 9, "문서": "사업방법서", "최저나이": 61, "최고나이": None, "최고금액만원": 500}]
    value = RC.stored_value(reading(한도없음=False, 한도=limits)["표"][0], {"종형ID": VIDS[0], "표": "가"})
    built = RC.build_rows(task()["종형"], {VIDS[0]: value, VIDS[1]: None})
    assert built.done == [VIDS[0]] and any(VIDS[1] in n for n in built.notes)
    rows = {(r["보험기간구분"], r["납입기간구분"], r["최저가입나이"], r["최고가입나이"]): r for r in built.conditions}
    assert set(rows) == {("80세만기", "20년납", 20, 56), ("80세만기", "30년납", 20, 46),
                         ("90세만기", "20년납", 20, 60), ("90세만기", "20년납", 61, 66),
                         ("90세만기", "30년납", 20, 56)}
    split = rows[("90세만기", "20년납", 61, 66)]
    assert split["조건행ID"] == ids.condition_id(VIDS[0], "90세만기", "20년납", "", "", "61-66")
    assert split["특약ID"] is None and split["성별"] is None and split["구간최대가입금액만원"] == 500
    assert rows[("80세만기", "20년납", 20, 56)]["구간최대가입금액만원"] == 1000
    assert check_rows("sys_가입조건", built.conditions) == {}


def test_rows_keep_sex_and_scope_limits_to_their_period():
    value = {"줄": [line("90세만기", "20년납", 15, 69, sex="남자"), line("90세만기", "20년납", 15, 66, sex="여자"),
                   line("80세만기", "20년납", 15, 59)],
             "한도": [{"최저나이": 0, "최고나이": None, "보험기간": "90세만기", "납입기간": "", "최저금액만원": None,
                     "최고금액만원": 300}]}
    rows = RC.build_rows(task()["종형"][:1], {VIDS[0]: value}).conditions
    male = next(r for r in rows if r["성별"] == "M")
    assert male["조건행ID"] == ids.condition_id(VIDS[0], "90세만기", "20년납", "", "M", "15-69")
    assert male["구간최대가입금액만원"] == 300
    assert next(r for r in rows if r["보험기간구분"] == "80세만기")["구간최대가입금액만원"] is None


def test_final_value_follows_the_verdict():
    line_ = {"판정": "", "sonnet": {"줄": [1]}, "opus": {"줄": [2]}, "판정값": {"줄": [3]}}
    assert RC.final_value(line_, ["sonnet", "opus"]) is None
    assert RC.final_value({**line_, "판정": "확정"}, ["sonnet", "opus"]) == {"줄": [1]}
    assert RC.final_value({**line_, "판정": "opus"}, ["sonnet", "opus"]) == {"줄": [2]}
    assert RC.final_value({**line_, "판정": "수정"}, ["sonnet", "opus"]) == {"줄": [3]}


def test_script_checks_compares_and_writes_values_and_rows(tmp_path, capsys):
    text = tmp_path / "method.json"
    text.write_text(json.dumps({str(k): v for k, v in PAGES["사업방법서"].items()}, ensure_ascii=False), encoding="utf-8")
    t = task()
    t["사업방법서"] = {"글자": str(text)}
    task_path = tmp_path / "X1_간편.json"
    task_path.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
    answers = tmp_path / "reads"
    answers.mkdir()
    for who in ("sonnet", "opus"):
        (answers / f"X1_간편.{who}.json").write_text(json.dumps(reading(who), ensure_ascii=False), encoding="utf-8")

    assert script.main([str(task_path), "--check", str(answers / "X1_간편.sonnet.json")]) == 0
    assert "꼴 문제 없음" in capsys.readouterr().out

    out, rows = tmp_path / "values.jsonl", tmp_path / "rows.jsonl"
    assert script.main([str(task_path), "--answers", str(answers), "--readers", "sonnet", "opus",
                        "--out", str(out), "--rows", str(rows)]) == 0
    printed = capsys.readouterr().out
    assert "자동판정: 확정 2, 판정필요 0" in printed
    values = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [v["판정"] for v in values] == ["확정", "확정"]
    written = [json.loads(x) for x in rows.read_text(encoding="utf-8").splitlines()]
    assert len(written) == 8 and {r["종형ID"] for r in written} == set(VIDS)

    # 판정을 채운 값 파일로 행만 다시 만든다
    values[1]["판정"] = ""
    out.write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in values), encoding="utf-8")
    assert script.main([str(task_path), "--values", str(out), "--readers", "sonnet", "opus", "--rows", str(rows)]) == 0
    assert len(rows.read_text(encoding="utf-8").splitlines()) == 4


# 지어낸 쪽 글자. 납입기간 열의 값에 "납"이 없고, 열 제목이 "보험료 납입기간"이다
PAY_PAGE = ("주계약\n유형 나이 보험기간 보험료 납입기간 금액\n"
            "1형 0~9세 6,12,18년\n25세 만기 700만원\n2형 0~14세 70,95세 만기 6,12,18,24년 월납\n주) 1. 태아도 가입")


def _pay_problems(text, *rows):
    pages = {"사업방법서": {2: text}}
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line(t, p, 0, 9, page=2) for t, p in rows],
             "한도없음": True, "한도": [], "모름": []}
    return RC.machine_checks(table, pages, [2, 2])[0]


def test_pay_periods_listed_without_the_pay_word_are_found_under_the_heading():
    text = PAY_PAGE.replace("25세 만기", "25세만기")
    assert _pay_problems(text, *(("25세만기", f"{n}년납") for n in (6, 12, 18, 24))) == []
    # 나열에 없는 햇수, 나열이 아닌 단일 값은 문제로 남는다
    assert _pay_problems(text, ("25세만기", "8년납")) == ["기간: 구분없음/25세만기/8년납 납입기간 '8년납'이 2쪽에 없음"]
    assert _pay_problems(text, ("25세만기", "2년납")) == ["기간: 구분없음/25세만기/2년납 납입기간 '2년납'이 2쪽에 없음"]
    # 보험기간은 이 표기로 인정하지 않는다
    assert _pay_problems(text, ("6년만기", "전기납"))[0] == "기간: 구분없음/6년만기/전기납 보험기간 '6년만기'이 2쪽에 없음"


def test_pay_period_list_needs_the_heading_and_a_place_inside_the_table():
    terms = ["25세만기"]
    assert RC._pay_list_in("6년납", terms, PAY_PAGE)
    assert not RC._pay_list_in("6년납", terms, PAY_PAGE.replace("납입기간", "납입주기"))      # 열 제목이 없음
    assert not RC._pay_list_in("6년납", terms, "1형 0~9세 6,12,18년\n보험기간 납입기간")       # 열 제목보다 앞
    assert not RC._pay_list_in("6년납", terms, "보험기간 납입기간은 아래와 같음\n6,12,18년")    # 열 제목이 아니라 문장
    assert not RC._pay_list_in("6년납", terms, "납입기간 보험기간\n6,12,18년")                 # 뒤 열이 보험기간
    for end in ("주) 가입 전 6,12,18년", "※ 6,12,18년", "나. 특약\n6,12,18년", "3. 한도\n6,12,18년"):
        assert not RC._pay_list_in("6년납", terms, "보험기간 납입기간\n1형 24년납\n" + end), end
    for row in ("최근 6, 12년 이내", "(최근 6, 12년) 이내", "6, 12년 갱신형", "6, 12년마다", "6,\n12년", "1~6, 12년", "6, 12세"):
        assert not RC._pay_list_in("6년납", terms, "보험기간 납입기간\n" + row), row


def test_a_list_of_insurance_periods_is_not_a_pay_period():
    # 보험기간 열의 나열 뒤에는 납입기간이나 나이가 이어진다
    for row in ("6, 12, 18년 전기납 월납", "6, 12, 18년 일시납", "6, 12, 18년 만15~60세", "6, 12, 18년 7년납", "6, 12, 18년 3, 5년"):
        assert not RC._pay_list_in("6년납", ["25세만기"], "보험기간 납입기간\n" + row), row
    assert RC._pay_list_in("5년납", ["25세만기"], "보험기간 납입기간\n6, 12, 18년 3, 5년")
    # 그 표에 햇수로 적은 보험기간이 있으면 나열이 어느 열의 것인지 가릴 수 없어 인정하지 않는다
    for term in ("6년", "12년만기"):
        assert not RC._pay_list_in("6년납", ["25세만기", term], PAY_PAGE), term


def test_age_zero_may_be_written_as_a_fetus():
    text = "주계약\n가입나이 보험기간 납입기간\n태아 12년만기 전기납"
    pages = {"사업방법서": {2: text}}
    table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line("12년만기", "전기납", 0, 0, page=2)],
             "한도없음": True, "한도": [], "모름": []}
    assert RC.machine_checks(table, pages, [2, 2]) == ([], [])
    # 나이가 0이 아니거나 그 쪽에 "태아"가 없으면 전과 같다
    assert not RC._age_in(1, text) and not RC._age_in(10, text)
    assert RC._age_in(0, "가입나이 0~9세") and not RC._age_in(0, "가입나이 10세") and not RC._age_in(0, "")
    # 공백을 떼어야 "태아"가 되는 글자는 인정하지 않는다
    assert not RC._age_in(0, "건강상태 아닌 경우") and not RC._age_in(0, "상태아님")


# 지어낸 쪽 글자. 보험기간 셀이 "55세"와 "만기", "75세"와 "만기" 두 행으로 나뉘고 그 사이에 같은 표의 다른 셀 글자가 끼어 있다
SPLIT_PAGE = ("주계약\n3년납 40세 38세\n55세 7년납 40세 38세\n월납\n만기 12년납 35세 33세\n"
              "3년납 50세 48세\n75세\n월납 7년납 50세 48세\n만기\n12년납 45세 43세\n주) 1. 만20세부터")


def test_an_end_age_split_over_two_rows_of_a_cell_is_found():
    pages = {"사업방법서": {2: SPLIT_PAGE}}

    def problems(*rows):
        table = {"표": "가", "근거쪽": 2, "근거낱말": ["주계약"], "줄": [line(t, p, 20, hi, page=2) for t, p, hi in rows],
                 "한도없음": True, "한도": [], "모름": []}
        return RC.machine_checks(table, pages, [2, 2])

    assert problems(("55세만기", "3년납", 40), ("55세만기", "12년납", 35), ("75세만기", "7년납", 50)) == ([], [])
    # 표에 없는 만기, 나이로만 나온 숫자, 다른 단위는 문제로 남는다
    for term in ("65세만기", "50세만기", "5세만기", "55년만기", "7년만기"):
        assert f"기간: 구분없음/{term}/3년납 보험기간 '{term}'이 2쪽에 없음" in problems((term, "3년납", 40))[0], term
    # 납입기간에는 이 표기를 쓰지 않는다
    assert problems(("55세만기", "55세납", 40))[0] == ["기간: 구분없음/55세만기/55세납 납입기간 '55세납'이 2쪽에 없음"]


def test_a_split_end_age_needs_rows_of_the_same_table():
    assert RC._split_end_in("55세만기", "55세 7년납 40세\n만기 12년납 35세")
    assert RC._split_end_in("55세만기", "55세\n월납 7년납\n만기")
    for text in ("55세\n월납\n만기환급금 지급",                    # "만기"로 시작하는 다른 낱말
                 "55세\n월납\n만기 시 지급",                       # 표의 행이 아니라 문장
                 "55세\n월납\n만기 40세",                          # 만기 뒤가 납입기간이나 납입주기가 아님
                 "55세 40세\n월납\n만기",                          # 가입나이만 이어지는 행
                 "만55세 7년납\n월납\n만기", "~55세 7년납\n월납\n만기", "55세 이상\n월납\n만기", "55세까지\n월납\n만기",
                 "55세 7년납을 고른 때\n월납\n만기",
                 "55세\n가나 특약\n만기", "55세\n주) 월납\n만기", "55세\n\n만기",      # 사이가 표의 행이 아님
                 "55세\n월납\n7년납\n만기",                        # 두 행보다 멂
                 "만기 7년납\n월납\n55세", "월납\n55세"):           # 순서가 거꾸로이거나 "만기"가 없음
        assert not RC._split_end_in("55세만기", text), text


def test_a_split_end_word_belongs_to_one_head_only():
    # "만기"의 위 세 행에 나이나 햇수로 시작하는 행이 둘이면 어느 것의 만기인지 가릴 수 없다
    for text in ("75세\n55세 7년납\n월납\n만기", "10년\n55세 7년납\n월납\n만기", "10년\n55세 7년납\n만기", "만20세 40세\n55세 7년납\n만기"):
        assert not RC._split_end_in("55세만기", text) and not RC._split_end_in("75세만기", text), text
    # 가까운 행에 다른 만기의 첫 행이 있으면 앞의 나이는 만기가 아니다
    text = "55세 7년납\n월납\n12년납\n75세 7년납\n월납\n만기"
    assert RC._split_end_in("75세만기", text) and not RC._split_end_in("55세만기", text)


@pytest.mark.parametrize("head, marked", [
    ("가. 보통약관", False), ("\x00나.\x00보통약관\x00", False), ("가나보장(기본계약)", False),
    ("보통약관과 특별약관에 따름", True), ("가. 보통약관의 보험기간", True), ("나. 특별약관", True)])
def test_a_table_under_the_common_terms_heading_is_the_main_contract(head, marked):
    """기본계약이라고 적지 않고 "가. 보통약관" 소제목 아래에 가입나이 표를 두는 사업방법서(DB손해보험). 문장 속의 보통약관은 세지 않는다."""
    problems, marks = RC.machine_checks(*terms_table(head), [2, 2], org=RC.TERMS_HEAD_ORG)
    assert problems == [] and bool(marks) is marked


def test_only_db_reads_the_common_terms_heading_as_the_main_contract():
    """소제목 "가. 보통약관"은 DB손해보험 일감에서만 주계약 표시다. 다른 회사 일감과 기관코드가 없을 때는 예전처럼 표시가 나온다."""
    mark = ["기본계약: 2~2쪽에 '기본계약'이나 '주계약' 글자가 없음"]
    assert RC.TERMS_HEAD_ORG == "DB"
    assert RC.machine_checks(*terms_table("가. 보통약관"), [2, 2], org="DB") == ([], [])
    for org in (*OTHERS, RC.RANGE_ORG):
        assert RC.machine_checks(*terms_table("가. 보통약관"), [2, 2], org=org) == ([], mark), org
        assert RC.machine_checks(*terms_table("가. 가나보장(기본계약)"), [2, 2], org=org) == ([], []), org
    assert RC.machine_checks(*terms_table("가. 보통약관"), [2, 2]) == ([], mark)


def test_the_task_tells_the_checks_that_it_is_db():
    """교차 검증(compare_task)이 일감의 기관코드를 넘기므로 같은 추출 결과가 DB손해보험 일감에서만 자동 확정된다."""
    t, pages = terms_table("가. 보통약관")

    def verdicts(org):
        name = "1종(세만기형)"
        vid = ids.variant_id(org, "X1", name)
        job = {**task(), "기관코드": org, "쪽범위": [2, 2], "종형": [{"종형ID": vid, "공시상품코드": "X1", "종형명": name}]}
        files = {who: {**reading(who), "표": [t], "종형": [{"종형ID": vid, "표": t["표"], "모름": []}]} for who in ("sonnet", "opus")}
        result = RC.compare_task(job, files, ["sonnet", "opus"], pages)
        assert result["형식 문제"] == {"sonnet": [], "opus": []}
        return [x["자동판정"] for x in result["줄"]]
    assert verdicts("DB") == [RC.CONFIRMED]
    assert verdicts(ORG) == verdicts("NHFIRE") == [RC.NEEDS_JUDGE]


def terms_table(head):
    """소제목 head 아래에 가입나이 표가 있는 쪽 하나와 그 표의 판독. (표, 쪽 글자)"""
    pages = {"사업방법서": {2: f"1종(세만기형)\n{head}\n보장내용 보험기간 가입나이 납입기간\n80세만기 만15세~(79-납입기간)세 10/20년납"}}
    table = {"표": "세만기", "근거쪽": 2, "근거낱말": ["1종(세만기형)"], "한도없음": True, "한도": [], "모름": [],
             "줄": [{"쪽": 2, "성별": "구분없음", "보험기간": "80세만기", "납입기간": "20년납", "최저나이": 15, "최고나이": 59, "최고나이식": "79-납입기간"}]}
    return table, pages


# 지어낸 쪽 글자. 보험기간 셀이 "55세"와 "만기" 두 행으로 나뉘고, 행마다 납입기간 뒤에 형별, 남녀별 가입나이 범위가 이어진다(NH농협생명 사업방법서의
# 표 형식)
RANGED = ("보험 납입 1형(가형) 2형(나형)\n기간 기간 남자 여자 남자 여자\n7년납 만15세~41세 20세~41세\n55세 12년납 만15세~37세만15세~38세 20세~36세\n"
          "만기 17년납 만15세~33세 20세~33세\n22년납 만15세~28세 20세~28세\n7년납 만15세~61세 20세~61세\n75세 12년납 만15세~57세 20세~57세\n"
          "만기 17년납 만15세~53세 20세~53세\n22년납 만15세~48세 20세~48세")


NH = RC.RANGE_ORG
OTHERS = (None, "", ORG, "EPOST", "KYOBO", "SAMSUNGLIFE", "MERITZ", "HYUNDAI", "KBINSURE", "KBLIFE", "NHFIRE")


def test_an_end_age_split_beside_age_ranges_is_found():
    assert RC._split_range_end_in("55세만기", RANGED) and RC._split_range_end_in("75세 만기", RANGED)
    assert not RC._split_end_in("55세만기", RANGED)                       # 나이 하나만 이어지는 표의 규칙은 이 형식을 읽지 않는다
    assert not RC._split_range_end_in("85세만기", RANGED) and not RC._split_range_end_in("55년만기", RANGED)
    for text in (RANGED.replace("만기 17년납", "17년납"),                      # "만기"가 없음
                 "55세 12년납 만15세~37세\n7년납 만15세~41세\n만기 17년납 만15세~33세",      # 바로 다음 행이 아님
                 "55세 12년납 만15세~37세\n만기 환급금은 없습니다",                    # 표의 행이 아님
                 "55세 이상 만15세~37세\n만기 17년납 만15세~33세"):
        assert not RC._split_range_end_in("55세만기", text), text
    t = ranged_table()
    pages = {"사업방법서": {3: "주계약 " + RANGED}}
    assert RC.machine_checks(t, pages, org=NH) == ([], [])
    assert RC.machine_checks(t, {"사업방법서": {3: pages["사업방법서"][3].replace("\n만기", "\n기타")}}, org=NH)[0]


def test_other_companies_still_report_an_end_age_split_beside_age_ranges():
    """두 행으로 나뉜 만기와 범위 표기는 NH농협생명 일감에서만 인정한다. 같은 쪽 글자라도 다른 회사 일감에서는 예전처럼 문제다."""
    pages = {"사업방법서": {3: "주계약 " + RANGED}}
    missing = [f"기간: 구분없음/{term}/{pay} 보험기간 '{term}'이 3쪽에 없음" for term, pay in (("55세만기", "12년납"), ("75세만기", "17년납"))]
    for org in OTHERS:
        assert RC.machine_checks(ranged_table(), pages, org=org) == (missing, []), org


def test_the_task_tells_the_checks_which_company_it_is():
    """교차 검증(compare_task)이 일감의 기관코드를 기계 검사에 넘긴다. 다른 회사 일감에 같은 추출 결과를 주면 판정 대상으로 남는다."""
    def verdicts(org):
        name = "1형(가형) 표준형"
        vid = ids.variant_id(org, "X1", name)
        job = {**task(), "기관코드": org, "쪽범위": [3, 3], "종형": [{"종형ID": vid, "공시상품코드": "X1", "종형명": name}]}
        files = {who: {**reading(who), "표": [ranged_table()], "종형": [{"종형ID": vid, "표": "가", "모름": []}]} for who in ("sonnet", "opus")}
        result = RC.compare_task(job, files, ["sonnet", "opus"], {"사업방법서": {3: "주계약 " + RANGED}})
        assert result["형식 문제"] == {"sonnet": [], "opus": []}
        return [x["자동판정"] for x in result["줄"]]
    assert verdicts(NH) == [RC.CONFIRMED]
    assert verdicts(ORG) == verdicts("KYOBO") == [RC.NEEDS_JUDGE]


def ranged_table(**changes) -> dict:
    lines = [line("55세만기", "12년납", 15, 37, page=3), line("75세만기", "17년납", 15, 53, page=3)]
    return reading(근거쪽=3, 근거낱말=["1형(가형)"], 줄=lines, **changes)["표"][0]


LIMIT_ROWS = [
    (200, 3000, "주계약 가나보험(무배당)_0000 200~3,000 100", True),
    (200, 300, "주계약 가나보험(무배당)_0000 200~3,000 100", False),          # 둘 다 같아야 한다
    (100, 3000, "주계약 가나보험(무배당)_0000 200~3,000 100", False),
    (None, 3000, "주계약 가나보험(무배당)_0000 200~3,000 100", False),
    (200, 3000, "특약 가나특약(무배당)_0000 200~3,000 100", False),           # 주계약 행이 아님
]


def test_a_main_limit_range_takes_its_unit_from_the_column_head():
    for low, high, row, found in LIMIT_ROWS:
        text = f"라. 한도\n단위\n나눔 가입금액(만원)\n(만원)\n{row}"
        assert RC._main_range_in(low, high, text) is found, row
        assert not RC._main_range_in(low, high, text.replace("가입금액(만원)", "가입금액"))      # 단위가 적히지 않은 표
        limit = {"쪽": 9, "문서": "상품요약서", "최저나이": 0, "최고나이": None, "보험기간": "", "납입기간": "",
                 "최저금액만원": low, "최고금액만원": high}
        t = ranged_table(한도없음=False, 한도=[limit])
        pages = {"사업방법서": {3: "주계약 " + RANGED}, "상품요약서": {9: text}}
        problems, _ = RC.machine_checks(t, pages, org=NH)
        assert (problems == []) is found, row
        # 다른 회사 일감에서는 단위 없는 숫자를 금액으로 인정하지 않는다
        for org in OTHERS:
            missing = [p for p in RC.machine_checks(t, pages, org=org)[0] if p.startswith("한도")]
            assert missing == [f"한도: 한도 1 금액 {x}만원이 상품요약서 9쪽에 없음" for x in (low, high) if x is not None], (org, row)
