"""공시 문서 수집의 약관 옵션(--terms)과 특약 목록 옵션(--riders).

네트워크와 pdfplumber 없이 돈다. 회사 하나는 find와 download를 가짜로 바꾼 Source로 보고, 특약 목록은 접속 모듈의 요청 함수를
지어낸 행을 돌려주는 가짜로 바꿔 sources의 연결만 본다. 상품코드, 상품명, 파일 이름은 지어낸 것이다.
"""
import importlib.util
import json
import sys
import types
from dataclasses import replace
from pathlib import Path

import pytest

from postlife.disclosure import dbins, dongyang, kbinsure, miraeasset, shinhanlife, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_terms", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
A, B = "90001", "90002"
BASIC = [("사업방법서", "방법.pdf"), ("상품요약서", "요약.pdf")]


@pytest.fixture
def run(tmp_path, monkeypatch):
    """docs: 상품코드 → (종류, 파일 이름) 목록. 파일 이름이 서류 객체라, 같으면 같은 파일이다."""
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    monkeypatch.setattr(fd, "session", lambda: None)
    waits, got = [], []
    monkeypatch.setattr(fd, "pause", waits.append)
    monkeypatch.setattr(sources, "pause", waits.append)
    out = tmp_path / "out"

    def go(docs, *argv, lost=(), **fields):
        waits.clear(), got.clear()

        def find(session, code, on, name=None):
            return f"가나 {code}", [sources.Listed(code, f"가나 {code}", k, f, "2026-10-01", handle=f) for k, f in docs[code]]

        def download(session, item):
            got.append(item.file_name)
            if item.file_name in lost:
                raise ValueError("PDF가 아닌 응답")
            return b"%PDF-" + item.file_name.encode()

        src = sources.Source("zz", "METLIFE", "가나생명", find, download, **fields)
        monkeypatch.setitem(sources.SOURCES, "zz", src)
        targets = tmp_path / "t.json"
        targets.write_text(json.dumps({"상품": [{"종형": [{"공시상품코드": c} for c in docs]}]}), encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["x", "--org", "zz", "--out", str(out), "--targets", str(targets), *argv])
        code = fd.main()
        return code, json.loads((out / "index.json").read_text(encoding="utf-8"))

    return types.SimpleNamespace(go=go, waits=waits, got=got, out=out)


def names(index):
    return [(e["상품코드"], e["문서"], e["파일"], e["저장이름"]) for e in index]


TWO_TERMS = {A: [*BASIC, ("약관", "주계약약관.pdf"), ("약관", "특약약관.pdf")]}


# ---------------------------------------------------------------------------
# --terms
# ---------------------------------------------------------------------------

def test_without_the_option_terms_are_not_fetched_or_mentioned(run, capsys):
    code, index = run.go(TWO_TERMS)
    assert code == 0 and run.got == ["방법.pdf", "요약.pdf"]
    assert [e["저장이름"] for e in index] == [f"zz_{A}_사업방법서", f"zz_{A}_상품요약서"]
    assert "약관" not in capsys.readouterr().out


def test_optional_terms_without_the_option_keep_the_last_file_only(run):
    """KB라이프생명처럼 약관이 optional인 회사의 옵션 없는 동작은 그대로다."""
    code, index = run.go(TWO_TERMS, optional=("약관",))
    assert code == 0 and names(index)[-1] == (A, "약관", "특약약관.pdf", f"zz_{A}_약관") and len(index) == 3


@pytest.mark.parametrize("optional", [(), ("약관",)])
def test_terms_option_saves_every_terms_file_under_its_own_name(run, optional):
    code, index = run.go(TWO_TERMS, "--terms", optional=optional)
    assert code == 0
    assert names(index)[2:] == [(A, "약관", "주계약약관.pdf", f"zz_{A}_약관"), (A, "약관", "특약약관.pdf", f"zz_{A}_약관_2")]
    assert (run.out / f"zz_{A}_약관.pdf").read_bytes() == "%PDF-주계약약관.pdf".encode()
    assert (run.out / f"zz_{A}_약관_2.pdf").read_bytes() == "%PDF-특약약관.pdf".encode()
    assert set(index[2]) == set(index[0])                       # 다른 서류와 같은 열쇠
    assert run.waits == [1.0] * 4                               # 목록 하나, 서류 넷 사이


def test_terms_option_does_not_change_the_other_documents(run):
    docs = {A: [("사업방법서", "옛방법.pdf"), *BASIC, ("약관", "약관.pdf")]}
    plain = run.go(docs)[1]
    assert run.go(docs, "--terms")[1][:2] == plain and plain[0]["파일"] == "방법.pdf"


def test_terms_missing_from_the_list_or_lost_are_not_counted_missing(run, capsys):
    docs = {A: BASIC, B: [*BASIC, ("약관", "없는약관.pdf")]}
    code, index = run.go(docs, "--terms", lost=("없는약관.pdf",))
    printed = capsys.readouterr().out
    assert code == 0 and {e["문서"] for e in index} == {"사업방법서", "상품요약서"}
    assert f"| {A} | 가나 {A} | 약관 | (공시 목록에 서류 경로 없음) | | | |" in printed
    assert "없는약관.pdf | 실패: ValueError" in printed and "갖추지 못한 상품" not in printed
    # 사업방법서가 없으면 약관을 받았어도 갖추지 못한 상품이다
    assert run.go({A: [BASIC[1], ("약관", "약관.pdf")]}, "--terms")[0] == 1


def test_terms_list_only_shows_every_file(run, capsys):
    code, index = run.go(TWO_TERMS, "--terms", "--list-only")
    printed = capsys.readouterr().out
    assert code == 0 and index == [] and run.got == []
    assert all(f"| 약관 | {f} | | | |" in printed for f in ("주계약약관.pdf", "특약약관.pdf"))


def test_the_same_terms_file_is_requested_once(run):
    """여러 코드가 한 약관을 함께 쓰거나(미래에셋생명 간편고지) 한 칸에 같은 링크가 되풀이되는 경우."""
    docs = {A: [*BASIC, ("약관", "약관.pdf"), ("약관", "약관.pdf")], B: [*BASIC, ("약관", "약관.pdf"), ("약관", "더.pdf")]}
    index = run.go(docs, "--terms")[1]
    assert run.got.count("약관.pdf") == 1 and run.got.count("방법.pdf") == 2     # 다른 서류는 코드마다 받는다
    assert [x for x in names(index) if x[1] == "약관"] == [
        (A, "약관", "약관.pdf", f"zz_{A}_약관"), (B, "약관", "약관.pdf", f"zz_{A}_약관"), (B, "약관", "더.pdf", f"zz_{B}_약관_2")]


def test_extra_files_in_the_terms_column_are_terms(run):
    index = run.go({A: [*BASIC, ("약관", "약관.pdf"), ("약관 추가1", "추가.pdf")]}, "--terms")[1]
    assert names(index)[-1] == (A, "약관", "추가.pdf", f"zz_{A}_약관_2")


def test_options_are_refused_where_they_do_not_apply(run, monkeypatch, tmp_path):
    for argv in (["--org", "epost", "--terms"], ["--org", "samsungfire", "--riders", "가"], ["--org", "metlife", "--riders", "가"],
                 ["--org", "dbins", "--riders"], ["--org", "dbins", "--riders", " "], ["--org", "dbins", "--riders", "가", "--terms"]):
        monkeypatch.setattr(sys, "argv", ["x", "--out", str(tmp_path / "o"), *argv])
        with pytest.raises(SystemExit) as e:
            fd.main()
        assert e.value.code == 2


def test_page_objects_are_released_after_reading(monkeypatch):
    log = []

    class Page:
        def __init__(self, n):
            self.n = n

        def extract_text(self):
            log.append(("읽기", self.n))
            return f"{self.n}쪽" if self.n != 2 else None

        def close(self):
            log.append(("닫기", self.n))

    class Pdf:
        pages = [Page(1), Page(2)]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

    monkeypatch.setitem(sys.modules, "pdfplumber", types.SimpleNamespace(open=lambda f: Pdf()))
    assert fd.pdf_pages(b"") == ["1쪽", ""]
    assert log == [("읽기", 1), ("닫기", 1), ("읽기", 2), ("닫기", 2)]


# ---------------------------------------------------------------------------
# --riders: 수집 스크립트
# ---------------------------------------------------------------------------

def rider_source(asked):
    listed = [sources.Rider("", "무배당 가나 수술특약", "제도성특약"), sources.Rider("", "무배당가나수술특약", "제도성특약"),
              sources.Rider("", "다라특약", "제도성특약")]

    def docs(session, rider, on):
        asked.append(rider.name)
        kinds = [] if rider.name == "다라특약" else ["약관", "상품설명서"]
        return [sources.Listed("", rider.name, k, f"{rider.name}{k}.pdf", "2026-10-01", handle=rider.name + k) for k in kinds]

    return {"riders": lambda s, names: listed, "rider_docs": docs}


def test_riders_list_only_shows_names_without_asking_for_documents(run, capsys):
    asked = []
    code, index = run.go({A: BASIC}, "--riders", "--list-only", **rider_source(asked))
    printed = capsys.readouterr().out
    assert code == 0 and index == [] and asked == [] and run.got == []
    assert "|  | 다라특약 | 제도성특약 | | | | |" in printed and "가나 90001" not in printed      # 대상 설정은 읽지 않는다


def test_riders_fetch_matching_names_and_keep_stems_apart(run, capsys):
    asked = []
    code, index = run.go({A: BASIC}, "--riders", "가나수술", **rider_source(asked))
    assert code == 0 and asked == ["무배당 가나 수술특약", "무배당가나수술특약"]
    assert [e["저장이름"] for e in index] == ["zz_특약_무배당_가나_수술특약_약관", "zz_특약_무배당가나수술특약_약관"]
    assert {e["문서"] for e in index} == {"약관"} and run.waits == [1.0] * 4
    code, index = run.go({A: BASIC}, "--riders", "다라", "없는이름", **rider_source(asked))
    assert code == 1 and index == []
    assert "다라특약(기준일에 판매 중인 서류 없음)" in capsys.readouterr().out.splitlines()[-1]


def test_riders_with_names_that_shorten_alike_do_not_overwrite(run):
    fields = rider_source([])
    listed = [sources.Rider("", "가나 특약", "특약"), sources.Rider("", "가나(특약)", "특약")]
    index = run.go({A: BASIC}, "--riders", "가나", **{**fields, "riders": lambda s, names: listed})[1]
    assert [e["저장이름"] for e in index] == ["zz_특약_가나_특약_약관", "zz_특약_가나_특약_약관_2"]
    assert len({e["sha256"] for e in index}) == 2


# ---------------------------------------------------------------------------
# --riders: 회사별 목록 연결
# ---------------------------------------------------------------------------

@pytest.fixture
def rests(monkeypatch):
    got = []
    monkeypatch.setattr(sources, "pause", got.append)
    return got


def riders(key, *names):
    return sources.SOURCES[key].riders(object(), list(names))


def rider_docs(key, rider, on=ON):
    return [(d.kind, d.file_name) for d in sources.SOURCES[key].rider_docs(object(), rider, on)]


def test_companies_with_a_rider_list():
    assert {k for k, s in sources.SOURCES.items() if s.riders} == {"shinhanlife", "dongyang", "miraeasset", "kbinsure", "dbins"}
    assert all(bool(s.riders) == bool(s.rider_docs) for s in sources.SOURCES.values())


def test_shinhanlife_riders_come_from_the_whole_list(monkeypatch, rests):
    def row(name, channel, kind, start="2026-08-01"):
        return shinhanlife.Product(name, "7001", channel, kind, start, None, True, files={"약관": f"/repo/x/{name}.pdf"})
    rows = [row("가나보험", "일반", "보장"), row("나특약", "특약", "보장"), row("다특약", "일반", "제도성특약"),
            row("라특약", "중도부가특약", "보장", "2026-12-01")]
    monkeypatch.setattr(shinhanlife, "list_products", lambda s, selling: rows)
    got = riders("shinhanlife")
    assert [r.name for r in got] == ["나특약", "다특약", "라특약"] and got[0].group == "특약, 보장"
    assert rider_docs("shinhanlife", got[0]) == [("약관", "나특약.pdf")] and rests == []
    monkeypatch.setattr(shinhanlife, "list_periods", lambda s, p: [replace(p, start="2026-01-01", end="2026-11-30"), p])
    assert rider_docs("shinhanlife", got[2]) == [("약관", "라특약.pdf")] and rests == [sources.GAP]


def test_dongyang_riders_rest_between_pages(monkeypatch, rests):
    asked = []

    def page(session, form):
        asked.append((form["goods_kind"], form["_paging_page_idx"]))
        n = form["_paging_page_idx"]
        cells = [n, "일반보험", "제도성특약", f"가나특약{n}", "2026.10.01", "", "-", "-", f"<a onclick=\"MasFiledownload('a','F{n}')\">"]
        return "총 <strong>2</strong> 건<tbody><tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr></tbody>"

    monkeypatch.setattr(dongyang, "_post_list", page)
    got = riders("dongyang")
    assert asked == [("08", "1"), ("08", "2")] and rests == [sources.GAP]
    assert [r.name for r in got] == ["가나특약1", "가나특약2"] and rider_docs("dongyang", got[1]) == [("약관", "F2")]


def test_miraeasset_riders_search_by_name_and_use_the_period_of_the_day(monkeypatch, rests):
    asked = []

    def list_page(session, selling, category="", keyword="", page=0):
        asked.append((keyword, page))
        start, end = [("2026-07-11", None), ("2026-01-01", "2026-07-10")][page]
        return miraeasset.Page([miraeasset.Period("가나특약(갱신형)", "특약", start, end, files={"약관": f"{start}.pdf"})], 2, page + 1, 2)

    monkeypatch.setattr(miraeasset, "list_page", list_page)
    (rider,) = riders("miraeasset", "가나", "갱신형")
    assert asked == [("가나", 0), ("가나", 1), ("갱신형", 0), ("갱신형", 1)] and rests == [sources.GAP] * 3
    assert rider_docs("miraeasset", rider) == [("약관", "2026-07-11.pdf")]
    assert rider_docs("miraeasset", rider, "2026-03-01") == [("약관", "2026-01-01.pdf")] and rider_docs("miraeasset", rider, "2025-01-01") == []
    asked.clear()
    riders("miraeasset")
    assert asked[0] == ("특약", 0)


def test_kbinsure_riders_ask_the_two_rider_kinds(monkeypatch, rests):
    asked = []

    def post(session, url, fields):
        asked.append((fields["gubun"], fields["onsaleYn"], fields["devonTargetRow"]))
        more = "<a onclick=\"goPage('201')\">2</a>" if fields["gubun"] == "i" and fields["devonTargetRow"] == "1" else ""
        return (f'<form id="prdtList"><tr><td>판매중</td><td>독립특별약관</td><td>9{len(asked)}</td><td>'
                f"<a href=\"javascript:detail('9{len(asked)}','{fields['gubun']}','1');\">가나 특별약관</a></td></tr>{more}</form>")

    monkeypatch.setattr(kbinsure, "_post", post)
    got = riders("kbinsure")
    assert asked == [("i", "Y", "1"), ("i", "Y", "201"), ("j", "Y", "1")] and rests == [sources.GAP] * 2
    monkeypatch.setattr(kbinsure, "list_periods", lambda s, p: [kbinsure.Period("2026-09-01", None, "", {"약관": f"{p.code}_1_1.pdf"})])
    assert rider_docs("kbinsure", got[0]) == [("약관", "91_1_1.pdf")]


def test_dbins_riders_ask_the_rider_group_then_period_and_documents(monkeypatch, rests):
    asked = []

    def post(session, path, body):
        asked.append(path)
        if path == dbins.STEP_NAMES:
            assert body["arc_knd_lgcg_nm"] == "제도성 특별약관"
            return {"result": [{"PDC_NM": "가나 특별약관"}]}
        if path == dbins.STEP_PERIODS:
            return {"result": [{"SQNO": 7, "SL_STR_DT": "20260101"}]}
        return {"result": [{"SQNO": 7, "PDC_NM": "가나 특별약관", "SL_STR_DT": "20260101", "INPL_FINM": "약관_90009(01)_20260101.pdf"}]}

    monkeypatch.setattr(dbins, "_post", post)
    (rider,) = riders("dbins")
    assert rests == [] and rider_docs("dbins", rider) == [("약관", "약관_90009(01)_20260101.pdf")] and rests == [sources.GAP]
    assert asked == [dbins.STEP_NAMES, dbins.STEP_PERIODS, dbins.STEP_DOCS]
    assert rider_docs("dbins", rider, "2025-01-01") == []
