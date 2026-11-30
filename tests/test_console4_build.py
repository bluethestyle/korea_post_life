"""시안 4 합친 결과 검사: proto_src/console4 의 원본과 자료를 build.py 로 다시 합치면 커밋된 site/proto/console4.html 과
바이트까지 같아야 한다. 합친 파일에 외부 요청이 없고, noindex 메타와 고지가 있어야 한다.

원본이나 자료(scripts/export_app_data.py 로 만든 파일)를 고치고 합친 파일을 다시 만들지 않았으면 이 시험이 깨진다.
build 는 tab4.src.js 가 아니라 tab4.js(cover.json + tab4.src.js)를 싣는다. tab4.src.js 만 고치고 다시 합치지 않으면
build 가 멈추고, 커밋된 tab4.js 가 두 원본을 합친 것과 다르면 아래 시험이 깨진다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from postlife.site import console4 as C4

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "proto_src" / "console4"
PAGE = ROOT / "site" / "proto" / "console4.html"


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("console4") / "console4.html"
    run = subprocess.run([sys.executable, str(SRC / "build.py"), str(out)], cwd=ROOT, capture_output=True, text=True,
                         encoding="utf-8")
    assert run.returncode == 0, f"build.py 가 멈췄다:\n{run.stdout}\n{run.stderr}"
    assert "오류" not in run.stdout, run.stdout
    return out.read_text(encoding="utf-8")


def test_rebuild_matches_committed_page(built):
    committed = PAGE.read_text(encoding="utf-8")
    if built != committed:
        a, b = built.split("\n"), committed.split("\n")
        diff = [i + 1 for i, (x, y) in enumerate(zip(a, b)) if x != y][:5]
        pytest.fail(f"다시 합친 결과가 커밋된 {PAGE.relative_to(ROOT)} 와 다르다(줄 수 {len(a)} 대 {len(b)}, 다른 줄 {diff}). "
                    "python scripts/export_app_data.py 와 python proto_src/console4/build.py 로 다시 만든다")
    assert built.encode("utf-8") == PAGE.read_bytes()


def test_no_external_requests(built):
    # 화면에 실린 자료(JSON)는 글자일 뿐이라 뺀다(소식의 출처 주소가 들어 있다). pages.yml 의 검사와 같은 규칙
    html = re.sub(r'<script id="sales-data" type="application/json">.*?</script>', "", built, flags=re.S)
    outside = re.findall(
        r"""<(?:script|img|iframe|link|source|video|audio|embed|object)\b[^>]*\s(?:src|href|data)\s*=\s*["']?(?:https?:)?//[^\s"'>]+"""
        r"""|url\(\s*["']?(?:https?:)?//[^)\s]+|@import\s+[^;]+""", html, flags=re.I)
    assert outside == []
    assert not re.search(r"<link\b", html, flags=re.I)
    assert not re.search(r"""<script\b[^>]*\ssrc\s*=""", html, flags=re.I), "바깥 스크립트 파일을 부른다"


def test_noindex_and_notice(built):
    assert '<meta name="robots" content="noindex, nofollow">' in built
    m = re.search(r'<script id="sales-data" type="application/json">(.*?)</script>', built, flags=re.S)
    assert m, "sales-data 가 없다"
    notice = json.loads(m.group(1).replace("<\\/", "</").replace("<\\!--", "<!--"))["고지"]
    assert notice.strip(), "sales.json 의 고지가 비었다"
    # 머리 띠와 바닥글의 고지 자리(화면이 열릴 때 core.js 가 sales.json 의 고지로 채운다)
    for el in ("notice-t", "foot-notice"):
        hit = re.search(rf'id="{el}">([^<]*)<', built)
        assert hit and hit.group(1).strip(), f"#{el} 고지 자리가 없거나 비었다"


def test_committed_tab4_is_assembled_from_sources():
    # 화면에 들어가는 것은 tab4.js 다. 손으로 고치는 tab4.src.js 와 자료 cover.json 을 합친 것이어야 한다
    tab4, cover, src = ((SRC / n).read_text(encoding="utf-8") for n in ("tab4.js", "cover.json", "tab4.src.js"))
    assert tab4 == C4.assemble_tab4(cover, src), \
        "tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다. python proto_src/console4/gen_cover.py --assemble 뒤 build.py 로 다시 합친다"


def test_build_stops_when_tab4_src_changed_without_assemble(tmp_path):
    # 원본 폴더를 복사해 tab4.src.js 만 고친다(글꼴은 복사하지 않는다. 글꼴이 없으면 build 는 경고만 한다)
    work = tmp_path / "proto_src" / "console4"
    shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("__pycache__"))
    p = work / "tab4.src.js"
    p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    out = tmp_path / "out.html"
    run = subprocess.run([sys.executable, str(work / "build.py"), str(out)], cwd=tmp_path, capture_output=True, text=True,
                         encoding="utf-8")
    assert run.returncode != 0, run.stdout
    assert "오류: tab4.js 가 cover.json 과 tab4.src.js 를 합친 것과 다르다" in run.stdout, run.stdout
    assert not out.exists(), "멈췄는데 합친 파일을 썼다"


BANNER = "가상 자료(화면 배치 시험용, 실제 회사 자료 아님)"
NOTICE_FIT = ' style="min-width:0;overflow:hidden;text-overflow:ellipsis"'   # build.py 의 NOTICE_FIT


@pytest.fixture(scope="module")
def bannered(tmp_path_factory):
    # --src 는 원본과 자료를 그 폴더에서 읽고(이 폴더는 건드리지 않는다), --banner 는 맨 위 고지 줄과 창 제목에 글을 끼운다.
    # tpl.html 은 고치지 않는다. 가상 자료 화면(scripts/dev/build_console4_synthetic.py)이 쓴다
    tmp = tmp_path_factory.mktemp("banner")
    work = tmp / "work"
    shutil.copytree(SRC, work, ignore=shutil.ignore_patterns("__pycache__"))
    out = tmp / "banner.html"
    run = subprocess.run([sys.executable, str(SRC / "build.py"), str(out), "--src", str(work), "--banner", BANNER],
                         cwd=tmp, capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stdout + run.stderr
    return out


def test_build_reads_another_folder_and_adds_a_banner(bannered, built):
    page = bannered.read_text(encoding="utf-8")
    # 끼운 글은 고지 글 바로 앞에 줄어들지 않게(flex:none) 들어가고, 고지 글은 넘치면 줄임표로 줄어든다
    assert re.search(r'<span id="banner-t"[^>]*flex:none[^>]*>' + re.escape(BANNER)
                     + '</span><span id="notice-t"' + re.escape(NOTICE_FIT) + ">", page)
    assert f"<title>[{BANNER}] " in page
    # 끼운 글을 빼면 보통으로 합친 결과와 같다(같은 원본과 자료를 읽었다)
    plain = (re.sub(r'<span id="banner-t"[^>]*>[^<]*</span>', "", page).replace(f"[{BANNER}] ", "", 1)
             .replace('<span id="notice-t"' + NOTICE_FIT + ">", '<span id="notice-t">', 1))
    assert plain == built


@pytest.mark.parametrize("width", [380, 1280, 1920])
def test_banner_is_fully_visible(bannered, width):
    # 가상 자료 띠는 어느 폭에서나 다 보여야 한다. 고지 줄(.notice .nt)은 한 줄에 넘치는 것을 잘라서, 고지 글 뒤에 끼우면
    # 380px 에서 "가상 자료(화면 배..."까지만 보였다(2026-11-23 점검). 좁으면 고지 글 쪽이 줄임표로 줄어든다
    sync_api = pytest.importorskip("playwright.sync_api")
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Exception as error:          # 브라우저 파일이 없는 환경
            pytest.skip(f"chromium을 띄우지 못함: {error}")
        try:
            page = chromium.new_page(viewport={"width": width, "height": 800})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(bannered.as_uri())
            page.evaluate("document.fonts.ready")
            box = page.evaluate("""() => {
                const r = el => el.getBoundingClientRect();
                const b = document.getElementById('banner-t'), n = document.getElementById('notice-t');
                const nt = b.parentElement;
                return {b: [r(b).left, r(b).right], nt: [r(nt).left, r(nt).right], clipped: b.scrollWidth > b.clientWidth,
                        text: b.textContent, n_over: n.scrollWidth > n.clientWidth,
                        n_ellipsis: getComputedStyle(n).textOverflow, n_text: n.textContent};
            }""")
        finally:
            chromium.close()
    assert errors == []
    assert box["text"] == BANNER and not box["clipped"]
    assert box["nt"][0] - 0.5 <= box["b"][0] and box["b"][1] <= box["nt"][1] + 0.5, box
    assert box["n_text"].strip() and box["n_ellipsis"] == "ellipsis"
    if width >= 1280:
        assert not box["n_over"], f"{width}px 에서 고지 글이 줄었다"


def test_data_lines_present(built):
    # const D(d.json), const CV(tab4.js 첫 줄), const T3(tab3.js 자료 줄)가 한 번씩 실린다
    assert built.count("<script>const D = {") == 1
    assert built.count("const CV = {") == 1
    assert built.count("/*__T3DATA_BEGIN__*/") == 1


# ---------- 화면 높이: 고정 레이아웃과 페이지 스크롤 전환 ----------
# 폭 1280px 이상은 화면 높이에 맞춘 고정 레이아웃(페이지 스크롤 없음)이다. 높이가 낮거나 터치 기기이면 아래가 잘리고
# 스크롤도 없었다(2026-11-30 사용자 확인: PC 에서는 정상, 태블릿 크롬에서는 아래가 잘림). 그래서 그런 조건에서는
# 전체 높이의 하한만 확보하고 페이지를 스크롤한다. 규칙은 style.css 의 미디어 쿼리라 창 크기가 바뀌면 바로 다시 적용된다.

def test_fixed_layout_follows_visible_height_and_has_a_scroll_fallback(built):
    # 100dvh: 태블릿과 휴대폰 브라우저에서 주소창을 뺀 높이. 100vh 는 dvh 를 모르는 브라우저용으로 앞에 둔다
    assert "html,body{height:100vh;height:100dvh;overflow:hidden}" in built
    low = ("@media (min-width:1280px) and (max-height:719px),(min-width:1600px) and (max-height:759px),"
           "(min-width:1280px) and (hover:none),(min-width:1280px) and (pointer:coarse){")
    assert low in built, "낮은 화면과 터치 기기에서 페이지 스크롤로 바꾸는 규칙이 없다"
    rule = built[built.index(low):built.index(low) + 400]
    assert "html{height:auto;overflow-x:hidden;overflow-y:auto}" in rule
    assert "body{height:max(100vh,720px);height:max(100dvh,720px);overflow:visible}" in rule


_VIEW_JS = """() => {
  const de = document.documentElement, bs = getComputedStyle(document.body), hs = getComputedStyle(de);
  const clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight);
  }
  const foot = document.querySelector('.foot').getBoundingClientRect();
  return {vh: innerHeight, docH: Math.max(de.scrollHeight, document.body.scrollHeight),
          pageScroll: hs.overflowY !== 'hidden' || bs.overflowY !== 'hidden', clipped, foot: Math.round(foot.bottom + scrollY)};
}"""


@pytest.mark.parametrize("width,height,touch,scrolls,doc_h", [
    (1920, 1080, False, False, 1080),   # 사무용 모니터: 고정 레이아웃
    (1280, 720, False, False, 720),     # 하한과 같은 높이: 고정 레이아웃
    (1280, 600, False, True, 720),      # 배율을 높인 노트북: 하한 720px 과 페이지 스크롤
    (1366, 650, False, True, 720),
    (1600, 700, False, True, 760),      # 폭 1600px 이상은 하한 760px(720px 에서는 관계 그래프 탭이 11px 잘렸다)
    (1280, 680, True, True, 720),       # 가로로 든 태블릿
    (1366, 950, True, True, 950),       # 큰 태블릿: 높이는 화면에 맞추되 스크롤은 막지 않는다
])
def test_no_view_is_cut_off_at_low_heights_or_on_touch_devices(width, height, touch, scrolls, doc_h):
    sync_api = pytest.importorskip("playwright.sync_api")
    rows = []
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Exception as error:          # 브라우저 파일이 없는 환경
            pytest.skip(f"chromium을 띄우지 못함: {error}")
        try:
            ctx = chromium.new_context(viewport={"width": width, "height": height}, has_touch=touch, is_mobile=touch)
            page = ctx.new_page()
            page.goto(PAGE.as_uri())
            page.wait_for_timeout(600)
            for tab in [None, "tab-market", "tab-gate", "tab-cover", "tab-insight", "tab-graph"]:
                if tab:
                    page.locator(f"#{tab}").first.click()
                    page.wait_for_timeout(500)
                rows.append((tab or "home", page.evaluate(_VIEW_JS)))
        finally:
            chromium.close()
    for tab, r in rows:
        assert r["clipped"] == [], f"{width}x{height} {tab}: 잘린 패널 {r['clipped']}"
        assert r["pageScroll"] is scrolls, f"{width}x{height} {tab}: 페이지 스크롤 {r['pageScroll']}"
        assert r["docH"] == doc_h, f"{width}x{height} {tab}: 문서 높이 {r['docH']}"
        assert r["foot"] <= r["docH"] + 1, f"{width}x{height} {tab}: 바닥 줄이 문서 밖에 있다"


def test_layout_follows_window_resize_without_reload():
    # 창 크기와 화면 방향을 바꾸면 다시 열지 않아도 그 크기에 맞는 레이아웃이 된다
    sync_api = pytest.importorskip("playwright.sync_api")
    steps = [(1280, 600, True, 720), (1024, 1366, True, None), (1366, 1024, False, 1024), (1600, 680, True, 760), (1920, 1080, False, 1080)]
    got = []
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch()
        except Exception as error:
            pytest.skip(f"chromium을 띄우지 못함: {error}")
        try:
            page = chromium.new_page(viewport={"width": 1920, "height": 1080})
            page.goto(PAGE.as_uri())
            page.wait_for_timeout(600)
            page.locator("#tab-cover").first.click()
            page.wait_for_timeout(500)
            for w, h, _, _ in steps:
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(400)
                got.append(page.evaluate(_VIEW_JS))
        finally:
            chromium.close()
    for (w, h, scrolls, doc_h), r in zip(steps, got):
        assert r["clipped"] == [], f"{w}x{h}: 잘린 패널 {r['clipped']}"
        assert r["pageScroll"] is scrolls, f"{w}x{h}: 페이지 스크롤 {r['pageScroll']}"
        if doc_h is not None:
            assert r["docH"] == doc_h, f"{w}x{h}: 문서 높이 {r['docH']}"
