"""급부 표 아래 풀이와 특약별 면책기간 표의 날수(tables.with_wait_marks). NH농협손해보험 요약서의 형식이다.

이름과 글은 모두 지어낸 것이다(공시 문서의 글이 아니다). 바르게 읽은 날수는 통과하고, 다른 특약의 날수, 감액기간, 면책이 걸리지 않는 세부보장은
통과하지 않는지 함께 본다.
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

NH = T.NHFIRE
STAR = "** 암보장개시일 : 암(가피부암/나샘암 제외)의 경우 계약일을 포함하여 90일이 지난날의 다음날로 하\n며, 가피부암/나샘암의 경우 계약일로 함."


def row(page, names, wait, detail="", cut="가입후 1년미만", part=0):
    return T.WaitRow(page, part, names, detail, wait, T.wait_days_text(wait), cut, "○")


def cover(number, name, reason, amount="가입금액\n※1년미만 50%지급", page=5):
    return RR.CoverView(number, name, reason, amount, page)


def piece(index, title, *reasons):
    covers = tuple(cover(RR.number(index, k), title, r) for k, r in enumerate(reasons, 1))
    return RR.PieceView(index, title, (), "가나 관련 특별약관", "", 5, 5, covers)


ROWS = [row(7, "가나암진단비", "90일 면책"), row(7, "다라병진단비", "-"),
        row(7, "마바치료비(하나)\n사아치료비(최초1회\n한)", "90일 면책", "암(가피부암제외)"),
        row(7, "마바치료비(하나)\n사아치료비(최초1회\n한)", "-", "가피부암"),
        # 8쪽 첫 행들은 앞 쪽의 칸이 이어져 비어 있다
        row(8, "자차치료비", "", cut=""), row(8, "카타치료비", "", cut=""), row(8, "파하석진단비", "1년면책", cut="-"),
        row(8, "거너병수술비", "", cut="-")]
PIECES = [piece(1, "가나암진단비", "암보장개시일 이후 가나암으로 진단 확정된 경우"),
          piece(2, "다라병진단비", "다라병으로 진단 확정된 경우"),
          piece(3, "마바치료비(하나)", "암보장개시일 이후 암(가피부암 제외)으로 치료를 받은 경우", "가피부암으로 치료를 받은 경우"),
          piece(4, "사아치료비(최초1회한)", "보장개시일 이후 암 또는 가피부암으로 치료를 받은 경우"),
          piece(5, "자차치료비", "보장개시일 이후 암으로 치료를 받은 경우"),
          piece(6, "파하석진단비", "보장개시일 이후 파하석으로 진단 확정된 경우"),
          piece(7, "거너병수술비", "거너병으로 수술을 받은 경우"),
          piece(8, "가나암진단비(별도)", "보장개시일 이후 가나암으로 진단 확정된 경우")]


def marked(pages=None, rows=ROWS, pieces=PIECES, layout=NH, pairs=None, monkeypatch=None):
    with pytest.MonkeyPatch.context() as m:
        m.setattr(T, "wait_table", lambda pdf, pages=None: rows)
        return T.with_wait_marks(Path("x.pdf"), pages or {5: "급부 표", 6: STAR, 7: "표 글자", 8: "표 글자"}, pieces, layout, pairs)


def problems(pages, p, k=1, days=90, start="암보장개시일", page=6):
    v = {**RR.DEFAULTS, "번호": p.covers[k - 1].number, "쪽": 5, "꼴": RR.RATIO, "지급률": 100, "면책일수": days, "보장개시일": start,
         "면책근거쪽": page, "감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]}
    return [x for x in RR.machine_checks(p.covers[k - 1], v, p, pages)[0] if "면책일수" in x or "보장개시일" in x]


# ---------------------------------------------------------------------------
# 풀이와 표 읽기
# ---------------------------------------------------------------------------

def test_star_note_under_the_table_gives_the_days_of_the_named_start():
    assert T.star_waits(STAR) == [("암보장개시일", 90)] and T.star_waits(STAR.replace("**", "*")) == [("암보장개시일", 90)]
    for other in (STAR.replace("** ", ""),                                  # 표시가 없는 글(지급사유 안의 글)
                  STAR.replace("계약일을 포함하여", "가나 진단일을 포함하여"),       # 계약일부터 세지 않는다
                  STAR.replace("암보장개시일", "유사암보장개시일"),
                  "** 가나 : 암의 경우 1년미만 50% 감액"):
        assert T.star_waits(other) == []


def test_blank_cells_at_the_top_of_a_page_take_the_rows_of_the_page_before():
    filled = T.fill_continued(ROWS)
    assert [(r.page, r.names_text, r.detail, r.days) for r in filled[4:]] == [
        (8, "자차치료비", "암(가피부암제외)", (90,)), (8, "자차치료비", "가피부암", (0,)),
        (8, "카타치료비", "암(가피부암제외)", (90,)), (8, "카타치료비", "가피부암", (0,)),
        (8, "파하석진단비", "", (365,)), (8, "거너병수술비", "", ())]           # 쪽 가운데의 빈 칸은 채우지 않는다
    # 대상 칸에 글이 있는 행과, 바로 앞 쪽이 아닌 쪽의 칸은 물려받지 않는다
    assert T.fill_continued([ROWS[0], row(8, "자차치료비", "", "가피부암")])[1].days == ()
    assert T.fill_continued([ROWS[0], row(9, "자차치료비", "")])[1].days == ()


def test_days_go_to_the_rider_named_in_the_table():
    found = T.marked_waits(T.fill_continued(ROWS), [(p.title, len(p.covers)) for p in PIECES])
    # 대상마다 날수가 다른 행은 세부보장이 둘인 특약(마바치료비)에 주지 않는다
    assert found == {7: [("가나암진단비", 90), ("사아치료비(최초1회한)", 90)], 8: [("자차치료비", 90), ("파하석진단비", 365)]}
    # 괄호를 다르게 묶은 이름은 다른 특약일 수 있어 짝짓지 않는다
    assert T.marked_waits([row(7, "가나치료비(하나,둘)", "90일면책")], [("가나치료비(하나)(둘)", 1)]) == {}


def test_simple_names_share_one_row_of_the_table():
    rows = [row(7, "(비갱신형/갱신형)가나암진단비(하나)(간편가입)\n(비갱신형/갱신형)다라병진단비(간편가\n입)", "90일\n면책"),
            row(7, "갱신형 마바치료비(최초1회한)(간편가입)", "1년면책")]
    names = ["가나암진단비(하나)(325간편가입)", "갱신형 가나암진단비(하나)(325간편가입)", "가나암진단비(하나)(355간편가입)", "다라병진단비(325간편가입)",
             "마바치료비(최초1회한)(325간편가입)", "갱신형 마바치료비(최초1회한)(325간편가입)", "가나암진단비(하나)"]
    found = dict(T.marked_waits(rows, [(n, 1) for n in names])[7])
    assert found == {**{n: 90 for n in names[:4]}, names[5]: 365}


def test_a_name_written_differently_in_the_table_needs_a_pair_in_the_targets():
    rows, unit = [row(7, "가나치료비(연간1회한)", "90일면책")], [piece(1, "가나치료비(다라제외)(연간1회한)", "보장개시일 이후 암으로 치료를 받은 경우")]
    pairs = {"가나치료비(다라제외)(연간1회한)": "가나치료비(연간1회한)"}
    assert problems(marked(rows=rows, pieces=unit), unit[0], start="보장개시일", page=7)
    assert not problems(marked(rows=rows, pieces=unit, pairs=pairs), unit[0], start="보장개시일", page=7)
    assert T.wait_pairs({"면책표특약명짝": [{"요약서특약명": k, "면책표특약명": v, "근거": "가상"} for k, v in pairs.items()]}) == pairs
    with pytest.raises(ValueError, match="추출 단위에 없음"):
        marked(rows=rows, pieces=unit, pairs={"없는치료비": "가나치료비(연간1회한)"})


def test_other_layouts_keep_their_page_text():
    pages = {6: STAR}
    for layout in (T.KBINSURE, T.HYUNDAI, T.MERITZ, None):
        assert T.with_wait_marks(None, pages, PIECES, layout) == pages
        assert type(T.with_wait_marks(None, pages, PIECES, layout)[6]) is str
    assert problems({6: STAR}, PIECES[0])                     # 붙이지 않은 쪽 글자로는 날수를 찾지 못한다


# ---------------------------------------------------------------------------
# 기계 검사: 바른 짝만 통과
# ---------------------------------------------------------------------------

def test_right_days_pass_with_the_note_or_the_table():
    pages = marked()
    assert not problems(pages, PIECES[0]) and not problems(pages, PIECES[0], page=7)
    assert not problems(pages, PIECES[2])                                      # 마바치료비의 암 세부보장은 풀이로
    assert not problems(pages, PIECES[3], start="보장개시일", page=7)
    assert not problems(pages, PIECES[4], start="보장개시일", page=8)
    assert not problems(pages, PIECES[5], start="보장개시일", page=8, days=365)


@pytest.mark.parametrize("k, cover_no, days, start, page, why", [
    (0, 1, 365, "암보장개시일", 6, "감액기간 1년을 면책으로 읽음"), (0, 1, 365, "암보장개시일", 7, "감액기간 1년을 면책으로 읽음"),
    (0, 1, 90, "암보장개시일", 5, "날수가 없는 쪽"), (0, 1, 90, "암보장개시일", 8, "다른 특약만 있는 쪽"),
    (1, 1, 90, "암보장개시일", 6, "보장개시일이 걸리지 않는 특약"), (1, 1, 90, "보장개시일", 7, "표에 면책이 없는 특약"),
    (2, 2, 90, "암보장개시일", 6, "면책이 없는 세부보장에 풀이의 날수"), (2, 2, 90, "암보장개시일", 7, "면책이 없는 세부보장에 표의 날수"),
    (2, 1, 90, "암보장개시일", 7, "세부보장이 나뉜 특약의 표 날수"), (3, 1, 90, "암보장개시일", 6, "그 세부보장에 없는 보장개시일 이름"),
    (5, 1, 90, "보장개시일", 8, "다른 특약의 날수"), (6, 1, 365, "보장개시일", 8, "쪽 가운데 빈 칸"),
    (7, 1, 90, "보장개시일", 7, "이름 앞부분만 같은 특약")])
def test_wrong_pairs_do_not_pass(k, cover_no, days, start, page, why):
    assert problems(marked(), PIECES[k], cover_no, days, start, page), why


def test_the_text_of_a_table_page_is_not_searched_for_days_beside_a_name():
    """병합된 면책기간 칸은 글자로 풀면 다른 특약의 이름 바로 뒤에 온다. 그 쪽에서는 칸 단위로 읽은 날수만 받는다."""
    text = "가나암진단비\n다라병진단비 90일 면책 가입후 1년미만\n"
    pages = marked({5: "급부 표", 7: text})
    assert RR.wait_days_on_page("다라병진단비", text) == {90} and RR.wait_days_on_page("다라병진단비", pages[7]) == set()
    assert RR.wait_days_on_page(["가나암진단비", "없는 이름"], pages[7]) == {90}


def test_a_rider_with_two_day_counts_in_the_table_gets_none():
    rows = [row(7, "가나암진단비", "90일면책"), row(7, "가나암진단비", "1년면책")]
    pages = marked(rows=rows)
    assert problems(pages, PIECES[0], page=7) and problems(pages, PIECES[0], page=7, days=365)


# ---------------------------------------------------------------------------
# 기계 검사: 표에 날수가 있는 특약의 면책일수 0
# ---------------------------------------------------------------------------

def zero_marks(pages, p, k=1, **more):
    v = {**RR.DEFAULTS, "번호": p.covers[k - 1].number, "쪽": 5, "꼴": RR.RATIO, "지급률": 100,
         "감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}], **more}
    found, marks = RR.machine_checks(p.covers[k - 1], v, p, pages)
    assert not found
    return [x for x in marks if "면책일수가 0" in x]


@pytest.mark.parametrize("k, days", [(3, 90), (4, 90), (5, 365)])
def test_zero_is_marked_when_the_table_gives_days_for_an_unnamed_start(k, days):
    marks = zero_marks(marked(), PIECES[k])
    assert len(marks) == 1 and "특약별 면책기간 표" in marks[0] and f"({days}일)" in marks[0]
    assert zero_marks(marked(), PIECES[k], 꼴=RR.NO_ROW, 행없음사유="실제손해액", 지급률=None, 감액=[]) == marks     # 금액 없는 급부도 같다


def test_zero_is_marked_when_the_table_gives_two_day_counts():
    rows = ROWS + [row(8, "파하석진단비", "90일면책")]
    assert "(90, 365일)" in zero_marks(marked(rows=rows), PIECES[5])[0]


def test_zero_without_days_in_the_table_is_not_marked():
    pages = marked()
    assert not zero_marks(pages, PIECES[7])                     # 이름 앞부분만 같은 특약. 표에 이 특약의 날수가 없다
    assert not zero_marks(pages, PIECES[1])                     # 표에 면책이 없는 특약
    assert not zero_marks(pages, PIECES[2], 2)                  # 세부보장이 나뉜 특약의 면책이 없는 쪽
    assert not zero_marks(marked(pieces=[piece(4, "사아치료비(최초1회한)", "가피부암으로 치료를 받은 경우")]),
                          piece(4, "사아치료비(최초1회한)", "가피부암으로 치료를 받은 경우"))       # 지급사유가 보장개시일을 가리키지 않는다
    assert not zero_marks(pages, PIECES[3], 모름=[{"칸": "면책일수", "이유": "가상"}])


def test_zero_with_a_named_start_keeps_its_one_mark():
    assert zero_marks(marked(), PIECES[0]) == ["지급사유 본문이 보장개시일을 가리키는데 면책일수가 0"] == zero_marks({6: STAR}, PIECES[0])


def test_other_layouts_do_not_get_the_table_mark():
    for layout in (T.KBINSURE, T.HYUNDAI, T.MERITZ, None):
        for p in PIECES[3:6]:
            assert not zero_marks(marked(layout=layout), p)


# ---------------------------------------------------------------------------
# 형을 맨 끝 괄호에 적은 종형명, 주계약의 가입 형태
# ---------------------------------------------------------------------------

def test_segment_in_the_last_bracket_needs_the_layout_switch():
    names = ["5종(가나형Ⅱ(하나0%,둘50%)(325간편심사형))", "6종(갱신형(325간편심사형))", "1종(가나형Ⅱ(하나0%,둘50%)(355간편심사형))", "3종(325간편심사형 제외)"]
    assert RR.variants_for("325간편심사형", names, at_end=True) == names[:2]
    assert RR.variants_for("25간편심사형", names, at_end=True) == [] == RR.variants_for("간편심사형", names, at_end=True)
    assert RR.variants_for("325간편심사형", names) == [] == RR.variants_for("325간편심사형", names, in_kind=True)
    parts = [replace(PIECES[0], segment="325간편심사형"), replace(PIECES[1], segment="355간편심사형")]
    assert [p.index for p in L.variant_pieces(parts, names[0], NH, None)[0]] == [1]
    assert L.variant_pieces(parts, names[0], replace(NH, segment_at_end=False), None)[0] == []


# ---------------------------------------------------------------------------
# 교차 검증과 적재가 같은 날수를 쓴다
# ---------------------------------------------------------------------------

INDEX = [{"상품코드": "TEST1", "문서": "상품요약서", "저장이름": "TEST1_요약서", "해시": "h"}]


def data():
    return {"형식": RR.PIECES_FORMAT, "출처": {"문서": "TEST1_요약서", "꼴": "nhfire"}, "조각": [
        {"특별약관": p.title, "구분": "가나", "적용범위": "", "첫쪽": 5, "끝쪽": 5, "세부보장": [
            {"보장명": c.name, "지급사유": c.reason, "지급금액": c.amount, "쪽": 5, "적용범위": ""} for c in p.covers]} for p in PIECES[:1] + PIECES[3:5]]}


def test_compare_readers_reads_the_table_from_the_summary(tmp_path, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr(T, "wait_table", lambda pdf, pages=None: asked.append(pdf.name) or ROWS)
    bundle = split_pieces.split(data(), "TEST1")[0]
    base = {**RR.DEFAULTS, "쪽": 5, "꼴": RR.RATIO, "지급률": 100, "면책일수": 90, "감액": [{"기간": 1, "단위": "년", "값": 50, "값기준": "보험금"}]}
    values = [{**base, "번호": "R001-1", "보장개시일": "암보장개시일", "면책근거쪽": 6}, {**base, "번호": "R002-1", "보장개시일": "보장개시일", "면책근거쪽": 7},
              {**base, "번호": "R003-1", "보장개시일": "보장개시일", "면책근거쪽": 8}]
    paths = {"index.json": INDEX, "p.json": data(), "b.json": bundle, "t.json": {"5": "급부 표", "6": STAR, "7": "표", "8": "표"},
             "targets.json": {"상품": [{"종형": [{"공시상품코드": "TEST1", "종형명": "가나형"}]}]}}
    paths |= {f"{bundle['묶음']}.{r}.json": {"형식": RR.FORMAT, "묶음": bundle["묶음"], "판독자": r, "값": values} for r in ("갑", "을")}
    for name, x in paths.items():
        (tmp_path / name).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    args = [str(tmp_path / "b.json"), "--answers", str(tmp_path), "--readers", "갑", "을", "--pieces", str(tmp_path / "p.json"),
            "--page-text", str(tmp_path / "t.json"), "--out", str(tmp_path / "v.jsonl")]
    for more, clean in ((["--targets", str(tmp_path / "targets.json"), "--docs", str(tmp_path)], [True] * 3), ([], [True, False, False])):
        assert C.main(args + more) == 0
        lines = [json.loads(x) for x in (tmp_path / "v.jsonl").read_text(encoding="utf-8").splitlines()]
        assert [not x["기계검사"]["갑"]["문제"] for x in lines] == clean
    assert asked == ["TEST1_요약서.pdf"] and "면책기간 표를 읽지 않음" in capsys.readouterr().out

    # 두 판독이 같은 0을 적은 행: 표를 읽으면 확정하지 않는다
    zero = [{**x, "면책일수": 0, "보장개시일": "", "면책근거쪽": None} for x in values]
    for r in ("갑", "을"):
        name = f"{bundle['묶음']}.{r}.json"
        (tmp_path / name).write_text(json.dumps({**paths[name], "값": zero}, ensure_ascii=False), encoding="utf-8")
    assert C.main(args + ["--targets", str(tmp_path / "targets.json"), "--docs", str(tmp_path)]) == 0
    lines = [json.loads(x) for x in (tmp_path / "v.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["자동판정"] == "확정" for x in lines] == [False] * 3
    assert all(sum("면책일수가 0" in m for m in x["기계검사"][r]["표시"]) == 1 for x in lines for r in ("갑", "을"))


@pytest.mark.parametrize("on", [True, False])
def test_loading_reads_the_note_and_the_table(tmp_path, monkeypatch, on):
    for e in TP.INDEX:
        (tmp_path / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setitem(TP.PIECES["조각"][0]["세부보장"][0], "지급사유", "암보장개시일 이후 가나병으로 진단이 확정되면 지급")
    title = TP.views()[0].title
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (TP.views(), {1: "가나", 6: STAR, 7: "표"}))
    monkeypatch.setattr(T, "wait_table", lambda pdf, pages=None: [row(7, title, "90일면책")])
    for page in (6, 7):
        line = TP.line("R001-1", "확정", TP.reading(면책일수=90, 보장개시일="암보장개시일", 면책근거쪽=page))
        path = tmp_path / f"values{page}.jsonl"
        path.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")
        report = L.build(TP.targets(), TP.INDEX, tmp_path, {"Z1": path}, layout=replace(L.layout_of("meritz"), wait_marks=on))
        assert ("R001-1" in TP.numbers_of(report)) is on
