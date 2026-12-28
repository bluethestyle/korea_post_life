"""공시 문서 수집의 DB손해보험 연결(postlife.disclosure.sources의 _dbins_find와 수집 스크립트).

네트워크 없이 돈다. 공시실의 검색, 판매기간 목록, 서류 응답을 흉내 낸 가짜 세션으로 요청 순서와 고르는 서류를 본다.
상품코드, 상품명, 파일 이름은 지어낸 것이다. 응답을 읽는 일 자체는 tests/test_disclosure_dbins.py가 본다.
"""
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import unquote

import pytest

from postlife.disclosure import dbins, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_dbins", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
PLAIN, SIMPLE = "90001", "90002"
PLAIN_NAME, SIMPLE_NAME = "무배당 가나라이프 다라 마바사아종합보험2607", "무배당 가나라이프 자차 카타간편건강보험2611"
KEYS = {"사방": "BIZ_MDDC_FINM", "요약": "CNSL_SMAR_FINM", "약관": "INPL_FINM"}


def row(sqno, name, start, code, rev, end=None, selling="1", kinds=("사방", "요약", "약관")):
    return {"sqno": sqno, "name": name, "start": start, "end": end, "selling": selling,
            "files": {KEYS[k]: f"{k}_{code}({rev})_{start}.pdf" for k in kinds}}


ROWS = [
    row(11, PLAIN_NAME, "20260701", PLAIN, "25", end="20261018"),
    row(12, PLAIN_NAME, "20261019", PLAIN, "26"),
    row(10, PLAIN_NAME.replace("2607", "2604"), "20260401", PLAIN, "24", end="20260630", selling="0"),
    row(20, SIMPLE_NAME, "20261101", SIMPLE, "00"),
    row(21, "무배당 가나라이프 파하카타간편건강보험2611", "20261101", "90003", "00"),   # 검색어가 이름에 들어 있는 다른 상품
]


class FakeDB:
    """검색은 이름에 검색어가 든 행을 모두, 판매기간 목록은 이름이 글자까지 같은 판매 상품의 행만 준다."""

    def __init__(self, rows=ROWS, lost=()):
        self.rows, self.lost, self.sent = rows, lost, []

    def _reply(self, body):
        class R:
            content = body if isinstance(body, bytes) else b""
            headers = {"Content-Type": "application/pdf"}

            def raise_for_status(self):
                pass

            def json(self):
                return {"result": body}
        return R()

    def post(self, url, data, **kw):
        form = json.loads(data)
        if url == dbins.BASE + dbins.STEP_SEARCH:
            self.sent.append(("검색", form["keyword"]))
            return self._reply([{"SQNO": r["sqno"], "PDC_NM": r["name"], "ARC_PDC_SL_YN": r["selling"], "ARC_KND_LGCG_NM": "장기보험",
                                 "SALE_BEGIN_DAY": f"{r['start'][:4]}.{r['start'][4:6]}.{r['start'][6:]}", **r["files"]}
                                for r in self.rows if form["keyword"] in r["name"]])
        assert url == dbins.BASE + dbins.STEP_PERIODS
        self.sent.append(("판매기간", form["pdc_nm"]))
        return self._reply([{"SQNO": r["sqno"], "SL_STR_DT": r["start"], **({"SL_FIN_DT": r["end"]} if r["end"] else {})}
                            for r in self.rows if r["name"] == form["pdc_nm"] and r["selling"] == form["arc_pdc_sl_yn"]])

    def get(self, url, **kw):
        name = unquote(url.split("InsProduct/")[1])
        self.sent.append(("서류", name))
        return self._reply(b"" if name in self.lost else b"%PDF-1.7\n" + name.encode())


@pytest.fixture
def rests(monkeypatch):
    got = []
    monkeypatch.setattr(sources, "pause", got.append)
    return got


def find(session, code=PLAIN, name=PLAIN_NAME, on=ON):
    return sources.SOURCES["dbins"].find(session, code, on, name)


# ---------------------------------------------------------------------------
# find: 상품명으로 상품을 찾고 판매 중인 기간의 서류를 고른다
# ---------------------------------------------------------------------------

def test_registered_with_the_institution_code():
    src = sources.SOURCES["dbins"]
    assert (src.org, src.label, src.targets) == ("DB", "DB손해보험", "data/targets/dbins.json")
    assert src.optional == ()          # 약관은 받지 않는다


def test_finds_the_product_and_the_open_period(rests):
    s = FakeDB()
    name, docs = find(s)
    assert name == PLAIN_NAME
    assert [(d.code, d.kind, d.file_name, d.start, d.end) for d in docs] == [
        (PLAIN, "사업방법서", f"사방_{PLAIN}(26)_20261019.pdf", "2026-10-19", None),
        (PLAIN, "상품요약서", f"요약_{PLAIN}(26)_20261019.pdf", "2026-10-19", None),
        (PLAIN, "약관", f"약관_{PLAIN}(26)_20261019.pdf", "2026-10-19", None)]
    assert s.sent == [("검색", "마바사아종합보험2607"), ("판매기간", PLAIN_NAME)] and rests == [sources.GAP]
    # 기준일이 앞 판매기간에 들면 그 기간의 서류와 종료일, 어느 기간에도 들지 않으면 None
    assert {(d.start, d.end) for d in find(FakeDB(), on="2026-10-18")[1]} == {("2026-07-01", "2026-10-18")}
    assert find(FakeDB(), on="2026-06-30") is None


def test_name_ignores_spaces_and_sends_the_listed_name(rests):
    s = FakeDB()
    name, docs = find(s, SIMPLE, "무배당 가나라이프  자 차 카타간편건강보험2611")
    assert name == SIMPLE_NAME and {dbins.code_of(d.file_name)[0] for d in docs} == {SIMPLE}
    assert s.sent[1] == ("판매기간", SIMPLE_NAME)


def test_product_name_is_required(rests):
    s = FakeDB()
    with pytest.raises(ValueError, match="공시상품명이 있어야 함"):
        find(s, name=None)
    assert s.sent == []


def test_product_not_on_sale_is_none_and_another_name_is_an_error(rests):
    s = FakeDB()
    assert find(s, name=PLAIN_NAME.replace("2607", "2604")) is None      # 판매중지 상품
    assert find(s, name="무배당 없는보험2607") is None
    assert [x[0] for x in s.sent] == ["검색", "검색"] and rests == []
    with pytest.raises(ValueError, match="검색된 상품명: .*파하카타간편건강보험2611"):
        find(FakeDB(), SIMPLE, "카타간편건강보험2611")


def test_a_search_without_results_says_to_check_the_spacing(rests, capsys):
    """가장 긴 낱말 안의 띄어쓰기가 목록과 다르면 판매 중인 상품도 0건이다. 검색어와 확인할 것을 남긴다."""
    listed = [row(12, PLAIN_NAME.replace("마바사아", "마바 사아"), "20261019", PLAIN, "26")]
    assert find(FakeDB(listed)) is None                       # 목록은 "마바 사아종합보험", 대상 설정은 "마바사아종합보험"
    printed = capsys.readouterr().out
    assert "검색어 '마바사아종합보험2607'" in printed and PLAIN in printed and "띄어쓰기" in printed
    assert find(FakeDB(listed), name=listed[0]["name"]) is not None and capsys.readouterr().out == ""


def test_code_in_the_file_name_must_match(rests):
    with pytest.raises(ValueError, match=r"상품코드가 \['90001'\]이고 대상 설정의 99999와 다름"):
        find(FakeDB(), "99999")
    mixed = row(12, PLAIN_NAME, "20261019", PLAIN, "26")
    mixed["files"]["CNSL_SMAR_FINM"] = "요약_90009(26)_20261019.pdf"
    with pytest.raises(ValueError, match="90009"):
        find(FakeDB([mixed]))


@pytest.mark.parametrize("second, message", [
    (row(13, PLAIN_NAME, "20261101", PLAIN, "27"), "판매 중인 기간이 2개"),                      # 판매기간이 겹친다
    (row(12, PLAIN_NAME, "20261019", PLAIN, "27"), "서류 행이 2개"),                            # 한 판매기간에 서류가 다른 행이 둘
    (row(13, PLAIN_NAME.replace("다라 ", "다라"), "20261019", PLAIN, "26"), "상품이 2개"),       # 빈칸만 다른 상품명이 둘
])
def test_rows_that_cannot_be_told_apart_are_refused(rests, second, message):
    with pytest.raises(ValueError, match=message):
        find(FakeDB([ROWS[1], second]))


def test_repeated_identical_rows_are_one(rests):
    assert find(FakeDB([ROWS[1], ROWS[1]])) == find(FakeDB())


def test_period_missing_from_the_search_is_refused(rests):
    class Lost(FakeDB):
        def post(self, url, data, **kw):
            if url.endswith(dbins.STEP_PERIODS):
                self.rows = [row(99, PLAIN_NAME, "20261019", PLAIN, "26")]
            return super().post(url, data, **kw)
    with pytest.raises(ValueError, match="서류 행이 0개"):
        find(Lost())


def test_period_without_files_lists_no_documents(rests):
    assert find(FakeDB([row(12, PLAIN_NAME, "20261019", PLAIN, "26", kinds=())])) == (PLAIN_NAME, [])


# ---------------------------------------------------------------------------
# 수집 스크립트: --org dbins
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch, rests):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    waits = []
    monkeypatch.setattr(fd, "pause", waits.append)
    target = tmp_path / "t.json"
    target.write_text(json.dumps({"기관코드": "DB", "상품": [
        {"종형": [{"공시상품코드": PLAIN, "공시상품명": PLAIN_NAME, "종형명": n} for n in ("가형", "나형")]},
        {"종형": [{"공시상품코드": SIMPLE, "공시상품명": SIMPLE_NAME, "종형명": "다형"}]}]}, ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"

    def go(session, *argv):
        class Today(fd.datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 11, 23, tzinfo=tz)
        monkeypatch.setattr(fd, "datetime", Today)
        monkeypatch.setattr(fd, "session", lambda: session)
        monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "dbins", "--out", str(out),
                                          "--targets", str(target), *argv])
        return fd.main()

    return go, out, waits


def test_script_saves_method_and_summary_per_code(run, rests):
    go, out, waits = run
    s = FakeDB()
    assert go(s) == 0
    assert [x[0] for x in s.sent] == ["검색", "판매기간", "서류", "서류"] * 2
    assert [x[1] for x in s.sent if x[0] == "서류"] == [
        f"사방_{PLAIN}(26)_20261019.pdf", f"요약_{PLAIN}(26)_20261019.pdf",
        f"사방_{SIMPLE}(00)_20261101.pdf", f"요약_{SIMPLE}(00)_20261101.pdf"]
    # 요청 여덟 번 사이의 일곱 번을 모두 쉰다
    assert waits == [sources.SOURCES["dbins"].pause] * 5 and rests == [sources.GAP] * 2
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert [(e["기관"], e["상품코드"], e["상품명"], e["문서"], e["저장이름"]) for e in index] == [
        ("DB", code, name, kind, f"dbins_{code}_{kind}")
        for code, name in ((PLAIN, PLAIN_NAME), (SIMPLE, SIMPLE_NAME)) for kind in ("사업방법서", "상품요약서")]
    assert (out / f"dbins_{SIMPLE}_상품요약서.pdf").read_bytes().endswith(f"요약_{SIMPLE}(00)_20261101.pdf".encode())


def test_script_list_only_sends_two_requests_per_code(run, capsys):
    go, out, _ = run
    s = FakeDB()
    assert go(s, "--list-only") == 0
    assert [x[0] for x in s.sent] == ["검색", "판매기간"] * 2
    assert f"| {SIMPLE} | {SIMPLE_NAME} | 상품요약서 | 요약_{SIMPLE}(00)_20261101.pdf | | | |" in capsys.readouterr().out
    assert not list(out.glob("*.pdf"))


def test_script_reports_missing_documents(run, capsys):
    go, out, _ = run
    rows = [ROWS[1], row(20, SIMPLE_NAME, "20261101", SIMPLE, "00", kinds=("사방", "약관"))]
    assert go(FakeDB(rows, lost=(f"요약_{PLAIN}(26)_20261019.pdf",))) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | {SIMPLE_NAME} | 상품요약서 | (공시 목록에 서류 경로 없음) |" in printed
    assert printed.splitlines()[-1] == f"갖추지 못한 상품: {PLAIN}(상품요약서), {SIMPLE}(상품요약서)"
    assert [e["문서"] for e in json.loads((out / "index.json").read_text(encoding="utf-8"))] == ["사업방법서"] * 2
