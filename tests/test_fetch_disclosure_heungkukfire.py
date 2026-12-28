"""공시 문서 수집의 흥국화재 연결(postlife.disclosure.sources의 _heungkukfire_find와 수집 스크립트).

네트워크 없이 돈다. 공시실이 보내는 화면(판매 탭 목록, 서류)을 흉내 낸 가짜 세션으로 요청 순서와 고르는 서류를 본다.
상품명, 식별값, 파일 이름은 지어낸 것이다. 화면을 읽는 일 자체는 tests/test_disclosure_heungkukfire.py가 본다.
"""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from postlife.config import INSTITUTIONS
from postlife.disclosure import heungkukfire, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_heungkukfire", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
PLAIN, SIMPLE = "ZZPLAIN", "ZZSIMPLE"
PLAIN_NAME, SIMPLE_NAME = "무배당 가나 종합보험(1종)", "무배당 다라 3N5 간편종합보험(1종)"      # 개정 표시를 뗀 이름
KINDS = ("상품약관", "사업방법서", "상품요약서")      # 첨부파일 버튼의 글자


def row(name, start="2026-11-01", tag="", buttons=KINDS):
    """목록 한 행: (상품명, 판매일, [(버튼 글자, 원래 이름, 저장 이름)])"""
    return name, start, [(k, f"{name}{tag}_{k}.pdf", f"{i}{tag}.pdf") for i, k in enumerate(buttons)]


PLAIN_ROW = row("무배당 가나 종합보험(26.11)(1종)", tag="p1")
ROWS = [PLAIN_ROW, row("무배당 가나 종합보험(26.11)(2종)", tag="p2"),
        row("무배당 다라 3N5 간편종합보험(26.11)(1종)", tag="s1"), row("무배당 다라 3N5 간편종합보험(26.11)(2종)", tag="s2"),
        row("무배당 마바 건강보험(26.05)_20260701이후", "2026-07-01", tag="m")]


def list_page(rows):
    body = "".join(
        f"<tr><td>의료/건강</td><td>2026</td><td>{name}</td><td>{start}</td><td>"
        + "".join(f"<a onclick=\"fn_filedownX('/Upload/gongsi/goods/','{real}','{save}'); return false;\">{label}</a>"
                  for label, real, save in files) + "</td></tr>" for name, start, files in rows)
    return (f'<form id="frm"><input id="mode" value="go" /><table><tbody>{body}</tbody></table>'
            '<div class="paginate"><a class="on"><span>1</span></a><a href="javascript:goPage(7);">끝</a></div></form>')


class FakeHeungkuk:
    """목록은 상품명 검색어를 적용한다. ignores_keyword면 검색어를 무시하고 전부 돌려준다."""

    def __init__(self, rows=ROWS, ignores_keyword=False, lost=()):
        self.rows, self.ignores_keyword, self.lost, self.sent = rows, ignores_keyword, lost, []

    def post(self, url, data, **kw):
        if url == heungkukfire.LIST_PAGE:
            self.sent.append(("목록", data["mode"], data["type"], data["page"], data["searchvalue"]))
            return self._reply(list_page([r for r in self.rows if self.ignores_keyword or data["searchvalue"] in r[0]]).encode())
        assert url == heungkukfire.DOWNLOAD
        self.sent.append(("서류", data["fileSaveName"]))
        if data["fileSaveName"] in self.lost:
            return self._reply("<script>alert('파일이 없습니다');</script>".encode())
        return self._reply(b"%PDF-1.6\n" + data["fileSaveName"].encode())

    @staticmethod
    def _reply(body):
        class R:
            content, headers, encoding = body, {"Content-Type": "text/html"}, None

            @property
            def text(self):
                return body.decode("utf-8")

            def raise_for_status(self):
                pass
        return R()


def find(session, name, code=PLAIN, on=ON):
    return sources.SOURCES["heungkukfire"].find(session, code, on, name)


# ---------------------------------------------------------------------------
# find: 상품명으로 상품을 찾고 판매 중인 행의 서류를 고른다
# ---------------------------------------------------------------------------

def test_registered_with_the_institution_code():
    src = sources.SOURCES["heungkukfire"]
    assert (src.org, src.label, src.targets) == ("HEUNGKUKFIRE", INSTITUTIONS["HEUNGKUKFIRE"], "data/targets/heungkukfire.json")
    assert src.optional == () and src.pause == sources.SOURCES["kbinsure"].pause


def test_finds_the_row_of_the_named_type_with_one_request():
    s = FakeHeungkuk()
    name, docs = find(s, PLAIN_NAME)
    assert name == PLAIN_ROW[0]                       # 목록에 적힌 이름(개정 표시 포함)
    assert [(d.code, d.kind, d.file_name, d.handle.save_name, d.start, d.end) for d in docs] == [
        (PLAIN, kind, f"{name}p1_{label}.pdf", f"{i}p1.pdf", "2026-11-01", None)
        for i, (kind, label) in enumerate(zip(("약관", "사업방법서", "상품요약서"), KINDS))]
    # 판매 탭의 장기보험을 괄호 앞까지의 이름으로 검색하고, 쪽 링크가 더 있어도 첫 쪽만 받는다
    assert s.sent == [("목록", "go", "1", "1", "무배당 가나 종합보험")]


def test_revision_in_the_name_is_matched_exactly_and_may_be_left_out():
    assert find(FakeHeungkuk(), PLAIN_ROW[0])[0] == PLAIN_ROW[0]
    assert find(FakeHeungkuk(), "무배당 가나 종합보험 (26.11) (1종)")[0] == PLAIN_ROW[0]      # 괄호 앞 빈칸은 비교하지 않는다
    # 공시 목록이 다음 개정으로 바뀌면 개정을 적은 이름은 멈추고, 뗀 이름은 새 개정을 찾는다
    revised = [row("무배당 가나 종합보험(26.12)(1종)", "2026-11-20", tag="new")]
    with pytest.raises(ValueError, match=r"없음\(종과 개정 표시를 확인\).*26\.12"):
        find(FakeHeungkuk(revised), PLAIN_ROW[0])
    assert find(FakeHeungkuk(revised), PLAIN_NAME)[0] == revised[0][0]
    assert find(FakeHeungkuk(), "무배당 마바 건강보험")[0] == "무배당 마바 건강보험(26.05)_20260701이후"


def test_name_without_the_type_is_refused():
    with pytest.raises(ValueError, match=r"\(1종\).*\(2종\)"):
        find(FakeHeungkuk(), "무배당 가나 종합보험")


def test_only_rows_on_sale_on_the_date_are_used():
    rows = [row("무배당 가나 종합보험(26.11)(1종)", "2026-11-01", tag="now"), row("무배당 가나 종합보험(26.12)(1종)", "2026-12-01", tag="next")]
    assert find(FakeHeungkuk(rows), PLAIN_NAME)[1][0].handle.save_name == "0now.pdf"
    assert find(FakeHeungkuk(rows), PLAIN_NAME, on="2026-10-31") is None
    # 두 개정이 함께 판매 중이면 최근 것을 고르지 않고 멈춘다. 개정 표시를 적으면 고를 수 있다
    with pytest.raises(ValueError, match="행이 2개.*26.11.*26.12"):
        find(FakeHeungkuk(rows), PLAIN_NAME, on="2026-12-01")
    assert find(FakeHeungkuk(rows), rows[0][0], on="2026-12-01")[1][0].handle.save_name == "0now.pdf"


def test_same_name_on_several_rows_is_refused():
    with pytest.raises(ValueError, match="행이 2개"):
        find(FakeHeungkuk([PLAIN_ROW, row(PLAIN_ROW[0], "2026-10-01", tag="x")]), PLAIN_ROW[0])


def test_two_files_of_one_kind_in_the_row_are_refused():
    twice = row(PLAIN_ROW[0], buttons=("사업방법서", "상품요약서", "상품요약서"))
    with pytest.raises(ValueError, match="상품요약서가 둘 이상"):
        find(FakeHeungkuk([twice]), PLAIN_NAME)


def test_product_not_on_sale_is_none_and_says_the_keyword(capsys):
    s = FakeHeungkuk()
    assert find(s, "무배당 없는 보험(1종)") is None and len(s.sent) == 1
    assert "검색어 '무배당 없는 보험'" in capsys.readouterr().out


def test_unfiltered_or_full_page_is_an_error():
    s = FakeHeungkuk(ignores_keyword=True)
    with pytest.raises(ValueError, match="검색 조건이 적용됐는지"):
        find(s, PLAIN_NAME)
    full = [PLAIN_ROW] + [row(f"무배당 가나 종합보험(26.11)({n}종)") for n in range(2, 11)]
    with pytest.raises(ValueError, match="10행이라 다음 쪽"):
        find(FakeHeungkuk(full), PLAIN_NAME)
    assert find(FakeHeungkuk(full[:9]), PLAIN_NAME)[0] == PLAIN_ROW[0]


def test_code_field_is_the_name_only_when_it_is_one():
    assert find(FakeHeungkuk(), None, code=PLAIN_NAME)[0] == PLAIN_ROW[0]
    s = FakeHeungkuk()
    with pytest.raises(ValueError, match="공시상품명이 있어야"):
        find(s, None)
    assert s.sent == []


def test_missing_documents():
    assert find(FakeHeungkuk([row(PLAIN_ROW[0], buttons=())]), PLAIN_NAME) == (PLAIN_ROW[0], [])
    assert [d.kind for d in find(FakeHeungkuk([row(PLAIN_ROW[0], buttons=KINDS[:2])]), PLAIN_NAME)[1]] == ["약관", "사업방법서"]


# ---------------------------------------------------------------------------
# 수집 스크립트: --org heungkukfire
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    waits = []
    monkeypatch.setattr(fd, "pause", waits.append)
    target = tmp_path / "t.json"
    target.write_text(json.dumps({"기관코드": "HEUNGKUKFIRE", "상품": [
        {"종형": [{"공시상품코드": c, "공시상품명": n, "종형명": "수집용"}]} for c, n in ((PLAIN, PLAIN_NAME), (SIMPLE, SIMPLE_NAME))]},
        ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"

    def go(session, *argv):
        monkeypatch.setattr(fd, "session", lambda: session)
        monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "heungkukfire", "--out", str(out),
                                          "--targets", str(target), *argv])
        return fd.main()

    return go, out, waits


# 스크립트는 오늘 날짜를 기준일로 쓰므로 여기 행의 개시일은 모두 지난 날이다

def test_script_saves_method_and_summary_per_product(run):
    go, out, waits = run
    s = FakeHeungkuk()
    assert go(s) == 0
    assert s.sent == [("목록", "go", "1", "1", "무배당 가나 종합보험"), ("서류", "1p1.pdf"), ("서류", "2p1.pdf"),
                      ("목록", "go", "1", "1", "무배당 다라 3N5 간편종합보험"), ("서류", "1s1.pdf"), ("서류", "2s1.pdf")]
    assert waits == [sources.SOURCES["heungkukfire"].pause] * 5      # 모든 요청 사이에 쉰다
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert [(e["기관"], e["상품코드"], e["상품명"], e["문서"], e["저장이름"]) for e in index] == [
        ("HEUNGKUKFIRE", code, name, kind, f"heungkukfire_{code}_{kind}")
        for code, name in ((PLAIN, ROWS[0][0]), (SIMPLE, ROWS[2][0])) for kind in ("사업방법서", "상품요약서")]
    assert (out / f"heungkukfire_{SIMPLE}_상품요약서.pdf").read_bytes().endswith(b"2s1.pdf")


def test_script_list_only_sends_one_request_per_product(run, capsys):
    go, out, waits = run
    s = FakeHeungkuk()
    assert go(s, "--list-only") == 0
    assert [x[0] for x in s.sent] == ["목록"] * 2 and len(waits) == 1
    assert f"| {SIMPLE} | {ROWS[2][0]} | 상품요약서 | {ROWS[2][0]}s1_상품요약서.pdf | | | |" in capsys.readouterr().out
    assert not list(out.glob("*.pdf"))


def test_script_reports_a_missing_file_and_an_ambiguous_product(run, capsys):
    go, out, _ = run
    assert go(FakeHeungkuk([PLAIN_ROW, ROWS[2], ROWS[2]], lost=("2p1.pdf",))) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | | 서류 목록 실패 | ValueError | | | |" in printed
    assert printed.splitlines()[-1] == f"갖추지 못한 상품: {PLAIN}(상품요약서), {SIMPLE}(사업방법서, 상품요약서)"
    assert [e["문서"] for e in json.loads((out / "index.json").read_text(encoding="utf-8"))] == ["사업방법서"]
