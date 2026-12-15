"""지시서 66 점검: 상해보험 기준 종형을 골랐을 때 분석 화면이 보종에 맞게 보이는지, 건강보험 기준 종형의 화면은 그대로인지 본다.

구현 방법이 아니라 화면에 보이는 결과(동작 R1~R10)를 본다. 판별 문자열은 빌드에 내장된 자료(App.S 와 const CV)와 화면 문구 표(App.t)에서
읽고 스크립트에 화면 문구를 고정하지 않는다. Playwright(Chromium)만 필요하고, 외부 요청 없이 로컬 HTML 을 file:// 로 연다.
저장소 밖 폴더(out/ 등)에 두고 저장소 루트에서 실행한다.

쓰기:
  python out/check66.py --html out/injury_on/console4.html
  python out/check66.py --html out/injury_on/console4.html --before out/before_on/console4.html \
      --off site/proto/console4.html --off-before out/before_off/console4.html --out out/c66.json --shots out/c66_shots

  --html <HTML>        점검할 켠 빌드(--injury-bases on 으로 만든 화면)
  --before <HTML>      고치기 전 켠 빌드. 주면 (b)에서 건강보험 기준 종형 10개의 화면 글을 두 빌드에서 비교한다
  --off <HTML>         끈 빌드(커밋되는 site/proto/console4.html). --off-before 와 함께 주면 끈 빌드끼리도 (b)를 비교한다
  --off-before <HTML>  고치기 전 끈 빌드
  --out <JSON>         측정 결과를 JSON 으로 저장
  --shots <폴더>       상해보험 기준 종형의 탭별 화면을 1920x1080 과 1280x600 에서 PNG 로 저장(화면 글은 같은 이름의 .txt)
  --skip-b, --skip-c   (b) 또는 (c)를 건너뛴다(빠른 확인용)

상해보험 기준 종형: S.기준종형[] 가운데 S.기준별[ID].보종안내 가 있는 것. 건강보험 기준 종형: 나머지.

항목(항목마다 실패 수를 센다. 마지막 행이 "실패 N" 이고 실패가 있으면 종료 코드 1)
  (a) 상해보험 기준 종형마다(--html 빌드, 1920x1080)
    R2  인수기준 비교 탭: 화면 글에 보종안내.인수기준이 있고 간편심사 유형(S.고지유형속성의 열쇠 가운데 숫자가 든 것)이 없다.
        상세 표 보기를 열면 그 안에도 간편심사 유형이 없다
    R3  고객군과 시장 탭: 보종안내.고객군현황이 있고 고객군 지도의 나이 열(S.지도.전체.열)이 없다. 개정과 시장 창에는
        개정짝수가 0이면 보종안내.개정내역이 있고 건강보험 기준 종형의 이름이 없으며 시장 동향 탭 이름이 남아 있다.
        상세 표 보기 버튼이 있으면 그 창에도 지도의 나이 열이 없다
    R4  전체 요약의 고객군과 시장 열과 인수기준 비교 열, 탭 바의 두 탭, 오른쪽 위 큰 링: 자료 문장(브리핑)과 탭 이름을 뺀
        나머지 글에 숫자가 없고 보종표시.해당없음이 있다(큰 링은 숫자가 없는지만 본다)
    R5  비교 요약지(화면과 요약지 복사 글): 인수기준 비교 절 머리(insTalkSecGate)가 한 줄로 나오지 않고, 대표 종형 문장
        (insOurRepNoteTpl), 간편심사 유형의 타사 안내(insTalkPeerPickTpl), 빈 구성 예시 문장(gtComboLineTpl), 건강보험
        기준 종형의 상품 이름과 종형 이름이 없다. 비교 타사 범위 전체, 생명보험사, 손해보험사에서 각각 본다
    R5b 요약지 타사를 한 회사로 줄인 상태(S.기준별[ID].요약지타사 를 화면 안에서 바꿈): 타사 안내가 보종표시.요약지타사안내를
        같은 값(names, n, m)으로 채운 글이고 insTalkPeerPickTpl 의 글이 없다
    R6  영업 인사이트 탭: 인수기준 차이 분류의 건강보험 설명(G1, G2, G3 표시명을 쉼표로 이은 글)이 없다. 보종표시.인수기준차이설명이
        보이는지는 정보로 적는다
    R7  조건 변경 패널: 선택 목록(select)과 스위치(role=switch), 갱신 유형 선택이 비활성이고 나이와 성별은 활성이며 보종표시.조건안내가
        보인다. 상단 조건 요약과 요약 복사 글(scopeLine)에 이력 글(condNoHist, condHospOrSurg)이 없다
    R7b 최종 입원 수술 시점, 이력 구분, 갱신 유형만 바꾼 상태의 여섯 화면(전체 요약과 다섯 탭) 글이 기본 조건의 글과 같다
    R8  비교 타사 선택 메뉴: 그 기준 종형의 비교 상대가 있는 회사 이름만 있고 나머지 화면 회사 이름은 없다. 상단 조건 요약의
        회사 수가 메뉴의 회사 수와 맞다
    R9  상단 조건 요약과 조건 변경 패널의 기준 종형 선택에 S.기준종형[].요약이름이 보이고, 이름이 요약이름과 다르면(종 구분 없는
        상품의 "단일") 그 이름이 따로 나오지 않는다
    R10 담보 비교 탭 상세 표 보기: 기준 종형 칸에 u(매핑 후보 없는 대기 급부 수)가 있는 담보 행의 기준 종형 칸이 cvCellWaitTpl(w)이다
  (b) R1: --before 가 있으면 건강보험 기준 종형 10개 x 여섯 화면의 글, 화면 위 도구 버튼(뒤로 말고 전부)으로 연 창과 범례,
      요약 복사 글, 조건 변경 패널과 비교 타사 선택 메뉴의 글이 고치기 전 켠 빌드와 같다. --off, --off-before 가 있으면 끈 빌드끼리도
  (c) 네 해상도(1920x1080, 1366x768, 1280x600, 터치 1280x680)에서 상해보험 기준 종형의 여섯 화면, 조건 변경 패널, 인수기준 비교와
      개정과 시장 창: 가로 오버플로, 잘린 패널(tests/test_console4_build.py 의 _VIEW_JS 와 같은 식. 같은 빌드의 첫 건강보험 기준
      종형의 같은 화면에 없던 것만), 화면 글의 undefined, null, NaN. 콘솔 오류(pageerror, console error)와 외부 요청은 모든 단계에서 센다
"""
import argparse
import json
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SIZES = ['1920x1080', '1366x768', '1280x600', '1280x680t']
SHOT_SIZES = {'1920x1080', '1280x600'}
TABS = ['brief', 'market', 'gate', 'cover', 'insight', 'graph']
CV_RE = re.compile(r'^const CV = (\{.*\});$', re.M)
BAD_RE = re.compile(r'\b(undefined|null|NaN)\b')
DIGIT_RE = re.compile(r'\d')

INIT_JS = r"""
window.__cap = [];
try {
  Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { writeText: t => { window.__cap.push(String(t)); return Promise.resolve(); } } });
} catch (e) { /* */ }
const __ex = document.execCommand.bind(document);
document.execCommand = function (c) {
  if (c === 'copy') { const a = document.activeElement; window.__cap.push(a && 'value' in a ? String(a.value) : ''); return true; }
  return __ex.apply(document, arguments);
};
"""

REGION_JS = r"""() => {
  const norm = s => String(s || '').replace(/[ \t ]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
  return ['#top-head', '#rtabs-wrap', '#home-panel', '#board'].map(q => {
    const el = document.querySelector(q);
    return el && !el.hidden ? norm(el.innerText) : '';
  }).join('\n');
}"""

TEXT_JS = r"""(q) => {
  const el = document.querySelector(q);
  if (!el) return null;
  return String(el.innerText || '').replace(/[ \t ]+/g, ' ').replace(/\s*\n\s*/g, '\n').trim();
}"""

DATA_JS = r"""() => {
  const S = App.S, t = App.t, txt = App.txt;
  const vinfo = v => S['종형'][v] || {};
  const lit = k => String(t(k)).split(/\{[^}]+\}/).map(x => x.trim()).filter(Boolean).sort((a, b) => b.length - a.length)[0] || '';
  const bases = S['기준종형'].map(b => {
    const B = S['기준별'][b['종형ID']] || {};
    const ln = B['보종안내'] || null;
    const orgs = [...new Set((B['맞붙는종형'] || []).map(v => vinfo(v)['기관코드']).filter(Boolean))];
    const ordered = txt.ORG_ORDER.filter(o => orgs.includes(o));
    const brief = {};
    (B['브리핑'] || []).forEach(x => { brief[x['줄']] = x['문장']; });
    return {
      id: b['종형ID'], 이름: b['이름'], 요약이름: b['요약이름'] || b['이름'], 상품약칭: b['상품약칭'] || '', 표시이름: b['표시이름'] || '',
      line: ln, disp: ln ? ((S['보종표시'] || {})[ln['보종']] || {}) : null,
      peerOrgs: ordered, peerShorts: ordered.map(txt.orgShort), brief, 요약지타사: B['요약지타사'] || [],
    };
  });
  const allOrgs = txt.ORG_ORDER.filter(o => o !== 'EPOST');
  const unit = t('condAgeUnit');
  return {
    bases,
    allOrgs, allShorts: allOrgs.map(txt.orgShort),
    typeKeys: Object.keys(S['고지유형속성'] || {}).filter(k => /\d/.test(k)),   // 간편심사 유형(숫자 표기). 일반심사 열쇠는 뺀다
    mapCols: ((S['지도'] && S['지도']['전체'] && S['지도']['전체']['열']) || []).map(c => `${c.lo}~${c.hi}${unit}`),
    sinceVals: ((S['지도'] && S['지도']['전체'] && S['지도']['전체']['행']) || []).filter(r => r['종류'] === '입원' && r.since != null && r.since !== 5).map(r => r.since),
    ref: S['기준조건'],
    t: {
      secGate: t('insTalkSecGate'), repNote: lit('insOurRepNoteTpl'), peerPick: lit('insTalkPeerPickTpl'), comboLine: lit('gtComboLineTpl'),
      noHist: t('condNoHist'), hospOrSurg: t('condHospOrSurg'), mkGroupRev: t('mkGroupRev'), mkRevTabNews: t('mkRevTabNews'),
      actModeTable: t('actModeTable'), condRenewal: t('condRenewal'), condBase: t('condBase'), condAge: t('condAge'), condSex: t('condSex'),
      insTalkCopyBtn: t('insTalkCopyBtn'), actCopySum: t('actCopySum'), tabNames: App.TAB_NAME,
      gateSub: ['G1', 'G2', 'G3'].map(k => App.label(k)).filter(x => x && !/^G\d$/.test(x)).join(', '),
    },
  };
}"""

VIEW_JS = r"""() => {
  const de = document.documentElement;
  const clipped = [];
  for (const el of document.querySelectorAll('body *')) {
    const s = getComputedStyle(el);
    if (s.display === 'none' || s.visibility === 'hidden' || el.closest('#print-root,.bg')) continue;
    if ((s.overflowY === 'hidden' || s.overflowY === 'clip') && el.clientHeight > 60
        && el.getBoundingClientRect().width >= 40 && el.scrollHeight - el.clientHeight > 6)
      clipped.push((el.id || String(el.className.baseVal ?? el.className).split(' ')[0]) + ' ' + el.clientHeight + '<' + el.scrollHeight);
  }
  return { clipped, hOver: Math.max(0, de.scrollWidth - innerWidth) };
}"""


def read_cv(path):
    m = CV_RE.search(Path(path).read_text(encoding='utf-8'))
    return json.loads(m.group(1)) if m else None


def fill(tpl, **kw):
    s = tpl
    for k, v in kw.items():
        s = s.replace('{' + k + '}', str(v))
    return s


def strip_all(text, parts):
    for p in sorted([p for p in parts if p], key=len, reverse=True):
        text = text.replace(p, ' ')
    return text


class Page:
    def __init__(self, br, html, sz, log, tag=''):
        touch = sz.endswith('t')
        w, h = map(int, sz.rstrip('t').split('x'))
        self.sz = sz
        self.ctx = br.new_context(viewport={'width': w, 'height': h}, has_touch=touch, is_mobile=touch)
        self.ctx.add_init_script(INIT_JS)
        self.pg = pg = self.ctx.new_page()
        lab = f'{tag} {sz}'.strip()
        pg.on('pageerror', lambda e: log['errors'].append(f'{lab} pageerror {str(e)[:160]}'))
        pg.on('console', lambda m: m.type == 'error' and log['errors'].append(f'{lab} console {m.text[:160]}'))
        pg.on('request', lambda r: r.url.split(':', 1)[0] not in ('file', 'data', 'blob', 'about') and log['external'].append(r.url[:120]))
        pg.goto(Path(html).resolve().as_uri())
        pg.wait_for_function('() => window.App && App.S && App.state', timeout=30000)
        pg.wait_for_timeout(1200)
        pg.evaluate("App.set({ motion: 'off' })")
        pg.wait_for_timeout(200)

    def ev(self, js, arg=None):
        return self.pg.evaluate(js, arg) if arg is not None else self.pg.evaluate(js)

    def wait(self, ms):
        self.pg.wait_for_timeout(ms)

    def reset(self):
        self.ev("""() => {
          try { App.closeModal(false, true); } catch (e) { /* */ }
          const x = document.querySelector('#help-pop:not([hidden]) [data-help-close]'); if (x) x.click();
          try { App.unselect && App.unselect({ restoreFocus: false, animate: false }); } catch (e) { /* */ }
          const cond = document.getElementById('cond'); const b = document.getElementById('cond-sum');
          if (cond && !cond.hidden && b && b.getAttribute('aria-expanded') === 'true') b.click();
        }""")

    def state(self, base, tab, cond=None, scope='all'):
        self.reset()
        self.ev("""([b, s, c]) => {
          const R = App.S['기준조건'];
          App.set({ base: b, peerScope: s, age: 'age' in c ? c.age : R['나이'], sex: 'sex' in c ? c.sex : R['성별'],
                    since: 'since' in c ? c.since : R['이력'], surg: !!c.surg, renewal: 'renewal' in c ? c.renewal : null });
        }""", [base, scope, cond or {}])
        self.wait(150)
        self.ev("(t) => App.set({ tab: t })", tab)
        self.wait(700 if tab in ('cover', 'graph') else 350)

    def regions(self):
        return self.ev(REGION_JS)

    def text(self, q):
        return self.ev(TEXT_JS, q)

    def caps(self):
        return self.ev("() => { const c = window.__cap.slice(); window.__cap.length = 0; return c; }")

    def act_buttons(self):
        return self.ev("""() => [...document.querySelectorAll('#th-act-btns button')].map((b, i) => ({ i, t: b.innerText.replace(/\\s+/g, ' ').trim(), back: !!(b.id === 'act-back' || b.dataset.layerUp) }))""")

    def click_act(self, i):
        """도구 버튼 i 를 눌러 열린 창(자료 창 또는 도움말)의 글과 복사한 글을 돌려주고 닫는다."""
        self.caps()
        self.ev("(i) => { const b = document.querySelectorAll('#th-act-btns button')[i]; if (b) b.click(); }", i)
        self.wait(450)
        out = self.ev("""() => {
          const m = document.getElementById('data-modal'); const h = document.getElementById('help-pop');
          const norm = s => String(s || '').replace(/[ \\t\\u00a0]+/g, ' ').replace(/\\s*\\n\\s*/g, '\\n').trim();
          return { modal: m && !m.hidden ? norm(m.innerText) : null, help: h && !h.hidden ? norm(h.innerText) : null };
        }""")
        out['copy'] = self.caps()
        self.reset()
        self.wait(150)
        return out

    def click_named(self, name):
        bs = self.act_buttons()
        hit = [b for b in bs if b['t'] == name and not b['back']]
        return self.click_act(hit[0]['i']) if hit else None

    def open_cond(self):
        self.ev("() => { const b = document.getElementById('cond-sum'); if (b && b.getAttribute('aria-expanded') !== 'true') b.click(); }")
        self.wait(500)

    def open_peer(self):
        self.ev("() => { const b = document.querySelector('[data-peer-pop]'); if (b) b.click(); }")
        self.wait(350)
        txt = self.ev("() => { const h = document.getElementById('help-pop'); return h && !h.hidden ? h.innerText.replace(/\\s+/g, ' ').trim() : null; }")
        self.reset()
        return txt

    def shot(self, path):
        self.pg.screenshot(path=str(path))

    def close(self):
        self.ctx.close()


# ---------- (a) 상해보험 기준 종형 ----------
def check_line(br, html, D, cv, log, fails, lines, detail):
    items = ['R2', 'R3', 'R4', 'R5', 'R5b', 'R6', 'R7', 'R7b', 'R8', 'R9', 'R10']
    bad = {k: [] for k in items}
    info = []
    T = D['t']
    health = [b for b in D['bases'] if not b['line']]
    health_names = sorted({x for b in health for x in (b['표시이름'], b['상품약칭']) if x}, key=len, reverse=True)
    p = Page(br, html, '1920x1080', log, 'a')
    for b in [b for b in D['bases'] if b['line']]:
        bid, ln, ds = b['id'], b['line'], b['disp'] or {}
        nm = b['표시이름'] or bid
        # R2
        p.state(bid, 'gate')
        board = p.text('#board') or ''
        if ln.get('인수기준') and ln['인수기준'] not in board:
            bad['R2'].append(f'{nm}: 인수기준 비교 탭에 보종안내.인수기준 없음')
        keys = [k for k in D['typeKeys'] if k in board]
        if keys:
            bad['R2'].append(f'{nm}: 인수기준 비교 탭에 간편심사 유형 {len(keys)}개({", ".join(keys[:4])})')
        m = p.click_named(T['actModeTable'])
        if m and m['modal']:
            keys = [k for k in D['typeKeys'] if k in m['modal']]
            if keys:
                bad['R2'].append(f'{nm}: 인수기준 비교 상세 표 보기에 간편심사 유형 {len(keys)}개')
        # R3
        p.state(bid, 'market')
        board = p.text('#board') or ''
        if ln.get('고객군현황') and ln['고객군현황'] not in board:
            bad['R3'].append(f'{nm}: 고객군과 시장 탭에 보종안내.고객군현황 없음')
        cols = [c for c in D['mapCols'] if c in board]
        if cols:
            bad['R3'].append(f'{nm}: 고객군과 시장 탭에 고객군 지도 나이 열 {len(cols)}개')
        m = p.click_named(T['mkGroupRev'])
        if not m or not m['modal']:
            bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창을 열지 못함')
        else:
            if not (ln.get('개정짝수') or 0) and ln.get('개정내역') and ln['개정내역'] not in m['modal']:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 보종안내.개정내역 없음')
            hn = [x for x in {h['이름'] for h in health} if x and x in m['modal']]
            if not (ln.get('개정짝수') or 0) and hn:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 건강보험 종형 이름 {len(hn)}개({", ".join(sorted(hn)[:3])})')
            if T['mkRevTabNews'] not in m['modal']:
                bad['R3'].append(f'{nm}: {T["mkGroupRev"]} 창에 {T["mkRevTabNews"]} 없음')
        m = p.click_named(T['actModeTable'])
        if m and m['modal'] and any(c in m['modal'] for c in D['mapCols']):
            bad['R3'].append(f'{nm}: 고객군과 시장 상세 표 보기에 지도 나이 열')
        # R4
        p.state(bid, 'brief')
        for tab, rows in (('market', ['가', '나']), ('gate', ['다'])):
            g = p.text(f'#home-panel [data-rtab="{tab}"]') or ''
            rest = strip_all(g, [b['brief'].get(r, '') for r in rows] + [T['tabNames'][tab]])
            if DIGIT_RE.search(rest):
                bad['R4'].append(f'{nm}: 전체 요약 {T["tabNames"][tab]} 열에 숫자 "{" ".join(rest.split())[:40]}"')
            if ds.get('해당없음') and ds['해당없음'] not in g:
                bad['R4'].append(f'{nm}: 전체 요약 {T["tabNames"][tab]} 열에 보종표시.해당없음 없음')
        for cur in ('market', 'gate'):
            p.state(bid, cur)
            for tab in ('market', 'gate'):
                g = p.ev("(t) => { const e = document.querySelector('#rtabs [data-rtab=\"' + t + '\"]'); return e ? e.innerText.replace(/\\s+/g, ' ').trim() : null; }", tab)
                if g is None:
                    bad['R4'].append(f'{nm}: 탭 바에 {tab} 탭 없음')
                    continue
                rest = strip_all(g, [T['tabNames'][tab]])
                if DIGIT_RE.search(rest):
                    bad['R4'].append(f'{nm}: {T["tabNames"][cur]} 탭에서 탭 바 {T["tabNames"][tab]}에 숫자 "{rest.strip()[:30]}"')
                if ds.get('해당없음') and ds['해당없음'] not in g:
                    bad['R4'].append(f'{nm}: 탭 바 {T["tabNames"][tab]}에 보종표시.해당없음 없음')
            big = p.text('#th-total') or ''
            if DIGIT_RE.search(big):
                bad['R4'].append(f'{nm}: {T["tabNames"][cur]} 탭 오른쪽 위 큰 링에 숫자 "{big[:20]}"')
        # R5, R6
        for scope in ('all', 'life', 'nonlife'):
            p.state(bid, 'insight', scope=scope)
            card = p.text('#insight-card') or ''
            if not card:
                bad['R5'].append(f'{nm} {scope}: 비교 요약지 없음')
                continue
            copied = ''
            bs = [x for x in p.ev("""() => [...document.querySelectorAll('#board button')].map((b, i) => ({ i, t: b.innerText.replace(/\\s+/g, ' ').trim() }))""") if x['t'] == T['insTalkCopyBtn']]
            if bs:
                p.caps()
                p.ev("(i) => document.querySelectorAll('#board button')[i].click()", bs[0]['i'])
                p.wait(200)
                copied = '\n'.join(p.caps())
            else:
                bad['R5'].append(f'{nm} {scope}: {T["insTalkCopyBtn"]} 버튼 없음')
            for where, s in (('요약지', card), ('요약지 복사', copied)):
                ls = [x.strip() for x in s.split('\n')]
                if T['secGate'] in ls or f'[{T["secGate"]}]' in ls:
                    bad['R5'].append(f'{nm} {scope} {where}: 인수기준 비교 절 머리')
                for k in ('repNote', 'peerPick', 'comboLine'):
                    if T[k] and T[k] in s:
                        bad['R5'].append(f'{nm} {scope} {where}: "{T[k][:24]}"')
                hn = [x for x in health_names if x in s]
                if hn:
                    bad['R5'].append(f'{nm} {scope} {where}: 건강보험 상품 이름 {hn[:2]}')
            if scope == 'all':
                board = p.text('#board') or ''
                if T['gateSub'] and T['gateSub'] in board:
                    bad['R6'].append(f'{nm}: 영업 인사이트 탭에 건강보험 인수기준 차이 설명 "{T["gateSub"]}"')
                info.append(f'R6 {nm}: 보종표시.인수기준차이설명 {"보임" if ds.get("인수기준차이설명") and ds["인수기준차이설명"] in board else "안 보임"}')
        # R5b
        if b['peerOrgs'] and ds.get('요약지타사안내'):
            one = b['peerOrgs'][0]
            p.reset()
            p.ev("([b, o]) => { App.S['기준별'][b]['요약지타사'] = [o]; }", [bid, one])
            p.state(bid, 'insight', scope='life')
            p.state(bid, 'insight', scope='all')
            card = p.text('#insight-card') or ''
            want = fill(ds['요약지타사안내'], names=b['peerShorts'][0], n=len(b['peerOrgs']), m=1)
            if want not in card:
                bad['R5b'].append(f'{nm}: 보종표시.요약지타사안내 글 없음(기대 "{want[:40]}")')
            if T['peerPick'] and T['peerPick'] in card:
                bad['R5b'].append(f'{nm}: insTalkPeerPickTpl 글이 나옴')
            p.ev("([b, v]) => { App.S['기준별'][b]['요약지타사'] = v; }", [bid, b['요약지타사']])
        # R7, R8, R9
        p.state(bid, 'brief')
        p.open_cond()
        st = p.ev("""([ren, age, sex, base]) => {
          const cond = document.getElementById('cond');
          const sels = [...cond.querySelectorAll('select')];
          const sws = [...cond.querySelectorAll('[role="switch"]')];
          const chev = l => cond.querySelector('[aria-label="' + l + '"]');
          const btnsOn = el => el ? [...el.querySelectorAll('button')].some(b => !b.disabled) : null;
          const a = chev(age);
          const inp = a && a.tagName === 'INPUT' ? a : (a ? a.querySelector('input') : cond.querySelector('input'));
          const bs = chev(base);
          return { selDis: sels.length ? sels.every(s => s.disabled) : null, swDis: sws.length ? sws.every(s => s.disabled) : null,
                   renOn: btnsOn(chev(ren)), sexOn: btnsOn(chev(sex)), ageOn: inp ? !inp.disabled && !inp.readOnly : null,
                   text: cond.innerText.replace(/\\s+/g, ' ').trim(), baseSel: bs ? bs.innerText.replace(/\\s+/g, ' ').trim() : null,
                   sum: (document.getElementById('cond-sum-t') || {}).textContent || '' };
        }""", [T['condRenewal'], T['condAge'], T['condSex'], T['condBase']])
        if st['selDis'] is not True:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 선택 목록(최종 입원 수술 시점)이 활성')
        if st['swDis'] is not True:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 스위치(이력 구분)가 활성')
        if st['renOn'] is not False:
            bad['R7'].append(f'{nm}: 조건 변경 패널의 갱신 유형 선택이 활성')
        if st['sexOn'] is False or st['ageOn'] is False:
            bad['R7'].append(f'{nm}: 나이나 성별 입력이 비활성')
        if ds.get('조건안내') and ds['조건안내'] not in st['text']:
            bad['R7'].append(f'{nm}: 조건 변경 패널에 보종표시.조건안내 없음')
        for k in ('noHist', 'hospOrSurg'):
            if T[k] and T[k] in st['sum']:
                bad['R7'].append(f'{nm}: 상단 조건 요약에 "{T[k]}"')
        if b['요약이름'] not in st['sum']:
            bad['R9'].append(f'{nm}: 상단 조건 요약에 요약이름 "{b["요약이름"]}" 없음')
        if st['baseSel'] is None:
            bad['R9'].append(f'{nm}: 기준 종형 선택을 찾지 못함')
        else:
            if b['요약이름'] not in st['baseSel']:
                bad['R9'].append(f'{nm}: 기준 종형 선택에 요약이름 없음("{st["baseSel"]}")')
            if b['이름'] != b['요약이름'] and re.search(r'(^|\s)' + re.escape(b['이름']) + r'(\s|$)', st['baseSel']):
                bad['R9'].append(f'{nm}: 기준 종형 선택에 "{b["이름"]}"가 따로 나옴("{st["baseSel"]}")')
        p.reset()
        pop = p.open_peer() or ''
        exp = set(b['peerShorts'])
        miss = [s for s in exp if s not in pop]
        extra = [s for s in D['allShorts'] if s not in exp and s in pop]
        if miss:
            bad['R8'].append(f'{nm}: 비교 타사 메뉴에 비교 상대 회사 없음 {miss}')
        if extra:
            bad['R8'].append(f'{nm}: 비교 타사 메뉴에 비교 상대가 없는 회사 {extra}')
        menu_n = sum(1 for s in D['allShorts'] if s in pop)
        sum_orgs = [s for s in D['allShorts'] if s in st['sum']]
        mm = re.search(r'외\s*(\d+)', st['sum'])
        sum_n = (len(sum_orgs) + int(mm.group(1))) if mm else len(sum_orgs)
        if sum_n != menu_n:
            bad['R8'].append(f'{nm}: 상단 조건 요약의 회사 수 {sum_n}, 비교 타사 메뉴의 회사 수 {menu_n}')
        # 요약 복사 글(scopeLine)
        for tab in TABS:
            p.state(bid, tab)
            m = p.click_named(T['actCopySum'])
            txt = '\n'.join((m or {}).get('copy') or [])
            for k in ('noHist', 'hospOrSurg'):
                if T[k] and T[k] in txt:
                    bad['R7'].append(f'{nm}: {T["tabNames"].get(tab, tab)} 요약 복사 글에 "{T[k]}"')
                    break
        # R7b
        if D['sinceVals']:
            base_txt, alt_txt = {}, {}
            for tab in TABS:
                p.state(bid, tab)
                base_txt[tab] = p.regions()
            for tab in TABS:
                p.state(bid, tab, cond={'since': D['sinceVals'][0], 'surg': True, 'renewal': '갱신'})
                alt_txt[tab] = p.regions()
            diff = [tab for tab in TABS if base_txt[tab] != alt_txt[tab]]
            if diff:
                bad['R7b'].append(f'{nm}: 간편심사 조건만 바꿨는데 글이 달라진 화면 {diff}')
                detail.setdefault('r7b', {})[bid] = {tab: [base_txt[tab][:4000], alt_txt[tab][:4000]] for tab in diff}
        # R10
        B = (cv or {}).get('b', {}).get(bid)
        urows = []
        if B:
            for r in B['rows']:
                c0 = r[1][0] if r[1] else None
                if isinstance(c0, dict) and c0.get('u'):
                    urows.append((r[0], c0.get('w') or 0))
        if urows:
            p.state(bid, 'cover')
            p.ev("() => { const b = [...document.querySelectorAll('#th-act-btns button')].find(x => x.innerText.replace(/\\s+/g, ' ').trim() === App.t('actModeTable')); if (b) b.click(); }")
            p.wait(800)
            for sid, w in urows:
                got = p.ev("""(sid) => {
                  const tr = document.querySelector('#dm-body tr[data-pick="s:' + sid + '"]'); if (!tr) return null;
                  const td = tr.querySelector('td.k0') || tr.querySelectorAll('td')[0];
                  return td ? td.innerText.replace(/\\s+/g, ' ').trim() : null;
                }""", sid)
                want = p.ev("(w) => App.t('cvCellWaitTpl', { w })", w)
                if got is None:
                    bad['R10'].append(f'{nm} {sid}: 상세 표 보기에 담보 행 없음')
                elif want not in got:
                    bad['R10'].append(f'{nm} {sid}: 기준 종형 칸 "{got}", 기대 "{want}"')
            p.reset()
        info.append(f'R10 {nm}: 매핑 후보 없는 대기 급부가 해당될 수 있는 담보 행 {len(urows)}개')
    p.close()
    for k in items:
        fails['a-' + k] = len(bad[k])
        lines.append(f'(a) {k}: 실패 {len(bad[k])}')
        lines.extend('     ' + s for s in bad[k][:10])
        if len(bad[k]) > 10:
            lines.append(f'     ... 외 {len(bad[k]) - 10}건')
    lines.extend('     정보 ' + s for s in info)
    detail['a'] = bad
    return bad


# ---------- (b) R1 ----------
def capture_health(br, html, D, log, tag):
    p = Page(br, html, '1920x1080', log, tag)
    out = {}
    for b in [b for b in D['bases'] if not b['line']]:
        bid = b['id']
        for tab in TABS:
            p.state(bid, tab)
            rec = {'regions': p.regions(), 'acts': []}
            for bt in p.act_buttons():
                if bt['back']:
                    continue
                r = p.click_act(bt['i'])
                rec['acts'].append([bt['t'], r.get('modal'), r.get('help'), r.get('copy')])
                if r.get('modal') is None and r.get('help') is None and not r.get('copy'):
                    p.state(bid, tab)   # 창도 복사도 없던 버튼이면 상태를 다시 맞춘다
            out[f'{bid}|{tab}'] = rec
        p.state(bid, 'brief')
        p.open_cond()
        out[f'{bid}|cond'] = {'regions': p.text('#cond') or ''}
        p.reset()
        out[f'{bid}|peer'] = {'regions': p.open_peer() or ''}
    p.close()
    return out


def compare(cur, old, label):
    bad = []
    for k, v in cur.items():
        o = old.get(k)
        if o is None:
            bad.append(f'{label} {k}: 고치기 전 빌드에 없음')
            continue
        if v['regions'] != o['regions']:
            bad.append(f'{label} {k}: 화면 글 다름')
        for x, y in zip(v.get('acts', []), o.get('acts', [])):
            if x != y:
                bad.append(f'{label} {k}: 도구 "{x[0]}" 결과 다름')
        if len(v.get('acts', [])) != len(o.get('acts', [])):
            bad.append(f'{label} {k}: 도구 버튼 수 {len(v.get("acts", []))} 대 {len(o.get("acts", []))}')
    return bad


# ---------- (c) 해상도 ----------
def views(br, html, D, log, shots, tag):
    out = {}
    line_bases = [b for b in D['bases'] if b['line']]
    first_h = next((b for b in D['bases'] if not b['line']), None)
    T = D['t']
    for sz in SIZES:
        p = Page(br, html, sz, log, tag)
        for b in ([first_h] if first_h else []) + line_bases:
            for tab in TABS:
                p.state(b['id'], tab)
                v = p.ev(VIEW_JS)
                v['text'] = p.regions()
                out[f'{sz}|{b["id"]}|{tab}'] = v
                if shots and b['line'] and sz in SHOT_SIZES:
                    stem = f'{b["상품약칭"].split()[0]}_{tab}_{sz}'
                    p.shot(Path(shots) / f'{stem}.png')
                    (Path(shots) / f'{stem}.txt').write_text(v['text'], encoding='utf-8')
            p.state(b['id'], 'brief')
            p.open_cond()
            v = p.ev(VIEW_JS)
            v['text'] = p.text('#cond') or ''
            out[f'{sz}|{b["id"]}|cond'] = v
            if shots and b['line'] and sz in SHOT_SIZES:
                p.shot(Path(shots) / f'{b["상품약칭"].split()[0]}_cond_{sz}.png')
            p.reset()
            for tab, name in (('gate', T['actModeTable']), ('market', T['mkGroupRev'])):
                p.state(b['id'], tab)
                bs = [x for x in p.act_buttons() if x['t'] == name]
                if not bs:
                    continue
                p.ev("(i) => document.querySelectorAll('#th-act-btns button')[i].click()", bs[0]['i'])
                p.wait(500)
                v = p.ev(VIEW_JS)
                v['text'] = p.text('#data-modal') or ''
                out[f'{sz}|{b["id"]}|{tab}-modal'] = v
                if shots and b['line'] and sz in SHOT_SIZES:
                    p.shot(Path(shots) / f'{b["상품약칭"].split()[0]}_{tab}-modal_{sz}.png')
                p.reset()
        p.close()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--html', required=True)
    ap.add_argument('--before')
    ap.add_argument('--off')
    ap.add_argument('--off-before')
    ap.add_argument('--out')
    ap.add_argument('--shots')
    ap.add_argument('--skip-b', action='store_true')
    ap.add_argument('--skip-c', action='store_true')
    a = ap.parse_args()
    if a.shots:
        Path(a.shots).mkdir(parents=True, exist_ok=True)

    log = {'errors': [], 'external': []}
    fails, lines, detail = {}, [], {}
    cv = read_cv(a.html)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        p0 = Page(br, a.html, '1920x1080', log, 'data')
        D = p0.ev(DATA_JS)
        p0.close()
        nl = sum(1 for b in D['bases'] if b['line'])
        lines.append(f'기준 종형 {len(D["bases"])}개(상해보험 {nl}, 건강보험 {len(D["bases"]) - nl})')
        if not nl:
            lines.append('(a) 상해보험 기준 종형이 없음(끈 빌드?): 실패로 센다')
            fails['a-none'] = 1
        else:
            check_line(br, a.html, D, cv, log, fails, lines, detail)

        # (b)
        pairs = []
        if a.before:
            pairs.append(('켠 빌드', a.html, a.before))
        if a.off and a.off_before:
            pairs.append(('끈 빌드', a.off, a.off_before))
        if a.skip_b or not pairs:
            lines.append('(b) R1: ' + ('--skip-b 라 건너뜀' if a.skip_b else '--before 나 --off/--off-before 가 없어 건너뜀'))
            fails['b'] = 0
        else:
            bad = []
            for label, cur_h, old_h in pairs:
                p1 = Page(br, cur_h, '1920x1080', log, label)
                Dc = p1.ev(DATA_JS)
                p1.close()
                cur = capture_health(br, cur_h, Dc, log, label)
                old = capture_health(br, old_h, Dc, log, label + ' 전')
                b1 = compare(cur, old, label)
                nacts = sum(len(v.get('acts', [])) for v in cur.values())
                lines.append(f'(b) R1 {label}: 건강보험 기준 종형 {sum(1 for b in Dc["bases"] if not b["line"])}개, 상태 {len(cur)}개, 도구 결과 {nacts}개 비교: 실패 {len(b1)}')
                lines.extend('     ' + s for s in b1[:12])
                bad += b1
                detail.setdefault('b', {})[label] = {'bad': b1, 'diff': {k: [cur[k]['regions'][:3000], old.get(k, {}).get('regions', '')[:3000]] for k in cur if cur[k]['regions'] != old.get(k, {}).get('regions')}}
            fails['b'] = len(bad)

        # (c)
        if a.skip_c or not nl:
            lines.append('(c) 해상도: 건너뜀')
            fails['c'] = 0
        else:
            res = views(br, a.html, D, log, a.shots, 'c')
            first_h = next((b['id'] for b in D['bases'] if not b['line']), '')
            bad = []
            for k, v in res.items():
                sz, bid, what = k.split('|')
                if bid == first_h:
                    continue
                prev = set(res.get(f'{sz}|{first_h}|{what}', {}).get('clipped', []))
                new = [c for c in v['clipped'] if c not in prev]
                if new:
                    bad.append(f'{k}: 잘린 패널 {new}')
                if v['hOver']:
                    bad.append(f'{k}: 가로 오버플로 {v["hOver"]}px')
                w = BAD_RE.findall(v.get('text') or '')
                if w:
                    bad.append(f'{k}: 화면 글에 {sorted(set(w))}')
            fails['c'] = len(bad)
            lines.append(f'(c) 네 해상도 상해보험 기준 종형 화면({sum(1 for k in res if k.split("|")[1] != first_h)}개 상태): 실패 {len(bad)}')
            lines.extend('     ' + s for s in bad[:12])
            detail['c'] = {'bad': bad, 'views': {k: {'clipped': v['clipped'], 'hOver': v['hOver']} for k, v in res.items()}}
        br.close()

    fails['console'] = len(log['errors']) + len(log['external'])
    lines.append(f"콘솔 오류 {len(log['errors'])}, 외부 요청 {len(log['external'])}: 실패 {fails['console']}")
    lines.extend('     ' + s for s in (log['errors'] + log['external'])[:8])
    total = sum(fails.values())
    for s in lines:
        print(s)
    print('항목별 실패: ' + ', '.join(f'{k} {v}' for k, v in fails.items()))
    if a.out:
        Path(a.out).write_text(json.dumps({'html': a.html, 'before': a.before, 'off': a.off, 'off_before': a.off_before,
                                           'fails': fails, 'lines': lines, 'detail': detail, 'log': log}, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f'-> {a.out}')
    print(f'실패 {total}')
    return 1 if total else 0


if __name__ == '__main__':
    sys.exit(main())
