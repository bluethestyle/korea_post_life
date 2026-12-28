"""공시 문서 수집의 롯데손해보험 연결(postlife.disclosure.sources의 _lotteins_find와 수집 스크립트).

네트워크 없이 돈다. 공시실이 보내는 응답(상품 목록, 판매기간 목록, 서류 목록)을 흉내 낸 가짜 세션으로 요청 순서와 고르는 서류를
본다. 상품 순번, 상품명, 파일 이름은 지어낸 것이다. 응답을 읽는 일 자체는 tests/test_disclosure_lotteins.py가 본다.
"""
import importlib.util
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl

import pytest

from postlife.disclosure import lotteins, sources

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("fetch_disclosure_lotteins", ROOT / "scripts/fetch_disclosure.py")
fd = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fd)

ON = "2026-11-23"
PLAIN, SIMPLE = "9001", "9002"
PLAIN_NAME, SIMPLE_NAME = "(무) let:가나 종합건강보험(다라)(2604)", "(무) let:마바 3N5 간편건강보험(세만기형)(2604)"
KINDS = ("사업방법서", "상품요약서", "약관")
NOT_DISCLOSURE = "<!doctype html><html><head><title>페이지안내</title></head><body></body></html>"


def files(stem):
    return list(zip(KINDS, (f"{stem}_sb.pdf", f"{stem}_yoyak.pdf", f"{stem}_yak.pdf")))


# 상품 순번 → (상품명, 판매기간 행: 개시일, 종료일(''면 현재), 서류(종류, 파일 이름)). 화면처럼 최근 기간부터 적는다
PRODUCTS = {
    PLAIN: (PLAIN_NAME, [("20261001", "", files("ga_10")), ("20260401", "20260930", files("ga_04"))]),
    SIMPLE: (SIMPLE_NAME, [("20261031", "", files("ma_b")), ("20260901", "20261030", files("ma_a"))]),
}


def label(start, end):
    def dots(x):
        return f"{x[:4]}.{x[4:6]}.{x[6:]}"
    return f"{dots(start)} ~ {dots(end) if end else '현재'}"


def put(view, content):
    return (f'<script>parent.document.getElementById("{view}").innerHTML="";</script>'
            f'<script>parent.document.getElementById("{view}").innerHTML = "{content}";</script>')


class FakeLotte:
    """목록 요청의 task에 따라 응답한다. listed를 주면 상품 목록 행(순번, 상품명)을, swap을 주면 응답 하나를 바꿔 낸다."""

    def __init__(self, products=PRODUCTS, listed=None, swap=None, lost=()):
        self.products, self.swap, self.lost, self.sent = products, swap or {}, lost, []
        self.listed = [(c, p[0]) for c, p in products.items()] if listed is None else listed

    def _reply(self, body, status=200, kind="text/html;charset=euc-kr"):
        class R:
            status_code = status
            content = body if isinstance(body, bytes) else body.encode("cp949")
            headers = {"Content-Type": kind}

            def raise_for_status(self):
                assert status < 400
        return R()

    def post(self, url, data, **kw):
        assert url == lotteins.ENDPOINT
        form = dict(parse_qsl(data.decode("ascii"), encoding="cp949", keep_blank_values=True))
        assert (form["lcode"], form["mcode"], form["issale"]) == ("03", "01", "Y")
        task, scode = form["task"], form["scode"]
        self.sent.append((task, *(x for x in (scode, form["startdate"]) if x)))
        if task in self.swap:
            return self._reply(self.swap[task])
        if task == "gostep2issale":
            return self._reply(put("step2view", "".join(
                f"<li><a onclick=step3('03','01','{c}');classchkStep2(0,2);> <span>{n}</span></a></li>" for c, n in self.listed)))
        name, periods = self.products[scode]
        if task == "gostep3issale":
            return self._reply(put("step3view", "".join(
                f"<li><a onclick=step4('03','01','{scode}','{s}');classchkStep3(0,2);><span>{label(s, e)}</a></span></li>"
                for s, e, _ in periods)))
        assert task == "gostep4issale"
        start, end, docs = next(p for p in periods if p[0] == form["startdate"])
        return self._reply(documents_page(name, label(start, end), docs))

    def get(self, url, **kw):
        name = url.rsplit("/", 1)[1]
        self.sent.append(("서류", name))
        if name in self.lost:
            return self._reply(NOT_DISCLOSURE, 404)
        return self._reply(b"%PDF-1.7\n" + name.encode(), kind="application/pdf")


def documents_page(name, period, docs):
    links = "".join(f"<li><a href=/upload/C/newProduct/{f}  title='새창열림_{kind} PDF보기' target='_blank'></a></li>" for kind, f in docs)
    return put("step4view", f"<dl><dt>상품명</dt><dd><span>{name}</span></dd><dt class='pt20'>판매기간</dt>"
                            f"<dd><span>{period}</span></dd></dl><ul>{links}</ul>")


@pytest.fixture
def rests(monkeypatch):
    got = []
    monkeypatch.setattr(sources, "pause", got.append)
    return got


def find(session, code, name=None, on=ON):
    return sources.SOURCES["lotteins"].find(session, code, on, name)


def one(periods):
    return FakeLotte({PLAIN: (PLAIN_NAME, periods)})


# ---------------------------------------------------------------------------
# find: 상품 순번으로 상품을 찾고 판매 중인 기간의 서류를 고른다
# ---------------------------------------------------------------------------

def test_registered_with_the_institution_code():
    src = sources.SOURCES["lotteins"]
    assert (src.key, src.org, src.label, src.targets) == ("lotteins", "LOTTE", "롯데손해보험", "data/targets/lotteins.json")
    assert src.kinds == ("사업방법서", "상품요약서") and src.optional == ()      # 약관은 받지 않는다
    assert src.pause == 1.0 == sources.GAP


def test_workflow_offers_lotteins():
    text = (ROOT / ".github/workflows/fetch-disclosure.yml").read_text(encoding="utf-8")
    options = next(line for line in text.splitlines() if line.strip().startswith("options:"))
    assert "lotteins" in options.split("[")[1].rstrip("]").split(", ")


def test_finds_the_product_by_sequence_and_the_open_period(rests):
    s = FakeLotte()
    name, docs = find(s, PLAIN)
    assert name == PLAIN_NAME
    assert [(d.code, d.kind, d.file_name, d.start, d.end) for d in docs] == [
        (PLAIN, "사업방법서", "ga_10_sb.pdf", "2026-10-01", None), (PLAIN, "상품요약서", "ga_10_yoyak.pdf", "2026-10-01", None),
        (PLAIN, "약관", "ga_10_yak.pdf", "2026-10-01", None)]
    assert s.sent == [("gostep2issale",), ("gostep3issale", PLAIN), ("gostep4issale", PLAIN, "20261001")]
    assert rests == [sources.GAP] * 2          # 요청 세 번 사이에 두 번 쉰다


def test_period_follows_the_reference_date(rests):
    assert find(FakeLotte(), PLAIN, on="2026-09-30")[1][0].file_name == "ga_04_sb.pdf"
    assert find(FakeLotte(), PLAIN, on="2026-10-01")[1][0].file_name == "ga_10_sb.pdf"
    # 어느 판매기간에도 들지 않으면 서류 목록을 묻지 않고 None
    s = FakeLotte()
    assert find(s, PLAIN, on="2026-03-31") is None and len(s.sent) == 2
    # 판매상품 탭에 있어도 열린 판매기간이 없으면 None
    assert find(one([("20260401", "20260930", files("ga_04"))]), PLAIN) is None


def test_sequence_not_on_the_selling_tab_is_none_and_says_so(rests, capsys):
    s = FakeLotte()
    assert find(s, "9999") is None
    assert s.sent == [("gostep2issale",)] and rests == []
    assert "롯데손해보험 9999: 판매상품 탭의 상해,질병 2개에 이 순번이 없음" in capsys.readouterr().out


def test_empty_list_and_other_pages_are_errors(rests):
    with pytest.raises(ValueError, match="목록이 비어 있음"):
        find(FakeLotte(listed=[]), PLAIN)
    with pytest.raises(ValueError, match="step2view"):
        find(FakeLotte(swap={"gostep2issale": NOT_DISCLOSURE}), PLAIN)
    with pytest.raises(ValueError, match="step3view"):
        find(FakeLotte(swap={"gostep3issale": NOT_DISCLOSURE}), PLAIN)


def test_product_name_is_only_checked(rests):
    assert find(FakeLotte(), PLAIN, PLAIN_NAME)[0] == PLAIN_NAME
    with pytest.raises(ValueError, match="상품명이 .* 다름"):
        find(FakeLotte(), PLAIN, SIMPLE_NAME)
    with pytest.raises(ValueError, match=r"상품 순번이 \['9001'\]이고 대상 설정의 9999와 다름"):
        find(FakeLotte(), "9999", PLAIN_NAME)


def test_same_sequence_on_two_products_is_refused_without_a_name(rests):
    listed = [(PLAIN, PLAIN_NAME), (PLAIN, PLAIN_NAME.replace("다라", "다라 1종"))]
    with pytest.raises(ValueError, match="상품이 2개"):
        find(FakeLotte(listed=listed), PLAIN)
    assert find(FakeLotte(listed=listed), PLAIN, PLAIN_NAME)[0] == PLAIN_NAME
    assert find(FakeLotte(listed=[(PLAIN, PLAIN_NAME)] * 2), PLAIN)[0] == PLAIN_NAME      # 같은 행이 되풀이된 것


def test_overlapping_periods_are_refused(rests):
    s = one([("20261101", "", files("ga_11")), ("20261001", "", files("ga_10"))])
    with pytest.raises(ValueError, match="판매기간이 2개"):
        find(s, PLAIN)
    assert len(s.sent) == 2          # 서류 목록은 묻지 않는다


@pytest.mark.parametrize("kind", ["사업방법서", "상품요약서"])
def test_two_files_of_one_kind_are_refused(rests, kind):
    s = one([("20261001", "", files("ga_10") + [(kind, "ga_10_other.pdf")])])
    with pytest.raises(ValueError, match=f"{kind}가 2개.*ga_10_other.pdf"):
        find(s, PLAIN)


def test_repeated_link_and_two_terms_files_do_not_stop(rests):
    s = one([("20261001", "", files("ga_10") + files("ga_10")[:1] + [("약관", "ga_10_yak2.pdf")])])
    assert [d.file_name for d in find(s, PLAIN)[1]] == ["ga_10_sb.pdf", "ga_10_yoyak.pdf", "ga_10_yak.pdf", "ga_10_yak2.pdf"]


def test_answers_for_another_product_or_period_are_refused(rests):
    other = put("step3view", "<li><a onclick=step4('03','01','9002','20261001');><span>2026.10.01 ~ 현재</a></span></li>")
    with pytest.raises(ValueError, match="판매기간의 순번이"):
        find(FakeLotte(swap={"gostep3issale": other}), PLAIN)
    for name, period in ((SIMPLE_NAME, "2026.10.01 ~ 현재"), (PLAIN_NAME, "2026.04.01 ~ 2026.09.30")):
        page = documents_page(name, period, files("x"))
        with pytest.raises(ValueError, match="서류 목록이 .*의 것임"):
            find(FakeLotte(swap={"gostep4issale": page}), PLAIN)


def test_period_without_files_lists_no_documents(rests):
    assert find(one([("20261001", "", [])]), PLAIN) == (PLAIN_NAME, [])


# ---------------------------------------------------------------------------
# 수집 스크립트: --org lotteins
# ---------------------------------------------------------------------------

@pytest.fixture
def run(tmp_path, monkeypatch, rests):
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    monkeypatch.setattr(fd, "pdf_pages", lambda data: ["첫 쪽"])
    waits = []
    monkeypatch.setattr(fd, "pause", waits.append)
    target = tmp_path / "t.json"
    target.write_text(json.dumps({"기관코드": "LOTTE", "상품": [
        {"종형": [{"공시상품코드": PLAIN, "종형명": "가형"}]},
        {"종형": [{"공시상품코드": SIMPLE, "종형명": "일반심사형"}, {"공시상품코드": SIMPLE, "종형명": "간편심사형"}]}]},
        ensure_ascii=False), encoding="utf-8")
    out = tmp_path / "out"

    def go(session, *argv):
        monkeypatch.setattr(fd, "session", lambda: session)
        monkeypatch.setattr(sys, "argv", ["fetch_disclosure.py", "--org", "lotteins", "--out", str(out),
                                          "--targets", str(target), *argv])
        return fd.main()

    return go, out, waits


def test_script_saves_method_and_summary_per_sequence(run, rests):
    go, out, waits = run
    s = FakeLotte()
    assert go(s) == 0
    assert s.sent == [
        ("gostep2issale",), ("gostep3issale", PLAIN), ("gostep4issale", PLAIN, "20261001"),
        ("서류", "ga_10_sb.pdf"), ("서류", "ga_10_yoyak.pdf"),
        ("gostep2issale",), ("gostep3issale", SIMPLE), ("gostep4issale", SIMPLE, "20261031"),
        ("서류", "ma_b_sb.pdf"), ("서류", "ma_b_yoyak.pdf")]
    assert waits == [1.0] * 5 and rests == [1.0] * 4        # 요청 열 번 사이에 아홉 번 쉰다
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert [(e["기관"], e["상품코드"], e["상품명"], e["문서"], e["저장이름"]) for e in index] == [
        ("LOTTE", code, name, kind, f"lotteins_{code}_{kind}")
        for code, name in ((PLAIN, PLAIN_NAME), (SIMPLE, SIMPLE_NAME)) for kind in ("사업방법서", "상품요약서")]
    assert (out / f"lotteins_{SIMPLE}_상품요약서.pdf").read_bytes().endswith(b"ma_b_yoyak.pdf")


def test_script_list_only_downloads_nothing(run, capsys):
    go, out, _ = run
    s = FakeLotte()
    assert go(s, "--list-only") == 0
    assert [x[0] for x in s.sent] == ["gostep2issale", "gostep3issale", "gostep4issale"] * 2
    assert f"| {SIMPLE} | {SIMPLE_NAME} | 상품요약서 | ma_b_yoyak.pdf | | | |" in capsys.readouterr().out
    assert not list(out.glob("*.pdf"))


def test_script_reports_a_missing_file_a_missing_product_and_a_refusal(run, capsys):
    go, out, _ = run
    assert go(FakeLotte({PLAIN: PRODUCTS[PLAIN]}, lost=("ga_10_yoyak.pdf",))) == 1
    printed = capsys.readouterr().out
    assert f"| {SIMPLE} | (판매상품 목록에 없음) |" in printed
    assert printed.splitlines()[-1] == f"갖추지 못한 상품: {PLAIN}(상품요약서), {SIMPLE}(사업방법서, 상품요약서)"
    assert [e["문서"] for e in json.loads((out / "index.json").read_text(encoding="utf-8"))] == ["사업방법서"]
    # 하나로 고를 수 없는 상품은 받지 않고 실패로 끝난다
    twice = [("20261001", "", files("ga_10") + [("상품요약서", "ga_10_other.pdf")])]
    s = FakeLotte({**PRODUCTS, PLAIN: (PLAIN_NAME, twice)})
    assert go(s) == 1
    assert "하나로 고를 수 없음" in capsys.readouterr().out
    assert [x[1] for x in s.sent if x[0] == "서류"] == ["ma_b_sb.pdf", "ma_b_yoyak.pdf"]
