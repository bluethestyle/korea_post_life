"""요약서가 아닌 문서(사업방법서)의 특약별 안내를 면책 날수의 근거로 읽는 길(대상 설정의 면책안내, extract/wait_guide.py).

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
from postlife.extract import wait_guide as W  # noqa: E402

KB = T.KBINSURE
ITEM = "1) 가나 관련 보장의 90일 면책기간 적용"
PAGES = {7: f"(1) 재가나암진단비(간편가입), 재가나암진단비 특별약관\n{ITEM}\n(2) 신재암진단비(하나,둘 포함)(간편가입) 특별약관\n{ITEM}",
         8: "(3) 재다라진단비(간편가입) 특별약관\n1) 다라 관련 보장의 180일 면책기간 적용",
         9: "2) 마바 보장의 면책기간은 1년"}
ORDER = {"요약서특약명": "신재암진단비 (둘, 하나 포함)(간편가입)", "안내특약명": "신재암진단비(하나,둘 포함)(간편가입)", "근거": "어순만 다름"}
SETTING = {"문서": "사업방법서", "쪽": [7], "특약명짝": [ORDER], "근거": "지어낸 근거"}
INDEX = [{"상품코드": "TEST1", "문서": "상품요약서", "저장이름": "TEST1_요약서", "해시": "h"},
         {"상품코드": "TEST1", "문서": "사업방법서", "저장이름": "TEST1_방법서", "해시": "m"}]
RIDERS = ["재가나암진단비(간편가입)", "신재암진단비 (둘, 하나 포함)(간편가입)", "재다라진단비(간편가입)", "가나암진단비(간편가입)"]


def data(form="kbinsure"):
    return {"형식": RR.PIECES_FORMAT, "출처": {"문서": "TEST1_요약서", "꼴": form}, "조각": [
        {"특별약관": n, "구분": "가나", "적용범위": "", "첫쪽": 10, "끝쪽": 10, "세부보장": [
            {"보장명": n, "지급사유": "재가나암 보장개시일주4) 이후에 재가나암으로 진단된 경우", "지급금액": "가입금액", "쪽": 10, "적용범위": ""}]}
        for n in RIDERS]}


def value(number, days=90, page=None):
    return {**RR.DEFAULTS, "번호": number, "쪽": 10, "꼴": RR.RATIO, "지급률": 100, "면책일수": days, "보장개시일": "재가나암 보장개시일", "면책근거쪽": page}


@pytest.fixture
def docs(tmp_path, monkeypatch):
    (tmp_path / "TEST1_방법서.pdf").write_bytes(b"%PDF-1.4 test")
    (tmp_path / "index.json").write_text(json.dumps(INDEX, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(T, "page_subset", lambda pdf, numbers: {n: PAGES[n] for n in numbers if n in PAGES})
    return tmp_path


def read(docs, setting=SETTING, layout=KB):
    return W.read({"면책안내": setting}, INDEX, ["TEST1"], docs, RR.load_pieces(data()), layout)


def test_days_go_to_the_riders_named_in_the_guide(docs):
    waits, notes = read(docs)
    assert waits == {"재가나암진단비(간편가입)": 90, "신재암진단비(둘,하나포함)(간편가입)": 90} and len(notes) == 1
    assert [p.guide_days for p in W.attach(RR.load_pieces(data()), waits)] == [90, 90, 0, 0]
    both = replace(RR.load_pieces(data())[0], names=("재가나암진단비(간편가입)", "가나암진단비(간편가입)"))
    for days in (90, 120):      # 특약 이름이 둘이면 둘 다 안내에 있어야 붙인다
        assert W.attach([both], {"재가나암진단비(간편가입)": days})[0].guide_days == 0
    # 안내가 다음 쪽으로 이어지고 그 쪽에 다른 어순의 날수가 있으면 읽지 않는다(8쪽만 적어도 9쪽까지 본다)
    assert read(docs, {**SETTING, "쪽": [7, 8]})[0] == waits
    # 특약명짝이 없으면 어순이 다른 이름은 짝짓지 않는다
    assert list(read(docs, {"문서": "사업방법서", "쪽": [7]})[0]) == ["재가나암진단비(간편가입)"]
    assert W.read({}, INDEX, ["TEST1"], docs, [], T.MERITZ) == ({}, [])


def test_a_rider_with_two_guides_of_different_days_gets_none(docs, monkeypatch):
    head = "(1) 재가나암진단비(간편가입) 특별약관\n1) 가나 관련 보장의 {} 면책기간 적용\n(2) 끝"
    monkeypatch.setattr(T, "page_subset", lambda pdf, numbers: {7: head.format("90일"), 8: head.format("1년")})
    assert read(docs, {**SETTING, "쪽": [7, 8], "특약명짝": []})[0] == {} and read(docs, {**SETTING, "특약명짝": []})[0] != {}


def test_settings_that_do_not_fit_stop_or_leave_a_note(docs):
    with pytest.raises(ValueError, match="어순만"):
        read(docs, {**SETTING, "특약명짝": [{**ORDER, "안내특약명": "재가나암진단비(간편가입)"}]})
    with pytest.raises(ValueError, match="추출 단위에 없음"):
        read(docs, {**SETTING, "특약명짝": [{**ORDER, "요약서특약명": "없는진단비"}]})
    with pytest.raises(ValueError, match="wait_notes"):
        read(docs, layout=T.MERITZ)
    (docs / "TEST1_방법서.pdf").unlink()
    waits, notes = read(docs)
    assert waits == {} and "공시 수집 결과에 없어" in notes[0]


def test_machine_check_takes_the_guide_only_for_that_rider_and_those_days():
    piece = RR.load_pieces(data())[0]
    guided = replace(piece, guide_days=90)
    check = lambda p, v: [x for x in RR.machine_checks(p.covers[0], v, p, {10: "가나"})[0] if "면책일수" in x]  # noqa: E731
    assert check(guided, value("R001-1")) == [] and check(piece, value("R001-1")) != []
    assert check(guided, value("R001-1", days=180)) != []
    assert check(guided, value("R001-1", page=10)) != []          # 요약서 쪽을 근거로 적었으면 그 쪽에 있어야 한다
    assert RR.cover_fingerprint(guided, guided.covers[0]) == RR.cover_fingerprint(piece, piece.covers[0])


def test_compare_readers_reads_the_same_guide(docs, capsys):
    bundle = split_pieces.split(data(), "TEST1")[0]
    values = [value(f"R00{i}-1") for i in range(1, 5)]
    paths = {"p.json": data(), "b.json": bundle, "t.json": {"10": "가나"},
             "targets.json": {"상품": [{"면책안내": SETTING, "종형": [{"공시상품코드": "TEST1", "종형명": "가나형"}]}]}}
    paths |= {f"{bundle['묶음']}.{r}.json": {"형식": RR.FORMAT, "묶음": bundle["묶음"], "판독자": r, "값": values} for r in ("갑", "을")}
    for name, x in paths.items():
        (docs / name).write_text(json.dumps(x, ensure_ascii=False), encoding="utf-8")
    base = [str(docs / "b.json"), "--answers", str(docs), "--readers", "갑", "을", "--pieces", str(docs / "p.json"),
            "--page-text", str(docs / "t.json"), "--out", str(docs / "v.jsonl")]
    more = ["--targets", str(docs / "targets.json"), "--docs", str(docs)]
    for args, clean in ((base + more, [True, True, False, False]), (base, [False] * 4)):
        assert C.main(args) == 0
        lines = [json.loads(x) for x in (docs / "v.jsonl").read_text(encoding="utf-8").splitlines()]
        assert [not x["기계검사"]["갑"]["문제"] and not x["기계검사"]["을"]["문제"] for x in lines] == clean
    with pytest.raises(SystemExit):
        C.main(base + more[:2])                 # --docs 없이 --targets만
    (docs / "index.json").write_text("[]", encoding="utf-8")
    with pytest.raises(SystemExit):
        C.main(base + more)                     # 출처 문서가 공시 수집 결과에 없음
    assert "TEST1_요약서" in capsys.readouterr().err


@pytest.mark.parametrize("on", [True, False])
def test_loading_reads_the_same_guide(tmp_path, monkeypatch, on):
    folder = tmp_path / "out"
    folder.mkdir()
    for e in TP.INDEX:
        (folder / f"{e['저장이름']}.pdf").write_bytes(b"%PDF-1.4 test")
    monkeypatch.setattr(L, "read_pieces", lambda pdf, layout: (TP.views(), {1: "가나"}))
    monkeypatch.setitem(TP.PIECES["조각"][0]["세부보장"][0], "지급사유", "가나보장개시일 이후 가나병으로 진단이 확정되면 지급")
    title = TP.views()[0].title
    monkeypatch.setattr(T, "page_subset", lambda pdf, numbers: {7: f"(1) {title} 특별약관\n{ITEM}"})
    path = tmp_path / "values.jsonl"
    line = TP.line("R001-1", "확정", TP.reading(면책일수=90, 보장개시일="가나보장개시일"))
    path.write_text(json.dumps(line, ensure_ascii=False) + "\n", encoding="utf-8")
    targets = TP.targets()
    if on:
        for p in targets["상품"]:
            p["면책안내"] = {"문서": "사업방법서", "쪽": [7], "근거": "지어낸 근거"}
    report = L.build(targets, TP.INDEX, folder, {"Z1": path}, layout=replace(L.layout_of("meritz"), wait_notes=True))
    assert ("R001-1" in TP.numbers_of(report)) is on and any("면책안내" in n for n in report.notes) is on
