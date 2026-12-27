"""급부 표의 행을 특별약관 단위 조각으로 묶기.

시험 자료는 실제 표의 칸 나뉨과 쪽 넘김 모양만 본떠 손으로 만든 행 목록이다. 담보 이름과 문구는 지어낸 것이다.
칸 값의 뜻은 pdfplumber와 같다. None은 병합으로 따로 칸이 없는 자리, ""는 글자가 없는 칸이다.
"""
import json
from dataclasses import replace
from types import SimpleNamespace

import pytest

from postlife.extract import reader_rows as RR
from postlife.extract import tables
from postlife.extract.segment import Block, pages_from_text
from postlife.extract.tables import (
    Cover, Line, PageTable, Rider, applies_to, benefit_pages, benefit_ranges, for_variant, group_riders,
    join_name, join_text, name_key, read_riders, riders_from_json, riders_from_tables, riders_to_json, split_names,
    split_only, squash, table_lines, to_blocks, write_riders,
)

# 머리행은 병합 때문에 세 행으로 갈려 읽힌다. 보장명 칸이 하나인 표와 둘로 갈린 표
HEAD3 = [["보장명", "", "지급금액"], [None, "지급사유", None], [None, "", None]]
HEAD4 = [["보장명", None, "", "지급금액"], [None, None, "지급사유", None], [None, None, "", None]]


def table(page, rows, label="선택계약", open_end=False):
    head = HEAD3 if len(rows[0]) == 3 else HEAD4
    return PageTable(page, head + rows, label, open_end)


# ---------------------------------------------------------------------------
# 칸 글자 잇기
# ---------------------------------------------------------------------------

def test_name_broken_inside_a_word_is_joined_without_space():
    # 줄 끝에 빈칸이 없으면 낱말 가운데서 바뀐 줄이다
    assert join_name("[갱신\n형][간편]\n가나 다라\n마바 수술\n비(1년 감\n액)") == "[갱신형][간편]가나 다라마바 수술비(1년 감액)"


def test_name_broken_between_words_keeps_one_space():
    assert join_name("가나 종합병원 \n입원일당(1일이상) ") == "가나 종합병원 입원일당(1일이상)"


def test_name_drops_trailing_comma_and_space_after_leading_tags():
    assert join_name("가나 진단비(다라 제외), ") == "가나 진단비(다라 제외)"
    assert join_name("[갱신형] \n[간편] \n가나 진단비 \n(1년50%) ") == "[갱신형][간편]가나 진단비 (1년50%)"
    assert join_name(None) == "" and join_name("  \n ") == ""


def test_text_lines_are_joined_into_paragraphs():
    cell = ("보험기간 중 가나다라마\n바사로 진단 확정된 경우 \n(최초 1회한 지급) \n"
            "※ 가나의 보장개시일은 계약일부터 90\n일이 지난날의 다음날임 \n※ 다라는 마바, 사아임 ")
    assert join_text(cell) == ("보험기간 중 가나다라마바사로 진단 확정된 경우 (최초 1회한 지급)\n"
                               "※ 가나의 보장개시일은 계약일부터 90일이 지난날의 다음날임\n"
                               "※ 다라는 마바, 사아임")


def test_amount_lines_keep_list_items_apart():
    assert join_text("- 가나 : \n가입금액의 \n20% \n- 가나 외 \n: \n가입금액의 \n100% ") == \
        "- 가나 : 가입금액의 20%\n- 가나 외 : 가입금액의 100%"
    assert join_text("▷비관혈수\n술 \n: 가입금액 \n▷관혈수술 \n: 가입금액 ") == "▷비관혈수술 : 가입금액\n▷관혈수술 : 가입금액"
    assert join_text("가입금액 \n※ 단, 가나, 다라는 \n가입금액의 20% ") == "가입금액\n※ 단, 가나, 다라는 가입금액의 20%"


def test_blank_line_starts_a_new_paragraph():
    assert join_text("가나 수술을 받은 경우 \n\n· 관혈: 다라 \n\n마바 사아 ") == "가나 수술을 받은 경우\n· 관혈: 다라\n마바 사아"


def test_name_key_ignores_tags_spaces_and_dot_shapes():
    assert name_key("[건강]가나∙다라 진단비(1년50%)") == name_key("가나·다라 진단비 (1년50%),")
    assert name_key("[갱신형][간편]가나 진단비") == "가나진단비"
    assert squash("가 나\nㆍ다") == "가나·다"


def test_names_written_together_in_one_cell_are_split():
    title = "[갱신형][간편]가나 치료비(진단 후 10년, 연간1회한)(1년50%), [갱신형][간편]가나 치료비(진단 후 10년, 연간1회한)(기가입자용)"
    assert split_names(title) == ("[갱신형][간편]가나 치료비(진단 후 10년, 연간1회한)(1년50%)",
                                  "[갱신형][간편]가나 치료비(진단 후 10년, 연간1회한)(기가입자용)")
    # 쉼표가 빠진 채 대괄호 표시가 새로 시작해도 가른다
    assert split_names("[갱신형]가나 치료비(1년50%) [갱신형]다라 치료비(1년50%)") == \
        ("[갱신형]가나 치료비(1년50%)", "[갱신형]다라 치료비(1년50%)")
    # 쉼표 앞이 닫는 괄호가 아니면 이름 하나다
    assert split_names("가나, 다라 양성종양 진단비(연간1회한)") == ("가나, 다라 양성종양 진단비(연간1회한)",)


# ---------------------------------------------------------------------------
# 행을 역할별로 읽기
# ---------------------------------------------------------------------------

def test_header_rows_are_skipped_and_columns_are_found():
    lines = table_lines(table(10, [
        ["가나 수술비", "가나 입원 수술비", "가나로 입원하여 수술을 받은 경우", "가입금액"],
        [None, "가나 통원 수술비", "가나로 통원하여 수술을 받은 경우", "가입금액"],
    ]))
    assert [(l.rider, l.cover, l.amount, l.top) for l in lines] == [
        ("가나 수술비", "가나 입원 수술비", "가입금액", True), (None, "가나 통원 수술비", "가입금액", False)]
    assert all(l.page == 10 and l.label == "선택계약" for l in lines)


def test_single_name_column_has_no_cover_cell():
    (line,) = table_lines(table(10, [["가나 진단비", "가나로 진단 확정된 경우", "가입금액"]]))
    assert (line.rider, line.cover, line.reason) == ("가나 진단비", None, "가나로 진단 확정된 경우")


def test_table_with_other_header_is_not_a_benefit_table():
    assert table_lines(PageTable(10, [["유형", "피보험자"], ["1형", "남자"]])) == []
    assert table_lines(PageTable(10, [["보장명", "지급제한사항"], ["가나 진단비", "다라"]])) == []


def test_cover_name_is_found_in_whichever_name_column_holds_it():
    # 한 쪽 안에서 보장명 칸의 세로선 자리가 달라 보장명 칸이 셋으로 읽히는 표
    head = [["보장명", None, None, "", "지급금액"], [None, None, None, "지급사유", None]]
    lines = table_lines(PageTable(10, head + [
        ["가나 진단비", "가나(중복) 진단비", None, "사유1", "가입금액"],
        ["다라 진단비", None, None, "사유2", "가입금액"],
        ["마바 진단비", None, "마바(위) 진단비", "사유3", "해당 세부보장의 가입금액"],
        [None, None, "마바(간) 진단비", "사유4", None],
    ]))
    assert [(l.rider, l.cover) for l in lines] == [
        ("가나 진단비", "가나(중복) 진단비"), ("다라 진단비", None), ("마바 진단비", "마바(위) 진단비"), (None, "마바(간) 진단비")]
    assert lines[3].amount is None


def test_reason_split_into_several_cells_is_read_as_one():
    head = [["보장명", "", None, "지급금액"], [None, "지급사유", None, None]]
    (line,) = table_lines(PageTable(10, head + [["가나 수술비", "가나 수술을 받은 경우", "다라 목록", "가입금액"]]))
    assert line.reason == "가나 수술을 받은 경우\n다라 목록" and line.amount == "가입금액"


# ---------------------------------------------------------------------------
# 특별약관 단위로 묶기
# ---------------------------------------------------------------------------

def test_each_named_row_is_a_rider_and_merged_rows_are_its_covers():
    riders = riders_from_tables([table(10, [
        ["가나 진단비", None, "가나로 진단 확정된 경우", "가입금액"],
        ["다라 입원·통원 \n수술비(1년 감액) ", "다라 통원 수술비\n(외래) ", "통원하여 수술을 받은 경우", "가입금액"],
        [None, "다라 입원 수술비\n(당일입원 제외) ", "입원하여 수술을 받은 경우", "가입금액의 50%"],
        ["마바 진단비, ", None, "마바로 진단 확정된 경우", "가입금액"],
    ])])
    assert [r.title for r in riders] == ["가나 진단비", "다라 입원·통원 수술비(1년 감액)", "마바 진단비"]
    assert [[c.name for c in r.covers] for r in riders] == [
        ["가나 진단비"], ["다라 통원 수술비(외래)", "다라 입원 수술비(당일입원 제외)"], ["마바 진단비"]]
    assert [c.amount for c in riders[1].covers] == ["가입금액", "가입금액의 50%"]
    assert all((r.first_page, r.last_page, r.label) == (10, 10, "선택계약") for r in riders)


def test_merged_amount_cell_is_filled_down():
    (rider,) = riders_from_tables([table(10, [
        ["가나 통합 진단비", "가나(위) 진단비", "사유1", "해당 \n세부보장의 \n가입금액 "],
        [None, "가나(간) 진단비", "사유2", None],
        [None, "가나(폐) 진단비", "사유3", None],
    ])])
    assert [c.amount for c in rider.covers] == ["해당 세부보장의 가입금액"] * 3


def test_rider_continues_on_next_page_with_its_name_repeated():
    # 쪽이 바뀌면 특별약관 이름이 다시 적히고, 병합된 지급금액 칸은 빈 채로 넘어온다
    riders = riders_from_tables([
        table(10, [["가나 통합 \n진단비 ", "가나(위) 진단비", "보장개시일 이후 가나(위)로 진단 확정된 경우", "해당 세부보장의 가입금액"],
                   [None, "가나(간) 진단비", "보장개시일 이후 가나(간)으로 진단 확정된 경우", None]]),
        table(11, [["가나 통합 \n진단비 ", "가나(폐) 진단비", "보장개시일 이후 가나(폐)로 진단 확정된 경우", ""],
                   [None, "가나(뇌) 진단비", "보장개시일 이후 가나(뇌)로 진단 확정된 경우", None],
                   ["다라 진단비", None, "다라로 진단 확정된 경우", "가입금액"]]),
    ])
    assert [r.title for r in riders] == ["가나 통합 진단비", "다라 진단비"]
    first = riders[0]
    assert [(c.name, c.page) for c in first.covers] == [
        ("가나(위) 진단비", 10), ("가나(간) 진단비", 10), ("가나(폐) 진단비", 11), ("가나(뇌) 진단비", 11)]
    assert {c.amount for c in first.covers} == {"해당 세부보장의 가입금액"}
    assert (first.first_page, first.last_page) == (10, 11)


def test_rider_continues_on_next_page_with_empty_name_cell():
    # 쪽 첫 행의 특별약관 칸이 비어 있고 세부보장 이름이 새로 나오면 앞 특별약관의 다음 세부보장이다.
    # 같은 쪽 아래에서 특별약관 이름이 다시 적혀도 같은 특별약관이다
    riders = riders_from_tables([
        table(10, [["[갱신형][간편]\n가나 수술비 ", "[갱신형][간편]가나 수술비(5대)", "5대 수술을 받은 경우", "가입금액"]]),
        table(11, [["", "[갱신형][간편]가나 수술비(22대)", "22대 수술을 받은 경우", "가입금액"],
                   ["[갱신형][간편]\n가나 수술비 ", "[갱신형][간편]가나 수술비(3대)", "3대 수술을 받은 경우", "가입금액"],
                   [None, "[갱신형][간편]가나 수술비(19대)", "19대 수술을 받은 경우", "가입금액"]]),
    ])
    assert len(riders) == 1 and riders[0].title == "[갱신형][간편]가나 수술비"
    assert [c.name.rsplit("(", 1)[1] for c in riders[0].covers] == ["5대)", "22대)", "3대)", "19대)"]


def test_merged_amount_carried_over_the_page_break_is_inherited():
    # 쪽 첫 행이 새 세부보장인데 지급금액 칸이 비었으면 앞 쪽에서 병합된 칸이 넘어온 것이다
    (rider,) = riders_from_tables([
        table(10, [["가나 치료비(급여)", "가나 치료비(뇌)(급여)", "보험기간 중 뇌 치료를 받은 경우(최초 1회한 지급)", "가입금액"]]),
        table(11, [["", "가나 치료비(심장)(급여)", "보험기간 중 심장 치료를 받은 경우(최초 1회한 지급)", ""]]),
    ])
    assert [(c.name, c.amount) for c in rider.covers] == [
        ("가나 치료비(뇌)(급여)", "가입금액"), ("가나 치료비(심장)(급여)", "가입금액")]


def test_row_cut_at_page_end_is_joined_cell_by_cell():
    # 행 하나가 쪽 끝에서 잘려 이름과 지급사유가 두 쪽에 나뉘어 적혔다. 앞 표의 open_end가 그 사실을 알려 준다
    riders = riders_from_tables([
        table(10, [["[갱신\n형][간편]\n가나병원 ", "[갱신\n형][간편]\n가나병원 ", "보장개시일 이후 다라로 진단확정되고, 가나병원에서\n치료를 받은 경우 각 치료행위별 ", "가입금액 "]],
              open_end=True),
        table(11, [["다라 치\n료비Ⅱ(1년\n50%) ", "다라(마바\n제외) \n치료비Ⅱ ", "연간 1회에 한하여 가입금액 지급 \n※ 다라의 보장개시일은 계약일임 ", ""],
                   [None, "[갱신\n형][간편]\n가나병원 \n마바 치료비Ⅱ ", "보장개시일 이후 마바로 진단확정된 경우", "가입금액 "]]),
    ])
    (rider,) = riders
    assert rider.title == "[갱신형][간편]가나병원 다라 치료비Ⅱ(1년50%)"
    assert [c.name for c in rider.covers] == ["[갱신형][간편]가나병원 다라(마바제외) 치료비Ⅱ", "[갱신형][간편]가나병원 마바 치료비Ⅱ"]
    assert rider.covers[0].reason == ("보장개시일 이후 다라로 진단확정되고, 가나병원에서치료를 받은 경우 각 치료행위별 연간 1회에 한하여 가입금액 지급\n"
                                      "※ 다라의 보장개시일은 계약일임")
    assert rider.covers[0].amount == "가입금액" and (rider.covers[0].page, rider.last_page) == (10, 11)


def test_cut_row_is_recognised_without_open_end_flag():
    # 이름의 괄호가 앞 쪽에서 열린 채 끝났거나, 넘어온 행에 지급사유가 없거나 "※"로 시작하면 이어지는 행이다
    riders = riders_from_tables([
        table(10, [["가나 일당", "가나 통원일당(연간\n10회한)(1", "가나로 통원한 경우 \n※ 1년 미만은 50% 감액 지급 ", "가입금액"]]),
        table(11, [["", "년50%) ", "", ""],
                   [None, "다라 통원일당(1", "다라로 통원한 경우", "가입금액"]]),
        table(12, [["", "년감액) ", "※ 180일 미만은 가입금액의 10% 지급 ", ""],
                   ["마바 수술비 (1년", None, "마바 수술을 받은 경우", "가입금액"]]),
        table(13, [["감액) ", None, "※ 1년 미만은 가입금액의 50% 지급", ""]]),
    ])
    assert [r.title for r in riders] == ["가나 일당", "마바 수술비 (1년감액)"]
    assert [c.name for c in riders[0].covers] == ["가나 통원일당(연간10회한)(1년50%)", "다라 통원일당(1년감액)"]
    assert riders[0].covers[1].reason == "다라로 통원한 경우\n※ 180일 미만은 가입금액의 10% 지급"
    assert riders[1].covers[0].reason == "마바 수술을 받은 경우\n※ 1년 미만은 가입금액의 50% 지급"
    assert (riders[0].last_page, riders[1].first_page, riders[1].last_page) == (12, 12, 13)


def test_rider_name_cell_carried_over_the_page_break_is_joined_and_the_row_is_a_new_cover():
    # 병합된 특별약관 칸이 쪽을 넘으며 이름이 "(1년" / "50%)"로 갈렸다. 앞 쪽 세부보장 행은 거기서 끝났고,
    # 다음 쪽 첫 행은 세부보장 이름과 지급금액이 따로 적힌 새 세부보장이다
    riders = riders_from_tables([
        table(10, [["[갱신형]가나병원 \n다라 입원일당(1\n년", "[갱신형]상해 \n가나병원 다라 \n입원일당 ", "상해로 입원한 경우", "가입금액 "]]),
        table(11, [["50%) ", "[갱신형]질병 \n가나병원 다라 \n입원일당 (1년50%) ", "질병으로 입원한 경우", "가입금액 "],
                   ["[갱신형]마바 \n입원일당 ", "[갱신형]상해 \n마바 입원일당 ", "상해로 마바에 입원한 경우", "가입금액 "]]),
    ])
    assert [r.title for r in riders] == ["[갱신형]가나병원 다라 입원일당(1년50%)", "[갱신형]마바 입원일당"]
    first = riders[0]
    assert [(c.name, c.reason, c.amount, c.page) for c in first.covers] == [
        ("[갱신형]상해 가나병원 다라 입원일당", "상해로 입원한 경우", "가입금액", 10),
        ("[갱신형]질병 가나병원 다라 입원일당 (1년50%)", "질병으로 입원한 경우", "가입금액", 11)]
    assert (first.first_page, first.last_page) == (10, 11)


def test_full_name_at_page_top_is_a_new_rider_even_after_an_unclosed_name():
    # 앞 쪽 이름이 괄호가 열린 채 끝났어도, 다음 쪽 첫 행의 이름이 꼬리 토막이 아니면 새 특별약관이다
    riders = riders_from_tables([
        table(10, [["가나 치료비(1년감\n액", "가나(뇌) 치료비(1년감액)", "가나(뇌) 치료를 받은 경우", "가입금액"]]),
        table(11, [["다라 치료비(1년50%)", "다라(뇌) 치료비(1년50%)", "다라(뇌) 치료를 받은 경우", "가입금액"]]),
    ])
    assert [(r.title, len(r.covers)) for r in riders] == [("가나 치료비(1년감액)", 1), ("다라 치료비(1년50%)", 1)]


def test_bracket_missing_in_the_source_is_mended_only_where_its_place_is_clear():
    from postlife.extract.tables import mend_brackets

    # 끝 괄호 묶음이 닫히지 않은 채 끝남
    assert mend_brackets("[갱신형]가나 치료비Ⅲ(1년감액") == "[갱신형]가나 치료비Ⅲ(1년감액)"
    # 여는 괄호가 빠진 묶음. 앞 묶음 바로 뒤(빈칸은 그대로 두고)에서 연다
    assert mend_brackets("가나 수술비 (다라, 마바 제외) 사아 제외) (1년50%)") == "가나 수술비 (다라, 마바 제외) (사아 제외) (1년50%)"
    assert mend_brackets("가나 수술비(다라 제외)사아 제외)") == "가나 수술비(다라 제외)(사아 제외)"
    # 자리를 정할 수 없으면 그대로 둔다: 가운데 묶음이 안 닫힘, 앞에 묶음 없이 닫힘, 겹쳐 열림
    for name in ("가나 일당 (다라병원 (연간30회한)(1년50%)", "가나 다라 제외)", "가나 (다라 (마바", "갱신형]가나 진단비",
                 "가나(다라) )"):
        assert mend_brackets(name) == name, name
    assert mend_brackets("가나 진단비(1년50%)") == "가나 진단비(1년50%)" and mend_brackets("") == ""
    # 조각을 닫을 때 특별약관 이름과 세부보장 이름 모두에 쓴다
    (rider,) = riders_from_tables([table(10, [
        ["가나 수술비(다라 \n제외) 마바 제외)", "가나 입원 수술비(1년감\n액", "입원하여 수술을 받은 경우", "가입금액"],
    ])])
    assert (rider.title, rider.covers[0].name) == ("가나 수술비(다라 제외) (마바 제외)", "가나 입원 수술비(1년감액)")


def test_nameless_row_at_page_top_continues_the_previous_cover():
    riders = riders_from_tables([
        table(10, [["가나 진단비", "가나로 진단 확정된 경우 \n※ 가나의 보장개시일은 계약일임 ", "가입금액"]]),
        table(11, [["", "※ 1년 미만은 50% 감액 지급 ", ""], ["다라 진단비", "다라로 진단 확정된 경우", "가입금액"]]),
    ])
    assert [r.title for r in riders] == ["가나 진단비", "다라 진단비"]
    assert riders[0].covers[0].reason.endswith("계약일임\n※ 1년 미만은 50% 감액 지급")
    assert (riders[0].first_page, riders[0].last_page) == (10, 11)


def test_inner_table_cut_at_page_end_is_merged_into_one_line():
    # 지급사유 칸 안의 작은 표는 "· 이름: 내용" 줄로 풀려 온다. 쪽 끝에서 잘린 두 토막을 한 줄로 합친다
    (rider,) = riders_from_tables([
        table(10, [["가나 수술비", "62대질병으로 수술을 받은 경우 \n\n· 62대생활: 다라, 마바, 사아 \n", "가입금액"]]),
        table(11, [["", "\n· 질병: 질환, 자차 \n\n※ 1년 미만은 50% 감액 지급 ", ""]]),
    ])
    assert rider.covers[0].reason == ("62대질병으로 수술을 받은 경우\n· 62대생활질병: 다라, 마바, 사아 질환, 자차\n"
                                      "※ 1년 미만은 50% 감액 지급")


def test_same_name_under_another_label_is_another_rider():
    riders = riders_from_tables([
        table(10, [["가나 사망", "가나로 사망한 경우", "가입금액"]], label="기본계약"),
        table(10, [["가나 사망", "가나로 사망한 경우", "가입금액"], ["다라 진단비", "다라", "가입금액"]]),
    ])
    assert [(r.title, r.label) for r in riders] == [("가나 사망", "기본계약"), ("가나 사망", "선택계약"), ("다라 진단비", "선택계약")]


def test_same_name_without_cover_is_not_merged():
    # 세부보장이 없는 행에 같은 이름이 또 나오면 별개의 행이다(지급금액이 따로 적혀 있다)
    riders = riders_from_tables([table(10, [["가나 진단비", "가나1", "가입금액"], ["가나 진단비", "가나2", "가입금액의 50%"]])])
    assert [(r.title, r.covers[0].amount) for r in riders] == [("가나 진단비", "가입금액"), ("가나 진단비", "가입금액의 50%")]


def test_empty_rows_are_ignored_and_range_may_start_inside_a_rider():
    riders = riders_from_tables([table(11, [
        ["", "", "", ""],
        ["", "가나(간) 진단비", "가나(간)으로 진단 확정된 경우", "가입금액"],
        [None, "가나(폐) 진단비", "가나(폐)로 진단 확정된 경우", "가입금액"],
    ])])
    assert len(riders) == 1 and riders[0].title == "가나(간) 진단비" and len(riders[0].covers) == 2


def test_scope_mark_on_a_name_is_taken_off():
    assert split_only("가나 납입면제대상 *7종에 한함") == ("가나 납입면제대상", "7종에 한함")
    riders = riders_from_tables([table(10, [
        ["가나 납입면제대상 \n*7종에 한함 ", "가나로 납입면제사유가 발생한 경우", "가입금액"],
        ["다라 진단비", "다라로 진단 확정된 경우", "가입금액"],
    ])])
    assert (riders[0].title, riders[0].only) == ("가나 납입면제대상", "7종에 한함")
    assert "적용 범위: 7종에 한함" in riders[0].text
    assert applies_to("7종에 한함", "7종(납입면제형)") and not applies_to("7종에 한함", "8종(일반형)")
    assert not applies_to("7종에 한함", "17종") and applies_to("", "8종(일반형)") and applies_to("여성에 한함", "8종")
    assert [r.title for r in for_variant(riders, "8종(일반형)")] == ["다라 진단비"]
    assert len(for_variant(riders, "7종(납입면제형)")) == 2


def test_scope_mark_does_not_split_a_rider_repeated_on_the_next_page():
    name = "가나 납입면제대상 \n*7종에 한함 "
    # 쪽이 바뀐 뒤 같은 이름을 되풀이하고 다음 세부보장이 이어지는 표
    riders = riders_from_tables([
        table(10, [[name, "가나 진단", "가나로 진단 확정된 경우", "가입금액"]]),
        table(11, [[name, "가나 수술", "가나로 수술한 경우", "가입금액"]]),
    ])
    assert [(r.title, r.only, [c.name for c in r.covers]) for r in riders] == [
        ("가나 납입면제대상", "7종에 한함", ["가나 진단", "가나 수술"])]
    # 행 하나가 쪽 끝에서 잘려 다음 쪽 첫 행에 이름이 다시 적힌 표. 이름이 두 번 붙지 않는다
    riders = group_riders([
        Line(10, name, None, "가나로 납입면제사유가", "가입금액", "선택계약", top=True, cut=True),
        Line(11, name, None, "발생한 경우", "", "선택계약", top=True),
    ])
    assert [(r.title, r.only, len(r.covers)) for r in riders] == [("가나 납입면제대상", "7종에 한함", 1)]


def test_scope_mark_listing_several_variants_applies_to_each():
    from postlife.extract.tables import variant_numbers

    assert variant_numbers("1, 2, 3종에 한함") == {1, 2, 3} and variant_numbers("1~3종에 한함") == {1, 2, 3}
    assert variant_numbers("6종, 7종 및 8종에 한함") == {6, 7, 8} and variant_numbers("1,3종 및 5-7종") == {1, 3, 5, 6, 7}
    assert variant_numbers("7종(가나형) 315·5") == {7} and variant_numbers("여성에 한함") == set()
    for only in ("1, 2, 3종에 한함", "1~3종에 한함", "1,2,3종에 한함"):
        assert applies_to(only, "1종(가나형)") and applies_to(only, "2종") and not applies_to(only, "7종(다라형)"), only
    riders = [Rider("가나 진단비", (Cover("가나 진단비", "사유", "가입금액", 10),), 10, 10, only="1~3종에 한함"),
              Rider("다라 진단비", (Cover("다라 진단비", "사유", "가입금액", 10, "2, 4종에 한함"),), 10, 10)]
    assert [r.title for r in for_variant(riders, "2종(가나형)")] == ["가나 진단비", "다라 진단비"]
    assert [r.title for r in for_variant(riders, "3종(가나형)")] == ["가나 진단비"]
    assert for_variant(riders, "5종(가나형)") == []


def test_for_variant_drops_only_the_covers_of_other_variants():
    rider = Rider("가나 수술비", (Cover("가나 입원 수술비", "입원", "가입금액", 10, "3종에 한함"),
                              Cover("가나 통원 수술비", "통원", "가입금액", 10)), 10, 10)
    (kept,) = for_variant([rider], "1종(납입면제형)")
    assert [c.name for c in kept.covers] == ["가나 통원 수술비"]
    assert for_variant([rider], "3종")[0] is rider


def test_group_riders_accepts_hand_made_lines():
    riders = group_riders([
        Line(10, "가나 진단비", None, "가나로 진단 확정된 경우", "가입금액", cut=True),
        Line(11, "", None, "(최초 1회한 지급)", "", top=True),
    ])
    assert riders[0].covers[0].reason == "가나로 진단 확정된 경우(최초 1회한 지급)"


# ---------------------------------------------------------------------------
# 조각의 글과 Block
# ---------------------------------------------------------------------------

RIDER = Rider("가나 입원·통원 수술비", (
    Cover("가나 통원 수술비", "통원하여 수술을 받은 경우\n※ 60일 미만은 10% 지급", "가입금액", 10),
    Cover("가나 입원 수술비", "입원하여 수술을 받은 경우", "가입금액", 10),
    Cover("가나 특정 수술비", "특정 수술을 받은 경우", "가입금액의 20%", 11),
), 10, 11, "선택계약")


def test_rider_text_lists_every_cover_with_name_reason_and_amount():
    assert RIDER.text == (
        "특별약관: 가나 입원·통원 수술비\n구분: 선택계약\n세부보장 3개\n\n"
        "[1] 보장명: 가나 통원 수술비\n지급사유: 통원하여 수술을 받은 경우\n※ 60일 미만은 10% 지급\n지급금액: 가입금액\n\n"
        "[2] 보장명: 가나 입원 수술비\n지급사유: 입원하여 수술을 받은 경우\n지급금액: 가입금액\n\n"
        "[3] 보장명: 가나 특정 수술비\n지급사유: 특정 수술을 받은 경우\n지급금액: 가입금액의 20%")


def test_blocks_carry_title_and_page_range():
    (block,) = to_blocks([RIDER])
    assert isinstance(block, Block)
    assert (block.title, block.first_page, block.last_page) == ("가나 입원·통원 수술비", 10, 11)
    assert block.text == RIDER.text and block.rider_name == "가나 입원·통원 수술비" and not block.is_main


def test_large_rider_can_be_split_into_blocks_of_a_few_covers():
    first, second = to_blocks([RIDER], max_covers=2)
    assert first.title == second.title == "가나 입원·통원 수술비"
    assert "세부보장 2개" in first.text and "가나 특정 수술비" not in first.text
    assert "세부보장 1개" in second.text and "[1] 보장명: 가나 특정 수술비" in second.text
    assert (first.first_page, first.last_page, second.first_page, second.last_page) == (10, 11, 11, 11)
    assert len(to_blocks([RIDER], max_covers=3)) == 1


# ---------------------------------------------------------------------------
# JSON 쓰기·읽기
# ---------------------------------------------------------------------------

def test_riders_survive_a_json_round_trip(tmp_path):
    only = Rider("다라 납입면제대상", (Cover("다라 납입면제대상", "사유", "가입금액", 12, ""),), 12, 12, "선택계약", "7종에 한함")
    path = tmp_path / "조각.json"
    write_riders(path, [RIDER, only], {"문서": "가나보험 상품요약서", "쪽": [10, 12]})
    assert read_riders(path) == [RIDER, only]
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["형식"] == tables.FORMAT and saved["출처"] == {"문서": "가나보험 상품요약서", "쪽": [10, 12]}
    assert saved["조각"][0]["세부보장"][0] == {
        "보장명": "가나 통원 수술비", "지급사유": "통원하여 수술을 받은 경우\n※ 60일 미만은 10% 지급",
        "지급금액": "가입금액", "쪽": 10, "적용범위": ""}
    assert [b.title for b in to_blocks(read_riders(path))] == ["가나 입원·통원 수술비", "다라 납입면제대상"]


def test_other_json_is_refused():
    with pytest.raises(ValueError):
        riders_from_json({"조각": []})
    with pytest.raises(ValueError):
        riders_from_json([])
    assert riders_from_json(riders_to_json([])) == []


# ---------------------------------------------------------------------------
# 쪽 범위 찾기
# ---------------------------------------------------------------------------

TEXT = """
===== 3쪽 =====
□ 가입자격제한
가. 7종(납입면제형)
가입나이 표
나. 8종(일반형)
가입나이 표

===== 5쪽 =====
● 보험금 지급사유, 지급금액 및 지급제한사항
□ 보험금 지급사유 및 지급금액
◆ 기본계약
보장명 지급사유 지급금액
가나 사망 가나로 사망한 경우 가입금액

===== 6쪽 =====
보장명 지급사유 지급금액
다라 진단비 다라로 진단 확정된 경우 가입금액

===== 7쪽 =====
보장명 지급사유 지급금액
마바 진단비 마바로 진단 확정된 경우 가입금액
□ 보험금 지급제한사항
1) 회사는 다음의 경우 보험금을 지급하지 않습니다.

===== 8쪽 =====
□ 보험료 구성
"""

# 종 구간마다 급부 절이 따로 있는 요약서
TWO = TEXT.replace("===== 3쪽 =====", "===== 3쪽 =====\n1. 1종(가나형)") + """
===== 9쪽 =====
2. 2종(다라형)
□ 가입자격제한

===== 11쪽 =====
□ 보험금 지급사유 및 지급금액
보장명 지급사유 지급금액
사아 진단비 사아로 진단 확정된 경우 가입금액

===== 12쪽 =====
□ 보험금 지급제한사항
"""


def test_benefit_pages_run_from_section_title_to_the_page_of_the_next_title():
    pages = pages_from_text(TEXT)
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages)] == [(5, 7)]
    assert benefit_pages(pages) == benefit_ranges(pages)[0]
    # 구간 제목을 주면 그 줄이 적힌 쪽부터 찾는다. 급부 절이 구간마다 따로 있지 않아도 뒤에 처음 나오는 절을 고른다
    assert benefit_pages(pages, "나. 8종(일반형)").first_page == 5


def test_section_title_picks_one_of_several_benefit_sections():
    pages = pages_from_text(TWO)
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages)] == [(5, 7), (11, 12)]
    assert (benefit_pages(pages, "2. 2종(다라형)").first_page, benefit_pages(pages, "1. 1종 (가나형)").first_page) == (11, 5)
    with pytest.raises(ValueError, match="2곳"):
        benefit_pages(pages)
    with pytest.raises(ValueError, match="찾지 못했습니다"):
        benefit_pages(pages, "3. 3종(마바형)")


def test_missing_section_is_an_error():
    with pytest.raises(ValueError):
        benefit_pages({1: "□ 보험료 구성\n보장명 지급사유 지급금액"})
    assert benefit_ranges({1: "□ 보험금 지급사유 및 지급금액\n보장명 지급사유 지급금액", 2: "끝"}) == [tables.PageRange(1, 2)]


# ---------------------------------------------------------------------------
# 선과 글자 읽기 가운데 pdfplumber 없이 돌아가는 부분
# ---------------------------------------------------------------------------

def rect(x0, top, x1, bottom):
    return {"x0": x0, "x1": x1, "top": top, "bottom": bottom}


def char(text, x0, top=100.0, width=9.0):
    return {"text": text, "x0": x0, "x1": x0 + width, "top": top, "bottom": top + 9.0}


def typed(text, x0=10.0, top=100.0):
    """한 줄을 왼쪽부터 찍은 글자들. 빈칸은 반각이다."""
    out = []
    for ch in text:
        width = 4.5 if ch == " " else 9.0
        out.append(char(ch, x0, top, width))
        x0 += width
    return out


def test_only_thin_rectangles_count_as_table_lines():
    # 표의 선은 가는 채움 사각형이고 칸마다 토막 나 있다. 굵은 사각형(칸 바탕색, 글자 줄의 배경)은 선이 아니다
    page = SimpleNamespace(lines=[], rects=[
        rect(40, 100, 160, 100.5), rect(160, 100, 160.5, 100.5), rect(160.5, 100, 400, 100.5),    # 한 줄 위의 가로선 토막
        rect(40, 100.5, 40.5, 300), rect(160, 100.5, 160.5, 300),                                 # 세로선
        rect(41, 120, 159, 133.4),                                                                # 글자 줄의 흰 배경
        rect(40, 60, 400, 82),                                                                    # 머리행 바탕색
        rect(200, 200, 201, 200.4),                                                               # 점처럼 짧은 토막
    ])
    h, v = tables._border_edges(page)
    assert [(round(e["x0"]), round(e["x1"]), round(e["top"], 2)) for e in h] == [(40, 400, 100.25)]
    assert sorted((round(e["x0"], 2), round(e["top"], 1), round(e["bottom"], 1)) for e in v) == [
        (40.25, 100.5, 300.0), (160.25, 100.5, 300.0)]
    assert all(e["orientation"] == "h" for e in h) and all(e["orientation"] == "v" for e in v)


def test_trailing_space_marks_a_line_ended_between_words():
    chars = tables._numbered(typed("가나 다라 ", top=100) + typed("마바", top=113) + typed("사아", top=126))
    lines = tables._text_lines(chars)
    assert [l.text for l in lines] == ["가나 다라 ", "마바", "사아"]
    assert join_name("\n".join(l.text for l in lines)) == "가나 다라 마바사아"
    assert [l.shared for l in lines] == [False, False, False]


def test_hanging_space_and_comma_stay_in_the_cell_of_the_previous_character():
    # 꽉 찬 줄 끝의 빈칸과 쉼표는 칸 오른쪽 경계(x=46) 밖에 찍힌다
    chars = tables._numbered(typed("가나다라,", x0=10) + [char(" ", 60, width=4.5)] + typed("마바", x0=70))
    cell = tables._within(chars, (0, 90, 46, 120))
    assert "".join(c["text"] for c in cell) == "가나다라, "
    assert [l.text for l in tables._text_lines(cell)] == ["가나다라, "]


def test_character_straddling_the_outer_border_belongs_to_the_edge_cell():
    # 가운데 맞춘 이름이 칸보다 넓어 줄 첫 글자 "["가 표 왼쪽 테두리(x=46)를 넘어 찍혔다. 가운데는 테두리 밖이다
    frame = (46.0, 50.0, 300.0, 400.0)
    line = [char("[", 43.3, width=4.5)] + typed("가나]다라", x0=47.8)
    left = (46.0, 90.0, 159.0, 120.0)            # 맨 왼쪽 칸
    plain = tables._within(tables._numbered(line), left)
    assert "".join(c["text"] for c in plain) == "가나]다라"
    pulled = tables._within(tables._numbered(line, frame), left)
    assert "".join(c["text"] for c in pulled) == "[가나]다라"
    # 테두리에 닿지 않은 표 밖 글자, 표 높이 밖에서 테두리에 걸친 글자는 그대로 둔다
    outside = typed("마바", x0=20.0) + [char("[", 43.3, top=30.0, width=4.5)]
    assert tables._within(tables._numbered(outside, frame), frame) == []
    assert [c["at"] for c in tables._numbered(outside, frame)] == [c["at"] for c in tables._numbered(outside)]
    # 오른쪽 테두리(x=300)를 넘은 끝 글자와 그 뒤에 매달린 빈칸도 맨 오른쪽 칸으로 온다
    right = typed("가입금액 ", x0=270.0)
    last = (250.0, 90.0, 300.0, 120.0)
    assert "".join(c["text"] for c in tables._within(tables._numbered(right), last)) == "가입금"
    assert "".join(c["text"] for c in tables._within(tables._numbered(right, frame), last)) == "가입금액 "


def test_text_printed_over_another_line_is_kept_apart():
    # 칸 높이에 가려진 글자가 아랫줄과 같은 자리에 찍혀 있다. 적힌 차례로 갈라 읽는다
    chars = tables._numbered(typed("가나다라", x0=30) + typed("마바 사아자차", x0=10))
    lines = tables._text_lines(chars)
    assert [l.text for l in lines] == ["가나다라", "마바 사아자차"]
    assert all(l.shared for l in lines) and lines[0].last < lines[1].first


# ---------------------------------------------------------------------------
# KB손해보험 형식(KBINSURE): 되돌아가 찍은 글자의 차례, 특약마다 이름 행이 있는 표
# ---------------------------------------------------------------------------

KB = tables.KBINSURE


def split_print(text, x0, top=100.0):
    """한 줄의 한글과 빈칸을 먼저 찍고 숫자와 괄호, 문장부호를 되돌아가 나중에 찍은 글자 목록. 글자의 자리는 text의 차례대로다."""
    first, later = [], []
    for ch in text:
        wide = "가" <= ch <= "힣"
        (first if wide or ch == " " else later).append(char(ch, x0, top=top, width=9.0 if wide else 5.0))
        x0 += 8.0 if wide else 4.0          # 옆 글자와 상자가 1pt 맞물린다
    return first + later


class FakePage:
    """세로 칸 셋, 행 여럿인 급부 표 하나가 있는 쪽. 표는 선에서 찾지 않고 칸 상자로 준다(find_tables)."""

    WIDTHS = (0, 200, 400, 500)

    def __init__(self, rows):
        self.bbox, self.lines = (0, 0, 500, 600), []
        self.chars, cells = [], []
        for i, row in enumerate(rows):
            top = 100.0 + 40 * i
            boxes = [(self.WIDTHS[j], top, self.WIDTHS[j + 1], top + 40) for j in range(3)]
            cells.append(SimpleNamespace(cells=boxes, bbox=(0, top, 500, top + 40)))
            for box, text in zip(boxes, row):
                self.chars += split_print(text, box[0] + 5, top=top + 10)
        bottom = 100.0 + 40 * len(rows)
        self.table = SimpleNamespace(bbox=(0, 100.0, 500, bottom), rows=cells, cells=[c for r in cells for c in r.cells])
        self.rects = ([rect(0, 100.0 + 40 * i, 500, 100.5 + 40 * i) for i in range(len(rows) + 1)]
                      + [rect(x, 100.0, x + 0.5, bottom) for x in self.WIDTHS])

    def find_tables(self, settings):
        return [self.table]

    def crop(self, box):
        return SimpleNamespace(extract_text=lambda: "")


def page_names(layout):
    page = FakePage([["보장명", "지급사유", "지급금액"],
                     ["가나입원일당(1일이상)", "가나로 1일 이상 입원한 경우", "가입금액(1일당)"],
                     ["다라치료비(급여, 연간1회한)", "다라로 치료를 받은 경우", "가입금액"]])
    return [r.title for r in riders_from_tables(tables._page_tables(page, 1, tables._Marks(), layout), layout)]


def test_digits_and_brackets_printed_after_the_line_go_back_to_their_places():
    assert page_names(KB) == ["가나입원일당(1일이상)", "다라치료비(급여, 연간1회한)"]


def test_without_the_switch_digits_and_brackets_are_pushed_behind():
    # 스위치를 끄면 되돌아가 찍은 글자가 다른 줄로 갈려 이름 뒤로 밀린다. 고치기 전의 결함을 재현한다
    names = page_names(replace(KB, line_order=False))
    assert names != page_names(KB) and [sorted(squash(n)) for n in names] == [sorted(squash(n)) for n in page_names(KB)]
    assert names[0].replace(" ", "") == "가나입원일당일이상(1)"


def test_line_order_keeps_text_and_places_and_neighbouring_cells():
    left, right = split_print("가나(1)", 10), split_print("다라(2)", 200)
    out = tables._line_order(left + right)
    assert "".join(c["text"] for c in out) == "가나(1)다라(2)"
    assert sorted(out, key=lambda c: c["x0"]) == sorted(left + right, key=lambda c: c["x0"])


def test_line_order_keeps_a_hidden_line_apart():
    # 칸 높이에 가려진 줄이 같은 자리에 겹쳐 찍힌 것은 섞지 않는다. 옆 글자와 상자가 맞물린 좁은 괄호는 겹친 것이 아니다
    hidden, shown = [char(ch, 10.0 + 8 * i) for i, ch in enumerate("가나다라")], [char(ch, 11.0 + 8 * i) for i, ch in enumerate("마바사아")]
    lines = tables._text_lines(tables._numbered(tables._line_order(hidden + shown)))
    assert [l.text for l in lines] == ["가나다라", "마바사아"]
    tight = [char("가", 10.0), char("나", 17.0), char("(", 24.0, width=3.4), char("다", 26.6), char(")", 33.6, width=3.4)]
    order = [tight[i] for i in (0, 1, 3, 2, 4)]
    assert "".join(c["text"] for c in tables._line_order(order)) == "가나(다)"


def test_raised_footnote_mark_is_read_inside_its_line():
    line = [char(ch, 10.0 + 8 * i) for i, ch in enumerate("개시일")]
    mark = [{**char(ch, 35.0 + 3 * i, top=98.5, width=3.0), "bottom": 105.0} for i, ch in enumerate("주1)")]
    rest = [char(ch, 45.0 + 8 * i) for i, ch in enumerate("이후")]
    chars = line + mark + rest
    assert [l.text for l in tables._text_lines(tables._numbered(tables._line_order(chars)))] == ["개시일주1)이후"]
    assert mark[0]["top"] == 98.5                       # 원래 글자는 바꾸지 않는다


def test_kbinsure_is_registered_and_other_layouts_keep_the_switches_off():
    assert tables.LAYOUTS["kbinsure"] is KB and KB.line_order and KB.name_rows and KB.open_inner and KB.segment_in_kind
    assert KB.head_amounts and KB.wait_notes
    for name in ("samsungfire", "meritz", "kblife", "hyundai"):
        layout = tables.LAYOUTS[name]
        assert not (layout.line_order or layout.name_rows or layout.open_inner or layout.segment_in_kind)
        assert not (layout.head_amounts or layout.wait_notes)


def test_kbinsure_section_label_and_segment_lines():
    pages = {48: "가나 해설", 49: "나. 가나 절\n1) 보험금 지급사유 및 지급금액", 60: "보장명", 122: "2) 보험금 지급제한 사항", 123: "다. 가나"}
    assert [(r.first_page, r.last_page) for r in benefit_ranges(pages, KB)] == [(49, 122)]
    assert benefit_ranges(pages) == [] and benefit_ranges(pages, tables.MERITZ) == []
    marks = tables._Marks()
    tables._read_marks(["□ 기본계약"], marks, KB)
    assert (marks.label, marks.segment) == ("기본계약", "")
    tables._read_marks(["◇ 가나 관련 특별약관(자세한 사항은 약관 참고)"], marks, KB)
    assert marks.label == "가나 관련 특별약관"
    tables._read_marks(["[1종][3종] 간편심사형", "□ 기본계약"], marks, KB)
    assert (marks.label, marks.segment) == ("기본계약", "간편심사형")
    tables._read_marks(["[2종][4종] 일반심사형"], marks, KB)
    assert (marks.label, marks.segment) == ("", "일반심사형")


KB_HEAD = ["보장명", "지 급 사 유", "지급 금액"]


def kb_riders(*pages, layout=KB):
    return riders_from_tables([PageTable(n, [KB_HEAD] + rows, "가나 관련 특별약관", False) for n, rows in pages], layout)


def test_renewal_row_with_only_a_name_is_its_own_rider():
    base, renewal = kb_riders((1, [["가나진단비주2)", "가나로 진단된 경우", "가입금액"], ["가나진단비\n【갱신계약】", None, None]]))
    assert (base.title, renewal.title) == ("가나진단비", "가나진단비【갱신계약】")      # 이름의 각주 표시는 뗀다
    assert base.covers[0].reason == renewal.covers[0].reason == "가나로 진단된 경우"
    assert base.covers[0].amount == renewal.covers[0].amount == "가입금액"
    assert base.main is False


def test_row_repeated_with_its_name_on_the_next_page_is_joined():
    pages = [(1, [["다라치료비", "다라로 치료한 경우", "가입금액"], ["가나통합치료비", "1. 가나 검사를 받은 경우", ""],
                  ["가나통합치료비\n【갱신계약】", None, None]]),
             (2, [["가나통합치료비", "2. 가나 수술을 받은 경우", ""], ["가나통합치료비\n【갱신계약】", None, None],
                  ["마바진단비", "마바로 진단된 경우", "가입금액"]])]
    riders = kb_riders(*pages)
    assert [r.title for r in riders] == ["다라치료비", "가나통합치료비", "가나통합치료비【갱신계약】", "마바진단비"]
    for r in riders[1:3]:
        assert r.covers == (Cover(r.title, "1. 가나 검사를 받은 경우\n2. 가나 수술을 받은 경우", "", 1),)
        assert (r.first_page, r.last_page) == (1, 2)


def test_rows_below_a_group_rider_become_its_covers():
    group, unit = "아래 2개의 세부보장별 지급사유에 따름", "세부보장별 지급금"
    pages = [(1, [["가나입·통원수술비", group, unit], ["가나입·통원수술비\n【갱신계약】", None, None],
                  ["1. 가나입원수술비 보장", "가나로 입원하여 수술한 경우", "가입금액"], ["1. 가나입원수술비 보장\n【갱신계약】", None, None]]),
             (2, [["2.3대가나통원수술비 보장", "가나로 통원하여 수술한 경우", "가입금액의 50%"],
                  ["2.3대가나통원수술비 보장\n【갱신계약】", None, None], ["다라진단비", "다라로 진단된 경우", "가입금액"]])]
    base, renewal, other = kb_riders(*pages)
    assert base.title == "가나입·통원수술비" and renewal.title == "가나입·통원수술비【갱신계약】" and other.title == "다라진단비"
    assert base.covers == (Cover("가나입원수술비 보장", "가나로 입원하여 수술한 경우", "가입금액", 1),
                           Cover("3대가나통원수술비 보장", "가나로 통원하여 수술한 경우", "가입금액의 50%", 2))
    assert [c.name for c in renewal.covers] == ["가나입원수술비 보장【갱신계약】", "3대가나통원수술비 보장【갱신계약】"]
    # 적힌 수만큼 행이 없으면 옮기지 않고 그대로 둔다
    assert [r.title for r in kb_riders((1, pages[0][1][:3]))][:2] == ["가나입·통원수술비", "가나입·통원수술비【갱신계약】"]


def test_amount_text_of_a_group_rider_is_kept_as_its_note():
    """세부보장이 여럿인 특약의 이름 행에 적힌 지급 횟수는 그 특약의 주석이 되고, 추출 단위는 그대로다."""
    group, each = "아래 2개의 세부보장별 지급사유에 따름", "세부보장별 지급금\n(각각1회한)"
    rows = [["통합가나진단비주2)", group, each], ["통합가나진단비\n【갱신계약】", None, None],
            ["1. 가나진단비(다라)", "다라로 진단된 경우", "가입금액"], ["1. 가나진단비(다라)\n【갱신계약】", None, None],
            ["2. 가나진단비(마바)", "마바로 진단된 경우", "가입금액"], ["2. 가나진단비(마바)\n【갱신계약】", None, None],
            ["사아진단비", "사아로 진단된 경우", "가입금액(최초1회한)"]]
    # 이름 칸이 특약과 세부보장으로 갈린 표도 같다. 지급금액 칸이 빈 이름 행은 주석이 없다
    split = [["보장명", None, "지급사유", "지급금액"], ["자차진단비", None, "아래 1개의 세부보장별 지급사유에 따름", "세부보장별 지급금(각각2회한)"],
             [None, "1. 자차진단비 보장", "자차로 진단된 경우", "가입금액"],
             ["카타진단비", None, "아래 1개의 세부보장별 지급사유에 따름", ""], [None, "1. 카타진단비 보장", "카타로 진단된 경우", "가입금액"]]
    read = [PageTable(1, [KB_HEAD] + rows, "가나", segment="간편심사형"), PageTable(2, split, "가나", segment="간편심사형")]
    riders = riders_from_tables(read, KB)
    notes = tables.table_notes(read, KB)
    assert [(n["쪽"], n["형"], n["특약머리"], n["글"]) for n in notes] == [
        (1, "간편심사형", "통합가나진단비", "세부보장별 지급금(각각1회한)"),
        (1, "간편심사형", "통합가나진단비【갱신계약】", "세부보장별 지급금(각각1회한)"),
        (2, "간편심사형", "자차진단비", "세부보장별 지급금(각각2회한)")]
    data = tables.riders_to_json(riders, {"문서": "가상"}, notes)
    assert data["조각"] == tables.riders_to_json(riders, {"문서": "가상"})["조각"]
    pieces = {p.title: p for p in RR.load_pieces(data)}
    assert {t: len(p.notes) for t, p in pieces.items()} == {
        "통합가나진단비": 1, "통합가나진단비【갱신계약】": 1, "사아진단비": 0, "자차진단비": 1, "카타진단비": 0}
    # 아래 세부보장 줄의 한도 구절을 주석에서 찾는다. 주석이 없는 특약에서는 찾지 못한다
    once = {"앞말": "없음", "수": 1, "단위": "회"}
    for title in ("통합가나진단비", "통합가나진단비【갱신계약】"):
        for c in pieces[title].covers:
            assert RR.limit_phrase(once, c, pieces[title]) == "각각1회한"
    assert RR.limit_phrase(once, pieces["카타진단비"].covers[0], pieces["카타진단비"]) is None
    # 스위치를 끄면 주석이 없고 추출 단위는 같다
    off = replace(KB, head_amounts=False)
    assert tables.table_notes(read, off) == [] and riders_from_tables(read, off) == riders


def test_group_name_with_numbered_riders_beside_it_is_not_a_rider():
    head = ["보장명", None, "지급사유", "지급금액"]
    rows = [head, ["9대가나수술비", "9대가나수술비Ⅰ\n9대가나수술비Ⅰ\n【갱신계약】", "가나 수술을 받은 경우", "가입금액"],
            [None, "9대가나수술비Ⅱ", "다라 수술을 받은 경우", "가입금액의 10%"],
            ["마바 및 사아진단비", "마바진단비", "마바로 진단된 경우", "가입금액"], [None, "사아진단비", "사아로 진단된 경우", "가입금액"]]
    riders = riders_from_tables([PageTable(1, rows, "가나")], KB)
    assert [r.title for r in riders] == ["9대가나수술비Ⅰ", "9대가나수술비Ⅰ【갱신계약】", "9대가나수술비Ⅱ", "마바 및 사아진단비"]
    assert riders[1].covers[0].reason == "가나 수술을 받은 경우" and riders[2].covers[0].amount == "가입금액의 10%"
    assert [c.name for c in riders[3].covers] == ["마바진단비", "사아진단비"]


def test_name_in_front_of_the_reason_is_the_cover_name():
    r, = kb_riders((1, [["무배당 가나지원 특별약관", "• 가나지원 입원일당\n(1일이상): 가나로 입원한 경우", "가입금액"],
                        [None, "• 가나사용 입원일당: 가나를 사용한 경우", "가입금액의 50%"]]))
    assert [c.name for c in r.covers] == ["가나지원 입원일당(1일이상)", "가나사용 입원일당"]


def test_reason_column_split_at_different_places_is_read_row_by_row():
    head = ["보장명", "지급사유", None, None, "지급금액"]
    rows = [head, ["가나진단비", "가나로 진단된 경우 (길게 적은 지급사유 글)", None, None, "가입금액"],
            ["다라 및 마바치료비", "다라치료비", "다라로 치료한 경우", None, "가입금액"], [None, "마바치료비", "마바로 치료한 경우", None, "가입금액"],
            ["사아치료비", "사아치료비(자차)", None, "사아로 치료한 경우", "가입금액"]]
    riders = riders_from_tables([PageTable(1, rows, "가나")], KB)
    assert [(r.title, [(c.name, c.reason) for c in r.covers]) for r in riders] == [
        ("가나진단비", [("가나진단비", "가나로 진단된 경우 (길게 적은 지급사유 글)")]),
        ("다라 및 마바치료비", [("다라치료비", "다라로 치료한 경우"), ("마바치료비", "마바로 치료한 경우")]),
        ("사아치료비", [("사아치료비(자차)", "사아로 치료한 경우")])]


def test_side_edges_of_a_row_cut_by_a_merged_middle_cell():
    # 가운데 칸이 두 행에 걸쳐 병합되면 행 사이 가로선이 그 칸 왼쪽에서 끊긴다. 끝 자리의 세로선도 덮은 것으로 봐야 왼쪽이 닫힌다
    h = [tables._edge(10, y, 50, y) for y in (100, 120)]
    v = [tables._edge(50, 80, 50, 140)]
    assert tables._side_edges(h, v) == []
    assert (10, 100, 120) in [(e["x0"], e["top"], e["bottom"]) for e in tables._side_edges(h, v, ends=True)]


class LinedPage(FakePage):
    """선의 자리만 주는 쪽. 표는 읽는 쪽이 넘긴 선에서 찾는다(find_tables). pdfplumber의 명시한 선으로 표 찾기를 줄인 것이다."""

    def __init__(self, lines, texts):
        """lines: (x0, top, x1, bottom), texts: (x, top, 글)."""
        self.bbox, self.lines = (0, 0, 520, 600), []
        self.rects = [rect(*line) for line in lines]
        self.chars = [c for x, top, text in texts for c in split_print(text, x, top=top)]

    def find_tables(self, settings):
        h, v = settings["explicit_horizontal_lines"], settings["explicit_vertical_lines"]

        def meets(x, y):
            return (any(e["x0"] - 2 <= x <= e["x1"] + 2 for e in h if e["top"] == y)
                    and any(e["top"] - 2 <= y <= e["bottom"] + 2 for e in v if e["x0"] == x))

        def drawn(edges, at, low, high, place, start, end):
            return any(e[place] == at and e[start] - 2 <= low and high <= e[end] + 2 for e in edges)

        points = {(x, y) for x in {e["x0"] for e in v} for y in {e["top"] for e in h} if meets(x, y)}
        cells = []
        for x, y in sorted(points):                 # 왼쪽 위 꼭짓점마다 네 변이 모두 그어진 가장 작은 칸
            for y1 in sorted(b for a, b in points if a == x and b > y):
                found = [(x, y, x1, y1) for x1 in sorted(a for a, b in points if b == y and a > x) if (x1, y1) in points
                         and drawn(h, y, x, x1, "top", "x0", "x1") and drawn(h, y1, x, x1, "top", "x0", "x1")
                         and drawn(v, x, y, y1, "x0", "top", "bottom") and drawn(v, x1, y, y1, "x0", "top", "bottom")]
                if found:
                    cells.append(found[0])
                    break
        groups = []
        for cell in cells:                          # 꼭짓점을 함께 쓰는 칸끼리 표 하나
            corners = {(a, b) for a in cell[::2] for b in cell[1::2]}
            near = [g for g in groups if g[0] & corners]
            groups = [g for g in groups if g not in near] + [
                (corners.union(*(g[0] for g in near)), [c for g in near for c in g[1]] + [cell])]
        out = []
        for _, mine in groups:
            xs, rows = sorted({c[0] for c in mine}), []
            for top in sorted({c[1] for c in mine}):
                here = {c[0]: c for c in mine if c[1] == top}
                rows.append(SimpleNamespace(cells=[here.get(x) for x in xs]))
            out.append(SimpleNamespace(cells=mine, rows=rows, bbox=(min(c[0] for c in mine), min(c[1] for c in mine),
                                                                    max(c[2] for c in mine), max(c[3] for c in mine))))
        return out


def open_inner_covers(layout):
    """급부 표의 둘째 특약은 지급사유 칸이 지급금액 자리까지 병합되고, 그 안의 금액표(세로 칸 셋)에 양옆 테두리가 없다."""
    lines = [(0, y, 500, y) for y in (100, 130, 160, 280)] + [(x, 100, x, 280) for x in (0, 150, 500)] + [(350, 100, 350, 160)]
    lines += [(160, y, 490, y) for y in (190, 215, 240, 265)] + [(x, 190, x, 265) for x in (290, 400)]
    texts = [(10, 110, "보장명"), (160, 110, "지급사유"), (360, 110, "지급금액"),
             (10, 140, "다라진단비"), (160, 140, "다라로 진단된 경우"), (360, 140, "가입금액"),
             (10, 170, "가나통합치료비"), (160, 170, "가나로 치료를 받은 경우"),
             (170, 198, "치료항목"), (300, 198, "1년미만"), (410, 198, "1년이상"),
             (170, 223, "가나수술"), (300, 223, "50만원"), (410, 223, "100만원"),
             (170, 248, "가나약물"), (300, 248, "10만원"), (410, 248, "20만원")]
    page = LinedPage(lines, texts)
    riders = riders_from_tables(tables._page_tables(page, 1, tables._Marks(), layout), layout)
    return [(r.title, c.reason, c.amount) for r in riders for c in r.covers]


def test_open_inner_table_keeps_its_first_and_last_columns():
    assert open_inner_covers(KB) == [
        ("다라진단비", "다라로 진단된 경우", "가입금액"),
        ("가나통합치료비", "가나로 치료를 받은 경우\n· 치료항목: 1년미만 1년이상\n· 가나수술: 50만원 100만원\n· 가나약물: 10만원 20만원", "")]


def test_without_open_inner_the_sides_of_the_inner_table_are_lost():
    # 스위치를 끄면 바깥 표의 지급사유, 지급금액 칸 경계를 빌려, 양옆이 열린 금액표의 항목 이름과 마지막 금액 열이 표에서 빠진다
    plain, wide = open_inner_covers(replace(KB, open_inner=False))
    assert plain == open_inner_covers(KB)[0]
    assert "가나수술: 50만원 100만원" not in wide[1] and "· 50만원\n· 10만원" in wide[1]
