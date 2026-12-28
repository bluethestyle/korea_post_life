"""미래에셋생명 요약서: 본문이 그림이라 확정한 쪽별 글자로 읽는 형식(blocks.MIRAEASSET, extract/miraeasset.py).

테스트 자료는 이 회사 요약서의 구조("□ 특약" 제목 줄, "◈ 급부명" 줄, "칸 | 칸" 표 줄, "(주)" 풀이 문단, 쪽마다 다시 적는 머리행, 쪽 끝에서
잘린 칸)만 본떠 지어낸 것이다. 특약과 담보 이름, 문구는 지어낸 것이다. 급부 절의 시작과 끝 제목 줄만 설정이 찾는 제목 그대로다.
"""
import hashlib
import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import pytest

from postlife.extract import blocks as B
from postlife.extract import miraeasset as M
from postlife.extract import reader_rows as RR
from postlife.extract.blocks import MIRAEASSET

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(f"{name}_miraeasset", ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HEAD = "지급사유 | 지급금액"
YEARS = " | 계약일로부터 1년 미만 | 계약일로부터 1년 이후"
END = "③ 일반적인 보험금 지급제한 사유"


def foot(n):
    return f"M-케어 가나보험 무배당 상품요약서 | {n}"


def read(*pages, layout=MIRAEASSET):
    """쪽마다 줄 목록을 받아 읽는다. 첫 쪽 앞에 급부 절 제목을, 마지막 쪽 뒤에 다음 절 제목을 붙인다."""
    texts = {i: "\n".join([*lines, foot(i)]) for i, lines in enumerate(pages, 1)}
    texts[1] = f"{MIRAEASSET.section_title}\n{texts[1]}"
    texts[len(pages)] += f"\n{END}\n□ 절 밖의 제목\n◈ 절 밖 보험금\n{HEAD}\n피보험자가 가나한 경우 | 가입금액의 1%"
    return B.read_pdf("없는 파일.pdf", layout, pages=texts)


def covers(result, i=0):
    return [(c.name, c.reason, c.amount) for c in result.riders[i].covers]


MAIN = ["□ 주계약", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 보험가입금액", "(주) 1. 가나 풀이입니다."]


def test_rider_cover_and_note():
    result, source = read(MAIN + ["2. 다라 풀이", "입니다.", "□ 다라진단특약 S (급여, 연간 1 회한)(갱신형) 무", "배당", "◈다라 진단보험금", HEAD, YEARS,
                                  "피보험자가 다라한 경우 (다만, 처음 1 회) | 이 특약 보험가입금액의 50% | 이 특약 보험가입금액의 100%",
                                  "(주) 1. 마바 풀이입니다."])
    main, rider = result.riders
    assert (main.title, main.main, main.label) == ("주계약", True, "기본계약")
    assert rider.title == "다라진단특약S(급여, 연간1회한)(갱신형) 무배당"     # 글꼴 간격으로 생긴 빈칸을 떼고, 갈린 제목을 잇는다
    assert covers(result, 1) == [("다라 진단보험금", "피보험자가 다라한 경우 (다만, 처음 1회)",
                                  "계약일로부터 1년 미만: 이 특약 보험가입금액의 50%\n계약일로부터 1년 이후: 이 특약 보험가입금액의 100%")]
    assert [n["특약머리"] for n in result.notes] == ["주계약", rider.title]
    assert result.notes[0]["글"].startswith("(주) 1. 가나 풀이입니다.\n2. 다라 풀이")
    assert source["못 읽은 곳"] == []
    assert not result.issues


def test_needs_page_text():
    with pytest.raises(ValueError, match="그림"):
        B.read_pdf("없는 파일.pdf", MIRAEASSET)


def test_switches_are_off_elsewhere():
    others = [layout for layout in B.LAYOUTS.values() if layout.name != "miraeasset"]
    assert len(others) >= 3
    assert not any(layout.page_text or layout.cover_head for layout in others)
    with pytest.raises(Exception):          # 스위치를 끄면 PDF를 열려고 한다
        read(MAIN, layout=replace(MIRAEASSET, page_text=False))


RENEWED = ["□ 가나특약(갱신형) 무배당", "◈ 가나보험금", HEAD + " | |", " | 최초계약 | | 갱신계약",
           " | 최초 계약일로부터 1년 미만 | 최초 계약일로부터 1년 이후 |", "피보험자가 가나한 경우 | 가입금액의 50% | 가입금액의 100% | 가입금액의 90%"]


def test_renewal_labels():
    result, _ = read(RENEWED, layout=replace(MIRAEASSET, first_contract=False))
    assert covers(result)[0][2].split("\n") == ["최초계약 최초 계약일로부터 1년 미만: 가입금액의 50%", "최초계약 최초 계약일로부터 1년 이후: 가입금액의 100%",
                                                "갱신계약: 가입금액의 90%"]
    assert RR.is_renewal(result.riders[0].title)


def test_only_the_first_contract_columns_are_read():
    """갱신형 표는 가입할 때의 값(최초계약 칸)만 읽는다. 갱신계약의 값이 감액이 끝난 값과 다르면 못 읽은 곳에 적는다."""
    result, source = read(RENEWED)
    assert covers(result)[0][2].split("\n") == ["최초 계약일로부터 1년 미만: 가입금액의 50%", "최초 계약일로부터 1년 이후: 가입금액의 100%"]
    assert [m["이유"][:5] for m in source["못 읽은 곳"]] == ["갱신계약의"]
    same, source = read([*RENEWED[:-1], RENEWED[-1].replace("90%", "100%")])
    assert covers(same) == covers(result) and source["못 읽은 곳"] == []
    # 최초계약이 한 칸이면 머리 없이 그 글만 남는다
    single, _ = read(["□ 가나특약 [갱신형]", "◈ 가나보험금", HEAD + " |", " | 최초계약 | 갱신계약", "피보험자가 가나한 경우 | 가입금액의 100% (다만, 처음에는 50%) | 가입금액의 100%"])
    assert covers(single) == [("가나보험금", "피보험자가 가나한 경우", "가입금액의 100% (다만, 처음에는 50%)")]
    assert not any(layout.first_contract for layout in B.LAYOUTS.values() if layout.name != "miraeasset")


JOINED = "◈ 가나막 성형 치료/다라관 중재 치료/마바사관 이식 치료보험금"
JOINED_ROWS = ["피보험자가 '가나막 성형술'을 받은 경우 | 가입금액의 100%", "피보험자가 '다라관 중재술'을 받은 경우 | 가입금액의 100%",
               "피보험자가 '마바사관(자차관)이식술'을 받은 경우 | 가입금액의 100%"]


def test_names_joined_by_slash_are_given_to_their_rows():
    """급부명 줄에 이름 여럿을 "/"로 잇고 표의 행이 이름마다 하나씩이면 행마다 제 이름을 갖는다."""
    result, _ = read(["□ 가나특약", JOINED, HEAD, *JOINED_ROWS])
    assert [c[0] for c in covers(result)] == ["가나막 성형 치료보험금", "다라관 중재 치료보험금", "마바사관 이식 치료보험금"]
    tail, _ = read(["□ 가나특약", JOINED.replace("보험금", "보험금 보험금"), HEAD, *JOINED_ROWS])       # 원문이 끝말을 되풀이한 이름
    assert covers(tail) == covers(result)


def test_slash_names_stay_when_rows_do_not_match_them_one_by_one():
    whole = JOINED[2:]
    for rows in (JOINED_ROWS[:2],                                            # 행의 수가 다르다
                 [JOINED_ROWS[1], JOINED_ROWS[0], JOINED_ROWS[2]],           # 차례가 다르다
                 [*JOINED_ROWS[:2], "피보험자가 다른 치료를 받은 경우 | 가입금액의 100%"]):       # 이름이 지급사유에 없다
        result, _ = read(["□ 가나특약", JOINED, HEAD, *rows])
        assert {c[0] for c in covers(result)} == {whole}, rows
    assert M.split_cover_name("가나보험금", ["피보험자가 가나한 경우"]) is None
    # 한 이름이 두 행의 지급사유에 똑같이 나오면 어느 행의 이름인지 정하지 않는다
    assert M.split_cover_name("가나막치료/다라관이식보험금", ["'가나막치료'를 받은 경우", "'가나막치료' 뒤에 '다라관이식'을 받은 경우"]) is None
    assert M.split_cover_name("가나치료/다라치료", ["피보험자가 가나치료를 받은 경우", "피보험자가 다라치료를 받은 경우"]) is None        # 급부 이름의 끝말이 없다


def test_name_column():
    """칸의 글이 모두 급부 이름이면 그 칸이 세부보장 이름이다. 지급사유 칸이 왼쪽이든 오른쪽이든 같다."""
    left, _ = read(["□ 가나특약", "◈ 가나보험금", "지급사유 | | 지급금액", "가나보험금(1종) | 피보험자가 가나한 경우 | 가입금액의 10%",
                    "가나보험금(2종) | | 가입금액의 20%"])
    right, _ = read(["□ 가나특약", "◈ 가나보험금", "지급사유 | | 지급금액", "피보험자가 가나한 경우 | 가나보험금(1종) | 가입금액의 10%",
                     " | 가나보험금(2종) | 가입금액의 20%"])
    assert covers(left) == covers(right) == [("가나보험금(1종)", "피보험자가 가나한 경우", "가입금액의 10%"),
                                             ("가나보험금(2종)", "피보험자가 가나한 경우", "가입금액의 20%")]


def test_kind_column_with_own_amounts_splits_covers():
    result, _ = read(["□ 가나특약", "◈ 가나보험금", HEAD + " |", "피보험자가 가나한 경우 | 1종 | 가입금액의 1%", " | 2종 | 가입금액의 2%"])
    assert covers(result) == [("가나보험금", "피보험자가 가나한 경우\n· 1종", "가입금액의 1%"), ("가나보험금", "피보험자가 가나한 경우\n· 2종", "가입금액의 2%")]


def test_kind_column_with_shared_amount_is_one_cover():
    result, _ = read(["□ 가나특약", "◈ 가나치료비", "지급사유 | 치료행위 | 연간 지급 한도 | 지급금액", "피보험자가 가나치료를 받은 경우 | 가나수술 | 연간 1 회한 | 가입금액의 100%",
                      " | 다라치료 | 연간 2 회한 |"])
    assert covers(result) == [("가나치료비", "피보험자가 가나치료를 받은 경우\n· 가나수술: 연간 1회한\n· 다라치료: 연간 2회한", "가입금액의 100%")]


def test_condition_column_becomes_amount_heads():
    """간병인 사용금액 구간이 칸으로 있든 머리행에 있든 세부보장 하나에 구간마다 금액을 적는다."""
    low, high = "간병인 사용금액이 1 일당 3 만원 미만인 경우", "간병인 사용금액이 1 일당 3 만원 이상인 경우"
    cell, _ = read(["□ 가나특약", "◈ 가나급여금", HEAD, f"피보험자가 가나한 경우 | {low} | 가입금액의 50%", f" | {high} | 가입금액의 100%"])
    head, _ = read(["□ 가나특약", "◈ 가나급여금", HEAD, f" | {low} | {high}", "피보험자가 가나한 경우 | 가입금액의 50% | 가입금액의 100%"])
    assert covers(cell) == covers(head)
    assert covers(cell)[0][2] == ("간병인 사용금액이 1일당 3만원 미만인 경우: 가입금액의 50%\n간병인 사용금액이 1일당 3만원 이상인 경우: 가입금액의 100%")


def test_merged_amount_under_plain_line():
    """지급금액 칸이 병합되어 지급사유만 적힌 줄도 그 표의 행이다. 금액은 위 행에서 물려받는다."""
    result, _ = read(["□ 가나특약", "◈ 가나보험금/다라보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 100%", "피보험자가 다라한 경우", "(주) 1. 풀이입니다."])
    assert covers(result) == [("가나보험금/다라보험금", "피보험자가 가나한 경우", "가입금액의 100%"), ("가나보험금/다라보험금", "피보험자가 다라한 경우", "가입금액의 100%")]


def test_amount_remark_cell_joins_amount():
    result, _ = read(["□ 가나특약", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 100%", " | ※ 다만, 1년 안에는 50%를 지급합니다."])
    assert covers(result) == [("가나보험금", "피보험자가 가나한 경우", "가입금액의 100% ※ 다만, 1년 안에는 50%를 지급합니다.")]


def test_row_cut_at_page_end():
    result, _ = read(["□ 가나특약", "◈ 가나보험금", HEAD, YEARS, "피보험자가 급성가 | 이 특약 | 이 특약"],
                     [HEAD, YEARS, "나증으로 진단된 경우 | 보험가입금액의 50% | 보험가입금액의 100%", "(주) 1. 풀이입니다."])
    rider = result.riders[0]
    assert covers(result) == [("가나보험금", "피보험자가 급성가나증으로 진단된 경우",
                               "계약일로부터 1년 미만: 이 특약 보험가입금액의 50%\n계약일로부터 1년 이후: 이 특약 보험가입금액의 100%")]
    assert (rider.first_page, rider.last_page, rider.covers[0].page) == (1, 2, 1)
    assert len(result.notes) == 1


def test_only_reason_is_cut_and_kind_row_is_new():
    """병합된 지급사유 칸만 쪽을 넘고 치료행위 칸은 새 행이 시작하면, 행을 나누고 두 행이 이은 지급사유를 함께 쓴다."""
    head = "지급사유 | 치료행위 | 연간 지급 한도 | 지급금액"
    result, _ = read(["□ 가나특약", "◈ 가나치료비", head, "피보험자가 가나치 | 가나수술 | 연간 1회한 | 10만원"], [head, "료를 받은 경우 | 다라치료 | 연간 1회한 | 20만원"])
    assert covers(result) == [("가나치료비", "피보험자가 가나치료를 받은 경우\n· 가나수술: 연간 1회한", "10만원"),
                              ("가나치료비", "피보험자가 가나치료를 받은 경우\n· 다라치료: 연간 1회한", "20만원")]
    assert [c.page for c in result.riders[0].covers] == [1, 2]


def test_kind_cell_cut_at_page_end():
    head = "지급사유 | 치료행위 | 연간 지급 한도 | 지급금액"
    result, _ = read(["□ 가나특약", "◈ 가나치료비", head, "피보험자가 가나치료를 받은 경우 | 다라허 | 연간 1회한 | 20만원"], [head, " | 가치료 | | "])
    assert covers(result) == [("가나치료비", "피보험자가 가나치료를 받은 경우\n· 다라허가치료: 연간 1회한", "20만원")]


def test_repeated_head_without_cut_starts_new_row():
    result, _ = read(["□ 가나특약", "◈ 가나보험금", "지급사유 | | 지급금액", "가나보험금(가암) | 피보험자가 가나한 경우 | 가입금액의 10%"],
                     ["지급사유 | | 지급금액", "가나보험금(나암) | | 가입금액의 20%"])
    assert [c.name for c in result.riders[0].covers] == ["가나보험금(가암)", "가나보험금(나암)"]
    assert {c.reason for c in result.riders[0].covers} == {"피보험자가 가나한 경우"}


def test_second_table_on_same_page_keeps_name():
    """급부명 줄 없이 이어진 둘째 표는 앞 표의 이름을 쓰고, 칸 수와 머리는 따로 읽는다."""
    result, source = read(["□ 가나특약", "◈ 가나치료비", HEAD, YEARS, "피보험자가 가나한 경우 | 가입금액의 5% | 가입금액의 10%", "지급사유 | | 지급금액",
                           "피보험자가 다라한 경우 | 입원 | 가입금액의 5%", " | 통원 |"])
    assert covers(result)[1] == ("가나치료비", "피보험자가 다라한 경우\n· 입원\n· 통원", "가입금액의 5%")
    assert source["못 읽은 곳"] == []


def test_contract_stage():
    result, _ = read(["□ 가나특약 80 플러스", "[보장형 계약]", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 100%", "(주) 1. 풀이입니다.", "[연장형 계약]",
                      "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 50%"])
    assert result.riders[0].title == "가나특약 80플러스"
    assert [c.only for c in result.riders[0].covers] == ["보장형 계약", "연장형 계약"]


def test_other_tables_and_empty_pages_are_reported():
    result, source = read(MAIN, ["□ 납입면제특약", "구 분 | 납입면제사유 | 납입면제", "가나형 | 피보험자가 가나한 경우 | 보험료 납입면제"], ["□ 제도특약", "설명입니다."])
    assert [r.title for r in result.riders] == ["주계약"]
    assert [m["쪽"] for m in source["못 읽은 곳"]] == [2, 2, 3]
    assert "급부 표가 아닌 표" in source["못 읽은 곳"][0]["이유"]


def test_width_mismatch_is_reported():
    _, source = read(["□ 가나특약", "◈ 가나보험금", HEAD, "피보험자가 가나한 경우 | 가입금액의 1%", "피보험자가 다라한 경우 | 1종 | 가입금액의 2%"])
    assert any("칸 수" in m["이유"] for m in source["못 읽은 곳"])


def test_roman_and_digit_gap():
    assert M.tidy_name("가나수술특약 II (관혈)") == "가나수술특약 Ⅱ(관혈)"
    assert M.tidy_name("가나특약(MRI, 1 일이상 30 일한도)") == "가나특약(MRI, 1일이상 30일한도)"
    assert M.tidy_name("가나치료비(연간 2천만원 한도)") == "가나치료비(연간 2천만원 한도)"


def test_glue_uses_other_places_in_the_document():
    glue = M.Glue({1: "직접적인 목적으로 가나한 경우\n급성가나증으로 진단"})
    assert glue("질병의 직접적인", "목적으로 한") == "질병의 직접적인 목적으로 한"
    assert glue("그 급성가", "나증으로") == "그 급성가나증으로"
    assert glue("가나한 경우", "(다만, 1회)") == "가나한 경우 (다만, 1회)"


def test_glue_judges_by_the_head_of_the_later_part_when_the_pair_is_nowhere_else():
    """두 토막이 다른 자리에 함께 나오지 않으면, 뒤 토막의 첫 글자들이 낱말 첫머리로 더 많이 나올 때만 띄운다. 줄이 갈린 그 자리는 세지 않는다."""
    glue = M.Glue({1: "가나수술보\n험금의 지급금액\n다라보험금은 가나보험금과 마바보험금\n지급하지 않습니다\n사아를 적용하지\n않습니다"})
    assert glue("가나수술보", "험금의 지급금액") == "가나수술보험금의 지급금액"
    assert glue("사아를 적용하지", "않습니다") == "사아를 적용하지 않습니다"


def test_scripts(tmp_path):
    text = tmp_path / "pages.json"
    text.write_text(json.dumps([f"{MIRAEASSET.section_title}\n" + "\n".join(MAIN) + f"\n{foot(1)}\n{END}"], ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "pieces.json"
    dump, split = script("dump_blocks"), script("split_pieces")
    assert dump.main([str(tmp_path / "가나.pdf"), "--org", "miraeasset", "--text", str(text), "--out", str(out)]) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert (data["출처"]["꼴"], data["출처"]["문서"], len(data["조각"])) == ("miraeasset", "가나", 1)
    assert "해시" not in data["출처"]                         # PDF가 없으면 적지 않는다
    (tmp_path / "가나.pdf").write_bytes(b"x")
    texts = tmp_path / "text.json"
    assert dump.main([str(tmp_path / "가나.pdf"), "--org", "miraeasset", "--text", str(text), "--out", str(out), "--page-text-out", str(texts)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["출처"]["해시"] == hashlib.sha256(b"x").hexdigest()[:16]
    assert json.loads(texts.read_text(encoding="utf-8")) == {"1": json.loads(text.read_text(encoding="utf-8"))[0]}
    assert split.main([str(out), "--out", str(tmp_path / "bundles"), "--name", "A0000"]) == 0
    assert (tmp_path / "bundles" / "A0000_B01.json").exists()
    with pytest.raises(SystemExit):         # 확정한 쪽별 글자가 없으면 멈춘다
        dump.main([str(tmp_path / "가나.pdf"), "--org", "miraeasset", "--out", str(out)])


def test_load_pages_formats(tmp_path):
    a, b, c = tmp_path / "a.json", tmp_path / "b.json", tmp_path / "c.txt"
    a.write_text('["가", "나"]', encoding="utf-8")
    b.write_text('{"2": "나"}', encoding="utf-8")
    c.write_text("===== 1쪽 =====\n가\n", encoding="utf-8")
    assert M.load_pages(a) == {1: "가", 2: "나"}
    assert M.load_pages(b) == {2: "나"}
    assert isinstance(M.load_pages(c), dict)
