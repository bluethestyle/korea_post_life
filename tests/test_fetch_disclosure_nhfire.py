"""공시 문서 수집의 NH농협손해보험 연결(postlife.disclosure.sources의 _nhfire_find와 수집 스크립트).

네트워크 없이 돈다. 공시실의 응답(상품명 목록, 서류 목록, 서류)을 흉내 낸 가짜 세션으로 요청 순서와 고르는 서류를 본다.
상품코드, 상품명, 파일 이름은 지어낸 것이다. 응답을 읽는 일 자체는 tests/test_disclosure_nhfire.py가 본다.
"""
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl

import pytest

from postlife.config import INSTITUTIONS
from postlife.disclosure import nhfire, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_nhfire", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
PLAIN, SIMPLE = "Z90001A", "Z900024"
PLAIN_NAME, SIMPLE_NAME = "(무) 가나건강보험[4종:다라형]2604", "(무) 마바간편한건강보험[1종:세만기]2601"


def period(file_id, start, end="99991231", summary="요약서.pdf", method="사업방법서.pdf"):
    return {"fileId": file_id, "pdtSelStDt": start, "pdtSelEdDt": end, "plcndAfileSeqn": "1", "plcndAfileNm": "약관.pdf",
            "smmrAfileSeqn": "2", "smmrAfileNm": summary, "bzMtdAfileSeqn": "4", "bzMtdAfileNm": method, "cfmtYn": "Y"}


# 상품코드 → (상품명, 판매기간 행). 공시실처럼 최근 판매기간이 먼저 온다
PRODUCTS = {
    PLAIN: (PLAIN_NAME, [period("F12", "20260701"), period("F11", "20260401", "20260630")]),
    SIMPLE: (SIMPLE_NAME, [period("F22", "20260701"), period("F21", "20260101", "20260630")]),
}


def xml(rows):
    cells = "".join(f"<{k}><![CDATA[{v}]]></{k}>" for row in rows for k, v in row.items())
    return f"<?xml version='1.0' encoding=\"UTF-8\"?><xsync><LMultiData>{cells}</LMultiData></xsync>".encode()


class FakeNH:
    """listed는 판매 중 목록의 (상품코드, 상품명) 행. 서류 목록은 목록에 없는 상품코드에도 답한다(판매중지 상품)."""

    def __init__(self, products=PRODUCTS, listed=None, lost=(), answers_as=None):
        self.products, self.lost, self.answers_as = products, lost, answers_as
        self.listed = [(c, n) for c, (n, _) in products.items()] if listed is None else listed
        self.sent = []

    def post(self, url, data, **kw):
        form = dict(parse_qsl(data.decode("ascii"), keep_blank_values=True))
        if url == nhfire.BASE + nhfire.AJAX_PRODUCTS:
            self.sent.append(("목록", form["pdtSelYn"], form["pdtGrCd"]))
            return self._reply(xml([{"pdtCd": c, "pdtNm": n, "pdtGrCd": "01", "pdtDcd": "05"} for c, n in self.listed]))
        if url == nhfire.BASE + nhfire.AJAX_PERIODS:
            code = form["pdtCd"]
            self.sent.append(("서류 목록", code))
            name, periods = self.products[code]
            return self._reply(xml([{"pdtCd": self.answers_as or code, "pdtNm": name, **p} for p in periods]))
        assert url == nhfire.DOWNLOAD
        key = (form["fileId"], form["afileSeqn"])
        self.sent.append(("서류", *key))
        if key in self.lost:
            return self._reply(b"moved", 302)
        return self._reply(b"%PDF-1.6\n" + "/".join(key).encode())

    @staticmethod
    def _reply(body, status=200):
        class R:
            content, status_code, headers = body, status, {}

            def raise_for_status(self):
                pass
        return R()


@pytest.fixture
def rests(monkeypatch):
    got = []
    monkeypatch.setattr(sources, "pause", got.append)
    return got


def find(session, code, name=None, on=ON):
    return sources.SOURCES["nhfire"].find(session, code, on, name)


def one(*periods):
    return FakeNH({PLAIN: (PLAIN_NAME, list(periods))})


# ---------------------------------------------------------------------------
# find: 상품코드로 상품을 찾고 판매 중인 기간의 서류를 고른다
# ---------------------------------------------------------------------------

def test_registered_with_the_institution_code():
    src = sources.SOURCES["nhfire"]
    assert (src.org, src.label, src.targets) == ("NHFIRE", INSTITUTIONS["NHFIRE"], "data/targets/nhfire.json")
    assert src.optional == () and src.pause == sources.SOURCES["kbinsure"].pause


def test_finds_the_product_by_code_and_the_open_period(rests):
    s = FakeNH()
    name, docs = find(s, PLAIN)
    assert name == PLAIN_NAME
    assert [(d.kind, d.handle.file_id, d.handle.seq, d.start, d.end) for d in docs] == [
        ("약관", "F12", "1", "2026-07-01", None), ("상품요약서", "F12", "2", "2026-07-01", None),
        ("사업방법서", "F12", "4", "2026-07-01", None)]
    assert s.sent == [("목록", "Y", "01"), ("서류 목록", PLAIN)] and rests == [sources.GAP]


def test_reference_date_decides_the_period(rests):
    assert {d.handle.file_id for d in find(FakeNH(), PLAIN, on="2026-07-01")[1]} == {"F12"}
    old = find(FakeNH(), PLAIN, on="2026-06-30")[1]
    assert {(d.handle.file_id, d.end) for d in old} == {("F11", "2026-06-30")}
    assert find(FakeNH(), PLAIN, on="2026-03-31") is None


def test_several_rows_for_the_date_are_refused(rests):
    # 개시일이 같은 두 행, 기간이 겹치는 두 행 모두 최근 것을 고르지 않고 멈춘다
    for second in ("20260701", "20260401"):
        with pytest.raises(ValueError, match="서류 행이 2개.*F31.*F32|서류 행이 2개.*F32.*F31"):
            find(one(period("F31", "20260701"), period("F32", second)), PLAIN)


def test_code_not_on_sale_is_none_without_asking_for_documents(rests):
    # 판매가 끝난 상품코드도 서류 목록에는 답이 있지만 요청하지 않는다
    s = FakeNH(listed=[(SIMPLE, SIMPLE_NAME)])
    assert find(s, PLAIN) is None
    assert s.sent == [("목록", "Y", "01")] and rests == []


def test_empty_list_and_other_code_in_the_reply_are_errors(rests):
    with pytest.raises(ValueError, match="목록이 비어 있음"):
        find(FakeNH(listed=[]), PLAIN)
    with pytest.raises(ValueError, match=f"서류 목록의 상품코드가 '{SIMPLE}'"):
        find(FakeNH(answers_as=SIMPLE), PLAIN)


def test_same_code_on_several_products_needs_the_name(rests):
    listed = [(PLAIN, PLAIN_NAME), (PLAIN, PLAIN_NAME + "(다른 채널)")]
    s = FakeNH(listed=listed)
    with pytest.raises(ValueError, match="상품이 2개"):
        find(s, PLAIN)
    assert len(s.sent) == 1
    assert find(FakeNH(listed=listed), PLAIN, PLAIN_NAME)[0] == PLAIN_NAME


def test_product_name_is_only_checked(rests):
    assert find(FakeNH(), PLAIN, PLAIN_NAME)[0] == PLAIN_NAME
    with pytest.raises(ValueError, match="상품명이 .* 다름"):
        find(FakeNH(), PLAIN, SIMPLE_NAME)


def test_missing_documents(rests):
    # 파일 이름이 빈 서류는 목록에서 빠지고, 판매기간 행이 없으면 None
    assert [d.kind for d in find(one(period("F31", "20260701", summary="")), PLAIN)[1]] == ["약관", "사업방법서"]
    assert find(one(), PLAIN) is None


# ---------------------------------------------------------------------------
# 수집 스크립트: --org nhfire
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch, rests):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    waits = []
    monkeypatch.setattr(fd, "pause", waits.append)
    target = tmp_path / "t.json"
    target.write_text(json.dumps({"기관코드": "NHFIRE", "상품": [
        {"종형": [{"공시상품코드": code, "종형명": "수집용"}]} for code in (PLAIN, SIMPLE)]}, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"

    def go(session, *argv):
        monkeypatch.setattr(fd, "session", lambda: session)
        monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "nhfire", "--out", str(out),
                                          "--targets", str(target), *argv])
        return fd.main()

    return go, out, waits


def test_script_saves_method_and_summary_per_code(run, rests):
    go, out, waits = run
    s = FakeNH()
    assert go(s) == 0
    assert s.sent == [("목록", "Y", "01"), ("서류 목록", PLAIN), ("서류", "F12", "4"), ("서류", "F12", "2"),
                      ("목록", "Y", "01"), ("서류 목록", SIMPLE), ("서류", "F22", "4"), ("서류", "F22", "2")]
    # 요청 8번 사이의 쉬기 7번: 스크립트 5번, find 안 2번
    assert waits == [sources.SOURCES["nhfire"].pause] * 5 and rests == [sources.GAP] * 2
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert {(e["기관"], e["상품코드"], e["상품명"], e["판매시작일"], e["문서"], e["저장이름"]) for e in index} == {
        ("NHFIRE", code, name, "2026-07-01", kind, f"nhfire_{code}_{kind}")
        for code, name in ((PLAIN, PLAIN_NAME), (SIMPLE, SIMPLE_NAME)) for kind in ("사업방법서", "상품요약서")}
    assert (out / f"nhfire_{SIMPLE}_상품요약서.pdf").read_bytes().endswith(b"F22/2")


def test_script_list_only_sends_two_requests_per_code(run, capsys):
    go, out, _ = run
    s = FakeNH()
    assert go(s, "--list-only") == 0
    assert [x[0] for x in s.sent] == ["목록", "서류 목록"] * 2
    assert f"| {SIMPLE} | {SIMPLE_NAME} | 상품요약서 | 요약서.pdf | | | |" in capsys.readouterr().out
    assert not list(out.glob("*.pdf"))


def test_script_reports_what_it_could_not_get(run, capsys):
    go, out, _ = run
    assert go(FakeNH(listed=[(PLAIN, PLAIN_NAME)], lost=[("F12", "2")])) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | (판매상품 목록에 없음) |" in printed
    last = printed.splitlines()[-1]
    assert f"{PLAIN}(상품요약서)" in last and f"{SIMPLE}(사업방법서, 상품요약서)" in last
    assert [e["문서"] for e in json.loads((out / "index.json").read_text(encoding="utf-8"))] == ["사업방법서"]
    # 서류 행이 여럿이면 그 코드는 받지 않고 실패로 끝난다
    twice = {**PRODUCTS, SIMPLE: (SIMPLE_NAME, [period("F22", "20260701"), period("F23", "20260701")])}
    s = FakeNH(twice)
    assert go(s) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | | 서류 목록 실패 | ValueError |" in printed and "서류 행이 2개" in printed
    assert not [x for x in s.sent if x[0] == "서류" and x[1].startswith("F2")]
