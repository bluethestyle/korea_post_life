"""표 밖의 면책 각주와 특약별 안내(tables.with_wait_notes)를 기계 검사용 줄로 바꾸는 부분.

KB손해보험 요약서는 면책 날수를 "이름 : 계약일로부터 … N일" 각주와, 특약 이름 제목 아래에 면책기간의 날수만 적은 안내에도 싣는다.
이름과 글은 모두 지어낸 것이다(공시 문서의 글이 아니다).
"""
import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as C  # noqa: E402
import load_reader_product as L  # noqa: E402
import split_pieces  # noqa: E402
import test_load_reader_product as TP  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables as T  # noqa: E402

KB = T.KBINSURE
FROM = "계약일로부터 그날을 포함하여"
FOOT = "\n".join([
    f"주1) 가나보장개시일은 {FROM} 90일이 지난날의 다음날입니다.",
    f"주2) 다라에 대한 보장개시일 : {FROM} 1년이 지난날의 다음날",
    f"주3) 마바 수술비의 가나보장개시일 : {FROM} 30일이 지난",
    "날의 다음날",
    "주4) 첫 번째 재가나암 : 첫 번째암 진단확정일부터 그날을 포함하여 2년이 지난날의 다음날",
    "주5) 유사가나암 : 사아암, 자차암",
    f"6. 카타(하나) 산정특례 보장개시일 : {FROM} 5년이 지난날의 다음날",
    "- 116 -"])
GUIDE = "\n".join([
    "(1) 재가나암진단비, 재가나암진단비【갱신계약】 특별약관",
    "1) 가입 나이가 많은 경우 가나 관련 보장의 90일 면책기간 적용",
    "2) 재가나암 보장은 첫 번째암 진단확정일로부터 2년이 지나고 진단받은 경우",
    "(2) 재다라진단비 특별약관",
    "1) 재다라 보장은 진단확정일로부터 2년이 지나고 진단받은 경우",
    "(3) 신재가나암진단비(하나, 둘 포함), 신재가나암진단비(하나, 둘 포함)【갱신",
    "계약】특별약관",
    "1) 가입 나이가 많은 경우 가나 관련 보장의 180일 면책기간 적용"])
TITLES = ["재가나암진단비", "재가나암진단비 【갱신계약】", "재다라진단비", "신재가나암진단비(하나, 둘 포함)", "신재가나암진단비(하나, 둘 포함)【갱신계약】"]


def added(text, names=TITLES, layout=KB):
    out = T.with_wait_notes({1: text}, names, layout)[1]
    assert out.startswith(text)
    return out[len(text):].strip("\n").split("\n") if out != text else []


def test_colon_footnotes_counted_from_the_contract_date_are_read():
    assert added(FOOT) == ["다라에대한보장개시일 365일면책", "마바수술비의가나보장개시일 30일면책", "카타(하나)산정특례보장개시일 1825일면책"]
    page = T.with_wait_notes({1: FOOT}, [], KB)[1]
    assert RR.wait_days_on_page("다라에 대한 보장개시일", page) == {365} and RR.wait_days_on_page("다라에 대한 보장개시일", FOOT) == set()
    assert RR.wait_days_on_page("마바 수술비의 가나보장개시일", page) == {30}
    # 긴 이름의 꼬리나 다른 이름은 그 날수로 읽지 않는다. 앞선 진단일부터 세는 각주도 읽지 않는다
    assert RR.wait_days_on_page("가나보장개시일", page) == {90}
    assert RR.wait_days_on_page("보장개시일", page) == RR.wait_days_on_page("보장개시일", FOOT)
    assert RR.wait_days_on_page("재가나암 보장개시일", page) == set() and RR.wait_days_on_page("재가나암", page) == set()


def test_guide_items_give_days_only_to_the_riders_in_their_own_head():
    assert added(GUIDE) == ["재가나암진단비 90일면책", "재가나암진단비【갱신계약】 90일면책",
                            "신재가나암진단비(하나,둘포함) 180일면책", "신재가나암진단비(하나,둘포함)【갱신계약】 180일면책"]
    page = T.with_wait_notes({1: GUIDE}, TITLES, KB)[1]
    assert [RR.wait_days_on_page(n, page) for n in TITLES] == [{90}, {90}, set(), {180}, {180}]
    assert all(RR.wait_days_on_page(n, GUIDE) == set() for n in TITLES)
    # 추출 단위의 특약 이름과 다른 제목은 읽지 않는다
    assert added(GUIDE, ["재가나암진단비(간편가입)", "가나암진단비"]) == []


@pytest.mark.parametrize("head, body", [
    ("(1) 재가나암진단비, 재다라진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용"]),               # 서로 다른 특약 둘
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "2) 다라 관련 보장의 1년 면책기간 적용"]),   # 날수 둘
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "2) 다라는 1년 면책기간을 둠"]),              # 다른 글의 날수
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "2) 다라는 면책기간 없음"]),       # 면책이 없는 경우가 있음
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "2) 다라 보장의 면책기간은 1년"]),     # 어순이 다른 날수
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "① 세부 항목", "2) 다라 보장의 면책기간은 1년"]),   # 세부 항목 뒤
    ("(1) 재가나암진단비 특별약관", ["⑨ 다른 안내", "1) 가나 관련 보장의 90일 면책기간 적용"]),                        # 다른 절의 항목
    ("(1) 재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용", "2) 다라는 1년간 면책"]),                 # "면책기간"이 아닌 말
    ("(1) 재가나암진단비 특별약관", ["1) 재가나암은 진단확정일로부터 90일이 지난 뒤 보장"]),                     # 면책기간이 아닌 날수
    ("(1) 재가나암진단비 특별약관", ["(2) 다라진단비 특별약관", "1) 가나 관련 보장의 90일 면책기간 적용"]),        # 다음 안내의 날수
    ("재가나암진단비 특별약관", ["1) 가나 관련 보장의 90일 면책기간 적용"]),                                   # 안내 제목의 번호가 없음
])
def test_guide_items_that_are_not_clear_are_not_read(head, body):
    assert added("\n".join([head, *body])) == []


def test_other_layouts_keep_the_page_text():
    for layout in (T.SAMSUNGFIRE, T.MERITZ, T.KBLIFE, T.HYUNDAI, None, replace(KB, wait_notes=False)):
        assert T.with_wait_notes({1: FOOT, 2: GUIDE}, TITLES, layout) == {1: FOOT, 2: GUIDE}


SIDE = "\n".join([f"주1) 특례자(하나) 대상 보장개시일 : {FROM} 90일이 지난날의 다음날", f"주2) 특례자(둘) 대상 보장개시일 : {FROM} 5년이 지난날의 다음날",
                  f"주3) 특례자(셋) 환자 보장개시일 : {FROM} 90일이 지난날의 다음날"])
SIDE_IS = SIDE.replace(" : ", "은 ").replace("주1)", "주) 1.").replace("주2)", "2.").replace("주3)", "3.")


@pytest.mark.parametrize("text", [SIDE, SIDE_IS])
def test_shortened_start_names_are_not_paired_with_a_footnote(text):
    """닫는 괄호 뒤만 적은 이름은 날수가 다른 두 각주와도, 하나뿐인 각주와도 짝짓지 않는다. 전체 이름은 그대로 읽는다."""
    page = T.with_wait_notes({1: text}, [], KB)[1]
    assert RR.wait_days_on_page("특례자(하나) 대상 보장개시일", page) == {90}
    assert RR.wait_days_on_page("특례자(둘) 대상 보장개시일", page) == {1825}
    assert RR.wait_days_on_page("대상 보장개시일", page) == set() and RR.wait_days_on_page("환자 보장개시일", page) == set()
    cover = RR.CoverView("R001-2", "둘 대상보장", "특례자(둘) 대상 보장개시일주2) 이후에 진단된 경우", "가입금액", 1)
    v = {**RR.DEFAULTS, "번호": "R001-2", "꼴": RR.RATIO, "지급률": 100, "면책일수": 90, "보장개시일": "대상 보장개시일", "면책근거쪽": 1}
    assert any(x.startswith("숫자없음: 면책일수 90") for x in RR.machine_checks(cover, v, None, {1: page})[0])
    ok = {**v, "보장개시일": "특례자(하나) 대상 보장개시일"}
    assert RR.machine_checks(cover, ok, None, {1: page})[0] == []


def test_other_companies_keep_the_boundary_rule_after_a_closing_bracket():
    page = T.with_wait_notes({1: SIDE_IS}, [], T.HYUNDAI)[1]
    assert type(page) is str and RR.wait_days_on_page("대상 보장개시일", page) == {90, 1825}


def test_a_name_with_two_different_days_on_the_page_is_not_read():
    twice = f"주1) 가나보장개시일 : {FROM} 90일이 지난날의 다음날\n주2) 가나보장개시일은 {FROM} 1년이 지난날의 다음날"
    assert RR.wait_days_on_page("가나보장개시일", T.with_wait_notes({1: twice}, [], KB)[1]) == set()
    # 각주에 없는 이름은 기존 규칙으로 읽되 날수가 하나일 때만 받는다
    loose = f"{SIDE}\n가나진단비 90일 면책\n다라진단비 90일 면책\n다라진단비 1년 면책"
    page = T.with_wait_notes({1: loose}, [], KB)[1]
    assert RR.wait_days_on_page("가나진단비", page) == {90} and RR.wait_days_on_page("다라진단비", page) == set()


def test_a_whole_footnote_name_wins_over_the_tail_of_a_longer_one():
    text = f"주) 1. 가나보장개시일은 {FROM} 1년이 지난날의 다음날입니다.\n2. 특례(하나) 가나보장개시일은 {FROM} 90일이 지난날의 다음날입니다."
    assert RR.wait_days_on_page("가나보장개시일", T.with_wait_notes({1: text}, [], KB)[1]) == {365}


def test_a_rider_name_that_is_only_the_tail_of_a_guide_title_gets_no_days():
    page = T.with_wait_notes({1: "(1) 재진단(하나)가나진단비 특별약관\n1) 가나 관련 보장의 90일 면책기간 적용"}, ["재진단(하나)가나진단비", "가나진단비"], KB)[1]
    assert RR.wait_days_on_page("재진단(하나) 가나진단비", page) == {90} and RR.wait_days_on_page("가나진단비", page) == set()


def test_guide_heads_may_list_the_simple_and_renewal_names_of_one_rider():
    text = "\n".join(["(1) 재가나암진단비(간편가입), 재가나암진단비, 재가나암진단비(간편가입)【갱신계약】 특별약관", "1) 가나 관련 보장의 90일 면책기간 적용"])
    assert [n for n, _ in T.guide_waits(text)] == ["재가나암진단비(간편가입)", "재가나암진단비", "재가나암진단비(간편가입)【갱신계약】"]


def test_a_guide_that_goes_on_to_the_next_page_is_read_with_that_page():
    head, item = "(1) 재가나암진단비 특별약관", "1) 가나 관련 보장의 90일 면책기간 적용"
    more, other = "2) 다라 보장의 면책기간은 1년", "(2) 재다라진단비 특별약관"
    read = lambda first, second: T.with_wait_notes({1: first, 2: second}, TITLES, KB)[1] != first  # noqa: E731
    assert not read(f"{head}\n{item}", more) and read(f"{head}\n{item}", f"{other}\n{more}") and read(f"{head}\n{item}", "2) 다른 안내")
    assert read(f"{head}\n{item}\n{other}", more)         # 이 쪽에서 끝난 안내는 다음 쪽을 보지 않는다


def kb_pieces(form="kbinsure"):
    cover = {"보장명": "다라진단비", "지급사유": "다라에 대한 보장개시일주2) 이후에 다라로 진단된 경우", "지급금액": "가입금액", "쪽": 10, "적용범위": ""}
    again = {**cover, "보장명": "재가나암진단비", "지급사유": "재가나암 보장개시일주4) 이후에 재가나암으로 진단된 경우"}
    return {"형식": RR.PIECES_FORMAT, "출처": {"문서": "TEST1_가상상품_상품요약서", "꼴": form}, "조각": [
        {"특별약관": c["보장명"], "구분": "가나", "적용범위": "", "첫쪽": 10, "끝쪽": 10, "세부보장": [c]} for c in (cover, again)]}


@pytest.mark.parametrize("form, clean", [("kbinsure", True), ("hyundai", False)])
def test_compare_readers_checks_with_the_notes_of_the_pieces_layout(tmp_path, form, clean):
    data = kb_pieces(form)
    bundle = split_pieces.split(data, "TEST1")[0]
    values = [{**RR.DEFAULTS, "번호": "R001-1", "쪽": 10, "꼴": RR.RATIO, "지급률": 100, "면책일수": 365,
               "보장개시일": "다라에 대한 보장개시일", "면책근거쪽": 116},
              {**RR.DEFAULTS, "번호": "R002-1", "쪽": 10, "꼴": RR.RATIO, "지급률": 100, "면책일수": 90,
               "보장개시일": "재가나암 보장개시일", "면책근거쪽": 39}]
    paths = {"p.json": data, "b.json": bundle, "t.json": {"39": GUIDE, "116": FOOT}}
    paths |= {f"{bundle['묶음']}.{r}.json": {"형식": RR.FORMAT, "묶음": bundle["묶음"], "판독자": r, "값": values} for r in ("갑", "을")}
    for name, x in paths.items():
        (tmp_path / name).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "v.jsonl"
    assert C.main([str(tmp_path / "b.json"), "--answers", str(tmp_path), "--readers", "갑", "을", "--pieces", str(tmp_path / "p.json"),
                   "--page-text", str(tmp_path / "t.json"), "--out", str(out)]) == 0
    lines = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [not x["기계검사"]["갑"]["문제"] for x in lines] == [clean, clean]
    assert [x["자동판정"] == RR.CONFIRMED for x in lines] == [clean, clean]


def test_loading_gives_the_machine_check_the_same_page_text(tmp_path, monkeypatch):
    """적재도 표 형식의 wait_notes를 보고 쪽 글자에 날수 줄을 붙인다. 형식이 끄면 붙이지 않아 행이 만들어지지 않는다."""
    folder = tmp_path / "out"
    folder.mkdir()
    for e in TP.INDEX:
        (folder / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    (folder / "index.json").write_text(json.dumps(TP.INDEX, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (TP.views(), {116: FOOT}))
    path = tmp_path / "values.jsonl"
    line = TP.line("R001-1", "확정", TP.reading(면책일수=365, 보장개시일="다라에 대한 보장개시일", 면책근거쪽=116))
    path.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")
    base = L.layout_of("meritz")
    for on in (True, False):
        report = L.build(TP.targets(), TP.INDEX, folder, {"Z1": path}, layout=replace(base, wait_notes=on))
        assert ("R001-1" in TP.numbers_of(report)) is on


def test_carry_reads_the_notes_of_the_old_document_too(tmp_path):
    """이월은 이전 쪽 글자에도 각주 풀이를 적용한다. 적용하지 않으면 이전 문서의 기계 검사만 "숫자없음"이 되어 옮기지 못한다."""
    data = kb_pieces()
    piece, cover = RR.covers_by_number(RR.load_pieces(data))["R001-1"]
    v = RR.stored_value({**RR.DEFAULTS, "쪽": 10, "꼴": RR.RATIO, "지급률": 100, "면책일수": 365, "보장개시일": "다라에 대한 보장개시일", "면책근거쪽": 116})
    old = {"번호": "R001-1", "쪽": 10, "조각지문": RR.cover_fingerprint(piece, cover), "갑": v, "을": v, "판정": RR.CONFIRMED, "판정값": None}
    for name, x in {"p.json": data, "old.json": {"116": FOOT}, "new.json": {"117": FOOT}}.items():
        (tmp_path / name).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    (tmp_path / "v.jsonl").write_text(json.dumps(old, ensure_ascii=False) + "\n", encoding="utf-8")
    assert C.main(["--carry", str(tmp_path / "v.jsonl"), "--carry-pieces", str(tmp_path / "p.json"), "--carry-pages", str(tmp_path / "old.json"),
                   "--pieces", str(tmp_path / "p.json"), "--page-text", str(tmp_path / "new.json"), "--readers", "갑", "을",
                   "--out", str(tmp_path / "out.jsonl"), "--carry-report", str(tmp_path / "r.json")]) == 0
    assert json.loads((tmp_path / "r.json").read_text(encoding="utf-8"))["옮기지 않음"] == {}
    moved = json.loads((tmp_path / "out.jsonl").read_text(encoding="utf-8"))
    assert moved["이월"] == {"번호": "R001-1", "쪽": 10} and moved["갑"]["면책근거쪽"] == 117
