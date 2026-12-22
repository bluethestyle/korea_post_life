"""교체된 공시 문서로 검증 결과를 옮기는 길: compare_readers.py --carry, split_pieces.py --numbers, 특약을 골라 켜는 표읽기.

이전 문서와 새 문서는 추출 단위 순번과 쪽이 다르다. 추출 단위, 쪽 글자, 담보 이름은 모두 지어낸 것이다.
"""
import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import compare_readers as CR  # noqa: E402
import split_pieces  # noqa: E402
from postlife.extract import reader_rows as RR  # noqa: E402
from postlife.extract import tables  # noqa: E402

READERS = ["sonnet", "opus"]


def cover(name, reason, amount="가입금액", page=10):
    return {"보장명": name, "지급사유": reason, "지급금액": amount, "쪽": page, "적용범위": ""}


def piece(title, covers, segment=""):
    pages = [c["쪽"] for c in covers]
    return {"특별약관": title, "구분": "선택계약", "적용범위": "", "첫쪽": min(pages), "끝쪽": max(pages), "형": segment,
            "세부보장": covers}


def data(*pieces):
    return {"형식": RR.PIECES_FORMAT, "출처": {"문서": "test_요약서"}, "조각": list(pieces)}


OLD = data(
    piece("가나 진단비", [cover("가나 진단비", "가나보장개시일 이후 가나병으로 진단 확정된 경우")]),              # R001 면책 날수는 20쪽에만
    piece("다라 진단비", [cover("다라 진단비", "다라병으로 진단 확정된 경우")]),                                # R002 새 문서에서 없어짐
    piece("마바 치료비", [cover("마바 치료비", "가암으로 치료받은 경우", page=11),
                       cover("마바 치료비", "나암으로 치료받은 경우", "가입금액의 20%", page=11)]),             # R003 이름이 같은 두 행
    piece("사아 수술비", [cover("사아 수술비", "사아병으로 수술받은 경우", page=12)]),                          # R004 금액이 바뀜
)
NEW = data(
    piece("새 진단비", [cover("새 진단비", "새병으로 진단 확정된 경우")]),                                     # R001 새 특약
    piece("가나 진단비", [cover("가나 진단비", "가나보장개시일 이후 가나병으로 진단 확정된 경우", page=11)]),
    piece("마바 치료비", [cover("마바 치료비", "가암으로 치료받은 경우", page=12),
                       cover("마바 치료비", "나암으로 치료받은 경우", "가입금액의 20%", page=12)]),
    piece("사아 수술비", [cover("사아 수술비", "사아병으로 수술받은 경우", "가입금액의 50%", page=13)]),
)
START = "보장개시일 안내\n※ 가나보장개시일은 계약일부터 90일이 지난 다음날\n그 밖의 보장은 계약일부터\n"
OLD_PAGES = {1: "표지\n가나다라 요약서", 20: START}
NEW_PAGES = {1: "표지\n가나다라 요약서", 21: "끼어든 쪽\n다른 이야기", 22: START}


def reading(page, **values):
    return RR.stored_value({**RR.DEFAULTS, "쪽": page, "꼴": RR.RATIO, "지급률": 100, **values})


def line(source, number, value, **extra):
    p, c = RR.covers_by_number(RR.load_pieces(source))[number]
    return {"번호": number, "쪽": c.page, "특약명": p.title, "급부명": c.name, "조각지문": RR.cover_fingerprint(p, c),
            "sonnet": value, "opus": copy.deepcopy(value), "판정": "확정", "판정값": None, **extra}


def old_lines():
    waiting = {"면책일수": 90, "보장개시일": "가나보장개시일", "면책근거쪽": 20}
    return [line(OLD, "R001-1", reading(10, **waiting)), line(OLD, "R002-1", reading(10)),
            line(OLD, "R003-1", reading(11, 대상="가암")), line(OLD, "R003-2", reading(11, 대상="나암", 지급률=20)),
            line(OLD, "R004-1", reading(12))]


def carried(old=OLD, new=NEW, lines=None, new_pages=None):
    return CR.carry(lines or old_lines(), RR.load_pieces(old), RR.load_pieces(new), OLD_PAGES, new_pages or NEW_PAGES, READERS)


def test_same_content_moves_to_the_new_number_and_page():
    result = carried()
    moved = {x["번호"]: x for x in result["줄"]}
    assert list(moved) == ["R002-1", "R003-1", "R003-2"]
    first = moved["R002-1"]
    assert (first["쪽"], first["sonnet"]["쪽"], first["sonnet"]["면책근거쪽"], first["opus"]["면책근거쪽"]) == (11, 11, 22, 22)
    assert first["이월"] == {"번호": "R001-1", "쪽": 10}
    # 쪽 말고는 값이 그대로이고, 지문은 새 추출 단위의 지문이라 적재가 받아들인다
    before = old_lines()[0]
    assert {k: v for k, v in first["opus"].items() if k not in ("쪽", "면책근거쪽")} == \
        {k: v for k, v in before["opus"].items() if k not in ("쪽", "면책근거쪽")}
    found = RR.covers_by_number(RR.load_pieces(NEW))
    assert all(x["조각지문"] == RR.cover_fingerprint(*found[n]) for n, x in moved.items())
    # 없어진 특약과 금액이 바뀐 특약은 옮기지 않고, 새 특약과 바뀐 특약을 추출할 번호로 낸다
    assert result["옮기지 않음"] == {"R002-1": CR.GONE, "R004-1": CR.GONE}
    assert result["추출할 번호"] == ["R001-1", "R004-1"]


def test_the_old_values_must_belong_to_the_old_pieces():
    lines = old_lines()
    lines[0]["조각지문"] = "000000000000"
    result = carried(lines=lines)
    assert result["옮기지 않음"]["R001-1"] == CR.NO_OLD_PIECE and "R002-1" in result["추출할 번호"]


def test_waiting_days_that_are_not_on_the_new_page_are_not_carried():
    changed = {**NEW_PAGES, 22: START.replace("90일", "180일")}
    assert carried(new_pages=changed)["옮기지 않음"]["R001-1"] == CR.CHECKS
    gone = {1: NEW_PAGES[1], 22: "전혀 다른 글\n이 쪽에는 근거가 없음"}
    assert carried(new_pages=gone)["옮기지 않음"]["R001-1"] == CR.NO_PAGE


def test_covers_with_the_same_name_move_together():
    changed = copy.deepcopy(NEW)
    changed["조각"][2]["세부보장"][1]["지급금액"] = "가입금액의 30%"
    result = carried(new=changed)
    assert result["옮기지 않음"]["R003-1"] == CR.SAME_NAME and result["옮기지 않음"]["R003-2"] == CR.GONE
    assert {"R003-1", "R003-2"} <= set(result["추출할 번호"])
    more = copy.deepcopy(NEW)
    more["조각"][2]["세부보장"].append(cover("마바 치료비", "다암으로 치료받은 경우", page=12))
    result = carried(new=more)
    assert {result["옮기지 않음"][n] for n in ("R003-1", "R003-2")} == {CR.SAME_NAME}


def test_repeated_content_needs_the_same_count():
    twice = copy.deepcopy(NEW)
    twice["조각"].append(copy.deepcopy(twice["조각"][1]))
    result = carried(new=twice)
    assert result["옮기지 않음"]["R001-1"] == CR.COUNT
    both = copy.deepcopy(OLD)
    both["조각"].append(copy.deepcopy(both["조각"][0]))
    lines = old_lines() + [line(both, "R005-1", old_lines()[0]["sonnet"])]
    assert [x["이월"]["번호"] for x in carried(old=both, new=twice, lines=lines)["줄"] if x["특약명"] == "가나 진단비"] == \
        ["R001-1", "R005-1"]


def test_only_the_segments_of_the_old_values_are_listed_and_unread_lines_stay_unread():
    new = copy.deepcopy(NEW)
    new["조각"].append(piece("다른 형 진단비", [cover("다른 형 진단비", "다른병으로 진단 확정된 경우")], segment="다른형"))
    result = carried(new=new, lines=old_lines()[1:])       # 이전 값 파일에 R001-1이 없었다
    assert result["추출할 번호"] == ["R001-1", "R004-1"]


def test_evidence_in_another_document_is_not_carried():
    lines = old_lines()
    lines[1] = line(OLD, "R001-1", {**reading(10), "지급단위근거": {"문서": "약관", "쪽": 3}})
    assert carried(lines=lines[1:])["옮기지 않음"]["R001-1"] == CR.OTHER_DOC


def write(path, body):
    path.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    return str(path)


def carry_args(tmp_path):
    values = tmp_path / "old.jsonl"
    lines = old_lines()
    lines[0]["판정사유"] = "요약서 20쪽"
    values.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    return ["--carry", str(values), "--carry-pieces", write(tmp_path / "old.json", OLD),
            "--carry-pages", write(tmp_path / "old_pages.json", OLD_PAGES), "--pieces", write(tmp_path / "new.json", NEW),
            "--page-text", write(tmp_path / "new_pages.json", NEW_PAGES), "--out", str(tmp_path / "out.jsonl"),
            "--carry-report", str(tmp_path / "report.json")]


def test_command_carries_lists_what_to_read_and_merges_new_readings(tmp_path, capsys):
    args = carry_args(tmp_path)
    assert CR.main(args) == 0
    shown = capsys.readouterr().out
    assert "옮김 3" in shown and "판정사유에 이전 문서의 쪽 번호가 있음(손으로 확인): R002-1" in shown
    report = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert report["추출할 번호"] == ["R001-1", "R004-1"] and report["옮김"]["R001-1"] == "R002-1"
    # 추출할 번호만 배치로 나눠 읽은 결과를 함께 주면 번호순으로 합친다
    folder = tmp_path / "batches"
    assert split_pieces.main([str(tmp_path / "new.json"), "--out", str(folder), "--name", "Z", "--numbers", *report["추출할 번호"]]) == 0
    bundles = sorted(folder.glob("Z_B*.json"))
    for path in bundles:
        bundle = json.loads(path.read_text(encoding="utf-8"))
        numbers = [c["번호"] for p in bundle["조각"] for c in p["세부보장"]]
        rate = {"R001-1": 100, "R004-1": 50}
        for name in READERS:
            write(tmp_path / f"{bundle['묶음']}.{name}.json", {"형식": RR.FORMAT, "묶음": bundle["묶음"], "판독자": name, "값": [
                {"번호": n, "쪽": 10, "꼴": RR.RATIO, "지급률": rate[n]} for n in numbers]})
    assert CR.main([*map(str, bundles), "--answers", str(tmp_path), "--readers", *READERS, *args]) == 0
    lines = [json.loads(x) for x in (tmp_path / "out.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["번호"] for x in lines] == ["R001-1", "R002-1", "R003-1", "R003-2", "R004-1"]
    assert [("이월" in x) for x in lines] == [False, True, True, True, False]
    assert json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))["추출할 번호"] == []


def test_command_needs_the_old_document_files(tmp_path):
    with pytest.raises(SystemExit):
        CR.main(["--carry", str(tmp_path / "old.jsonl")])
    with pytest.raises(SystemExit):
        CR.main([])


def renamed(row, sonnet="가", opus="나"):
    return {{"sonnet": sonnet, "opus": opus}.get(k, k): v for k, v in row.items()}


def test_values_of_other_readers_are_not_carried():
    lines = [renamed(x) for x in old_lines()]
    with pytest.raises(CR.MissingValues, match=r"R001-1\(sonnet, opus\)"):
        carried(lines=lines)
    # 이름을 맞춰 주면 옮긴다. 쪽도 새 문서의 쪽이다
    result = CR.carry(lines, RR.load_pieces(OLD), RR.load_pieces(NEW), OLD_PAGES, NEW_PAGES, ["가", "나"])
    assert [(x["번호"], x["가"]["쪽"], x["나"]["쪽"]) for x in result["줄"]] == [("R002-1", 11, 11), ("R003-1", 12, 12), ("R003-2", 12, 12)]
    # 한 행에서 한 이름만 달라도, 판정이 끝나지 않은 행이어도 멈춘다
    for verdict in ("확정", "", CR.WAITING):
        lines = old_lines()
        lines[1] = renamed({**lines[1], "판정": verdict}, sonnet="sonnet")
        with pytest.raises(CR.MissingValues, match=r"1개: R002-1\(opus\)"):
            carried(lines=lines)


def test_an_empty_value_of_one_reader_is_carried_as_it_is():
    # 한 모델의 추출 결과가 없던 행(항목은 있고 값이 null)은 모델 이름이 다른 것이 아니다. 판정이 끝났든 아니든 있는 값만 쪽을
    # 옮기고 그대로 옮긴다
    lines = old_lines()
    lines[0]["opus"] = None
    for verdict in (lines[0]["판정"], "sonnet", "", CR.WAITING):
        lines[0]["판정"] = verdict
        [first] = [x for x in carried(lines=lines)["줄"] if x["번호"] == "R002-1"]
        assert (first["판정"], first["opus"], first["sonnet"]["쪽"], first["sonnet"]["면책근거쪽"]) == (verdict, None, 11, 22)


def test_command_stops_when_the_reader_names_do_not_match(tmp_path, capsys):
    args = carry_args(tmp_path)
    values = Path(args[1])
    lines = [renamed(json.loads(x)) for x in values.read_text(encoding="utf-8").splitlines()]
    values.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in lines), encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        CR.main(args)
    assert stopped.value.code not in (0, None)
    shown = capsys.readouterr().err
    assert "값이 없는 행 5개" in shown and "R001-1(sonnet, opus)" in shown and "--readers" in shown
    assert not (tmp_path / "out.jsonl").exists() and not (tmp_path / "report.json").exists()
    assert CR.main([*args, "--readers", "가", "나"]) == 0


def test_split_by_numbers_keeps_only_those_covers():
    [bundle] = split_pieces.split(NEW, "Z", numbers=["R003-2"])
    assert [c["번호"] for p in bundle["조각"] for c in p["세부보장"]] == ["R003-2"]
    with pytest.raises(ValueError, match="R009-1"):
        split_pieces.split(NEW, "Z", numbers=["R009-1"])


# ---------------------------------------------------------------- 특약을 골라 켜는 표읽기

SCOPED = [{"보완": "세부보장행", "특약": ["새 통합진단비"], "근거": "지어냄"}]


def rider(title, *names):
    return tables.Rider(title, tuple(tables.Cover(n, f"{n}으로 진단 확정시", "가입금액", 10) for n in names), 10, 10)


@pytest.fixture
def reads(monkeypatch):
    """기본 읽기는 두 특약의 세부보장을 모두 합쳐 읽고, 세부보장행을 켠 읽기는 모두 나눠 읽는다."""
    monkeypatch.setattr(tables, "read_tables", lambda source, first, last, layout, misses=None: layout)
    out = {False: [rider("옛 통합진단비", "가병나병"), rider("새 통합진단비", "다병라병")],
           True: [rider("옛 통합진단비", "가병", "나병"), rider("새 통합진단비", "다병", "라병")]}
    monkeypatch.setattr(tables, "riders_from_tables", lambda read, layout: list(out[layout.cover_rows]))
    return out


def names(riders):
    return {r.title: [c.name for c in r.covers] for r in riders}


def test_the_read_option_can_be_limited_to_named_riders(reads):
    layout = tables.with_options(tables.MERITZ, SCOPED)
    assert not layout.cover_rows and layout.cover_rows_for == ("새 통합진단비",)
    _, got = tables.read_riders_of("x.pdf", 1, 2, layout)
    assert names(got) == {"옛 통합진단비": ["가병나병"], "새 통합진단비": ["다병", "라병"]}
    # 특약을 적지 않은 형식과 요약서 전체에 켠 형식은 전과 같다
    assert names(tables.read_riders_of("x.pdf", 1, 2, tables.MERITZ)[1])["새 통합진단비"] == ["다병라병"]
    whole = tables.with_options(tables.MERITZ, ["세부보장행"])
    assert names(tables.read_riders_of("x.pdf", 1, 2, whole)[1])["옛 통합진단비"] == ["가병", "나병"]


def test_a_limited_read_option_stops_on_wrong_settings(reads):
    with pytest.raises(ValueError, match="요약서에 없음"):
        tables.read_riders_of("x.pdf", 1, 2, tables.with_options(tables.MERITZ, [{"보완": "세부보장행", "특약": ["없는 특약"]}]))
    with pytest.raises(ValueError, match="특약 이름"):
        tables.with_options(tables.MERITZ, [{"보완": "세부보장행"}])
    with pytest.raises(ValueError, match="모르는 값"):
        tables.with_options(tables.MERITZ, [{"보완": "세부보장", "특약": ["가"]}])
    reads[True].reverse()
    with pytest.raises(ValueError, match="순서"):
        tables.read_riders_of("x.pdf", 1, 2, tables.with_options(tables.MERITZ, SCOPED))


def test_read_options_for_several_riders_are_joined(reads):
    def scoped(*titles):
        return {"보완": "세부보장행", "특약": list(titles)}
    layout = tables.with_options(tables.MERITZ, [scoped("새 통합진단비"), scoped("옛 통합진단비", "새 통합진단비")])
    assert layout.cover_rows_for == ("새 통합진단비", "옛 통합진단비") and not layout.cover_rows
    _, got = tables.read_riders_of("x.pdf", 1, 2, layout)
    assert names(got) == {"옛 통합진단비": ["가병", "나병"], "새 통합진단비": ["다병", "라병"]}


def test_a_read_option_for_the_whole_document_and_for_riders_is_an_error():
    for options in (["세부보장행", *SCOPED], [*SCOPED, "세부보장행"]):
        with pytest.raises(ValueError, match="함께 있음: 새 통합진단비"):
            tables.with_options(tables.MERITZ, options)
