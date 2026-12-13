"""실무 활용 가이드의 그림 13장을 지금 분석 화면에서 다시 찍는다(요청 61).

저장소 루트에서 실행한다. 외부 요청 없이 file:// 로 분석 화면 파일만 연다. 그림마다 새 브라우저 창(1520x950, 배율 1)에서
애니메이션을 끄고(App.set({ motion: 'off' })) 화면 상태를 만든 뒤 PNG 로 찍어 webp 로 저장하고, 핀이 가리키는 요소의 실제 위치로
핀 상자(퍼센트)를 계산해 가이드 화면의 coords 형식으로 쓴다. 핀 문구는 쓰지 않는다(적용 스크립트가 가이드 화면의 문구를 쓴다).

쓰기:
  python proto_src/guide/shoot.py [--html site/proto/console4.html] [--out out/guide_shots] [--only guide_01_home_overview,...]
산출물(--out 폴더):
  <그림 이름>.png, <그림 이름>.webp   그림 13장
  coords.json   {그림 이름: {width, height, webp_bytes, png_bytes, pins: [{num, box: {x, y, w, h, cx, cy}, target}]}},
                guide_06_zones(guide_06_insight_talk 그림 위의 구역 상자, webp_bytes 와 png_bytes 는 null)
  values.json   핀 문구에 들어가는 수치를 화면에서 읽은 값
  errors.json   페이지 오류, 콘솔 오류, 외부 요청
마지막 행: "그림 N장, 핀 N개, 찾지 못한 핀 N, 페이지 오류 N"
"""
import argparse
import asyncio
import json
from pathlib import Path

VW, VH = 1520, 950
WEBP_QUALITY = 85

# 관계 그래프(캔버스)가 다 그려졌는지
GRAPH_READY = ("() => { const cv = document.getElementById('gr-tensor-canvas'); const d = window.App && App.graphDebugState ? "
               "App.graphDebugState() : null; return !!(cv && d && d.ready && !d.morphing && !d.camTweening); }")
# 담보별 연결에서 이름이 같은 L2 표준담보 노드의 화면 좌표
GRAPH_NODE_XY = ("(name) => { const cv = document.getElementById('gr-tensor-canvas'); const d = App.graphDebugState(); "
                 "const r = cv.getBoundingClientRect(); const n = d.l2.find(x => x.name === name); "
                 "return n ? [r.left + n.tipX, r.top + n.tipY] : null; }")
# 담보 비교 막대(cvp-slot) 가운데 이름표가 같은 것의 화면 좌표
COVER_SLOT_XY = ("(name) => { const e = [...document.querySelectorAll('#z-center .cvp-slot')].find(s => "
                 "((s.querySelector('.cvp-lbl') || {}).textContent || '').trim() === name); if (!e) return null; "
                 "e.scrollIntoView({ block: 'nearest', inline: 'center' }); const r = e.getBoundingClientRect(); "
                 "return [r.left + r.width / 2, r.top + r.height / 2]; }")

COND_PRESET = {'since': 0.25, 'surg': True}   # 통원수술 3개월~1년 전(지도 첫 열)

# 그림마다: 스킨, 상태를 만드는 순서, 핀(번호, 가리키는 요소). 핀의 sel 은 CSS 선택자 목록이고 찾은 요소를 모두 덮는 상자를 쓴다.
#   text: 요소 글자에 이 문자열이 든 것만, text_any: 이 문자열 가운데 하나가 든 것만, first: 첫 요소만,
#   clip: 이 요소의 영역 안으로 자른다, above: 이 요소의 위쪽 끝에서 자른다(아래 패널과 겹치지 않게), pad: 상자를 넓히는 px
SHOTS = [
    {'key': 'guide_01_home_overview', 'state': '첫 화면(전체 요약), 50세 남성, 이력 없음, 기준 종형 2종(간편가입325)',
     'steps': [],
     'pins': [
         (1, {'sel': ['#cond-sum-t']}),
         (2, {'sel': ['#th-cond-btns']}),
         (3, {'sel': ['#home-panel .hm-head']}),
         (4, {'sel': ['#home-panel .hm-desc']}),
         (5, {'sel': ['#home-panel .hm-pils']}),
     ]},
    {'key': 'guide_02_cond_outpatient', 'state': '첫 화면에서 조건 변경 패널을 연 상태, 통원수술 3개월~1년 전(이력 구분 스위치 켬)',
     'steps': [('set', COND_PRESET), ('click', '#cond-sum'), ('wait', 500)],
     'pins': [
         (1, {'sel': ['#cond-body > .cg:nth-child(1) > .cf:nth-child(-n+4)']}),
         (2, {'sel': ['#cond-body > .cg:nth-child(1) > .cf:nth-child(5)']}),
         (3, {'sel': ['#cond-body > .cg:nth-child(2) > .cf:nth-child(2)']}),
         (4, {'sel': ['#home-panel .hm-axis-wrap']}),
     ]},
    {'key': 'guide_03_gate_breakthrough',
     'state': '인수기준 비교 탭, 통원수술 3개월~1년 전, 기준 종형 행의 넷째 단계(수술 포함 여부) 셀 선택(오른쪽 상세 패널에 근거 표시)',
     'steps': [('set', dict(COND_PRESET, tab='gate')), ('wait', 500),
               ('click', '#gt-flow-rows .gtf-row.is-base .gtf-track > .gtf-cell:nth-of-type(4)'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#gt-flow-rows .gtf-rh'], 'clip': '#z-center'}),
         (2, {'sel': ['#gt-flow-rows .gtf-row .gtf-track > .gtf-cell:nth-of-type(4)'], 'clip': '#z-center', 'pad': 4}),
         (3, {'sel': ['#gt-btn-tbl']}),
         (4, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_03b_gate_table', 'state': '인수기준 비교 탭의 상세 표 보기 모달(맨 위), 통원수술 3개월~1년 전',
     'steps': [('set', dict(COND_PRESET, tab='gate')), ('wait', 400), ('click', '#gt-btn-tbl'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#dm-x']}),
         (2, {'sel': ['#dm-body']}),
     ]},
    {'key': 'guide_04_market_matrix', 'state': '고객군과 시장 탭, 갱신 유형 갱신형, 입원 3개월~1년 전 30~80세 고객군(우체국 간편만 가입 가능) 선택',
     'steps': [('set', {'tab': 'market', 'renewal': '갱신'}), ('wait', 400),
               ('click', '#z-center .mk-ring[data-grid-r="2"][data-grid-c="0"]'), ('wait', 500)],
     'pins': [
         (1, {'sel': ['#view-market .mk-ren-box']}),
         (2, {'sel': ['#z-center .mk-ring[data-grid-r="2"][data-grid-c="0"]'], 'pad': 6}),
         (3, {'sel': ['#z-right']}),
         (4, {'sel': ['#mk-btn-rev']}),
     ]},
    {'key': 'guide_05_cover_detail', 'state': '담보 비교 탭, 급부유형 수술, 암 수술비 막대 선택',
     'steps': [('set', {'tab': 'cover'}), ('wait', 400), ('click', '[data-cv-step="수술"]'), ('wait', 500),
               ('click_xy', (COVER_SLOT_XY, '암 수술비')), ('wait', 600)],
     'pins': [
         (1, {'sel': ['[data-cv-step="수술"]']}),
         (2, {'sel': ['#z-center .cvp-slot.is-sel'], 'pad': 4, 'above': '#z-right'}),
         (3, {'sel': ['#z-right']}),
         (4, {'sel': ['#cv-btn-tbl', '#th-act-btns .btn'], 'text_any': ['상세 표 보기', '비교표 복사']}),
     ]},
    {'key': 'guide_05b_cover_table', 'state': '담보 비교 탭의 상세 표 보기 모달(맨 위)',
     'steps': [('set', {'tab': 'cover'}), ('wait', 400), ('click', '#cv-btn-tbl'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#dm-acts', '#dm-x']}),
         (2, {'sel': ['#dm-body']}),
     ]},
    {'key': 'guide_06_insight_talk', 'state': '영업 인사이트 탭 기본 화면(01 인수기준 차이, 오른쪽 비교 요약지 미리보기)',
     'steps': [('set', {'tab': 'insight'}), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left']}),
         (2, {'sel': ['#z-center']}),
         (3, {'sel': ['#insight-card'], 'clip': '#z-right'}),
         (4, {'sel': ['#z-right .ins-cb']}),
     ],
     'zones': [
         (1, {'sel': ['#top-head']}),
         (2, {'sel': ['#rtabs-wrap']}),
         (3, {'sel': ['#z-left']}),
         (4, {'sel': ['#z-center']}),
         (5, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_06b_insight_missing', 'state': '영업 인사이트 탭, 분류 목차 05 미보유 담보 선택',
     'steps': [('set', {'tab': 'insight'}), ('wait', 500), ('click_text', ('#z-left .zl-item', '미보유 담보')), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left .zl-item'], 'text': '미보유 담보'}),
         (2, {'sel': ['#z-center']}),
     ]},
    {'key': 'guide_07_graph_cover', 'state': '관계 그래프 탭, 담보별 연결, 보유 그룹별 배치, 암 수술비 노드 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 500),
               ('click', '[data-gr-lay="venn"]'), ('wait', 300), ('waitf', GRAPH_READY), ('wait', 500),
               ('click_xy', (GRAPH_NODE_XY, '암 수술비')), ('wait', 400), ('waitf', GRAPH_READY), ('wait', 800)],
     'pins': [
         (1, {'sel': ['#z-left']}),
         (2, {'sel': ['#gr-cam-bar']}),
         (3, {'sel': ['#gr-net']}),
         (4, {'sel': ['#gr-nav-hud']}),
         (5, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_08a_graph_variant', 'state': '관계 그래프 탭, 종형 구성, 기준 종형 상자 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 300),
               ('click', '[data-gr-preset="variant"]'), ('waitf', "() => !!document.getElementById('gr-vt-svg')"), ('wait', 600),
               ('click', '#gr-vt-svg g.gr-vbox'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left .gr-vt-picker']}),
         (2, {'sel': ['#gr-vt-svg']}),
         (3, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_08b_graph_news', 'state': '관계 그래프 탭, 시장 동향(이번 주차 통과), 배타적사용권 동향 분류 선택',
     'steps': [('set', {'tab': 'graph'}), ('waitf', GRAPH_READY), ('wait', 300),
               ('click', '[data-gr-preset="news"]'), ('waitf', "() => !!document.getElementById('gr-mk-svg')"), ('wait', 600),
               ('click', '#gr-mk-svg g.gr-v[data-gr-id="MKC:배타적사용권"]'), ('wait', 600)],
     'pins': [
         (1, {'sel': ['#z-left [data-gr-nf]']}),
         (2, {'sel': ['#gr-mk-svg']}),
         (3, {'sel': ['#z-right']}),
     ]},
    {'key': 'guide_09_dark_mode', 'state': '다크 모드 첫 화면(전체 요약)', 'skin': 'dark',
     'steps': [],
     'pins': [
         (1, {'sel': ['#notice-acts']}),
         (2, {'sel': ['#home-panel']}),
     ]},
]

BOX_JS = r"""
([specs, vw, vh]) => specs.map(sp => {
  let els = [];
  for (const s of sp.sel) els.push(...document.querySelectorAll(s));
  els = els.filter((e, i) => els.indexOf(e) === i);
  if (sp.text) els = els.filter(e => (e.textContent || '').includes(sp.text));
  if (sp.text_any) els = els.filter(e => sp.text_any.some(t => (e.textContent || '').includes(t)));
  els = els.filter(e => { const r = e.getBoundingClientRect(); const cs = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none'; });
  if (sp.first) els = els.slice(0, 1);
  let cx0 = 0, cy0 = 0, cx1 = vw, cy1 = vh;
  if (sp.clip) { const c = document.querySelector(sp.clip); if (c) { const r = c.getBoundingClientRect();
    cx0 = Math.max(0, r.left); cy0 = Math.max(0, r.top); cx1 = Math.min(vw, r.right); cy1 = Math.min(vh, r.bottom); } }
  if (sp.above) { const c = document.querySelector(sp.above); if (c) cy1 = Math.min(cy1, c.getBoundingClientRect().top - 2); }
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, n = 0;
  const pad = sp.pad || 0;
  for (const e of els) { const r = e.getBoundingClientRect();
    const a = Math.max(r.left - pad, cx0), b = Math.max(r.top - pad, cy0), c = Math.min(r.right + pad, cx1), d = Math.min(r.bottom + pad, cy1);
    if (c - a < 1 || d - b < 1) continue;
    x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d); n++; }
  return n ? [x0, y0, x1, y1, n] : null;
})
"""

# 핀 문구의 수치를 화면에서 읽는다(그림을 찍은 상태에서). 키: (그림 이름, 읽는 JS)
VALUES_JS = {
    'guide_02_cond_outpatient': {
        'epost_bases': "() => App.S['기준종형'].length",
    },
    'guide_03_gate_breakthrough': {
        # 기준 종형 행의 넷째 단계(수술 포함 여부) 셀의 aria-label "통과 0/5개사"
        'gate_surg_base': "() => { const c = document.querySelectorAll('.gtf-row.is-base .gtf-cell')[3]; "
                          "const m = (c && (c.getAttribute('aria-label') || '')).match(/통과 (\\d+)\\/(\\d+)/); return m ? m[1] + '/' + m[2] : null; }",
    },
    'guide_03b_gate_table': {
        'gate_compared': "() => { const m = ((document.querySelector('#dm-body .gt-eq') || {}).textContent || '').match(/비교한 종형\\s*(\\d+)/); return m ? +m[1] : null; }",
        'gate_epost_ok': "() => { const m = ((document.querySelector('#dm-body') || {}).textContent || '').match(/우체국\\s*(\\d+)\\s*\\/\\s*(\\d+)/); return m ? [+m[1], +m[2]] : null; }",
    },
    'guide_04_market_matrix': {
        'market_rev': "() => { const m = ((document.querySelector('#tab-market .rt-txt') || {}).textContent || '').match(/개정\\s*(\\d+)/); return m ? +m[1] : null; }",
    },
    'guide_05_cover_detail': {
        # 급부유형 필터 칩의 이름(화면 순서)과 수
        'cover_types': "() => [...document.querySelectorAll('.cv-ov-seg[data-cv-step]')].map(e => e.dataset.cvStep).join('·')",
        'cover_types_n': "() => document.querySelectorAll('.cv-ov-seg[data-cv-step]').length",
    },
    'guide_06b_insight_missing': {
        'insight_missing': "() => { const e = [...document.querySelectorAll('#z-left .zl-item')].find(x => (x.textContent || '').includes('미보유 담보')); "
                           "return e ? +(e.querySelector('.ins-zl-cnt') || {}).textContent : null; }",
    },
}


async def run_steps(pg, steps):
    for kind, arg in steps:
        if kind == 'set':
            await pg.evaluate("(p) => App.set(p)", arg)
        elif kind == 'click':
            await pg.locator(arg).first.click()
        elif kind == 'click_text':
            await pg.locator(arg[0]).filter(has_text=arg[1]).first.click()
        elif kind == 'click_xy':
            xy = await pg.evaluate(arg[0], arg[1])
            if not xy:
                raise RuntimeError(f'요소를 찾지 못함: {arg[1]}')
            await pg.mouse.click(xy[0], xy[1])
        elif kind == 'wait':
            await pg.wait_for_timeout(arg)
        elif kind == 'waitf':
            await pg.wait_for_function(arg, timeout=30000)
        else:
            raise ValueError(kind)


def to_pins(boxes, specs):
    pins, miss = [], []
    for (num, sp), bx in zip(specs, boxes):
        if not bx:
            miss.append(num)
            continue
        x0, y0, x1, y1, n = bx
        x, y, w, h = x0 / VW * 100, y0 / VH * 100, (x1 - x0) / VW * 100, (y1 - y0) / VH * 100
        pins.append({'num': num, 'box': {'x': round(x, 2), 'y': round(y, 2), 'w': round(w, 2), 'h': round(h, 2),
                                         'cx': round(x + w / 2, 2), 'cy': round(y + h / 2, 2)},
                     'target': ', '.join(sp['sel']) + (f" (글자 {sp.get('text')})" if sp.get('text') else '') + f' 요소 {n}개'})
    return pins, miss


async def shoot(args):
    from playwright.async_api import async_playwright
    from PIL import Image
    html = Path(args.html).resolve()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    only = set(filter(None, (args.only or '').split(',')))
    coords, values, errs = {}, {}, []
    n_pins = n_miss = 0
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for sh in SHOTS:
            key = sh['key']
            if only and key not in only:
                continue
            skin = sh.get('skin', 'light')
            ctx = await b.new_context(viewport={'width': VW, 'height': VH}, device_scale_factor=1)
            await ctx.add_init_script(f"try{{localStorage.setItem('postlife-c4-skin','{skin}');"
                                      "localStorage.setItem('postlife-c4-motion','off')}catch(e){}")
            pg = await ctx.new_page()
            pg.on('pageerror', lambda e, k=key: errs.append(f'{k} pageerror {e}'))
            pg.on('console', lambda m, k=key: errs.append(f'{k} console {m.text}') if m.type == 'error' else None)
            pg.on('request', lambda r, k=key: errs.append(f'{k} external {r.url}')
                  if not r.url.startswith(('file:', 'data:', 'blob:')) else None)
            await pg.goto(html.as_uri())
            await pg.wait_for_function("() => !!(window.App && App.state)", timeout=30000)
            await pg.wait_for_timeout(600)
            await pg.evaluate("() => App.set({ motion: 'off' })")
            await run_steps(pg, sh['steps'])
            await pg.mouse.move(2, VH - 2)   # 호버 표시가 남지 않게 아래쪽 끝(바닥 안내 행)으로 옮긴다
            await pg.wait_for_timeout(400)
            if key.startswith('guide_07'):
                await pg.wait_for_function(GRAPH_READY, timeout=30000)
                await pg.wait_for_timeout(300)
            png = out / f'{key}.png'
            await pg.screenshot(path=str(png))
            boxes = await pg.evaluate(BOX_JS, [[sp for _, sp in sh['pins']], VW, VH])
            pins, miss = to_pins(boxes, sh['pins'])
            for k, js in VALUES_JS.get(key, {}).items():
                values[k] = await pg.evaluate(js)
            webp = out / f'{key}.webp'
            Image.open(png).convert('RGB').save(webp, 'WEBP', quality=WEBP_QUALITY, method=6)
            coords[key] = {'width': VW, 'height': VH, 'webp_bytes': webp.stat().st_size, 'png_bytes': png.stat().st_size,
                           'state': sh['state'], 'pins': pins}
            n_pins += len(pins); n_miss += len(miss)
            line = f'{key}: 핀 {len(pins)}개' + (f', 찾지 못한 핀 {miss}' if miss else '')
            if sh.get('zones'):
                zb = await pg.evaluate(BOX_JS, [[sp for _, sp in sh['zones']], VW, VH])
                zpins, zmiss = to_pins(zb, sh['zones'])
                coords['guide_06_zones'] = {'width': VW, 'height': VH, 'webp_bytes': None, 'png_bytes': None,
                                            'state': sh['state'], 'pins': zpins}
                n_pins += len(zpins); n_miss += len(zmiss)
                line += f' / guide_06_zones: 핀 {len(zpins)}개' + (f', 찾지 못한 핀 {zmiss}' if zmiss else '')
            print(line)
            await ctx.close()
        await b.close()
    (out / 'coords.json').write_text(json.dumps(coords, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'values.json').write_text(json.dumps(values, ensure_ascii=False, indent=1), encoding='utf-8')
    (out / 'errors.json').write_text(json.dumps(errs, ensure_ascii=False, indent=1), encoding='utf-8')
    for e in errs[:20]:
        print(' ', e[:200])
    print('화면에서 읽은 값:', json.dumps(values, ensure_ascii=False))
    n_img = sum(1 for k in coords if k != 'guide_06_zones')
    print(f'그림 {n_img}장, 핀 {n_pins}개, 찾지 못한 핀 {n_miss}, 페이지 오류 {len(errs)}')
    return 1 if (n_miss or errs) else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--html', default='site/proto/console4.html', help='분석 화면 파일(저장소 루트 기준)')
    ap.add_argument('--out', default='out/guide_shots', help='산출 폴더(저장소 밖이나 git 제외 폴더)')
    ap.add_argument('--only', default='', help='찍을 그림 이름(쉼표로 구분). 비우면 13장 전부')
    raise SystemExit(asyncio.run(shoot(ap.parse_args())))


if __name__ == '__main__':
    main()
