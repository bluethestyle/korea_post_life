"""공시 문서 수집의 KB손해보험 연결(postlife.disclosure.sources의 _kbinsure_find와 수집 스크립트).

네트워크 없이 돈다. 공시실이 보내는 화면(목록, 상세, 서류)을 흉내 낸 가짜 세션으로 요청 순서와 고르는 서류를 본다.
상품코드, 상품명, 파일 이름은 지어낸 것이다. 화면을 읽는 일 자체는 tests/test_disclosure_kbinsure.py가 본다.
"""
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote

import pytest

from postlife.disclosure import kbinsure, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_kbinsure", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
PLAIN, SIMPLE = "90001", "90002"
PLAIN_NAME, SIMPLE_NAME = "KB 가나 건강보험(세만기)(무배당)(26.09)", "KB 다라 간편건강보험(세만기)(무배당)(26.09)"


def files(code, period, tag=""):
    return [f"{code}_{period}_{n}{tag}.pdf" for n in (1, 2, 3)]


# 상품코드 → (보험종류 값, 상품명, 판매기간 행: 시작일, 종료일, 서류 파일, 비고)
PRODUCTS = {
    PLAIN: ("c", PLAIN_NAME, [("20260901", "20260930", files(PLAIN, 1), ""), ("20261001", " ", files(PLAIN, 2), "")]),
    SIMPLE: ("c", SIMPLE_NAME, [("20260901", "20260930", files(SIMPLE, 1, "(간편)"), "간편심사형"),
                                ("20260901", "20260930", files(SIMPLE, 1, "(일반)"), "일반심사형"),
                                ("20261001", " ", files(SIMPLE, 2, "(간편)"), "간편심사형"),
                                ("20261001", " ", files(SIMPLE, 2, "(일반)"), "일반심사형")]),
}


def list_page(codes, products):
    rows = "".join(f"<tr><td>판매중</td><td>상해보험</td><td>{c}</td><td class=\"tx_lt\">"
                   f"<a href=\"javascript:detail('{c}','{products[c][0]}','1');\">{products[c][1]}</a></td></tr>" for c in codes)
    return f'<form id="prdtList"><table><tbody>{rows}</tbody></table><a onclick="goPage(\'201\')">2</a></form>'


def detail_page(product):
    _, name, periods = product
    rows = "".join(f"<tr><td>{start}</td><td>{end}</td>"
                   + "".join(f'<td><a href="/CG802030003.ec?fileNm={f}">PDF</a></td>' if f else "<td></td>" for f in docs)
                   + f"<td>{note}</td></tr>" for start, end, docs, note in periods)
    return (f'<table><tr><td class="tit">[상해보험] {name}</td></tr></table>'
            f'<table class="tb_default04"><tbody>{rows}</tbody></table>')


class FakeKB:
    """목록 화면은 상품코드 검색 조건을 적용한다. ignores_code면 조건을 무시하고 전부 돌려준다."""

    def __init__(self, products=PRODUCTS, ignores_code=False, lost=()):
        self.products, self.ignores_code, self.lost, self.sent = products, ignores_code, lost, []

    def _reply(self, body, kind="text/html"):
        class R:
            content = body if isinstance(body, bytes) else body.encode("cp949")
            headers = {"Content-Type": kind}

            def raise_for_status(self):
                pass
        return R()

    def post(self, url, data, **kw):
        form = dict(parse_qsl(data, encoding="cp949", keep_blank_values=True))
        if url == kbinsure.LIST_PAGE:
            self.sent.append(("목록", form["bojongNo"], form["onsaleYn"]))
            return self._reply(list_page([c for c in self.products if self.ignores_code or c == form["bojongNo"]], self.products))
        assert url == kbinsure.DETAIL_PAGE
        self.sent.append(("상세", form["bojongNo"], form["gubun"]))
        return self._reply(detail_page(self.products[form["bojongNo"]]))

    def get(self, url, **kw):
        name = unquote(url.split("fileNm=")[1], encoding="cp949")
        self.sent.append(("서류", name))
        if name in self.lost:
            return self._reply("<html>해당 파일이 존재하지 않습니다.</html>")
        return self._reply(b"%PDF-1.7\n" + name.encode(), "application/octet-stream")


@pytest.fixture
def rests(monkeypatch):
    got = []
    monkeypatch.setattr(sources, "pause", got.append)
    return got


def find(session, code, name=None, on=ON):
    return sources.SOURCES["kbinsure"].find(session, code, on, name)


def one(periods, code=PLAIN, name=PLAIN_NAME):
    return FakeKB({code: ("c", name, periods)})


# ---------------------------------------------------------------------------
# find: 상품코드로 상품을 찾고 판매 중인 기간의 서류를 고른다
# ---------------------------------------------------------------------------

def test_registered_with_the_institution_code():
    src = sources.SOURCES["kbinsure"]
    assert (src.org, src.label, src.targets) == ("KB", "KB손해보험", "data/targets/kbinsure.json")
    assert src.optional == ()          # 약관은 받지 않는다


def test_finds_the_product_by_code_and_the_open_period(rests):
    s = FakeKB()
    name, docs = find(s, PLAIN)
    assert name == PLAIN_NAME
    assert [(d.kind, d.file_name, d.start, d.end) for d in docs] == [
        ("약관", f"{PLAIN}_2_1.pdf", "2026-10-01", None), ("사업방법서", f"{PLAIN}_2_2.pdf", "2026-10-01", None),
        ("상품요약서", f"{PLAIN}_2_3.pdf", "2026-10-01", None)]
    assert s.sent == [("목록", PLAIN, "Y"), ("상세", PLAIN, "c")] and rests == [sources.GAP]
    # 기준일이 앞 판매기간에 들면 그 기간의 서류, 어느 기간에도 들지 않으면 None
    assert find(FakeKB(), PLAIN, on="2026-09-30")[1][0].file_name == f"{PLAIN}_1_1.pdf"
    assert find(FakeKB(), PLAIN, on="2026-08-31") is None


def test_simple_product_uses_the_simplified_underwriting_row(rests):
    name, docs = find(FakeKB(), SIMPLE)
    assert name == SIMPLE_NAME and [d.file_name for d in docs] == files(SIMPLE, 2, "(간편)")
    # 행이 하나뿐이면 비고가 무엇이든 그 행을 쓴다
    only = one([("20261001", " ", files(PLAIN, 1, "(일반)"), "일반심사형")])
    assert [d.file_name for d in find(only, PLAIN)[1]] == files(PLAIN, 1, "(일반)")


@pytest.mark.parametrize("notes", [("", ""), ("일반심사형", ""), ("간편심사형", "간편심사형")])
def test_rows_that_the_note_cannot_tell_apart_are_refused(rests, notes):
    s = one([("20261001", " ", files(PLAIN, 1, f"({i})"), note) for i, note in enumerate(notes)])
    with pytest.raises(ValueError, match="서류 행이 2개"):
        find(s, PLAIN)


def test_code_not_on_sale_is_none_and_an_unfiltered_list_is_an_error(rests):
    s = FakeKB()
    assert find(s, "99999") is None and s.sent == [("목록", "99999", "Y")] and rests == []
    s = FakeKB(ignores_code=True)
    with pytest.raises(ValueError, match="99999로 검색한 응답 2행"):
        find(s, "99999")
    assert len(s.sent) == 1            # 다음 쪽 버튼이 있어도 넘기지 않는다
    assert find(FakeKB(ignores_code=True), SIMPLE)[0] == SIMPLE_NAME


def test_product_name_is_only_checked(rests):
    assert find(FakeKB(), PLAIN, PLAIN_NAME)[0] == PLAIN_NAME
    with pytest.raises(ValueError, match="상품명이 .* 다름"):
        find(FakeKB(), PLAIN, SIMPLE_NAME)


def test_period_without_files_lists_no_documents(rests):
    assert find(one([("20261001", " ", ["", "", ""], "")]), PLAIN) == (PLAIN_NAME, [])


# ---------------------------------------------------------------------------
# 수집 스크립트: --org kbinsure
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch, rests):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    waits = []
    monkeypatch.setattr(fd, "pause", waits.append)
    target = tmp_path / "t.json"
    target.write_text(json.dumps({"기관코드": "KB", "상품": [
        {"종형": [{"공시상품코드": PLAIN, "종형명": "가형"}, {"공시상품코드": PLAIN, "종형명": "나형"}]},
        {"종형": [{"공시상품코드": SIMPLE, "종형명": "다형"}]}]}, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"

    def go(session, *argv):
        monkeypatch.setattr(fd, "session", lambda: session)
        monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "kbinsure", "--out", str(out),
                                          "--targets", str(target), *argv])
        return fd.main()

    return go, out, waits


def test_script_saves_method_and_summary_per_code(run):
    go, out, waits = run
    s = FakeKB()
    assert go(s) == 0
    assert s.sent == [("목록", PLAIN, "Y"), ("상세", PLAIN, "c"), ("서류", f"{PLAIN}_2_2.pdf"), ("서류", f"{PLAIN}_2_3.pdf"),
                      ("목록", SIMPLE, "Y"), ("상세", SIMPLE, "c"), ("서류", f"{SIMPLE}_2_2(간편).pdf"),
                      ("서류", f"{SIMPLE}_2_3(간편).pdf")]
    assert waits == [sources.SOURCES["kbinsure"].pause] * 5       # find 안의 쉬기 두 번은 rests에 있다
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert [(e["기관"], e["상품코드"], e["상품명"], e["문서"], e["저장이름"]) for e in index] == [
        ("KB", code, name, kind, f"kbinsure_{code}_{kind}")
        for code, name in ((PLAIN, PLAIN_NAME), (SIMPLE, SIMPLE_NAME)) for kind in ("사업방법서", "상품요약서")]
    assert (out / f"kbinsure_{SIMPLE}_상품요약서.pdf").read_bytes().endswith(f"{SIMPLE}_2_3(간편).pdf".encode())


def test_script_list_only_sends_two_requests_per_code(run, capsys):
    go, out, _ = run
    s = FakeKB()
    assert go(s, "--list-only") == 0
    assert [x[0] for x in s.sent] == ["목록", "상세"] * 2
    assert f"| {SIMPLE} | {SIMPLE_NAME} | 상품요약서 | {SIMPLE}_2_3(간편).pdf | | | |" in capsys.readouterr().out
    assert not list(out.glob("*.pdf"))


def test_script_reports_a_missing_file_and_a_missing_product(run, capsys):
    go, out, _ = run
    products = {PLAIN: PRODUCTS[PLAIN]}
    assert go(FakeKB(products, lost=(f"{PLAIN}_2_3.pdf",))) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | (판매상품 목록에 없음) |" in printed
    assert printed.splitlines()[-1] == f"갖추지 못한 상품: {PLAIN}(상품요약서), {SIMPLE}(사업방법서, 상품요약서)"
    assert [e["문서"] for e in json.loads((out / "index.json").read_text(encoding="utf-8"))] == ["사업방법서"]
